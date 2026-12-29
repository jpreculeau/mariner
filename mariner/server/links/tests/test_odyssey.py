import errno
import os
import pathlib
import shutil
import tempfile
import threading
import time
from typing import Any, Dict, List
from unittest import TestCase
from unittest.mock import patch

from pyexpect import expect

from mariner.exceptions import (
    CommandNotSent,
    FileNotSelected,
    UnexpectedPrinterResponse,
)
from mariner.file_formats.tests.test_sl1 import write_sl1
from mariner.printer import PrinterState
from mariner.server import files, links, printer_access
from mariner.server.app import app
from mariner.server.links import NotAPrinterAddress, NotSent, odyssey, plain_http
from mariner.server.links.tests.fake_odyssey import IDLE, FakeOdyssey, printing


class OdysseyTest(TestCase):
    def setUp(self) -> None:
        self.fake = FakeOdyssey(self)
        for replaced in (
            patch.object(plain_http, "resolve", return_value="127.0.0.1"),
            patch.object(odyssey, "PORT", self.fake.port),
            patch.object(odyssey, "BEGINS_WITHIN_SECS", 0.2),
            patch.object(odyssey, "_LOOKS_EVERY_SECS", 0.05),
        ):
            self.enterContext(replaced)
        self.printer = odyssey.OdysseyPrinter("printer", self.fake.port)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = pathlib.Path(folder.name) / "Modèle 1 & 2.sl1"
        self.file.write_bytes(bytes(range(256)) * 4000)

    def _state(self, told: Dict[str, Any]) -> Any:
        self.fake.status = told
        status = self.printer.get_print_status()
        return status.state, status.layer, status.layer_count

    def test_what_it_does(self) -> None:
        idle, busy, paused = (
            PrinterState.IDLE,
            PrinterState.PRINTING,
            PrinterState.PAUSED,
        )
        expect(self._state(IDLE)).to_equal((idle, None, None))
        expect(self.printer.get_print_status().counters_seen).to_equal(True)
        expect(self._state(printing())).to_equal((busy, 1, 3))
        expect(self.printer.get_selected_file()).to_equal("stairs.sl1")
        expect(self._state(printing(layer=2, paused=True))).to_equal((paused, 3, 3))
        # The last one is over, and the print not quite.
        expect(self._state(printing(layer=3))).to_equal((busy, 3, 3))
        expect(self._state(printing(print_data=None))).to_equal((busy, None, None))
        expect(self.printer.get_selected_file()).to_equal("")

    def test_switched_off(self) -> None:
        self.fake.status = {**IDLE, "status": "Shutdown"}
        status = self.printer.get_print_status()
        expect((status.state, status.silent)).to_equal((PrinterState.CLOSED, True))
        with patch.object(plain_http, "resolve", return_value="127.0.0.2"):
            status = odyssey.OdysseyPrinter("x", 1).get_print_status()
        expect((status.state, status.silent)).to_equal((PrinterState.CLOSED, True))

    def test_what_is_not_clear_is_no_answer(self) -> None:
        for wrong in (
            {},
            {"status": "idle"},
            {"status": ["Idle"]},
            printing(paused=None),
            printing(paused="no"),
        ):
            self.fake.status = wrong
            with self.subTest(wrong), self.assertRaises(UnexpectedPrinterResponse):
                self.printer.get_print_status()

    def test_odd_layers_and_names_are_none(self) -> None:
        for layer in (True, -1, 10**30, "1", 1.0, None):
            with self.subTest(layer):
                expect(self._state(printing(layer=layer))[1:]).to_equal((None, None))
        for name in ("a\nb", "a" * 256):
            self.fake.status = printing(name)
            self.printer.get_print_status()
            expect(self.printer.get_selected_file()).to_equal("")

    def test_answers_that_are_none(self) -> None:
        good = b'{"status": "Idle"}'
        for answer in (
            (500, {}, good),
            (200, {}, b"["),
            (200, {}, b"[]"),
            (200, {}, b"[" * 100_000),
            (200, {}, good + b" " * plain_http.MOST_BYTES),
            (200, {"Content-Length": "500"}, good),
            (200, {"Transfer-Encoding": "chunked"}, b"-5\r\n" + good),
            # Not followed, wherever it leads.
            (302, {"Location": "/version"}, good),
        ):
            self.fake.answer = answer
            with self.subTest(answer[:2]), patch.object(
                plain_http, "ANSWER_SECS", 0.5
            ), self.assertRaises(UnexpectedPrinterResponse):
                self.printer.get_print_status()
        expect(self.fake.asked).to_equal([])

    def test_an_answer_byte_by_byte_is_cut(self) -> None:
        self.fake.pause_secs = 0.05
        began = time.monotonic()
        with patch.object(plain_http, "ANSWER_SECS", 0.3):
            with self.assertRaises(UnexpectedPrinterResponse):
                self.printer.get_print_status()
        expect(time.monotonic() - began < 2).to_equal(True)

    def test_an_answer_that_was_cut_is_none_even_if_it_looks_whole(self) -> None:
        self.fake.pause_secs = 0.01
        self.fake.answer = (
            200,
            {"Content-Length": ""},
            b'{"status": "Idle"}' + b" " * 1000,
        )
        with patch.object(plain_http, "ANSWER_SECS", 0.5):
            with self.assertRaises(UnexpectedPrinterResponse):
                self.printer.get_print_status()

    def test_commands(self) -> None:
        self.fake.status = printing()
        self.printer.pause_printing()
        expect(self._state(self.fake.status)[0]).to_equal(PrinterState.PAUSED)
        self.printer.resume_printing()
        expect(self._state(self.fake.status)[0]).to_equal(PrinterState.PRINTING)
        self.printer.stop_printing()
        expect(self.fake.status).to_equal(IDLE)
        expect(self.fake.asked).to_equal(
            ["/print/pause", "/print/resume", "/print/cancel"]
        )
        expect(self.printer.get_firmware_version()).to_equal("1.2.3")
        with self.assertRaises(CommandNotSent):
            self.printer.reboot()

    def test_a_command_it_does_not_obey(self) -> None:
        self.fake.answer = (500, {}, b"")
        for command in (
            self.printer.pause_printing,
            self.printer.resume_printing,
            self.printer.stop_printing,
        ):
            with self.assertRaises(UnexpectedPrinterResponse):
                command()

    def test_sending_and_printing(self) -> None:
        went: List[int] = []

        def told(sent: int, size: int) -> bool:
            went.append(sent)
            return True

        self.printer.send(self.file, told)
        expect(self.fake.files).to_equal({self.file.name: self.file.read_bytes()})
        expect(went == sorted(went) and len(went) > 3).to_equal(True)
        self.printer.start_printing("parts/" + self.file.name)
        expect(self.printer.get_print_status().state).to_equal(PrinterState.PRINTING)
        expect(self.printer.get_selected_file()).to_equal(self.file.name)

    def test_a_file_it_does_not_have(self) -> None:
        with self.assertRaises(FileNotSelected):
            self.printer.start_printing("other.sl1")
        with self.assertRaises(ValueError):
            self.printer.start_printing("a'b.sl1")

    def test_an_answer_lost_as_it_begins(self) -> None:
        self.printer.send(self.file, lambda *_: True)
        self.fake.unclear = 1
        self.printer.start_printing(self.file.name)
        expect(self.fake.unclear).to_equal(0)
        expect(self.fake.asked.count("/print/start")).to_equal(1)

    def test_whether_it_begins_is_not_known(self) -> None:
        # Not turned down: it may have begun.
        for status in (500, 503):
            self.fake.answer = (status, {}, b"")
            with self.assertRaises(UnexpectedPrinterResponse) as raised:
                self.printer.start_printing(self.file.name)
            expect(isinstance(raised.exception, FileNotSelected)).to_equal(False)

    def test_its_address_is_looked_up_once_an_exchange(self) -> None:
        with patch.object(
            plain_http, "resolve", side_effect=["127.0.0.1", "192.0.2.1"]
        ) as resolves:
            self.printer.get_print_status()
        expect(resolves.call_count).to_equal(1)

    def test_what_a_printer_switched_off_leads_to(self) -> None:
        for error, silent in (
            (OSError(errno.EHOSTUNREACH, ""), True),
            (OSError(errno.ECONNREFUSED, ""), True),
            (TimeoutError(), True),
            (OSError(errno.ENETUNREACH, ""), False),
            (NotAPrinterAddress(), False),
        ):
            with patch.object(plain_http, "resolve", side_effect=error):
                status = self.printer.get_print_status()
            expect((status.state, status.silent)).to_equal(
                (PrinterState.CLOSED, silent)
            )

    def test_one_it_does_not_begin(self) -> None:
        self.printer.send(self.file, lambda *_: True)
        self.fake.begins = False
        with self.assertRaises(UnexpectedPrinterResponse):
            self.printer.start_printing(self.file.name)

    def _not_sent(self, told: Any = lambda *_: True) -> None:
        with self.assertRaises(NotSent):
            self.printer.send(self.file, told)

    def test_not_sent(self) -> None:
        self._not_sent(lambda sent, size: sent < 300_000)
        expect(self.fake.files).to_equal({})
        self.fake.loses = 1
        with self.assertLogs("mariner", "WARNING"):
            self._not_sent()
        self.fake.answer = (507, {}, b"")
        with self.assertLogs("mariner", "WARNING"):
            self._not_sent()
        self.file = self.file.rename(self.file.with_name('a"b.sl1'))
        self._not_sent()

    def test_a_file_that_shrinks_on_its_way(self) -> None:
        def told(sent: int, _: int) -> bool:
            if sent:
                os.truncate(self.file, sent)
            return True

        began = time.monotonic()
        self._not_sent(told)
        expect(time.monotonic() - began < 5).to_equal(True)
        expect(self.fake.files).to_equal({})

    def test_its_answer_to_the_file_does_not_last_for_ever(self) -> None:
        self.fake.pause_secs = 0.05
        self.fake.answer = (200, {}, b" " * 200)
        began = time.monotonic()
        with patch.object(plain_http, "ANSWER_SECS", 0.3):
            self._not_sent()
        expect(time.monotonic() - began < 5).to_equal(True)
        # Nor does the wait for it.
        with patch.object(plain_http, "PIECE_SECS", 0), patch.object(
            plain_http.select, "select", return_value=([], [], [])
        ):
            self._not_sent()

    def test_given_up_while_it_sees_to_the_file(self) -> None:
        # Its answer does not come.
        self.fake.pause_secs = 0.0
        size: int = self.file.stat().st_size
        gives_up: threading.Event = threading.Event()

        def told(sent: int, _: int) -> bool:
            if sent == size:
                gives_up.set()
                return False
            return True

        with patch.object(
            plain_http.select, "select", return_value=([], [], [])
        ), patch.object(plain_http, "_TOLD_EVERY_SECS", 0):
            self._not_sent(told)
        expect(gives_up.is_set()).to_equal(True)


class ThroughMarinerTest(TestCase):
    """The whole way, from the page to the printer."""

    def setUp(self) -> None:
        self.fake = FakeOdyssey(self)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.files = pathlib.Path(folder.name)
        write_sl1(self.files / "stairs.sl1")
        ctb = pathlib.Path(links.__file__).parents[2]
        shutil.copy(ctb / "file_formats/tests/stairs.ctb", self.files)
        real = odyssey.OdysseyPrinter
        for replaced in (
            patch("mariner.config.get_files_directory", return_value=self.files),
            patch("mariner.config.get_printer_link", return_value=("odyssey", "p")),
            patch("mariner.config.get_sdcp_history_enabled", return_value=False),
            patch("mariner.server.auth.let_in", return_value=True),
            patch.dict(app.config, WTF_CSRF_ENABLED=False),
            patch.object(plain_http, "resolve", return_value="127.0.0.1"),
            patch.object(
                odyssey,
                "OdysseyPrinter",
                side_effect=lambda address: real(address, self.fake.port),
            ),
        ):
            self.enterContext(replaced)
        printer_access.forget_everything()
        self.addCleanup(printer_access.forget_everything)
        self.client = app.test_client()

    def test_it_is_sent_and_printed(self) -> None:
        said = self.client.post(
            "/api/printer/command/start_print?filename=stairs.sl1"
        ).get_json()
        expect(said).to_equal({"success": True, "sending": True})
        for thread in threading.enumerate():
            if thread.name == "file-sender":
                thread.join(10)
        expect(self.fake.status["status"]).to_equal("Printing")
        shown = self.client.get("/api/print_status").get_json()
        expect((shown["state"], shown["selected_file"])).to_equal(
            ("PRINTING", "stairs.sl1")
        )
        expect((shown["current_layer"], shown["layer_count"])).to_equal((1, 3))

    def test_only_what_it_prints_is_taken(self) -> None:
        expect(files.printable_relative_path("stairs.sl1")).to_equal("stairs.sl1")
        with self.assertRaises(files.NotPrintable):
            files.printable_relative_path("stairs.ctb")
        listed = {
            entry["filename"]: entry["can_be_printed"]
            for entry in self.client.get("/api/list_files").get_json()["files"]
        }
        expect(listed).to_equal({"stairs.sl1": True, "stairs.ctb": False})
        said = self.client.post("/api/printer/command/start_print?filename=stairs.ctb")
        expect(said.status_code >= 400).to_equal(True)
        expect(self.fake.asked).to_equal([])
        with patch("mariner.config.get_printer_link", return_value=("serial", "")):
            expect(".sl1" in links.printed_extensions()).to_equal(False)
            expect(".ctb" in links.printed_extensions()).to_equal(True)
