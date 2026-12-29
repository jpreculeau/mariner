import errno
import logging
import os
import re
import threading
import time
import unicodedata
from dataclasses import dataclass
from enum import Enum
from types import TracebackType
from typing import (
    Callable,
    FrozenSet,
    Match,
    Optional,
    Tuple,
    Type,
)

import serial

from mariner import config, exchanges
from mariner.exceptions import (
    CommandNotSent,
    FileNotSelected,
    PrinterBusy,
    UnexpectedPrinterResponse,
)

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


# What opening a serial device that is not there fails with.
_NO_SUCH_DEVICE: FrozenSet[int] = frozenset({errno.ENOENT, errno.ENODEV, errno.ENXIO})

# Control characters (C0, DEL and C1, which includes NEL), and the LINE and
# PARAGRAPH SEPARATOR characters.
_LINE_BREAKING_CATEGORIES: FrozenSet[str] = frozenset({"Cc", "Zl", "Zp"})


def has_control_character(value: str) -> bool:
    """Whether *value* holds a character that would break a line.

    That is a command line sent to the printer, and also a line of the log:
    some of these characters mean nothing to the printer but end a line for
    a program reading the log.
    """
    return any(
        unicodedata.category(character) in _LINE_BREAKING_CATEGORIES
        for character in value
    )


def is_safe_for_printer(path: str) -> bool:
    """Whether *path* can be placed in a command line sent to the printer.

    A line break would start a second command, and a single quote would end
    the quoted file name of the print command early. Text that is not valid
    Unicode cannot be sent at all. ``/`` is fine: a file in a subdirectory
    is selected by its relative path.
    """
    if not path or "'" in path or has_control_character(path):
        return False
    try:
        path.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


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
    # Whether the printer's answer carried its print counters (the "D:"
    # field). An answer of nothing but "ok" also reads as IDLE, but says
    # nothing about a print; this tells the two apart.
    counters_seen: bool = False
    # Whether the printer is positively known to have sent nothing: it was
    # asked and not one byte came back, or its serial device is not there at
    # all. That is what a printer that is switched off looks like. False
    # whenever it is not known, such as when the port could not be opened
    # for another reason or failed while it was being read.
    silent: bool = False
    # The layer under way, the first being 1, and how many there are, where the
    # printer says so itself: over the serial line, they come from the file.
    layer: Optional[int] = None
    layer_count: Optional[int] = None
    # How much of the print it says is done, out of 100, if it does.
    percent: Optional[float] = None
    # Whether it is taking a file, or seeing that it has it whole.
    receiving: bool = False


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
        # Whether the last attempt to open the port found no device there.
        self.device_is_missing = False
        # What the last attempt to open the port failed with, as the class
        # of the error and its number, never its message (which has the
        # path of the device). None while the port is open.
        self.last_open_error: Optional[str] = None
        # Whether it was said that the printer gives no answer that can be
        # read. Said once until it does: it may be off for the whole day,
        # and is asked all the same.
        self.no_answer_said = False
        # How many times it left a question without its answer, or the line
        # failed, whoever was asking: it may have been switched off meanwhile.
        self.unanswered = 0
        # What the board last said its firmware is. Forgotten by
        # ``forget_firmware_version`` when the board turns out closed.
        self.firmware_version: Optional[str] = None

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
                code = getattr(exception, "errno", None)
                self.device_is_missing = code in _NO_SUCH_DEVICE
                self.last_open_error = type(exception).__name__ + (
                    "" if code is None else f", errno {code}"
                )
                return None
            self._port = port
            self._port_path = path
            self._port_identity = _device_identity(path)
            self._open_failed = False
            self.device_is_missing = False
            self.last_open_error = None
            logger.info("Opened printer serial port %s", path)
        return self._port

    def disconnect(self) -> None:
        """Close the port, so that the next session opens it again.

        Call with the lock held.
        """
        self.unanswered += 1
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


def retained_firmware_version() -> Optional[str]:
    """What the board last said its firmware is, without asking it."""
    return _shared_connection.firmware_version


def forget_firmware_version() -> None:
    """Forget it: the board may come back with another one."""
    _shared_connection.firmware_version = None


def port_state() -> Tuple[str, Optional[str]]:
    """How the port stands, and what the last attempt to open it failed with.

    The port is not touched: this says what the last session found. One of
    "open", "missing" (no device there), "failed" (there, but not opened)
    and "not_opened" (not tried yet, or let go of after an error).
    """
    connection = _shared_connection
    if connection._port is not None:
        return ("open", None)
    if connection.device_is_missing:
        return ("missing", connection.last_open_error)
    if connection._open_failed:
        return ("failed", connection.last_open_error)
    return ("not_opened", None)


class ChiTuPrinter:
    """A session with the printer over the shared serial connection.

    Opening the session (``open()`` or ``with ChiTuPrinter() as printer:``)
    waits for exclusive use of the serial port and keeps it until the session
    is closed. Keep sessions short: other callers wait meanwhile.
    """

    # Track serial / printer connection status to allow disconnects
    _is_connected = False
    # Whether the last attempt to open the port found no device there.
    _device_is_missing = False
    # Whether any byte came from the printer during the current
    # get_print_status call, including bytes found waiting before a
    # question and bytes arriving after an attempt's deadline. Only
    # get_print_status resets and reads it.
    _heard = False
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
        # Unplugged, as opposed to busy, forbidden or out of reach for a
        # reason that says nothing about the printer.
        self._device_is_missing = port is None and self._connection.device_is_missing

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
        version = self._extract_response_with_regex(
            "^ok ([a-zA-Z0-9_.]+)\r?\n$", data
        ).group(1)
        self._connection.firmware_version = version
        return version

    def get_print_status(self) -> PrintStatus:
        current_byte = 0
        total_bytes = 0
        z_pos_mm: Optional[float] = None
        if self._is_connected:
            match = None
            data = ""
            # Set by the reads below as soon as any byte arrives, even one
            # that comes too late to be read as an answer.
            self._heard = False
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
                    self._connection.unanswered += 1
            except _PORT_ERRORS as exception:
                logger.warning(
                    "Serial exception while reading M4000; "
                    "treating printer as CLOSED. error=%s",
                    exception,
                )
                self._drop_connection()
                # The line failed: that is not the same as hearing nothing.
                return PrintStatus(state=PrinterState.CLOSED)
            no_answer_said = self._connection.no_answer_said
            self._connection.no_answer_said = match is None and "ok" not in data
            if match is None:
                if "ok" in data:
                    return PrintStatus(state=PrinterState.IDLE)
                logger.log(
                    logging.DEBUG if no_answer_said else logging.WARNING,
                    "M4000 returned no parseable status payload; "
                    "treating printer as CLOSED. last_response=%r",
                    data,
                )
                return PrintStatus(state=PrinterState.CLOSED, silent=not self._heard)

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
                return PrintStatus(
                    state=PrinterState.IDLE, z_pos_mm=z_pos_mm, counters_seen=True
                )

            if current_byte == 0:
                state = PrinterState.STARTING_PRINT
            elif is_paused:
                state = PrinterState.PAUSED
            else:
                state = PrinterState.PRINTING
        else:
            return PrintStatus(
                state=PrinterState.CLOSED,
                current_byte=current_byte,
                total_bytes=total_bytes,
                silent=self._device_is_missing,
            )

        return PrintStatus(
            state=state,
            current_byte=current_byte,
            total_bytes=total_bytes,
            z_pos_mm=z_pos_mm,
            counters_seen=True,
        )

    def get_selected_file(self) -> str:
        if not self._is_connected:
            return ""

        # SerialException mid-read is converted to UnexpectedPrinterResponse
        # by _send_and_read, so it propagates to the retry in
        # printer_access._query_printer, which keeps the status and reports
        # no selected file. No need to catch it here.
        data = self._send_and_read(b"M4006")
        selected_file = str(
            self._extract_response_with_regex("ok '([^']+)'\r\n", data).group(1)
        )
        # normalize the selected file by removing the leading slash, which is
        # sometimes returned by the printer
        return re.sub("^/", "", selected_file)

    @staticmethod
    def _check_filename(filename: str) -> None:
        """Refuse a filename that would not stay inside its command line.

        Callers validate names before they get here. This is the last check
        before the wire.
        """
        if not is_safe_for_printer(filename):
            raise ValueError(f"unsafe filename for the printer: {filename!r}")

    def select_file(self, filename: str) -> None:
        """Select *filename* on the printer.

        Raises FileNotSelected if the printer does not confirm, whether it
        answered something else or nothing at all.
        """
        self._check_filename(filename)
        try:
            response = self._send_and_read((f"M23 /{filename}").encode())
        except UnexpectedPrinterResponse as error:
            raise FileNotSelected(error.response) from error
        if "File opened" not in response and "File selected" not in response:
            raise FileNotSelected(response)

    def start_printing(self, filename: str) -> None:
        # the printer's firmware is weird when the file is in a subdirectory. we need to
        # send M23 to select the file with its full path and then M6030 with just the
        # basename.
        # select_file checks the name before anything is sent.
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
        # Silence is not a yes: the print may well be going on. What the
        # printer says when it does stop a print varies with its firmware,
        # so anything said that is not an error is taken for one.
        if not response.strip() or "Error" in response or "Er" in response:
            raise UnexpectedPrinterResponse(response)

    @property
    def unanswered(self) -> int:
        """How many questions had no answer so far, whoever asked them."""
        return self._connection.unanswered

    def find_bottom(self) -> bool:
        """Bring the plate down until it finds where the film is. Whether the
        printer said that it does, or did."""
        return "ok" in self._move(b"G28 Z0")

    def move_plate(self, height_mm: float, speed_mm_per_minute: int) -> None:
        """Bring the plate *height_mm* above the film."""
        self._move(b"G90")
        self._move(f"G0 Z{height_mm:.1f} F{speed_mm_per_minute}".encode())

    def vibrate_plate(
        self,
        at_mm: float,
        to_mm: float,
        speed_mm_per_minute: int,
        times: int,
        secs: float,
    ) -> Optional[float]:
        """Bring the plate from *at_mm* to *to_mm* and back, *times* times, or
        for *secs* seconds. How many times a second it was, if the printer keeps
        to that speed; None if it did not say, once, that it goes there: then it
        was not told to come back."""
        self._move(b"G90")
        there, back = (
            f"G0 Z{height:.3f} F{speed_mm_per_minute}".encode()
            for height in (to_mm, at_mm)
        )
        there_and_back = 120 * abs(to_mm - at_mm) / speed_mm_per_minute
        started = time.monotonic()
        done, answer = 0, ""
        try:
            self._serial_port.reset_input_buffer()
            # Each once the one before is taken: lines that pile up are lost in
            # part, and may then name another height. No answer: switched off,
            # perhaps, and it no longer knows where it is.
            while answer := self._tell(there):
                answer = self._tell(back)
                done += 1
                # Some boards take a move long before it is made.
                early = started + done * there_and_back - time.monotonic()
                time.sleep(max(0.0, early))
                if done == times or not answer or time.monotonic() - started >= secs:
                    break
            else:
                done = 0
        except UnexpectedPrinterResponse as exception:
            exchanges.record(there, exception.response, started)
            raise
        except _PORT_ERRORS as exception:
            exchanges.record(there, "", started, exception)
            self._drop_connection()
            raise UnexpectedPrinterResponse("") from exception
        # Once for all of them: they would drive all others out of the journal.
        exchanges.record(there, answer, started)
        return done / (time.monotonic() - started) if done else None

    def _tell(self, command: bytes) -> str:
        """What the printer answers. "" if nothing for as long as a small move
        takes, or something else than yes: what one says that was just switched
        on, and no longer knows where its plate is."""
        self._send(command + b"\r\n")
        for _ in range(10):
            if line := self._serial_port.readline():
                answer = str(line.decode("utf-8", errors="replace"))
                if "Er" in answer:
                    raise UnexpectedPrinterResponse(answer)
                return answer if answer.startswith("ok") else ""
        self._connection.unanswered += 1
        return ""

    def _move(self, command: bytes) -> str:
        # Silence says nothing: some boards answer once the plate is there.
        response = self._send_and_read(command)
        if "Er" in response:
            raise UnexpectedPrinterResponse(response)
        return response

    def reboot(self, delay_in_ms: int = 0) -> None:
        # No answer is waited for: the printer restarts. A write that fails
        # is reported as not sent; nothing depends on the difference here.
        command = (f"M6040 I{delay_in_ms}").encode()
        started = time.monotonic()
        try:
            self._send(command)
        except _PORT_ERRORS as exception:
            exchanges.record(command, None, started, exception)
            self._drop_connection()
            raise CommandNotSent("") from exception
        exchanges.record(command, None, started)

    def _send_and_read(self, data: bytes, timeout_secs: Optional[float] = None) -> str:
        """Send *data* as one command line and give the first line of the answer.

        Raises CommandNotSent if the line failed before the command was
        written, and UnexpectedPrinterResponse if it failed from then on:
        the printer may then have received the command.
        """
        started = time.monotonic()
        try:
            self._serial_port.reset_input_buffer()
            self._serial_port.reset_output_buffer()
        except _PORT_ERRORS as exception:
            exchanges.record(data, "", started, exception)
            logger.warning(
                "Serial exception before sending %r; "
                "treating printer as disconnected. error=%s",
                data,
                exception,
            )
            self._drop_connection()
            raise CommandNotSent("") from exception

        try:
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
                line = self._serial_port.readline().decode("utf-8", errors="replace")
                if line:
                    response = line
                    break
            exchanges.record(data, response, started)
            if not response:
                self._connection.unanswered += 1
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
            exchanges.record(data, "", started, exception)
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
        started = time.monotonic()
        try:
            if self._serial_port.in_waiting:
                # About to be discarded: the late answer to an earlier question.
                # (Bytes arriving in the instant between this look and the
                # discard below are missed. Nothing short of reading them one
                # by one would close that.)
                self._heard = True
            self._serial_port.reset_input_buffer()
            self._serial_port.reset_output_buffer()
            self._send(data + b"\r\n")

            original_timeout = self._serial_port.timeout
            self._serial_port.timeout = 0.1

            deadline = time.monotonic() + read_timeout_secs
            response = ""
            attempts = 0
            while attempts < max_readline_attempts and time.monotonic() < deadline:
                line = self._serial_port.readline().decode("utf-8", errors="replace")
                attempts += 1
                if line:
                    self._heard = True
                if expected_substring in line:
                    response = line
                    break
                if line:
                    response = line
        except _PORT_ERRORS as exception:
            exchanges.record(data, "", started, exception)
            raise
        exchanges.record(data, response, started)

        self._serial_port.timeout = original_timeout
        if self._serial_port.read(size=1024):
            self._heard = True
        return response

    def _send(self, data: bytes) -> None:
        self._serial_port.write(data)
