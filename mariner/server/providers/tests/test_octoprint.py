"""The applications made for OctoPrint, over real connections: each test speaks
to the port as they do, and to Meepearl's page as somebody signed in does."""

import asyncio
import json
import os
import logging
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time
from asyncio import sslproto
from pathlib import Path
from typing import Any, Dict, List, Optional
from unittest import IsolatedAsyncioTestCase, TestCase, skipUnless
from unittest.mock import Mock, patch

import aiohttp
from aiohttp import web
from pyexpect import expect

from mariner import config
from mariner.exceptions import UnexpectedPrinterResponse
from mariner.printer import ChiTuPrinter, PrinterState, PrintStatus
from mariner.server import (
    app_keys,
    auth,
    cameras,
    home_assistant,
    how_it_goes,
    journal,
    mqtt,
    printer_access,
    provenance,
    refusals,
    robots,
    state,
    unreadable,
)
from mariner.server.api import reset_progress_tracking
from mariner.server.app import app
from mariner.server.providers import octoprint
from mariner.server.providers.octoprint import answers, door, service
from mariner.server.providers.sdcp.history import forget_recorder
from mariner.server.tests.camera import PICTURE
from mariner.server.tests.test_tls import _certificate
from mariner.tests.logs import expect_warnings, messages

STAIRS: Path = Path(__file__).parents[3] / "file_formats" / "tests" / "stairs.ctb"
SOCKET = "/sockjs/websocket"


def _free_port() -> int:
    with socket.socket() as looking:
        looking.bind(("127.0.0.1", 0))
        return int(looking.getsockname()[1])


class _Served(IsolatedAsyncioTestCase):
    """Meepearl with a password, a printer at rest and a file."""

    def setUp(self) -> None:
        self.warned = expect_warnings(
            self,
            "mariner.server.apps",
            "mariner.server.backup",
            "mariner.server.refusals",
            "mariner.server.providers.octoprint.service",
            "mariner.server.providers.octoprint.door",
        )
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.files: Path = self.root / "files"
        (self.files / "Rings").mkdir(parents=True)
        shutil.copy(STAIRS, self.files / "stairs.ctb")
        shutil.copy(STAIRS, self.files / "Rings" / "ring.ctb")
        self.printer = Mock(spec=ChiTuPrinter)
        self.printer.__enter__ = Mock(return_value=self.printer)
        self.printer.__exit__ = Mock(return_value=None)
        self.printer.get_selected_file.return_value = "stairs.ctb"
        self.port = _free_port()
        self.temperature: Mock = Mock(return_value=None)
        for replaced in (
            patch("mariner.config._get_config", return_value={}),
            patch.object(config, "overrides", {}),
            patch(
                "mariner.config.get_state_directory", return_value=str(self.root / "s")
            ),
            patch("mariner.config.get_files_directory", return_value=self.files),
            patch("mariner.config.get_octoprint_port", return_value=self.port),
            patch("mariner.config.get_http_host", return_value="127.0.0.1"),
            patch(
                "mariner.server.printer_access.ChiTuPrinter",
                return_value=self.printer,
            ),
            patch("mariner.server.home_assistant.temperature", self.temperature),
            # Its own: a print left open there would be seen by other tests.
            patch(
                "mariner.server.providers.sdcp.history.default_path",
                return_value=self.root / "history.json",
            ),
            patch("mariner.server.auth.let_in", return_value=True),
            patch.object(service, "EVERY_SECS", 0.05),
            patch.object(service, "_LOOK_SERVES_SECS", 0.0),
            patch.object(service, "_SILENCE_SERVES_SECS", 0.0),
            patch.object(printer_access, "_SHARED_STATUS_SECS", 0.0),
            patch.dict(app.config, WTF_CSRF_ENABLED=False),
        ):
            self.enterContext(replaced)
        for forget in (
            state.forget,
            app_keys.forget,
            journal.forget,
            cameras.forget,
            home_assistant.forget,
            how_it_goes.forget,
            mqtt.forget,
            robots.forget,
            printer_access.forget_everything,
            reset_progress_tracking,
            forget_recorder,
            refusals.said.clear,
            door._turned_away.clear,
            unreadable.said.clear,
        ):
            forget()
            self.addCleanup(forget)
        self.addCleanup(octoprint.stop)
        auth.set_password("a long enough password")
        self._at_rest()
        self.page = app.test_client()
        self.base = f"http://127.0.0.1:{self.port}"

    async def asyncSetUp(self) -> None:
        self.http: Any = aiohttp.ClientSession()
        self.addAsyncCleanup(self.http.close)

    def _at_rest(self) -> None:
        self.printer.get_print_status.return_value = PrintStatus(
            state=PrinterState.IDLE, counters_seen=True
        )

    def _prints(self, printing: PrinterState = PrinterState.PRINTING) -> None:
        self.printer.get_print_status.return_value = PrintStatus(
            state=printing,
            current_byte=100_000,
            total_bytes=STAIRS.stat().st_size,
            layer=101,
            counters_seen=True,
        )

    def _silent(self) -> None:
        self.printer.get_print_status.return_value = PrintStatus(
            state=PrinterState.CLOSED, silent=True
        )

    def _on(self) -> Dict[str, Any]:
        answer = self.page.post("/api/apps", json={"enabled": True})
        expect(answer.status_code).to_equal(200)
        shown: Dict[str, Any] = answer.get_json()
        expect((shown["running"], shown["problem"])).to_equal((True, None))
        return shown

    def _key(self) -> str:
        answer = self.page.post("/api/apps/keys", json={"name": "OctoPod"})
        expect(answer.status_code).to_equal(200)
        return str(answer.get_json()["key"])

    async def _ask(
        self, path: str, key: Optional[str] = None, method: str = "GET", **more: Any
    ) -> Any:
        headers = {**({"X-Api-Key": key} if key else {}), **more.pop("headers", {})}
        url = path if path.startswith("http") else self.base + path
        async with self.http.request(method, url, headers=headers, **more) as answer:
            text = await answer.read()
            try:
                return answer.status, json.loads(text)
            except ValueError:
                return answer.status, text

    async def _command(self, key: str, **given: Any) -> Any:
        return await self._ask("/api/job", key, "POST", json=given)

    async def _listens(self, key: str) -> Any:
        """A socket that said whose it is."""
        status, said = await self._ask("/api/login?passive", key, "POST")
        expect(status).to_equal(200)
        ws = await self.http.ws_connect(self.base + SOCKET)
        expect("connected" in await ws.receive_json(timeout=5)).to_equal(True)
        await ws.send_json({"auth": f"{said['name']}:{said['session']}"})
        await ws.send_json({"subscribe": {"state": True, "plugins": True}})
        await ws.send_json({"throttle": 2})
        expect("history" in await ws.receive_json(timeout=5)).to_equal(True)
        return ws

    async def _hears(self, ws: Any, kind: str) -> Dict[str, Any]:
        for _ in range(50):
            said = await ws.receive_json(timeout=5)
            if kind in said:
                heard: Dict[str, Any] = said[kind]
                return heard
        raise AssertionError(f"{kind} was not said")

    async def _is_cut_off(self, ws: Any) -> None:
        async with asyncio.timeout(5):
            while (await ws.receive()).type == aiohttp.WSMsgType.TEXT:
                pass


class SignInTest(_Served):
    async def test_an_application_is_let_in_as_its_authors_have_it(self) -> None:
        self._on()
        # What is there, and who it is for now.
        status, said = await self._ask("/api/currentuser", "notanapikey")
        expect((status, said["name"], said["groups"])).to_equal((200, None, ["guests"]))
        expect((await self._ask("/api/currentuser"))[0]).to_equal(200)
        expect(await self._ask("/plugin/appkeys/probe")).to_equal((204, b""))
        async with self.http.post(
            self.base + "/plugin/appkeys/request", json={"app": "OctoApp", "user": ""}
        ) as answer:
            expect(answer.status).to_equal(201)
            token = (await answer.json())["app_token"]
            where = answer.headers["Location"]
        expect(where).to_equal(f"{self.base}/plugin/appkeys/request/{token}")
        expect((await self._ask(where))[0]).to_equal(202)
        # On the page.
        (asked,) = self.page.get("/api/apps").get_json()["requests"]
        expect((asked["name"], asked["from"])).to_equal(("OctoApp", "127.0.0.1"))
        expect(token in str(asked)).to_equal(False)
        expect(asked["allowed"]).to_equal(False)
        yes = {"id": asked["id"], "allow": True}
        answer = self.page.post("/api/apps/answer", json=yes)
        expect(answer.status_code).to_equal(200)
        expect([one["allowed"] for one in answer.get_json()["requests"]]).to_equal(
            [True]
        )
        status, given = await self._ask(where)
        expect(status).to_equal(200)
        key = given["api_key"]
        expect((await self._ask(where))[0]).to_equal(404)
        # With it.
        status, said = await self._ask("/api/currentuser", key)
        expect((status, said["name"])).to_equal((200, "OctoApp"))
        expect("PRINT" in said["permissions"]).to_equal(True)
        status, said = await self._ask("/api/version", key)
        expect((said["api"], said["server"])).to_equal(("0.1", "1.9.3"))
        expect("not OctoPrint" in said["text"]).to_equal(True)
        bearer = {"Authorization": f"Bearer {key}"}
        expect((await self._ask("/api/version", headers=bearer))[0]).to_equal(200)
        (kept,) = self.page.get("/api/apps").get_json()["keys"]
        expect(kept["name"]).to_equal("OctoApp")
        expect(kept["last_used"] > 0).to_equal(True)
        ws = await self._listens(key)
        said = await self._hears(ws, "current")
        expect(said["state"]["text"]).to_equal("Operational")
        await ws.close()

    async def test_refused_it_gets_nothing(self) -> None:
        self._on()
        _, said = await self._ask(
            "/plugin/appkeys/request", method="POST", json={"app": "OctoApp"}
        )
        (asked,) = self.page.get("/api/apps").get_json()["requests"]
        no = {"id": asked["id"], "allow": False}
        shown = self.page.post("/api/apps/answer", json=no).get_json()
        expect((shown["requests"], shown["keys"])).to_equal(([], []))
        where = f"/plugin/appkeys/request/{said['app_token']}"
        expect((await self._ask(where))[0]).to_equal(404)
        again = await self._ask(
            "/plugin/appkeys/request", method="POST", json={"app": "OctoApp"}
        )
        expect((again[0], "an hour" in again[1]["error"])).to_equal((429, True))
        gone = self.page.post("/api/apps/answer", json={**no, "allow": True})
        expect((gone.status_code, gone.get_json()["code"])).to_equal(
            (409, "app_request_gone")
        )

    async def test_one_that_asks_and_asks_is_told_to_wait(self) -> None:
        self._on()
        asked = [
            await self._ask("/plugin/appkeys/request", method="POST", json=given)
            for given in [{"app": "a"}] * 6 + [{}, {"app": 3}, []]
        ]
        expect([one[0] for one in asked]).to_equal([201] * 5 + [429] + [400] * 3)

    async def test_without_a_good_key_nothing_is_told(self) -> None:
        self._on()
        for path in (
            "/api/version",
            "/api/server",
            "/api/settings",
            "/api/printerprofiles",
            "/api/connection",
            "/api/printer",
            "/api/job",
            "/api/files",
            "/api/files/local/stairs.ctb",
            "/api/system/commands",
            "/api/anything",
        ):
            for key in (None, "notanapikey"):
                status, said = await self._ask(path, key)
                expect((path, status, set(said))).to_equal((path, 403, {"error"}))
        for method, path in (("POST", "/api/job"), ("POST", "/api/login")):
            given = {"user": "a", "pass": "a long enough password", "command": "cancel"}
            status, _ = await self._ask(path, None, method, json=given)
            expect((path, status)).to_equal((path, 403))
        self.printer.stop_printing.assert_not_called()
        expect((await self._ask("/camera/abc/picture"))[0]).to_equal(404)
        expect((await self._ask("/camera/abc/stream"))[0]).to_equal(404)

    async def test_it_is_not_taken_for_something_else(self) -> None:
        self._on()
        key = self._key()
        for path in ("/server/info", "/printer/info", "/api/plugin/x", "/plugin/x"):
            expect((path, (await self._ask(path, key))[0])).to_equal((path, 404))
        expect((await self._ask("/"))[0]).to_equal(200)

    async def test_nothing_secret_goes_to_the_log(self) -> None:
        written: List[str] = []
        handler = logging.Handler(logging.DEBUG)
        handler.emit = lambda record: written.append(  # type: ignore[method-assign]
            record.getMessage()
        )
        root = logging.getLogger()
        root.addHandler(handler)
        self.addCleanup(root.removeHandler, handler)
        self._on()
        key = self._key()
        _, said = await self._ask(
            "/plugin/appkeys/request", method="POST", json={"app": "a\nb"}
        )
        token = said["app_token"]
        evil = {"Origin": "https://evil.example"}
        await self._ask(f"/plugin/appkeys/request/{token}", headers=evil)
        await self._ask("/api/version", key + "0")
        await self._ask(f"/camera/{key}/picture", headers=evil)
        ws = await self._listens(key)
        await ws.close()
        said_there = "\n".join(written + messages(self.warned))
        expect("asks for a key" in said_there).to_equal(True)
        for secret in (key, token):
            expect(secret in said_there).to_equal(False)
        expect("{token}" in said_there).to_equal(True)


class SocketTest(_Served):
    async def test_it_is_told_how_the_print_goes(self) -> None:
        self._on()
        key = self._key()
        ws = await self._listens(key)
        self._prints()
        said: Dict[str, Any] = {}
        for _ in range(100):
            said = await self._hears(ws, "current")
            if said["state"]["flags"]["printing"]:
                break
        for name in (
            "state",
            "job",
            "progress",
            "currentZ",
            "offsets",
            "resends",
            "temps",
            "logs",
            "messages",
            "busyFiles",
            "serverTime",
        ):
            expect((name, name in said)).to_equal((name, True))
        expect(said["job"]["file"]["name"]).to_equal("stairs.ctb")
        expect(said["progress"]["completion"] > 0).to_equal(True)
        layer = await self._hears(ws, "plugin")
        expect({type(one) for one in layer["data"].values()}).to_equal({str})
        expect(layer["data"]["currentLayer"]).to_equal("101")
        height, whole = (
            float(layer["data"][f"{which}HeightFormatted"].partition(" ")[0])
            for which in ("current", "total")
        )
        expect(0 < height <= whole).to_equal(True)
        await ws.close()

    async def test_a_key_taken_back_ends_the_socket_at_once(self) -> None:
        self._on()
        key, other = self._key(), self._key()
        # Not at the next time it is told something.
        with patch.object(service, "EVERY_SECS", 60.0):
            ws, stays = await self._listens(key), await self._listens(other)
            key_id = (app_keys.holder(key) or {})["id"]
            answer = self.page.post("/api/apps/keys/remove", json={"id": key_id})
            expect(len(answer.get_json()["keys"])).to_equal(1)
            await self._is_cut_off(ws)
        expect((await self._ask("/api/version", key))[0]).to_equal(403)
        expect((await self._ask("/api/version", other))[0]).to_equal(200)
        expect(stays.closed).to_equal(False)
        await stays.close()

    async def test_a_password_that_is_cleared_ends_it_too(self) -> None:
        self._on()
        ws = await self._listens(self._key())
        auth.clear_password()
        await self._is_cut_off(ws)

    async def test_one_that_does_not_say_whose_it_is_is_told_nothing(self) -> None:
        self._on()
        self._key()
        with patch.object(service, "UNKNOWN_SECS", 0.3):
            ws = await self.http.ws_connect(self.base + SOCKET)
            expect(set(await ws.receive_json())).to_equal({"connected"})
            await self._is_cut_off(ws)
        for auth_given in ("OctoPod:0000", "", {"a": 1}):
            ws = await self.http.ws_connect(self.base + SOCKET)
            await ws.receive_json()
            await ws.send_json({"auth": auth_given})
            expect(set(await ws.receive_json(timeout=5))).to_equal({"reauthRequired"})
            await self._is_cut_off(ws)
        self.printer.get_print_status.assert_not_called()

    async def test_there_are_only_so_many(self) -> None:
        self._on()
        with patch.object(service, "SOCKETS_AT_MOST", 1):
            ws = await self.http.ws_connect(self.base + SOCKET)
            with self.assertRaises(aiohttp.WSServerHandshakeError) as refused:
                await self.http.ws_connect(self.base + SOCKET)
            expect(refused.exception.status).to_equal(503)
            await ws.close()

    async def test_who_does_not_say_whose_it_is_leaves_room(self) -> None:
        self._on()
        key = self._key()
        listens = await self._listens(key)
        held = [
            await self.http.ws_connect(self.base + SOCKET)
            for _ in range(service.UNKNOWN_AT_MOST)
        ]
        with self.assertRaises(aiohttp.WSServerHandshakeError) as refused:
            await self.http.ws_connect(self.base + SOCKET)
        expect(refused.exception.status).to_equal(503)
        for ws in held:
            await ws.close()
        await (await self._listens(key)).close()
        await listens.close()

    async def test_a_printer_slow_to_answer_is_not_said_to_be_off(self) -> None:
        self._on()
        key = self._key()
        self._prints()
        ws = await self._listens(key)
        seen: PrintStatus = self.printer.get_print_status.return_value

        def slow() -> PrintStatus:
            time.sleep(0.5)
            return seen

        with patch.object(service, "_UNKNOWN_WAITS_SECS", 0.1):
            expect((await self._command(key, command="pause"))[0]).to_equal(204)
            self.printer.get_print_status.side_effect = slow
            served: Any = octoprint._service
            for _ in range(4):
                # As after each command that worked.
                served._found = None
                said = await self._hears(ws, "current")
                expect(said["state"]["text"]).to_equal("Printing")
        await ws.close()

    async def test_the_printer_is_not_asked_while_nobody_listens(self) -> None:
        self._on()
        await asyncio.sleep(0.3)
        self.printer.get_print_status.assert_not_called()


class PrinterTest(_Served):
    async def asyncSetUp(self) -> None:
        await super().asyncSetUp()
        self._on()
        self.key = self._key()

    async def test_at_rest(self) -> None:
        status, said = await self._ask("/api/printer", self.key)
        expect((status, said["state"]["text"])).to_equal((200, "Operational"))
        flags = said["state"]["flags"]
        expect([name for name, on in flags.items() if on]).to_equal(
            ["operational", "ready"]
        )
        # Nothing measures them here, and nothing is made up.
        expect(said["temperature"]).to_equal({})
        _, said = await self._ask("/api/job", self.key)
        expect(set(said["job"]["file"].values())).to_equal({None})
        # Figures all the same: OctoPod would go on showing those of the last print.
        expect([said["progress"][one] for one in ("completion", "printTime")]).to_equal(
            [0, 0]
        )
        expect(said["progress"]["printTimeLeft"]).to_equal(0)

    async def test_while_it_prints(self) -> None:
        self._prints()
        _, page = 0, self.page.get("/api/print_status").get_json()
        _, said = await self._ask("/api/job", self.key)
        expect(said["state"]).to_equal("Printing")
        file = said["job"]["file"]
        expect((file["path"], file["origin"])).to_equal(("stairs.ctb", "local"))
        expect(file["size"]).to_equal(STAIRS.stat().st_size)
        # As the page says it.
        expect(said["progress"]["completion"]).to_equal(round(page["progress"], 2))
        expect(said["progress"]["printTimeLeft"]).to_equal(page["time_left_secs"])
        expect(said["progress"]["printTimeLeftOrigin"]).to_equal("analysis")
        expect(said["job"]["estimatedPrintTime"]).to_equal(page["print_time_secs"])
        expect(0 <= said["progress"]["printTime"] < 60).to_equal(True)
        self._prints(PrinterState.PAUSED)
        _, said = await self._ask("/api/printer", self.key)
        flags = said["state"]["flags"]
        expect((flags["paused"], flags["printing"])).to_equal((True, False))

    async def test_a_printer_that_is_off(self) -> None:
        self._silent()
        expect((await self._ask("/api/printer", self.key))[0]).to_equal(409)
        status, said = await self._ask("/api/connection", self.key)
        expect((status, said["current"]["port"])).to_equal((200, None))
        expect(said["options"]["ports"]).to_equal([])
        status, said = await self._ask("/api/job", self.key)
        expect((status, said["state"])).to_equal((200, "Offline"))
        expect((await self._command(self.key, command="pause"))[0]).to_equal(409)
        self.printer.pause_printing.assert_not_called()

    async def test_a_printer_that_is_off_is_not_asked_by_each(self) -> None:
        self._silent()
        with patch.object(service, "_SILENCE_SERVES_SECS", 10.0):
            for _ in range(5):
                await self._ask("/api/printer", self.key)
        expect(self.printer.get_print_status.call_count).to_equal(1)

    async def test_who_asks_does_not_wait_for_a_printer_that_is_silent(self) -> None:
        self._prints()
        expect((await self._ask("/api/printer", self.key))[0]).to_equal(200)
        go_on: threading.Event = threading.Event()
        self.addCleanup(go_on.set)
        silent: PrintStatus = PrintStatus(state=PrinterState.CLOSED, silent=True)

        def slow() -> PrintStatus:
            go_on.wait(10)
            return silent

        self.printer.get_print_status.side_effect = slow
        with patch.object(service, "_KNOWN_WAITS_SECS", 0.1), patch.object(
            service, "_UNKNOWN_WAITS_SECS", 0.1
        ):
            # What was known a moment ago.
            _, said = await self._ask("/api/job", self.key)
            expect(said["state"]).to_equal("Printing")
            # Too old to be told.
            with patch.object(service, "_KNOWN_SERVES_SECS", 0.0):
                expect((await self._ask("/api/printer", self.key))[0]).to_equal(409)
                _, said = await self._ask("/api/job", self.key)
                expect(said["state"]).to_equal("Offline")
        # Once for all of them.
        expect(self.printer.get_print_status.call_count).to_equal(2)
        go_on.set()

    async def test_pausing_resuming_and_stopping(self) -> None:
        for action, state_before, called in (
            ("pause", PrinterState.PRINTING, "pause_printing"),
            ("toggle", PrinterState.PRINTING, "pause_printing"),
            ("resume", PrinterState.PAUSED, "resume_printing"),
            ("toggle", PrinterState.PAUSED, "resume_printing"),
            ("pause", PrinterState.PAUSED, None),
            ("resume", PrinterState.PRINTING, None),
        ):
            self.printer.pause_printing.reset_mock()
            self.printer.resume_printing.reset_mock()
            self._prints(state_before)
            status, _ = await self._command(self.key, command="pause", action=action)
            expect((action, status)).to_equal((action, 204))
            for name in ("pause_printing", "resume_printing"):
                expect((action, name, getattr(self.printer, name).call_count)).to_equal(
                    (action, name, int(name == called))
                )
        with patch.object(
            printer_access, "stop_print", side_effect=printer_access.stop_print
        ) as stop:
            expect((await self._command(self.key, command="cancel"))[0]).to_equal(204)
        # The page's own way of stopping, which has it noted as stopped.
        stop.assert_called_once_with()
        self.printer.stop_printing.assert_called_once_with()

    async def test_one_command_at_a_time_and_keys_are_looked_at_meanwhile(
        self,
    ) -> None:
        self._prints()
        begun: threading.Event = threading.Event()
        go_on: threading.Event = threading.Event()
        self.addCleanup(go_on.set)

        def slow() -> None:
            begun.set()
            go_on.wait(10)

        self.printer.pause_printing.side_effect = slow
        first = asyncio.ensure_future(self._command(self.key, command="pause"))
        await asyncio.to_thread(begun.wait, 5)
        for _ in range(5):
            status, _ = await self._command(self.key, command="cancel")
            expect(status).to_equal(409)
        async with asyncio.timeout(2):
            expect((await self._ask("/api/version", self.key))[0]).to_equal(200)
        go_on.set()
        expect((await first)[0]).to_equal(204)
        self.printer.stop_printing.assert_not_called()
        self.printer.pause_printing.side_effect = None
        expect((await self._command(self.key, command="cancel"))[0]).to_equal(204)

    async def test_a_key_taken_back_meanwhile_does_nothing(self) -> None:
        self._prints()
        seen: PrintStatus = self.printer.get_print_status.return_value
        key_id: str = (app_keys.holder(self.key) or {})["id"]

        def taken_back() -> PrintStatus:
            app_keys.remove(key_id)
            return seen

        for command in ("pause", "cancel"):
            self.printer.get_print_status.side_effect = taken_back
            status, _ = await self._command(self.key, command=command)
            expect((command, status)).to_equal((command, 403))
            self.printer.get_print_status.side_effect = None
            self.key = self._key()
            key_id = (app_keys.holder(self.key) or {})["id"]
        self.printer.pause_printing.assert_not_called()
        self.printer.stop_printing.assert_not_called()

    async def test_switched_off_meanwhile_nothing_is_done(self) -> None:
        self._prints()
        seen: PrintStatus = self.printer.get_print_status.return_value
        looked: threading.Event = threading.Event()
        served: Any = octoprint._service

        def slow() -> PrintStatus:
            looked.set()
            # Until it is switched off.
            for _ in range(500):
                if served._stopping.is_set():
                    break
                time.sleep(0.01)
            return seen

        self.printer.get_print_status.side_effect = slow
        asked = asyncio.ensure_future(self._command(self.key, command="cancel"))
        await asyncio.to_thread(looked.wait, 5)
        await asyncio.to_thread(octoprint.stop)
        # Nothing goes on once it is off.
        left = [one.name for one in threading.enumerate() if "applic" in one.name]
        expect(left).to_equal([])
        await asyncio.gather(asked, return_exceptions=True)
        self.printer.stop_printing.assert_not_called()

    async def test_what_the_page_can_stop_can_be_stopped(self) -> None:
        stops = Mock()
        printer_access.plate_moves(stops)
        self.addCleanup(printer_access.plate_moves, None)
        expect((await self._command(self.key, command="cancel"))[0]).to_equal(204)
        stops.assert_called_once_with()
        printer_access.plate_moves(None)
        # A bare "ok", which does not say that nothing prints.
        self.printer.get_print_status.return_value = PrintStatus(
            state=PrinterState.IDLE
        )
        self.printer.stop_printing.reset_mock()
        with patch.object(printer_access, "may_be_printing", return_value=True):
            expect((await self._command(self.key, command="cancel"))[0]).to_equal(204)
        self.printer.stop_printing.assert_called_once_with()

    async def test_nothing_to_pause_nor_to_stop(self) -> None:
        for given in ({"command": "cancel"}, {"command": "pause", "action": "pause"}):
            expect((await self._command(self.key, **given))[0]).to_equal(409)
        self.printer.stop_printing.assert_not_called()

    async def test_the_printer_may_not_do_as_told(self) -> None:
        self._prints()
        for wrong in (UnexpectedPrinterResponse("what"), OSError("cable")):
            self.printer.pause_printing.side_effect = wrong
            status, said = await self._command(self.key, command="pause")
            expect((status, set(said))).to_equal((500, {"error"}))

    async def test_a_printer_that_is_only_watched_is_sent_nothing(self) -> None:
        self._prints()
        with patch("mariner.server.links.only_watched", return_value=True):
            for command in ("pause", "cancel"):
                status, _ = await self._command(self.key, command=command)
                expect(status).to_equal(409)
        self.printer.stop_printing.assert_not_called()

    async def test_nothing_else_can_be_asked_of_it(self) -> None:
        for command in ("start", "restart"):
            status, said = await self._command(self.key, command=command)
            expect(status).to_equal(409)
            expect("Meepearl's page" in said["error"]).to_equal(True)
        expect((await self._command(self.key, command="fly"))[0]).to_equal(400)
        for method, path in (
            ("POST", "/api/printer/command"),
            ("POST", "/api/printer/printhead"),
            ("POST", "/api/printer/tool"),
            ("POST", "/api/printer/chamber"),
            ("POST", "/api/files/local"),
            ("POST", "/api/files/local/stairs.ctb"),
            ("DELETE", "/api/files/local/stairs.ctb"),
            ("POST", "/api/connection"),
            ("POST", "/api/settings"),
            ("PATCH", "/api/printerprofiles/_default"),
            ("POST", "/api/system/commands/core/shutdown"),
        ):
            status, _ = await self._ask(
                path, self.key, method, json={"command": "G28", "commands": ["M4000"]}
            )
            expect((path, status)).to_equal((path, 403))
        for method in ("GET", "POST"):
            status, _ = await self._ask("/api/plugin/psucontrol", self.key, method)
            expect((method, status)).to_equal((method, 404))
        expect((self.files / "stairs.ctb").exists()).to_equal(True)
        self.printer.start_printing.assert_not_called()

    async def test_a_temperature_only_where_something_measures_it(self) -> None:
        self.temperature.return_value = (77.0, "°F")
        ws = await self._listens(self.key)
        temps: List[Any] = []
        for _ in range(100):
            temps = (await self._hears(ws, "current"))["temps"]
            if temps:
                break
        expect(temps[0]["chamber"]).to_equal(
            {"actual": 25.0, "target": None, "offset": 0}
        )
        # The sensor is asked once in a while, not at each look.
        expect(self.temperature.call_count).to_equal(1)
        await ws.close()

    async def test_the_files_are_listed(self) -> None:
        _, said = await self._ask("/api/files?recursive=true", self.key)
        by_name = {one["name"]: one for one in said["files"]}
        expect(set(by_name)).to_equal({"stairs.ctb", "Rings"})
        (ring,) = by_name["Rings"]["children"]
        expect(ring["path"]).to_equal("Rings/ring.ctb")
        expect(said["free"] > 0).to_equal(True)
        _, said = await self._ask("/api/files/local", self.key)
        by_name = {one["name"]: one for one in said["files"]}
        expect(by_name["Rings"]["children"]).to_equal([])
        _, said = await self._ask(ring["refs"]["resource"], self.key)
        expect(said["gcodeAnalysis"]["estimatedPrintTime"] > 0).to_equal(True)
        _, said = await self._ask("/api/files/local/Rings", self.key)
        expect(len(said["children"])).to_equal(1)
        # A name that would lead elsewhere if it were not written as in an address.
        odd = self.files / "Rings #2"
        odd.mkdir()
        shutil.copy(STAIRS, odd / "50% a?.ctb")
        _, said = await self._ask("/api/files?recursive=true", self.key)
        (folder,) = [one for one in said["files"] if one["name"] == odd.name]
        for one in (folder, *folder["children"]):
            _, found = await self._ask(one["refs"]["resource"], self.key)
            expect(found["path"]).to_equal(one["path"])
        # Nor does one that is not in UTF-8 take the others with it.
        shutil.copy(STAIRS, self.files / os.fsdecode(b"caf\xe9.ctb"))
        status, said = await self._ask("/api/files", self.key)
        expect((status, len(said["files"]))).to_equal((200, 4))
        for gone in (
            "a" * 3000 + ".ctb",
            "none.ctb",
            "..%2Fs%2Fapp-keys.json",
            "stairs.ctb/a",
            ".",
        ):
            status, _ = await self._ask(f"/api/files/local/{gone}", self.key)
            expect((gone, status)).to_equal((gone, 404))
        with patch.object(answers, "MOST_FILES", 1):
            _, said = await self._ask("/api/files", self.key)
            expect(len(said["files"])).to_equal(1)

    async def test_what_is_set_up(self) -> None:
        profile = {"brand": "Elegoo", "model": "Saturn S", "xyz_size": "196x122x210"}
        with patch("mariner.config.get_printer_profile", return_value=profile):
            _, said = await self._ask("/api/printerprofiles", self.key)
        one = said["profiles"]["_default"]
        expect((one["model"], one["volume"]["height"])).to_equal(
            ("Elegoo Saturn S", 210.0)
        )
        _, said = await self._ask("/api/settings", self.key)
        expect(said["webcam"]["webcamEnabled"]).to_equal(False)
        expect(said["webcam"]["streamUrl"]).to_equal(None)
        for path in ("/webcam/", "/webcam/?action=stream"):
            expect((path, (await self._ask(path))[0])).to_equal((path, 503))
        expect((said["plugins"], said["terminalFilters"])).to_equal(({}, []))
        _, said = await self._ask("/api/system/commands", self.key)
        expect(said).to_equal({"core": [], "plugin": [], "custom": []})


class CameraTest(_Served):
    async def asyncSetUp(self) -> None:
        await super().asyncSetUp()
        cameras.add(
            {"name": "Vat", "kind": "ribbon", "number": 0, "upside_down": False}
        )
        self._on()
        self.key = self._key()
        _, said = await self._ask("/api/settings", self.key)
        self.webcam: Dict[str, Any] = said["webcam"]
        (camera,) = cameras.cameras()
        self.camera_id = str(camera["id"])

    def _taken(self) -> None:
        cameras._shots[self.camera_id] = cameras.Shot(
            time.monotonic(), 1, PICTURE, None
        )

    async def test_the_picture_is_at_an_address_of_the_key(self) -> None:
        expect(self.webcam["webcamEnabled"]).to_equal(True)
        expect(self.key in str(self.webcam)).to_equal(False)
        self._taken()
        expect(await self._ask(self.webcam["snapshotUrl"])).to_equal((200, PICTURE))
        # Somebody looks: more are taken.
        expect(cameras._somebody.is_set()).to_equal(True)
        app_keys.remove((app_keys.holder(self.key) or {})["id"])
        expect((await self._ask(self.webcam["snapshotUrl"]))[0]).to_equal(404)

    async def test_the_first_picture_is_waited_for(self) -> None:
        asked = asyncio.ensure_future(self._ask(self.webcam["snapshotUrl"]))
        await asyncio.sleep(0.1)
        expect(asked.done()).to_equal(False)
        self._taken()
        expect(await asked).to_equal((200, PICTURE))
        cameras._shots[self.camera_id] = cameras.Shot(0.0, 1, None, "no_camera")
        expect((await self._ask(self.webcam["snapshotUrl"]))[0]).to_equal(503)

    async def test_one_after_the_other_for_a_few(self) -> None:
        self._taken()
        url = self.webcam["streamUrl"]
        with patch.object(service, "STREAMS_AT_MOST", 1):
            async with self.http.get(url) as answer:
                expect(answer.content_type).to_equal("multipart/x-mixed-replace")
                expect(PICTURE in await answer.content.readuntil(PICTURE)).to_equal(
                    True
                )
                expect((await self._ask(url))[0]).to_equal(503)
                # A key that is taken back ends it.
                app_keys.remove((app_keys.holder(self.key) or {})["id"])
                async with asyncio.timeout(5):
                    await answer.content.read()

    async def test_a_picture_is_sent_again_while_there_is_no_other(self) -> None:
        # The applications show one once the next begins, and leave after 15 s.
        self._taken()
        with patch.object(service, "PICTURE_AGAIN_SECS", 0.5):
            async with self.http.get(self.webcam["streamUrl"]) as answer:
                async with asyncio.timeout(5):
                    at_once = await answer.content.readexactly(2 * len(PICTURE) + 100)
                    expect(at_once.count(b"Content-Type")).to_equal(2)
                    for _ in range(3):
                        await answer.content.readuntil(PICTURE)

    async def test_without_a_camera_any_more_it_is_said(self) -> None:
        self._taken()
        async with self.http.get(self.webcam["streamUrl"]) as answer:
            cameras.remove(self.camera_id)
            async with asyncio.timeout(5):
                await answer.content.read()
        for which in ("streamUrl", "snapshotUrl"):
            expect((await self._ask(self.webcam[which]))[0]).to_equal(503)


class WelcomeTest(_Served):
    async def _shown(self, **headers: str) -> str:
        async with self.http.get(self.base + "/", headers=headers) as answer:
            expect((answer.status, answer.content_type)).to_equal((200, "text/html"))
            policy = answer.headers["Content-Security-Policy"]
            expect("default-src 'none'" in policy).to_equal(True)
            return str(await answer.text())

    async def test_a_browser_is_led_to_the_page_where_the_question_is(self) -> None:
        self._on()
        said = await self._shown()
        port = config.get_http_port()
        expect(f'href="http://127.0.0.1:{port}/"' in said).to_equal(True)
        expect(("<script" in said, "not OctoPrint" in said)).to_equal((False, True))
        said = await self._shown(
            **{"Accept-Language": "fr-FR,fr;q=0.9,en;q=0.8", "Host": "saturn.local:1"}
        )
        expect(f'href="http://saturn.local:{port}/"' in said).to_equal(True)
        expect(('lang="fr"' in said, "Répondez" in said)).to_equal((True, True))
        said = await self._shown(**{"Accept-Language": "x,,;;q=a", "Host": "[fd00::1]"})
        expect(f'href="http://[fd00::1]:{port}/"' in said).to_equal(True)
        expect('lang="en"' in said).to_equal(True)
        evil = {"Host": '"><b>evil.example'}
        expect((await self._ask("/", headers=evil))[0]).to_equal(403)


class DoorTest(_Served):
    async def test_a_page_from_elsewhere_is_refused(self) -> None:
        self._on()
        key = self._key()
        for headers in (
            {"Origin": "https://evil.example"},
            {"Origin": "null"},
            {"Origin": f"http://127.0.0.1:{self.port + 1}"},
            {"Referer": "https://evil.example/a"},
            {"Sec-Fetch-Site": "cross-site"},
            {"Host": "evil.example"},
            {"Host": f"evil.example:{self.port}"},
        ):
            status, _ = await self._ask("/api/version", key, headers=headers)
            expect((headers, status)).to_equal((headers, 403))
            status, _ = await self._ask(
                "/plugin/appkeys/request",
                None,
                "POST",
                json={"app": "a"},
                headers=headers,
            )
            expect((headers, status)).to_equal((headers, 403))
            with self.assertRaises(aiohttp.WSServerHandshakeError):
                await self.http.ws_connect(self.base + SOCKET, headers=headers)
        expect(app_keys.waiting()).to_equal([])
        for headers in ({"Origin": self.base}, {"Host": "printer.local"}):
            status, _ = await self._ask("/api/version", key, headers=headers)
            expect((headers, status)).to_equal((headers, 200))
        # No other site is told that it may read.
        async with self.http.get(self.base + "/api/currentuser") as answer:
            expect("Access-Control-Allow-Origin" in answer.headers).to_equal(False)

    async def test_who_is_not_at_home_is_shut_out_before_a_word(self) -> None:
        self._on()
        with patch("mariner.config.get_not_local", return_value=["127.0.0.1"]):
            for path in ("/", "/api/currentuser"):
                with self.assertRaises(aiohttp.ClientConnectionError):
                    await self._ask(path)
        expect("not of the local network" in messages(self.warned)[-1]).to_equal(True)
        expect((await self._ask("/"))[0]).to_equal(200)

    async def _is_shut(self, reader: asyncio.StreamReader) -> bool:
        try:
            return bool(await asyncio.wait_for(reader.read(1), 5) == b"")
        except ConnectionError:
            return True

    async def test_one_device_has_only_so_many_connections(self) -> None:
        self._on()
        with patch.object(door, "CONNECTIONS_PER_CLIENT", 2):
            for _ in range(2):
                _, writer = await asyncio.open_connection("127.0.0.1", self.port)
                self.addCleanup(writer.close)
            await asyncio.sleep(0.1)
            reader, writer = await asyncio.open_connection("127.0.0.1", self.port)
            self.addCleanup(writer.close)
            expect(await self._is_shut(reader)).to_equal(True)

    async def test_a_body_too_large_is_not_taken(self) -> None:
        self._on()
        status, _ = await self._ask(
            "/plugin/appkeys/request", method="POST", data=b"x" * 100_000
        )
        expect(status).to_equal(413)
        status, _ = await self._ask(
            "/plugin/appkeys/request", method="POST", data=b"[" * 15_000
        )
        expect(status).to_equal(400)

    async def test_a_body_that_is_not_what_it_says_is_not_taken(self) -> None:
        expect_warnings(self, "aiohttp.server")
        self._on()
        key = self._key()
        for path in ("/plugin/appkeys/request", "/api/job"):
            status, _ = await self._ask(
                path, key, "POST", data=b"junk", headers={"Content-Encoding": "gzip"}
            )
            expect((path, status)).to_equal((path, 400))

    async def test_one_network_counts_for_one_over_ipv6(self) -> None:
        held = ["fd00::1", "fd00::2", "192.168.1.2"]
        for address, crowded in (("fd00::3", True), ("fd00:0:0:1::1", False)):
            expect((address, provenance.no_room_for(address, held, 9, 2))).to_equal(
                (address, crowded)
            )
        expect(provenance.no_room_for("192.168.1.3", held, 3, 2)).to_equal(True)

    async def test_a_request_that_cannot_be_read_is_not_quoted_in_the_log(self) -> None:
        self._on()
        key = self._key()
        with self.assertLogs("aiohttp.server", logging.DEBUG) as logs:
            for header in (f"X-Api-Key: {key}\x0b", f"X-Api-Key : {key}") * 3:
                reader, writer = await asyncio.open_connection("127.0.0.1", self.port)
                writer.write(
                    f"GET /api/version HTTP/1.1\r\nHost: a\r\n{header}\r\n\r\n".encode()
                )
                expect(b" 400 " in await reader.read()).to_equal(True)
                writer.close()
        (one,) = logs.records
        expect((one.levelname, one.exc_info)).to_equal(("WARNING", None))
        expect("127.0.0.1" in one.getMessage()).to_equal(True)
        expect(key in "\n".join(logs.output)).to_equal(False)


@skipUnless(shutil.which("openssl"), "needs the openssl command")
class SecuredTest(_Served):
    def setUp(self) -> None:
        super().setUp()
        self.pair = _certificate(self.root)
        self.enterContext(
            patch("mariner.server.certificate.in_use", return_value=self.pair)
        )
        self.enterContext(
            patch.dict(app.config, HTTPS_PORT=5443, PREFERRED_URL_SCHEME="https")
        )
        self.base = f"https://127.0.0.1:{self.port}"

    async def asyncSetUp(self) -> None:
        trusting = ssl.create_default_context(cafile=self.pair[0])
        trusting.check_hostname = False
        self.http: Any = aiohttp.ClientSession(
            connector=aiohttp.TCPConnector(ssl=trusting)
        )
        self.addAsyncCleanup(self.http.close)

    async def test_it_is_as_the_page_is(self) -> None:
        expect(self._on()["https"]).to_equal(True)
        _, shown = await self._ask("/")
        expect(b'href="https://127.0.0.1:5443/"' in shown).to_equal(True)
        key = self._key()
        status, said = await self._ask("/api/files/local/stairs.ctb", key)
        expect((status, said["refs"]["resource"][:8])).to_equal((200, "https://"))
        ws = await self._listens(key)
        await self._hears(ws, "current")
        await ws.close()
        with self.assertRaises(aiohttp.ClientConnectionError):
            await self._ask(self.base.replace("https", "http") + "/")

    async def test_one_that_is_going_keeps_nobody_out(self) -> None:
        # As a connection over TLS is once closed twice, until it is gone.
        gone: Any = None
        going = Mock(transport=sslproto._SSLProtocolTransport(gone, gone))
        self._on()
        with patch.object(web.Server, "connections", [going]):
            status, _ = await asyncio.wait_for(self._ask("/"), 10)
        expect(status).to_equal(200)

    async def test_one_that_is_going_still_counts(self) -> None:
        self._on()
        trusting = ssl.create_default_context(cafile=self.pair[0])
        trusting.check_hostname = False
        with patch.object(door, "CONNECTIONS_PER_CLIENT", 2):
            for _ in range(2):
                _, writer = await asyncio.open_connection(
                    "127.0.0.1", self.port, ssl=trusting
                )
                self.addCleanup(writer.close)
            await asyncio.sleep(0.1)
            with patch.object(
                sslproto._SSLProtocolTransport,
                "get_extra_info",
                side_effect=AttributeError,
            ), self.assertRaises(aiohttp.ClientConnectionError):
                await asyncio.wait_for(self._ask("/"), 10)

    async def test_who_never_ends_the_greeting_is_counted(self) -> None:
        self._on()
        with patch.object(door, "CONNECTIONS_PER_CLIENT", 2):
            for _ in range(2):
                _, writer = await asyncio.open_connection("127.0.0.1", self.port)
                self.addCleanup(writer.close)
            await asyncio.sleep(0.1)
            with self.assertRaises(aiohttp.ClientConnectionError):
                await self._ask("/")

    async def test_never_in_the_clear_for_want_of_a_certificate(self) -> None:
        with patch("mariner.server.certificate.in_use", return_value=None):
            shown = self.page.post("/api/apps", json={"enabled": True}).get_json()
        expect((shown["running"], shown["problem"])).to_equal((False, "certificate"))


class SwitchTest(_Served):
    def _names(self) -> List[str]:
        return [one.name for one in threading.enumerate()]

    async def test_it_is_off_until_it_is_asked_for(self) -> None:
        shown = self.page.get("/api/apps").get_json()
        expect((shown["enabled"], shown["running"])).to_equal((False, False))
        with patch("mariner.config.get_sdcp_enabled", return_value=False), patch(
            "mariner.config.get_uvtools_enabled", return_value=False
        ):
            from mariner.server import providers

            providers.start_providers()
        expect(octoprint.is_running()).to_equal(False)
        expect("applications" in self._names()).to_equal(False)
        with self.assertRaises(aiohttp.ClientConnectionError):
            await self._ask("/")

    def test_off_it_costs_no_memory(self) -> None:
        # In a process of its own: here, other tests have loaded it.
        looks = (
            "import sys, mariner.server.providers.octoprint as one;"
            "from mariner.server import apps;"
            "assert 'aiohttp' not in sys.modules, 'aiohttp';"
            "assert one.__name__ + '.service' not in sys.modules, 'service'"
        )
        done = subprocess.run(
            [sys.executable, "-W", "ignore", "-c", looks],
            capture_output=True,
            text=True,
        )
        expect((done.returncode, done.stderr)).to_equal((0, ""))

    async def test_switched_off_it_is_gone_and_its_keys_wait(self) -> None:
        self._on()
        key = self._key()
        ws = await self._listens(key)
        shown = self.page.post("/api/apps", json={"enabled": False}).get_json()
        expect((shown["enabled"], shown["running"])).to_equal((False, False))
        expect(len(shown["keys"])).to_equal(1)
        await self._is_cut_off(ws)
        expect([one for one in self._names() if "applications" in one]).to_equal([])
        with self.assertRaises(aiohttp.ClientConnectionError):
            await self._ask("/")
        self._on()
        expect((await self._ask("/api/version", key))[0]).to_equal(200)

    async def test_one_that_ended_by_itself_is_said_and_can_be_had_again(self) -> None:
        expect_warnings(
            self, "mariner.server.providers.octoprint.service", level=logging.ERROR
        )
        with patch.object(service.Service, "_go_on", side_effect=RuntimeError("ended")):
            self.page.post("/api/apps", json={"enabled": True})
            for _ in range(100):
                if not octoprint.is_running():
                    break
                await asyncio.sleep(0.05)
        shown = self.page.get("/api/apps").get_json()
        expect((shown["running"], shown["problem"])).to_equal((False, "RuntimeError"))
        octoprint.start()
        expect(octoprint.is_running()).to_equal(True)

    async def test_put_back_from_a_backup_it_is_as_the_page_says(self) -> None:
        def put_back(raw: bytes) -> None:
            answer = self.page.post("/api/backup", data=raw)
            expect((answer.status_code, answer.get_json()["restarts"])).to_equal(
                (200, False)
            )

        with patch("mariner.server.settings._can_restart", return_value=False):
            self._on()
            on = self.page.get("/api/backup").data
            self.page.post("/api/apps", json={"enabled": False})
            off = self.page.get("/api/backup").data
            put_back(on)
            shown = self.page.get("/api/apps").get_json()
            expect((shown["enabled"], shown["running"])).to_equal((True, True))
            put_back(off)
            shown = self.page.get("/api/apps").get_json()
            expect((shown["enabled"], shown["running"])).to_equal((False, False))

    async def test_a_port_that_is_taken_is_said(self) -> None:
        expect_warnings(
            self, "mariner.server.providers.octoprint.service", level=logging.ERROR
        )
        with socket.socket() as other:
            other.bind(("127.0.0.1", self.port))
            other.listen()
            shown = self.page.post("/api/apps", json={"enabled": True}).get_json()
        expect((shown["running"], shown["problem"])).to_equal((False, "port_in_use"))
        # Freed since.
        self._on()

    async def test_nor_one_that_meepearl_has_for_something_else(self) -> None:
        expect_warnings(self, "mariner.server.providers.octoprint", level=logging.ERROR)
        for taken in (config.get_http_port(), config.get_https_port(), 3030, 51827):
            with patch("mariner.config.get_octoprint_port", return_value=taken):
                shown = self.page.post("/api/apps", json={"enabled": True}).get_json()
            expect((taken, shown["running"], shown["problem"])).to_equal(
                (taken, False, "port_clash")
            )


class PageTest(_Served):
    def test_what_is_not_right_is_not_taken(self) -> None:
        for path, wrong in (
            ("", {"enabled": 1}),
            ("", {}),
            ("/answer", {"id": "a"}),
            ("/answer", {"id": "a", "allow": "yes"}),
            ("/keys", {"name": 3}),
            ("/keys/remove", []),
        ):
            answer = self.page.post(f"/api/apps{path}", json=wrong)
            expect((path, answer.status_code)).to_equal((path, 400))

    def test_a_key_is_shown_once(self) -> None:
        key = self._key()
        expect(key in self.page.get("/api/apps").get_data(as_text=True)).to_equal(False)
        noted = [one["what"] for one in journal._events or []]
        expect(noted).to_equal(["app_key_given"])

    def test_no_more_keys_than_there_is_room_for(self) -> None:
        with patch.object(app_keys, "MOST_KEYS", 0):
            answer = self.page.post("/api/apps/keys", json={"name": "a"})
        expect((answer.status_code, answer.get_json()["code"])).to_equal(
            (409, "app_keys_full")
        )

    def test_it_is_answered_at_home_alone(self) -> None:
        for path in ("", "/keys", "/answer"):
            answer = self.page.post(
                f"/api/apps{path}", environ_base={"REMOTE_ADDR": "203.0.113.5"}
            )
            expect((path, answer.status_code)).to_equal((path, 403))

    def test_the_switch_is_not_among_the_other_settings(self) -> None:
        # Those are changed from the Internet too.
        answer = self.page.post("/api/settings", json={"octoprint_enabled": True})
        expect(answer.status_code).to_equal(400)
        expect(config.get_octoprint_enabled()).to_equal(False)


class ConfigurationTest(TestCase):
    def test_off_at_first_and_on_only_when_it_is_plainly_said(self) -> None:
        for section, enabled, port, passed_over in (
            ({}, False, 5001, 0),
            ({"enabled": True, "port": 5002}, True, 5002, 0),
            ({"enabled": "true", "port": "5002"}, False, 5001, 2),
            (3, False, 5001, 0),
        ):
            with patch(
                "mariner.config._get_config", return_value={"octoprint": section}
            ), patch.object(config, "overrides", {}):
                expect(config.get_octoprint_enabled()).to_equal(enabled)
                expect(config.get_octoprint_port()).to_equal(port)
                said = [one for one in config.ignored_settings() if "octoprint" in one]
                expect(len(said)).to_equal(passed_over)
