"""A Creality Halot, over its WebSocket: watched only.

It wants the password set on its screen, written with DES and a key that is the
same for all: whoever listens on the network can read it.
"""

import asyncio
import base64
import json
from typing import Any, Dict, Optional

import aiohttp
from Crypto.Cipher import DES
from Crypto.Util.Padding import pad

from mariner import config
from mariner.exceptions import UnexpectedPrinterResponse
from mariner.printer import PrinterState, PrintStatus
from mariner.server.links import NotAPrinterAddress, nobody_there, resolve
from mariner.server.links.watched import MOST_LAYERS, WatchedPrinter, as_name

PORT = 18188
CONNECT_SECS = 4.0
ANSWER_SECS = 6.0
_MOST_BYTES: int = 64 * 1024
# It may tell other things before it answers.
_MOST_MESSAGES = 20
_ASKED = "GET_PRINT_STATUS"
_KEY: bytes = bytes.fromhex("6138356539643638")
_AT_REST = ("PRINT_GENERAL", "PRINT_COMPLETE")
_STATES: Dict[str, PrinterState] = {
    "PRINT_PROCESSING": PrinterState.PRINTING,
    # A pause: a print that is stopped is said to end.
    "PRINT_STOP": PrinterState.PAUSED,
    "PRINT_STOPING": PrinterState.PRINTING,
}


def token_of(password: str) -> str:
    written = DES.new(_KEY, DES.MODE_ECB).encrypt(pad(password.encode(), 8))
    return base64.b64encode(written).decode()


class _Unreached(Exception):
    """There is nobody to talk to."""


async def _not_followed(*_: object) -> None:
    raise aiohttp.ClientError("the printer sends elsewhere")


def _count(value: object) -> Optional[int]:
    """It writes its numbers as text."""
    if not isinstance(value, str) or not value.isascii() or not value.isdigit():
        return None
    return int(value) if len(value) < 9 and int(value) <= MOST_LAYERS else None


class HalotPrinter(WatchedPrinter):
    def __init__(self, address: str, port: int = PORT) -> None:
        super().__init__(address)
        self._port = port
        self._token: str = token_of(config.get_printer_link_password())

    async def _status(self, ip: str) -> Dict[str, Any]:
        """What it answers. Raises _Unreached if there is no way to it."""
        # A redirection is followed otherwise, wherever it leads.
        elsewhere = aiohttp.TraceConfig()
        elsewhere.on_request_redirect.append(_not_followed)
        timeout = aiohttp.ClientTimeout(total=None, sock_connect=CONNECT_SECS)
        async with aiohttp.ClientSession(
            timeout=timeout, trace_configs=[elsewhere]
        ) as session:
            try:
                async with asyncio.timeout(CONNECT_SECS):
                    ws = await session.ws_connect(
                        f"ws://{ip}:{self._port}/",
                        max_msg_size=_MOST_BYTES,
                        # pyre-ignore[28]: pyre does not see the fields of attrs.
                        timeout=aiohttp.ClientWSTimeout(ws_close=1.0),
                    )
            except (aiohttp.ClientError, OSError) as error:
                raise _Unreached() from error
            async with ws, asyncio.timeout(ANSWER_SECS):
                await ws.send_json({"cmd": _ASKED, "token": self._token})
                for _ in range(_MOST_MESSAGES):
                    said = await ws.receive()
                    if said.type != aiohttp.WSMsgType.TEXT:
                        break
                    read = json.loads(said.data)
                    if isinstance(read, dict) and read.get("cmd") == _ASKED:
                        return read
        raise UnexpectedPrinterResponse("no answer")

    def get_print_status(self) -> PrintStatus:
        self._selected = ""
        try:
            told = asyncio.run(self._status(resolve(self._address)))
        except (OSError, NotAPrinterAddress, _Unreached) as error:
            if isinstance(error, TimeoutError) and not isinstance(error, _Unreached):
                # Connected, it did not answer.
                raise UnexpectedPrinterResponse("no answer") from error
            silent = nobody_there(error.__cause__ or error)
            return PrintStatus(state=PrinterState.CLOSED, silent=silent)
        except (aiohttp.ClientError, ValueError, RecursionError) as error:
            raise UnexpectedPrinterResponse(type(error).__name__) from error
        doing = told.get("printStatus")
        if not isinstance(doing, str) or not doing:
            # So it is with a wrong password too: it is not at rest for that.
            raise UnexpectedPrinterResponse("status")
        if doing not in _STATES:
            return PrintStatus(state=PrinterState.IDLE, counters_seen=doing in _AT_REST)
        self._selected = as_name(told.get("filename"))
        layer, layers = _count(told.get("curSliceLayer")), _count(
            told.get("sliceLayerCount")
        )
        if layer is None or not layers or layer > layers:
            layer = layers = None
        return PrintStatus(
            state=_STATES[doing], layer=layer, layer_count=layers, counters_seen=True
        )
