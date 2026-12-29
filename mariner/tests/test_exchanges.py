import json
import time
from typing import List, Optional
from unittest import TestCase
from unittest.mock import patch

import serial
from pyexpect import expect

from mariner import exchanges
from mariner.exchanges import printable
from mariner.exceptions import CommandNotSent, UnexpectedPrinterResponse
from mariner.printer import ChiTuPrinter, PrinterState
from mariner.tests.logs import expect_warnings
from mariner.tests.wire import ScriptedBoard

STATUS_LINE = "ok B:0/0 X:0.000 Y:0.000 Z:1.500 F:0/0 D:0/0/0"


class ExchangesTest(TestCase):
    def setUp(self) -> None:
        exchanges.clear()
        self.addCleanup(exchanges.clear)

    def test_an_exchange_is_noted_with_what_was_said_and_how_long_it_took(
        self,
    ) -> None:
        with (
            patch("mariner.exchanges.time.time", return_value=1700000000.4),
            patch("mariner.exchanges.time.monotonic", return_value=10.25),
        ):
            exchanges.record(b"M25", "ok\r\n", 10.0)

        expect(exchanges.recent()).to_equal(
            [
                {
                    "at": 1700000000,
                    "command": "M25",
                    "answer": "ok",
                    "ms": 250,
                    "outcome": "answered",
                }
            ]
        )

    def test_the_newest_comes_first(self) -> None:
        for command in (b"M25", b"M4000", b"M24"):
            exchanges.record(command, "ok", 0.0)

        expect([each["command"] for each in exchanges.recent()]).to_equal(
            ["M24", "M4000", "M25"]
        )

    def test_the_steady_polls_are_kept_ten_deep(self) -> None:
        for _ in range(100):
            exchanges.record(b"M4000", STATUS_LINE, 0.0)
            exchanges.record(b"M4006", "ok", 0.0)

        expect(len(exchanges.recent())).to_equal(10)

    def test_the_rest_is_kept_forty_deep(self) -> None:
        for _ in range(100):
            exchanges.record(b"M25", "ok", 0.0)

        expect(len(exchanges.recent())).to_equal(40)

    def test_a_poll_every_few_seconds_does_not_push_out_a_refused_command(
        self,
    ) -> None:
        exchanges.record(b"M23 /model.ctb", "Error", 0.0)
        for _ in range(1000):
            exchanges.record(b"M4000", STATUS_LINE, 0.0)

        commands = [each["command"].split(" ")[0] for each in exchanges.recent()]
        expect("M23" in commands).to_equal(True)

    def test_a_command_and_an_answer_are_cut_short(self) -> None:
        exchanges.record(b"M" + b"9" * 500, "ok" + " B:0" * 200, 0.0)

        (kept,) = exchanges.recent()
        expect(len(kept["command"])).to_equal(64)
        expect(len(kept["answer"])).to_equal(120)

    def test_a_cut_never_falls_inside_an_escape(self) -> None:
        # \x1b takes four characters: it is left out whole when it would end
        # beyond the limit, not cut to \x1.
        expect(printable("x" * 118 + "\x1b" + "y" * 50, 120)).to_equal("x" * 118)
        expect(printable("x" * 116 + "\x1b" + "y" * 50, 120)).to_equal(
            "x" * 116 + "\\x1b"
        )

    def test_what_is_not_plain_printable_text_is_escaped(self) -> None:
        expect(printable("ok\x1b[31m\u00e9\u2028\x7f\x00", 120)).to_equal(
            "ok\\x1b[31m\\xe9\\u2028\\x7f\\x00"
        )

    def test_a_command_with_odd_characters_is_escaped(self) -> None:
        exchanges.record(b"M2\x1b5", "ok", 0.0)

        (kept,) = exchanges.recent()
        expect(kept["command"]).to_equal("M2\\x1b5")

    def test_no_answer_is_a_silence(self) -> None:
        exchanges.record(b"M33", "", 0.0)

        (kept,) = exchanges.recent()
        expect(kept["outcome"]).to_equal("silent")
        expect(kept["answer"]).to_equal("")

    def test_a_port_error_is_noted_by_its_class(self) -> None:
        exchanges.record(b"M33", "", 0.0, serial.SerialException("/dev/ttyX: gone"))

        (kept,) = exchanges.recent()
        expect(kept["outcome"]).to_equal("port_error:SerialException")
        expect("/dev/ttyX" in json.dumps(kept)).to_equal(False)

    def test_a_command_with_no_answer_to_wait_for_is_a_sent_one(self) -> None:
        exchanges.record(b"M6040 I500", None, 0.0)

        (kept,) = exchanges.recent()
        expect(kept["outcome"]).to_equal("sent")

    def test_the_value_given_to_a_command_is_not_kept(self) -> None:
        exchanges.record(b"M6040 I12345", None, 0.0)

        (kept,) = exchanges.recent()
        expect(kept["command"]).to_equal("M6040")

    def test_the_name_of_a_file_is_not_kept_but_its_shape_is(self) -> None:
        exchanges.record(b"M23 /my secret/N\xc3\xa9v\xc3\xa9.ctb", "ok", 0.0)
        exchanges.record(b"M6030 'N\xc3\xa9v\xc3\xa9.CTB'", "ok", 0.0)
        exchanges.record(b"M23 /plain.pw", "ok", 0.0)

        expect([each["command"] for each in exchanges.recent()]).to_equal(
            [
                "M23 <file, 8 chars>",
                "M6030 <file .ctb, 8 chars, not ASCII>",
                "M23 <file .ctb, 18 chars, in a folder, not ASCII>",
            ]
        )

    def test_the_board_repeating_a_name_is_kept_to_its_usual_opening_words(
        self,
    ) -> None:
        exchanges.record(b"M23 /a.ctb", "File opened:my secret.ctb Size:100\r\n", 0.0)
        exchanges.record(b"M6030 'a.ctb'", "ok 'my secret.ctb' N:0", 0.0)
        exchanges.record(b"M4006", "ok '/my secret.ctb'\r\n", 0.0)

        answers = [each["answer"] for each in exchanges.recent()]
        expect(answers).to_equal(
            ["ok ... (19 chars)", "ok ... (22 chars)", "File opened ... (34 chars)"]
        )

    def test_a_name_that_follows_the_opening_words_without_a_mark_is_not_kept(
        self,
    ) -> None:
        for answer in (
            "ok my secret.ctb",
            "File opened my secret.ctb",
            "Open failed my secret.ctb",
            "okmy secret.ctb",
            "Eric.ctb",
            "Errata.ctb",
            "Error my secret.ctb",
        ):
            exchanges.record(b"M23 /a.ctb", answer, 0.0)
            exchanges.record(b"M4006", answer, 0.0)

        kept = json.dumps(exchanges.recent())
        expect("secret" in kept).to_equal(False)
        expect("my " in kept).to_equal(False)
        expect("okmy" in kept).to_equal(False)
        expect("Er" in kept.replace("Error", "")).to_equal(False)
        expect("failed" in kept).to_equal(False)

    def test_an_answer_that_is_not_a_known_form_is_reduced_whatever_the_command(
        self,
    ) -> None:
        names = (
            "secretname.ctb",
            "SECRETNAME.CTB",
            "SecretName.Photon",
            "'secretname.ctb'",
            "'secretname'",
            "/secretfolder/secretname",
            "secretfolder/x",
            "secret.gcode",
            "dir\\secret",
            "secret",
            "my secret name",
            "2026/12",
        )
        for verb in (b"M24", b"M25", b"M27", b"M33", b"M4000", b"M4002"):
            for name in names:
                for answer in (
                    f"ok {name}",
                    f"Error:{name}",
                    f"ok V1 SN:A1 {name}",
                    f"ok B:0/0 {name}",
                    f"SD printing {name}",
                ):
                    # One at a time: the lists are not deep enough for all.
                    exchanges.clear()
                    exchanges.record(verb, answer, 0.0)

                    (kept,) = exchanges.recent()
                    shown = (verb, answer, kept["answer"])
                    expect((shown, "secret" in kept["answer"].lower())).to_equal(
                        (shown, False)
                    )
                    expect((shown, "2026" in kept["answer"])).to_equal((shown, False))
                    expect((shown, kept["answer"].endswith(" chars)"))).to_equal(
                        (shown, True)
                    )

    def test_the_usual_answers_stay_readable(self) -> None:
        said = [
            (b"M4000", STATUS_LINE),
            (b"M4000", "ok B:0/0 X:0.000 Y:0.000 Z:-1.5 F:0/0 D:1234/56789/1"),
            (b"M4002", "ok V4.5.0_1.0"),
            (b"M4002", "ok V4.3.4_LCDC"),
            (b"M4002", "ok V4.5.1_1.1_e25_LCDE1"),
            (b"M114", "ok X:0.000 Y:0.000 Z:1.500 E:0.000"),
            (b"M27", "SD printing byte 12/340"),
            (b"M27", "Not SD printing"),
            (b"M33", "ok"),
            (b"M25", "ok"),
            (b"M25", "ok N:0"),
            (b"M24", "Er N:12652"),
            (b"M24", "ErrN:12689"),
            (b"M33", "Error:It's not printing now!"),
        ]
        for verb, answer in said:
            exchanges.clear()
            exchanges.record(verb, answer + "\r\n", 0.0)

            (kept,) = exchanges.recent()
            expect((verb, kept["answer"])).to_equal((verb, answer))

    def test_a_long_answer_of_the_known_shape_costs_no_time(self) -> None:
        started = time.monotonic()
        exchanges.record(b"M4000", "ok" + " B:0/" * 20000 + "x", 0.0)

        expect(time.monotonic() - started < 1).to_equal(True)


class CaptureTest(TestCase):
    """What ChiTuPrinter notes as it talks to a board."""

    def setUp(self) -> None:
        exchanges.clear()
        self.addCleanup(exchanges.clear)
        self.warned = expect_warnings(self, "mariner.printer")

    def _board(self, status: Optional[str] = STATUS_LINE) -> ScriptedBoard:
        def reply(command: str) -> Optional[str]:
            if command.startswith("M23 /"):
                return f"File opened:{command[5:]} Size:100"
            if command == "M4006":
                return "ok '/my secret/N\u00e9v\u00e9.ctb'"
            if command == "M4000":
                return status
            if command == "M4002":
                return "ok V4.5.0_1.0"
            return "ok"

        return ScriptedBoard(reply)

    def test_what_the_printer_is_asked_and_says_is_noted(self) -> None:
        board = self._board()
        with ChiTuPrinter(board.connection()) as printer:
            printer.pause_printing()
            printer.get_print_status()

        expect(
            [(each["command"], each["answer"]) for each in exchanges.recent()]
        ).to_equal([("M4000", STATUS_LINE), ("M25", "ok")])
        expect({each["outcome"] for each in exchanges.recent()}).to_equal({"answered"})

    def test_no_name_of_a_file_gets_into_what_is_kept(self) -> None:
        board = self._board()
        name = "my secret/N\u00e9v\u00e9.ctb"
        with ChiTuPrinter(board.connection()) as printer:
            printer.start_printing(name)
            printer.get_selected_file()

        kept = json.dumps(exchanges.recent())
        for word in ("secret", "my ", "N\\u00e9", "N\u00e9", "xe9"):
            expect(word in kept).to_equal(False)
        expect(
            [
                each["command"]
                for each in exchanges.recent()
                if "M6030" in each["command"]
            ]
        ).to_equal(["M6030 <file .ctb, 8 chars, not ASCII>"])

    def test_a_silent_printer_is_noted_as_such(self) -> None:
        board = ScriptedBoard(lambda command: None)
        with ChiTuPrinter(board.connection()) as printer:
            with self.assertRaises(UnexpectedPrinterResponse):
                printer.get_firmware_version()

        (kept,) = exchanges.recent()
        expect((kept["command"], kept["outcome"])).to_equal(("M4002", "silent"))

    def test_a_line_that_fails_is_noted_by_the_class_of_its_error(self) -> None:
        board = self._board()
        board.write_fails = serial.SerialException("could not write /dev/ttyX")
        with ChiTuPrinter(board.connection()) as printer:
            with self.assertRaises(UnexpectedPrinterResponse):
                printer.pause_printing()
        with ChiTuPrinter(board.connection()) as printer:
            status = printer.get_print_status()

        expect(status.state).to_equal(PrinterState.CLOSED)
        expect(
            [(each["command"], each["outcome"]) for each in exchanges.recent()]
        ).to_equal(
            [
                ("M4000", "port_error:SerialException"),
                ("M25", "port_error:SerialException"),
            ]
        )
        expect("ttyX" in json.dumps(exchanges.recent())).to_equal(False)

    def test_a_line_that_fails_before_the_command_goes_out_is_noted(self) -> None:
        board = self._board()
        with ChiTuPrinter(board.connection()) as printer:
            # Unplugged between the open and the command.
            with patch.object(
                printer._serial_port,
                "reset_input_buffer",
                side_effect=OSError("gone"),
            ):
                with self.assertRaises(CommandNotSent):
                    printer.pause_printing()

        (kept,) = exchanges.recent()
        expect((kept["command"], kept["outcome"])).to_equal(
            ("M25", "port_error:OSError")
        )

    def test_a_reboot_is_noted_as_sent(self) -> None:
        board = self._board()
        with ChiTuPrinter(board.connection()) as printer:
            printer.reboot(2500)

        (kept,) = exchanges.recent()
        expect((kept["command"], kept["outcome"])).to_equal(("M6040", "sent"))

    def test_a_command_takes_exactly_the_steps_on_the_line_it_took_before(
        self,
    ) -> None:
        board = self._board()
        with ChiTuPrinter(board.connection()) as printer:
            printer.pause_printing()
            expect(board.calls).to_equal(
                [
                    "reset_input_buffer",
                    "reset_output_buffer",
                    "write M25",
                    "readline",
                    "read",
                ]
            )
            board.calls.clear()
            printer.get_print_status()
            expect(board.calls).to_equal(
                [
                    "in_waiting",
                    "reset_input_buffer",
                    "reset_output_buffer",
                    "write M4000",
                    "timeout 0.1",
                    "readline",
                    "timeout 0.1",
                    "read",
                ]
            )

    def test_noting_adds_nothing_to_what_goes_over_the_line(self) -> None:
        def conversation() -> List[str]:
            board = ScriptedBoard(
                lambda command: None if command == "M33" else STATUS_LINE
            )
            with ChiTuPrinter(board.connection()) as printer:
                printer.get_print_status()
                printer.pause_printing()
                with self.assertRaises(UnexpectedPrinterResponse):
                    printer.stop_printing()
                printer.reboot()
            return board.calls

        with patch("mariner.printer.exchanges.record"):
            without = conversation()
        exchanges.clear()
        with_noting = conversation()

        expect(len(exchanges.recent())).to_equal(4)
        expect(with_noting).to_equal(without)


class LastOpenErrorTest(TestCase):
    def setUp(self) -> None:
        self.warned = expect_warnings(self, "mariner.printer")

    def test_only_the_class_and_the_number_of_a_failed_open_are_kept(self) -> None:
        board = ScriptedBoard()
        board.open_fails = serial.SerialException(
            13, "could not open port /dev/ttyX: Permission denied"
        )
        connection = board.connection()
        connection.acquire()
        try:
            expect(connection.connect()).to_equal(None)
        finally:
            connection.release()

        expect(connection.last_open_error).to_equal("SerialException, errno 13")

    def test_it_is_forgotten_once_the_port_opens(self) -> None:
        board = ScriptedBoard()
        board.open_fails = OSError(2, "No such file")
        connection = board.connection()
        connection.acquire()
        try:
            connection.connect()
            board.open_fails = None
            expect(connection.connect() is None).to_equal(False)
        finally:
            connection.release()

        expect(connection.last_open_error).to_equal(None)
