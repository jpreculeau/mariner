"""The port the applications speak to: addresses, and a socket that tells them
how the print goes.

One loop on a thread of its own, there only while this is switched on. What
waits for the printer or the drive is done in a few other threads.
"""

import asyncio
import errno
import json
import logging
import secrets
import threading
import time
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable, Dict, FrozenSet, Optional, Set, Tuple

from aiohttp import WSMsgType, web

from mariner.exceptions import MarinerException
from mariner.server import app_keys, cameras, home_assistant, origin, refusals, tls
from mariner.server import provenance, unreadable
from mariner.server.providers.octoprint import answers, welcome
from mariner.server.providers.octoprint.door import Door

logger: logging.Logger = logging.getLogger(__name__)

# How often the applications are told how it goes, as slicers are.
EVERY_SECS: float = 3.0
# How old what was found of the printer may be for one that asks. A printer that
# does not answer holds the line for seconds each time.
_LOOK_SERVES_SECS = 2.5
_SILENCE_SERVES_SECS = 10.0
# OctoApp waits five seconds for an answer, a printer that is silent makes one
# wait nine: past this, what was last known is told, if it is no older than
# that; else that it does not answer.
_KNOWN_WAITS_SECS = 0.5
_UNKNOWN_WAITS_SECS = 3.0
_KNOWN_SERVES_SECS = 60.0
_WARMTH_EVERY_SECS = 60.0
_WARMTH_SERVES_SECS = 300.0
_CERTIFICATE_EVERY_SECS = 60.0

SOCKETS_AT_MOST = 16
# Of these, from one place, those that have yet to say whose they are.
UNKNOWN_AT_MOST = 4
STREAMS_AT_MOST = 2
# How long a socket may stay without saying whose it is.
UNKNOWN_SECS: float = 30.0
# How long a client can leave unread what it is sent.
SEND_SECS: float = 5.0
IDLE_CONNECTION_SECS: float = 30.0
_LARGEST_BODY: int = 16 * 1024
_BODY_SECS = 10.0
_FIRST_PICTURE_SECS = 12.0
# Both applications give up on a stream that says nothing for 15 seconds, and
# show a picture once the next one begins.
PICTURE_AGAIN_SECS: float = 4.0
_THREADS = 3
_SESSIONS_AT_MOST = 100

# Answered to who has no key yet, or gives it another way.
_OPEN: FrozenSet[str] = frozenset(
    (
        "/",
        "/webcam/{anything}",
        "/api/currentuser",
        "/api/login",
        "/api/logout",
        "/plugin/appkeys/probe",
        "/plugin/appkeys/request",
        "/plugin/appkeys/request/{token}",
        "/sockjs/websocket",
        "/camera/{secret}/picture",
        "/camera/{secret}/stream",
    )
)
# What is kept of the key that a request came with, a good one.
_HOLDER: web.RequestKey[Dict[str, Any]] = web.RequestKey("holder", Dict[str, Any])
_ANYTHING_ELSE = "/{anything}"
_NO_KEY = "This takes an application key, given on Meepearl's page."


def _json(body: Any, status: int = 200, **more: Any) -> web.Response:
    return web.json_response(body, status=status, **more)


def _error(status: int, text: str) -> web.Response:
    return _json({"error": text}, status)


def _which(request: web.Request) -> str:
    """The address asked for, without what is secret in it: for the journal."""
    resource = request.match_info.route.resource
    return _ANYTHING_ELSE if resource is None else resource.canonical


def _base(request: web.Request) -> str:
    return f"{request.scheme}://{request.host}"


def _key_of(request: web.Request) -> str:
    kind, _, given = request.headers.get("Authorization", "").partition(" ")
    bearer = given.strip() if kind.lower() == "bearer" else ""
    return request.headers.get("X-Api-Key", "") or bearer


class _Client:
    """One socket."""

    def __init__(self, ws: web.WebSocketResponse, request: web.Request) -> None:
        self.ws = ws
        self.transport: Any = request.transport
        self.address: Optional[str] = request.remote
        self.key_id: Optional[str] = None

    def cut(self) -> None:
        if self.transport is not None:
            self.transport.abort()

    async def send(self, **message: Any) -> None:
        if self.ws.closed:
            return
        sending = asyncio.ensure_future(self.ws.send_str(json.dumps(message)))
        try:
            # Not cancelled when it takes too long: it ends with the connection.
            await asyncio.wait_for(asyncio.shield(sending), SEND_SECS)
        except asyncio.TimeoutError:
            sending.add_done_callback(lambda one: one.cancelled() or one.exception())
            logger.warning(
                "Applications: one at %s reads nothing of what it is sent, cut off",
                self.address,
            )
            self.cut()
        except (ConnectionError, RuntimeError) as error:
            logger.debug("Applications: %s is gone: %s", self.address, error)


class Service:
    def __init__(
        self,
        host: str,
        port: int,
        pair: Optional[Tuple[str, str]],
        page_port: int,
    ) -> None:
        self._page_port = page_port
        self._where: Tuple[str, int] = (host, port)
        self._pair = pair
        self.port = port
        self._thread: Optional[threading.Thread] = None
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._stopping: Optional[asyncio.Event] = None
        self._ready = threading.Event()
        self._problem: Optional[str] = None
        self._clients: Set[_Client] = set()
        self._streams = 0
        # Which key each session given at sign-in goes with, the oldest first.
        self._sessions: "OrderedDict[str, str]" = OrderedDict()
        self._looking: Optional["asyncio.Task[answers.Look]"] = None
        self._found: Optional[Tuple[float, answers.Look]] = None
        self._warmth: Tuple[float, Optional[float]] = (float("-inf"), None)
        self._warmth_asked_at: float = float("-inf")
        self._tasks: Set["asyncio.Future[Any]"] = set()
        # A command can wait for the printer a long while: not in the threads
        # that look at keys, and one at a time.
        self._commands = ThreadPoolExecutor(1, thread_name_prefix="applications")
        self._is_commanding = False

    # -- its life ------------------------------------------------------------

    def start(self) -> Optional[str]:
        """Serve; what keeps it from that, if something does."""
        thread = threading.Thread(target=self._run, name="applications", daemon=True)
        self._thread = thread
        thread.start()
        self._ready.wait(20)
        return self._problem

    def stop(self) -> None:
        loop, stopping, thread = self._loop, self._stopping, self._thread
        if loop is not None and stopping is not None and not loop.is_closed():
            loop.call_soon_threadsafe(stopping.set)
        if thread is not None:
            thread.join(20)
        # Off, nothing more is said to the printer: a command that was waiting
        # for it finds that it is over (see ``_command``).
        self._commands.shutdown()

    def is_alive(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    @property
    def problem(self) -> Optional[str]:
        return self._problem

    def key_removed(self, key_id: str) -> None:
        loop = self._loop
        if loop is not None and not loop.is_closed():
            loop.call_soon_threadsafe(self._cut_off, key_id)

    def _cut_off(self, key_id: str) -> None:
        for session in [one for one, held in self._sessions.items() if held == key_id]:
            del self._sessions[session]
        for client in self._clients:
            if client.key_id == key_id:
                client.cut()

    def _run(self) -> None:
        try:
            asyncio.run(self._serve())
        except OSError as error:
            in_use = error.errno == errno.EADDRINUSE
            self._problem = "port_in_use" if in_use else type(error).__name__
            logger.error(
                "Applications are not answered on port %d: %s", self._where[1], error
            )
        except Exception as error:
            self._problem = type(error).__name__
            logger.exception("Applications are not answered any more")
        finally:
            self._ready.set()

    async def _serve(self) -> None:
        self._loop = asyncio.get_running_loop()
        self._loop.set_default_executor(
            ThreadPoolExecutor(_THREADS, thread_name_prefix="applications")
        )
        unreadable.keep_quiet()
        stopping = self._stopping = asyncio.Event()
        secured = tls.context(*self._pair) if self._pair else None
        watched = tls.Watched(secured, *self._pair) if secured and self._pair else None
        runner = web.AppRunner(
            self._application(),
            access_log=None,
            keepalive_timeout=IDLE_CONNECTION_SECS,
            shutdown_timeout=2.0,
        )
        await runner.setup()
        server = runner.server
        assert server is not None
        door = Door(server, secured)
        try:
            _, self.port = await door.open(*self._where)
            logger.info(
                "Applications are answered over %s on port %d",
                "HTTPS" if secured else "HTTP",
                self.port,
            )
            self._ready.set()
            await self._go_on(stopping, watched)
        finally:
            door.close()
            for client in self._clients:
                client.cut()
            await runner.cleanup()

    async def _go_on(
        self, stopping: asyncio.Event, watched: Optional[tls.Watched]
    ) -> None:
        looked_at = time.monotonic()
        while True:
            try:
                await asyncio.wait_for(stopping.wait(), EVERY_SECS)
                return
            except asyncio.TimeoutError:
                pass
            if (
                watched is not None
                and time.monotonic() - looked_at >= _CERTIFICATE_EVERY_SECS
            ):
                looked_at = time.monotonic()
                watched.look()
            await self._tell_all()

    # -- who asks ------------------------------------------------------------

    def _application(self) -> web.Application:
        app = web.Application(
            client_max_size=_LARGEST_BODY, middlewares=[self._guarded]
        )
        add = app.router.add_route
        add("GET", "/", self._root)
        add("GET", "/api/version", self._version)
        add("GET", "/api/server", self._server)
        add("GET", "/api/currentuser", self._current_user)
        add("POST", "/api/login", self._login)
        add("POST", "/api/logout", self._logout)
        add("GET", "/api/settings", self._settings)
        add("GET", "/api/printerprofiles", self._printer_profiles)
        add("GET", "/api/connection", self._connection)
        add("GET", "/api/printer", self._printer)
        add("GET", "/api/job", self._job)
        add("POST", "/api/job", self._command)
        add("GET", "/api/files", self._files)
        add("GET", "/api/files/local", self._files)
        add("GET", "/api/files/local/{path:.+}", self._file)
        add("GET", "/api/system/commands", self._system_commands)
        add("GET", "/plugin/appkeys/probe", self._probe)
        add("POST", "/plugin/appkeys/request", self._ask_for_a_key)
        add("GET", "/plugin/appkeys/request/{token}", self._collect_a_key)
        add("GET", "/sockjs/websocket", self._socket)
        add("GET", "/camera/{secret}/picture", self._picture)
        add("GET", "/camera/{secret}/stream", self._stream)
        add("GET", "/webcam/{anything:.*}", self._no_webcam)
        add("*", "/api/plugin/{anything:.*}", self._no_plugin)
        add("*", "/{anything:.*}", self._anything_else)
        return app

    @web.middleware
    async def _guarded(self, request: web.Request, handler: Any) -> Any:
        """Who asks, and with what key. The network was looked at before: see
        ``door``."""
        which = _which(request)
        refusal = origin.refusal_for(request.headers)
        if refusal is not None:
            self._note_refused(request, refusal.code)
            response: Any = _error(403, refusal.description)
        else:
            try:
                key = _key_of(request)
                holder = await self._aside(app_keys.holder, key) if key else None
                if holder is not None:
                    request[_HOLDER] = holder
                if holder is None and which not in _OPEN:
                    self._note_refused(request, "no_key")
                    response = _error(403, _NO_KEY)
                else:
                    response = await handler(request)
            except web.HTTPException as error:
                response = _error(error.status, error.reason)
            except answers.Refused as error:
                response = _error(error.status, error.text)
        if not response.prepared:
            if request.content.exception() is not None:
                # The connection ends with a body that cannot be read.
                response.force_close()
            for name, value in origin.ANSWER_HEADERS.items():
                response.headers[name] = value
            response.headers.setdefault("Cache-Control", "no-store")
        return response

    def _note_refused(self, request: web.Request, why: str) -> None:
        refusals.log(
            "Applications",
            request.remote,
            why,
            request.headers,
            request.method,
            _which(request),
        )

    async def _given(self, request: web.Request) -> Dict[str, Any]:
        try:
            raw = await asyncio.wait_for(request.read(), _BODY_SECS)
            given = json.loads(raw or b"{}")
        except (ValueError, RecursionError, web.RequestPayloadError):
            given = None
        except asyncio.TimeoutError:
            raise answers.Refused(408, "This took too long to come.")
        if not isinstance(given, dict):
            raise answers.Refused(400, "Send an object in JSON.")
        return given

    async def _root(self, request: web.Request) -> web.Response:
        scheme, usual = ("https", 443) if self._pair else ("http", 80)
        # By the name this was opened with, which was looked at already.
        host = origin.name_and_port(request.headers.get("Host", ""))
        address = None
        if host is not None and host[0]:
            name = f"[{host[0]}]" if ":" in host[0] else host[0]
            port = "" if self._page_port == usual else f":{self._page_port}"
            address = f"{scheme}://{name}{port}/"
        return web.Response(
            text=welcome.page(request.headers.get("Accept-Language", ""), address),
            content_type="text/html",
            headers=welcome.HEADERS,
        )

    async def _version(self, request: web.Request) -> web.Response:
        return _json(answers.version())

    async def _server(self, request: web.Request) -> web.Response:
        return _json({"version": answers.AS_VERSION, "safemode": None})

    async def _user(self, holder: Dict[str, Any]) -> Dict[str, Any]:
        sees = bool(await self._aside(cameras.cameras))
        return answers.user(holder["name"], sees)

    async def _current_user(self, request: web.Request) -> web.Response:
        holder = request.get(_HOLDER)
        return _json(await self._user(holder) if holder else answers.GUEST)

    async def _login(self, request: web.Request) -> web.Response:
        holder = request.get(_HOLDER)
        if holder is None:
            # Never by a name and a password: there is the page for that.
            self._note_refused(request, "no_key")
            return _error(403, _NO_KEY)
        session = secrets.token_hex(16)
        self._sessions[session] = holder["id"]
        while len(self._sessions) > _SESSIONS_AT_MOST:
            self._sessions.popitem(last=False)
        return _json(
            {
                **await self._user(holder),
                "active": True,
                "admin": False,
                "user": True,
                "apikey": None,
                "settings": {},
                "session": session,
                "_is_external_client": False,
                "_login_mechanism": "apikey",
            }
        )

    async def _logout(self, request: web.Request) -> web.Response:
        return web.Response(status=204)

    async def _probe(self, request: web.Request) -> web.Response:
        return web.Response(status=204)

    async def _ask_for_a_key(self, request: web.Request) -> web.Response:
        given = await self._given(request)
        name = given.get("app")
        if not isinstance(name, str) or not name.strip():
            raise answers.Refused(400, "Say which application this is.")
        try:
            token = app_keys.ask(name, request.remote)
        except app_keys.WasRefused:
            raise answers.Refused(
                429, "This was refused on Meepearl's page: ask again in an hour."
            )
        except app_keys.TooMany:
            raise answers.Refused(429, "Too many ask for a key: try again later.")
        logger.warning(
            "The application %r asks for a key, from %s",
            app_keys.clean_name(name),
            request.remote,
        )
        where = f"{_base(request)}/plugin/appkeys/request/{token}"
        return _json({"app_token": token}, 201, headers={"Location": where})

    async def _collect_a_key(self, request: web.Request) -> web.Response:
        try:
            there, key = await self._aside(
                app_keys.collect, request.match_info["token"]
            )
        except OSError as error:
            # Asked again in a moment: what was allowed still is.
            logger.error("The key of an application could not be kept: %s", error)
            return _error(503, "The key could not be kept.")
        if not there:
            return _error(404, "This was refused, or nobody answered in time.")
        if key is None:
            return _json({"message": "Awaiting decision"}, 202)
        return _json({"api_key": key})

    # -- the printer ---------------------------------------------------------

    async def _look(self) -> answers.Look:
        """How the printer is, asked for once for all who want to know."""
        self._look_how_warm_it_is()
        known, found = None, self._found
        if found is not None:
            age, known = time.monotonic() - found[0], found[1]
            serves = _LOOK_SERVES_SECS if known.answers else _SILENCE_SERVES_SECS
            if age < serves:
                return known
            if age >= _KNOWN_SERVES_SECS:
                known = None
        looking = self._looking
        if looking is None:
            looking = self._looking = asyncio.ensure_future(self._look_anew())
            looking.add_done_callback(self._looked)
        waits = _UNKNOWN_WAITS_SECS if known is None else _KNOWN_WAITS_SECS
        await asyncio.wait({looking}, timeout=waits)
        if looking.done():
            return looking.result()
        return known or answers.UNHEARD

    async def _look_anew(self) -> answers.Look:
        look: answers.Look = await self._aside(answers.look)
        return look

    def _looked(self, looking: "asyncio.Task[answers.Look]") -> None:
        if looking.cancelled():
            return
        error = looking.exception()
        # Not one that a command has made out of date.
        if self._looking is looking:
            self._looking = None
            if error is None:
                self._found = (time.monotonic(), looking.result())
        if error is not None:
            logger.warning("Could not look at the printer: %r", error)

    def _look_how_warm_it_is(self) -> None:
        """Ask the sensor, if it is time to. Nobody waits for it."""
        now = time.monotonic()
        if now - self._warmth_asked_at < _WARMTH_EVERY_SECS:
            return
        self._warmth_asked_at = now
        self._soon(self._ask_the_sensor())

    async def _ask_the_sensor(self) -> None:
        try:
            reading = await self._aside(home_assistant.temperature)
        except Exception as error:
            # Its kind alone, as wherever the token is at hand.
            logger.warning("Could not read the sensor: %s", type(error).__name__)
            return
        if reading is not None:
            degrees, unit = reading
            if unit.strip().upper().endswith("F"):
                degrees = round((degrees - 32) / 1.8, 1)
            self._warmth = (time.monotonic(), degrees)

    def _celsius(self) -> Optional[float]:
        read_at, degrees = self._warmth
        return degrees if time.monotonic() - read_at < _WARMTH_SERVES_SECS else None

    async def _printer(self, request: web.Request) -> web.Response:
        look = await self._look()
        if not look.answers:
            return _error(409, answers.NOT_ANSWERING)
        return _json(answers.printer(look, self._celsius()))

    async def _connection(self, request: web.Request) -> web.Response:
        return _json(answers.connection(await self._look()))

    async def _printer_profiles(self, request: web.Request) -> web.Response:
        return _json(
            answers.printer_profiles(_base(request), self._celsius() is not None)
        )

    async def _job(self, request: web.Request) -> web.Response:
        look = await self._look()
        return _json(await self._aside(answers.job, look))

    async def _command(self, request: web.Request) -> web.Response:
        given = await self._given(request)
        name, key_id = request[_HOLDER]["name"], request[_HOLDER]["id"]
        if self._is_commanding:
            return _error(409, "The printer is still being told something else.")
        self._is_commanding = True
        stopping = self._stopping
        assert self._loop is not None and stopping is not None
        try:
            done = await self._loop.run_in_executor(
                self._commands,
                answers.command,
                given,
                lambda: not stopping.is_set() and key_id in app_keys.good_ids(),
            )
        except (MarinerException, OSError) as error:
            # What the serial line raises is an OSError too.
            logger.warning("Asked by the application %r, the printer: %r", name, error)
            if isinstance(error, MarinerException):
                return _error(error.get_http_status(), error.get_description())
            return _error(500, answers.NOT_ANSWERING)
        finally:
            self._is_commanding = False
        logger.info(
            "The application %r at %s asked for this of the print: %s",
            name,
            request.remote,
            done,
        )
        self._found = self._looking = None
        self._soon(self._tell_all())
        return web.Response(status=204)

    async def _settings(self, request: web.Request) -> web.Response:
        camera = None
        if await self._aside(cameras.cameras):
            secret = app_keys.camera_secret(request[_HOLDER])
            camera = f"{_base(request)}/camera/{secret}"
        return _json(answers.settings(camera))

    async def _files(self, request: web.Request) -> web.Response:
        return _json(
            await self._aside(answers.files, _base(request), _is_recursive(request))
        )

    async def _file(self, request: web.Request) -> web.Response:
        found = await self._aside(
            answers.file,
            _base(request),
            request.match_info["path"],
            _is_recursive(request),
        )
        return _error(404, "There is no such file.") if found is None else _json(found)

    async def _system_commands(self, request: web.Request) -> web.Response:
        return _json({"core": [], "plugin": [], "custom": []})

    async def _no_webcam(self, request: web.Request) -> web.Response:
        # Where OctoPrint has its camera, and asked for as a last resort.
        return _error(503, "There is no camera here.")

    async def _no_plugin(self, request: web.Request) -> web.Response:
        return _error(404, "There is no such plugin.")

    async def _anything_else(self, request: web.Request) -> web.Response:
        if request.method not in ("GET", "HEAD"):
            return _error(403, answers.NOT_FROM_HERE)
        return _error(404, "There is nothing here.")

    # -- the socket ----------------------------------------------------------

    async def _socket(self, request: web.Request) -> Any:
        place = provenance.place_of(request.remote)
        unknown = [
            one
            for one in self._clients
            if one.key_id is None and provenance.place_of(one.address) == place
        ]
        if len(self._clients) >= SOCKETS_AT_MOST or len(unknown) >= UNKNOWN_AT_MOST:
            return _error(503, "Too many applications are connected.")
        ws = web.WebSocketResponse(
            heartbeat=30.0, compress=False, max_msg_size=_LARGEST_BODY
        )
        client = _Client(ws, request)
        self._clients.add(client)
        assert self._loop is not None
        too_late = self._loop.call_later(UNKNOWN_SECS, self._cut_if_unknown, client)
        try:
            await ws.prepare(request)
            await client.send(connected=answers.connected())
            async for message in ws:
                if message.type != WSMsgType.TEXT:
                    break
                if not await self._heard(client, message.data):
                    break
        finally:
            too_late.cancel()
            self._clients.discard(client)
        return ws

    def _cut_if_unknown(self, client: _Client) -> None:
        if client.key_id is None:
            client.cut()

    async def _heard(self, client: _Client, text: str) -> bool:
        """Whether to go on listening to who says *text*. How often it wants to
        be told, and of what, changes nothing: it is told little."""
        try:
            said = json.loads(text)
        except (ValueError, RecursionError):
            return False
        given = said.get("auth") if isinstance(said, dict) else None
        if given is None:
            return True
        key_id = self._sessions.get(str(given).rpartition(":")[2])
        if key_id is None or key_id not in await self._aside(app_keys.good_ids):
            await client.send(reauthRequired={"reason": "stale"})
            return False
        client.key_id = key_id
        look = await self._look()
        history = await self._aside(answers.current, look, self._celsius())
        await client.send(history=history)
        await self._tell([client], look)
        return True

    async def _tell_all(self) -> None:
        try:
            await self._tell_those_who_listen()
        except Exception:
            logger.exception("Applications were not told how the print goes")

    async def _tell_those_who_listen(self) -> None:
        if not any(client.key_id for client in self._clients):
            # The printer is not asked for nobody.
            return
        good = await self._aside(app_keys.good_ids)
        look = await self._look()
        told = []
        for client in list(self._clients):
            if client.key_id in good:
                told.append(client)
            elif client.key_id is not None:
                client.cut()
        if look is not answers.UNHEARD:
            # Else it is being looked at: they are told once something is known.
            await self._tell(told, look)

    async def _tell(self, clients: Any, look: answers.Look) -> None:
        now: Dict[str, Any] = await self._aside(answers.current, look, self._celsius())
        layers: Optional[Dict[str, Any]] = answers.layers(look)

        async def tell(client: _Client) -> None:
            await client.send(current=now)
            if layers is not None:
                await client.send(plugin=layers)

        # All at once: one that reads nothing does not hold up the others.
        await asyncio.gather(*(tell(client) for client in clients))

    # -- the camera ----------------------------------------------------------

    async def _shot(self, request: web.Request) -> Any:
        """The last picture, for the address of a key that is good."""
        secret = request.match_info["secret"]
        if await self._aside(app_keys.camera_holder, secret) is None:
            raise answers.Refused(404, "There is nothing here.")
        shot = await self._aside(cameras.latest)
        if shot is None and not await self._aside(cameras.cameras):
            raise answers.Refused(503, "There is no camera any more.")
        return shot

    async def _picture(self, request: web.Request) -> web.Response:
        until = time.monotonic() + _FIRST_PICTURE_SECS
        shot = await self._shot(request)
        # Nobody looked until now: the first one is being taken.
        while (shot is None or shot.picture is None) and time.monotonic() < until:
            if shot is not None and shot.problem is not None:
                break
            await asyncio.sleep(0.5)
            shot = await self._shot(request)
        if shot is None or shot.picture is None:
            return _error(503, "There is no picture just now.")
        return web.Response(body=shot.picture, content_type="image/jpeg")

    async def _stream(self, request: web.Request) -> Any:
        """One picture after the other, as they are taken for the page."""
        shot = await self._shot(request)
        if self._streams >= STREAMS_AT_MOST:
            return _error(503, "The camera is looked at by too many.")
        stopping = self._stopping
        assert stopping is not None
        response = web.StreamResponse(
            headers={
                "Content-Type": "multipart/x-mixed-replace; boundary=picture",
                "Cache-Control": "no-store",
                **origin.ANSWER_HEADERS,
            }
        )
        self._streams += 1
        try:
            await response.prepare(request)
            await response.write(b"--picture\r\n")
            shown, sent_at, times = None, 0.0, 2
            while not stopping.is_set() and request.transport is not None:
                now = time.monotonic()
                picture = shot.picture if shot else None
                if picture and (
                    picture is not shown or now - sent_at >= PICTURE_AGAIN_SECS
                ):
                    shown, sent_at = picture, now
                    head = (
                        "Content-Type: image/jpeg\r\n"
                        f"Content-Length: {len(shown)}\r\n\r\n"
                    ).encode("ascii")
                    # What follows a picture has some programs show it.
                    part = head + shown + b"\r\n--picture\r\n"
                    await asyncio.wait_for(response.write(part * times), SEND_SECS)
                    times = 1
                await asyncio.sleep(1.0)
                try:
                    shot = await self._shot(request)
                except answers.Refused:
                    break
        except (ConnectionError, asyncio.TimeoutError):
            if request.transport is not None:
                request.transport.abort()
        finally:
            self._streams -= 1
        return response

    # -- helpers -------------------------------------------------------------

    async def _aside(self, func: Callable[..., Any], *args: Any) -> Any:
        assert self._loop is not None
        return await self._loop.run_in_executor(None, func, *args)

    def _soon(self, work: Any) -> None:
        # Held until it is done: the loop itself does not.
        task = asyncio.ensure_future(work)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)


def _is_recursive(request: web.Request) -> bool:
    return request.query.get("recursive", "").lower() in ("true", "1", "yes", "y")
