"""A printer that speaks SDCP v3, for the tests to speak to."""

import asyncio
import json
import socket
import threading
from typing import Any, Dict, List, Optional

from aiohttp import web

AT_REST = {"CurrentStatus": [0], "PrintInfo": {"Status": 0, "Filename": ""}}


def printing(status: int, **more: object) -> Dict[str, Any]:
    about = {
        "Status": status,
        "CurrentLayer": 12,
        "TotalLayer": 400,
        "Filename": "/local/bust.ctb",
        **more,
    }
    return {"CurrentStatus": [1], "PrintInfo": about}


class FakePrinter:
    """A printer that speaks SDCP v3, on a port of its own."""

    def __init__(self) -> None:
        self.status: Any = AT_REST
        self.attributes: Any = {"MainboardID": "ab12", "FirmwareVersion": "V1.2.3"}
        self.ack: Any = 0
        self.asked: List[Dict[str, Any]] = []
        self.received = b""
        self.pieces: List[Dict[str, str]] = []
        self.refuses_after: Optional[int] = None
        # What it says of its own accord, before it answers.
        self.chatter: List[str] = []
        self.answer = ""
        self.answer_status = 200
        self.answer_headers: Dict[str, str] = {}
        self.mute = False
        # Whether its answers to a file come in two parts.
        self.halting = False
        # Whether it sends whoever speaks to it elsewhere, and who went.
        self.sends_elsewhere = False
        self.elsewhere = 0
        self.port = 0
        # Asked who it is before anything else, over UDP.
        self.names_itself = True
        self.naming = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.naming.bind(("127.0.0.1", 0))
        self.named = 0
        threading.Thread(target=self._name_itself, daemon=True).start()
        self._loop: asyncio.events.AbstractEventLoop = asyncio.new_event_loop()
        self._runner: Optional[web.AppRunner] = None
        ready: threading.Event = threading.Event()

        def run() -> None:
            asyncio.set_event_loop(self._loop)
            self._loop.run_until_complete(self._start())
            ready.set()
            self._loop.run_forever()

        self._thread = threading.Thread(target=run, daemon=True)
        self._thread.start()
        ready.wait(10)

    async def _start(self) -> None:
        app = web.Application(client_max_size=8 * 1024 * 1024)
        app.router.add_get("/websocket", self._websocket)
        app.router.add_post("/uploadFile/upload", self._upload)
        app.router.add_get("/elsewhere", self._elsewhere)
        runner = web.AppRunner(app, shutdown_timeout=0.1)
        self._runner = runner
        await runner.setup()
        site = web.TCPSite(runner, "127.0.0.1", 0)
        await site.start()
        self.port = runner.addresses[0][1]

    def _name_itself(self) -> None:
        while True:
            said, where = self.naming.recvfrom(100)
            if said == b"stop":
                return
            self.named += 1
            if self.names_itself and said == b"M99999":
                self.naming.sendto(b'{"Data": {"MainboardID": "ab12"}}', where)

    def stop(self) -> None:
        self.naming.sendto(b"stop", self.naming.getsockname())
        assert self._runner is not None
        asyncio.run_coroutine_threadsafe(self._runner.cleanup(), self._loop).result(10)
        self._loop.call_soon_threadsafe(self._loop.stop)
        self._thread.join(10)
        self._loop.close()

    async def _elsewhere(self, request: web.Request) -> web.Response:
        self.elsewhere += 1
        return web.Response()

    async def _websocket(self, request: web.Request) -> web.StreamResponse:
        if self.sends_elsewhere:
            raise web.HTTPFound("/elsewhere")
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        async for said in ws:
            asked = json.loads(said.data)
            self.asked.append(asked)
            if self.mute:
                continue
            for text in self.chatter:
                await ws.send_str(text)
            inner = asked["Data"]
            ack = 0 if inner["Cmd"] in (0, 1) else self.ack
            await ws.send_json(
                {
                    "Data": {
                        "Cmd": inner["Cmd"],
                        "Data": {"Ack": ack},
                        "RequestID": inner["RequestID"],
                    },
                    "Topic": "sdcp/response/ab12",
                }
            )
            if inner["Cmd"] == 0:
                await ws.send_json({"Status": self.status, "Topic": "sdcp/status/ab12"})
            if inner["Cmd"] == 1:
                await ws.send_json(
                    {"Attributes": self.attributes, "Topic": "sdcp/attributes/ab12"}
                )
        return ws

    async def _upload(self, request: web.Request) -> web.StreamResponse:
        form = await request.post()
        file = form["File"]
        assert isinstance(file, web.FileField)
        refuses_after = self.refuses_after
        if refuses_after is not None and len(self.pieces) >= refuses_after:
            return web.json_response({"code": "111111", "success": False})
        self.pieces.append(
            {name: str(value) for name, value in form.items() if name != "File"}
        )
        self.pieces[-1]["name"] = file.filename
        self.received += file.file.read()
        if self.halting:
            halting = web.StreamResponse()
            await halting.prepare(request)
            await halting.write(b'{"code": "000000", ')
            await asyncio.sleep(0.05)
            await halting.write(b'"success": true}')
            return halting
        return web.Response(
            text=self.answer or '{"code": "000000", "success": true}',
            status=self.answer_status,
            headers=self.answer_headers,
        )
