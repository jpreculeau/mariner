import pathlib
import shutil
import tempfile
import threading
import time
from typing import (
    Any,
    Callable,
    Dict,
    List,
    Optional,
    Union,
    cast,
)
from unittest import TestCase
from unittest.mock import Mock, patch

from flask import Response
from pyexpect import expect

from mariner import config
from mariner.exceptions import PrintAlreadyRunning
from mariner.printer import PrinterState, PrintStatus
from mariner.server import (
    diagnostics,
    home_assistant,
    links,
    printer_access,
    sending,
)
from mariner.server.app import app
from mariner.server.links import sdcp
from mariner.server.links.tests.fake_sdcp import AT_REST, FakePrinter, printing
from mariner.server.providers.sdcp.bridge import PrinterBridge
from mariner.server.providers.uvtools import UVToolsProvider

HERE: pathlib.Path = pathlib.Path(__file__).parents[3] / "file_formats" / "tests"


def sdcp_class() -> Any:
    return type(links.open_link("sdcp", "x"))


START = "/api/printer/command/start_print?filename="


class SendingTest(TestCase):
    """A print asked for of the page, on a printer reached over the network."""

    def setUp(self) -> None:
        self.fake = FakePrinter()
        self.addCleanup(self.fake.stop)
        self.files = pathlib.Path(self.enterContext(tempfile.TemporaryDirectory()))
        (self.files / "parts").mkdir()
        self.file = self.files / "parts" / "stairs.ctb"
        shutil.copy(HERE / "stairs.ctb", self.file)
        port, self.told = self.fake.port, []
        self.begun = threading.Event()
        real = sdcp.SdcpPrinter
        for replaced in (
            patch("mariner.server.links.sdcp.resolve", return_value="127.0.0.1"),
            patch(
                "mariner.server.links.sdcp.SdcpPrinter",
                side_effect=lambda address: real(address, port),
            ),
            patch("mariner.server.links.sdcp.PIECE_BYTES", 100_000),
            patch(
                "mariner.server.links.sdcp.DISCOVERY_PORT",
                self.fake.naming.getsockname()[1],
            ),
            patch("mariner.server.sending.READY_EVERY_SECS", 0.05),
            patch.dict(
                config.overrides,
                {"printer_link": {"kind": "sdcp", "address": "printer.lan"}},
            ),
            patch("mariner.config.get_files_directory", return_value=self.files),
            patch("mariner.config.get_sdcp_history_enabled", return_value=False),
            patch("mariner.server.auth.let_in", return_value=True),
            patch.dict(app.config, WTF_CSRF_ENABLED=False),
            patch(
                "mariner.server.sending.home_assistant.tell",
                side_effect=lambda event, file, **_: self.told.append((event, file)),
            ),
        ):
            self.enterContext(replaced)
        for forget in (printer_access.forget_everything, sdcp.forget_mainboards):
            forget()
            self.addCleanup(forget)
        self.client = app.test_client()

    def _shown(self) -> Dict[str, Any]:
        return self.client.get("/api/waiting").get_json()

    def _sent(self) -> None:
        for thread in threading.enumerate():
            if thread.name == "file-sender":
                thread.join(10)

    def _held_up(self) -> threading.Event:
        """Have the first piece wait until this is set."""
        go: threading.Event = threading.Event()
        cls = sdcp_class()
        real: Callable[..., None] = cls.send

        def send(printer: Any, path: pathlib.Path, told: Any) -> None:
            def slowly(sent: int, size: int) -> bool:
                self.begun.set()
                go.wait(10)
                return told(sent, size)

            real(printer, path, slowly)

        self.enterContext(patch.object(cls, "send", send))
        return go

    def _starts(self) -> int:
        return sum(asked["Data"]["Cmd"] == 128 for asked in self.fake.asked)

    def test_it_is_sent_and_then_printed(self) -> None:
        said = self.client.post(START + "parts/stairs.ctb")
        expect(said.get_json()).to_equal({"success": True, "sending": True})
        self._sent()
        expect(self.fake.received).to_equal(self.file.read_bytes())
        expect(self._starts()).to_equal(1)
        expect(self._shown()).to_equal({"waiting": None, "ended": None})
        expect(self.told).to_equal([])

    def test_how_far_it_is(self) -> None:
        go = self._held_up()
        self.client.post(START + "parts/stairs.ctb")
        self.begun.wait(10)
        shown = self._shown()["sending"]
        expect(shown["file"]).to_equal("parts/stairs.ctb")
        expect(shown["size"]).to_equal(self.file.stat().st_size)
        expect(self._starts()).to_equal(0)
        # Neither another print, nor a change of the file meanwhile.
        said = self.client.post(START + "parts/stairs.ctb")
        expect(said.status_code).to_equal(409)
        expect(printer_access.usage_of(self.file)).to_equal(
            printer_access.Usage.JUST_STARTED
        )
        go.set()
        self._sent()
        expect(self._starts()).to_equal(1)

    def test_a_file_here_is_not_held_by_what_the_printer_does_not_say(self) -> None:
        # It prints from its own memory.
        free, usage = printer_access.Usage.FREE, printer_access.usage_of
        self.fake.status = printing(3, Filename="/local/elsewhere.ctb")
        expect(usage(self.file)).to_equal(free)
        # The one it is known to print keeps its name and its place.
        printer_access.forget_everything()
        self.fake.status = printing(3, Filename="/local/stairs.ctb")
        known = pathlib.Path(shutil.copy(self.file, self.files))
        expect(usage(known)).to_equal(printer_access.Usage.PRINTING)
        # Switched off.
        printer_access.forget_everything()
        with patch("mariner.server.links.sdcp.resolve", side_effect=OSError):
            expect(printer_access.read_status()[0].state).to_equal(PrinterState.CLOSED)
            expect(usage(self.file)).to_equal(free)

    def test_a_file_being_sent_is_kept_whatever_else_is_printed(self) -> None:
        shutil.copy(self.file, self.files / "other.ctb")
        go = self._held_up()
        self.client.post(START + "parts/stairs.ctb")
        self.begun.wait(10)
        other = (PrintStatus(state=PrinterState.PRINTING), "other.ctb")
        with patch.object(printer_access, "_recent_status", return_value=other):
            said = self.client.post("/api/delete_file?filename=parts/stairs.ctb")
        go.set()
        self._sent()
        expect(said.status_code).to_equal(409)
        expect(said.get_json()["code"]).to_equal("print_just_started")
        expect(self.file.exists()).to_equal(True)

    def test_where_a_watched_printer_reads_its_files_is_not_known(self) -> None:
        silent = PrintStatus(state=PrinterState.CLOSED, silent=True)
        unsaid = PrintStatus(state=PrinterState.PRINTING)
        usage = printer_access.Usage
        for kind in (links.SERIAL, "sdcp_first", "halot", "anycubic", "Serial"):
            with patch.object(config, "get_printer_link", return_value=(kind, "x")):
                for status, told in (
                    (silent, usage.PRINTER_UNREACHABLE),
                    (unsaid, usage.UNIDENTIFIED_PRINT),
                ):
                    with patch.object(
                        printer_access, "_recent_status", return_value=(status, "")
                    ):
                        expect(printer_access.usage_of(self.file)).to_equal(told)

    def test_giving_it_up(self) -> None:
        go = self._held_up()
        self.client.post(START + "parts/stairs.ctb")
        wanted = self._shown()["sending"]["id"]
        said = self.client.post("/api/waiting/cancel", json={"id": wanted})
        expect(said.status_code).to_equal(200)
        go.set()
        self._sent()
        expect(self._starts()).to_equal(0)
        expect(self._shown()).to_equal({"waiting": None, "ended": None})
        expect(self.told).to_equal([])

    TAKING_IT: Dict[str, Union[Dict[str, Union[int, str]], List[int]]] = {
        **AT_REST,
        "CurrentStatus": [2],
    }

    def _once_sent(self, status: Any) -> None:
        """Have the printer say *status* from the time it has the file."""
        cls = sdcp_class()
        real: Callable[..., None] = cls.send

        def send(printer: Any, path: pathlib.Path, told: Any) -> None:
            real(printer, path, told)
            self.fake.status = status
            self.begun.set()

        self.enterContext(patch.object(cls, "send", send))

    def test_the_printer_is_left_to_check_the_file(self) -> None:
        self._once_sent(self.TAKING_IT)
        self.client.post(START + "parts/stairs.ctb")
        self.begun.wait(10)
        time.sleep(0.2)
        expect(self._starts()).to_equal(0)
        expect("sending" in self._shown()).to_equal(True)
        self.fake.status = AT_REST
        self._sent()
        expect(self._starts()).to_equal(1)

    def test_it_can_be_given_up_while_the_printer_checks_it(self) -> None:
        self._once_sent(self.TAKING_IT)
        self.client.post(START + "parts/stairs.ctb")
        self.begun.wait(10)
        wanted = self._shown()["sending"]["id"]
        self.client.post("/api/waiting/cancel", json={"id": wanted})
        self._sent()
        expect(self._starts()).to_equal(0)
        expect(self.told).to_equal([])

    def test_a_printer_that_never_ends_checking(self) -> None:
        self._once_sent(self.TAKING_IT)
        with patch("mariner.server.sending.READY_WITHIN_SECS", 0.2):
            with self.assertLogs("mariner", "WARNING"):
                self.client.post(START + "parts/stairs.ctb")
                self._not_printed("printer_silent")
        expect(self._starts()).to_equal(0)

    def test_a_print_stopped_before_it_begins(self) -> None:
        go = self._held_up()
        self.client.post(START + "parts/stairs.ctb")
        self.begun.wait(10)
        said = self.client.post("/api/printer/command/cancel_print")
        expect(said.status_code).to_equal(200)
        # Over at once for whoever stopped it.
        expect(self._shown()).to_equal({"waiting": None, "ended": None})
        go.set()
        self._sent()
        commands = [asked["Data"]["Cmd"] for asked in self.fake.asked]
        expect(128 in commands or 130 in commands).to_equal(False)

    def test_stopping_stops_a_print_begun_at_the_printer_meanwhile(self) -> None:
        go = self._held_up()
        self.client.post(START + "parts/stairs.ctb")
        self.begun.wait(10)
        self.fake.status = printing(3)
        said = self.client.post("/api/printer/command/cancel_print")
        expect(said.status_code).to_equal(200)
        expect(130 in [asked["Data"]["Cmd"] for asked in self.fake.asked]).to_equal(
            True
        )
        go.set()
        self._sent()
        expect(self._starts()).to_equal(0)

    def test_stopping_says_so_if_the_printer_cannot_be_told(self) -> None:
        go = self._held_up()
        self.client.post(START + "parts/stairs.ctb")
        self.begun.wait(10)
        self.fake.mute = True
        with patch("mariner.server.links.sdcp.ANSWER_SECS", 0.2):
            said = self.client.post("/api/printer/command/cancel_print")
        self.fake.mute = False
        expect(said.status_code >= 500).to_equal(True)
        go.set()
        self._sent()
        expect(self._starts()).to_equal(0)

    def test_given_up_at_the_last_moment(self) -> None:
        start: Callable[..., str] = printer_access._start_now

        def given_up_first(*args: Any) -> str:
            expect(sending.give_up()).to_equal(True)
            return start(*args)

        with patch.object(printer_access, "_start_now", side_effect=given_up_first):
            self.client.post(START + "parts/stairs.ctb")
            self._sent()
        expect(self._starts()).to_equal(0)

    def test_a_stop_between_the_last_look_and_the_command(self) -> None:
        commit: Callable[[], None] = sending.commit
        stops: threading.Thread = threading.Thread(target=printer_access.stop_print)

        def then_stopped() -> None:
            commit()
            stops.start()
            # Long enough for the stop to get there first, if it could.
            time.sleep(0.5)

        with patch.object(sending, "commit", side_effect=then_stopped):
            self.client.post(START + "parts/stairs.ctb")
            self._sent()
            stops.join(10)
        commands = [asked["Data"]["Cmd"] for asked in self.fake.asked]
        expect([cmd for cmd in commands if cmd in (128, 130)]).to_equal([128, 130])

    def test_the_firmware_is_asked_of_another_printer_again(self) -> None:
        bridge = PrinterBridge()
        for version in ("V1.0.0", "V2.0.0"):
            address = f"printer-{version[1]}"
            self.enterContext(
                patch("mariner.config.get_printer_link", return_value=("sdcp", address))
            )
            # What the last one said, as its serial line leaves it.
            with patch("mariner.printer._shared_connection.firmware_version", "V0"):
                printer_access.forget_printer()
                expect(printer_access.retained_firmware_version()).to_equal(None)
            with patch.object(
                sdcp_class(), "get_firmware_version", return_value=version
            ):
                expect(bridge.firmware_version()).to_equal(version)

    def test_a_print_stopped_as_it_begins(self) -> None:
        cls = sdcp_class()
        about: threading.Event = threading.Event()
        go: threading.Event = threading.Event()
        real: Callable[..., None] = cls.start_printing

        def start(printer: Any, name: str) -> None:
            about.set()
            go.wait(10)
            real(printer, name)

        self.enterContext(patch.object(cls, "start_printing", start))
        self.client.post(START + "parts/stairs.ctb")
        about.wait(10)
        # Too late to give it up.
        wanted = sending.shown()["sending"]["id"]
        expect(sending.cancel(wanted)).to_equal(False)
        stops = threading.Thread(target=printer_access.stop_print)
        stops.start()
        go.set()
        stops.join(10)
        self._sent()
        commands = [asked["Data"]["Cmd"] for asked in self.fake.asked]
        expect([cmd for cmd in commands if cmd in (128, 130)]).to_equal([128, 130])

    def test_nothing_is_sent_when_one_was_just_started(self) -> None:
        self.client.post(START + "parts/stairs.ctb")
        self._sent()
        said = self.client.post(START + "parts/stairs.ctb")
        expect(said.get_json()["code"]).to_equal("print_just_started")

    def test_whoever_asked_to_know_is_told_and_nobody_else(self) -> None:
        for ack, why in ((0, None), (5, "failed")):
            self.fake.ack = ack
            printer_access.forget_everything()
            heard: List[Optional[str]] = []
            with self.subTest(ack):
                said = printer_access.launch("parts/stairs.ctb", when_over=heard.append)
                expect(said).to_equal(("parts/stairs.ctb", True))
                self._sent()
                expect(heard).to_equal([why])
                expect(self._shown()["ended"]).to_equal(None)
                expect(self.told).to_equal([])

    def _not_printed(self, why: str) -> None:
        self._sent()
        ended = self._shown()["ended"]
        expect(ended["why"]).to_equal(why)
        expect(ended["file"]).to_equal("parts/stairs.ctb")
        expect(self.told).to_equal(
            [(home_assistant.Event.PRINT_NOT_LAUNCHED, "parts/stairs.ctb")]
        )
        self.client.post("/api/waiting/cancel", json={"id": ended["id"]})
        expect(self._shown()).to_equal({"waiting": None, "ended": None})

    def test_a_file_the_printer_does_not_take(self) -> None:
        self.fake.refuses_after = 0
        with self.assertLogs("mariner", "WARNING"):
            self.client.post(START + "parts/stairs.ctb")
            self._not_printed("not_sent")
        expect(self._starts()).to_equal(0)

    def test_it_is_never_said_to_print_before_it_does(self) -> None:
        # Over before the answer to the page is written.
        def begin(*_: object) -> None:
            pass

        with patch("mariner.server.sending.begin", side_effect=begin):
            said = self.client.post(START + "parts/stairs.ctb")
        expect(said.get_json()).to_equal({"success": True, "sending": True})

    def test_a_print_the_printer_turns_down(self) -> None:
        self.fake.ack = 5
        with self.assertLogs("mariner", "WARNING"):
            self.client.post(START + "parts/stairs.ctb")
            self._not_printed("failed")

    def _meanwhile(self, change: Any, why: str) -> None:
        go = self._held_up()
        with self.assertLogs("mariner", "WARNING"):
            self.client.post(START + "parts/stairs.ctb")
            self.begun.wait(10)
            change()
            go.set()
            self._not_printed(why)
        expect(self._starts()).to_equal(0)

    def test_another_print_begun_meanwhile(self) -> None:
        self._meanwhile(lambda: setattr(self.fake, "status", printing(3)), "printing")

    def test_a_printer_not_at_rest_any_more(self) -> None:
        busy = {**AT_REST, "CurrentStatus": [4]}
        self._meanwhile(lambda: setattr(self.fake, "status", busy), "printer_silent")

    def test_a_file_changed_meanwhile(self) -> None:
        other = self.files / "other"
        other.write_bytes(b"another")
        self._meanwhile(lambda: other.replace(self.file), "file_changed")

    def test_a_file_cut_short_meanwhile(self) -> None:
        self._meanwhile(lambda: self.file.write_bytes(b"short"), "not_sent")

    def test_a_file_gone_meanwhile(self) -> None:
        self._meanwhile(self.file.unlink, "file_changed")

    def test_another_printer_meanwhile(self) -> None:
        link = {"kind": "sdcp", "address": "other.lan"}
        self._meanwhile(
            lambda: config.overrides.update(printer_link=link), "settings_changed"
        )

    def test_nothing_is_sent_while_it_prints(self) -> None:
        self.fake.status = printing(3)
        with self.assertRaises(PrintAlreadyRunning):
            printer_access.start_print("parts/stairs.ctb")
        expect(self.fake.pieces).to_equal([])

    def _status(self) -> Dict[str, Any]:
        return self.client.get("/api/print_status").get_json()

    def test_the_layer_is_the_one_it_tells(self) -> None:
        self.client.post(START + "parts/stairs.ctb")
        self._sent()
        self.fake.status = printing(3, Filename="stairs.ctb", CurrentLayer=101)
        status = self._status()
        expect(status["selected_file"]).to_equal("parts/stairs.ctb")
        expect(status["current_layer"]).to_equal(101)
        expect(status["progress"]).to_equal(25.0)
        expect(status["layer_count"]).to_equal(400)

    def test_the_folder_of_the_file_outlasts_a_restart(self) -> None:
        self.fake.status = printing(3, Filename="stairs.ctb")
        history = Mock()
        history.store.open_print.return_value = ("parts/stairs.ctb", 3)
        with patch(
            "mariner.server.providers.sdcp.history.recorder", return_value=history
        ):
            expect(printer_access.read_status()[1]).to_equal("parts/stairs.ctb")
            history.store.open_print.return_value = ("parts/other.ctb", 3)
            expect(printer_access.read_status()[1]).to_equal("stairs.ctb")

    def test_slicers_are_told_the_layer_too(self) -> None:
        self.fake.status = printing(3, Filename="parts/stairs.ctb", CurrentLayer=201)
        shutil.copy(self.file, self.files / "stairs.ctb")
        with app.app_context():
            said = cast(Response, UVToolsProvider()._print_status())
            expect(said.get_json()["progress"]).to_equal(50.0)
        told = PrinterBridge().snapshot_status()["PrintInfo"]
        expect((told["CurrentLayer"], told["TotalLayer"])).to_equal((201, 400))

    def test_the_diagnostics_say_which_way(self) -> None:
        said = diagnostics._printer()
        expect((said["port"], said["port_state"])).to_equal(("sdcp", "network"))

    def test_the_layer_of_a_file_that_is_not_here(self) -> None:
        self.fake.status = printing(3, CurrentLayer=101)
        status = self._status()
        expect((status["current_layer"], status["progress"])).to_equal((101, 25.0))
        for odd in (0, 401):
            self.fake.status = printing(3, CurrentLayer=odd)
            printer_access.forget_status()
            with self.subTest(odd):
                expect(self._status().get("current_layer")).to_equal(None)


class LinkTest(TestCase):
    def test_what_is_kept(self) -> None:
        expect(links.checked({"kind": "sdcp", "address": " p.lan "})).to_equal(
            {"kind": "sdcp", "address": "p.lan"}
        )
        expect(links.checked({"kind": "serial", "address": "x"})).to_equal(
            {"kind": "serial", "address": ""}
        )

    def test_what_is_not(self) -> None:
        for given in (
            None,
            {"kind": "sdcp"},
            {"kind": "ftp", "address": "a"},
            {"kind": [], "address": "a"},
            {"kind": "sdcp", "address": 3},
            {"kind": "sdcp", "address": ""},
            {"kind": "sdcp", "address": "a/b"},
            {"kind": "sdcp", "address": "a:80"},
            {"kind": "sdcp", "address": "me@a"},
            {"kind": "sdcp", "address": "a\nb"},
            {"kind": "sdcp", "address": "a" * 254},
            {"kind": "sdcp", "address": "192.168.1..50"},
            {"kind": "sdcp", "address": ".local"},
        ):
            with self.subTest(given), self.assertRaises(links.NotALink):
                links.checked(given)

    def test_a_kind_nobody_knows_is_a_printer_that_does_not_answer(self) -> None:
        printer_access.forget_everything()
        self.addCleanup(printer_access.forget_everything)
        there: Dict[str, Optional[str]] = {"kind": "ftp", "address": "a"}
        with patch.dict(config.overrides, {"printer_link": there}):
            with self.assertLogs("mariner", "WARNING"):
                status, _ = printer_access.read_status()
        expect(status.state).to_equal(PrinterState.CLOSED)
