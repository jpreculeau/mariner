"""Who gets in at the port of the applications, before a word is exchanged.

Only the local network, and so many connections at once: each is a file held
open, of which the whole of Meepearl has only so many. One that has yet to end
its greeting over TLS is counted with the others.
"""

import asyncio
import logging
import ssl
from typing import Any, List, Optional, Set, Tuple, cast

from aiohttp import web

from mariner.server import provenance, refusals

logger: logging.Logger = logging.getLogger(__name__)

CONNECTION_LIMIT = 32
CONNECTIONS_PER_CLIENT = 10
GREETING_SECS: float = 10.0

_turned_away: refusals.Sparingly = refusals.Sparingly()


def _from(transport: Any) -> str:
    """The address at the other end of *transport*."""
    peer = transport.get_extra_info("peername") if transport is not None else None
    return str(peer[0]) if peer else ""


class _Greeting(asyncio.Protocol):
    """Holds what a client sends right behind its greeting."""

    def __init__(self) -> None:
        self.held = b""
        self.is_over = False

    def data_received(self, data: bytes) -> None:
        self.held += data

    def connection_lost(self, exc: Optional[Exception]) -> None:
        self.is_over = True


class Door:
    def __init__(self, server: web.Server, secured: Optional[ssl.SSLContext]) -> None:
        self._server = server
        self._secured = secured
        # What is yet to be handed over to the server.
        self._greeted: Set[asyncio.Transport] = set()
        self._tasks: Set["asyncio.Task[None]"] = set()
        self._listening: Optional[asyncio.AbstractServer] = None

    async def open(self, host: str, port: int) -> Tuple[str, int]:
        """Listen; where, for a port left to the system."""
        # "*" is how the web server is told of every address.
        at = None if host in ("", "*") else host
        self._listening = await asyncio.get_running_loop().create_server(
            lambda: _Admission(self), at, port
        )
        found = self._listening.sockets[0].getsockname()
        return str(found[0]), int(found[1])

    def close(self) -> None:
        if self._listening is not None:
            self._listening.close()
        for transport in list(self._greeted):
            transport.abort()

    def let_in(self, transport: asyncio.Transport) -> None:
        address = _from(transport)
        if not provenance.is_local(address):
            self._turn_away(transport, address, "it is not of the local network")
            return
        there: List[Any] = [one.transport for one in self._server.connections]
        held = [_from(one) for one in [*there, *self._greeted]]
        if (
            len(held) >= CONNECTION_LIMIT
            or held.count(address) >= CONNECTIONS_PER_CLIENT
        ):
            self._turn_away(transport, address, "there are too many")
            return
        secured = self._secured
        if secured is None:
            self._hand_over(transport, b"")
            return
        transport.pause_reading()
        self._greeted.add(transport)
        task = asyncio.ensure_future(self._greet(transport, secured))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    def _turn_away(self, transport: asyncio.Transport, address: str, why: str) -> None:
        unwritten = _turned_away.unwritten(why)
        if unwritten is not None:
            logger.warning(
                "Applications: a connection from %s was turned away: %s (%d more "
                "since this was last said)",
                address,
                why,
                unwritten,
            )
        transport.abort()

    async def _greet(
        self, transport: asyncio.Transport, secured: ssl.SSLContext
    ) -> None:
        greeting = _Greeting()
        try:
            through = await asyncio.get_running_loop().start_tls(
                transport,
                greeting,
                secured,
                server_side=True,
                ssl_handshake_timeout=GREETING_SECS,
                ssl_shutdown_timeout=GREETING_SECS,
            )
        except (OSError, asyncio.TimeoutError) as error:
            # Something else than TLS, or who does not take the certificate.
            logger.debug("Applications: TLS with %s failed: %s", transport, error)
            transport.abort()
            return
        finally:
            self._greeted.discard(transport)
        if through is not None and not greeting.is_over:
            self._hand_over(through, greeting.held)

    def _hand_over(self, transport: asyncio.Transport, held: bytes) -> None:
        handler = self._server()
        transport.set_protocol(handler)
        handler.connection_made(transport)
        if held:
            handler.data_received(held)


class _Admission(asyncio.Protocol):
    def __init__(self, door: Door) -> None:
        self._door = door

    def connection_made(self, transport: asyncio.BaseTransport) -> None:
        self._door.let_in(cast(asyncio.Transport, transport))
