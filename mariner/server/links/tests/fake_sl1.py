"""A Prusa SL1, as far as Meepearl speaks to it."""

import hashlib
import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, List, Optional
from unittest import TestCase
from urllib.parse import unquote

FILES = "/api/v1/files/local/"
# When it takes each command: it fails at any other time.
_ALLOWED = {
    "pause": ("Printing",),
    "resume": ("Feed me", "Pour in resin"),
    "stop": ("Printing", "Selected", "Pour in resin"),
}


def _md5(text: str) -> str:
    return hashlib.md5(text.encode()).hexdigest()


class FakeSl1:
    def __init__(self, test: TestCase, password: str = "") -> None:
        self.password = password
        self.state = "Ready"
        self.job: Optional[Dict[str, Any]] = None
        self.file: Dict[str, Any] = {"name": "stairs.sl1"}
        # None: a firmware that fails to tell them.
        self.layers: Optional[int] = 3
        # What it was asked for, once let in, and how often it let nobody in.
        self.asked: List[str] = []
        self.shut_out = 0
        self.files: Dict[str, bytes] = {}
        self.overwrites: List[str] = []
        self.begins = True
        self.start_status = 204
        # The numbers of the proofs it took: each is good once.
        self.uses: List[str] = []
        self.ask_for = 'Digest realm="prusa-sl1", nonce="{}", qop="auth"'
        # What came with the requests that were not let in.
        self.seen: List[str] = []
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_: object) -> None:
                pass

            def _answer(self, said: object = None, status: int = 200) -> None:
                body = b"" if said is None else json.dumps(said).encode()
                self.send_response(status)
                if status == 401:
                    self.send_header(
                        "WWW-Authenticate", fake.ask_for.format(f"n0nce{fake.shut_out}")
                    )
                if status != 204:
                    self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body if status != 204 else b"")

            def _is_let_in(self) -> bool:
                if not fake.password:
                    return True
                given = self.headers.get("Authorization", "")
                fake.seen.append(given)
                said = {
                    name: quoted or plain
                    for name, quoted, plain in re.findall(
                        r'(\w+)=(?:"([^"]*)"|([^\s,]+))', given
                    )
                }
                secret = _md5(f"maker:prusa-sl1:{fake.password}")
                what = _md5(f"{self.command}:{self.path}")
                wanted = _md5(
                    f"{secret}:n0nce{fake.shut_out}:{said.get('nc')}"
                    f":{said.get('cnonce')}:auth:{what}"
                )
                good = said.get("response") == wanted and said["uri"] == self.path
                if not good or said["nc"] in fake.uses:
                    # It asks for a proof of its own each time.
                    fake.shut_out += 1
                    fake.uses.clear()
                    return False
                fake.uses.append(said["nc"])
                return True

            def _any(self) -> None:
                size = int(self.headers.get("Content-Length", 0))
                body = self.rfile.read(size)
                if len(body) < size:
                    return
                if not self._is_let_in():
                    return self._answer({}, 401)
                method, path = self.command, self.path
                fake.asked.append(f"{method} {path}")
                name = unquote(path.removeprefix(FILES)) if FILES in path else ""
                if path == "/api/version":
                    self._answer({"firmware": "1.9.0"})
                elif path == "/api/v1/status":
                    told: Dict[str, Any] = {"printer": {"state": fake.state}}
                    self._answer({**told, "job": fake.job} if fake.job else told)
                elif path == "/api/job" and fake.job:
                    if fake.layers is None:
                        return self._answer({"error": "KeyError"}, 500)
                    self._answer({"job": {"file": {"layers": fake.layers}}})
                elif path == "/api/v1/job":
                    self._answer({**(fake.job or {}), "file": fake.file})
                elif name and method == "PUT":
                    fake.overwrites.append(self.headers.get("Overwrite", ""))
                    fake.files[name] = body
                    self._answer({}, 201)
                elif name and name not in fake.files:
                    self._answer({}, 404)
                elif name and method == "GET":
                    self._answer({"name": name, "size": len(fake.files[name])})
                elif name and method == "POST":
                    if fake.begins and fake.start_status == 204:
                        fake.state, fake.job = "Pour in resin", {"id": 7}
                        fake.file = {**fake.file, "name": name}
                    self._answer({}, fake.start_status)
                elif fake.job and path.startswith(f"/api/v1/job/{fake.job['id']}"):
                    what = path.rsplit("/", 1)[-1] if method == "PUT" else "stop"
                    if fake.state not in _ALLOWED[what]:
                        return self._answer({}, 500)
                    if method == "DELETE":
                        fake.state, fake.job = "Stopped", None
                    else:
                        fake.state = "Feed me" if what == "pause" else "Printing"
                    self._answer(status=204)
                else:
                    self._answer({}, 404)

            do_GET = do_PUT = do_POST = do_DELETE = _any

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
