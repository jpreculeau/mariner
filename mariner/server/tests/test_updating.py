import json
import pathlib
import subprocess
import tempfile
import time
from typing import Any, List, Optional
from unittest import TestCase
from unittest.mock import Mock, patch

from pyexpect import expect

from mariner.exceptions import UnexpectedPrinterResponse, UpdateUnderWay
from mariner.printer import PrinterState, PrintStatus
from mariner.server import printer_access, state, updating
from mariner.server.app import app
from mariner.tests.folders import remove_tree
from mariner.tests.logs import expect_warnings

IDLE = PrintStatus(state=PrinterState.IDLE, counters_seen=True)
PRINTING = PrintStatus(state=PrinterState.PRINTING, counters_seen=True)
START = ["systemctl", "--no-ask-password", "--no-block", "start"]


class UpdatingTest(TestCase):
    def setUp(self) -> None:
        self.warned = expect_warnings(self, "mariner.server.updating")
        base = pathlib.Path(tempfile.mkdtemp(prefix="mariner-updating-"))
        self.addCleanup(remove_tree, base)
        for name in ("keys", "state", "files"):
            (base / name).mkdir()
        (base / "keys" / "one.pem").touch()
        (base / "update").touch()
        (base / "files" / "a.ctb").touch()
        self.told = base / "told"
        self.status: Any = IDLE
        self.ran: List[List[str]] = []
        self.done = subprocess.CompletedProcess([], 0, b"", b"")
        # What systemd says of the two services.
        self.active = b"activating\ninactive\n"
        self.waits: Optional[str] = None
        self.heats = False
        for patched in (
            patch(
                "mariner.config.get_state_directory", return_value=str(base / "state")
            ),
            patch("mariner.config.get_files_directory", return_value=base / "files"),
            patch("mariner.server.auth.let_in", return_value=True),
            patch.dict(app.config, WTF_CSRF_ENABLED=False),
            patch.object(updating, "PROGRAM", base / "update"),
            patch.object(updating, "KEYS", base / "keys"),
            patch.object(updating, "TOLD", self.told),
            patch.object(updating, "ANSWERED_IN", base / "state"),
            patch.object(updating, "LOOK_EVERY_SECS", 0.01),
            patch.object(updating, "STARTS_WITHIN_SECS", 0.2),
            patch.object(updating, "AT_WORK_EVERY_SECS", 0.02),
            patch.object(updating.subprocess, "run", self._run),
            patch.object(updating.printer_access, "read_status", self._read_status),
            patch.object(
                updating.waiting,
                "shown",
                lambda: {"waiting": self.waits, "ended": None},
            ),
            patch.object(updating.heating, "in_use", lambda: self.heats),
            patch.object(updating.heating, "is_wanted", lambda: self.heats),
        ):
            patched.start()
            self.addCleanup(patched.stop)
        state.forget()
        self.addCleanup(state.forget)
        printer_access.forget_everything()
        self.addCleanup(printer_access.forget_everything)
        self.client = app.test_client()

    def _run(self, command: List[str], **_: Any) -> Any:
        if command[:2] == ["systemctl", "is-active"]:
            expect(command[2:]).to_equal(
                ["mariner3d-update.service", "mariner3d-update-resume.service"]
            )
            return subprocess.CompletedProcess(command, 3, self.active, b"")
        self.ran.append(command)
        return self.done

    def _read_status(self) -> Any:
        if self.status is None:
            raise UnexpectedPrinterResponse("")
        return self.status, ""

    def _tell(self, phase: str, asked: str = "", version: str = "2.1.0") -> None:
        beside = self.told.with_name("beside")
        said = {"phase": phase, "version": version, "asked": asked}
        beside.write_text(json.dumps(said))
        beside.replace(self.told)

    def _until(self, holds: Any) -> None:
        gives_up_at = time.monotonic() + 5
        while not holds() and time.monotonic() < gives_up_at:
            time.sleep(0.01)
        expect(bool(holds())).to_equal(True)

    def _install(self) -> Any:
        return self.client.post("/api/update/install")

    def test_from_the_button_to_the_end(self) -> None:
        expect(self._install().get_json()["under_way"]).to_equal(True)
        expect(self.ran).to_equal([[*START, "mariner3d-update.service"]])
        # No print begins meanwhile, whoever asks.
        with self.assertRaises(UpdateUnderWay):
            printer_access.start_print("a.ctb")
        answer = self.client.post("/api/printer/command/start_print?filename=a.ctb")
        expect((answer.status_code, answer.get_json()["code"])).to_equal(
            (409, "update_under_way")
        )
        expect(self._install().get_json()["code"]).to_equal("update_under_way")
        self._tell("fetching")
        time.sleep(0.05)
        expect(state.read("update-answer")).to_equal(None)
        self._tell("asking", "abc")
        self._until(lambda: state.read("update-answer") == b"rest abc")
        self._tell("untrusted")
        self._until(lambda: not printer_access.held_back())
        shown = self.client.get("/api/update").get_json()
        expect(shown).to_equal(
            {
                "possible": True,
                "under_way": False,
                "phase": "untrusted",
                "version": "2.1.0",
            }
        )

    def test_the_rest_is_looked_at_again_when_it_is_asked(self) -> None:
        self._install()
        self.status = PRINTING
        self._tell("asking", "abc")
        time.sleep(0.1)
        expect(state.read("update-answer")).to_equal(None)
        # Over a moment later: it is said then.
        self.status = IDLE
        self._until(lambda: state.read("update-answer") == b"rest abc")
        self._tell("done")
        self._until(lambda: not printer_access.held_back())

    def test_not_now(self) -> None:
        def refused(code: str) -> None:
            answer = self._install()
            expect((answer.status_code, answer.get_json()["code"])).to_equal(
                (409, code)
            )
            expect(printer_access.held_back()).to_equal(False)

        self.status = PRINTING
        refused("update_printing")
        for unclear in (
            None,
            PrintStatus(state=PrinterState.IDLE),
            PrintStatus(state=PrinterState.CLOSED, silent=True),
        ):
            self.status = unclear
            refused("update_printer_silent")
        self.status = IDLE
        self.heats = True
        refused("update_heater_on")
        self.heats, self.waits = False, "a.ctb"
        refused("update_print_waiting")
        self.waits = None
        with patch.object(updating.sending, "path_under_way", return_value="a"):
            refused("update_print_waiting")
        with patch.object(
            updating.printer_access, "file_just_started", return_value="a.ctb"
        ):
            refused("update_printing")
        (updating.KEYS / "one.pem").unlink()
        refused("update_not_possible")
        expect(self.ran).to_equal([])

    def test_a_service_that_does_not_start(self) -> None:
        self.done = subprocess.CompletedProcess([], 1, b"", b"Access denied")
        expect(self._install().get_json()["code"]).to_equal("update_not_started")
        expect(printer_access.held_back()).to_equal(False)
        self.done = subprocess.CompletedProcess([], 0, b"", b"")
        # Accepted, and nothing comes of it: what was told is of another time.
        self._tell("asking", "old")
        self._install()
        self._until(lambda: not printer_access.held_back())
        expect(state.read("update-answer")).to_equal(None)

    def test_started_again_on_the_new_version_it_says_so(self) -> None:
        updating.say_up()
        self._tell("done", "abc")
        updating.say_up()
        expect(state.read("update-answer")).to_equal(None)
        self._tell("checking", "abc")
        updating.say_up()
        expect(state.read("update-answer")).to_equal(b"up abc")

    def test_started_again_in_the_middle_it_still_holds_prints_back(self) -> None:
        updating.take_up()
        self._tell("done")
        updating.take_up()
        expect(printer_access.held_back()).to_equal(False)
        self._tell("checking", "abc")
        updating.take_up()
        with self.assertRaises(UpdateUnderWay):
            printer_access.start_print("a.ctb")
        self._tell("done")
        self._until(lambda: not printer_access.held_back())

    def test_what_a_power_cut_leaves_said_is_not_believed(self) -> None:
        for phase, shown in (
            ("looking", "failed"),
            ("fetching", "failed"),
            ("asking", "failed"),
            ("installing", "interrupted"),
            ("checking", "interrupted"),
            ("undoing", "interrupted"),
        ):
            self._tell(phase, "abc")
            self.active = b"inactive\nactivating\n"
            answer = self.client.get("/api/update").get_json()
            expect((answer["under_way"], answer["phase"])).to_equal((True, phase))
            self.active = b"inactive\ninactive\n"
            answer = self.client.get("/api/update").get_json()
            expect((answer["under_way"], answer["phase"])).to_equal((False, shown))
            updating.take_up()
            expect(printer_access.held_back()).to_equal(False)

    def test_a_service_is_at_work_unless_systemd_says_it_is_not(self) -> None:
        for said, at_work in (
            (b"active\n", True),
            (b"inactive\ndeactivating\n", True),
            (b"failed\ninactive\n", False),
            # Nothing said: prints are held back rather than begun too soon.
            (b"", True),
        ):
            self.active = said
            expect((said, updating._is_at_work())).to_equal((said, at_work))
        with patch.object(updating.subprocess, "run", Mock(side_effect=OSError())):
            expect(updating._is_at_work()).to_equal(True)

    def test_not_where_its_answers_are_not_looked_for(self) -> None:
        with patch.object(updating, "ANSWERED_IN", pathlib.Path("/elsewhere")):
            expect(self.client.get("/api/update").get_json()["possible"]).to_equal(
                False
            )

    def test_one_looks_at_a_time(self) -> None:
        with updating._looking:
            answer = self.client.post("/api/update/check")
        expect((answer.status_code, answer.get_json()["code"])).to_equal(
            (409, "update_looking")
        )
        expect(self.ran).to_equal([])
        self.done = subprocess.CompletedProcess([], 0, b"none\n", b"")
        for _ in range(2):
            answer = self.client.post("/api/update/check")
            expect(answer.get_json()).to_equal({"available": None})

    def test_a_service_that_is_stopped_holds_nothing_back(self) -> None:
        self._install()
        self._tell("fetching")
        time.sleep(0.1)
        expect(printer_access.held_back()).to_equal(True)
        self.active = b"failed\ninactive\n"
        self._until(lambda: not printer_access.held_back())

    def test_looking_for_a_newer_version(self) -> None:
        def looked(code: int, said: bytes) -> Any:
            self.done = subprocess.CompletedProcess([], code, said, b"")
            return self.client.post("/api/update/check").get_json()

        expect(looked(0, b"available 2.1.0\n")).to_equal({"available": "2.1.0"})
        expect(looked(0, b"none\n")).to_equal({"available": None})
        expect(looked(1, b"untrusted\n")["code"]).to_equal("update_untrusted")
        for said in (b"unreachable\n", b"", b"\xff"):
            expect(looked(1, said)["code"]).to_equal("update_unreachable")
        with patch.object(updating.subprocess, "run", Mock(side_effect=OSError())):
            expect(looked(0, b"")["code"]).to_equal("update_unreachable")
        self.ran.clear()
        (updating.KEYS / "one.pem").unlink()
        expect(looked(0, b"none\n")["code"]).to_equal("update_not_possible")
        expect(self.ran).to_equal([])

    def test_from_the_local_network_alone(self) -> None:
        with patch.object(updating.provenance, "is_local", return_value=False):
            for what in ("check", "install"):
                answer = self.client.post(f"/api/update/{what}")
                expect(answer.status_code).to_equal(403)
        expect(self.ran).to_equal([])

    def test_what_the_service_tells_may_be_anything(self) -> None:
        for said in (b"", b"{", b"[]", b'{"phase": 3}', b"\xff"):
            self.told.write_bytes(said)
            answer = self.client.get("/api/update")
            expect(answer.status_code).to_equal(200)
            updating.say_up()
