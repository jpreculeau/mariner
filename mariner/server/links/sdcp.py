"""Talking to a printer that speaks SDCP v3, over the local network.

Written from the specification that Shenzhen CBD Technology publishes. Each
conversation has a connection of its own, closed after it: nothing is kept
that could be out of date, and the few connections such a printer takes stay
free for others.

The printer prints from its own memory: a file is sent to it, in pieces, before
it is told to print it. Whatever it says is read with suspicion: an answer that
is not understood is no answer, and never that the printer is at rest.
"""

import asyncio
import errno
import hashlib
import json
import logging
import os
import re
import socket
import time
import uuid
from pathlib import Path
from typing import Any, Awaitable, Callable, Dict, Optional, Tuple, TypeVar

import aiohttp

from mariner.exceptions import (
    CommandNotSent,
    FileNotSelected,
    PrinterBusy,
    UnexpectedPrinterResponse,
)
from mariner.printer import (
    PrinterState,
    PrintStatus,
    has_control_character,
    is_safe_for_printer,
)
from mariner.server.links import NotAPrinterAddress, NotSent, resolve
from mariner.server.providers.sdcp import constants
from mariner.server.providers.sdcp.constants import Cmd, MachineStatus, PrintCtrlAck
from mariner.server.providers.sdcp.constants import PrintStatus as Doing

logger: logging.Logger = logging.getLogger(__name__)

T = TypeVar("T")

CONNECT_SECS = 4.0
ANSWER_SECS = 6.0
# A piece of a file, on a slow Wi-Fi.
PIECE_SECS = 60.0
PIECE_BYTES = 1024 * 1024
# What it says of itself takes a few thousand bytes.
MOST_BYTES = 64 * 1024
# It may tell other things before it answers, as many as this.
MOST_MESSAGES = 50
# No number it tells is larger.
MOST = 10_000_000
LONGEST_NAME = 255
DISCOVERY_PORT = constants.DEFAULT_DISCOVERY_PORT
NAMED_WITHIN_SECS = 1.0
ASKED_AGAIN_SECS = 60.0
_NAME = re.compile(r"[A-Za-z0-9_-]{1,64}")

_STATES = {
    Doing.HOMING: PrinterState.STARTING_PRINT,
    Doing.DROPPING: PrinterState.PRINTING,
    Doing.EXPOSURING: PrinterState.PRINTING,
    Doing.LIFTING: PrinterState.PRINTING,
    Doing.PAUSING: PrinterState.PAUSED,
    Doing.PAUSED: PrinterState.PAUSED,
    Doing.STOPPING: PrinterState.PRINTING,
    Doing.FILE_CHECKING: PrinterState.STARTING_PRINT,
}


class _NoAnswer(OSError):
    """Nothing came back that answers what was asked."""


def _number(value: object) -> Optional[int]:
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value if 0 <= value <= MOST else None


def _read(text: object) -> Dict[str, Any]:
    """The message that *text* is, with nothing in it if it is not one."""
    try:
        said = json.loads(text) if isinstance(text, (str, bytes)) else None
    except (ValueError, RecursionError):
        return {}
    return said if isinstance(said, dict) else {}


def status_of(said: object) -> Tuple[PrintStatus, str]:
    """What the printer is doing, and the file, as its status message has it.

    Raises UnexpectedPrinterResponse where that cannot be told.
    """
    told = said if isinstance(said, dict) else {}
    machine, about = told.get("CurrentStatus"), told.get("PrintInfo")
    if not isinstance(machine, list) or not machine or not isinstance(about, dict):
        raise UnexpectedPrinterResponse("status")
    name = about.get("Filename")
    name = os.path.basename(name) if isinstance(name, str) else ""
    if len(name) > LONGEST_NAME or has_control_character(name):
        name = ""
    if MachineStatus.PRINTING not in machine:
        # What the last print came to stays in the details of the print. A
        # printer busy with something else is not known to be at rest.
        at_work = {_number(each) for each in machine} - {MachineStatus.IDLE}
        status = PrintStatus(
            state=PrinterState.IDLE,
            counters_seen=not at_work,
            receiving=at_work == {MachineStatus.FILE_TRANSFERRING},
        )
        return status, name
    doing = _number(about.get("Status"))
    if doing in (Doing.IDLE, Doing.STOPPED, Doing.COMPLETE):
        # About to begin, or just over: the next answer tells.
        return PrintStatus(state=PrinterState.IDLE), name
    if doing not in _STATES:
        raise UnexpectedPrinterResponse("status")
    return (
        PrintStatus(
            state=_STATES[Doing(doing)],
            layer=_number(about.get("CurrentLayer")),
            layer_count=_number(about.get("TotalLayer")),
            counters_seen=True,
        ),
        name,
    )


def _nobody_there(error: Optional[BaseException]) -> bool:
    """Whether *error* is what a printer that is switched off leads to, and not
    a network or a name that is out of order."""
    return isinstance(error, TimeoutError) or getattr(error, "errno", None) in (
        errno.ECONNREFUSED,
        errno.EHOSTUNREACH,
    )


# The mainboards that answered, by address, and the addresses where none did,
# with when.
_mainboards: Dict[str, str] = {}
_unnamed: Dict[str, float] = {}


def _mainboard_at(address: str, ip: str) -> str:
    """What the mainboard at *ip* is called, which its requests are to say; ""
    if it does not tell. Asked of it alone, not of the whole network."""
    if address in _mainboards:
        return _mainboards[address]
    asked_at = _unnamed.get(address)
    if asked_at is not None and time.monotonic() - asked_at < ASKED_AGAIN_SECS:
        return ""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as asking:
        asking.settimeout(NAMED_WITHIN_SECS)
        try:
            # Connected, nobody else's answer is taken.
            asking.connect((ip, DISCOVERY_PORT))
            asking.send(constants.DISCOVERY_MAGIC)
            said = _read(asking.recv(MOST_BYTES)).get("Data")
        except OSError:
            said = None
    name = said.get("MainboardID") if isinstance(said, dict) else None
    if isinstance(name, str) and _NAME.fullmatch(name):
        _mainboards[address] = name
        return name
    _unnamed[address] = time.monotonic()
    return ""


def forget_mainboards() -> None:
    _mainboards.clear()
    _unnamed.clear()


class _Conversation:
    def __init__(self, ws: aiohttp.ClientWebSocketResponse, mainboard: str) -> None:
        self._ws = ws
        self.mainboard = mainboard

    async def _next(self) -> Dict[str, Any]:
        said = await self._ws.receive()
        if said.type not in (aiohttp.WSMsgType.TEXT, aiohttp.WSMsgType.BINARY):
            raise _NoAnswer()
        return _read(said.data)

    async def ask(self, command: Cmd, data: Dict[str, Any], topic: str) -> Any:
        """Send *command*, and give what comes back under *topic*."""
        asked = uuid.uuid4().hex
        await self._ws.send_json(
            {
                "Id": "",
                "Data": {
                    "Cmd": int(command),
                    "Data": data,
                    "RequestID": asked,
                    "MainboardID": self.mainboard,
                    "TimeStamp": 0,
                    "From": 0,
                },
                "Topic": f"sdcp/request/{self.mainboard}",
            }
        )
        for _ in range(MOST_MESSAGES):
            said = await self._next()
            if not str(said.get("Topic", "")).startswith(f"sdcp/{topic}/"):
                continue
            if topic == "status":
                return said.get("Status")
            if topic == "attributes":
                return said.get("Attributes")
            inner = said.get("Data")
            if isinstance(inner, dict) and inner.get("RequestID") == asked:
                answer = inner.get("Data")
                return answer.get("Ack") if isinstance(answer, dict) else None
        raise _NoAnswer()


async def _not_followed(*_: object) -> None:
    raise aiohttp.ClientError("the printer sends elsewhere")


async def _post(
    session: aiohttp.ClientSession, url: str, form: aiohttp.FormData
) -> Tuple[int, Dict[str, Any]]:
    async with session.post(url, data=form, allow_redirects=False) as answer:
        body = b""
        async for part in answer.content.iter_any():
            body += part
            if len(body) > MOST_BYTES:
                raise _NoAnswer()
        return answer.status, _read(body)


class SdcpPrinter:
    """A printer that speaks SDCP, as ``printer_access`` uses one."""

    def __init__(self, address: str, port: int = constants.DEFAULT_SERVER_PORT) -> None:
        self._address, self._port = address, port
        self._selected = ""

    def __enter__(self) -> "SdcpPrinter":
        return self

    def __exit__(self, *_: object) -> bool:
        return False

    # -- a conversation --------------------------------------------------

    def _talk(self, talk: Callable[[_Conversation], Awaitable[T]]) -> T:
        """Connect, and have *talk*.

        Raises CommandNotSent if there is nobody to talk to, and
        UnexpectedPrinterResponse once something may have been said.
        """

        try:
            ip = resolve(self._address)
        except (NotAPrinterAddress, OSError) as error:
            logger.debug("There is no printer at that address: %r", error)
            raise CommandNotSent("") from error
        mainboard = _mainboard_at(self._address, ip)

        async def connected() -> T:
            begun = False
            timeout = aiohttp.ClientTimeout(total=None, sock_connect=CONNECT_SECS)
            try:
                # A redirection is followed otherwise, wherever it leads.
                elsewhere = aiohttp.TraceConfig()
                elsewhere.on_request_redirect.append(_not_followed)
                async with aiohttp.ClientSession(
                    timeout=timeout, trace_configs=[elsewhere]
                ) as session:
                    async with asyncio.timeout(CONNECT_SECS):
                        ws = await session.ws_connect(
                            f"ws://{ip}:{self._port}" f"{constants.WEBSOCKET_PATH}",
                            max_msg_size=MOST_BYTES,
                            timeout=aiohttp.ClientWSTimeout(ws_close=1.0),
                        )
                    async with ws, asyncio.timeout(ANSWER_SECS):
                        begun = True
                        return await talk(_Conversation(ws, mainboard))
            except (
                aiohttp.ClientError,
                OSError,
                TimeoutError,
                _NoAnswer,
            ) as error:
                logger.debug("The printer did not answer: %r", error)
                # Another one may be there by now.
                _mainboards.pop(self._address, None)
                if begun:
                    raise UnexpectedPrinterResponse("") from error
                raise CommandNotSent("") from error

        return asyncio.run(connected())

    def _attributes(self) -> Dict[str, Any]:
        said = self._talk(lambda to: to.ask(Cmd.REFRESH_ATTRIBUTES, {}, "attributes"))
        if not isinstance(said, dict):
            raise UnexpectedPrinterResponse("attributes")
        return said

    def _command(self, command: Cmd, data: Dict[str, Any]) -> int:
        """Have *command* carried out, and give what it was answered."""

        async def talk(to: _Conversation) -> Any:
            if not to.mainboard:
                told = await to.ask(Cmd.REFRESH_ATTRIBUTES, {}, "attributes")
                name = told.get("MainboardID") if isinstance(told, dict) else None
                to.mainboard = name if isinstance(name, str) else ""
            return await to.ask(command, data, "response")

        ack = _number(self._talk(talk))
        if ack is None:
            raise UnexpectedPrinterResponse("")
        return ack

    def _do(self, command: Cmd) -> None:
        ack = self._command(command, {})
        if ack == PrintCtrlAck.BUSY:
            raise PrinterBusy(f"Ack {ack}")
        if ack != PrintCtrlAck.OK:
            raise UnexpectedPrinterResponse(f"Ack {ack}")

    # -- as printer_access has it --------------------------------------------

    def get_firmware_version(self) -> str:
        version = self._attributes().get("FirmwareVersion")
        if not isinstance(version, str) or not version:
            raise UnexpectedPrinterResponse("firmware")
        return version[:64]

    def get_print_status(self) -> PrintStatus:
        try:
            said = self._talk(lambda to: to.ask(Cmd.REFRESH_STATUS, {}, "status"))
        except CommandNotSent as error:
            return PrintStatus(
                state=PrinterState.CLOSED, silent=_nobody_there(error.__cause__)
            )
        status, self._selected = status_of(said)
        return status

    def get_selected_file(self) -> str:
        return self._selected

    def start_printing(self, filename: str) -> None:
        """Print a file sent before (see ``send``)."""
        if not is_safe_for_printer(filename):
            raise ValueError(f"unsafe filename for the printer: {filename!r}")
        ack = self._command(
            Cmd.START_PRINT,
            {"Filename": os.path.basename(filename), "StartLayer": 0},
        )
        if ack != PrintCtrlAck.OK:
            # Turned down: nothing begins.
            raise FileNotSelected(f"Ack {ack}")

    def pause_printing(self) -> None:
        self._do(Cmd.PAUSE_PRINT)

    def resume_printing(self) -> None:
        self._do(Cmd.CONTINUE_PRINT)

    def stop_printing(self) -> None:
        self._do(Cmd.STOP_PRINT)

    def reboot(self, delay_in_ms: int = 0) -> None:
        # SDCP has no such command.
        raise CommandNotSent("")

    # -- sending a file ---------------------------------------------------

    def send(self, path: Path, told: Callable[[int, int], bool]) -> None:
        """Send the file at *path* to the printer.

        *told* is given how many bytes went, of how many, again and again, and
        says whether to go on. Raises NotSent.
        """
        transfer = uuid.uuid4().hex
        try:
            asyncio.run(self._send(path, transfer, told))
        except (
            aiohttp.ClientError,
            NotAPrinterAddress,
            NotSent,
            OSError,
            TimeoutError,
        ) as error:
            logger.info("The file was not sent to the printer: %r", error)
            try:
                # What it has of it is of no use.
                self._command(
                    Cmd.TERMINATE_TRANSFER, {"Uuid": transfer, "FileName": path.name}
                )
            except UnexpectedPrinterResponse:
                pass
            raise NotSent() from error

    async def _send(
        self, path: Path, transfer: str, told: Callable[[int, int], bool]
    ) -> None:
        with open(path, "rb") as file:
            md5 = hashlib.file_digest(file, "md5").hexdigest()
            size = file.seek(0, os.SEEK_END)
            file.seek(0)
            url = f"http://{resolve(self._address)}:{self._port}{constants.UPLOAD_PATH}"
            sent = 0
            timeout = aiohttp.ClientTimeout(total=PIECE_SECS, sock_connect=CONNECT_SECS)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                while sent < size:
                    piece = file.read(PIECE_BYTES)
                    if not piece:
                        # Cut short meanwhile.
                        raise NotSent()
                    form = aiohttp.FormData(quote_fields=False)
                    form.add_field("S-File-MD5", md5)
                    form.add_field("Check", "1")
                    form.add_field("Offset", str(sent))
                    form.add_field("Uuid", transfer)
                    form.add_field("TotalSize", str(size))
                    form.add_field(
                        "File",
                        piece,
                        filename=path.name,
                        content_type="application/octet-stream",
                    )
                    posting = asyncio.ensure_future(_post(session, url, form))
                    while not (await asyncio.wait({posting}, timeout=0.5))[0]:
                        if not told(sent, size):
                            posting.cancel()
                            raise NotSent()
                    status, said = posting.result()
                    if status != 200 or said.get("success") is not True:
                        logger.warning("The printer refused the file: %.200r", said)
                        raise NotSent()
                    sent += len(piece)
                    if not told(sent, size):
                        raise NotSent()
