import errno
import logging
import multiprocessing
import os
import socket
import tempfile
from typing import Any, Callable, Dict, List, Optional, Tuple

from flask import Response, abort, make_response, render_template
from jinja2 import TemplateNotFound

from mariner import config, firewall
from mariner.file_formats.reading import MalformedFile
from mariner.server.links import printed_extensions
from mariner.server.api import api as api_blueprint
from mariner.server.auth import auth_api as auth_blueprint
from mariner.server.app import (
    UPLOAD_OVERHEAD_BYTES,
    app as flask_app,
    csrf,
    frontend_dist_directory,
)
from mariner.server import (
    apps,
    arrival,
    auth,
    backup,
    cameras,
    certificate,
    diagnostics,
    dropped,
    early,
    equipment,
    fan,
    following,
    growth,
    heating,
    home_assistant,
    light,
    https,
    homekit,
    mqtt,
    origin,
    printer_models,
    profiles,
    plate,
    refusals,
    resins,
    robots,
    sessions,
    settings,
    state,
    supply,
    thermometer,
    tidying,
    timelapse,
    tls,
    upkeep,
    updating,
    waiting,
)
from mariner.server.early import serve
from mariner.server.files import printable_files, remove_stale_scratch_files
from mariner.server.providers import register_providers, start_providers
from mariner.server.utils import (
    empty_cache,
    read_cached_preview,
    read_cached_sliced_model_file,
)

from mariner.printer import has_control_character

logger: logging.Logger = logging.getLogger(__name__)

flask_app.register_blueprint(api_blueprint)
flask_app.register_blueprint(auth_blueprint)
flask_app.register_blueprint(settings.settings_api)
flask_app.register_blueprint(backup.backup_api)
flask_app.register_blueprint(profiles.profiles_api)
flask_app.register_blueprint(printer_models.printer_models_api)
flask_app.register_blueprint(resins.resins_api)
flask_app.register_blueprint(waiting.waiting_api)
flask_app.register_blueprint(plate.plate_api)
flask_app.register_blueprint(robots.robots_api)
flask_app.register_blueprint(updating.updating_api)
flask_app.register_blueprint(upkeep.upkeep_api)
flask_app.register_blueprint(home_assistant.home_assistant_api)
flask_app.register_blueprint(mqtt.mqtt_api)
flask_app.register_blueprint(homekit.homekit_api)
flask_app.register_blueprint(apps.apps_api)
flask_app.register_blueprint(equipment.equipment_api)
flask_app.register_blueprint(cameras.cameras_api)
flask_app.register_blueprint(timelapse.timelapse_api)
flask_app.register_blueprint(growth.growth_api)
flask_app.register_blueprint(tidying.tidying_api)
flask_app.register_blueprint(supply.supply_api)
# Before the slicers' interfaces are set up: two of the settings changed
# from the page are their switches.
settings.note_what_runs()
register_providers(flask_app, csrf)


def render_index() -> Any:
    template_vars: Dict[str, str] = {
        "supported_extensions": ",".join(printed_extensions()),
    }
    printer_display_name = config.get_printer_display_name()
    if printer_display_name is not None:
        template_vars["printer_display_name"] = printer_display_name
    try:
        return render_template("index.html", **template_vars)
    except TemplateNotFound:
        return _page_not_built()


def _page_not_built() -> Response:
    """The answer where the page was never built: not a stack trace."""
    unwritten = refusals.said.unwritten("page not built")
    if unwritten is not None:
        # The folder is the one looked in, which depends on how Meepearl
        # was installed: said here, not to whoever asks for the page.
        logger.warning(
            "The page has not been built: no index.html in %s. Run "
            "`npm install && npm run build` in the frontend folder of the "
            "sources (%d requests for it not written here since the last "
            "line)",
            frontend_dist_directory,
            unwritten,
        )
    response = make_response(
        "The page has not been built.\n"
        "Run `npm install && npm run build` in the frontend folder, "
        "then reload.\n",
        503,
    )
    response.mimetype = "text/plain"
    response.headers["Cache-Control"] = "no-store"
    return response


@flask_app.route("/", methods=["GET"])
def index() -> Any:
    return render_index()


@flask_app.get("/<path:spa_path>")
def spa_fallback(spa_path: str) -> Any:
    # Let /api/* and provider routes pass through to their blueprints.
    if spa_path == "api" or spa_path.startswith("api/"):
        abort(404)
    from mariner.server.providers import get_provider_prefixes

    for prefix in get_provider_prefixes():
        if spa_path == prefix or spa_path.startswith(prefix + "/"):
            abort(404)
    return render_index()


class CacheBootstrapper(multiprocessing.Process):
    """Reads every printable file once at startup, at low priority.

    Parsing a large file takes seconds on a small board. Done here, it is
    not paid for by the first listing or the first status request.
    """

    def run(self) -> None:
        os.nice(5)
        for file in printable_files():
            # One file that cannot be read must not leave the others cold.
            # A file that is not what its format says is reported, with the
            # reason, where it is read.
            try:
                read_cached_sliced_model_file(file)
            except MalformedFile:
                continue
            except Exception:
                logger.warning(
                    "Could not read %r ahead of time", file.name, exc_info=True
                )
                continue
            try:
                read_cached_preview(file)
            except MalformedFile:
                pass
            except Exception:
                logger.warning(
                    "Could not render the preview of %r", file.name, exc_info=True
                )


class _OneLine(logging.Filter):
    """Escape what would break a line in a record of the web server.

    The web server logs the path of a request it could not finish as the
    client sent it, and a path can hold a line break: the rest of it would
    then read as a log line of its own. Meepearl's own records are left
    alone; they quote client text with ``%r`` where they carry any.
    """

    def filter(self, record: logging.LogRecord) -> bool:
        if record.name.split(".")[0] == "waitress":
            message = record.getMessage()
            if has_control_character(message):
                record.msg = "".join(
                    (
                        character.encode("unicode_escape").decode("ascii")
                        if has_control_character(character)
                        else character
                    )
                    for character in message
                )
                record.args = None
        return True


class _NotAtEveryTask(logging.Filter):
    """Let through, once a minute each, the lines other programs write
    for each request: the web server's for one that waits its turn, and
    the one for a request sent without the page's token.

    A stranger has them written by the thousand, which pushes Meepearl's
    own lines out of a log that keeps only so much.
    """

    _BY_THE_THOUSAND = ("waitress.queue", "flask_wtf.csrf")

    def __init__(self) -> None:
        super().__init__()
        self._said_at: Dict[str, float] = {}

    def filter(self, record: logging.LogRecord) -> bool:
        if record.name not in self._BY_THE_THOUSAND:
            return True
        if record.created - self._said_at.get(record.name, float("-inf")) < 60:
            return False
        self._said_at[record.name] = record.created
        return True


def keep_requests_on_one_line() -> None:
    """Have every log handler in place escape the web server's records,
    and hold back its lines that come by the thousand."""
    for handler in logging.getLogger().handlers:
        for kind in (_OneLine, _NotAtEveryTask):
            if not any(isinstance(known, kind) for known in handler.filters):
                handler.addFilter(kind())


# Connections taken at once. Those of the Internet are held to part of
# them, and so is each device of the house (``mariner.server.load``).
CONNECTION_LIMIT = 64
CHANNEL_TIMEOUT_SECONDS = 60

# The code Meepearl ends with when a port it must listen on is in use, or
# may not be bound. A code of its own (that of a temporary failure, EX_TEMPFAIL
# of sysexits.h) so that the service's unit file can tell this stop from any
# other: restarting does not free a port, and a restart every few seconds only
# repeats the same line in the log.
EXIT_PORT_TAKEN = 75
_PORT_ERRORS: Tuple[int, int] = (errno.EADDRINUSE, errno.EACCES)


def use_spool_directory() -> None:
    """Have uploads wait on a drive while they arrive, not in memory.

    The web server, and Flask after it, keep an upload in a temporary file
    until it is whole. Temporary files go to /tmp unless told otherwise,
    and where /tmp is held in memory a large upload would not fit.
    """
    directory = config.get_spool_directory()
    if os.path.isdir(directory) and os.access(directory, os.W_OK | os.X_OK):
        tempfile.tempdir = directory
    else:
        logger.warning(
            "Cannot keep uploads in %r while they arrive; using %r",
            directory,
            tempfile.gettempdir(),
        )


def _listening() -> Dict[str, Any]:
    """Where the web server listens, and whether over HTTPS too.

    Sets what the application needs to know of it.
    """
    host, port = config.get_http_host(), config.get_http_port()
    in_the_clear: Dict[str, Any] = {"host": host, "port": port}
    flask_app.config.update(
        HTTPS_PORT=None,
        SESSION_COOKIE_SECURE=False,
        SESSION_COOKIE_NAME=sessions.COOKIE_NAME,
    )
    early.plain_refusal = None
    secured_port = config.get_https_port()
    # Before the certificate is made: nothing is made for a refusal.
    if firewall.https_port_clashes():
        logger.error(
            "Configuration: [https] port and [http] port are both %d. "
            "Meepearl's page is served without HTTPS until they differ",
            port,
        )
        return in_the_clear
    pair = certificate.in_use()
    if pair is None:
        if config.get_https_enabled():
            logger.warning(
                "Meepearl's page is served without HTTPS: what is typed in "
                "it, its password included, can be read on the network"
            )
        return in_the_clear
    flask_app.config.update(
        HTTPS_PORT=secured_port,
        SESSION_COOKIE_SECURE=True,
        SESSION_COOKIE_NAME=sessions.SECURED_COOKIE_NAME,
    )
    early.plain_refusal = lambda path, headers: (
        https.refusal(headers.get("Host", ""), secured_port)
        if https.is_for_the_page(path)
        else None
    )
    at = f"[{host}]" if ":" in host else host
    return {
        # Said once the ports are had: one of them may be taken.
        "once_listening": lambda: logger.info(
            "Meepearl's page is served over HTTPS on port %d", secured_port
        ),
        "listen": f"{at}:{port} {at}:{secured_port}",
        "tls": tls.context(*pair),
        "tls_port": secured_port,
        # Renewed by a program of its own: taken without a restart.
        "tls_files": pair,
    }


def _ports_wanted(listening: Dict[str, Any]) -> List[Tuple[str, int]]:
    """The (address, port) pairs the web server is to listen on."""
    if "listen" in listening:
        wanted = []
        for one in str(listening["listen"]).split():
            host, _, port = one.rpartition(":")
            wanted.append((host.strip("[]"), int(port)))
        return wanted
    return [(listening["host"], int(listening["port"]))]


def _check_ports_are_free(listening: Dict[str, Any]) -> None:
    """End Meepearl, before any work is done, if a port is in use.

    Each address is bound as the web server will bind it, and let go at
    once. The web server makes its own sockets when it starts, so a port
    taken in the moment between this and then is still caught there (same
    code); what is looked at here is the common case, a port held by
    another program, found before the cache is emptied and read again.
    Anything else that goes wrong is left to the web server.
    """
    for host, port in _ports_wanted(listening):
        try:
            found = socket.getaddrinfo(
                host, port, type=socket.SOCK_STREAM, flags=socket.AI_PASSIVE
            )
        except OSError:
            continue
        for family, kind, protocol, _, address in found:
            try:
                probe = socket.socket(family, kind, protocol)
            except OSError:
                continue
            try:
                probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                if family == socket.AF_INET6:
                    # As the web server takes it: for IPv6 alone.
                    probe.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)
                probe.bind(address)
            except OSError as error:
                if error.errno in _PORT_ERRORS:
                    at = f"[{host}]:{port}" if ":" in host else f"{host}:{port}"
                    _cannot_listen(at, error)
            finally:
                probe.close()


def _cannot_listen(at: str, error: OSError) -> None:
    if error.errno == errno.EACCES:
        advice = (
            "A port under 1024 needs rights Meepearl is not given: choose "
            "1024 or above under [http] or [https] in the configuration"
        )
    else:
        advice = (
            "Another program may be using the port: change it under [http] "
            "or [https] in the configuration"
        )
    logger.error("Meepearl cannot listen on %s: %s. %s", at, error, advice)
    raise SystemExit(EXIT_PORT_TAKEN if error.errno in _PORT_ERRORS else 1)


def main() -> None:
    # Global log level applies to mariner.* and waitress output.
    log_level = getattr(logging, config.get_log_level(), logging.INFO)
    if not logging.getLogger().handlers:
        logging.basicConfig(level=log_level)
    else:
        logging.getLogger().setLevel(log_level)
    logging.getLogger("mariner").setLevel(log_level)
    logging.getLogger("waitress").setLevel(log_level)
    keep_requests_on_one_line()
    diagnostics.note_problems()

    # Before any work is done: a port in use ends Meepearl here, not after
    # the cache was emptied and read again.
    listening = _listening()
    _check_ports_are_free(listening)

    # First of all the work on the files directory: nothing else is reading
    # or writing it yet. After logging is set up, so that what was removed
    # is reported.
    remove_stale_scratch_files()

    # What was remembered of files deleted since is of no use, and nothing
    # else removes it. The warm-up reads again the files that are there.
    empty_cache()
    CacheBootstrapper().start()
    start_providers()
    home_assistant.start()
    mqtt.start()
    homekit.start()
    robots.start()
    following.start()
    thermometer.start()
    heating.start()
    fan.start()
    waiting.start()
    light.start()
    upkeep.start()
    cameras.start()
    timelapse.start()
    growth.start()
    arrival.start()
    dropped.start()
    supply.start()

    # A password that is lost is cleared by a file on the boot drive.
    auth.clear_if_asked_on_the_boot_drive()

    # The same key at every start: a page left open goes on working, and
    # whoever is signed in stays so.
    try:
        usable = auth.signed_out_list_is_usable()
    except OSError as error:
        # Looked at twice and still out of reach: Meepearl starts all the
        # same, for the printer to be watched, and as with a damaged list
        # no session from before is good.
        logger.warning("What was signed out of is out of reach (%s)", error)
        usable = False
    if usable:
        flask_app.config["SECRET_KEY"] = state.session_key()
    else:
        # The sessions signed out of would all work again: every session
        # ends instead, by a new key.
        logger.warning(
            "What was signed out of cannot be read: every browser has to "
            "sign in again"
        )
        flask_app.config["SECRET_KEY"] = state.new_session_key()
        if state.session_key_is_kept():
            auth.start_signed_out_list_again()
        else:
            # The old key would be read at the next start: the list stays
            # as it is until the new key is on the disk.
            auth.hold_signed_out_in_memory()
            logger.warning(
                "The new key of sessions was not kept: what was signed out "
                "of is left as it is"
            )

    # A slicer's interface that is switched off is sent no file either.
    early.UPLOAD_PREFIXES = ("/api/upload_file",) + (
        (origin.SLICER_PREFIX + "upload/",) if config.get_uvtools_enabled() else ()
    )

    # Asked for before a body is taken in, not once it has been stored.
    early.password_refusal = lambda method, path, headers, peer: auth.refusal(
        path,
        sessions.read(flask_app, headers.get("Cookie", ""), sessions.sent_key(headers)),
        sessions.sent_key(headers),
        method,
        peer,
    )

    for ignored in config.ignored_settings() + origin.unusable_entries():
        logger.warning("Configuration: %s", ignored)
    use_spool_directory()
    # Whether the ports were had: what goes wrong after is something else.
    had: List[bool] = []
    said: Optional[Callable[[], None]] = listening.pop("once_listening", None)

    def once_listening() -> None:
        had.append(True)
        if said is not None:
            said()
        updating.say_up()

    updating.take_up()
    try:
        serve(
            flask_app,
            once_listening=once_listening,
            **listening,
            # Left to itself the web server refuses anything over a gigabyte.
            max_request_body_size=config.get_max_upload_bytes() + UPLOAD_OVERHEAD_BYTES,
            # Each connection can hold an upload waiting on the drive.
            connection_limit=CONNECTION_LIMIT,
            # A connection that says nothing is closed after this long, or up
            # to half as long again. It holds one of the few there are.
            channel_timeout=CHANNEL_TIMEOUT_SECONDS,
            # select(), which it uses unless told, ends the whole program
            # once anything of Meepearl's holds more than a thousand files
            # and connections open.
            asyncore_use_poll=True,
        )
    except OSError as error:
        if had:
            # Not a port: said as it is, with where it came from.
            logger.exception("Meepearl stopped serving: %s", error)
            raise SystemExit(1)
        # A port another program holds, most often.
        at = listening.get("listen") or f"{listening['host']}:{listening['port']}"
        _cannot_listen(at, error)
