"""The SDCP network service: UDP discovery plus a WebSocket/HTTP server.

Runs one asyncio event loop on a daemon thread. Blocking work (serial I/O,
file assembly) is pushed to the default executor so the loop stays responsive.
"""

import asyncio
import json
import logging
import socket
import threading
import time
import warnings
from typing import Any, Dict, List, Optional, Set, Tuple, cast

from aiohttp import WSMsgType, multipart, web
from pyre_extensions import none_throws

from mariner import config
from mariner.server import origin, provenance, refusals, unreadable
from mariner.server.providers.sdcp import constants, identity, messages
from mariner.server.providers.sdcp.bridge import PrinterBridge
from mariner.server.providers.sdcp.history import (
    HistoryStore,
    PrintRecorder,
    Resin,
    Screen,
    TaskStatus,
    recorder,
)
from mariner.server.providers.sdcp.uploads import IDLE_TRANSFER_SECS, UploadManager
from mariner.server.wear import Exposure

logger: logging.Logger = logging.getLogger(__name__)

# aiohttp rejects bodies over client_max_size. Chunks are ~1MB plus multipart
# overhead; allow generous headroom for clients that use a larger packet size.
MAX_UPLOAD_BODY: int = 16 * 1024 * 1024

# Connections held at once, and how long one is kept that asks for nothing,
# from its beginning or after an answer (a slicer that listens for the
# status is not one of these). A slicer opens a few. Each is a file held
# open, of which the whole of Meepearl has only so many. One device holds
# part of them alone, for the others to find room.
CONNECTION_LIMIT: int = 64
CONNECTIONS_PER_CLIENT: int = 16
IDLE_CONNECTION_SECS: float = 30.0
# How long the rest of a request can take to come: past it, the transfer it
# is part of would have been given up on.
UPLOAD_BODY_SECS: float = IDLE_TRANSFER_SECS
# How long a client can leave unread what it is sent. The others wait for
# it meanwhile.
SEND_SECS: float = 5.0

# What a slicer can call the printer. The name goes in one datagram.
MAX_NAME_LENGTH: int = 64

# How long a finished print stays in the status as STOPPED or COMPLETE. The
# client asks for its details on every status push (a few seconds apart) and
# files it from the first answer, so a minute is plenty.
FINISHED_TASK_SECONDS: int = 60


class _DiscoveryProtocol(asyncio.DatagramProtocol):
    """Answers the ``M99999`` broadcast with this printer's identity."""

    def __init__(self, service: "SDCPService") -> None:
        self._service = service
        self._transport: Optional[asyncio.DatagramTransport] = None

    def connection_made(self, transport: asyncio.BaseTransport) -> None:
        # Narrow for the type checker only. An isinstance check here is wrong:
        # before CPython 3.12, _SelectorDatagramTransport does not inherit
        # from DatagramTransport, so it would raise on exactly the Pythons
        # this runs on, leaving discovery silently dead.
        self._transport = cast(asyncio.DatagramTransport, transport)

    def datagram_received(self, data: bytes, addr: Any) -> None:
        if data.strip() != constants.DISCOVERY_MAGIC:
            return
        # Bound to a local because building the reply calls out, which would
        # otherwise invalidate the None check on the attribute.
        transport = self._transport
        if transport is None:
            return
        peer = addr[0] if addr else None
        if not provenance.is_local(peer):
            # Not told that a printer is here.
            return
        payload = self._service.build_discovery_response(peer)
        logger.info("SDCP: discovery request from %s", peer)
        transport.sendto(json.dumps(payload).encode("utf-8"), addr)


def _not_for_other_sites(response: Any) -> None:
    # A browser asks for a picture without a word of the site. It is then
    # served, and these keep the page that asked from showing it.
    for name, value in origin.ANSWER_HEADERS.items():
        if name not in response.headers:
            response.headers[name] = value


def _from(transport: Any) -> str:
    """The address at the other end of *transport*."""
    peer = transport.get_extra_info("peername") if transport is not None else None
    return str(peer[0]) if peer else ""


_turned_away: refusals.Sparingly = refusals.Sparingly()


class _Admission(asyncio.Protocol):
    """Who a connection meets first: handed over to the server if there is
    room for it, closed if there is not.

    Looked at here and not when the connection is accepted, where neither
    its address nor the others accepted with it are known.
    """

    def __init__(self, server: web.Server) -> None:
        self._server = server

    def connection_made(self, transport: asyncio.BaseTransport) -> None:
        opened = cast(asyncio.Transport, transport)
        address = _from(opened)
        held = [_from(one.transport) for one in self._server.connections]
        if provenance.no_room_for(
            address, held, CONNECTION_LIMIT, CONNECTIONS_PER_CLIENT
        ):
            unwritten = _turned_away.unwritten("connections")
            if unwritten is not None:
                logger.warning(
                    "SDCP: too many connections, one from %s was turned away "
                    "(%d more since this was last said)",
                    address,
                    unwritten,
                )
            opened.abort()
            return
        handler = self._server()
        opened.set_protocol(handler)
        handler.connection_made(opened)


class _Port(web.TCPSite):
    """The port, with room for so many connections and no more."""

    def __init__(self, runner: web.AppRunner, host: str, port: int) -> None:
        super().__init__(runner, host, port)
        self._where: Tuple[str, int] = (host, port)

    async def start(self) -> None:
        # What the site makes of a connection, for those there is room for.
        # BaseSite notes the site; the rest is what TCPSite would have done.
        await web.BaseSite.start(self)
        server: web.Server = none_throws(self._runner.server)
        self._server = await asyncio.get_running_loop().create_server(
            lambda: _Admission(server), *self._where
        )


@web.middleware
async def refuse_other_sites(request: web.Request, handler: Any) -> Any:
    """Turn away what a page from elsewhere has a browser send.

    A page can open a WebSocket to any address, and through this one start
    or stop a print. Slicers are not browsers and say nothing of a site;
    see ``mariner.server.origin``.
    """
    not_local = provenance.slicer_refusal(request.remote)
    refusal = origin.refusal_for(request.headers)
    if not_local is not None:
        refusals.log(
            "SDCP",
            request.remote,
            not_local["code"],
            request.headers,
            request.method,
            request.path,
        )
        response = web.json_response(not_local, status=403)
    elif refusal is not None:
        refusals.log(
            "SDCP",
            request.remote,
            refusal.code,
            request.headers,
            request.method,
            request.path,
        )
        response = web.json_response(refusal.body(), status=403)
    else:
        try:
            response = await handler(request)
        except web.HTTPException as error:
            # An answer all the same: not found, and the like.
            _not_for_other_sites(error)
            raise
    _not_for_other_sites(response)
    return response


def silence_upload_parser() -> None:
    """Keep the HTTP library from warning about a malformed upload.

    Its warning quotes the offending header as it came, and a warning is
    written straight to the stream the log goes to, where client text
    could then start a line of its own. Little is lost: the upload
    handler logs, safely, every request it refuses. A parameter the library
    merely drops is no longer reported.
    """
    for category in (
        multipart.BadContentDispositionHeader,
        multipart.BadContentDispositionParam,
    ):
        warnings.filterwarnings("ignore", category=category)


class SDCPService:
    def __init__(self) -> None:
        self._bridge = PrinterBridge()
        self._uploads = UploadManager()
        self._clients: Set[web.WebSocketResponse] = set()
        # The address each connected client speaks from, which is what its
        # file transfers are known by.
        self._addresses: Dict[web.WebSocketResponse, str] = {}
        # What each speaks through, to cut off one that reads nothing.
        self._transports: Dict[web.WebSocketResponse, Any] = {}
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._thread: Optional[threading.Thread] = None
        self._last_status: Optional[Dict[str, Any]] = None
        self._name_override: Optional[str] = None
        self._recorder: Optional[PrintRecorder] = recorder()

    @property
    def _history(self) -> Optional[HistoryStore]:
        return self._recorder.store if self._recorder else None

    # -- lifecycle ------------------------------------------------------

    def start(self) -> None:
        if self._thread is not None:
            return
        self._thread = threading.Thread(
            target=self._run, name="sdcp-service", daemon=True
        )
        self._thread.start()

    def _run(self) -> None:
        try:
            asyncio.run(self._main())
        except Exception:
            logger.exception("SDCP: service stopped unexpectedly")

    async def _main(self) -> None:
        self._loop = asyncio.get_running_loop()
        server_port = config.get_sdcp_server_port()
        discovery_port = config.get_sdcp_discovery_port()

        runner = await self._start_http(server_port)
        if runner is None:
            return

        discovery_transport = await self._start_discovery(discovery_port)
        # Not waited for: it can take seconds, and discovery answers
        # meanwhile with what is known so far.
        learning = asyncio.ensure_future(self._learn_firmware_version())

        logger.info(
            "SDCP: serving on port %d, discovery on port %d (mainboard %s)",
            server_port,
            discovery_port,
            identity.get_mainboard_id(),
        )

        try:
            await self._poll_status_forever()
        finally:
            learning.cancel()
            if discovery_transport is not None:
                discovery_transport.close()
            await runner.cleanup()

    async def _learn_firmware_version(self) -> None:
        """Read the board's firmware version once, off the event loop.

        Discovery replies are sent from the event loop and only ever give
        the version already known. Without this, they would carry the
        placeholder until a first client had connected.
        """
        try:
            await self._in_executor(self._bridge.firmware_version)
        except Exception:
            logger.warning("SDCP: could not read the firmware version", exc_info=True)

    def _application(self) -> web.Application:
        app = web.Application(
            client_max_size=MAX_UPLOAD_BODY, middlewares=[refuse_other_sites]
        )
        app.router.add_get(constants.WEBSOCKET_PATH, self._handle_websocket)
        app.router.add_post(constants.UPLOAD_PATH, self._handle_upload)
        app.router.add_get(
            constants.THUMBNAIL_PATH + "/{task_id}", self._handle_thumbnail
        )
        return app

    async def _start_http(self, port: int) -> Optional[web.AppRunner]:
        silence_upload_parser()
        unreadable.keep_quiet()
        runner = web.AppRunner(
            self._application(),
            access_log=None,
            keepalive_timeout=IDLE_CONNECTION_SECS,
        )
        await runner.setup()
        site = _Port(runner, "0.0.0.0", port)
        try:
            await site.start()
        except OSError as exc:
            logger.error("SDCP: cannot bind port %d: %s", port, exc)
            await runner.cleanup()
            return None
        return runner

    async def _start_discovery(self, port: int) -> Optional[asyncio.DatagramTransport]:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        try:
            sock.bind(("0.0.0.0", port))
        except OSError as exc:
            logger.error("SDCP: cannot bind discovery port %d: %s", port, exc)
            sock.close()
            return None

        loop = none_throws(self._loop)
        transport, _protocol = await loop.create_datagram_endpoint(
            lambda: _DiscoveryProtocol(self), sock=sock
        )
        return transport

    # -- discovery ------------------------------------------------------

    def build_discovery_response(self, peer: Optional[str]) -> Dict[str, Any]:
        return messages.discovery_response(
            name=self.printer_name(),
            machine_name=config.get_sdcp_machine_name(),
            brand_name=config.get_sdcp_brand_name(),
            mainboard_ip=identity.get_local_ip(peer),
            # Sent from the event loop, which must never wait on the printer.
            # The real version is read once when the service starts (see
            # _learn_firmware_version) and takes over from then on.
            firmware_version=self._bridge.known_firmware_version(),
            protocol_version=constants.PROTOCOL_VERSION,
            internal_machine_name=config.get_sdcp_internal_machine_name(),
        )

    def printer_name(self) -> str:
        return self._name_override or self._bridge.printer_name()

    # -- websocket ------------------------------------------------------

    async def _handle_websocket(self, request: web.Request) -> web.WebSocketResponse:
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        self._clients.add(ws)
        self._addresses[ws] = request.remote or ""
        self._transports[ws] = request.transport
        logger.info("SDCP: client connected from %s", request.remote)

        try:
            await self._push_attributes(ws)
            await self._push_status(ws)

            async for msg in ws:
                if msg.type == WSMsgType.TEXT:
                    await self._handle_text(ws, msg.data)
                elif msg.type == WSMsgType.BINARY:
                    # Lychee Slicer sends every request as
                    # ws.send(Buffer.from(JSON.stringify(...))), which the
                    # npm ws client puts on the wire as a binary frame. The
                    # payload is still UTF-8 JSON, so it goes through the
                    # same path as a text frame.
                    try:
                        text = msg.data.decode("utf-8")
                    except UnicodeDecodeError:
                        logger.warning(
                            "SDCP: ignoring undecodable binary frame (%d bytes)",
                            len(msg.data),
                        )
                        continue
                    await self._handle_text(ws, text)
                elif msg.type == WSMsgType.ERROR:
                    break
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("SDCP: websocket handler failed")
        finally:
            self._clients.discard(ws)
            self._addresses.pop(ws, None)
            self._transports.pop(ws, None)
            logger.info("SDCP: client disconnected from %s", request.remote)
        return ws

    async def _handle_text(self, ws: web.WebSocketResponse, raw: str) -> None:
        text = (raw or "").strip()
        # The heartbeat is the bare string "ping"; some clients quote it.
        if text in ("ping", '"ping"'):
            # Through _send_text, because a client that closed the socket
            # between its ping and this reply is an ordinary disconnect, not
            # a handler failure worth a traceback.
            await self._send_text(ws, "pong")
            return

        try:
            payload = json.loads(text)
        except (ValueError, TypeError):
            # Log what it was: a client sending something we do not recognise
            # is worth seeing, and an empty frame is worth telling apart from
            # a malformed one.
            logger.warning("SDCP: ignoring non-JSON message: %.200r", text)
            return

        # Valid JSON need not be an object: a list, a number, a word.
        inner = payload.get("Data") if isinstance(payload, dict) else None
        if not isinstance(inner, dict):
            logger.warning("SDCP: ignoring a message that is not one: %.200r", text)
            return
        try:
            cmd = int(inner.get("Cmd"))
        except (TypeError, ValueError):
            logger.warning("SDCP: message without a valid Cmd")
            return

        request_id = inner.get("RequestID")
        data = inner.get("Data")
        if not isinstance(data, dict):
            data = {}
        await self._dispatch(ws, cmd, data, request_id)

    async def _dispatch(
        self,
        ws: web.WebSocketResponse,
        cmd: int,
        data: Dict[str, Any],
        request_id: Optional[str],
    ) -> None:
        logger.debug("SDCP: cmd %r data=%r", cmd, data)

        if cmd == constants.Cmd.REFRESH_STATUS:
            await self._reply(ws, cmd, {"Ack": 0}, request_id)
            await self._push_status(ws)
            return

        if cmd == constants.Cmd.REFRESH_ATTRIBUTES:
            await self._reply(ws, cmd, {"Ack": 0}, request_id)
            await self._push_attributes(ws)
            return

        if cmd == constants.Cmd.START_PRINT:
            filename = str(data.get("Filename", ""))
            try:
                start_layer = int(data.get("StartLayer", 0) or 0)
            except (TypeError, ValueError):
                start_layer = 0
            ack = await self._in_executor(
                self._bridge.start_print, filename, start_layer
            )
            # History is driven purely by observation. Seeding a task here
            # would be closed again by the next status snapshot, because the
            # printer still reports IDLE for a moment after the command.
            await self._reply(ws, cmd, {"Ack": ack}, request_id)
            await self._broadcast_status()
            return

        if cmd in (
            constants.Cmd.PAUSE_PRINT,
            constants.Cmd.STOP_PRINT,
            constants.Cmd.CONTINUE_PRINT,
        ):
            action = {
                int(constants.Cmd.PAUSE_PRINT): self._bridge.pause_print,
                int(constants.Cmd.STOP_PRINT): self._bridge.stop_print,
                int(constants.Cmd.CONTINUE_PRINT): self._bridge.resume_print,
            }[cmd]
            ack = await self._in_executor(action)
            await self._reply(ws, cmd, {"Ack": ack}, request_id)
            await self._broadcast_status()
            return

        if cmd in (constants.Cmd.STOP_FEEDING, constants.Cmd.SKIP_PREHEATING):
            # ChiTu boards driven by Meepearl have neither feature; accepting
            # the command keeps clients from treating it as a hard failure.
            await self._reply(ws, cmd, {"Ack": 0}, request_id)
            return

        if cmd == constants.Cmd.CHANGE_NAME:
            name = str(data.get("Name", "")).strip()
            if len(name) > MAX_NAME_LENGTH or not name.isprintable():
                logger.warning("SDCP: refusing a printer name: %.200r", name)
                await self._reply(ws, cmd, {"Ack": 1}, request_id)
                return
            if name:
                # Runtime only: the display name lives in config.toml, which
                # the service does not rewrite.
                self._name_override = name
                logger.info("SDCP: printer name set to %r for this session", name)
            await self._reply(ws, cmd, {"Ack": 0}, request_id)
            await self._broadcast_attributes()
            return

        if cmd == constants.Cmd.TERMINATE_TRANSFER:
            upload_uuid = str(data.get("Uuid", ""))
            ack = await self._in_executor(
                self._uploads.terminate, upload_uuid, self._addresses.get(ws, "")
            )
            await self._reply(ws, cmd, {"Ack": ack}, request_id)
            return

        if cmd == constants.Cmd.LIST_FILES:
            url = str(data.get("Url", ""))
            file_list = await self._in_executor(self._bridge.list_files, url)
            await self._reply(ws, cmd, {"Ack": 0, "FileList": file_list}, request_id)
            return

        if cmd == constants.Cmd.DELETE_FILES:
            failures = await self._in_executor(
                self._bridge.delete,
                data.get("FileList") or [],
                data.get("FolderList") or [],
            )
            reply: Dict[str, Any] = {"Ack": 0}
            if failures:
                reply["ErrData"] = failures
            await self._reply(ws, cmd, reply, request_id)
            return

        if cmd == constants.Cmd.HISTORY_TASKS:
            task_ids = self._history.finished_task_ids() if self._history else []
            await self._reply(ws, cmd, {"Ack": 0, "HistoryData": task_ids}, request_id)
            return

        if cmd == constants.Cmd.TASK_DETAILS:
            details: List[Dict[str, Any]] = []
            history = self._history
            if history is not None:
                requested = data.get("Id") or []
                if not isinstance(requested, list):
                    requested = [requested]
                # In a thread: each task has its file read for its resin
                # estimate, which takes seconds for one not read before.
                details = await self._in_executor(
                    history.details,
                    [str(t) for t in requested],
                    self._thumbnail_url,
                    self._bridge.resin_estimate,
                )
            await self._reply(
                ws, cmd, {"Ack": 0, "HistoryDetailList": details}, request_id
            )
            return

        if cmd == constants.Cmd.VIDEO_STREAM:
            await self._reply(
                ws,
                cmd,
                {"Ack": int(constants.VideoStreamAck.CAMERA_MISSING)},
                request_id,
            )
            return

        if cmd == constants.Cmd.TIMELAPSE:
            # No camera, so time-lapse can never be enabled.
            await self._reply(ws, cmd, {"Ack": 1}, request_id)
            return

        logger.info("SDCP: unsupported command %s", cmd)
        await self._reply(ws, cmd, {"Ack": 1}, request_id)

    async def _reply(
        self,
        ws: web.WebSocketResponse,
        cmd: int,
        data: Dict[str, Any],
        request_id: Optional[str],
    ) -> None:
        await self._send(ws, messages.response(cmd, data, request_id))

    # -- status / attribute publishing ----------------------------------

    async def _push_status(self, ws: web.WebSocketResponse) -> None:
        payload = await self._status_payload()
        await self._send(ws, messages.status(payload))

    async def _push_attributes(self, ws: web.WebSocketResponse) -> None:
        payload = await self._attributes_payload()
        await self._send(ws, messages.attributes(payload))

    async def _broadcast_status(self) -> None:
        if not self._clients:
            return
        payload = await self._status_payload()
        self._last_status = payload
        await self._broadcast(messages.status(payload))

    async def _broadcast_attributes(self) -> None:
        if not self._clients:
            return
        payload = await self._attributes_payload()
        await self._broadcast(messages.attributes(payload))

    async def _status_payload(self) -> Dict[str, Any]:
        transferring = self._uploads.is_transferring()
        payload = await self._in_executor(
            lambda: self._bridge.snapshot_status(transferring=transferring)
        )
        # SDCP has no word for a printer that does not answer: the payload
        # gives it as idle.
        self._record_history(
            payload,
            answered=self._bridge.printer_answered,
            rest_told=self._bridge.rest_told,
            screen=self._bridge.screen,
            resin=self._bridge.resin,
            exposure=self._bridge.exposure,
        )
        self._attach_history_task(payload)
        return payload

    def _record_history(
        self,
        payload: Dict[str, Any],
        answered: bool = True,
        rest_told: bool = False,
        screen: Optional[Screen] = None,
        resin: Optional[Resin] = None,
        exposure: Optional[Exposure] = None,
    ) -> None:
        """Open, advance, and close history tasks from an observed status.

        The page's own status reads tell the same recorder what they see,
        and ``following`` does when neither is there.
        """
        history = self._recorder
        if history is None:
            return
        info = payload.get("PrintInfo") or {}
        history.observe(
            # The print's own state, not the displayed machine status: that
            # reads "transferring" during an upload mid-print.
            printing=int(info.get("Status") or 0) != int(constants.PrintStatus.IDLE),
            busy=int(constants.MachineStatus.FILE_TRANSFERRING)
            in (payload.get("CurrentStatus") or []),
            filename=str(info.get("Filename") or ""),
            layer=int(info.get("CurrentLayer") or 0),
            total=int(info.get("TotalLayer") or 0),
            answered=answered,
            rest_told=rest_told,
            screen=screen,
            resin=resin,
            exposure=exposure,
        )

    def _attach_history_task(self, payload: Dict[str, Any]) -> None:
        """Make the status name the history task it describes.

        ChituManager asks for the details (cmd 321) of whatever
        ``PrintInfo.TaskId`` a status carries. It shows them on the print
        panel, and once a status reports that task STOPPED or COMPLETE it
        files the task in its history and downloads the thumbnail. An id
        that history does not know is asked for again on every status and
        never answered, so nothing is shown and nothing is filed.

        The finished task stays in the status for FINISHED_TASK_SECONDS,
        long enough for a connected client to file it, and then the printer
        reads idle again. Left there, the card would show "Stopped" until
        the next print. A client that connects later still files it: cmd
        320 lists it, and a reply that is not about the status's own task
        goes into history whatever the status says.
        """
        history = self._history
        if history is None:
            return
        info = payload.get("PrintInfo")
        if not isinstance(info, dict):
            return
        info["TaskId"] = ""

        task = history.latest_task()
        if task is None:
            return
        printing = int(constants.MachineStatus.PRINTING) in (
            payload.get("CurrentStatus") or []
        )
        if not task.finished:
            # Opened by _record_history for this very file while printing,
            # or still open for the few idle samples it takes to close.
            if task.filename == info.get("Filename") or not printing:
                info["TaskId"] = task.task_id
            return
        # From when it was closed: its end may have been seen long after.
        closed = history.last_closed_at or task.end_time
        if printing or not 0 <= time.time() - closed <= FINISHED_TASK_SECONDS:
            return
        info["TaskId"] = task.task_id
        info["Status"] = int(
            constants.PrintStatus.COMPLETE
            if task.status == TaskStatus.COMPLETED
            else constants.PrintStatus.STOPPED
        )
        # The printer card shows CurrentLayer / TotalLayer as a percentage,
        # and an idle printer reports 0 / 0, which it shows as "NaN %".
        # Report where the task got to; a task whose layer count was never
        # known reads 0 rather than NaN.
        total = task.total_layer or task.already_print_layer
        info["CurrentLayer"] = task.already_print_layer
        info["TotalLayer"] = total or 1

    async def _attributes_payload(self) -> Dict[str, Any]:
        payload = await self._in_executor(self._bridge.snapshot_attributes)
        if self._name_override:
            payload["Name"] = self._name_override
        return payload

    async def _poll_status_forever(self) -> None:
        interval = config.get_sdcp_poll_interval_secs()
        while True:
            await asyncio.sleep(interval)
            # Done whether or not anyone is connected: the transfer of a
            # slicer that was closed half-way has no one left to end it.
            await self._in_executor(self._uploads.drop_idle_transfers)
            # Polling hits the serial port, which the web UI also uses, so
            # only do it while somebody is actually listening.
            if not self._clients:
                continue
            try:
                payload = await self._status_payload()
                if payload != self._last_status:
                    self._last_status = payload
                    await self._broadcast(messages.status(payload))
            except Exception:
                logger.exception("SDCP: status poll failed")

    async def _broadcast(self, message: Dict[str, Any]) -> None:
        for ws in list(self._clients):
            await self._send(ws, message)

    async def _send(self, ws: web.WebSocketResponse, message: Dict[str, Any]) -> None:
        await self._send_text(ws, json.dumps(message))

    async def _send_text(self, ws: web.WebSocketResponse, text: str) -> None:
        if ws.closed:
            self._clients.discard(ws)
            return
        sending = asyncio.ensure_future(ws.send_str(text))
        try:
            # Not cancelled when it takes too long: aiohttp has all who send
            # to one client wait on one thing, and each would be cancelled
            # with it, what tells the others the status included. It ends by
            # itself once the connection is cut.
            await asyncio.wait_for(asyncio.shield(sending), SEND_SECS)
        except asyncio.TimeoutError:
            sending.add_done_callback(
                lambda ended: ended.cancelled() or ended.exception()
            )
            logger.warning(
                "SDCP: a client reads nothing of what it is sent, cut off: %s",
                self._addresses.get(ws, ""),
            )
            self._clients.discard(ws)
            transport = self._transports.pop(ws, None)
            if transport is not None:
                transport.abort()
        except (ConnectionError, RuntimeError) as exc:
            logger.debug("SDCP: dropping client: %s", exc)
            self._clients.discard(ws)

    # -- file upload ----------------------------------------------------

    async def _handle_upload(self, request: web.Request) -> web.Response:
        form: Any
        try:
            form = await asyncio.wait_for(request.post(), UPLOAD_BODY_SECS)
        except Exception as exc:
            logger.warning("SDCP: malformed upload request: %r", exc)
            return web.json_response(
                messages.upload_failure(constants.UploadError.UNKNOWN)
            )

        def field(name: str, default: str = "") -> str:
            # The spec lists these alongside the multipart body, but real
            # clients send some of them as headers.
            value = form.get(name)
            if value is None:
                value = request.headers.get(name)
            if value is None:
                return default
            return str(value)

        # A multipart file part exposes .file / .filename; a plain form value
        # is a str, which means the client did not send the binary payload.
        file_field = form.get("File")
        file_handle: Any = getattr(file_field, "file", None)
        filename: str = str(getattr(file_field, "filename", "") or "")
        if file_handle is None:
            return web.json_response(
                messages.upload_failure(
                    constants.UploadError.UNKNOWN, "Cannot be empty"
                )
            )

        offset: int
        try:
            offset = int(field("Offset", "0") or 0)
        except ValueError:
            return web.json_response(
                messages.upload_failure(constants.UploadError.OFFSET_ERROR)
            )
        total_size: int
        try:
            total_size = int(field("TotalSize", "0") or 0)
        except ValueError:
            total_size = 0

        upload_uuid: str = field("Uuid") or "default"
        expected_md5: str = field("S-File-MD5")
        verify: bool = field("Check", "0") == "1"

        def read_and_store() -> Any:
            data = file_handle.read()
            return self._uploads.handle_chunk(
                upload_uuid=upload_uuid,
                filename=filename,
                offset=offset,
                total_size=total_size,
                expected_md5=expected_md5,
                verify=verify,
                data=data,
                client=request.remote or "",
            )

        result = await self._in_executor(read_and_store)

        if result.md5_failed:
            await self._broadcast(messages.error(int(constants.ErrorCode.MD5_FAILED)))
        elif result.format_failed:
            await self._broadcast(
                messages.error(int(constants.ErrorCode.FORMAT_FAILED))
            )

        if not result.ok:
            return web.json_response(
                messages.upload_failure(
                    result.error
                    if result.error is not None
                    else constants.UploadError.UNKNOWN
                )
            )

        if result.completed:
            await self._broadcast_status()

        return web.json_response(messages.upload_success())

    # -- thumbnails -----------------------------------------------------

    def _thumbnail_url(self, task_id: str, filename: str) -> str:
        """Address for a task's thumbnail, or "" when it cannot be rendered.

        The file may have been deleted since the print, in which case the
        spec's Thumbnail field is better left empty than pointing at a 404.

        The ".bmp" is load bearing. ChituManager only finds a downloaded
        thumbnail again when its address contains "bmp"; anything else is
        filed where its page never looks, and the card shows a placeholder.
        See ``thumbnails`` for the details.
        """
        if not filename or not self._bridge.has_preview(filename):
            return ""
        host = identity.get_local_ip()
        port = config.get_sdcp_server_port()
        return (
            f"http://{host}:{port}{constants.THUMBNAIL_PATH}/{task_id}"
            f"{constants.THUMBNAIL_SUFFIX}"
        )

    async def _handle_thumbnail(self, request: web.Request) -> web.Response:
        name = request.match_info.get("task_id", "")
        # Addresses handed out before thumbnails became BMPs end in ".png",
        # and a client may still hold one, so that suffix keeps serving PNG.
        task_id, _dot, suffix = name.partition(".")
        as_png = suffix.lower() == "png"

        if self._history is None:
            raise web.HTTPNotFound()
        filename = self._history.filename_for(task_id)
        if not filename:
            raise web.HTTPNotFound()

        if as_png:
            image = await self._in_executor(self._bridge.render_preview, filename)
            content_type = "image/png"
        else:
            image = await self._in_executor(self._bridge.render_thumbnail, filename)
            content_type = "image/bmp"
        if image is None:
            raise web.HTTPNotFound()
        return web.Response(body=image, content_type=content_type)

    # -- helpers --------------------------------------------------------

    async def _in_executor(self, func: Any, *args: Any) -> Any:
        loop = none_throws(self._loop)
        return await loop.run_in_executor(None, func, *args)
