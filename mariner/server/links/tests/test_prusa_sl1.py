import pathlib
import tempfile
from typing import Any, Callable, List
from unittest import TestCase
from unittest.mock import Mock, patch

from pyexpect import expect

from mariner.exceptions import (
    CommandNotSent,
    FileNotSelected,
    PausedCannotStop,
    PrinterBusy,
    UnexpectedPrinterResponse,
)
from mariner.file_formats import SlicedModelFile
from mariner.file_formats.sl1 import SL1File
from mariner.file_formats.utils import get_file_format
from mariner.printer import PrinterState, PrintStatus
from mariner.server import api, links
from mariner.server.links import NotSent, plain_http, prusa_sl1
from mariner.server.links.tests.fake_sl1 import FakeSl1

KEY = "s3cret key"


class PrusaSl1Test(TestCase):
    def setUp(self) -> None:
        self.fake = FakeSl1(self, KEY)
        for replaced in (
            patch.object(plain_http, "resolve", return_value="127.0.0.1"),
            patch.object(prusa_sl1, "BEGINS_WITHIN_SECS", 0.2),
            patch.object(prusa_sl1, "KNOWN_WITHIN_SECS", 0.2),
            patch.object(prusa_sl1, "_LOOKS_EVERY_SECS", 0.05),
        ):
            self.enterContext(replaced)
        prusa_sl1.forget_everything()
        self.addCleanup(prusa_sl1.forget_everything)
        self.printer = self._printer()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = pathlib.Path(folder.name) / "Modèle 1 & 2.sl1"
        self.file.write_bytes(bytes(range(256)) * 4000)

    def _printer(self, password: str = KEY) -> prusa_sl1.PrusaSl1Printer:
        with patch("mariner.config.get_printer_link_password", return_value=password):
            return prusa_sl1.PrusaSl1Printer("printer", self.fake.port)

    def _state(self, state: str, **job: Any) -> Any:
        self.fake.state, self.fake.job = state, job or None
        said = self.printer.get_print_status()
        return said.state, said.counters_seen, said.layer, said.layer_count

    def test_what_it_does(self) -> None:
        idle, busy = PrinterState.IDLE, PrinterState.PRINTING
        for state in ("Ready", "Finished", "Stopped"):
            expect(self._state(state)).to_equal((idle, True, None, None))
        # Not surely at rest: no print is started then.
        for state in ("Busy", "Error", "ready", "Something new"):
            expect(self._state(state)).to_equal((idle, False, None, None))
        expect(self._state("Selected", id=1)).to_equal((idle, False, None, None))
        expect(self._state("Printing", id=7, current_layer=2)).to_equal(
            (busy, True, 2, 3)
        )
        expect(self.printer.get_selected_file()).to_equal("stairs.sl1")
        expect(self._state("Busy", id=7, current_layer=2)).to_equal((busy, True, 2, 3))
        for state in ("Pour in resin", "Feed me"):
            expect(self._state(state, id=7, current_layer=3)).to_equal(
                (PrinterState.PAUSED, True, 3, 3)
            )
        # What does not change is asked for once a print.
        expect(self.fake.asked.count("GET /api/v1/job")).to_equal(1)
        self.fake.file, self.fake.layers = {"name": "a\nb"}, 0
        # The layer is told all the same: the file may be known here.
        expect(self._state("Printing", id=8, current_layer=2)).to_equal(
            (busy, True, 2, None)
        )
        expect(self.printer.get_selected_file()).to_equal("")

    def test_what_is_not_clear_is_no_answer(self) -> None:
        self.fake.state = 3  # type: ignore[assignment]
        with self.assertRaises(UnexpectedPrinterResponse):
            self.printer.get_print_status()

    def test_the_password_is_proved_and_never_told(self) -> None:
        for _ in range(3):
            self.printer.get_print_status()
        # Asked for a proof once: it is good for a while.
        expect(self.fake.shut_out).to_equal(1)
        expect(self.fake.uses).to_equal(["00000001", "00000002", "00000003"])
        expect(any("s3cret" in seen for seen in self.fake.seen)).to_equal(False)

    def test_a_wrong_password_is_not_tried_again_and_again(self) -> None:
        for password in ("wrong", ""):
            prusa_sl1.forget_everything()
            self.fake.shut_out = 0
            with self.assertLogs("mariner", "WARNING") as logs:
                for _ in range(3):
                    with self.assertRaises(UnexpectedPrinterResponse):
                        self._printer(password).get_print_status()
            expect(len(logs.output)).to_equal(1)
            expect(self.fake.shut_out <= 2).to_equal(True)
            # Another one is tried at once.
            self._printer().get_print_status()

    def test_the_password_itself_is_given_to_nobody(self) -> None:
        for asked in (
            'Basic realm="x"',
            'Basic realm="x", nonce="y"',
            'Digest realm="x"',
            'Digest realm="x", nonce="y", algorithm=SHA-256',
            "",
        ):
            prusa_sl1.forget_everything()
            self.fake.ask_for = asked
            self.fake.seen.clear()
            with self.subTest(asked), self.assertLogs("mariner", "WARNING"):
                with self.assertRaises(UnexpectedPrinterResponse):
                    self._printer().get_print_status()
            expect(self.fake.seen).to_equal([""])

    def test_without_a_password(self) -> None:
        self.fake.password = ""
        expect(self._printer("").get_firmware_version()).to_equal("1.9.0")

    def test_sending_and_printing(self) -> None:
        self.printer.send(self.file, lambda *_: True)
        expect(self.fake.files).to_equal({self.file.name: self.file.read_bytes()})
        expect(self.fake.overwrites).to_equal(["?1"])
        self.printer.start_printing("parts/" + self.file.name)
        # It waits for its resin.
        expect(self.printer.get_print_status().state).to_equal(PrinterState.PAUSED)
        expect(self.printer.get_selected_file()).to_equal(self.file.name)

    def test_not_sent(self) -> None:
        def not_sent(told: Any = lambda *_: True) -> None:
            with self.assertRaises(NotSent):
                self.printer.send(self.file, told)

        not_sent(lambda sent, size: sent < 300_000)
        expect(self.fake.files).to_equal({})
        real = self.fake.files

        class Loses(dict):  # type: ignore[type-arg]
            def __setitem__(self, name: str, content: bytes) -> None:
                super().__setitem__(name, content[:-1])

        self.fake.files = Loses()
        with self.assertLogs("mariner", "WARNING"):
            not_sent()
        self.fake.files = real
        self.fake.password = "changed"
        with self.assertLogs("mariner", "WARNING"):
            not_sent()

    def test_a_print_it_turns_down(self) -> None:
        with self.assertRaises(FileNotSelected):
            self.printer.start_printing("other.sl1")
        with self.assertRaises(ValueError):
            self.printer.start_printing("a'b.sl1")
        self.printer.send(self.file, lambda *_: True)
        self.fake.start_status = 409
        with self.assertRaises(FileNotSelected):
            self.printer.start_printing(self.file.name)
        # What it answers when it is not calibrated.
        self.fake.start_status = 500
        with self.assertRaises(FileNotSelected):
            self.printer.start_printing(self.file.name)
        for status, state in ((500, "Busy"), (504, "Ready")):
            self.fake.start_status, self.fake.state = status, state
            with self.assertRaises(UnexpectedPrinterResponse) as raised:
                self.printer.start_printing(self.file.name)
            expect(isinstance(raised.exception, FileNotSelected)).to_equal(False)
        self.fake.start_status, self.fake.begins = 204, False
        with self.assertRaises(UnexpectedPrinterResponse):
            self.printer.start_printing(self.file.name)

    def test_an_answer_lost_as_it_begins(self) -> None:
        self.printer.send(self.file, lambda *_: True)
        real: Callable[[], object] = self.printer.get_print_status
        lost: List[UnexpectedPrinterResponse] = [UnexpectedPrinterResponse("")]

        def status() -> Any:
            if lost:
                raise lost.pop()
            return real()

        with patch.object(self.printer, "get_print_status", status):
            self.printer.start_printing(self.file.name)
        expect(lost).to_equal([])

    def test_a_paused_print_is_not_stopped(self) -> None:
        self.fake.state, self.fake.job = "Printing", {"id": 12}
        self.printer.pause_printing()
        with self.assertRaises(PausedCannotStop) as raised:
            self.printer.stop_printing()
        expect(raised.exception.get_http_status()).to_equal(409)
        expect(self.fake.state).to_equal("Feed me")
        # Nor is one that sees to something else, for now.
        self.fake.state = "Busy"
        with self.assertRaises(PrinterBusy):
            self.printer.stop_printing()
        # The first time it waits for resin, it is.
        self.fake.state = "Pour in resin"
        self.printer.stop_printing()
        expect(self.fake.state).to_equal("Stopped")

    def test_the_print_it_tells_of_is_the_one_asked_about(self) -> None:
        real: Callable[[str, str], object] = self.printer._ask

        def ask(method: str, path: str) -> Any:
            if path == "/api/v1/job":
                self.fake.job = {"id": 8}
            return real(method, path)

        with patch.object(self.printer, "_ask", ask):
            expect(self._state("Printing", id=7, current_layer=2)[2:]).to_equal(
                (2, None)
            )
        expect(self.printer.get_selected_file()).to_equal("")

    def test_a_firmware_that_does_not_tell_its_layers(self) -> None:
        self.fake.layers = None
        for _ in range(3):
            expect(
                self._state("Printing", id=7, current_layer=150, progress=50)
            ).to_equal((PrinterState.PRINTING, True, 150, None))
        expect(self.printer.get_selected_file()).to_equal("stairs.sl1")
        expect(self.fake.asked.count("GET /api/job")).to_equal(1)
        status = self.printer.get_print_status()
        expect(status.percent).to_equal(50.0)
        # The file is not known here either: what is told is shown.
        with patch("mariner.server.api.recorder", return_value=None), patch(
            "mariner.server.api._read_selected_file", return_value=None
        ):
            expect(api.note_status(status, "stairs.sl1")).to_equal(
                (50.0, {"current_layer": 150})
            )

    def test_how_far_a_print_is_told_to_be(self) -> None:
        def told(**status: Any) -> Any:
            with patch("mariner.server.api.recorder", return_value=None), patch(
                "mariner.server.api._read_selected_file", return_value=None
            ):
                shown = PrintStatus(state=PrinterState.PRINTING, **status)
                return api.note_status(shown, "usb.sl1")

        expect(told()).to_equal((0.0, {"progress_unknown": True}))
        expect(told(layer=3)).to_equal(
            (0.0, {"progress_unknown": True, "current_layer": 3})
        )
        # The beginning is known.
        expect(told(percent=0.0)).to_equal((0.0, {}))
        expect(told(layer=0, layer_count=300)).to_equal((0.0, {}))
        # A layer that cannot be is not told.
        for unsaid in ({"layer": 0}, {"layer_count": 300}):
            expect(told(**unsaid)).to_equal((0.0, {"progress_unknown": True}))
        expect(told(layer=301, layer_count=300)).to_equal(
            (0.0, {"progress_unknown": True})
        )
        expect(told(current_byte=0, total_bytes=9)).to_equal((0.0, {}))
        expect(told(current_byte=3, total_bytes=12)).to_equal((25.0, {}))

    def test_a_file_that_is_here_does_not_stand_for_what_is_not_told(self) -> None:
        # Without a layer nor bytes, its first layer would be shown, and an
        # end counted from there.
        here = Mock(spec=SlicedModelFile)
        with patch("mariner.server.api.recorder", return_value=None), patch(
            "mariner.server.api._read_selected_file", return_value=here
        ):
            shown = PrintStatus(state=PrinterState.PRINTING, percent=42.0)
            expect(api.note_status(shown, "a.sl1")).to_equal((42.0, {}))

    def test_what_it_prints(self) -> None:
        with patch("mariner.config.get_printer_link", return_value=("prusa_sl1", "")):
            expect(links.printed_extensions()).to_equal({".sl1", ".sl1s"})
        expect(get_file_format("a.sl1s")).to_equal(SL1File)

    def test_commands_are_for_the_print_under_way(self) -> None:
        for command in (
            self.printer.pause_printing,
            self.printer.resume_printing,
            self.printer.stop_printing,
            self.printer.reboot,
        ):
            with self.assertRaises(CommandNotSent):
                command()
        self.fake.state, self.fake.job = "Printing", {"id": 12}
        self.fake.asked.clear()
        self.printer.pause_printing()
        self.printer.resume_printing()
        self.printer.stop_printing()
        expect([one for one in self.fake.asked if "status" not in one]).to_equal(
            [
                "PUT /api/v1/job/12/pause",
                "PUT /api/v1/job/12/resume",
                "DELETE /api/v1/job/12",
            ]
        )
        expect(self.printer.get_print_status().state).to_equal(PrinterState.IDLE)
