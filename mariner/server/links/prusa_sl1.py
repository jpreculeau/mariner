"""A Prusa SL1 or SL1S, through what its maker calls PrusaLink.

Its HTTP interface asks for a password, shown on its screen, unless that was
switched off there. It prints ``.sl1`` files from its own memory. Written from
what its firmware of 2025 answers; nothing of it is copied here.
"""

import logging
import threading
import time
from pathlib import Path
from typing import Any, Callable, Dict, NamedTuple, Optional, Tuple
from urllib.parse import quote

from mariner import config
from mariner.exceptions import (
    CommandNotSent,
    FileNotSelected,
    PausedCannotStop,
    PrinterBusy,
    UnexpectedPrinterResponse,
)
from mariner.printer import (
    PrinterState,
    PrintStatus,
    has_control_character,
    is_safe_for_printer,
)
from mariner.server.links import NotSent, nobody_there
from mariner.server.links.plain_http import Answer, Http, PasswordRefused

logger: logging.Logger = logging.getLogger(__name__)

PORT = 80
# The only one there is.
USER = "maker"
# It looks at the file before it says that it prints.
BEGINS_WITHIN_SECS = 30.0
KNOWN_WITHIN_SECS = 5.0
_LOOKS_EVERY_SECS = 1.0
# It shuts out for a while who is wrong too often.
_REFUSED_FOR_SECS = 60.0
MOST_LAYERS = 1_000_000
_LONGEST_NAME = 255

# Its states, in its words. The others are neither a print nor surely rest.
_AT_REST = ("Ready", "Finished", "Stopped")
_STATES: Dict[str, PrinterState] = {
    "Printing": PrinterState.PRINTING,
    # It waits for somebody, before the print or during it.
    "Pour in resin": PrinterState.PAUSED,
    "Feed me": PrinterState.PAUSED,
}


class _Job(NamedTuple):
    """What does not change during a print, asked for once."""

    id: int
    name: str
    layers: Optional[int]


_lock = threading.Lock()
_jobs: Dict[str, _Job] = {}
# The password that was refused at an address, and when.
_refused: Dict[str, Tuple[str, float]] = {}


def forget_everything() -> None:
    with _lock:
        _jobs.clear()
        _refused.clear()


def _count(value: object) -> Optional[int]:
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value if 0 <= value <= MOST_LAYERS else None


def _within(told: Dict[str, Any], *names: str) -> Any:
    """What *told* holds under *names*, one inside the other; None if not."""
    found: Any = told
    for name in names:
        found = found.get(name) if isinstance(found, dict) else None
    return found


class PrusaSl1Printer:
    def __init__(self, address: str, port: int = PORT) -> None:
        self._address = address
        self._password: str = config.get_printer_link_password()
        self._http = Http(
            address, port, (USER, self._password) if self._password else None
        )
        self._selected = ""

    def __enter__(self) -> "PrusaSl1Printer":
        return self

    def __exit__(self, *_: object) -> None:
        pass

    def _ask(self, method: str, path: str) -> Answer:
        with _lock:
            refused = _refused.get(self._address)
        if (
            refused is not None
            and refused[0] == self._password
            and time.monotonic() - refused[1] < _REFUSED_FOR_SECS
        ):
            raise UnexpectedPrinterResponse("the password was refused")
        try:
            return self._http.ask(method, path)
        except PasswordRefused:
            logger.warning("The printer refuses the password, or asks for one")
            with _lock:
                _refused[self._address] = (self._password, time.monotonic())
            raise

    def get_firmware_version(self) -> str:
        version = self._ask("GET", "/api/version").read().get("firmware")
        if not isinstance(version, str) or not version:
            raise UnexpectedPrinterResponse("version")
        return version[:64]

    def get_print_status(self) -> PrintStatus:
        self._selected = ""
        try:
            told = self._ask("GET", "/api/v1/status").read()
        except CommandNotSent as error:
            return PrintStatus(
                state=PrinterState.CLOSED, silent=nobody_there(error.__cause__)
            )
        said = _within(told, "printer", "state")
        if not isinstance(said, str):
            raise UnexpectedPrinterResponse("state")
        number = _count(_within(told, "job", "id"))
        state = _STATES.get(said)
        if said == "Busy" and number is not None:
            # With a print of its own under way: it sees to its tank.
            state = PrinterState.PRINTING
        if state is None:
            return PrintStatus(state=PrinterState.IDLE, counters_seen=said in _AT_REST)
        job = self._job(number)
        layer = _count(_within(told, "job", "current_layer"))
        if job is not None:
            self._selected = job.name
        layers = None if job is None else job.layers
        percent = _count(_within(told, "job", "progress"))
        if layer is not None and layers and layer > layers:
            layer = layers
        return PrintStatus(
            state=state,
            counters_seen=True,
            layer=layer,
            layer_count=layers or None,
            percent=None if percent is None else float(min(percent, 100)),
        )

    def _job(self, number: Optional[int]) -> Optional[_Job]:
        if number is None:
            return None
        with _lock:
            known = _jobs.get(self._address)
        if known is not None and known.id == number:
            return known
        try:
            # The older part of its interface alone has how many layers there
            # are, and fails with some firmwares. Asked first: it does not say
            # which print it speaks of.
            older = self._ask("GET", "/api/job")
            layers = older.read() if older.status == 200 else {}
            told = self._ask("GET", "/api/v1/job").read()
        except (CommandNotSent, UnexpectedPrinterResponse):
            # Told next time: that it prints is known.
            return None
        name = _within(told, "file", "name")
        if told.get("id") != number or not isinstance(name, str):
            return None
        if len(name) > _LONGEST_NAME or has_control_character(name):
            name = ""
        job = _Job(number, name, _count(_within(layers, "job", "file", "layers")))
        with _lock:
            _jobs[self._address] = job
        return job

    def get_selected_file(self) -> str:
        return self._selected

    def _path_of(self, name: str) -> str:
        return "/api/v1/files/local/" + quote(name, safe="")

    def start_printing(self, filename: str) -> None:
        """Print a file sent before (see ``send``)."""
        if not is_safe_for_printer(filename):
            raise ValueError(f"unsafe filename for the printer: {filename!r}")
        said = self._ask("POST", self._path_of(Path(filename).name))
        if 400 <= said.status < 500:
            # Turned down: nothing begins.
            raise FileNotSelected(f"HTTP {said.status}")
        if said.status == 500 and self._is_at_rest():
            # What it says when it is not calibrated, or something is amiss.
            raise FileNotSelected("HTTP 500")
        self._obeyed(said)
        gives_up_at = time.monotonic() + BEGINS_WITHIN_SECS
        while not self._is_printing():
            if time.monotonic() >= gives_up_at:
                raise UnexpectedPrinterResponse("it does not begin")
            time.sleep(_LOOKS_EVERY_SECS)

    def _is_at_rest(self) -> bool:
        try:
            status = self.get_print_status()
        except UnexpectedPrinterResponse:
            return False
        return status.state == PrinterState.IDLE and status.counters_seen

    def _is_printing(self) -> bool:
        try:
            state = self.get_print_status().state
        except UnexpectedPrinterResponse:
            # One answer lost says nothing: it is asked again.
            return False
        return state in (PrinterState.PRINTING, PrinterState.PAUSED)

    def pause_printing(self) -> None:
        self._of_job("PUT", "/pause")

    def resume_printing(self) -> None:
        self._of_job("PUT", "/resume")

    def stop_printing(self) -> None:
        self._of_job("DELETE", "")

    def reboot(self, delay_in_ms: int = 0) -> None:
        # Its interface has no such command.
        raise CommandNotSent("")

    def _of_job(self, method: str, what: str) -> None:
        try:
            told = self._ask("GET", "/api/v1/status").read()
        except UnexpectedPrinterResponse as error:
            raise CommandNotSent("") from error
        number = _count(_within(told, "job", "id"))
        if number is None:
            raise CommandNotSent("")
        if method == "DELETE" and _within(told, "printer", "state") == "Feed me":
            raise PausedCannotStop()
        said = self._ask(method, f"/api/v1/job/{number}{what}")
        if said.status == 500:
            # So it answers a command that is not for what it is doing.
            raise PrinterBusy("HTTP 500")
        self._obeyed(said)

    def _obeyed(self, said: Answer) -> None:
        if said.status not in (200, 201, 204):
            raise UnexpectedPrinterResponse(f"HTTP {said.status}")

    def _size_there(self, path: Path) -> object:
        """What it says the file holds: it takes a moment to know."""
        gives_up_at = time.monotonic() + KNOWN_WITHIN_SECS
        while True:
            said = self._ask("GET", self._path_of(path.name))
            size = said.read().get("size") if said.status != 404 else None
            if size == path.stat().st_size or time.monotonic() >= gives_up_at:
                return size
            time.sleep(_LOOKS_EVERY_SECS)

    def send(self, path: Path, told: Callable[[int, int], bool]) -> None:
        """Send the file at *path* to the printer. Raises NotSent."""
        try:
            # Also has it say what is to be proved: the file goes once.
            self.get_firmware_version()
            said = self._http.send(
                "PUT",
                self._path_of(path.name),
                {"Content-Type": "application/octet-stream", "Overwrite": "?1"},
                path,
                told,
            )
            self._obeyed(said)
            size = self._size_there(path)
        except (CommandNotSent, UnexpectedPrinterResponse) as error:
            logger.info("The file was not sent to the printer: %r", error)
            raise NotSent() from error
        if size != path.stat().st_size:
            logger.warning("The printer does not have the whole file")
            raise NotSent()
