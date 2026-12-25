import os
import tempfile
import threading
import time
from collections import deque
from typing import Callable, Deque, Dict, List, Optional, Tuple
from unittest import TestCase
from unittest.mock import patch

import serial
from pyexpect import expect

from mariner.exceptions import UnexpectedPrinterResponse
from mariner.printer import ChiTuPrinter, PrinterState, SerialConnection
from mariner.server.api import reset_progress_tracking
from mariner.server import printer_access
from mariner.server.app import app
from mariner.server.providers.sdcp.bridge import PrinterBridge
from mariner.tests.logs import expect_warnings


class FakeBoard:
    """A ChiTu mainboard at the far end of the serial cable.

    Every port opened on it shares one receive buffer, like file descriptors
    on the same tty do. Each reply line is tagged with the thread that sent
    the command, so the board can tell when a caller reads, or flushes away,
    a reply that was meant for someone else.
    """

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.rx: Deque[Tuple[int, bytes]] = deque()
        self.selected_file = "none.ctb"
        self.current_byte = 0
        self.total_bytes = 0
        self.present = True
        # bumped on every unplug: ports opened before it are stale
        self.generation = 0
        self.ports: List["FakeSerialPort"] = []
        self.violations: List[str] = []

    def unplug(self) -> None:
        with self.lock:
            self.present = False
            self.generation += 1
            self.rx.clear()

    def plug_in(self) -> None:
        with self.lock:
            self.present = True

    def make_port(self) -> "FakeSerialPort":
        port = FakeSerialPort(self)
        self.ports.append(port)
        return port

    def receive(self, command: str) -> None:
        sender = threading.get_ident()
        if command.startswith("M23 /"):
            self.selected_file = command.removeprefix("M23 /")
            lines = [
                f"File opened:{self.selected_file} Size:100",
                "File selected",
                "ok N:0",
            ]
        elif command == "M4006":
            lines = [f"ok '/{self.selected_file}'"]
        elif command == "M4000":
            lines = [
                "ok B:0/0 X:0.000 Y:0.000 Z:1.500 F:0/0 "
                f"D:{self.current_byte}/{self.total_bytes}/0"
            ]
        else:
            lines = ["ok"]
        for line in lines:
            self.rx.append((sender, (line + "\r\n").encode()))

    def take_line(self) -> Optional[bytes]:
        if not self.rx:
            return None
        owner, line = self.rx.popleft()
        if owner != threading.get_ident():
            self.violations.append(f"read another caller's reply {line!r}")
        return line

    def discard_input(self) -> None:
        reader = threading.get_ident()
        for owner, line in self.rx:
            if owner != reader:
                self.violations.append(f"flushed another caller's reply {line!r}")
        self.rx.clear()


class FakeSerialPort:
    """The subset of serial.Serial that ChiTuPrinter uses."""

    def __init__(self, board: FakeBoard) -> None:
        self.board = board
        self.port: Optional[str] = None
        self.timeout = 0.1
        self.is_open = False
        self.closed = False
        self._generation = -1

    def open(self) -> None:
        with self.board.lock:
            if not self.board.present:
                raise serial.SerialException(f"could not open port {self.port}")
            self._generation = self.board.generation
            self.is_open = True

    def close(self) -> None:
        self.is_open = False
        self.closed = True

    def _check(self) -> None:
        # called with the board lock held
        if not self.is_open:
            raise serial.SerialException("Attempting to use a port that is not open")
        if self._generation != self.board.generation or not self.board.present:
            raise serial.SerialException(
                "device reports readiness to read but returned no data "
                "(device disconnected or multiple access on port?)"
            )

    @property
    def in_waiting(self) -> int:
        with self.board.lock:
            self._check()
            return sum(len(line) for _, line in self.board.rx)

    def reset_input_buffer(self) -> None:
        with self.board.lock:
            self._check()
            self.board.discard_input()

    def reset_output_buffer(self) -> None:
        with self.board.lock:
            self._check()

    def write(self, data: bytes) -> int:
        with self.board.lock:
            self._check()
            self.board.receive(data.decode().strip())
        return len(data)

    def readline(self) -> bytes:
        # give other threads a chance to run between a command and its reply
        time.sleep(0.0005)
        with self.board.lock:
            self._check()
            line = self.board.take_line()
        if line is None:
            time.sleep(0.001)
            return b""
        return line

    def read(self, size: int = 1) -> bytes:
        with self.board.lock:
            self._check()
            data = b""
            while self.board.rx and len(data) < size:
                line = self.board.take_line()
                data += line or b""
        return data


def run_in_threads(
    num_threads: int, target_for_index: Callable[[int], str]
) -> Dict[int, str]:
    """Run target_for_index(i) for every i in its own thread, all at once."""
    results: Dict[int, str] = {}
    errors: List[BaseException] = []
    start: threading.Barrier = threading.Barrier(num_threads)

    def run(index: int) -> None:
        start.wait()
        try:
            results[index] = target_for_index(index)
        except BaseException as exception:
            errors.append(exception)

    threads = [
        threading.Thread(target=run, args=(index,)) for index in range(num_threads)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
    expect(errors).to_equal([])
    return results


class SerialConnectionTest(TestCase):
    board: FakeBoard
    connection: SerialConnection

    def setUp(self) -> None:
        self.warned = expect_warnings(self, "mariner.printer")
        self.board = FakeBoard()
        # pyre-ignore[6]: FakeSerialPort stands in for serial.Serial
        self.connection = SerialConnection(port_factory=self.board.make_port)

    def _printer(self) -> ChiTuPrinter:
        return ChiTuPrinter(self.connection)

    def test_concurrent_callers_each_get_their_own_reply(self) -> None:
        def select_and_read_back(index: int) -> str:
            name = f"model_{index}.ctb"
            for _ in range(5):
                with self._printer() as printer:
                    printer.select_file(name)
                    selected = printer.get_selected_file()
                if selected != name:
                    return selected
            return name

        results = run_in_threads(8, select_and_read_back)

        expect(results).to_equal({i: f"model_{i}.ctb" for i in range(8)})
        expect(self.board.violations).to_equal([])

    def test_concurrent_status_polls_and_commands_do_not_interleave(self) -> None:
        self.board.current_byte = 10
        self.board.total_bytes = 100

        def poll_or_command(index: int) -> str:
            for _ in range(5):
                with self._printer() as printer:
                    if index % 2 == 0:
                        status = printer.get_print_status()
                        if status.state != PrinterState.PRINTING:
                            return status.state.value
                    else:
                        printer.pause_printing()
            return "ok"

        results = run_in_threads(6, poll_or_command)

        expect(set(results.values())).to_equal({"ok"})
        expect(self.board.violations).to_equal([])

    def test_session_waits_for_the_one_before_it(self) -> None:
        first_has_port: threading.Event = threading.Event()
        let_first_finish: threading.Event = threading.Event()
        second_has_port: threading.Event = threading.Event()

        def first() -> None:
            with self._printer():
                first_has_port.set()
                let_first_finish.wait(timeout=5)

        def second() -> None:
            with self._printer():
                second_has_port.set()

        first_thread = threading.Thread(target=first)
        first_thread.start()
        expect(first_has_port.wait(timeout=5)).to_equal(True)

        second_thread = threading.Thread(target=second)
        second_thread.start()
        expect(second_has_port.wait(timeout=0.2)).to_equal(False)

        let_first_finish.set()
        expect(second_has_port.wait(timeout=5)).to_equal(True)
        first_thread.join(timeout=5)
        second_thread.join(timeout=5)

    def test_port_stays_open_between_sessions(self) -> None:
        for _ in range(3):
            with self._printer() as printer:
                expect(printer.get_selected_file()).to_equal("none.ctb")

        expect(len(self.board.ports)).to_equal(1)
        expect(self.board.ports[0].closed).to_equal(False)

    def test_reconnects_after_the_port_disappears(self) -> None:
        self.board.current_byte = 10
        self.board.total_bytes = 100
        with self._printer() as printer:
            expect(printer.get_print_status().state).to_equal(PrinterState.PRINTING)

        self.board.unplug()

        # the open port is dead: report CLOSED, and let go of it
        with self._printer() as printer:
            expect(printer.get_print_status().state).to_equal(PrinterState.CLOSED)
            expect(printer.get_selected_file()).to_equal("")
        expect(self.board.ports[0].closed).to_equal(True)

        # while the device is gone, keep reporting CLOSED without raising
        for _ in range(3):
            with self._printer() as printer:
                expect(printer.get_print_status().state).to_equal(PrinterState.CLOSED)
                expect(printer.get_selected_file()).to_equal("")

        self.board.plug_in()

        with self._printer() as printer:
            expect(printer.get_print_status().state).to_equal(PrinterState.PRINTING)
            expect(printer.get_selected_file()).to_equal("none.ctb")
        live_ports = [port for port in self.board.ports if port.is_open]
        expect(len(live_ports)).to_equal(1)

    def test_command_on_a_dead_port_raises_and_next_session_reconnects(self) -> None:
        with self._printer() as printer:
            printer.pause_printing()

        self.board.unplug()
        self.board.plug_in()

        with self._printer() as printer:
            with self.assertRaises(UnexpectedPrinterResponse):
                printer.pause_printing()

        with self._printer() as printer:
            printer.pause_printing()
        expect(self.board.ports[0].closed).to_equal(True)
        expect(self.board.ports[-1].is_open).to_equal(True)

    def test_reopens_when_the_device_node_is_replaced(self) -> None:
        directory = tempfile.mkdtemp()
        device = os.path.join(directory, "ttyACM0")
        with open(device, "w"):
            pass

        with patch(
            "mariner.printer.config.get_printer_serial_port", return_value=device
        ):
            with self._printer() as printer:
                expect(printer.get_selected_file()).to_equal("none.ctb")

            # udev recreates the node under the same name on replug. the open
            # port is reopened before it is used, so no poll fails.
            replacement = os.path.join(directory, "ttyACM0.new")
            with open(replacement, "w"):
                pass
            os.replace(replacement, device)

            with self._printer() as printer:
                expect(printer.get_selected_file()).to_equal("none.ctb")

        expect(len(self.board.ports)).to_equal(2)
        expect(self.board.ports[0].closed).to_equal(True)
        os.remove(device)
        os.rmdir(directory)

    def _finishes_in_another_thread(self, func: Callable[[], None]) -> bool:
        done: threading.Event = threading.Event()

        def run() -> None:
            func()
            done.set()

        threading.Thread(target=run, daemon=True).start()
        return done.wait(timeout=2)

    def _open_a_session(self) -> None:
        with self._printer():
            pass

    def test_opening_or_closing_a_session_twice_is_harmless(self) -> None:
        printer = self._printer()
        printer.open()
        printer.open()
        expect(printer.get_selected_file()).to_equal("none.ctb")
        printer.close()
        printer.close()

        expect(self._finishes_in_another_thread(self._open_a_session)).to_equal(True)

    def test_a_session_that_fails_to_open_lets_go_of_the_lock(self) -> None:
        def no_permission() -> serial.Serial:
            raise PermissionError("[Errno 13] Permission denied: '/dev/ttyS3'")

        self.connection = SerialConnection(port_factory=no_permission)

        with self.assertRaises(PermissionError):
            self._printer().open()

        # another thread gets as far as the same error instead of waiting
        def open_again() -> None:
            with self.assertRaises(PermissionError):
                self._printer().open()

        expect(self._finishes_in_another_thread(open_again)).to_equal(True)

    def test_commands_without_a_port_raise(self) -> None:
        self.board.unplug()

        with self._printer() as printer:
            with self.assertRaises(UnexpectedPrinterResponse):
                printer.pause_printing()
            with self.assertRaises(serial.SerialException):
                printer._serial_port

    def test_an_unexpected_reply_raises(self) -> None:
        # the fake board answers M4002 with a bare "ok", without a version
        with self._printer() as printer:
            with self.assertRaises(UnexpectedPrinterResponse):
                printer.get_firmware_version()

    def test_disconnect_without_a_port_does_nothing(self) -> None:
        self.connection.disconnect()

        with self._printer() as printer:
            expect(printer.get_selected_file()).to_equal("none.ctb")
        expect(len(self.board.ports)).to_equal(1)

    def test_a_port_that_fails_to_close_is_still_replaced(self) -> None:
        with self._printer() as printer:
            printer.pause_printing()

        self.board.unplug()
        self.board.plug_in()

        with patch.object(
            self.board.ports[0],
            "close",
            side_effect=serial.SerialException("close failed"),
        ):
            with self._printer() as printer:
                with self.assertRaises(UnexpectedPrinterResponse):
                    printer.pause_printing()

        with self._printer() as printer:
            printer.pause_printing()
        expect(len(self.board.ports)).to_equal(2)
        expect(self.board.ports[-1].is_open).to_equal(True)

    def test_reopens_when_the_configured_port_changes(self) -> None:
        with patch(
            "mariner.printer.config.get_printer_serial_port",
            return_value="/dev/ttyS3",
        ):
            with self._printer() as printer:
                expect(printer.get_selected_file()).to_equal("none.ctb")

        with patch(
            "mariner.printer.config.get_printer_serial_port",
            return_value="/dev/ttyACM0",
        ):
            with self._printer() as printer:
                expect(printer.get_selected_file()).to_equal("none.ctb")

        expect(len(self.board.ports)).to_equal(2)
        expect(self.board.ports[0].closed).to_equal(True)
        expect(self.board.ports[1].port).to_equal("/dev/ttyACM0")


class SharedConnectionTest(TestCase):
    """The REST API and the SDCP bridge go through the same connection."""

    board: FakeBoard
    connection: SerialConnection

    def setUp(self) -> None:
        self.warned = expect_warnings(self, "mariner.printer")
        self.board = FakeBoard()
        # pyre-ignore[6]: FakeSerialPort stands in for serial.Serial
        self.connection = SerialConnection(port_factory=self.board.make_port)
        self.connection_patcher = patch(
            "mariner.printer._shared_connection", self.connection
        )
        self.connection_patcher.start()
        app.config["WTF_CSRF_ENABLED"] = False
        self.client = app.test_client()
        # As the page once signed in, and with nothing remembered of what
        # the printer said to a test before this one.
        signed_in = patch("mariner.server.auth.let_in", return_value=True)
        signed_in.start()
        self.addCleanup(signed_in.stop)
        printer_access.forget_everything()
        reset_progress_tracking()

    def tearDown(self) -> None:
        self.connection_patcher.stop()
        reset_progress_tracking()

    def _api_status(self) -> Tuple[str, str]:
        body = self.client.get("/api/print_status").get_json()
        return (body["state"], body["selected_file"])

    def test_rest_api_and_sdcp_bridge_share_the_port(self) -> None:
        bridge: PrinterBridge = PrinterBridge()

        def poll(index: int) -> str:
            for _ in range(5):
                if index % 2 == 0:
                    got = self._api_status()
                else:
                    state, selected, _, _, _ = bridge._read_printer()
                    got = (state.value, selected)
                if got != ("IDLE", "none.ctb"):
                    return repr(got)
            return "ok"

        results = run_in_threads(6, poll)

        expect(set(results.values())).to_equal({"ok"})
        expect(self.board.violations).to_equal([])
        expect(len(self.board.ports)).to_equal(1)

    def test_rest_api_reports_closed_until_the_printer_is_back(self) -> None:
        expect(self._api_status()).to_equal(("IDLE", "none.ctb"))

        self.board.unplug()
        # The page looks again a few seconds later.
        printer_access.forget_everything()
        expect(self._api_status()).to_equal(("CLOSED", ""))
        expect(self._api_status()).to_equal(("CLOSED", ""))

        self.board.plug_in()
        expect(self._api_status()).to_equal(("IDLE", "none.ctb"))

    def test_sdcp_bridge_keeps_the_status_when_the_file_name_cannot_be_read(
        self,
    ) -> None:
        bridge: PrinterBridge = PrinterBridge()

        with patch.object(
            ChiTuPrinter,
            "get_selected_file",
            side_effect=UnexpectedPrinterResponse("garbage"),
        ):
            # On this branch what the printer said of itself is kept when
            # only the name of its file cannot be read: a print under way
            # matters even when its file is not known.
            expect(bridge._read_printer()).to_equal((PrinterState.IDLE, "", 0, 0, None))

        # the fake board answers M4002 without a version
        expect(bridge._read_firmware_version()).to_equal(None)

    def test_sdcp_bridge_reports_closed_when_the_port_cannot_be_used(self) -> None:
        def no_permission() -> serial.Serial:
            raise PermissionError("[Errno 13] Permission denied: '/dev/ttyS3'")

        bridge: PrinterBridge = PrinterBridge()

        with patch(
            "mariner.printer._shared_connection",
            SerialConnection(port_factory=no_permission),
        ):
            expect(bridge._read_printer()).to_equal(
                (PrinterState.CLOSED, "", 0, 0, None)
            )
            expect(bridge._read_firmware_version()).to_equal(None)
