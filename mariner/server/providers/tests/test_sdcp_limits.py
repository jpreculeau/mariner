"""What one device, gone wrong or ill-meaning, can take of the SDCP port."""

import asyncio
from typing import Any, Dict, List, Tuple, cast
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock, patch

from pyexpect import expect

from mariner.server import unreadable
from mariner.server.providers.sdcp import constants, service as sdcp
from mariner.server.providers.sdcp.service import SDCPService
from mariner.tests.logs import expect_warnings


class _DeafWebSocket:
    """A client that no longer reads: sending to it never ends."""

    closed: bool = False

    async def send_str(self, text: str) -> None:
        await asyncio.sleep(3600)


class _Listener:
    closed: bool = False

    def __init__(self) -> None:
        self.sent: List[str] = []

    async def send_str(self, text: str) -> None:
        self.sent.append(text)


def _service() -> Any:
    # __init__ reads the configuration and may open a history: not needed.
    service: Any = SDCPService.__new__(SDCPService)
    service._clients = set()
    service._addresses = {}
    service._transports = {}
    service._name_override = None
    return service


class ConnectionsTest(IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        expect_warnings(self, "mariner.server.providers.sdcp.service")
        self.opened: List[asyncio.StreamWriter] = []

    async def _served(self, **limits: Any) -> int:
        for name, value in limits.items():
            patcher = patch.object(sdcp, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        runner = await _service()._start_http(0)
        self.addAsyncCleanup(runner.cleanup)
        return int(runner.addresses[0][1])

    async def _open(self, port: int) -> Tuple[Any, Any]:
        reader, writer = await asyncio.open_connection("127.0.0.1", port)
        self.addCleanup(writer.close)
        return reader, writer

    async def _is_closed(self, reader: Any) -> bool:
        try:
            return bool(await asyncio.wait_for(reader.read(1), 5) == b"")
        except ConnectionResetError:
            return True

    async def test_past_so_many_a_connection_is_turned_away(self) -> None:
        port = await self._served(CONNECTION_LIMIT=2)
        await self._open(port)
        _, second = await self._open(port)
        # Let the server see them.
        await asyncio.sleep(0.05)
        third, _ = await self._open(port)
        expect(await self._is_closed(third)).to_equal(True)
        # One gone leaves its place.
        second.close()
        await asyncio.sleep(0.05)
        reader, writer = await self._open(port)
        writer.write(b"GET /nothing HTTP/1.1\r\nHost: 127.0.0.1\r\n\r\n")
        expect((await reader.readline())[:12]).to_equal(b"HTTP/1.1 404")

    async def test_one_device_holds_a_part_of_them_alone(self) -> None:
        port = await self._served(CONNECTIONS_PER_CLIENT=2)
        for _ in range(2):
            await self._open(port)
        refused, _ = await self._open(port)
        expect(await self._is_closed(refused)).to_equal(True)
        # Another finds room.
        reader, writer = await asyncio.open_connection(
            "127.0.0.1", port, local_addr=("127.0.0.2", 0)
        )
        self.addCleanup(writer.close)
        writer.write(b"GET /nothing HTTP/1.1\r\nHost: 127.0.0.1\r\n\r\n")
        expect((await reader.readline())[:12]).to_equal(b"HTTP/1.1 404")

    async def test_what_cannot_be_read_is_not_quoted_in_the_log(self) -> None:
        unreadable.said.clear()
        self.addCleanup(unreadable.said.clear)
        port = await self._served()
        with self.assertLogs("aiohttp.server") as logs:
            for header in ("X-Api-Key: SECRET\x0b", "X-Api-Key : SECRET") * 2:
                reader, writer = await self._open(port)
                writer.write(f"GET / HTTP/1.1\r\nHost: a\r\n{header}\r\n\r\n".encode())
                await reader.read()
        expect(len(logs.records)).to_equal(1)
        expect("SECRET" in "\n".join(logs.output)).to_equal(False)

    async def test_a_crowd_that_comes_at_once_gets_no_more(self) -> None:
        # All are accepted before any is looked at.
        port = await self._served(CONNECTION_LIMIT=5)
        opened = await asyncio.gather(*(self._open(port) for _ in range(40)))

        async def is_kept(reader: Any) -> bool:
            try:
                await asyncio.wait_for(reader.read(1), 0.5)
            except asyncio.TimeoutError:
                return True
            except ConnectionResetError:
                pass
            return False

        kept = await asyncio.gather(*(is_kept(reader) for reader, _ in opened))
        expect(kept.count(True)).to_equal(5)

    async def test_one_that_asks_for_nothing_is_closed(self) -> None:
        port = await self._served(IDLE_CONNECTION_SECS=0.2)
        reader, _ = await self._open(port)
        expect(await self._is_closed(reader)).to_equal(True)


class SendingTest(IsolatedAsyncioTestCase):
    async def test_a_client_that_reads_nothing_is_cut_off_and_the_others_told(
        self,
    ) -> None:
        expect_warnings(self, "mariner.server.providers.sdcp.service")
        service = _service()
        deaf, listener, transport = _DeafWebSocket(), _Listener(), Mock()
        service._clients = {deaf, listener}
        service._addresses[deaf] = "192.168.1.20"
        service._transports[deaf] = transport
        with patch.object(sdcp, "SEND_SECS", 0.05):
            await service._broadcast({"a": 1})
        expect(listener.sent).to_equal(['{"a": 1}'])
        expect(service._clients).to_equal({listener})
        transport.abort.assert_called_once_with()


class DeafClientTest(IsolatedAsyncioTestCase):
    """One that stops reading, over a real connection."""

    async def _deaf(self) -> Tuple[Any, Any, asyncio.StreamWriter]:
        expect_warnings(self, "mariner.server.providers.sdcp.service")
        service = _service()
        # What the printer would be asked for.
        service._push_attributes = service._push_status = AsyncMock()
        runner = await service._start_http(0)
        self.addAsyncCleanup(runner.cleanup)
        _, writer = await asyncio.open_connection(
            "127.0.0.1", int(runner.addresses[0][1]), limit=1024
        )
        self.addCleanup(writer.close)
        writer.write(
            b"GET /websocket HTTP/1.1\r\nHost: 127.0.0.1\r\n"
            b"Connection: Upgrade\r\nUpgrade: websocket\r\n"
            b"Sec-WebSocket-Version: 13\r\n"
            b"Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\n\r\n"
        )
        for _ in range(100):
            if service._clients:
                break
            await asyncio.sleep(0.02)
        (ws,) = service._clients
        return service, ws, writer

    async def test_the_others_who_send_to_it_are_not_ended_with_it(self) -> None:
        # aiohttp has them all wait on one thing: ended by the first that
        # gives up, the status would be told to nobody any more.
        service, ws, _ = await self._deaf()
        with patch.object(sdcp, "SEND_SECS", 0.3):
            first = asyncio.ensure_future(service._send_text(ws, "x" * 20_000_000))
            await asyncio.sleep(0.1)
            second = asyncio.ensure_future(service._send_text(ws, "y" * 500_000))
            done = await asyncio.wait_for(
                asyncio.gather(first, second, return_exceptions=True), 5
            )
        expect(done).to_equal([None, None])
        expect(service._clients).to_equal(set())

    async def test_one_that_goes_while_it_is_sent_something_is_let_go(self) -> None:
        service, ws, writer = await self._deaf()
        sending = asyncio.ensure_future(service._send_text(ws, "x" * 20_000_000))
        await asyncio.sleep(0.1)
        writer.transport.abort()
        await asyncio.wait_for(sending, 5)
        expect(service._clients).to_equal(set())


class NameTest(IsolatedAsyncioTestCase):
    async def _name(self, name: str) -> Tuple[Any, Dict[str, Any]]:
        service = _service()
        service._reply = AsyncMock()
        await service._dispatch(
            cast(Any, _Listener()), int(constants.Cmd.CHANGE_NAME), {"Name": name}, "1"
        )
        return service._name_override, service._reply.call_args.args[2]

    async def test_a_name_too_long_or_that_is_not_text_is_refused(self) -> None:
        # It goes in the one datagram that answers a slicer looking for
        # printers: too long, none is sent any more.
        expect_warnings(self, "mariner.server.providers.sdcp.service")
        expect(await self._name("S" * 64)).to_equal(("S" * 64, {"Ack": 0}))
        for name in ("S" * 65, "a\nb", "a\x1b[31m"):
            expect(await self._name(name)).to_equal((None, {"Ack": 1}))
