"""Speaking to another device whose address the owner typed in.

Home Assistant and cameras are reached this way: directly, with no proxy, and
in the clear at home alone. ``http.client`` follows no redirection either, so
that nothing is sent to another address than the one that was given.
"""

import http.client
import ipaddress
import re
import socket
import ssl
import threading
from contextlib import contextmanager
from typing import Iterator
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
    host, port = parts.hostname or "", parts.port
    is_secured = parts.scheme == "https"
    if port is None:
        # Else ``http.client`` looks for one at the end of an IPv6 address.
        port = 443 if is_secured else 80
    if is_secured:
        return http.client.HTTPSConnection(
            host, port, timeout=timeout, context=ssl.create_default_context()
        )
    return http.client.HTTPConnection(host, port, timeout=timeout)


@contextmanager
def all_within(connection: http.client.HTTPConnection, secs: float) -> Iterator[None]:
    """Cut *connection*, once it is open, if what is done with it takes longer.
    Its own timeout is for each step: an answer that trickles in has no end.
    TimeoutError then, for what was read not to be taken for the whole."""
    # ``http.client`` lets go of it while the answer is still read.
    opened: socket.socket = connection.sock
    was_cut: threading.Event = threading.Event()

    def cut() -> None:
        was_cut.set()
        try:
            opened.shutdown(socket.SHUT_RDWR)
        except OSError:
            # It is over already.
            pass

    timer = threading.Timer(secs, cut)
    timer.daemon = True
    timer.start()
    try:
        yield
    finally:
        timer.cancel()
    if was_cut.is_set():
        raise TimeoutError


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
