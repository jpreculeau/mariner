import os
import pathlib
import tempfile
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Tuple
from unittest import TestCase
from unittest.mock import Mock, patch

from freezegun import freeze_time
from pyexpect import expect

from mariner.exceptions import CommandNotSent, UnexpectedPrinterResponse
from mariner.printer import ChiTuPrinter, PrinterState, PrintStatus
from mariner.server import (
    heating,
    home_assistant,
    printer_access,
    sending,
    state,
    waiting,
)
from mariner.server.app import app
from mariner.server.home_assistant import Event
from mariner.server.links import NotSent
from mariner.server.providers.sdcp.history import HistoryStore, PrintRecorder
from mariner.server.tests.home_assistant import TOKEN, HomeAssistant
from mariner.tests.logs import expect_warnings

HEATER, TIMER, SENSOR = "switch.heater", "timer.heater", "sensor.shed"
START = "/api/printer/command/start_print"
IDLE = PrintStatus(state=PrinterState.IDLE, counters_seen=True)
TERSE = PrintStatus(state=PrinterState.IDLE)
SILENT = PrintStatus(state=PrinterState.CLOSED, silent=True)
PRINTING = PrintStatus(state=PrinterState.PRINTING, counters_seen=True)


class WaitingTest(TestCase):

    def setUp(self) -> None:
        # What a file on its way to the printer is told, once it is there.
        self.refused = False
        self.warned = expect_warnings(
            self,
            "mariner.server.waiting",
            "mariner.server.heating",
            "mariner.server.state",
        )
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = pathlib.Path(folder.name)
        self.files = root / "files"
        self.files.mkdir()
        (self.files / "a.ctb").write_bytes(b"first")
        (self.files / "b.ctb").write_bytes(b"other")
        for forget in (
            state.forget,
            home_assistant.forget,
            heating.forget,
            waiting.forget,
            printer_access.forget_everything,
        ):
            forget()
            self.addCleanup(forget)
        self.store = HistoryStore(root / "history.json", 10)
        recorder = PrintRecorder(self.store)
        self.printer = Mock(spec=ChiTuPrinter)
        self.printer.__enter__ = Mock(return_value=self.printer)
        self.printer.__exit__ = Mock(return_value=None)
        self.printer.get_print_status.return_value = IDLE
        self.printer.get_selected_file.return_value = ""
        self.told: List[Any] = []
        for replaced in (
            patch("mariner.config.get_state_directory", return_value=str(root / "s")),
            patch("mariner.config.get_files_directory", return_value=self.files),
            patch("mariner.config.get_follow_enabled", return_value=True),
            patch("mariner.server.auth.let_in", return_value=True),
            patch.dict(app.config, WTF_CSRF_ENABLED=False),
            patch("mariner.server.heating.recorder", return_value=recorder),
            patch("mariner.server.waiting.recorder", return_value=recorder),
            patch(
                "mariner.server.printer_access.ChiTuPrinter", return_value=self.printer
            ),
            patch(
                "mariner.server.waiting.home_assistant.tell",
                side_effect=lambda event, file, **_: self.told.append((event, file)),
            ),
        ):
            self.enterContext(replaced)
        self.clock = self.enterContext(freeze_time("2026-01-01 12:00:00"))
        self.there = HomeAssistant(self)
        self.there.states[HEATER] = {"state": "off"}
        self.there.states[TIMER] = {"state": "idle"}
        self.there.warm("17.8")
        self._set()
        self.client = app.test_client()

    def _set(self, **changes: Any) -> None:
        home_assistant.change(
            {
                "enabled": True,
                "address": self.there.address,
                "token": TOKEN,
                "sensor": SENSOR,
                "heater": HEATER,
                "heater_timer": TIMER,
                "wait_warm": True,
                **changes,
            }
        )

    def _post(self, address: str = "127.0.0.1", **asked: str) -> Any:
        return self.client.post(
            START,
            query_string={"filename": "a.ctb", **asked},
            environ_overrides={"REMOTE_ADDR": address},
        )

    def _refused(self, said: Any, code: str, status: int = 409) -> Dict[str, Any]:
        expect((said.status_code, said.get_json()["code"])).to_equal((status, code))
        return said.get_json()

    def _wait(self) -> str:
        said = self._post(warmth="wait")
        expect(said.status_code).to_equal(200)
        return str(said.get_json()["waiting"]["id"])

    def _shown(self) -> Dict[str, Any]:
        said: Dict[str, Any] = self.client.get("/api/waiting").get_json()
        return said

    def _look(self, times: int = 1) -> None:
        for _ in range(times):
            self.clock.tick(waiting.EVERY_SECS)
            waiting.look()

    def _warm_enough(self) -> None:
        """Warm for so long that the next look starts the print."""
        self.there.warm("22")
        self._look(20)

    def _started(self) -> List[str]:
        return [call.args[0] for call in self.printer.start_printing.mock_calls]

    def _heater(self) -> Any:
        return self.there.states[HEATER]["state"]

    def _given_up(self, why: str, heater: str = "off") -> None:
        """It is over, for good, whatever comes next."""
        shown = self._shown()
        expect(shown["waiting"]).to_equal(None)
        expect((shown["ended"]["why"], shown["ended"]["file"])).to_equal((why, "a.ctb"))
        expect(self._heater()).to_equal(heater)
        expect(self.told).to_equal([(Event.PRINT_NOT_LAUNCHED, "a.ctb")])
        expect(state.exists("waiting")).to_equal(False)
        started = self._started()
        self.printer.get_print_status.return_value = IDLE
        self._warm_enough()
        self._look(5)
        expect(self._started()).to_equal(started)

    # -- asking ---------------------------------------------------------------

    def test_what_would_be_asked_is_told_beforehand(self) -> None:
        def said() -> Any:
            return self.client.get("/api/waiting/question").get_json()["question"]

        asked = said()
        refused = self._refused(self._post(), "too_cold")
        expect(asked).to_equal({name: refused[name] for name in asked})
        expect(asked["code"]).to_equal("too_cold")
        expect(self._heater()).to_equal("off")
        self.there.warm("22")
        expect(said()).to_equal(None)
        self._set(wait_warm=False)
        self.there.asked.clear()
        expect((said(), self.there.asked)).to_equal((None, []))
        expect(self._started()).to_equal([])

    def test_nothing_is_asked_unless_that_was_set_up(self) -> None:
        for changes in ({"wait_warm": False}, {"sensor": ""}, {"enabled": False}):
            self._set(**{**changes})
            self.there.asked.clear()
            expect(self._post().status_code).to_equal(200)
            expect(self.there.asked).to_equal([])
            self._refused(self._post(warmth="wait"), "wait_not_set_up")
            printer_access.forget_everything()
        expect(self._started()).to_equal(["a.ctb"] * 3)

    def test_warm_enough_it_is_printed_at_once(self) -> None:
        for degrees, unit in (("22", "°C"), ("35", "°C"), ("71.6", "°F")):
            self.there.warm(degrees, unit)
            expect(self._post().get_json()).to_equal({"success": True})
            printer_access.forget_everything()
        expect(len(self._started())).to_equal(3)

    def test_it_is_asked_first_otherwise(self) -> None:
        said = self._refused(self._post(), "too_cold")
        expect(said["temperature"]).to_equal({"degrees": 17.8, "unit": "°C"})
        expect((said["from"], said["to"], said["heats"])).to_equal((22, 35, True))
        self.there.warm("35.1")
        self._refused(self._post(), "too_hot")
        self.there.warm("unavailable")
        said = self._refused(self._post(), "temperature_unknown")
        expect(said["temperature"]).to_equal(None)
        expect(self._started()).to_equal([])
        expect(self._post(warmth="ignore").status_code).to_equal(200)
        expect(self._started()).to_equal(["a.ctb"])
        expect(self._post(warmth="maybe").status_code).to_equal(400)

    def test_a_print_can_be_made_to_wait_from_the_local_network_alone(self) -> None:
        said = self._post("203.0.113.9", warmth="wait")
        self._refused(said, "wait_local_only", 403)
        expect((self._heater(), self._shown()["waiting"])).to_equal(("off", None))

    def test_no_print_waits_when_something_is_amiss(self) -> None:
        for status in (TERSE, SILENT, PRINTING):
            self.printer.get_print_status.return_value = status
            self._refused(self._post(warmth="wait"), "printer_not_ready")
        self.printer.get_print_status.return_value = IDLE
        self._refused(self._post(warmth="wait", filename="gone.ctb"), "file_gone", 404)
        self.there.warm("35.1")
        self._refused(self._post(warmth="wait"), "too_hot")
        self.there.warm("unavailable")
        self._refused(self._post(warmth="wait"), "temperature_unknown")
        expect(self._heater()).to_equal("off")
        self.there.warm("17.8")
        self.there.fails.add("/api/services/timer/start")
        self._refused(self._post(warmth="wait"), "wait_no_heater")
        expect(self._heater()).to_equal("off")
        self._warm_enough()
        self._look(5)
        expect(self._started()).to_equal([])

    def test_no_print_waits_while_mariner_is_updated(self) -> None:
        printer_access.hold_back(True)
        self._refused(self._post(warmth="wait"), "update_under_way")
        expect((self._heater(), self._shown()["waiting"])).to_equal(("off", None))

    # -- waiting --------------------------------------------------------------

    def test_it_is_heated_and_printed_once_warm_for_long_enough(self) -> None:
        said = self._post(warmth="wait", adhesion_check="true").get_json()["waiting"]
        expect((said["file"], said["heats"], said["steady_in"])).to_equal(
            ("a.ctb", True, None)
        )
        expect(self._heater()).to_equal("on")
        self._look(4)
        self.there.warm("22")
        self._look()
        expect(self._shown()["waiting"]["steady_in"]).to_equal(300)
        self._look(19)
        expect(self._started()).to_equal([])
        expect(self._shown()["waiting"]["steady_in"]).to_equal(15)
        with patch("mariner.server.adhesion.print_started") as adhesion:
            self._look()
        adhesion.assert_called_once_with("a.ctb", True)
        expect(self._started()).to_equal(["a.ctb"])
        expect(self._heater()).to_equal("on")
        expect(self.told).to_equal([(Event.PRINT_LAUNCHED, "a.ctb")])
        expect(self._shown()).to_equal({"waiting": None, "ended": None})
        printer_access.forget_everything()
        self._look(30)
        expect(self._started()).to_equal(["a.ctb"])

    def test_it_is_to_be_warm_without_a_break(self) -> None:
        self._wait()
        for broken_by in ("21.9", "unavailable"):
            self._warm_enough()
            self.there.warm(broken_by)
            self._look()
            expect(self._shown()["waiting"]["steady_in"]).to_equal(None)
        self._warm_enough()
        expect(self._started()).to_equal([])
        # Nothing is known of what it was meanwhile.
        self.clock.tick(waiting.LONGEST_GAP_SECS)
        self._look()
        expect(self._started()).to_equal([])
        self._look(20)
        expect(self._started()).to_equal(["a.ctb"])

    def test_a_printer_that_misses_one_answer_is_asked_again(self) -> None:
        self._wait()
        self._warm_enough()
        self.printer.get_print_status.return_value = TERSE
        self._look()
        expect(self._shown()["ended"]).to_equal(None)
        self.printer.get_print_status.return_value = IDLE
        self._look()
        expect(self._started()).to_equal(["a.ctb"])

    def test_without_a_heater_it_waits_all_the_same(self) -> None:
        self._set(heater="", heater_timer="")
        self._wait()
        self._warm_enough()
        self._look()
        expect(self._started()).to_equal(["a.ctb"])

    # -- giving up ------------------------------------------------------------

    def test_too_hot(self) -> None:
        self._wait()
        self.there.warm("35.1")
        self._look()
        self._given_up("too_hot")

    def test_a_sensor_that_says_nothing(self) -> None:
        self._wait()
        self.there.warm("unavailable")
        self._look(2)
        expect(self._shown()["ended"]).to_equal(None)
        self._look()
        self._given_up("temperature_unknown")

    def test_a_printer_that_says_nothing(self) -> None:
        self._wait()
        self.there.warm("25")
        self.printer.get_print_status.return_value = TERSE
        self._look(2)
        expect(self._shown()["ended"]).to_equal(None)
        self._look()
        self._given_up("printer_silent")

    def test_never_warm_enough(self) -> None:
        self._set(heat_wait_minutes=30)
        self._wait()
        self._look(116)
        expect(self._shown()["ended"]).to_equal(None)
        self._look()
        self._given_up("too_long")

    def test_the_wait_is_never_longer_than_an_hour(self) -> None:
        self._set(heat_wait_minutes=240)
        self._wait()
        self._look(240)
        self._given_up("too_long")

    def test_a_print_started_elsewhere(self) -> None:
        self._wait()
        self.printer.get_print_status.return_value = PRINTING
        self._look()
        # The heater is for that print.
        self._given_up("printing", heater="on")

    def test_another_file_under_that_name(self) -> None:
        for change in (
            lambda: (self.files / "a.ctb").write_bytes(b"replaced"),
            lambda: os.utime(self.files / "a.ctb", (1, 1)),
            lambda: (self.files / "a.ctb").unlink(),
        ):
            with self.subTest():
                self.told.clear()
                self._wait()
                change()
                self._look()
                self._given_up("file_changed")
                self.there.warm("17.8")

    def test_other_settings(self) -> None:
        for changes in (
            {"wait_warm": False},
            {"warm_from": 15},
            {"warm_minutes": 1},
            {"sensor": "sensor.other"},
            {"token": "another"},
            {"enabled": False},
        ):
            with self.subTest(changes):
                self.told.clear()
                self._set(warm_from=22, warm_minutes=5)
                self._wait()
                self._set(**{**changes})
                self._look()
                self._given_up("settings_changed")
                self.there.warm("17.8")

    def test_a_heater_switched_off_by_hand(self) -> None:
        self._wait()
        heating.switch(home_assistant.set_up(), False)
        self._look()
        self._given_up("heater_off")

    def test_a_heater_switched_off_elsewhere(self) -> None:
        self._wait()
        self._warm_enough()
        self.there.states[HEATER] = {"state": "off"}
        # Some take a moment to say what they are.
        self._look()
        expect((self._started(), self._shown()["ended"])).to_equal(([], None))
        self._look()
        self._given_up("heater_off")

    def test_a_heater_that_says_nothing(self) -> None:
        self._wait()
        self._warm_enough()
        self.there.states[HEATER] = {"state": "unavailable"}
        self._look(2)
        self.there.states[HEATER] = {"state": "on"}
        self._look()
        expect(self._started()).to_equal(["a.ctb"])
        printer_access.forget_everything()
        self.printer.start_printing.reset_mock()
        self.told.clear()
        self.there.warm("17.8")
        self._wait()
        self.there.states[HEATER] = {"state": "unavailable"}
        self._look(3)
        expect(self._started()).to_equal([])
        expect(self._shown()["ended"]["why"]).to_equal("heater_silent")

    def test_answers_missed_now_and_then_are_not_three_in_a_row(self) -> None:
        self._wait()
        for _ in range(3):
            self.there.warm("unavailable")
            self.printer.get_print_status.return_value = TERSE
            self._look(2)
            self.there.warm("17.8")
            self.printer.get_print_status.return_value = IDLE
            self._look()
        expect(self._shown()["ended"]).to_equal(None)

    def test_whatever_goes_wrong(self) -> None:
        self._wait()
        with patch(
            "mariner.server.waiting._consider", side_effect=RuntimeError("secret")
        ):
            self._look()
        self._given_up("failed")

    def test_a_heater_that_does_not_go_off_is_said(self) -> None:
        self._wait()
        self.there.fails.add("/api/services/switch/turn_off")
        self.there.warm("40")
        self._look()
        expect(self._shown()["ended"]["heater_left_on"]).to_equal(True)

    def test_a_heater_that_was_on_already_is_left_so(self) -> None:
        heating.switch(home_assistant.set_up(), True)
        self.clock.tick(600)
        self.there.asked.clear()
        wait = self._wait()
        # For as long as it may be needed from now on.
        expect("/api/services/timer/start" in dict(self.there.told())).to_equal(True)
        said = self.client.post("/api/waiting/cancel", json={"id": wait})
        expect((said.status_code, self._heater())).to_equal((200, "on"))
        self._wait()
        self.there.warm("unavailable")
        self._look(3)
        expect(self._heater()).to_equal("on")
        self.told.clear()
        self.there.warm("17.8")
        # Unless it is too hot.
        self._wait()
        self.there.warm("36")
        self._look()
        self._given_up("too_hot")

    # -- at the last moment ---------------------------------------------------

    def _at_the_last_moment(self, happens: Any, why: str, heater: str = "off") -> None:
        self._wait()
        self._warm_enough()
        launch: Callable[..., None] = waiting._launch

        def and_then(wait: Any) -> None:
            happens()
            launch(wait)

        with patch("mariner.server.waiting._launch", side_effect=and_then):
            self._look()
        self._given_up(why, heater)

    def _reports(self, status: PrintStatus) -> Any:
        return lambda: setattr(self.printer.get_print_status, "return_value", status)

    def test_a_printer_that_is_not_known_to_be_idle(self) -> None:
        self._at_the_last_moment(self._reports(TERSE), "printer_silent")
        expect(self._started()).to_equal([])

    def test_a_printer_that_prints(self) -> None:
        self._at_the_last_moment(self._reports(PRINTING), "printing", "on")
        expect(self._started()).to_equal([])

    def test_a_file_that_was_replaced(self) -> None:
        self._at_the_last_moment(
            lambda: (self.files / "a.ctb").write_bytes(b"replaced"), "file_changed"
        )
        expect(self._started()).to_equal([])

    def test_a_file_that_is_gone(self) -> None:
        self._at_the_last_moment((self.files / "a.ctb").unlink, "file_changed")
        expect(self._started()).to_equal([])

    def _start_fails(self, error: Exception) -> Any:
        return lambda: setattr(self.printer.start_printing, "side_effect", error)

    def test_a_command_that_is_not_sent(self) -> None:
        self._at_the_last_moment(self._start_fails(CommandNotSent("")), "failed")

    def test_a_command_whose_answer_is_lost(self) -> None:
        self._at_the_last_moment(
            self._start_fails(UnexpectedPrinterResponse("")), "unsure", "on"
        )

    def test_what_was_kept_and_cannot_be_removed(self) -> None:
        self._wait()
        self._warm_enough()
        with patch(
            "mariner.server.waiting.state.remove", side_effect=state.WriteFailed("full")
        ):
            self._look()
        expect(self._started()).to_equal([])
        expect(self._shown()["ended"]["why"]).to_equal("failed")

    # -- by hand --------------------------------------------------------------

    def _cancel(self, wait: Optional[str]) -> Any:
        return self.client.post("/api/waiting/cancel", json={"id": wait})

    # -- where the file goes to the printer first ----------------------------

    def _over_the_network(self) -> Tuple[threading.Event, threading.Event]:
        """When the file is on its way, and what lets it arrive."""
        going: threading.Event
        arrives: threading.Event
        going, arrives = threading.Event(), threading.Event()

        def send(path: Any, told: Any) -> None:
            going.set()
            arrives.wait(10)
            if not told(1, 2) or self.refused:
                raise NotSent()

        self.refused = False
        self.printer.send = send
        for replaced in (
            patch("mariner.config.get_printer_link", return_value=("sdcp", "p")),
            patch("mariner.server.links.open_link", return_value=self.printer),
        ):
            self.enterContext(replaced)
        return going, arrives

    def _arrived(self) -> None:
        for thread in threading.enumerate():
            if thread.name == "file-sender":
                thread.join(10)

    def test_it_is_said_to_print_once_it_does(self) -> None:
        going, arrives = self._over_the_network()
        self._wait()
        self._warm_enough()
        self._look()
        going.wait(10)
        expect(self.told).to_equal([])
        expect(self._shown()["sending"]["file"]).to_equal("a.ctb")
        # Another one cannot be made to wait meanwhile.
        self.there.warm("17.8")
        self._refused(self._post(filename="b.ctb", warmth="wait"), "printer_not_ready")
        arrives.set()
        self._arrived()
        expect(self._started()).to_equal(["a.ctb"])
        expect(self.told).to_equal([(Event.PRINT_LAUNCHED, "a.ctb")])
        expect(self._heater()).to_equal("on")

    def test_the_heater_goes_off_if_the_printer_does_not_take_it(self) -> None:
        for by_hand in (False, True):
            printer_access.forget_everything()
            self.told.clear()
            self.there.warm("17.8")
            _, arrives = self._over_the_network()
            self.refused = True
            wait = self._wait()
            with self.subTest(by_hand=by_hand):
                if by_hand:
                    self._post(waiting=wait, warmth="ignore")
                else:
                    self._warm_enough()
                    self._look()
                arrives.set()
                self._arrived()
                expect(self._shown()["ended"]["why"]).to_equal("not_sent")
                expect(self._heater()).to_equal("off")
                expect(self.told).to_equal([(Event.PRINT_NOT_LAUNCHED, "a.ctb")])
                expect(self._started()).to_equal([])
                self._cancel(self._shown()["ended"]["id"])

    def test_a_file_a_slicer_sends_keeps_the_heater(self) -> None:
        going, arrives = self._over_the_network()
        self._wait()
        printer_access.start_print("b.ctb")
        going.wait(10)
        self.printer.get_print_status.return_value = PrintStatus(
            state=PrinterState.IDLE, receiving=True
        )
        self._look(4)
        expect(self._shown()["ended"]["why"]).to_equal("printing")
        expect(self._heater()).to_equal("on")
        self.printer.get_print_status.return_value = IDLE
        arrives.set()
        self._arrived()
        expect(self._started()).to_equal(["b.ctb"])

    def test_given_up_by_the_name_it_waited_under(self) -> None:
        # The page may not know yet that the file is on its way.
        going, arrives = self._over_the_network()
        wait = self._wait()
        self._warm_enough()
        self._look()
        going.wait(10)
        expect(self._cancel(wait).status_code).to_equal(200)
        arrives.set()
        self._arrived()
        expect(self._started()).to_equal([])
        expect(self._heater()).to_equal("off")

    def test_another_file_in_its_place_goes_by_its_own_name(self) -> None:
        going, arrives = self._over_the_network()
        self.refused = True
        wait = self._wait()
        self._post(filename="b.ctb", warmth="ignore")
        going.wait(10)
        # What waited is no more: the other one is not given up for it.
        self._refused(self._cancel(wait), "wait_over")
        expect(self._shown()["sending"]["file"]).to_equal("b.ctb")
        arrives.set()
        self._arrived()
        ended = self._shown()["ended"]
        expect((ended["file"], ended["why"])).to_equal(("b.ctb", "not_sent"))
        expect(self.told).to_equal([(Event.PRINT_NOT_LAUNCHED, "b.ctb")])

    def test_a_wait_takes_the_place_of_a_file_that_was_not_sent(self) -> None:
        _, arrives = self._over_the_network()
        arrives.set()
        self.refused = True
        self.there.warm("22")
        self._post(warmth="ignore")
        self._arrived()
        expect(self._shown()["ended"]["why"]).to_equal("not_sent")
        self.there.warm("17.8")
        self._wait()
        expect(self._shown()["ended"]).to_equal(None)

    def test_given_up_as_it_is_launched(self) -> None:
        going, arrives = self._over_the_network()
        wait: str = self._wait()
        said: List[Any] = []
        cancels: threading.Thread = threading.Thread(
            target=lambda: said.append(self._cancel(wait))
        )
        launch: Callable[..., Tuple[str, bool]] = printer_access.launch

        def slowly(*args: Any) -> Any:
            cancels.start()
            # Long enough for it to wait for its turn.
            time.sleep(0.3)
            return launch(*args)

        with patch.object(printer_access, "launch", side_effect=slowly):
            self._warm_enough()
            self._look()
        going.wait(10)
        cancels.join(10)
        arrives.set()
        self._arrived()
        expect(said[0].status_code).to_equal(200)
        expect(self._started()).to_equal([])

    def test_printed_now_then_given_up_by_the_name_it_waited_under(self) -> None:
        going, arrives = self._over_the_network()
        wait = self._wait()
        self._post(waiting=wait, warmth="ignore")
        going.wait(10)
        expect(self._cancel(wait).status_code).to_equal(200)
        arrives.set()
        self._arrived()
        expect(self._started()).to_equal([])

    def test_given_up_on_its_way_when_it_is_too_late(self) -> None:
        self._over_the_network()[1].set()
        wait: str = self._wait()
        commit: Callable[[], None] = sending.commit

        def too_late() -> None:
            commit()
            self._refused(self._cancel(wait), "wait_started")

        with patch.object(sending, "commit", side_effect=too_late):
            self._warm_enough()
            self._look()
            self._arrived()
        expect(self._started()).to_equal(["a.ctb"])

    def test_given_up_on_its_way_the_heater_goes_off(self) -> None:
        going, arrives = self._over_the_network()
        self._wait()
        self._warm_enough()
        self._look()
        going.wait(10)
        self._cancel(self._shown()["sending"]["id"])
        arrives.set()
        self._arrived()
        expect(self._heater()).to_equal("off")
        expect(self._shown()).to_equal({"waiting": None, "ended": None})
        expect(self.told).to_equal([])

    def test_giving_it_up(self) -> None:
        wait = self._wait()
        for wrong in ("other", None):
            self._refused(self._cancel(wrong), "wait_over")
        expect(self._cancel(wait).get_json()).to_equal({"waiting": None, "ended": None})
        expect(self._heater()).to_equal("off")
        self._warm_enough()
        self._look(5)
        expect((self._started(), self.told)).to_equal(([], []))
        self._refused(self._cancel(wait), "wait_over")

    def test_giving_it_up_while_it_is_looked_at(self) -> None:
        wait: str = self._wait()
        self._warm_enough()
        launch: Callable[..., None] = waiting._launch

        def and_then(which: Any) -> None:
            self._cancel(wait)
            launch(which)

        with patch("mariner.server.waiting._launch", side_effect=and_then):
            self._look()
        expect((self._started(), self.told)).to_equal(([], []))

    def test_giving_it_up_too_late(self) -> None:
        wait = self._wait()
        self._warm_enough()
        self._look()
        self._refused(self._cancel(wait), "wait_started")
        expect(self._heater()).to_equal("on")

    def test_giving_it_up_with_a_heater_that_stays_on(self) -> None:
        wait = self._wait()
        self.there.fails.add("/api/services/switch/turn_off")
        self._refused(self._cancel(wait), "wait_heater_left")
        expect(self._shown()["waiting"]).to_equal(None)

    def test_how_it_ended_is_said_until_it_was_read(self) -> None:
        self._wait()
        self.there.warm("40")
        self._look()
        ended = self._shown()["ended"]
        expect(self._cancel(ended["id"]).status_code).to_equal(200)
        expect(self._shown()["ended"]).to_equal(None)

    def test_not_waiting_any_longer(self) -> None:
        wait = self._wait()
        self._refused(self._post(waiting="other", warmth="ignore"), "wait_over")
        expect(self._started()).to_equal([])
        said = self._post(waiting=wait, warmth="ignore")
        expect(said.status_code).to_equal(200)
        expect((self._started(), self._heater())).to_equal((["a.ctb"], "on"))
        self._refused(self._post(waiting=wait, warmth="ignore"), "wait_over")
        printer_access.forget_everything()
        self._warm_enough()
        self._look(5)
        expect(self._started()).to_equal(["a.ctb"])

    def test_not_waiting_any_longer_for_another_file(self) -> None:
        wait = self._wait()
        (self.files / "a.ctb").write_bytes(b"replaced")
        self._refused(self._post(waiting=wait), "wait_file_changed")
        expect(self._started()).to_equal([])

    def test_one_at_a_time(self) -> None:
        self._wait()
        self._refused(self._post(warmth="wait", filename="b.ctb"), "already_waiting")
        expect(self._shown()["waiting"]["file"]).to_equal("a.ctb")

    def test_a_print_that_does_not_start_by_hand_ends_the_wait(self) -> None:
        self.printer.start_printing.side_effect = CommandNotSent("")
        expect(self._post(waiting=self._wait()).status_code).to_equal(500)
        self.printer.start_printing.side_effect = None
        self._given_up("failed")

    def test_a_start_by_hand_ends_what_is_said_of_the_last_wait(self) -> None:
        self._wait()
        self.there.warm("36")
        self._look()
        expect(self._shown()["ended"]["why"]).to_equal("too_hot")
        self._post(filename="b.ctb", warmth="ignore")
        expect(self._shown()["ended"]).to_equal(None)

    def test_a_print_that_may_have_started_by_hand_keeps_the_heater(self) -> None:
        self.printer.start_printing.side_effect = UnexpectedPrinterResponse("")
        self._post(waiting=self._wait())
        self.printer.start_printing.side_effect = None
        self._given_up("unsure", heater="on")

    def test_a_file_that_cannot_be_printed_takes_the_place_of_none(self) -> None:
        self._wait()
        said = self._post(filename="gone.ctb", warmth="ignore")
        self._refused(said, "file_gone", 404)
        expect(self._shown()["waiting"]["file"]).to_equal("a.ctb")

    def test_the_check_of_adhesion_is_kept_for_a_start_by_hand(self) -> None:
        said = self._post(warmth="wait", adhesion_check="true").get_json()
        with patch("mariner.server.adhesion.print_started") as adhesion:
            self._post(waiting=said["waiting"]["id"])
        adhesion.assert_called_once_with("a.ctb", True)

    def test_none_waits_while_another_print_begins(self) -> None:
        self._post(filename="b.ctb", warmth="ignore")
        self._refused(self._post(warmth="wait"), "printer_not_ready")

    def test_none_waits_right_after_another_print(self) -> None:
        self.store.start_task("b.ctb", 100)
        self.store.update_progress("b.ctb", 5, 100)
        self._refused(self._post(warmth="wait"), "printer_not_ready")
        self.store.finish_task(2)
        self._wait()

    def test_no_start_is_promised_past_the_end_of_the_wait(self) -> None:
        self._wait()
        self._look(224)
        self.there.warm("25")
        self._look()
        expect(self._shown()["waiting"]["steady_in"]).to_equal(None)

    def test_another_print_started_by_hand_takes_its_place(self) -> None:
        self._wait()
        # Asked first, and not started: the first one still waits.
        self._refused(self._post(filename="b.ctb"), "too_cold")
        expect(self._shown()["waiting"]["file"]).to_equal("a.ctb")
        self._post(filename="b.ctb", warmth="ignore")
        expect(self._shown()).to_equal({"waiting": None, "ended": None})
        expect(self._heater()).to_equal("on")
        printer_access.forget_everything()
        self._warm_enough()
        self._look(5)
        expect(self._started()).to_equal(["b.ctb"])

    # -- starting again -------------------------------------------------------

    def _starts_again(self) -> None:
        waiting.forget()
        with patch("mariner.server.waiting.threading.Thread"):
            waiting.start()

    def test_a_mariner_that_starts_again_starts_no_print(self) -> None:
        self._wait()
        self._starts_again()
        self._given_up("restarted", heater="on")
        self._starts_again()
        expect(self._shown()["ended"]).to_equal(None)

    def test_nothing_is_said_of_a_print_that_did_not_wait(self) -> None:
        self._starts_again()
        expect((self._shown()["ended"], self.told)).to_equal((None, []))

    # -- what is set up -------------------------------------------------------

    def test_without_a_heater_its_minutes_do_not_count(self) -> None:
        self._set(heater="", heater_timer="", heat_wait_minutes=5)
        self._wait()
        self._look(200)
        expect(self._shown()["ended"]).to_equal(None)

    def test_whoever_is_to_be_told_is_told(self) -> None:
        for words in home_assistant._MESSAGES.values():
            for event in (Event.PRINT_LAUNCHED, Event.PRINT_NOT_LAUNCHED):
                expect("{}" in words[event]).to_equal(True)

    def test_settings_that_make_no_sense(self) -> None:
        for changes in (
            {"warm_from": 35},
            {"warm_from": 9},
            {"warm_to": 51},
            {"warm_minutes": 0},
            {"warm_minutes": 5, "heat_wait_minutes": 5},
            {"warm_from": 22.5},
            {"wait_warm": 1},
        ):
            with self.subTest(changes):
                with self.assertRaises(home_assistant.NotValid):
                    self._set(**{**changes})
