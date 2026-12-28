"""Speaking to another device whose address the owner typed in.

Home Assistant and cameras are reached this way: directly, with no proxy, and
in the clear at home alone. ``http.client`` follows no redirection either, so
that nothing is sent to another address than the one that was given.
"""

import http.client
import ipaddress
import re
import ssl
from urllib.parse import SplitResult

from mariner.server import provenance

_HOST: re.Pattern[str] = re.compile(r"[a-z0-9]([a-z0-9._-]*[a-z0-9])?")


class Problem(Exception):
    """Why the other device did not do what it was asked.

    *again*: nothing can have been done, so that asking again does it once.
    """

    def __init__(self, code: str, again: bool = False) -> None:
        super().__init__(code)
        self.code = code
        self.again = again


def host_of(parts: SplitResult) -> str:
    """The host of an address, as it is written in one. ValueError if it has
    none that can be used."""
    host = parts.hostname or ""
    if ":" in host:
        return f"[{ipaddress.IPv6Address(host)}]"
    if not _HOST.fullmatch(host):
        raise ValueError("no such host")
    return host


def is_near(address: str) -> bool:
    """Whether what is sent there in the clear stays at home."""
    try:
        if ipaddress.ip_address(address.split("%", 1)[0]).is_loopback:
            return True
    except ValueError:
        return False
    return provenance.is_local(address)


def connection_to(parts: SplitResult, timeout: float) -> http.client.HTTPConnection:
    """A connection to be opened by ``connect``. *timeout* is for each step."""
    host = parts.hostname or ""
    if parts.scheme == "https":
        return http.client.HTTPSConnection(
            host, parts.port, timeout=timeout, context=ssl.create_default_context()
        )
    return http.client.HTTPConnection(host, parts.port, timeout=timeout)


def connect(connection: http.client.HTTPConnection) -> None:
    """Open *connection*, or say with a Problem why nothing is sent on it."""
    try:
        connection.connect()
    except ssl.SSLCertVerificationError:
        raise Problem("certificate") from None
    except (OSError, UnicodeError):
        raise Problem("unreachable", again=True) from None
    secured = isinstance(connection, http.client.HTTPSConnection)
    if not secured and not is_near(connection.sock.getpeername()[0]):
        # Looked at on the connection that is used: a name could lead
        # somewhere else the next time it is asked for.
        raise Problem("not_secured")
