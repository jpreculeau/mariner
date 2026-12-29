import json
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from unittest import TestCase
from unittest.mock import Mock, patch
from urllib.parse import urlsplit

from pyexpect import expect

from mariner.exceptions import RobotWorks
from mariner.printer import PrinterState, PrintStatus
from mariner.server import (
    home_assistant,
    plate,
    printer_access,
    robots,
    sending,
    state,
    updating,
    waiting,
)
from mariner.server.app import app
from mariner.server.home_assistant import Event
from mariner.server.outgoing import Problem, connection_to
from mariner.server.plate import Refused
from mariner.server.providers.sdcp import history
from mariner.server.tests.broker import until
from mariner.tests.logs import expect_warnings

KEY = "not to be told"


class _Machine:
    """One that answers at an address, as a small robot would."""

    def __init__(self, test: TestCase) -> None:
        self.heard: List[Tuple[str, str, Optional[str], Any]] = []
        self.says: Any = "working"
        self.status = 200
        self.id: Optional[str] = None
        # Of an answer that has no end.
        self.drips = False
        machine: _Machine = self

        class Answers(BaseHTTPRequestHandler):
            def _answer(self, body: Any) -> None:
                key = self.headers.get("Authorization")
                machine.heard.append((self.command, self.path, key, body))
                order = body["id"] if body else self.path.partition("?id=")[2]
                said = {"id": machine.id or order, "state": machine.says}
                self.send_response(machine.status)
                self.end_headers()
                try:
                    while machine.drips:
                        self.wfile.write(b" ")
                        time.sleep(0.02)
                    self.wfile.write(json.dumps(said).encode())
                except OSError:
                    # Nobody listens any more.
                    pass

            def do_POST(self) -> None:
                length = int(self.headers["Content-Length"])
                self._answer(json.loads(self.rfile.read(length)))

            def do_GET(self) -> None:
                self._answer(None)

            def log_message(self, *_: Any) -> None:
                pass

        self._server: HTTPServer = HTTPServer(("127.0.0.1", 0), Answers)
        self.address = f"http://127.0.0.1:{self._server.server_port}/lid"
        threading.Thread(
            target=self._server.serve_forever, args=(0.02,), daemon=True
        ).start()
        test.addCleanup(self.stop)

    def stop(self) -> None:
        self._server.shutdown()
        self._server.server_close()


class _WithMachines(TestCase):
    def setUp(self) -> None:
        self.warned = expect_warnings(self, "mariner.server.robots")
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name) / "s"
        for forget in (
            state.forget,
            home_assistant.forget,
            printer_access.forget_everything,
            waiting.forget,
            plate.forget,
            robots.forget,
        ):
            forget()
            self.addCleanup(forget)
        self.now = PrintStatus(state=PrinterState.IDLE, counters_seen=True)
        for replaced in (
            patch("mariner.config.get_state_directory", return_value=str(self.root)),
            patch("mariner.server.auth.let_in", return_value=True),
            patch(
                "mariner.server.printer_access.read_status",
                side_effect=lambda: (self.now, ""),
            ),
            patch("mariner.server.robots.LOOK_EVERY_SECS", 0.02),
            patch.dict(app.config, WTF_CSRF_ENABLED=False),
        ):
            self.enterContext(replaced)
        self.told: Mock = self.enterContext(patch("mariner.server.home_assistant.tell"))
        self.client = app.test_client()
        self.machine = _Machine(self)
        # Nobody is left waiting for by the tests after this one.
        self.addCleanup(self._let_go)

    def _let_go(self) -> None:
        order = robots._current
        if order is not None:
            order.why = order.why or "over"
            order.seen_to.set()
        until(lambda: robots._current is None)

    def _post(self, path: str = "", **body: Any) -> Any:
        return self.client.post(f"/api/robots{path}", json=body)

    def _one(self, **more: Any) -> Dict[str, Any]:
        return {
            "id": "",
            "name": "Lid",
            "target": self.machine.address,
            "key": "",
            "minutes": 5,
            "after": None,
            **more,
        }

    def _kept(self) -> List[Any]:
        return self.client.get("/api/robots/settings").get_json()["robots"]

    def _save(self, given: Any, instead_of: Any) -> Any:
        return self.client.post(
            "/api/robots/settings", json={"robots": given, "instead_of": instead_of}
        )

    def _set_up(self, *given: Dict[str, Any], status: int = 200) -> List[Any]:
        answer = self._save(list(given), self._kept())
        expect(answer.status_code).to_equal(status)
        said = answer.get_json()
        return said["robots"] if status == 200 else [said]

    def _shown(self) -> Any:
        return self.client.get("/api/robots").get_json()

    def _refused(self, answer: Any, code: str) -> None:
        expect((answer.status_code, answer.get_json()["code"])).to_equal((409, code))

    def _until_it_says_why(self) -> str:
        until(lambda: (self._shown()["working"] or {}).get("why") is not None)
        return str(self._shown()["working"]["why"])


class SettingsTest(_WithMachines):
    def test_there_is_none_until_one_is_set_up(self) -> None:
        expect(self._shown()).to_equal({"robots": [], "working": None, "ended": None})
        said = self.client.get("/api/robots/settings").get_json()
        expect(said).to_equal(
            {"robots": [], "home_assistant": False, "prints_followed": True}
        )
        expect(self.root.exists()).to_equal(False)

    def test_the_key_is_kept_and_never_told(self) -> None:
        (one,) = self._set_up(self._one(key=KEY))
        expect("key" in one).to_equal(False)
        expect(one["key_set"]).to_equal(True)
        kept = self.root / "robots.json"
        expect(KEY in kept.read_text()).to_equal(True)
        expect(kept.stat().st_mode & 0o077).to_equal(0)
        (same,) = self._set_up(self._one(id=one["id"], name="The lid", key=None))
        expect((same["id"], same["key_set"])).to_equal((one["id"], True))
        # Not for another address.
        moved = self._one(id=one["id"], key=None, target="http://robot.local/lid")
        expect(self._set_up(moved)[0]["key_set"]).to_equal(False)
        expect(KEY in kept.read_text()).to_equal(False)

    def test_what_cannot_be_used_is_not_kept(self) -> None:
        for wrong in (
            {"name": ""},
            {"name": "x" * 41},
            {"name": "a\nb"},
            {"key": "a\r\nHost: b"},
            {"key": "é"},
            {"target": "light.lid"},
            {"target": "script.Lid"},
            {"target": "ftp://robot.local/"},
            {"target": "http://me:secret@robot.local/"},
            {"target": "http://robot.local/lid?open=1"},
            {"target": "http://robot.local/a b"},
            {"target": ""},
            {"target": "http://" + "x" * 193},
            {"minutes": 0},
            {"minutes": 61},
            {"minutes": True},
            {"minutes": None},
            {"after": 0},
            {"after": 241},
            {"more": 1},
        ):
            with self.subTest(wrong):
                (said,) = self._set_up(self._one(**wrong), status=400)
                expect(said["code"]).to_equal("robots_not_valid")
        self._set_up(self._one(), self._one(), status=400)
        self._set_up(*[self._one(name=str(n)) for n in range(7)], status=400)
        expect(self.root.exists()).to_equal(False)

    def test_a_page_that_is_out_of_date_changes_nothing(self) -> None:
        lid, arm = self._set_up(self._one(), self._one(name="Arm", key=KEY, after=30))
        old = self._kept()
        self._set_up(self._one(id=lid["id"], key=None))
        now = self._kept()
        back = [self._one(id=one["id"], name=one["name"], key=None) for one in old]
        for instead_of in (old, [], None):
            self._refused(self._save(back, instead_of), "robots_changed")
        expect(self._kept()).to_equal(now)
        for wrong in (None, [], {"robots": []}):
            answer = self.client.post("/api/robots/settings", json=wrong)
            expect(answer.status_code in (400, 409)).to_equal(True)
        expect(self._kept()).to_equal(now)

    def test_an_id_that_is_not_known_is_replaced(self) -> None:
        (one,) = self._set_up(self._one(id="../x"))
        expect(len(one["id"])).to_equal(8)

    def test_what_is_kept_and_cannot_be_read_is_none(self) -> None:
        self._set_up(self._one())
        (self.root / "robots.json").write_text('[{"id": 1}]')
        expect(self._shown()["robots"]).to_equal([])
        expect(len(self.warned)).to_equal(2)

    def test_it_is_all_for_the_local_network(self) -> None:
        for path in ("", "/settings"):
            answer = self.client.get(
                f"/api/robots{path}", environ_base={"REMOTE_ADDR": "203.0.113.5"}
            )
            expect(answer.status_code).to_equal(403)


class AskTest(_WithMachines):
    def _ask(self, **more: Any) -> Any:
        (one,) = self._set_up(self._one(**more))
        return self._post(id=one["id"])

    def test_it_is_asked_and_waited_for(self) -> None:
        answer = self._ask(key=KEY)
        expect(answer.status_code).to_equal(200)
        working = answer.get_json()["working"]
        expect((working["name"], working["why"])).to_equal(("Lid", None))
        until(lambda: len(self.machine.heard) >= 3)
        order = working["id"]
        first, second = self.machine.heard[:2]
        bearer = f"Bearer {KEY}"
        expect(first).to_equal(("POST", "/lid", bearer, {"id": order, "name": "Lid"}))
        expect(second).to_equal(("GET", f"/lid?id={order}", bearer, None))
        # Nobody can say in its place that it is done, from the page either.
        self._refused(self._post("/seen", id=order), "robot_at_work")
        self.machine.says = "done"
        until(lambda: self._shown()["working"] is None)
        expect(self._shown()["ended"]).to_equal(None)
        expect(printer_access.robot_is_working()).to_equal(False)
        self.told.assert_not_called()
        expect(len([one for one in self.machine.heard if one[0] == "POST"])).to_equal(1)

    def test_one_that_is_done_at_once(self) -> None:
        self.machine.says = "done"
        self._ask()
        until(lambda: self._shown()["working"] is None)
        expect(len(self.machine.heard)).to_equal(1)

    def test_nothing_else_moves_meanwhile(self) -> None:
        robot = self._ask().get_json()["robots"][0]["id"]
        self._refused(self._post(id=robot), "robot_at_work")
        with self.assertRaises(RobotWorks):
            printer_access.launch("a.ctb")
        with self.assertRaises(RobotWorks):
            waiting.ask("a.ctb", None)
        expect(waiting._why_not(RobotWorks())).to_equal("failed")
        with patch("mariner.server.plate.is_possible", return_value=True):
            asked = {"what": "stir", "minutes": 1, "plate_empty": True, "heat": False}
            self._refused(self.client.post("/api/plate", json=asked), "robot_at_work")
        expect(updating._why_not_now()).to_equal("update_robot_at_work")
        with patch("mariner.server.api._started_or_waiting", side_effect=RobotWorks):
            start = "/api/printer/command/start_print?filename=a.ctb"
            self._refused(self.client.post(start), "robot_at_work")

    def test_none_is_asked_unless_the_printer_is_at_rest(self) -> None:
        (one,) = self._set_up(self._one())
        for now in (PrinterState.PRINTING, PrinterState.PAUSED):
            self.now = PrintStatus(state=now)
            self._refused(self._post(id=one["id"]), "robot_not_ready")
        self.now = PrintStatus(state=PrinterState.IDLE, counters_seen=True)
        with patch.object(waiting, "shown", return_value={"waiting": {}}):
            self._refused(self._post(id=one["id"]), "already_waiting")
        with patch.object(sending, "path_under_way", return_value="a.ctb"):
            self._refused(self._post(id=one["id"]), "robot_not_ready")
        with patch.object(printer_access, "file_just_started", return_value="a"):
            self._refused(self._post(id=one["id"]), "robot_not_ready")
        printer_access.hold_back(True)
        self._refused(self._post(id=one["id"]), "robot_not_ready")
        printer_access.hold_back(False)
        printer_access.plate_moves(Mock())
        self._refused(self._post(id=one["id"]), "plate_moving")
        printer_access.plate_moves(None)
        self._refused(self._post(id="other"), "robot_unknown")
        expect(self.machine.heard).to_equal([])

    def test_one_that_is_not_there_was_asked_for_nothing(self) -> None:
        self.machine.stop()
        self._ask()
        until(lambda: self._shown()["ended"] is not None)
        said = self._shown()
        expect((said["working"], said["ended"]["why"])).to_equal((None, "unreachable"))
        expect(printer_access.robot_is_working()).to_equal(False)
        expect(self._post("/seen", id=said["ended"]["id"]).status_code).to_equal(200)
        expect(self._shown()["ended"]).to_equal(None)
        self._refused(self._post("/seen", id=said["ended"]["id"]), "robot_over")

    def test_one_that_does_not_take_the_key_did_nothing(self) -> None:
        self.machine.status = 401
        self._ask()
        until(lambda: self._shown()["ended"] is not None)
        expect(self._shown()["ended"]["why"]).to_equal("refused")

    def test_somebody_goes_to_see_one_that_may_have_begun(self) -> None:
        for says, status, why in (
            ("failed", 200, "failed"),
            ("done", 500, "failed"),
            ("what", 200, "not_understood"),
            (["done"], 200, "not_understood"),
        ):
            with self.subTest(why):
                self.machine.says, self.machine.status = says, status
                self.told.reset_mock()
                order = self._ask().get_json()["working"]["id"]
                expect(self._until_it_says_why()).to_equal(why)
                until(lambda: self.told.called)
                self.told.assert_called_once_with(Event.ROBOT_NOT_DONE, "Lid")
                expect(printer_access.robot_is_working()).to_equal(True)
                expect(self._post("/seen", id=order).status_code).to_equal(200)
                until(lambda: not printer_access.robot_is_working())
                expect(self._shown()["ended"]).to_equal(None)

    def test_an_answer_that_has_no_end_is_not_waited_for(self) -> None:
        self.machine.drips = True
        self.addCleanup(setattr, self.machine, "drips", False)
        with patch("mariner.server.robots._TIMEOUT_SECS", 0.2):
            self._ask()
            expect(self._until_it_says_why()).to_equal("no_answer")

    def test_the_name_is_told_whole(self) -> None:
        self.machine.says = "failed"
        (one,) = self._set_up(self._one(name="Open/close"))
        self._post(id=one["id"])
        self._until_it_says_why()
        until(lambda: self.told.called)
        self.told.assert_called_once_with(Event.ROBOT_NOT_DONE, "Open-close")

    def test_what_is_said_of_another_order_is_not_believed(self) -> None:
        self.machine.id, self.machine.says = "before", "done"
        self._ask()
        expect(self._until_it_says_why()).to_equal("not_understood")

    def test_one_that_takes_too_long(self) -> None:
        with patch("mariner.server.robots.time", Mock(wraps=time)) as clock:
            self._ask()
            until(lambda: len(self.machine.heard) >= 2)
            clock.monotonic.side_effect = lambda: time.monotonic() + 301
            expect(self._until_it_says_why()).to_equal("late")

    def test_a_network_that_goes_for_a_moment_changes_nothing(self) -> None:
        silent = Problem("no_answer")
        speak = Mock(side_effect=["working", silent, Problem("unreachable"), "done"])
        with patch("mariner.server.robots._speak", speak):
            self._ask()
            until(lambda: self._shown()["working"] is None)
        expect(self._shown()["ended"]).to_equal(None)
        expect(speak.call_count).to_equal(4)

    def test_one_that_is_gone_for_good_is_not_said_to_have_done_nothing(self) -> None:
        speak = Mock(side_effect=["working"] + [Problem("unreachable")] * 200)
        with (
            patch("mariner.server.robots._speak", speak),
            patch("mariner.server.robots.time") as clock,
        ):
            clock.monotonic.side_effect = lambda: (0.0 if speak.call_count < 3 else 1e6)
            self._ask()
            expect(self._until_it_says_why()).to_equal("no_answer")

    def test_what_goes_wrong_here_is_not_taken_for_done(self) -> None:
        with patch("mariner.server.robots._speak", side_effect=KeyError):
            self._ask()
            expect(self._until_it_says_why()).to_equal("failed")
        expect(printer_access.robot_is_working()).to_equal(True)


class ScriptTest(_WithMachines):
    def setUp(self) -> None:
        super().setUp()
        self.enterContext(
            patch.object(home_assistant, "set_up", return_value={"enabled": True})
        )
        self.reads: Any = self.enterContext(patch.object(home_assistant, "read"))
        self.act: Any = self.enterContext(patch.object(home_assistant, "act"))

    def _is(self, *states: Tuple[str, Any]) -> None:
        said = [
            {"state": now, "attributes": {"last_triggered": ran}} for now, ran in states
        ]
        self.reads.side_effect = said + said[-1:] * 200

    def _ask(self) -> None:
        (one,) = self._set_up(self._one(target="script.open_lid"))
        expect(self._post(id=one["id"]).status_code).to_equal(200)

    def test_a_script_is_done_once_it_has_run(self) -> None:
        self._is(("off", "1"), ("on", "2"), ("on", "2"), ("off", "2"))
        self._ask()
        until(lambda: self._shown()["working"] is None)
        expect(self._shown()["ended"]).to_equal(None)
        self.act.assert_called_once_with(
            {"enabled": True}, "script.turn_on", "script.open_lid"
        )
        expect(self.reads.call_count).to_equal(4)

    def test_one_that_did_not_run_is_not_done(self) -> None:
        self._is(("off", None), ("off", None))
        self._ask()
        expect(self._until_it_says_why()).to_equal("failed")

    def test_one_that_was_cut_short_is_not_done(self) -> None:
        # Home Assistant starts again: its scripts are off, and ran.
        def read(*states: Any) -> None:
            self.reads.side_effect = [
                (
                    one
                    if isinstance(one, Problem)
                    else {"state": one[0], "attributes": {"last_triggered": one[1]}}
                )
                for one in states
            ] + [{"state": "off", "attributes": {"last_triggered": "2"}}] * 200

        away = Problem("unreachable")
        read(("off", "1"), ("on", "2"), away, ("unavailable", None))
        self._ask()
        expect(self._until_it_says_why()).to_equal("failed")
        self._let_go()
        # An answer that says nothing of the script, from what is in between.
        read(("off", "1"), ("on", "2"), Problem("failed"), ("on", "2"))
        self._ask()
        until(lambda: self._shown()["working"] is None)
        expect(self._shown()["ended"]).to_equal(None)
        # Something else ran it since.
        other = ("on", "3")
        read(("off", "1"), ("on", "2"), away, other, other, other, ("off", "3"))
        self._ask()
        expect(self._until_it_says_why()).to_equal("failed")
        self._let_go()
        # It was only the network: it is seen to run still.
        read(("off", "1"), ("on", "2"), away, ("on", "2"))
        self._ask()
        until(lambda: self._shown()["working"] is None)
        expect(self._shown()["ended"]).to_equal(None)

    def test_one_that_runs_already_is_not_asked(self) -> None:
        self._is(("on", "1"))
        self._ask()
        until(lambda: self._shown()["ended"] is not None)
        expect(self._shown()["ended"]["why"]).to_equal("at_work_already")
        self.act.assert_not_called()

    def _not_asked(self) -> str:
        self._ask()
        until(lambda: self._shown()["ended"] is not None)
        expect(printer_access.robot_is_working()).to_equal(False)
        return str(self._shown()["ended"]["why"])

    def test_nobody_has_to_go_and_see_where_nothing_was_begun(self) -> None:
        for code, said in (
            ("unknown_target", "unknown_target"),
            ("token_refused", "token_refused"),
            ("unreachable", "home_assistant_failed"),
            ("no_answer", "home_assistant_failed"),
            ("failed", "home_assistant_failed"),
        ):
            self.reads.side_effect = Problem(code)
            expect(self._not_asked()).to_equal(said)
        self.act.assert_not_called()
        self._is(("unavailable", None))
        expect(self._not_asked()).to_equal("unknown_target")
        # Turned away when it is told to run it.
        self._is(("off", "1"))
        self.act.side_effect = Problem("token_refused")
        expect(self._not_asked()).to_equal("token_refused")
        self._is(("off", "1"))
        self.act.side_effect = Problem("unreachable", again=True)
        expect(self._not_asked()).to_equal("home_assistant_failed")

    def test_settings_that_cannot_be_read_for_a_moment(self) -> None:
        wrong = OSError(24, "Too many open files")
        linked = {"enabled": True}
        self._is(("off", "1"), ("on", "2"), ("on", "2"), ("off", "2"))
        (one,) = self._set_up(self._one(target="script.open_lid"))
        with patch.object(home_assistant, "set_up") as set_up:
            set_up.side_effect = wrong
            self._post(id=one["id"])
            until(lambda: self._shown()["ended"] is not None)
            expect(self._shown()["ended"]["why"]).to_equal("home_assistant_failed")
            self.act.assert_not_called()
            # As it is asked, then as it runs.
            set_up.side_effect = [linked, linked, wrong] + [linked] * 9
            self._post(id=one["id"])
            until(lambda: self._shown()["working"] is None)
        expect(self._shown()["ended"]).to_equal(None)
        self.told.assert_not_called()

    def test_an_order_that_may_have_come_through_is_gone_to_see(self) -> None:
        self._is(("off", "1"))
        self.act.side_effect = Problem("no_answer")
        self._ask()
        expect(self._until_it_says_why()).to_equal("no_answer")

    def test_without_home_assistant_nothing_is_asked(self) -> None:
        with patch.object(home_assistant, "set_up", return_value={"enabled": False}):
            self._ask()
            until(lambda: self._shown()["ended"] is not None)
        expect(self._shown()["ended"]["why"]).to_equal("no_home_assistant")


class AddressTest(TestCase):
    def test_the_port_is_never_taken_from_the_host(self) -> None:
        for address, port in (
            ("http://[fd00::ab]/lid", 80),
            ("https://[fd00::30]/lid", 443),
            ("http://[fd00::30]:8080/lid", 8080),
        ):
            connection = connection_to(urlsplit(address), 1)
            expect(connection.host.startswith("fd00::")).to_equal(True)
            expect(connection.port).to_equal(port)


class PrintsNotFollowedTest(TestCase):
    def test_what_a_page_happens_to_see_sets_none_going(self) -> None:
        # As it says: "none will be asked by itself".
        seen = Mock()
        seen.store.last_end_was_seen.return_value = True
        with patch.object(history, "recorder", return_value=seen):
            for followed in (True, False):
                with patch("mariner.config.get_follow_enabled", return_value=followed):
                    after = robots._After()
                    robots.note_event(Event.PRINT_STARTED, "a.ctb")
                    robots.note_event(Event.PRINT_FINISHED, "a.ctb")
                    after.take_in()
                    expect(after.over_at is not None).to_equal(followed)


class AfterAPrintTest(_WithMachines):
    def setUp(self) -> None:
        super().setUp()
        self.after = robots._After()
        self.machine.says = "done"
        self.clock: Any = self.enterContext(
            patch("mariner.server.robots.time", Mock(wraps=time))
        )
        self.seen: Any = self.enterContext(
            patch("mariner.server.robots._was_seen", return_value=True)
        )

    def _later(self, minutes: float) -> None:
        self.clock.monotonic.side_effect = lambda: time.monotonic() + 60 * minutes

    def _printed(self, how: Event = Event.PRINT_FINISHED) -> None:
        robots.note_event(Event.PRINT_STARTED, "folder/a.ctb")
        robots.note_event(how, "a.ctb")

    def _asked(self) -> List[str]:
        until(lambda: robots._current is None)
        return [body["name"] for how, *_, body in self.machine.heard if how == "POST"]

    def test_each_is_asked_in_its_turn_and_at_its_time(self) -> None:
        self._set_up(
            self._one(after=10), self._one(name="Hand"), self._one(name="Arm", after=1)
        )
        expect(self.after.next()).to_equal(None)
        self._printed()
        left = self.after.next()
        expect(left is not None and 590 < left <= 600).to_equal(True)
        expect(self._asked()).to_equal([])
        self._later(10)
        self.after.next()
        expect(self._asked()).to_equal(["Lid"])
        self.after.next()
        expect(self._asked()).to_equal(["Lid", "Arm"])
        expect(self.after.next()).to_equal(None)
        self._later(20)
        self.after.next()
        expect(self._asked()).to_equal(["Lid", "Arm"])

    def test_the_end_of_a_print_that_nobody_saw_is_old_news(self) -> None:
        self._set_up(self._one(after=1))
        self.after.next()
        kept = history.HistoryStore(self.root / "history.json", 10)
        for silence, waits in ((10, True), (36000, False)):
            with (
                self.subTest(silence),
                patch(
                    "mariner.server.providers.sdcp.history.time", Mock(wraps=time)
                ) as clock,
            ):
                kept.start_task("a.ctb", 10)
                kept.update_progress("a.ctb", 10, 10)
                clock.time.side_effect = lambda: time.time() + silence
                kept.finish_task(history.TaskStatus.OTHER)
            self.seen.side_effect = kept.last_end_was_seen
            self._printed()
            expect(self.after.next() is not None).to_equal(waits)

    def test_the_end_of_one_is_seen_however_rare_the_looks(self) -> None:
        kept = history.HistoryStore(self.root / "history.json", 10)
        for every, silence, was in ((3, 200, False), (100, 200, True)):
            with (
                self.subTest(every),
                patch("mariner.config.get_sdcp_poll_interval_secs", return_value=every),
                patch(
                    "mariner.server.providers.sdcp.history.time", Mock(wraps=time)
                ) as clock,
            ):
                kept.start_task("a.ctb", 10)
                kept.update_progress("a.ctb", 10, 10)
                clock.time.side_effect = lambda: time.time() + silence
                kept.finish_task(history.TaskStatus.OTHER)
                expect(kept.last_end_was_seen()).to_equal(was)

    def test_settings_that_change_call_off_what_was_to_come(self) -> None:
        (one,) = self._set_up(self._one(after=10))
        self._printed()
        expect(self.after.next() is not None).to_equal(True)
        robots._woken.clear()
        self._set_up(self._one(id=one["id"], after=1))
        expect(robots._woken.is_set()).to_equal(True)
        self._later(20)
        expect(self.after.next()).to_equal(None)
        expect(self._asked()).to_equal([])

    def test_one_that_cannot_be_asked_then_is_told_of(self) -> None:
        self._set_up(self._one(after=1))
        self.after.next()
        self.machine.stop()
        self._printed()
        self.after.next()
        self._later(1)
        self.after.next()
        until(lambda: self._shown()["ended"] is not None)
        expect(self._shown()["ended"]["why"]).to_equal("unreachable")
        until(lambda: self.told.called)
        self.told.assert_called_once_with(Event.ROBOT_NOT_DONE, "Lid")

    def test_settings_that_cannot_be_read_just_now_are_read_again(self) -> None:
        self._set_up(self._one(after=1))
        self.after.next()
        self._printed()
        self.after.next()
        self._later(1)
        with patch("mariner.server.state.read", side_effect=OSError):
            expect(self.after.next()).to_equal(robots.AGAIN_AFTER_SECS)
        with patch("mariner.server.robots.begin", side_effect=OSError):
            self.after.next()
        expect(self._shown()["ended"]["why"]).to_equal("failed")
        self.told.assert_called_once_with(Event.ROBOT_NOT_DONE, "Lid")

    def test_none_is_asked_after_a_print_that_did_not_go_to_its_end(self) -> None:
        self._set_up(self._one(after=1))
        for how in (Event.PRINT_STOPPED, Event.PRINT_ENDED):
            self._printed(how)
            expect(self.after.next()).to_equal(None)
        # Nor of one that was not seen to begin: it may have ended long ago.
        robots.note_event(Event.PRINT_FINISHED, "a.ctb")
        expect(self.after.next()).to_equal(None)

    def test_what_happens_since_calls_it_off(self) -> None:
        by_hand, _ = self._set_up(self._one(), self._one(name="Arm", after=1))
        self._printed()
        expect(self.after.next() is None).to_equal(False)
        robots.note_event(Event.PRINT_STARTED, "b.ctb")
        expect(self.after.next()).to_equal(None)
        self._printed()
        expect(self.after.next() is None).to_equal(False)
        self._post(id=by_hand["id"])
        expect(self._asked()).to_equal(["Lid"])
        self._later(5)
        expect(self.after.next()).to_equal(None)
        expect(self._asked()).to_equal(["Lid"])

    def test_one_asked_by_hand_before_the_end_is_told(self) -> None:
        self._set_up(self._one(after=1))
        robots.note_event(Event.PRINT_STARTED, "a.ctb")
        self.after.next()
        self._post(id=self._shown()["robots"][0]["id"])
        until(lambda: robots._current is None)
        robots.note_event(Event.PRINT_FINISHED, "a.ctb")
        expect(self.after.next()).to_equal(None)
        self._later(5)
        expect(self.after.next()).to_equal(None)
        expect(self._asked()).to_equal(["Lid"])

    def test_one_asked_by_hand_just_as_another_is_due(self) -> None:
        self._set_up(self._one(after=1))
        self._printed()
        self.after.next()
        self._later(1)
        with patch("mariner.server.robots.begin", side_effect=Refused("robot_at_work")):
            expect(self.after.next()).to_equal(None)
        expect(self._shown()["ended"]).to_equal(None)
        self.told.assert_not_called()
        expect(self.after.next()).to_equal(None)
        expect(self._asked()).to_equal([])

    def test_settings_that_change_during_a_print_hold_after_it(self) -> None:
        robots.note_event(Event.PRINT_STARTED, "a.ctb")
        self._set_up(self._one(after=1))
        robots.note_event(Event.PRINT_FINISHED, "a.ctb")
        expect(self.after.next() is None).to_equal(False)

    def test_the_page_knows_when_no_print_is_followed(self) -> None:
        for what in ("follow_enabled", "sdcp_history_enabled"):
            with patch(f"mariner.config.get_{what}", return_value=False):
                said = self.client.get("/api/robots/settings").get_json()
            expect(said["prints_followed"]).to_equal(False)

    def test_the_next_is_not_asked_once_one_went_wrong(self) -> None:
        self._set_up(self._one(after=1), self._one(name="Arm", after=1))
        self._printed()
        self.after.next()
        self._later(1)
        self.machine.says = "failed"
        self.after.next()
        self._until_it_says_why()
        self._post("/seen", id=self._shown()["working"]["id"])
        until(lambda: robots._current is None)
        self.machine.says = "done"
        expect(self.after.next()).to_equal(None)
        expect(self._asked()).to_equal(["Lid"])

    def test_a_printer_that_is_not_at_rest_is_left_alone_and_that_is_said(self) -> None:
        self._set_up(self._one(after=1))
        self._printed()
        self.after.next()
        self._later(1)
        self.now = PrintStatus(state=PrinterState.PRINTING)
        expect(self.after.next()).to_equal(None)
        said = self._shown()["ended"]
        expect((said["name"], said["why"])).to_equal(("Lid", "robot_not_ready"))
        self.told.assert_called_once_with(Event.ROBOT_NOT_DONE, "Lid")
        expect(self.after.next()).to_equal(None)
        expect(self.machine.heard).to_equal([])
