"""A printer that runs Odyssey, the open firmware of the Open Resin Alliance.

It has an HTTP interface, open to whoever is on the network, and prints
``.sl1`` files from its own memory. Written from what its version of
September 2026 answers; nothing of it is copied here.
"""

import logging
import time
from pathlib import Path
from typing import Any, Callable, Dict, Optional
from urllib.parse import quote

from mariner.exceptions import (
    CommandNotSent,
    FileNotSelected,
    UnexpectedPrinterResponse,
)
from mariner.printer import (
    PrinterState,
    PrintStatus,
    has_control_character,
    is_safe_for_printer,
)
from mariner.server.links import NotSent, nobody_there
from mariner.server.links.plain_http import Http

logger: logging.Logger = logging.getLogger(__name__)

PORT = 12357
# How long it may take to say that it prints, once told to.
BEGINS_WITHIN_SECS = 5.0
_LOOKS_EVERY_SECS = 0.5
MOST_LAYERS = 1_000_000
_LONGEST_NAME = 255


def _count(value: object) -> Optional[int]:
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value if 0 <= value <= MOST_LAYERS else None


def status_of(told: Dict[str, Any]) -> tuple[PrintStatus, str]:
    """What *told*, its answer about itself, comes to, and the file it prints.

    Raises UnexpectedPrinterResponse where it does not say clearly.
    """
    status, paused = told.get("status"), told.get("paused")
    if status == "Shutdown":
        # Its machine is off, or not ready yet.
        return PrintStatus(state=PrinterState.CLOSED, silent=True), ""
    if status == "Idle":
        return PrintStatus(state=PrinterState.IDLE, counters_seen=True), ""
    if status != "Printing" or not isinstance(paused, bool):
        raise UnexpectedPrinterResponse("status")
    printed = told.get("print_data")
    printed = printed if isinstance(printed, dict) else {}
    about = printed.get("file_data")
    name = about.get("name") if isinstance(about, dict) else None
    if (
        not isinstance(name, str)
        or len(name) > _LONGEST_NAME
        or has_control_character(name)
    ):
        name = ""
    # The layers before the one under way.
    done, layers = _count(told.get("layer")), _count(printed.get("layer_count"))
    if not layers or done is None:
        done = layers = None
    return (
        PrintStatus(
            state=PrinterState.PAUSED if paused else PrinterState.PRINTING,
            counters_seen=True,
            layer=None if done is None or layers is None else min(done + 1, layers),
            layer_count=layers,
        ),
        name,
    )


class OdysseyPrinter:
    def __init__(self, address: str, port: int = PORT) -> None:
        self._http = Http(address, port)
        self._selected = ""

    def __enter__(self) -> "OdysseyPrinter":
        return self

    def __exit__(self, *_: object) -> None:
        pass

    def get_firmware_version(self) -> str:
        version = self._http.ask("GET", "/version").read().get("version")
        if not isinstance(version, str) or not version:
            raise UnexpectedPrinterResponse("version")
        return version[:64]

    def get_print_status(self) -> PrintStatus:
        try:
            said = self._http.ask("GET", "/status").read()
        except CommandNotSent as error:
            return PrintStatus(
                state=PrinterState.CLOSED, silent=nobody_there(error.__cause__)
            )
        status, self._selected = status_of(said)
        return status

    def get_selected_file(self) -> str:
        return self._selected

    def start_printing(self, filename: str) -> None:
        """Print a file sent before (see ``send``)."""
        if not is_safe_for_printer(filename):
            raise ValueError(f"unsafe filename for the printer: {filename!r}")
        name = Path(filename).name
        said = self._http.ask("POST", "/print/start", filename=name)
        if 400 <= said.status < 500:
            # Turned down: nothing begins.
            raise FileNotSelected(f"HTTP {said.status}")
        self._obeyed(said.status)
        # It answers before it looks at the file, and says nothing if it is
        # not to its taste.
        gives_up_at = time.monotonic() + BEGINS_WITHIN_SECS
        while True:
            if self._is_printing():
                return
            if time.monotonic() >= gives_up_at:
                raise UnexpectedPrinterResponse("it does not begin")
            time.sleep(_LOOKS_EVERY_SECS)

    def _is_printing(self) -> bool:
        try:
            state = self.get_print_status().state
        except UnexpectedPrinterResponse:
            # One answer lost says nothing: it is asked again.
            return False
        return state in (PrinterState.PRINTING, PrinterState.PAUSED)

    def pause_printing(self) -> None:
        self._obeyed(self._http.ask("POST", "/print/pause").status)

    def resume_printing(self) -> None:
        self._obeyed(self._http.ask("POST", "/print/resume").status)

    def stop_printing(self) -> None:
        self._obeyed(self._http.ask("POST", "/print/cancel").status)

    def reboot(self, delay_in_ms: int = 0) -> None:
        # It can only be shut down.
        raise CommandNotSent("")

    def _obeyed(self, status: int) -> None:
        if status != 200:
            raise UnexpectedPrinterResponse(f"HTTP {status}")

    def send(self, path: Path, told: Callable[[int, int], bool]) -> None:
        """Send the file at *path* to the printer. Raises NotSent."""
        size = path.stat().st_size
        said = self._http.send_form("/files", "file", path, told)
        if said.status != 200:
            logger.warning("The printer refused the file: HTTP %s", said.status)
            raise NotSent()
        try:
            read = self._http.ask("GET", f"/files/{quote(path.name, safe='')}/metadata")
            about = read.read().get("file_data")
        except (CommandNotSent, UnexpectedPrinterResponse) as error:
            raise NotSent() from error
        if not isinstance(about, dict) or about.get("file_size") != size:
            logger.warning("The printer does not have the whole file")
            raise NotSent()
