"""A printer that runs Odyssey, as far as Meepearl speaks to it."""

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, List, Optional
from unittest import TestCase
from urllib.parse import parse_qs, unquote, urlparse

IDLE: Dict[str, Any] = {
    "print_data": None,
    "paused": None,
    "layer": None,
    "physical_state": {"z": 0.0, "z_microns": 0, "curing": False},
    "status": "Idle",
}


def printing(name: str = "stairs.sl1", **changes: Any) -> Dict[str, Any]:
    about = {"name": name, "path": name, "file_size": 10}
    return {
        **IDLE,
        "print_data": {"file_data": about, "layer_count": 3},
        "paused": False,
        "layer": 0,
        "status": "Printing",
        **changes,
    }


class FakeOdyssey:
    def __init__(self, test: TestCase) -> None:
        self.status: Dict[str, Any] = IDLE
        # What it is asked for, but for how it is.
        self.asked: List[str] = []
        self.files: Dict[str, bytes] = {}
        # Whether it begins what it is told to print.
        self.begins = True
        # In the place of any answer: the status, the headers and the body.
        self.answer: Optional[tuple[int, Dict[str, str], bytes]] = None
        # Between two bytes of its answers.
        self.pause_secs = 0.0
        self.loses = 0
        # How many times it does not say clearly that it prints.
        self.unclear = 0
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_: object) -> None:
                pass

            def _answer(self, said: object = None, status: int = 200) -> None:
                headers: Dict[str, str] = {}
                body = b"" if said is None else json.dumps(said).encode()
                if fake.answer is not None:
                    status, headers, body = fake.answer
                self.send_response(status)
                for name, value in {
                    "Content-Length": str(len(body)),
                    **headers,
                }.items():
                    # Without a value, it is not told.
                    if value:
                        self.send_header(name, value)
                self.end_headers()
                try:
                    for byte in body if fake.pause_secs else ():
                        self.wfile.write(bytes([byte]))
                        time.sleep(fake.pause_secs)
                    if not fake.pause_secs:
                        self.wfile.write(body)
                except OSError:
                    pass

            def do_GET(self) -> None:
                path = urlparse(self.path).path
                if path == "/status":
                    if fake.unclear and fake.status is not IDLE:
                        fake.unclear -= 1
                        return self._answer([])
                    return self._answer(fake.status)
                fake.asked.append(path)
                if path == "/version":
                    return self._answer({"version": "1.2.3"})
                name = unquote(path.split("/")[2]) if path.count("/") == 3 else ""
                if name not in fake.files:
                    return self._answer(status=404)
                size = len(fake.files[name])
                self._answer({"file_data": {"name": name, "file_size": size}})

            def do_POST(self) -> None:
                asked = urlparse(self.path)
                fake.asked.append(asked.path)
                length = int(self.headers.get("Content-Length", 0))
                body = self.rfile.read(length)
                if len(body) < length:
                    return
                if asked.path == "/files":
                    mark = self.headers["Content-Type"].split("boundary=")[1]
                    head, rest = body.split(b"\r\n\r\n", 1)
                    name = head.decode().split('filename="')[1].split('"')[0]
                    content = rest[: -len(f"\r\n--{mark}--\r\n")]
                    fake.files[name] = content[: len(content) - fake.loses]
                elif asked.path == "/print/start":
                    name = parse_qs(asked.query)["filename"][0]
                    if name not in fake.files:
                        return self._answer(status=404)
                    if fake.begins:
                        fake.status = printing(name)
                elif asked.path == "/print/cancel":
                    fake.status = IDLE
                elif asked.path in ("/print/pause", "/print/resume"):
                    paused = asked.path.endswith("pause")
                    fake.status = {**fake.status, "paused": paused}
                else:
                    return self._answer(status=404)
                self._answer()

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self._server.daemon_threads = True
        self.port: int = self._server.server_address[1]
        serving: threading.Thread = threading.Thread(
            target=self._server.serve_forever, args=(0.02,)
        )
        serving.start()

        def stop() -> None:
            self._server.shutdown()
            serving.join()
            self._server.server_close()

        test.addCleanup(stop)
