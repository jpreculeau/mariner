import logging
import os
import re
import threading
import time
from dataclasses import dataclass
from enum import Enum
from types import TracebackType
from typing import Callable, Match, Optional, Tuple, Type

import serial

from mariner import config
from mariner.exceptions import PrinterBusy, UnexpectedPrinterResponse

logger: logging.Logger = logging.getLogger(__name__)

# What a dead or vanished port raises. pyserial's SerialException is an
# OSError, and on POSIX flushing the buffers of a tty whose device went away
# raises termios.error, which is not.
_PORT_ERRORS: Tuple[Type[Exception], ...]
try:
    from termios import error as _TermiosError

    _PORT_ERRORS = (OSError, _TermiosError)
except ImportError:  # pragma: no cover - Windows has no termios
    _PORT_ERRORS = (OSError,)

# How the board refuses a command it cannot run yet, such as M24 while the
# plate is still lifting after M25: "Er N:12652" or "ErrN:12689".
_BUSY_RESPONSE: re.Pattern[str] = re.compile(r"^\s*Err?\s*N:\d+")


class PrinterState(Enum):
    IDLE = "IDLE"
    STARTING_PRINT = "STARTING_PRINT"
    PRINTING = "PRINTING"
    PAUSED = "PAUSED"
    CLOSED = "CLOSED"


@dataclass(frozen=True)
class PrintStatus:
    state: PrinterState
    current_byte: Optional[int] = None
    total_bytes: Optional[int] = None
    z_pos_mm: Optional[float] = None


PortFactory = Callable[[], serial.Serial]


def _default_port_factory() -> serial.Serial:
    return serial.Serial(baudrate=config.get_printer_baudrate(), timeout=0.1)


def _device_identity(path: str) -> Optional[Tuple[int, int]]:
    """Identify the device node at *path*, or None if there is none.

    When a USB serial adapter is unplugged and plugged back in, udev makes a
    new device node under the same name. Comparing (st_dev, st_ino) tells the
    new node from the one the open port belongs to.
    """
    try:
        stat = os.stat(path)
    except OSError:
        return None
    return (stat.st_dev, stat.st_ino)


class SerialConnection:
    """The one owner of the printer's serial port.

    The port stays open between requests and is shared by everything in the
    process that talks to the printer: the REST API request threads, the SDCP
    bridge and the UVTools provider. A ChiTuPrinter session holds the lock for
    as long as it is open, so a command, its reply and any follow-up commands
    of the same session can never interleave with another caller's.

    When the port fails or the device node behind it is replaced (USB cable
    unplugged, printer switched off and on), the port is closed and the next
    session opens it again.
    """

    def __init__(self, port_factory: PortFactory = _default_port_factory) -> None:
        self._lock = threading.RLock()
        self._port_factory = port_factory
        self._port: Optional[serial.Serial] = None
        self._port_path: Optional[str] = None
        self._port_identity: Optional[Tuple[int, int]] = None
        self._open_failed = False

    def acquire(self) -> None:
        self._lock.acquire()

    def release(self) -> None:
        self._lock.release()

    def connect(self) -> Optional[serial.Serial]:
        """Return the open port, opening it if needed. None if it cannot be.

        Call with the lock held.
        """
        path = config.get_printer_serial_port()
        if self._port is not None and not self._is_same_device(path):
            logger.info("Printer serial port %s was replaced; reopening it", path)
            self.disconnect()

        if self._port is None:
            port = self._port_factory()
            try:
                port.port = path
                port.open()
            except _PORT_ERRORS as exception:
                if not self._open_failed:
                    logger.warning(
                        "Cannot open printer serial port %s; reporting the "
                        "printer as CLOSED until it can. error=%s",
                        path,
                        exception,
                    )
                self._open_failed = True
                return None
            self._port = port
            self._port_path = path
            self._port_identity = _device_identity(path)
            self._open_failed = False
            logger.info("Opened printer serial port %s", path)
        return self._port

    def disconnect(self) -> None:
        """Close the port, so that the next session opens it again.

        Call with the lock held.
        """
        port = self._port
        self._port = None
        self._port_path = None
        self._port_identity = None
        if port is None:
            return
        try:
            port.close()
        except _PORT_ERRORS as exception:
            logger.debug("Error closing printer serial port: %s", exception)

    def _is_same_device(self, path: str) -> bool:
        if path != self._port_path:
            return False
        if self._port_identity is None:
            # The port opened, but there was nothing to stat (not a device
            # node path). Rely on I/O errors to notice that it went away.
            return True
        return _device_identity(path) == self._port_identity


_shared_connection = SerialConnection()


class ChiTuPrinter:
    """A session with the printer over the shared serial connection.

    Opening the session (``open()`` or ``with ChiTuPrinter() as printer:``)
    waits for exclusive use of the serial port and keeps it until the session
    is closed. Keep sessions short: other callers wait meanwhile.
    """

    # Track serial / printer connection status to allow disconnects
    _is_connected = False
    _session_open = False

    def __init__(self, connection: Optional[SerialConnection] = None) -> None:
        self._connection: SerialConnection = (
            connection if connection is not None else _shared_connection
        )
        self._port: Optional[serial.Serial] = None

    @property
    def _serial_port(self) -> serial.Serial:
        port = self._port
        if port is None:
            raise serial.SerialException("printer serial port is not open")
        return port

    def _extract_response_with_regex(self, regex: str, data: str) -> Match[str]:
        match = re.search(regex, data)
        if match is None:
            raise UnexpectedPrinterResponse(data)
        return match

    def open(self) -> None:
        if self._session_open:
            return
        self._connection.acquire()
        try:
            port = self._connection.connect()
        except BaseException:
            self._connection.release()
            raise
        self._session_open = True
        self._port = port
        self._is_connected = port is not None

    def close(self) -> None:
        """End the session. The port itself stays open for the next one."""
        if not self._session_open:
            return
        self._session_open = False
        self._is_connected = False
        self._port = None
        self._connection.release()

    def _drop_connection(self) -> None:
        """Forget a port that failed, so the next session reopens it."""
        self._is_connected = False
        self._port = None
        if self._session_open:
            self._connection.disconnect()

    def __enter__(self) -> "ChiTuPrinter":
        self.open()
        return self

    def __exit__(
        self,
        exc_type: Optional[Type[BaseException]],
        exc_value: Optional[BaseException],
        traceback: Optional[TracebackType],
    ) -> bool:
        if exc_value is not None and isinstance(exc_value, _PORT_ERRORS):
            self._drop_connection()
        self.close()
        return False

    def get_firmware_version(self) -> str:
        data = self._send_and_read(b"M4002")
        return self._extract_response_with_regex("^ok ([a-zA-Z0-9_.]+)\n$", data).group(
            1
        )

    def get_state(self) -> str:
        return self._send_and_read(b"M4000")

    def get_print_status(self) -> PrintStatus:
        current_byte = 0
        total_bytes = 0
        z_pos_mm: Optional[float] = None
        if self._is_connected:
            match = None
            data = ""
            try:
                for _ in range(3):
                    data = self._send_and_read_until_contains(
                        b"M4000",
                        "D:",
                        max_readline_attempts=30,
                        read_timeout_secs=3.0,
                    )
                    logger.debug("M4000 raw response: %r", data)
                    match = re.search("D:([0-9]+)/([0-9]+)/([0-9]+)", data)
                    if match is not None:
                        break
            except _PORT_ERRORS as exception:
                logger.warning(
                    "Serial exception while reading M4000; "
                    "treating printer as CLOSED. error=%s",
                    exception,
                )
                self._drop_connection()
                return PrintStatus(state=PrinterState.CLOSED)
            if match is None:
                if "ok" in data:
                    return PrintStatus(state=PrinterState.IDLE)
                logger.warning(
                    "M4000 returned no parseable status payload; "
                    "treating printer as CLOSED. last_response=%r",
                    data,
                )
                return PrintStatus(state=PrinterState.CLOSED)

            current_byte = int(match.group(1))
            total_bytes = int(match.group(2))
            is_paused = match.group(3) == "1"
            z_match = re.search(r"Z:(-?[0-9]+\.[0-9]+)", data)
            if z_match is not None:
                z_pos_mm = float(z_match.group(1))
            logger.debug(
                "M4000 parsed D: current=%s total=%s paused_flag=%s z=%s",
                current_byte,
                total_bytes,
                match.group(3),
                z_pos_mm,
            )

            if total_bytes == 0:
                return PrintStatus(state=PrinterState.IDLE)

            if current_byte == 0:
                state = PrinterState.STARTING_PRINT
            elif is_paused:
                state = PrinterState.PAUSED
            else:
                state = PrinterState.PRINTING
        else:
            state = PrinterState.CLOSED

        return PrintStatus(
            state=state,
            current_byte=current_byte,
            total_bytes=total_bytes,
            z_pos_mm=z_pos_mm,
        )

    def get_z_pos(self) -> float:
        data = self._send_and_read(b"M114")
        return float(self._extract_response_with_regex("Z:([0-9.]+)", data).group(1))

    def get_selected_file(self) -> str:
        if not self._is_connected:
            return ""

        # SerialException mid-read is now converted to UnexpectedPrinterResponse
        # by _send_and_read, so it propagates to retry()/api.py which degrades
        # to CLOSED state — no need to catch it here.
        data = self._send_and_read(b"M4006")
        selected_file = str(
            self._extract_response_with_regex("ok '([^']+)'\r\n", data).group(1)
        )
        # normalize the selected file by removing the leading slash, which is
        # sometimes returned by the printer
        return re.sub("^/", "", selected_file)

    def select_file(self, filename: str) -> None:
        response = self._send_and_read((f"M23 /{filename}").encode())
        if "File opened" not in response and "File selected" not in response:
            raise UnexpectedPrinterResponse(response)

    def move_by(self, z_dist_mm: float, mm_per_min: int = 600) -> None:
        response = self._send_and_read(
            (f"G0 Z{z_dist_mm:.1f} F{mm_per_min} I0").encode()
        )
        if "ok" not in response:
            raise UnexpectedPrinterResponse(response)

    def move_to(self, z_pos: float) -> str:
        return self._send_and_read((f"G0 Z{z_pos:.1f}").encode())

    def move_to_home(self) -> None:
        response = self._send_and_read(b"G28")
        if "ok" not in response:
            raise UnexpectedPrinterResponse(response)

    def start_printing(self, filename: str) -> None:
        # the printer's firmware is weird when the file is in a subdirectory. we need to
        # send M23 to select the file with its full path and then M6030 with just the
        # basename.
        self.select_file(filename)
        response = self._send_and_read(
            (f"M6030 '{os.path.basename(filename)}'").encode(),
            # the mainboard takes longer to reply to this command, so we override the
            # timeout to 2 seconds
            timeout_secs=2.0,
        )
        if "ok" not in response:
            raise UnexpectedPrinterResponse(response)

    def pause_printing(self) -> None:
        response = self._send_and_read(b"M25")
        if "ok" not in response:
            raise UnexpectedPrinterResponse(response)

    def resume_printing(self) -> None:
        response = self._send_and_read(b"M24")
        if "ok" in response:
            return
        if _BUSY_RESPONSE.match(response):
            raise PrinterBusy(response)
        raise UnexpectedPrinterResponse(response)

    def stop_printing(self) -> None:
        response = self._send_and_read(b"M33")
        if "Error" in response or "Er" in response:
            raise UnexpectedPrinterResponse(response)

    def stop_motors(self) -> None:
        response = self._send_and_read(b"M112")
        if "ok" not in response:
            raise UnexpectedPrinterResponse(response)

    def reboot(self, delay_in_ms: int = 0) -> None:
        self._send((f"M6040 I{delay_in_ms}").encode())

    def _send_and_read(self, data: bytes, timeout_secs: Optional[float] = None) -> str:
        if not self._is_connected:
            raise UnexpectedPrinterResponse("")
        try:
            self._serial_port.reset_input_buffer()
            self._serial_port.reset_output_buffer()

            self._send(data + b"\r\n")

            original_timeout = self._serial_port.timeout
            if timeout_secs is not None:
                self._serial_port.timeout = timeout_secs
            # A single readline often times out (default 0.1s) before the board
            # replies, yielding ''. Retrying readline without re-sending avoids
            # flaky UnexpectedPrinterResponse on /api/print_status and elsewhere.
            max_empty_line_reads = 15
            response = ""
            for _ in range(max_empty_line_reads):
                line = self._serial_port.readline().decode("utf-8")
                if line:
                    response = line
                    break
            if timeout_secs is not None:
                self._serial_port.timeout = original_timeout
            # TODO actually read the rest of the response instead of just
            # flushing it like this
            self._serial_port.read(size=1024)
            return response
        except _PORT_ERRORS as exception:
            # Cable unplugged / kernel closed the tty mid-read. Drop the port
            # so subsequent calls short-circuit and the next session reopens
            # it, and surface a typed error so callers (and retry()) can react.
            logger.warning(
                "Serial exception during _send_and_read(%r); "
                "treating printer as disconnected. error=%s",
                data,
                exception,
            )
            self._drop_connection()
            raise UnexpectedPrinterResponse("") from exception

    def _send_and_read_until_contains(
        self,
        data: bytes,
        expected_substring: str,
        *,
        max_readline_attempts: int = 20,
        read_timeout_secs: float = 2.0,
    ) -> str:
        self._serial_port.reset_input_buffer()
        self._serial_port.reset_output_buffer()
        self._send(data + b"\r\n")

        original_timeout = self._serial_port.timeout
        self._serial_port.timeout = 0.1

        deadline = time.monotonic() + read_timeout_secs
        response = ""
        attempts = 0
        while attempts < max_readline_attempts and time.monotonic() < deadline:
            line = self._serial_port.readline().decode("utf-8")
            attempts += 1
            if expected_substring in line:
                response = line
                break
            if line:
                response = line

        self._serial_port.timeout = original_timeout
        self._serial_port.read(size=1024)
        return response

    def _send(self, data: bytes) -> None:
        self._serial_port.write(data)
