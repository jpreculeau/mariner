"""A printer of the first SDCP, as the Saturn 3 Ultra came with: watched only.

Asked over UDP, it says all that it does in one answer. For anything else it
wants a server of its own to speak to, which Meepearl does not offer.
"""

import json
import socket
from typing import Any, Dict, Optional

from mariner.exceptions import UnexpectedPrinterResponse
from mariner.printer import PrinterState, PrintStatus
from mariner.server.links import NotAPrinterAddress, resolve
from mariner.server.links.watched import MOST_LAYERS, WatchedPrinter, as_name

PORT = 3000
ANSWER_SECS = 2.0
# A datagram can be lost, and nobody says so.
_TRIES = 2
_MOST_BYTES: int = 16 * 1024
_ASKED = b"M99999"
_READY = 0
# Between prints: none yet, or the last one is over.
_NOT_PRINTING = (0, 16)
# It shows a layer, or goes from one to the next.
_PRINTING = (2, 3, 4)


def _count(value: object) -> Optional[int]:
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value if 0 <= value <= MOST_LAYERS else None


def _part(told: Any, name: str) -> Dict[str, Any]:
    found = told.get(name) if isinstance(told, dict) else None
    return found if isinstance(found, dict) else {}


class FirstSdcpPrinter(WatchedPrinter):
    def __init__(self, address: str, port: int = PORT) -> None:
        super().__init__(address)
        self._port = port

    def _ask(self) -> Optional[Dict[str, Any]]:
        """What it says of itself; None if it says nothing."""
        ip = resolve(self._address)
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as asking:
            # Connected, nobody else's answer is taken.
            asking.connect((ip, self._port))
            for _ in range(_TRIES):
                asking.settimeout(ANSWER_SECS)
                asking.send(_ASKED)
                try:
                    said = asking.recv(_MOST_BYTES)
                except TimeoutError:
                    continue
                try:
                    read = json.loads(said)
                except (ValueError, RecursionError) as error:
                    raise UnexpectedPrinterResponse("not JSON") from error
                return _part(read, "Data")
        return None

    def get_firmware_version(self) -> str:
        try:
            told = self._ask()
        except (OSError, NotAPrinterAddress) as error:
            raise UnexpectedPrinterResponse("version") from error
        version = _part(told, "Attributes").get("FirmwareVersion")
        if not isinstance(version, str) or not version:
            raise UnexpectedPrinterResponse("version")
        return version[:64]

    def get_print_status(self) -> PrintStatus:
        self._selected = ""
        try:
            told = self._ask()
        except (OSError, NotAPrinterAddress) as error:
            silent = isinstance(error, (ConnectionRefusedError, TimeoutError))
            return PrintStatus(state=PrinterState.CLOSED, silent=silent)
        if told is None:
            return PrintStatus(state=PrinterState.CLOSED, silent=True)
        status = _part(told, "Status")
        about = _part(status, "PrintInfo")
        busy, doing = _count(status.get("CurrentStatus")), _count(about.get("Status"))
        if busy is None or doing is None:
            raise UnexpectedPrinterResponse("status")
        if doing not in _PRINTING:
            # What the other numbers mean is not known.
            at_rest = busy == _READY and doing in _NOT_PRINTING
            return PrintStatus(state=PrinterState.IDLE, counters_seen=at_rest)
        self._selected = as_name(about.get("Filename"))
        layer, layers = _count(about.get("CurrentLayer")), _count(
            about.get("TotalLayer")
        )
        if layer is None or not layers or layer > layers:
            layer = layers = None
        return PrintStatus(
            state=PrinterState.PRINTING,
            layer=layer,
            layer_count=layers,
            counters_seen=True,
        )
