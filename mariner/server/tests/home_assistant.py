"""A stand-in for Home Assistant, for tests: on this computer alone."""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, List, Optional, Set, Tuple
from unittest import TestCase

TOKEN = "stand-in.token"


class HomeAssistant:
    """Answers as the documented REST API does, and keeps what it was asked."""

    def __init__(self, test: TestCase) -> None:
        # What there is: entities, and the older kind of notify actions.
        self.entities: Set[str] = {"notify.phone", "script.printer"}
        self.actions: Set[str] = {"mobile_app_old"}
        # An answer to give to everything instead.
        self.instead: Optional[Tuple[int, Dict[str, str]]] = None
        self.asked: List[Tuple[str, str, Any]] = []
        self.tokens: List[Optional[str]] = []
        stand_in = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_: Any) -> None:
                pass

            def _serve(self) -> None:
                size = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(size)) if size else None
                stand_in.asked.append((self.command, self.path, body))
                stand_in.tokens.append(self.headers.get("Authorization"))
                status, headers = stand_in._answer(
                    self.path, self.headers.get("Authorization")
                )
                self.send_response(status)
                for name, value in headers.items():
                    self.send_header(name, value)
                self.send_header("Content-Length", "2")
                self.end_headers()
                self.wfile.write(b"{}")

            do_GET = do_POST = _serve

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        # Whoever asked may have hung up before being answered.
        self.server.handle_error = lambda *_: None  # type: ignore[method-assign]
        self.address = f"http://127.0.0.1:{self.server.server_address[1]}"
        serving = threading.Thread(
            target=self.server.serve_forever, args=(0.01,), daemon=True
        )
        serving.start()

        def close() -> None:
            self.server.shutdown()
            self.server.server_close()
            serving.join()

        test.addCleanup(close)

    def _answer(self, path: str, token: Optional[str]) -> Tuple[int, Dict[str, str]]:
        if self.instead is not None:
            return self.instead
        if token != f"Bearer {TOKEN}":
            return 401, {}
        if path.startswith("/api/states/"):
            return (200 if path.split("/")[-1] in self.entities else 404), {}
        if path.startswith("/api/services/notify/"):
            known = self.actions | {"send_message"}
            return (200 if path.split("/")[-1] in known else 400), {}
        return (200 if path in ("/api/", "/api/services/script/turn_on") else 404), {}

    def told(self) -> List[Tuple[str, Any]]:
        """What it was told to do: the path and the body of each."""
        return [(path, body) for method, path, body in self.asked if method == "POST"]
