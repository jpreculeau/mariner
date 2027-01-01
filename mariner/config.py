import errno
import math
import os
import pwd
import stat
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable, Dict, List, MutableMapping, Optional, Tuple, cast

import ipaddress
import re
import toml

SERVICE_ACCOUNT = "meepearl"
# The accounts people sign in with are numbered from here on Debian, on
# Raspberry Pi OS and on the systems the rpm is made for.
FIRST_ORDINARY_UID = 1000
HERE_SETTINGS = "config.toml"
HOME_SETTINGS = "~/.meepearl/config.toml"
PACKAGED_SETTINGS = "/etc/meepearl/config.toml"
# Files a script may leave beside the packaged settings, read after them.
DROP_INS = "/etc/meepearl/config.d"


def service_uid(account: str = SERVICE_ACCOUNT) -> Optional[int]:
    """The uid of the account the installed service runs under.

    None where it is not installed.
    """
    try:
        uid = pwd.getpwnam(account).pw_uid
    except KeyError:
        return None
    # The package makes a system account. An account of that name that
    # someone signs in with is theirs: Meepearl run under it is run by hand.
    return uid if uid < FIRST_ORDINARY_UID else None


def runs_for_the_service(euid: int, service: Optional[int]) -> bool:
    """Whether this process reads the settings of the installed service.

    That is when run under its account, or as root where it is installed.
    """
    return service is not None and euid in (0, service)


def _is_a_file(path: Path) -> bool:
    return path.exists() and not path.is_dir()


def _refusal(found: "os.stat_result", owner_uid: int) -> Optional[str]:
    """Why what was looked at is not to be trusted with the settings, or None.

    Whoever can write to a settings file, or to the folder it is in, sets
    what Meepearl does: it must be root's and root's alone to change.
    """
    if found.st_uid != owner_uid:
        return "it does not belong to root"
    if found.st_mode & 0o022:
        return "accounts other than root can change it"
    return None


def _written_out(error: object) -> str:
    """The words of an error, fit for one line of a log or of a terminal.

    They may quote what a file holds: what is not a character to read is
    written out, not sent.
    """
    return "".join(one if one.isprintable() else repr(one)[1:-1] for one in str(error))


def _load_drop_in(path: str, owner_uid: int) -> Tuple[Optional[Dict[str, Any]], str]:
    """The settings of one drop-in file, or None and why it is not read.

    The file is looked at and read through the same open file, so that it
    cannot be swapped for another between the two. A link is not followed,
    and a pipe does not make the open wait.
    """
    try:
        descriptor = os.open(
            path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC
        )
    except OSError as error:
        if error.errno == errno.ELOOP:
            return None, "it is a link"
        return None, f"it cannot be read ({_written_out(error)})"
    file = None
    try:
        found = os.fstat(descriptor)
        if not stat.S_ISREG(found.st_mode):
            return None, "it is not a file"
        why = _refusal(found, owner_uid)
        if why:
            return None, why
        file = os.fdopen(descriptor, "r", encoding="utf-8")
        with file:
            text = file.read()
    except (OSError, ValueError) as error:
        return None, f"it cannot be read ({_written_out(error)})"
    finally:
        if file is None:
            os.close(descriptor)
    try:
        return cast(Dict[str, Any], toml.loads(text)), ""
    except Exception as error:  # the library raises more than its own error
        return None, f"it is not TOML ({_written_out(error)})"


def _drop_ins(folder: str, owner_uid: int) -> Tuple[List[str], List[str]]:
    """The drop-in files that are read, in the order of their names, and
    what was passed over, in words (see ``_read_drop_ins``)."""
    read, lines = _read_drop_ins(folder, owner_uid)
    return [path for path, _ in read], lines


def _read_drop_ins(
    folder: str, owner_uid: int
) -> Tuple[List[Tuple[str, Dict[str, Any]]], List[str]]:
    """The drop-in files with what each sets, in the order of their names,
    and what was passed over, in words.

    Each is opened once: what is read is what was looked at.

    Nothing is read from a folder that is not a real folder of *owner_uid*
    that nobody else can write in. Of the files in it, those named ``*.toml``
    that do not start with a dot, and that pass the same look. Nothing here
    is fatal: Meepearl starts with the rest.
    """
    try:
        found = os.lstat(folder)
    except OSError:
        return [], []
    if stat.S_ISLNK(found.st_mode):
        return [], [f"{folder} is not read: it is a link"]
    if not stat.S_ISDIR(found.st_mode):
        return [], [f"{folder} is not read: it is not a folder"]
    why = _refusal(found, owner_uid)
    if why:
        return [], [f"{folder} is not read: {why}"]
    try:
        names = sorted(os.listdir(folder))
    except OSError as error:
        return [], [f"{folder} is not read: it cannot be read ({error})"]
    accepted: List[Tuple[str, Dict[str, Any]]] = []
    lines: List[str] = []
    for name in names:
        if not name.endswith(".toml") or name.startswith("."):
            continue
        path = os.path.join(folder, name)
        if os.path.isdir(path) and not os.path.islink(path):
            # A sub-folder is not a drop-in, and nobody means it for one.
            continue
        loaded, why = _load_drop_in(path, owner_uid)
        if loaded is None:
            lines.append(f"{path} is not read: {why}")
        else:
            accepted.append((path, loaded))
    return accepted, lines


def _merged(base: Dict[str, Any], over: Dict[str, Any]) -> Dict[str, Any]:
    """*base* with *over* on top, table by table, key by key.

    Anything that is not a table on both sides (a number, a list, a table
    where the other has a text) is replaced whole by *over*'s.
    """
    result = dict(base)
    for key, value in over.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _merged(result[key], value)
        else:
            result[key] = value
    return result


def settings_files(
    for_the_service: bool,
    here: str,
    home: str,
    packaged: str,
    drop_ins: str,
    owner_uid: int,
    passed_over: Optional[List[str]] = None,
) -> List[str]:
    """The settings files to read, in order.

    For the service: *packaged* alone, if it is a file. Otherwise the first
    found of *here*, *home* (``~`` expanded) and *packaged*.

    After it, the files of the folder *drop_ins* that are accepted (see
    ``_drop_ins``), when the service reads, or when *packaged* is the one
    in use: not after a file of the running folder or of the home, which
    are for someone trying things. What is passed over is added, in words,
    to *passed_over*.
    """
    base, read, lines = _settings(
        for_the_service, here, home, packaged, drop_ins, owner_uid
    )
    if passed_over is not None:
        passed_over.extend(lines)
    return base + [path for path, _ in read]


def _settings(
    for_the_service: bool,
    here: str,
    home: str,
    packaged: str,
    drop_ins: str,
    owner_uid: int,
) -> Tuple[List[str], List[Tuple[str, Dict[str, Any]]], List[str]]:
    """The base file to read (one at most), the drop-ins with what each
    sets, and what was passed over (see ``settings_files``)."""
    base: List[str] = []
    if for_the_service:
        if _is_a_file(Path(packaged)):
            base = [str(Path(packaged).absolute())]
    else:
        potential_paths: List[Path] = [Path(here)]
        try:
            potential_paths.append(Path(home).expanduser())
        except RuntimeError:
            # An account with no home at all: the other places are read.
            pass
        potential_paths.append(Path(packaged))
        for path in potential_paths:
            if _is_a_file(path):
                base = [str(path.absolute())]
                break
    if not for_the_service and base != [str(Path(packaged).absolute())]:
        return base, [], []
    read, lines = _read_drop_ins(drop_ins, owner_uid)
    return base, read, lines


# What the settings read last passed over, in words: set each time they are
# really read (see _get_config), and said at start and by the commands.
_passed_over: List[str] = []


@lru_cache(maxsize=None)
def _get_config() -> MutableMapping[str, object]:
    base, read, lines = _settings(
        runs_for_the_service(os.geteuid(), service_uid()),
        HERE_SETTINGS,
        HOME_SETTINGS,
        PACKAGED_SETTINGS,
        DROP_INS,
        0,
    )
    settings: Dict[str, Any] = {}
    for filename in base:
        with open(filename, "r") as file:
            settings = cast(Dict[str, Any], toml.loads(file.read()))
    for _, sets in read:
        settings = _merged(settings, sets)
    _passed_over[:] = lines
    return settings


def passed_over() -> List[str]:
    """The drop-in files and the folder of them that are not read, in words."""
    _get_config()
    return list(_passed_over)


def get_files_directory() -> Path:
    config = _get_config()
    return Path(str(config.get("files_directory", "/mnt/usb_share")))


# What was changed from Meepearl's page, which comes before the file: see
# mariner.server.settings, which fills this in.
overrides: Dict[str, Any] = {}


def get_assume_printer_off() -> bool:
    """Whether a printer that does not answer is taken for switched off.

    Changing or deleting a file then goes ahead without the question the
    page otherwise asks. Set from the page only.
    """
    return overrides.get("assume_printer_off") is True


def get_printer_display_name() -> Optional[str]:
    if isinstance(overrides.get("printer_display_name"), str):
        return overrides["printer_display_name"]
    printer_config = _get_config().get("printer")
    if not isinstance(printer_config, dict):
        return None
    display_name = printer_config.get("display_name")
    if display_name is None:
        return None
    return str(display_name)


def get_printer_serial_port() -> str:
    default_port = "/dev/serial0"
    printer_config = _get_config().get("printer")
    if not isinstance(printer_config, dict):
        return default_port
    return str(printer_config.get("serial_port", default_port))


def get_printer_baudrate() -> int:
    default_baudrate = 115200
    printer_config = _get_config().get("printer")
    if not isinstance(printer_config, dict):
        return default_baudrate
    return int(printer_config.get("baudrate", default_baudrate))


def get_printer_link_kind() -> str:
    """How the printer is reached: by its serial port, or as one of ``links``."""
    printer_config = _get_config().get("printer")
    if not isinstance(printer_config, dict):
        return "serial"
    return str(printer_config.get("link", "serial"))


def get_printer_address() -> str:
    """Where a printer reached over the network is."""
    printer_config = _get_config().get("printer")
    if not isinstance(printer_config, dict):
        return ""
    return str(printer_config.get("address", ""))


def get_printer_link() -> Tuple[str, str]:
    """How the printer is reached, and its address where it has one."""
    link = overrides.get("printer_link")
    if isinstance(link, dict):
        return (str(link["kind"]), str(link["address"]))
    return (get_printer_link_kind(), get_printer_address())


def get_printer_link_password() -> str:
    """The password that the printer asks for, "" without one.

    It is given on the page alone, and kept in the state folder: the
    configuration file may be read by others.
    """
    link = overrides.get("printer_link")
    return str(link.get("password", "")) if isinstance(link, dict) else ""


def get_log_level() -> str:
    """Global process log level (DEBUG, INFO, WARNING, ERROR, CRITICAL)."""
    level = _get_config().get("log_level", "INFO")
    valid = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
    level_str = str(level).upper()
    if level_str not in valid:
        return "INFO"
    return level_str


def get_http_host() -> str:
    default_host = "0.0.0.0"
    http_config = _get_config().get("http")
    if not isinstance(http_config, dict):
        return default_host
    return str(http_config.get("host", default_host))


def get_http_port() -> int:
    default_port = 5050
    http_config = _get_config().get("http")
    if not isinstance(http_config, dict):
        return default_port
    return int(http_config.get("port", default_port))


def _https() -> MutableMapping[str, object]:
    section = _get_config().get("https")
    return section if isinstance(section, dict) else {}


def get_https_enabled() -> bool:
    """Whether Meepearl serves its page over HTTPS itself.

    On unless it is plainly switched off: taken for off, something that is
    neither true nor false would put the page in the clear without anyone
    having said so.
    """
    return _https().get("enabled", True) is not False


DEFAULT_HTTPS_PORT = 5443


def _is_a_port(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and 0 < value < 65536


def get_https_port() -> int:
    port = _https().get("port", DEFAULT_HTTPS_PORT)
    return port if _is_a_port(port) else DEFAULT_HTTPS_PORT  # type: ignore


def _own_certificate() -> Optional[Tuple[str, str]]:
    """The certificate and key of the owner's own, when both are named."""
    certificate, key = _https().get("certificate"), _https().get("key")
    if isinstance(certificate, str) and isinstance(key, str):
        return certificate, key
    return None


def get_https_certificate() -> Optional[str]:
    own = _own_certificate()
    return own[0] if own else None


def get_https_key() -> Optional[str]:
    own = _own_certificate()
    return own[1] if own else None


def get_https_strict() -> bool:
    """Whether browsers are told to go to the public name over HTTPS alone.

    ``strict_transport`` under ``[https]``. Off unless asked for: a browser
    that was told keeps to it for a year.
    """
    return _https().get("strict_transport") is True


def _internet() -> MutableMapping[str, object]:
    section = _get_config().get("internet")
    return section if isinstance(section, dict) else {}


def _is_a_network(given: object) -> bool:
    if not isinstance(given, str):
        return False
    try:
        ipaddress.ip_network(given, strict=False)
    except ValueError:
        return False
    return True


def _networks(name: str) -> List[str]:
    given = _internet().get(name, [])
    if not isinstance(given, list):
        return []
    return [one for one in given if _is_a_network(one)]


def get_local_networks() -> List[str]:
    """Networks taken for local besides the usual ones.

    ``local_networks`` under ``[internet]``: see mariner.server.provenance.
    """
    return _networks("local_networks")


def get_not_local() -> List[str]:
    """Addresses and networks that are not local, whatever they look like.

    ``not_local`` under ``[internet]``: a router that passes connections
    on under its own address, a tunnel that ends on this computer.
    """
    return _networks("not_local")


def get_host_commands_from_internet() -> bool:
    """Whether the computer can be stopped or restarted from the Internet.

    Only when plainly allowed.
    """
    return _internet().get("host_commands", False) is True


_A_NAME: re.Pattern[str] = re.compile(
    r"(?=.{1,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}"
)
DEFAULT_PUBLIC_PORT = 443


def get_public_name() -> Optional[str]:
    """The name Meepearl is reached under from the Internet, if it has one.

    ``public_name`` under ``[internet]``, as in ``printer.example.org``:
    Meepearl answers to it besides its address and local names.
    """
    given = _internet().get("public_name")
    if not isinstance(given, str):
        return None
    name = given.strip().lower().rstrip(".")
    return name if _A_NAME.fullmatch(name) else None


def get_public_port() -> int:
    """The port its page is reached at from the Internet, over HTTPS.

    ``public_port`` under ``[internet]``: the port the router listens on,
    where it is not the one it passes connections on to. 443 unless said.
    """
    given = _internet().get("public_port", DEFAULT_PUBLIC_PORT)
    if isinstance(given, bool) or not isinstance(given, int):
        return DEFAULT_PUBLIC_PORT
    return given if 1 <= given <= 65535 else DEFAULT_PUBLIC_PORT


def get_http_allowed_hosts() -> List[str]:
    """Names Meepearl answers to besides its address and local names.

    ``allowed_hosts`` under ``[http]``: a list of names, or ``"*"`` for any.
    """
    http_config = _get_config().get("http")
    if not isinstance(http_config, dict):
        return []
    hosts = http_config.get("allowed_hosts", [])
    if isinstance(hosts, str):
        return [hosts]
    if not isinstance(hosts, list):
        return []
    return [str(host) for host in hosts]


def get_http_allowed_origins() -> List[str]:
    """Addresses at which Meepearl's page is served, besides its own.

    ``allowed_origins`` under ``[http]``: whole addresses such as
    ``"https://printer.example.org"``, for a relay in front of Meepearl
    that asks it under another name, port or scheme than the browser used.
    """
    http_config = _get_config().get("http")
    if not isinstance(http_config, dict):
        return []
    origins = http_config.get("allowed_origins", [])
    if isinstance(origins, str):
        return [origins]
    if not isinstance(origins, list):
        return []
    return [str(one) for one in origins]


DEFAULT_MAX_UPLOAD_SIZE_MB = 2048


def get_max_upload_bytes() -> int:
    """The largest file any interface accepts, in bytes.

    Set in megabytes as ``max_upload_size_mb`` under ``[http]``. Anything
    but a whole number above zero is taken for the default.
    """
    megabytes: object = DEFAULT_MAX_UPLOAD_SIZE_MB
    http_config = _get_config().get("http")
    if isinstance(http_config, dict):
        megabytes = http_config.get("max_upload_size_mb", megabytes)
    if isinstance(megabytes, bool) or not isinstance(megabytes, int) or megabytes <= 0:
        megabytes = DEFAULT_MAX_UPLOAD_SIZE_MB
    return megabytes * 1024 * 1024


def ignored_settings() -> List[str]:
    """What the configuration sets in a way that is passed over, in words.

    For the log at start: a setting quietly taken for its default, or for
    off, looks like one that was applied.
    """
    found = passed_over()
    http_config = _get_config().get("http")
    if isinstance(http_config, dict) and "max_upload_size_mb" in http_config:
        megabytes = http_config["max_upload_size_mb"]
        whole = isinstance(megabytes, int) and not isinstance(megabytes, bool)
        if not (whole and megabytes > 0):
            found.append(
                f"[http] max_upload_size_mb = {megabytes!r} is not a whole "
                f"number above zero: {DEFAULT_MAX_UPLOAD_SIZE_MB} is used"
            )
    if "enabled" in _https() and not isinstance(_https()["enabled"], bool):
        found.append(
            f"[https] enabled = {_https()['enabled']!r} is neither true nor "
            "false: HTTPS stays on"
        )
    if "port" in _https() and not _is_a_port(_https()["port"]):
        found.append(
            f"[https] port = {_https()['port']!r} is not a port (a whole "
            f"number from 1 to 65535): {DEFAULT_HTTPS_PORT} is used"
        )
    if "strict_transport" in _https() and not isinstance(
        _https()["strict_transport"], bool
    ):
        found.append(
            f"[https] strict_transport = {_https()['strict_transport']!r} is "
            "neither true nor false: it stays off"
        )
    if ("certificate" in _https() or "key" in _https()) and not _own_certificate():
        found.append(
            "[https] certificate and [https] key go together, each the path "
            "of a file: Meepearl makes a certificate of its own instead"
        )
    for name in ("local_networks", "not_local"):
        if name not in _internet():
            continue
        given = _internet()[name]
        if not isinstance(given, list):
            found.append(
                f"[internet] {name} = {given!r} is not a list of networks: "
                "it is passed over"
            )
            continue
        for one in given:
            if not _is_a_network(one):
                found.append(
                    f"[internet] {name}: {one!r} is neither an address nor a "
                    "network (as in 192.168.1.0/24): it is passed over"
                )
    if "public_name" in _internet() and get_public_name() is None:
        found.append(
            f"[internet] public_name = {_internet()['public_name']!r} is not a "
            "name (as in printer.example.org, without https:// or a port): "
            "it is passed over"
        )
    if "public_port" in _internet():
        given = _internet()["public_port"]
        if (
            isinstance(given, bool)
            or not isinstance(given, int)
            or not (1 <= given <= 65535)
        ):
            found.append(
                f"[internet] public_port = {given!r} is not a port: "
                f"{DEFAULT_PUBLIC_PORT} is used"
            )
    if "host_commands" in _internet() and not isinstance(
        _internet()["host_commands"], bool
    ):
        found.append(
            f"[internet] host_commands = {_internet()['host_commands']!r} is "
            "neither true nor false: it is taken for false"
        )
    resin_config = _get_config().get("resin")
    if isinstance(resin_config, dict):
        for name in ("price_per_litre", "price_per_kg"):
            if name in resin_config and _resin_price(name) is None:
                found.append(
                    f"[resin] {name} = {resin_config[name]!r} is not a number "
                    "above zero: no cost is shown for it"
                )
        if "currency" in resin_config and _configured_currency() is None:
            found.append(
                f"[resin] currency = {resin_config['currency']!r} is not the three "
                "letters of a currency: the country of the system's locale decides"
            )
    if "history_limit" in _sdcp_config() and not _valid_history_limit(
        _sdcp_config()["history_limit"]
    ):
        found.append(
            f"[sdcp] history_limit = {_sdcp_config()['history_limit']!r} is "
            f"not a whole number from 1: {DEFAULT_HISTORY_LIMIT} is used"
        )
    for name, longest, default in (
        ("printing_secs", MAX_FOLLOW_PRINTING_SECS, DEFAULT_FOLLOW_PRINTING_SECS),
        ("idle_secs", MAX_FOLLOW_IDLE_SECS, DEFAULT_FOLLOW_IDLE_SECS),
    ):
        given = _follow_config().get(name, default)
        if not _valid_follow_secs(given, longest):
            found.append(
                f"[follow] {name} = {given!r} is not a number from "
                f"{MIN_FOLLOW_SECS:g} to {longest:g}: {default} is used"
            )
    stir_minutes = _plate_config().get("stir_before_print", 0)
    if not _valid_stir_before_print(stir_minutes):
        found.append(
            f"[plate] stir_before_print = {stir_minutes!r} is not a whole number "
            f"of minutes from 0 to {LONGEST_STIR_MINUTES}: 0 is used"
        )
    stir_after = _plate_config().get("stir_after_hours", 0)
    if not _valid_stir_after_hours(stir_after):
        found.append(
            f"[plate] stir_after_hours = {stir_after!r} is not a whole number "
            f"of hours from 0 to {LONGEST_STIR_AFTER_HOURS}: 0 is used"
        )
    down_to = _plate_config().get("stir_down_to_mm", LOWEST_STIR_MM)
    if not _valid_stir_down_to(down_to):
        found.append(
            f"[plate] stir_down_to_mm = {down_to!r} is not a number from "
            f"{LOWEST_STIR_MM:g} to {HIGHEST_STIR_MM:g}: {HIGHEST_STIR_MM:g} is used"
        )
    if "port" in _octoprint_config() and not _is_a_port(_octoprint_config()["port"]):
        found.append(
            f"[octoprint] port = {_octoprint_config()['port']!r} is not a port (a "
            f"whole number from 1 to 65535): {DEFAULT_OCTOPRINT_PORT} is used"
        )
    for section in ("uvtools", "sdcp", "octoprint", "follow", "adhesion_check"):
        section_config = _get_config().get(section)
        if isinstance(section_config, dict) and "enabled" in section_config:
            value = section_config["enabled"]
            if not isinstance(value, bool):
                found.append(
                    f"[{section}] enabled = {value!r} is neither true nor "
                    "false: it is taken for false"
                )
    return found


def get_spool_directory() -> str:
    """Where an upload is kept while it arrives: a place on a drive.

    The web server writes an upload to a temporary file before handing it
    over. In the default place for those, /tmp, it would be held in memory
    on systems where /tmp is, and a file can be larger than the memory of
    the board.
    """
    default_directory = "/var/tmp"
    http_config = _get_config().get("http")
    if not isinstance(http_config, dict):
        return default_directory
    return str(http_config.get("spool_directory", default_directory))


def get_state_directory() -> str:
    """Where Meepearl keeps what must outlast a restart, for itself alone.

    The key of sessions, the password's hash, the settings changed from
    the page. ``directory`` under ``[state]``; the default is the folder
    systemd makes for the service.
    """
    default_directory = "/var/lib/meepearl"
    state_config = _get_config().get("state")
    if not isinstance(state_config, dict):
        return default_directory
    return str(state_config.get("directory", default_directory))


# Where things are kept when the state directory cannot be made: in the
# home of the account Meepearl runs under. For a Meepearl run by hand, not for
# the installed service, whose account has no home (see state_fallbacks).
STATE_FALLBACKS: List[str] = ["~/.meepearl/state"]


def state_fallbacks(for_the_service: bool) -> List[str]:
    """Where things may be kept when the state directory cannot be made.

    Nowhere for the installed service, whose account has no home.
    """
    return [] if for_the_service else STATE_FALLBACKS


def state_directory_can_be_made(wanted: str) -> bool:
    """Whether Meepearl would make and use a folder at *wanted*.

    Nothing is made for asking. Meepearl and the commands about the
    password go by this, so that they look in the same folder. One
    reached through a link is not used: it could lead to where another
    account reads or writes.
    """
    above = os.path.abspath(os.path.expanduser(wanted))
    if os.path.realpath(above) != above:
        return False
    while not os.path.lexists(above):
        parent = os.path.dirname(above)
        if parent == above:
            return False
        above = parent
    return os.path.isdir(above) and os.access(above, os.W_OK | os.X_OK)


def state_directories(fallbacks: List[str]) -> List[str]:
    """The folders the state may be kept in, the one asked for first, `~` expanded."""
    return [
        os.path.expanduser(one) for one in [get_state_directory()] + list(fallbacks)
    ]


def state_directory_to_read(
    fallbacks: List[str], usable: Callable[[str], bool]
) -> Optional[str]:
    """The folder to look in for what was kept, or None. None is made.

    The one asked for if it is there: if *usable* says no, nothing is read
    and no other is looked in. If it is not there but can be made, nothing
    is read yet, as it will be made at the first thing kept. Otherwise the
    first other folder that is there and that *usable* accepts.
    """
    wanted = state_directories(fallbacks)[0]
    if os.path.lexists(wanted):
        return wanted if usable(wanted) else None
    if state_directory_can_be_made(wanted):
        return None
    for fallback in state_directories(fallbacks)[1:]:
        if os.path.isdir(fallback) and usable(fallback):
            return fallback
    return None


def state_directory_to_write(
    fallbacks: List[str], usable: Callable[[str], bool]
) -> Optional[str]:
    """The folder to keep things in: the first one that *usable* accepts, or None.

    *usable* may make the folder, so it is asked of each in turn and no
    further than the first that is accepted.
    """
    for folder in state_directories(fallbacks):
        if usable(folder):
            return folder
    return None


DEFAULT_CACHE_DIRECTORY = "/var/cache/meepearl"


def get_cache_directory() -> str:
    default_directory = DEFAULT_CACHE_DIRECTORY
    cache_config = _get_config().get("cache")
    if not isinstance(cache_config, dict):
        return default_directory
    return str(cache_config.get("directory", default_directory))


def _switch(value: object) -> bool:
    """Whether a setting that switches something on says so.

    Only ``true`` does. Anything else is taken for off: ``"false"`` between
    quotes is text, which would otherwise count as on.
    """
    return value is True


def get_uvtools_enabled() -> bool:
    """Whether the routes UVtools sends files and commands to are served."""
    if isinstance(overrides.get("uvtools_enabled"), bool):
        return overrides["uvtools_enabled"]
    uvtools_config = _get_config().get("uvtools")
    if not isinstance(uvtools_config, dict):
        return True
    return _switch(uvtools_config.get("enabled", True))


def _sdcp_config() -> Dict[str, Any]:
    # Values come back as Any (rather than object) so callers can coerce them
    # with int()/float(), matching how the other config sections narrow.
    sdcp_config = _get_config().get("sdcp")
    if not isinstance(sdcp_config, dict):
        return {}
    return sdcp_config


def get_sdcp_enabled() -> bool:
    if isinstance(overrides.get("sdcp_enabled"), bool):
        return overrides["sdcp_enabled"]
    return _switch(_sdcp_config().get("enabled", True))


DEFAULT_OCTOPRINT_PORT = 5001


def _octoprint_config() -> Dict[str, Any]:
    octoprint_config = _get_config().get("octoprint")
    return octoprint_config if isinstance(octoprint_config, dict) else {}


def get_octoprint_enabled() -> bool:
    """Whether applications made for OctoPrint are answered. Off at first."""
    if isinstance(overrides.get("octoprint_enabled"), bool):
        return overrides["octoprint_enabled"]
    return _switch(_octoprint_config().get("enabled", False))


def get_octoprint_port() -> int:
    port = _octoprint_config().get("port", DEFAULT_OCTOPRINT_PORT)
    return port if _is_a_port(port) else DEFAULT_OCTOPRINT_PORT


def get_printer_profile() -> Optional[Dict[str, Any]]:
    """The profile chosen on the page (see mariner.server.profiles), if any."""
    profile = overrides.get("printer_profile")
    return profile if isinstance(profile, dict) else None


def _of_the_model(field: str, setting: str) -> Optional[str]:
    """What the profile says of the printer, else ``[sdcp]``, else None."""
    profile = get_printer_profile()
    if profile is not None:
        return str(profile[field])
    configured = _sdcp_config().get(setting)
    return None if configured is None else str(configured)


def get_printer_later() -> bool:
    """Whether the page was told, when it asked which printer this is, not to."""
    return overrides.get("printer_later") is True


def get_vat_ml() -> Optional[float]:
    """How much resin the vat holds, where the profile says so."""
    return (get_printer_profile() or {}).get("vat_ml")


def get_sdcp_brand_name() -> str:
    brand = _of_the_model("brand", "brand_name")
    return "CBD" if brand is None else brand


def get_sdcp_machine_name() -> str:
    model = _of_the_model("model", "machine_name")
    if model is not None:
        return model
    return get_printer_display_name() or "Meepearl"


def get_sdcp_firmware_version() -> str:
    """Firmware version to advertise. Empty means read it from the printer."""
    return str(_sdcp_config().get("firmware_version", ""))


def get_sdcp_resolution() -> str:
    """Panel resolution as ``WxH``. Empty means derive it from a sliced file."""
    return _of_the_model("resolution", "resolution") or ""


def get_sdcp_xyz_size() -> str:
    """Build volume as ``XxYxZ`` in mm. Empty means derive it from a file."""
    return _of_the_model("xyz_size", "xyz_size") or ""


def get_sdcp_mainboard_id() -> Optional[str]:
    mainboard_id = _sdcp_config().get("mainboard_id")
    if mainboard_id is None:
        return None
    return str(mainboard_id)


def get_sdcp_discovery_port() -> int:
    return int(_sdcp_config().get("discovery_port", 3000))


def get_sdcp_server_port() -> int:
    return int(_sdcp_config().get("server_port", 3030))


def get_sdcp_poll_interval_secs() -> float:
    return float(_sdcp_config().get("poll_interval_secs", 3.0))


def get_sdcp_internal_machine_name() -> str:
    """Bare model name, without the brand, for client picture matching.

    ChituManager keys its printer images on a normalised model name. In the
    discovery reply it prefixes BrandName, so sending the bare model here
    (e.g. "Mars 3" alongside brand "ELEGOO") matches without the brand being
    counted twice. Empty means the field is not sent at all.
    """
    return _of_the_model("model", "internal_machine_name") or ""


def get_sdcp_optional_devices() -> List[str]:
    """Optional hardware fitted to this machine, e.g. ``x_motor``.

    SDCP's device self-check has no value meaning "not fitted": 0 is
    "disconnected", which clients show as a fault. So hardware not listed
    here is left out of the report entirely rather than reported as 0.
    """
    configured = _sdcp_config().get("optional_devices")
    if not isinstance(configured, list):
        return []
    return [str(device).strip().lower() for device in configured]


def get_sdcp_history_enabled() -> bool:
    return bool(_sdcp_config().get("history_enabled", True))


DEFAULT_HISTORY_LIMIT = 50


def _valid_history_limit(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 1


def get_sdcp_history_limit() -> int:
    """Tasks kept in the history: a whole number from 1, else 50."""
    value = _sdcp_config().get("history_limit", DEFAULT_HISTORY_LIMIT)
    return value if _valid_history_limit(value) else DEFAULT_HISTORY_LIMIT


def get_sdcp_history_path() -> Optional[Path]:
    """Where print task history is kept, when a place is named for it.

    ``history_path`` under ``[sdcp]``. Left out, it is kept with what
    Meepearl keeps from one start to the next (see ``[state]``).
    """
    configured = _sdcp_config().get("history_path")
    if configured:
        return Path(str(configured))
    return None


def _follow_config() -> Dict[str, Any]:
    follow_config = _get_config().get("follow")
    return follow_config if isinstance(follow_config, dict) else {}


def get_follow_enabled() -> bool:
    """Whether prints are followed while no page or slicer looks at them."""
    return _switch(_follow_config().get("enabled", True))


# As often as an open page: the layers go by at that pace.
DEFAULT_FOLLOW_PRINTING_SECS = 5.0
DEFAULT_FOLLOW_IDLE_SECS = 15.0
# A reading serves whoever looks within two seconds and a half: looking more
# often than this would bring nothing.
MIN_FOLLOW_SECS = 3.0
# Any longer, and the last layers go by between two looks: how the print ended
# could not be told.
MAX_FOLLOW_PRINTING_SECS = 10.0
MAX_FOLLOW_IDLE_SECS = 60.0


def _valid_follow_secs(value: object, longest: float) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and MIN_FOLLOW_SECS <= value <= longest
    )


def get_follow_printing_secs() -> float:
    """Seconds between two looks at a print under way: 3 to 10, else 5."""
    value = _follow_config().get("printing_secs", DEFAULT_FOLLOW_PRINTING_SECS)
    if not _valid_follow_secs(value, MAX_FOLLOW_PRINTING_SECS):
        return DEFAULT_FOLLOW_PRINTING_SECS
    return float(value)


def get_follow_idle_secs() -> float:
    """Seconds between two looks at a printer at rest: 3 to 60, else 15."""
    value = _follow_config().get("idle_secs", DEFAULT_FOLLOW_IDLE_SECS)
    if not _valid_follow_secs(value, MAX_FOLLOW_IDLE_SECS):
        return DEFAULT_FOLLOW_IDLE_SECS
    return float(value)


def get_adhesion_check() -> bool:
    """Whether prints are paused in their supports to see that they hold.

    Said for all of them; the page can say otherwise for one print. Off
    unless the page or ``[adhesion_check] enabled`` switches it on.
    """
    if "adhesion_check" in overrides:
        return overrides["adhesion_check"] is True
    section = _get_config().get("adhesion_check")
    return isinstance(section, dict) and _switch(section.get("enabled", False))


LONGEST_STIR_MINUTES = 30


def _plate_config() -> Dict[str, Any]:
    section = _get_config().get("plate")
    return section if isinstance(section, dict) else {}


def _valid_stir_before_print(value: Any) -> bool:
    return type(value) is int and 0 <= value <= LONGEST_STIR_MINUTES


def get_stir_before_print() -> int:
    """For how many minutes the resin is stirred before a print started from the
    page, unless the page says otherwise for it. 0: it is not."""
    value = overrides.get("stir_before_print")
    if value is None:
        value = _plate_config().get("stir_before_print", 0)
    return value if _valid_stir_before_print(value) else 0


# A month.
LONGEST_STIR_AFTER_HOURS = 720


def _valid_stir_after_hours(value: Any) -> bool:
    return type(value) is int and 0 <= value <= LONGEST_STIR_AFTER_HOURS


def get_stir_after_hours() -> int:
    """After how many hours of rest the resin is stirred before a print, where
    it is. 0: before each one."""
    value = overrides.get("stir_after_hours")
    if value is None:
        value = _plate_config().get("stir_after_hours", 0)
    return value if _valid_stir_after_hours(value) else 0


LOWEST_STIR_MM = 0.5
HIGHEST_STIR_MM = 3.0


def _valid_stir_down_to(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and LOWEST_STIR_MM <= value <= HIGHEST_STIR_MM
    )


def get_stir_down_to_mm() -> float:
    """How near the film the plate goes to stir the resin: 0.5 mm to 3."""
    value = _plate_config().get("stir_down_to_mm", LOWEST_STIR_MM)
    return round(float(value), 1) if _valid_stir_down_to(value) else HIGHEST_STIR_MM


def _resin_price(key: str) -> Optional[float]:
    """A price in the ``[resin]`` section: a number above zero, else None."""
    resin_config = _get_config().get("resin")
    if not isinstance(resin_config, dict):
        return None
    price = resin_config.get(key)
    if isinstance(price, bool) or not isinstance(price, (int, float)):
        return None
    return float(price) if math.isfinite(price) and price > 0 else None


def get_resin_price_per_litre() -> Optional[float]:
    """What a litre of resin costs. None when no price is given."""
    return _resin_price("price_per_litre")


def get_resin_price_per_kg() -> Optional[float]:
    """What a kilogram of resin costs. None when no price is given."""
    return _resin_price("price_per_kg")


# Territories (the part after "_" in a locale such as fr_FR) and the ISO 4217
# currency used there: the euro zone, then a few common others. Enough to turn
# the place the Pi's locale names into the money its owner uses. An unknown
# place gives no currency rather than a wrong one.
_CURRENCY_BY_TERRITORY: Dict[str, str] = {
    **{
        territory: "EUR"
        for territory in (
            "AD AT BE BG CY DE EE ES FI FR GR HR IE "
            "IT LT LU LV MC MT NL PT SI SK SM VA"
        ).split()
    },
    "GB": "GBP",
    "US": "USD",
    "CH": "CHF",
    "CA": "CAD",
    "AU": "AUD",
    "JP": "JPY",
    "CN": "CNY",
    "SE": "SEK",
    "NO": "NOK",
    "DK": "DKK",
    "PL": "PLN",
    "CZ": "CZK",
}


def _locale_territory() -> Optional[str]:
    """The territory of the system locale, e.g. ``FR`` from ``fr_FR.UTF-8``.

    The environment is read first, then ``/etc/default/locale``, since a
    service may start with neither. In each, ``LC_ALL`` comes before
    ``LC_MONETARY`` and ``LANG``, as in the C library; but a locale that names
    no territory, such as ``C``, says nothing of the money and is passed over.
    """
    try:
        # Whatever its encoding: a byte that is not text is no reason to fail.
        text = Path("/etc/default/locale").read_text("utf-8", errors="replace")
    except OSError:
        text = ""
    file = dict(re.findall(r"^\s*(\w+)=[\"']?([^\s\"']*)", text, re.MULTILINE))
    for source in (os.environ, file):
        for name in ("LC_ALL", "LC_MONETARY", "LANG"):
            found = re.match(r"[a-z]{2,3}_([A-Z]{2})\b", source.get(name, ""))
            if found:
                return found.group(1)
    return None


def _configured_currency() -> Optional[str]:
    """The currency named under ``[resin]``, None when it is not a code."""
    resin_config = _get_config().get("resin")
    code = resin_config.get("currency") if isinstance(resin_config, dict) else None
    if isinstance(code, str) and re.fullmatch(r"[A-Za-z]{3}", code):
        return code.upper()
    return None


def get_resin_currency() -> Optional[str]:
    """The ISO 4217 currency for the resin cost, or None when unknown.

    An explicit ``[resin] currency`` wins; failing that, the currency follows
    the place the system locale names (``fr_FR`` -> ``EUR``). Nothing is
    guessed when neither says, so the cost is then shown as a bare number.
    """
    configured = _configured_currency()
    if configured is not None:
        return configured
    return _CURRENCY_BY_TERRITORY.get(_locale_territory() or "")
