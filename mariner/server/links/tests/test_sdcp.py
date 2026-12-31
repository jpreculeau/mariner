import asyncio
import errno
import hashlib
import json
import pathlib
import socket
import tempfile
import threading
import time
from typing import Callable, List, Tuple
from unittest import TestCase
from unittest.mock import patch

from pyexpect import expect

from mariner.exceptions import (
    CommandNotSent,
    FileNotSelected,
    PrinterBusy,
    UnexpectedPrinterResponse,
)
from mariner.printer import PrinterState
from mariner.server import links
from mariner.server.links import NotAPrinterAddress, resolve, sdcp
from mariner.server.links.tests.fake_sdcp import AT_REST, FakePrinter, printing


class SdcpPrinterTest(TestCase):
    def setUp(self) -> None:
        self.fake = FakePrinter()
        self.addCleanup(self.fake.stop)
        # The address of this very machine is refused otherwise.
        self.enterContext(
            patch("mariner.server.links.sdcp.resolve", return_value="127.0.0.1")
        )
        self.enterContext(
            patch(
                "mariner.server.links.sdcp.DISCOVERY_PORT",
                self.fake.naming.getsockname()[1],
            )
        )
        sdcp.forget_mainboards()
        self.addCleanup(sdcp.forget_mainboards)
        self.printer = sdcp.SdcpPrinter("printer", self.fake.port)

    def test_the_files_it_prints(self) -> None:
        with patch("mariner.config.get_printer_link", return_value=("sdcp", "a")):
            expect({".ctb", ".goo"} <= links.printed_extensions()).to_equal(True)
        for kind in set(links.KINDS) - {"sdcp"}:
            with patch("mariner.config.get_printer_link", return_value=(kind, "a")):
                expect((kind, ".goo" in links.printed_extensions())).to_equal(
                    (kind, False)
                )

    def _commands(self) -> List[int]:
        return [asked["Data"]["Cmd"] for asked in self.fake.asked]

    def test_at_rest(self) -> None:
        status = self.printer.get_print_status()
        expect(status.state).to_equal(PrinterState.IDLE)
        expect(status.counters_seen).to_equal(True)
        expect(self._commands()).to_equal([0])

    def test_what_it_prints(self) -> None:
        for told, state in (
            (1, PrinterState.STARTING_PRINT),
            (2, PrinterState.PRINTING),
            (3, PrinterState.PRINTING),
            (4, PrinterState.PRINTING),
            (5, PrinterState.PAUSED),
            (6, PrinterState.PAUSED),
            (7, PrinterState.PRINTING),
            (10, PrinterState.STARTING_PRINT),
        ):
            self.fake.status = printing(told)
            with self.subTest(told):
                status = self.printer.get_print_status()
                expect(status.state).to_equal(state)
                expect((status.layer, status.layer_count)).to_equal((12, 400))
                expect(self.printer.get_selected_file()).to_equal("bust.ctb")

    def test_a_print_just_over_is_not_rest_for_certain(self) -> None:
        for told in (0, 8, 9):
            self.fake.status = printing(told)
            with self.subTest(told):
                status = self.printer.get_print_status()
                expect(status.state).to_equal(PrinterState.IDLE)
                expect(status.counters_seen).to_equal(False)

    def test_busy_with_something_else_is_not_rest_for_certain(self) -> None:
        self.fake.status = {**AT_REST, "CurrentStatus": [4]}
        status = self.printer.get_print_status()
        expect(status.state).to_equal(PrinterState.IDLE)
        expect(status.counters_seen).to_equal(False)
        expect(status.receiving).to_equal(False)

    def test_only_a_zero_is_rest(self) -> None:
        for odd in (False, 0.0, None, "0", -1, [0]):
            self.fake.status = {**AT_REST, "CurrentStatus": [odd]}
            with self.subTest(odd):
                expect(self.printer.get_print_status().counters_seen).to_equal(False)

    def test_it_takes_a_file(self) -> None:
        for told, receiving in (([2], True), ([0, 2], True), ([2, 3], False)):
            self.fake.status = {**AT_REST, "CurrentStatus": told}
            with self.subTest(told):
                status = self.printer.get_print_status()
                expect((status.receiving, status.counters_seen)).to_equal(
                    (receiving, False)
                )

    def test_what_is_not_understood_is_no_answer(self) -> None:
        for told in (
            None,
            [],
            {},
            {"CurrentStatus": 0, "PrintInfo": {}},
            {"CurrentStatus": [], "PrintInfo": {}},
            {"CurrentStatus": [0]},
            printing(99),
            printing(True),
            {**AT_REST, "CurrentStatus": []},
            {"CurrentStatus": [1], "PrintInfo": {"Status": "3"}},
        ):
            self.fake.status = told
            with self.subTest(told):
                with self.assertRaises(UnexpectedPrinterResponse):
                    self.printer.get_print_status()

    def test_odd_layers_are_left_out(self) -> None:
        self.fake.status = printing(3, CurrentLayer=-1, TotalLayer="400")
        status = self.printer.get_print_status()
        expect((status.layer, status.layer_count)).to_equal((None, None))
        self.fake.status = printing(3, CurrentLayer=10**30)
        expect(self.printer.get_print_status().layer).to_equal(None)

    def test_an_odd_name_is_none(self) -> None:
        for name in ("a\nWARNING:x.ctb", "a" * 256, 3, None):
            self.fake.status = printing(3, Filename=name)
            with self.subTest(name):
                self.printer.get_print_status()
                expect(self.printer.get_selected_file()).to_equal("")

    def test_it_is_not_sent_elsewhere(self) -> None:
        self.fake.sends_elsewhere = True
        expect(self.printer.get_print_status().state).to_equal(PrinterState.CLOSED)
        with self.assertRaises(CommandNotSent):
            self.printer.pause_printing()
        expect(self.fake.elsewhere).to_equal(0)

    def test_what_it_says_meanwhile_is_passed_over(self) -> None:
        self.fake.chatter = [
            "pong",
            "[]",
            json.dumps({"Topic": "sdcp/notice/ab12", "Data": {}}),
            json.dumps({"Topic": 4}),
        ]
        expect(self.printer.get_print_status().state).to_equal(PrinterState.IDLE)
        self.printer.pause_printing()

    def test_nobody_there_is_a_printer_switched_off(self) -> None:
        gone = sdcp.SdcpPrinter("printer", 1)
        status = gone.get_print_status()
        expect(status.state).to_equal(PrinterState.CLOSED)
        expect(status.silent).to_equal(True)
        with self.assertRaises(CommandNotSent):
            gone.pause_printing()

    def test_a_network_out_of_order_is_not_a_printer_switched_off(self) -> None:
        for wrong in (
            NotAPrinterAddress("x"),
            socket.gaierror(-3, "no name"),
            OSError(errno.ENETUNREACH, "no way"),
        ):
            with self.subTest(wrong), patch(
                "mariner.server.links.sdcp.resolve", side_effect=wrong
            ):
                status = self.printer.get_print_status()
                expect((status.state, status.silent)).to_equal(
                    (PrinterState.CLOSED, False)
                )

    def test_one_that_says_nothing(self) -> None:
        self.fake.mute = True
        with patch("mariner.server.links.sdcp.ANSWER_SECS", 0.2):
            with self.assertRaises(UnexpectedPrinterResponse) as raised:
                self.printer.get_print_status()
        self.assertNotIsInstance(raised.exception, CommandNotSent)

    def test_one_that_says_too_much(self) -> None:
        self.fake.chatter = ["x" * (sdcp.MOST_BYTES + 1)]
        with self.assertRaises(UnexpectedPrinterResponse):
            self.printer.get_print_status()

    def test_one_that_never_comes_to_the_point(self) -> None:
        self.fake.chatter = ["{}"] * (sdcp.MOST_MESSAGES + 1)
        with self.assertRaises(UnexpectedPrinterResponse):
            self.printer.get_print_status()

    def test_its_version(self) -> None:
        expect(self.printer.get_firmware_version()).to_equal("V1.2.3")
        for told in (None, {}, {"FirmwareVersion": 3}, {"FirmwareVersion": ""}):
            self.fake.attributes = told
            with self.subTest(told):
                with self.assertRaises(UnexpectedPrinterResponse):
                    self.printer.get_firmware_version()

    def test_the_commands(self) -> None:
        for command, number in (
            (self.printer.pause_printing, 129),
            (self.printer.stop_printing, 130),
            (self.printer.resume_printing, 131),
        ):
            self.fake.asked.clear()
            command()
            with self.subTest(number):
                expect(self._commands()).to_equal([number])
                sent = self.fake.asked[0]
                expect(sent["Topic"]).to_equal("sdcp/request/ab12")
                expect(sent["Data"]["MainboardID"]).to_equal("ab12")
        # It is asked who it is once, to be named in what it is sent.
        expect(self.fake.named).to_equal(1)

    def test_one_that_does_not_name_itself(self) -> None:
        self.fake.names_itself = False
        with patch("mariner.server.links.sdcp.NAMED_WITHIN_SECS", 0.05):
            self.printer.pause_printing()
            self.printer.pause_printing()
        expect(self._commands()).to_equal([1, 129, 1, 129])
        expect(self.fake.asked[1]["Topic"]).to_equal("sdcp/request/ab12")
        # Nor is it asked at every turn.
        expect(self.fake.named).to_equal(1)

    def test_one_in_the_place_of_another(self) -> None:
        self.printer.pause_printing()
        self.fake.mute = True
        with patch("mariner.server.links.sdcp.ANSWER_SECS", 0.2):
            with self.assertRaises(UnexpectedPrinterResponse):
                self.printer.pause_printing()
        self.fake.mute = False
        self.printer.pause_printing()
        expect(self.fake.named).to_equal(2)

    def test_an_answer_to_something_else_is_none(self) -> None:
        answer = {"Data": {"Cmd": 129, "Data": {"Ack": 1}, "RequestID": "other"}}
        self.fake.chatter = [json.dumps({**answer, "Topic": "sdcp/response/ab12"})]
        self.printer.pause_printing()

    def test_a_command_turned_down(self) -> None:
        for ack, kind in ((1, PrinterBusy), (2, UnexpectedPrinterResponse)):
            self.fake.ack = ack
            with self.subTest(ack), self.assertRaises(kind):
                self.printer.resume_printing()
        for ack in (None, "0", True):
            self.fake.ack = ack
            with self.subTest(ack), self.assertRaises(UnexpectedPrinterResponse):
                self.printer.pause_printing()

    def test_it_starts_a_print(self) -> None:
        self.printer.start_printing("parts/bust.ctb")
        expect(self.fake.asked[0]["Data"]["Data"]).to_equal(
            {"Filename": "bust.ctb", "StartLayer": 0}
        )
        expect(self._commands()).to_equal([128])

    def test_a_print_turned_down_has_not_begun(self) -> None:
        for ack in (1, 2, 3, 7):
            self.fake.ack = ack
            with self.subTest(ack), self.assertRaises(FileNotSelected):
                self.printer.start_printing("bust.ctb")

    def test_a_start_with_no_answer_may_have_begun(self) -> None:
        self.fake.ack = None
        with self.assertRaises(UnexpectedPrinterResponse) as raised:
            self.printer.start_printing("bust.ctb")
        self.assertNotIsInstance(raised.exception, (FileNotSelected, CommandNotSent))

    def test_an_unsafe_name_is_not_sent(self) -> None:
        with self.assertRaises(ValueError):
            self.printer.start_printing("a\nb.ctb")
        expect(self.fake.asked).to_equal([])

    def test_there_is_no_restart(self) -> None:
        with self.assertRaises(CommandNotSent):
            self.printer.reboot()

    # -- sending a file ---------------------------------------------------

    def _file(self, size: int) -> pathlib.Path:
        folder = self.enterContext(tempfile.TemporaryDirectory())
        path = pathlib.Path(folder) / "bust.ctb"
        path.write_bytes(bytes(i % 251 for i in range(size)))
        return path

    def _send(self, path: pathlib.Path, told: Callable[[int, int], bool]) -> None:
        with patch("mariner.server.links.sdcp.PIECE_BYTES", 1000):
            self.printer.send(path, told)

    def test_a_file_goes_in_pieces(self) -> None:
        path = self._file(2500)
        steps: List[Tuple[int, int]] = []

        def told(sent: int, size: int) -> bool:
            steps.append((sent, size))
            return True

        self._send(path, told)
        expect(self.fake.received).to_equal(path.read_bytes())
        expect(steps).to_equal([(1000, 2500), (2000, 2500), (2500, 2500)])
        expect([piece["Offset"] for piece in self.fake.pieces]).to_equal(
            ["0", "1000", "2000"]
        )
        first = self.fake.pieces[0]
        expect(first["S-File-MD5"]).to_equal(hashlib.md5(path.read_bytes()).hexdigest())
        expect((first["Check"], first["TotalSize"])).to_equal(("1", "2500"))
        expect(first["name"]).to_equal("bust.ctb")
        expect(len({piece["Uuid"] for piece in self.fake.pieces})).to_equal(1)

    def test_its_name_goes_as_it_is(self) -> None:
        path = self._file(10)
        path = path.rename(path.with_name('pièce "à 100%".ctb'))
        self._send(path, lambda sent, size: True)
        expect(self.fake.pieces[0]["name"]).to_equal(path.name)

    def test_an_answer_in_two_parts(self) -> None:
        self.fake.halting = True
        self._send(self._file(2500), lambda sent, size: True)
        expect(len(self.fake.pieces)).to_equal(3)

    def test_an_answer_that_is_not_yes(self) -> None:
        good = '{"success": true}'
        for status, headers, answer in (
            (500, {}, good),
            (200, {}, "{}"),
            (200, {}, "x"),
            (200, {}, good + " " * sdcp.MOST_BYTES),
            # Not followed: it would lead anywhere.
            (307, {"Location": "/uploadFile/upload"}, good),
        ):
            self.fake.answer_status = status
            self.fake.answer_headers = headers
            self.fake.answer = answer
            self.fake.pieces.clear()
            with self.subTest(status=status, answer=answer[:20]):
                with self.assertRaises(sdcp.NotSent):
                    self._send(self._file(10), lambda sent, size: True)
                expect(len(self.fake.pieces)).to_equal(1)

    def test_it_stops_when_told_to(self) -> None:
        with self.assertRaises(sdcp.NotSent):
            self._send(self._file(2500), lambda sent, size: False)
        expect(len(self.fake.pieces)).to_equal(1)
        # The printer is told not to wait for the rest.
        expect(self._commands()).to_equal([255])
        expect(self.fake.asked[0]["Data"]["Data"]).to_equal(
            {"Uuid": self.fake.pieces[0]["Uuid"], "FileName": "bust.ctb"}
        )

    def test_it_stops_in_the_middle_of_a_piece(self) -> None:
        answered: threading.Event = threading.Event()

        async def slowly(*_: object) -> None:
            await asyncio.sleep(20)
            answered.set()

        began = time.monotonic()
        with patch("mariner.server.links.sdcp._post", slowly):
            with self.assertRaises(sdcp.NotSent):
                self._send(self._file(10), lambda sent, size: False)
        expect(time.monotonic() - began < 5).to_equal(True)
        expect(answered.is_set()).to_equal(False)

    def test_a_file_refused_on_the_way(self) -> None:
        self.fake.refuses_after = 1
        with self.assertLogs("mariner", "WARNING"):
            with self.assertRaises(sdcp.NotSent):
                self._send(self._file(2500), lambda sent, size: True)

    def test_a_file_that_is_not_there(self) -> None:
        with self.assertRaises(sdcp.NotSent):
            self.printer.send(pathlib.Path("/nowhere.ctb"), lambda *_: True)


class ResolveTest(TestCase):
    def test_not_mariner_itself(self) -> None:
        # This computer, under the address it has on the network.
        with patch.object(links, "_is_ours", return_value=True):
            with self.assertRaises(NotAPrinterAddress):
                resolve("192.168.7.9")
        expect(links._is_ours("127.0.0.1")).to_equal(True)
        expect(links._is_ours("192.0.2.9")).to_equal(False)

    def test_the_local_network_alone(self) -> None:
        expect(resolve("192.168.7.9")).to_equal("192.168.7.9")
        for address in ("127.0.0.1", "0.0.0.0", "224.0.0.1", "8.8.8.8"):
            with self.subTest(address), self.assertRaises(NotAPrinterAddress):
                resolve(address)

    def test_what_is_no_name_at_all(self) -> None:
        for address in ("192.168.1..50", "printer..local", ".local", "a" * 64):
            with self.subTest(address), self.assertRaises(NotAPrinterAddress):
                resolve(address)

    def test_a_name_that_leads_elsewhere(self) -> None:
        found = [(2, 1, 6, "", ("8.8.8.8", 0))]
        with patch("socket.getaddrinfo", return_value=found):
            with self.assertRaises(NotAPrinterAddress):
                resolve("printer.lan")
