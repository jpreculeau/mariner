import asyncio
import io
import json
import socket
import threading
import time
from types import ModuleType
from typing import Any, Callable, List, Optional
from unittest import TestCase
from unittest.mock import patch

from aiohttp import web
from pyexpect import expect

from mariner import config
from mariner.exceptions import CommandNotSent, UnexpectedPrinterResponse
from mariner.printer import PrinterState, PrintStatus
from mariner.server import links, printer_access
from mariner.server.app import app
from mariner.server.links import NotSent, anycubic, first_sdcp, halot
from mariner.server.links.watched import as_name

IDLE: PrinterState = PrinterState.IDLE
BUSY: PrinterState = PrinterState.PRINTING


def _told(status: PrintStatus) -> Any:
    return status.state, status.counters_seen, status.layer, status.layer_count


class _Watched(TestCase):
    module: Optional[ModuleType] = None

    def setUp(self) -> None:
        self.enterContext(
            patch.object(self.module, "resolve", return_value="127.0.0.1")
        )

    def _is_none(self, printer: Any) -> None:
        with self.assertRaises(UnexpectedPrinterResponse):
            printer.get_print_status()


class FirstSdcpTest(_Watched):
    module: Optional[ModuleType] = first_sdcp

    def setUp(self) -> None:
        super().setUp()
        self.enterContext(patch.object(first_sdcp, "ANSWER_SECS", 0.2))
        self.said: List[bytes] = []
        self.asked: List[bytes] = []
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.socket.bind(("127.0.0.1", 0))
        self.addCleanup(self.socket.close)
        self.printer = first_sdcp.FirstSdcpPrinter(
            "p.lan", self.socket.getsockname()[1]
        )

    def _say(self, *said: bytes) -> None:
        """Answer each request with one of *said*, b"" being no answer."""

        def serve() -> None:
            self.socket.settimeout(2)
            for each in said:
                try:
                    asked, whom = self.socket.recvfrom(100)
                except OSError:
                    return
                self.asked.append(asked)
                if each:
                    self.socket.sendto(each, whom)

        serving = threading.Thread(target=serve, daemon=True)
        serving.start()
        self.addCleanup(serving.join)

    def _status(self, busy: object, doing: object, **about: object) -> Any:
        info = {"Status": doing, "CurrentLayer": 3, "TotalLayer": 9, **about}
        info.setdefault("Filename", "bust.goo")
        status = {"CurrentStatus": busy, "PrintInfo": info}
        self._say(json.dumps({"Data": {"Status": status}}).encode())
        return _told(self.printer.get_print_status())

    def test_what_it_does(self) -> None:
        expect(self._status(0, 0)).to_equal((IDLE, True, None, None))
        expect(self._status(0, 16)).to_equal((IDLE, True, None, None))
        # At the screen that says it is over, or at something unknown.
        for busy, doing in ((1, 16), (1, 0), (2, 0), (0, 7)):
            expect(self._status(busy, doing)).to_equal((IDLE, False, None, None))
        for doing in (2, 3, 4):
            expect(self._status(1, doing)).to_equal((BUSY, True, 3, 9))
        expect(self.printer.get_selected_file()).to_equal("bust.goo")
        expect(self._status(1, 2, CurrentLayer=12)).to_equal((BUSY, True, None, None))
        expect(set(self.asked)).to_equal({b"M99999"})

    def test_what_is_not_clear_is_no_answer(self) -> None:
        for said in (b"[", b"[]", b"{}", b"[" * 9000, b'{"Data": {"Status": 3}}'):
            self._say(said)
            self._is_none(self.printer)
        for busy, doing in (([0], 0), (True, 0), (0, None)):
            with self.assertRaises(UnexpectedPrinterResponse):
                self._status(busy, doing)

    def test_asked_again_once(self) -> None:
        good = {"Data": {"Status": {"CurrentStatus": 0, "PrintInfo": {"Status": 0}}}}
        self._say(b"", json.dumps(good).encode())
        expect(self.printer.get_print_status().state).to_equal(IDLE)
        self._say(b"", b"")
        status = self.printer.get_print_status()
        expect((status.state, status.silent)).to_equal((PrinterState.CLOSED, True))

    def test_its_version(self) -> None:
        self._say(b'{"Data": {"Attributes": {"FirmwareVersion": "V1.4.2"}}}', b"{}")
        expect(self.printer.get_firmware_version()).to_equal("V1.4.2")
        with self.assertRaises(UnexpectedPrinterResponse):
            self.printer.get_firmware_version()


class AnycubicTest(_Watched):
    module: Optional[ModuleType] = anycubic
    asked: bytes

    def setUp(self) -> None:
        super().setUp()
        self.enterContext(patch.object(anycubic, "ANSWER_SECS", 0.4))
        self.server = socket.create_server(("127.0.0.1", 0))
        self.addCleanup(self.server.close)
        self.asked = b""
        self.printer = anycubic.AnycubicPrinter("p.lan", self.server.getsockname()[1])

    def _say(self, *pieces: bytes, then: Callable[[], object] = lambda: None) -> None:
        def serve() -> None:
            whom, _ = self.server.accept()
            with whom:
                self.asked = whom.recv(100)
                try:
                    for piece in pieces:
                        whom.sendall(piece)
                    then()
                except OSError:
                    pass

        serving = threading.Thread(target=serve, daemon=True)
        serving.start()
        self.addCleanup(serving.join, 3)

    def test_what_it_does(self) -> None:
        for said, state in (
            (b"getstatus,stop\r\n,end", IDLE),
            (b"getstatus,finish,end", IDLE),
            (b"getstatus,print,bust.pwmx/1.pwmx,2338,88,2062,9,8,end", BUSY),
            (b"getstatus,pause,a/b/2.pwmx,2338,88,2062,9,end", PrinterState.PAUSED),
        ):
            self._say(said[:9], said[9:])
            expect(_told(self.printer.get_print_status())).to_equal(
                (state, True, *((None, None) if state == IDLE else (2062, 2338)))
            )
            expect(self.asked).to_equal(b"getstatus,")
            name = {b"p": "bust.pwmx"}.get(said[10:11], "")
            if state == PrinterState.PAUSED:
                name = "b"
            expect(self.printer.get_selected_file()).to_equal(name)

    def test_what_is_not_clear_is_no_answer(self) -> None:
        wait = threading.Event()
        self.addCleanup(wait.set)
        for said in (
            b"",
            b"getstatus,stop",
            b"getstatus,ERROR1,end",
            b"getstatus,end",
            b"other,stop,end",
            b"x" * 9000,
        ):
            self._say(said)
            self._is_none(self.printer)
        self._say(b"getstatus,", then=lambda: wait.wait(2))
        self._is_none(self.printer)

    def test_layers_that_do_not_agree_are_none(self) -> None:
        for numbers in (b"900,12,5", b"0,0,0", b"9,100,10", b"a,b,c", b"", b"9,x"):
            self._say(b"getstatus,print,b.pwmx/1.pwmx," + numbers + b",end")
            expect(_told(self.printer.get_print_status())).to_equal(
                (BUSY, True, None, None)
            )

    def test_it_does_not_last_for_ever(self) -> None:
        def slowly() -> None:
            whom, _ = self.server.accept()
            with whom:
                try:
                    for _ in range(100):
                        whom.sendall(b"x")
                        time.sleep(0.03)
                except OSError:
                    pass

        serving = threading.Thread(target=slowly, daemon=True)
        serving.start()
        began = time.monotonic()
        self._is_none(self.printer)
        expect(time.monotonic() - began < 1.5).to_equal(True)
        serving.join(5)

    def test_too_long_an_answer_is_none(self) -> None:
        self._say(b"getstatus,stop," + b"x" * 9000 + b",end")
        self._is_none(self.printer)

    def test_nobody_there(self) -> None:
        self.server.close()
        status = self.printer.get_print_status()
        expect((status.state, status.silent)).to_equal((PrinterState.CLOSED, True))


class HalotTest(_Watched):
    module: Optional[ModuleType] = halot
    runner: web.AppRunner
    port: int

    def setUp(self) -> None:
        super().setUp()
        self.enterContext(patch.object(halot, "ANSWER_SECS", 0.4))
        self.said: List[str] = []
        self.asked: List[Any] = []
        self.elsewhere = False
        self.went: List[str] = []
        loop: asyncio.AbstractEventLoop = asyncio.new_event_loop()
        ready: threading.Event = threading.Event()

        made: web.Application = web.Application()
        self.runner = web.AppRunner(made, shutdown_timeout=0.1)
        self.port = 0

        async def talk(request: web.Request) -> web.StreamResponse:
            if self.elsewhere:
                self.went.append(request.path)
                raise web.HTTPFound("/other")
            ws = web.WebSocketResponse()
            await ws.prepare(request)
            self.asked.append(await ws.receive_json())
            for each in self.said:
                await ws.send_str(each)
            await ws.receive()
            return ws

        async def begin() -> None:
            made.router.add_get("/{any:.*}", talk)
            await self.runner.setup()
            site = web.TCPSite(self.runner, "127.0.0.1", 0)
            await site.start()
            self.port = self.runner.addresses[0][1]

        def run() -> None:
            loop.run_until_complete(begin())
            # Only once it runs for good: stopped before, it would never be.
            loop.call_soon(ready.set)
            loop.run_forever()
            loop.run_until_complete(self.runner.cleanup())
            loop.close()

        serving: threading.Thread = threading.Thread(target=run, daemon=True)
        serving.start()
        ready.wait(5)

        def stop() -> None:
            loop.call_soon_threadsafe(loop.stop)
            serving.join()

        self.addCleanup(stop)
        with patch("mariner.config.get_printer_link_password", return_value="groot"):
            self.printer = halot.HalotPrinter("p.lan", self.port)

    def _status(self, doing: object, **more: object) -> Any:
        told = {
            "cmd": "GET_PRINT_STATUS",
            "printStatus": doing,
            "filename": "Frog.cxdlp",
            "curSliceLayer": "3",
            "sliceLayerCount": "67",
            **more,
        }
        # It may tell something else first.
        self.said = ['{"cmd": "CHECK_DATA"}', json.dumps(told)]
        return _told(self.printer.get_print_status())

    def test_what_it_does(self) -> None:
        for doing in ("PRINT_GENERAL", "PRINT_COMPLETE"):
            expect(self._status(doing)).to_equal((IDLE, True, None, None))
        expect(self._status("PRINT_OTHER")).to_equal((IDLE, False, None, None))
        expect(self.printer.get_selected_file()).to_equal("")
        for doing in ("PRINT_PROCESSING", "PRINT_STOPING"):
            expect(self._status(doing)).to_equal((BUSY, True, 3, 67))
        # Its word for a pause.
        paused = PrinterState.PAUSED
        expect(self._status("PRINT_STOP")).to_equal((paused, True, 3, 67))
        expect(self.printer.get_selected_file()).to_equal("Frog.cxdlp")
        for layer in ("", "x", "68", "²", "9" * 5000, 3):
            expect(self._status("PRINT_PROCESSING", curSliceLayer=layer)).to_equal(
                (BUSY, True, None, None)
            )
        expect(self.asked[0]).to_equal(
            {"cmd": "GET_PRINT_STATUS", "token": "kz4M32rFVvI="}
        )

    def test_what_is_not_clear_is_no_answer(self) -> None:
        for doing in ("", None, 3):
            with self.assertRaises(UnexpectedPrinterResponse):
                self._status(doing)
        for said in ([], ["["], ["[" * 50_000], ["[]"] * 30, [" " * 70_000]):
            self.said = said
            self._is_none(self.printer)

    def test_too_long_or_too_late_an_answer_is_none(self) -> None:
        told = {"cmd": "GET_PRINT_STATUS", "printStatus": "PRINT_GENERAL"}
        self.said = [json.dumps({**told, "more": "x" * 70_000})]
        self._is_none(self.printer)
        self.said = []
        began = time.monotonic()
        self._is_none(self.printer)
        expect(time.monotonic() - began < 2).to_equal(True)

    def test_sent_elsewhere_it_does_not_go(self) -> None:
        self.elsewhere = True
        status = self.printer.get_print_status()
        expect((status.state, status.silent)).to_equal((PrinterState.CLOSED, False))
        expect(self.went).to_equal(["/"])

    def test_nobody_there(self) -> None:
        with socket.create_server(("127.0.0.1", 0)) as free:
            port = free.getsockname()[1]
        status = halot.HalotPrinter("p.lan", port).get_print_status()
        expect((status.state, status.silent)).to_equal((PrinterState.CLOSED, True))


class OnlyWatchedTest(TestCase):
    def setUp(self) -> None:
        for replaced in (
            patch("mariner.server.auth.let_in", return_value=True),
            patch.dict(app.config, WTF_CSRF_ENABLED=False),
        ):
            self.enterContext(replaced)
        self.client = app.test_client()

    def _reached_by(self, kind: str) -> Any:
        link = {"kind": kind, "address": "p.lan"}
        return patch.dict(config.overrides, {"printer_link": link})

    def test_they_are_told_nothing(self) -> None:
        for kind in links.WATCHED:
            with self._reached_by(kind), self.subTest(kind), patch.object(
                printer_access, "printer_session", side_effect=AssertionError
            ):
                expect(links.printed_extensions()).to_equal(frozenset())
                printer = links.open_link(kind, "p.lan")
                for command in (
                    lambda: printer.start_printing("a.ctb"),
                    printer.pause_printing,
                    printer.resume_printing,
                    printer.stop_printing,
                    printer.reboot,
                ):
                    with self.assertRaises(CommandNotSent):
                        command()
                with self.assertRaises(NotSent):
                    printer.send(None, lambda *_: True)
                for command in ("start_print?filename=a.ctb", "cancel_print", "reboot"):
                    answer = self.client.post(f"/api/printer/command/{command}")
                    expect(answer.status_code).to_equal(409)
                    expect(answer.get_json()["code"]).to_equal("only_watched")
                sent = {"file": (io.BytesIO(b"x"), "a.ctb")}
                answer = self.client.post("/api/upload_file", data=sent)
                expect(answer.get_json()["code"]).to_equal("only_watched")

    def test_the_page_is_told(self) -> None:
        for kind, watched in (("serial", None), ("odyssey", None), ("halot", True)):
            with self._reached_by(kind), patch(
                "mariner.server.api.shared_status",
                return_value=(PrintStatus(state=IDLE), ""),
            ):
                told = self.client.get("/api/print_status").get_json()
            expect(told.get("only_watched")).to_equal(watched)

    def test_names(self) -> None:
        expect(as_name("/usb/a b.ctb")).to_equal("a b.ctb")
        expect(as_name("C:\\files\\a.ctb")).to_equal("a.ctb")
        for wrong in (None, 3, "a\nb", "a" * 256):
            expect(as_name(wrong)).to_equal("")
