"""The ways to a printer other than the serial line, a module for each.

None is loaded before it is chosen. Each has a class with what
``mariner.printer.ChiTuPrinter`` has, for ``printer_access`` to use either, and
``send`` where files are sent to the printer before they are printed.
"""

import errno
import importlib
import ipaddress
import logging
import socket
from typing import Any, Dict, FrozenSet, Optional, Set, Tuple

from mariner import config
from mariner.exceptions import CommandNotSent
from mariner.printer import has_control_character
from mariner.server import provenance

logger: logging.Logger = logging.getLogger(__name__)

SERIAL = "serial"
# Where each is written, and the class there.
_OVER_THE_NETWORK: Dict[str, Tuple[str, str]] = {
    "sdcp": ("mariner.server.links.sdcp", "SdcpPrinter"),
    "odyssey": ("mariner.server.links.odyssey", "OdysseyPrinter"),
    "prusa_sl1": ("mariner.server.links.prusa_sl1", "PrusaSl1Printer"),
    "sdcp_first": ("mariner.server.links.first_sdcp", "FirstSdcpPrinter"),
    "halot": ("mariner.server.links.halot", "HalotPrinter"),
    "anycubic": ("mariner.server.links.anycubic", "AnycubicPrinter"),
}
# Of the kinds of file Meepearl reads, those printed where it is not said here.
_CHITU: FrozenSet[str] = frozenset({".ctb", ".cbddlp", ".fdg", ".photon"})
# Those that are asked what they do, and told nothing.
WATCHED = ("sdcp_first", "halot", "anycubic")
_PRINTS: Dict[str, FrozenSet[str]] = {
    # Its ``.goo`` files are those of the networked printers of ELEGOO.
    "sdcp": _CHITU | {".goo"},
    "odyssey": frozenset({".sl1"}),
    "prusa_sl1": frozenset({".sl1", ".sl1s"}),
    **dict.fromkeys(WATCHED, frozenset()),
}
KINDS: Tuple[str, ...] = (SERIAL, *_OVER_THE_NETWORK)
# Those Meepearl sends its files to: they print from their own memory.
SENT_TO: FrozenSet[str] = frozenset(_OVER_THE_NETWORK) - frozenset(WATCHED)
# Those that may ask for a password.
WITH_PASSWORD = ("prusa_sl1", "halot")
_LONGEST_ADDRESS = 253
_LONGEST_PASSWORD = 128
# The kinds that are not known, once said.
_told: Set[str] = set()


class NotSent(Exception):
    """The file is not on the printer."""


class NotALink(ValueError):
    """What is given does not say how to reach a printer."""


def checked(given: object) -> Dict[str, str]:
    """*given*, the kind of link and the address, as it is kept."""
    if not isinstance(given, dict) or set(given) - {"password"} != {"kind", "address"}:
        raise NotALink("give the kind of link and the address")
    kind, address = given["kind"], given["address"]
    if kind not in KINDS:
        raise NotALink(f"the kind is one of {', '.join(KINDS)}")
    if not isinstance(address, str):
        raise NotALink("the address is text")
    address = address.strip()
    if kind == SERIAL:
        return {"kind": kind, "address": ""}
    if not address or len(address) > _LONGEST_ADDRESS:
        raise NotALink("give the address of the printer")
    if has_control_character(address) or any(sign in address for sign in "/@:? "):
        raise NotALink("the address is a name or an IP address, and nothing else")
    try:
        address.encode("idna")
    except UnicodeError:
        raise NotALink("this is not written as an address") from None
    kept = {"kind": kind, "address": address}
    password = given.get("password", "")
    # What is wrong with it is said without it.
    if not isinstance(password, str) or len(password) > _LONGEST_PASSWORD:
        raise NotALink("the password is too long, or is not text")
    if has_control_character(password):
        raise NotALink("the password is on one line")
    if password and kind in WITH_PASSWORD:
        kept["password"] = password
    return kept


def printed_extensions() -> FrozenSet[str]:
    """The ends of the names of the files that the printer prints."""
    return _PRINTS.get(config.get_printer_link()[0], _CHITU)


def only_watched() -> bool:
    """Whether the printer is given no command, nor any file."""
    return config.get_printer_link()[0] in WATCHED


def nobody_there(error: Optional[BaseException]) -> bool:
    """Whether *error* is what a printer that is switched off leads to, and not
    a network or a name that is out of order."""
    return isinstance(error, TimeoutError) or getattr(error, "errno", None) in (
        errno.ECONNREFUSED,
        errno.EHOSTUNREACH,
    )


def open_link(kind: str, address: str) -> Any:
    """The printer at *address*, spoken to as *kind* has it."""
    if kind not in _OVER_THE_NETWORK:
        if kind not in _told:
            _told.add(kind)
            logger.warning("Meepearl knows of no way to a printer called %.40r", kind)
        raise CommandNotSent("")
    module, name = _OVER_THE_NETWORK[kind]
    return getattr(importlib.import_module(module), name)(address)


class NotAPrinterAddress(ValueError):
    """An address that is not to be spoken to."""


def resolve(address: str) -> str:
    """The IP address behind *address*, on the local network alone.

    It is what is then connected to: asked again, a name could lead elsewhere.
    Raises NotAPrinterAddress, and OSError where nothing answers to the name.
    """
    try:
        found = socket.getaddrinfo(address, None, socket.AF_INET, socket.SOCK_STREAM)
    except UnicodeError:
        # As "printer..local": no name is written so.
        raise NotAPrinterAddress(address) from None
    ip = str(found[0][4][0])
    read = ipaddress.ip_address(ip)
    if read.is_loopback or read.is_unspecified or read.is_multicast:
        raise NotAPrinterAddress(address)
    if not provenance.is_local(ip) or _is_ours(ip):
        raise NotAPrinterAddress(address)
    return ip


def _is_ours(ip: str) -> bool:
    """Whether *ip* is this computer: Meepearl would be speaking to itself."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as asked:
        try:
            asked.bind((ip, 0))
        except OSError:
            return False
    return True
