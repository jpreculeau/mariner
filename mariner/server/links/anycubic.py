"""An Anycubic printer with a network connection of its own: watched only.

It answers in one line of text, from ``getstatus`` to ``end``. Nobody wrote what
its numbers are: those taken for the layers are, as long as the percentage
between them agrees.
"""

import socket
import time
from typing import (
    Dict,
    List,
    Optional,
    Tuple,
)

from mariner.exceptions import UnexpectedPrinterResponse
from mariner.printer import PrinterState, PrintStatus
from mariner.server.links import NotAPrinterAddress, nobody_there, resolve
from mariner.server.links.watched import MOST_LAYERS, WatchedPrinter, as_name

PORT = 6000
CONNECT_SECS = 4.0
ANSWER_SECS = 6.0
_MOST_BYTES = 4096
_ASKED = b"getstatus,"
_END = b",end"
# What it writes the names in.
_ENCODING = "gbk"
_STATES: Dict[str, PrinterState] = {
    "stop": PrinterState.IDLE,
    "finish": PrinterState.IDLE,
    "print": PrinterState.PRINTING,
    "pause": PrinterState.PAUSED,
}


def _layers(parts: List[str]) -> Tuple[Optional[int], Optional[int]]:
    """The layer under way and how many there are, or neither."""
    try:
        layers, percent, layer = (int(part) for part in parts[3:6])
    except ValueError:
        return None, None
    if not 0 < layer <= layers <= MOST_LAYERS:
        return None, None
    return (layer, layers) if abs(100 * layer / layers - percent) <= 1 else (None, None)


class AnycubicPrinter(WatchedPrinter):
    def __init__(self, address: str, port: int = PORT) -> None:
        super().__init__(address)
        self._port = port

    def _answer(self, asking: socket.socket) -> bytes:
        gives_up_at = time.monotonic() + ANSWER_SECS
        asking.sendall(_ASKED)
        said = b""
        while not said.rstrip().endswith(_END):
            left = gives_up_at - time.monotonic()
            if left <= 0 or len(said) > _MOST_BYTES:
                raise UnexpectedPrinterResponse("no end")
            asking.settimeout(left)
            piece = asking.recv(1024)
            if not piece:
                raise UnexpectedPrinterResponse("cut short")
            said += piece
        return said

    def get_print_status(self) -> PrintStatus:
        self._selected = ""
        try:
            ip = resolve(self._address)
            asking = socket.create_connection((ip, self._port), CONNECT_SECS)
        except (OSError, NotAPrinterAddress) as error:
            return PrintStatus(state=PrinterState.CLOSED, silent=nobody_there(error))
        with asking:
            try:
                said = self._answer(asking)
            except OSError as error:
                raise UnexpectedPrinterResponse(type(error).__name__) from error
        parts = said.decode(_ENCODING, errors="replace").strip().split(",")
        state = _STATES.get(parts[1].strip()) if parts[0] == "getstatus" else None
        if state is None:
            raise UnexpectedPrinterResponse("status")
        if state == PrinterState.IDLE:
            return PrintStatus(state=state, counters_seen=True)
        if len(parts) > 3:
            # The name, and after the bar what the printer itself calls it.
            self._selected = as_name(parts[2].rsplit("/", 1)[0])
        layer, layers = _layers(parts)
        return PrintStatus(
            state=state, layer=layer, layer_count=layers, counters_seen=True
        )
