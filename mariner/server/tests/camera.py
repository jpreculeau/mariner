"""Stand-ins for cameras, for tests: on this computer alone."""

import stat
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable, Dict, List, Optional
from unittest import TestCase

PICTURE = b"\xff\xd8\xff\xe0 a picture \xff\xd9"


class NetworkCamera:
    """Gives a picture at any path, and keeps what it was asked."""

    def __init__(self, test: TestCase) -> None:
        self.status = 200
        self.headers: Dict[str, str] = {}
        self.picture: bytes = PICTURE
        # What it says of its length, when it is not the truth; nothing if < 0.
        self.length: Optional[int] = None
        self.meanwhile: Callable[[], object] = lambda: None
        # Sends more, while it does something meanwhile.
        self.write: Callable[[bytes], object] = lambda more: None
        self.asked: List[str] = []
        stand_in = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_: object) -> None:
                pass

            def do_GET(self) -> None:
                stand_in.asked.append(self.path)
                self.send_response(stand_in.status)
                for name, value in stand_in.headers.items():
                    self.send_header(name, value)
                length = stand_in.length
                if length is None:
                    length = len(stand_in.picture)
                if length >= 0:
                    self.send_header("Content-Length", str(length))
                self.end_headers()
                self.wfile.write(stand_in.picture)
                stand_in.write = self.wfile.write
                stand_in.meanwhile()

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        self.server.handle_error = lambda *_: None  # type: ignore[method-assign]
        self.address = f"http://127.0.0.1:{self.server.server_address[1]}/now.jpg"
        serving: threading.Thread = threading.Thread(
            target=self.server.serve_forever, args=(0.01,), daemon=True
        )
        serving.start()

        def close() -> None:
            self.server.shutdown()
            self.server.server_close()
            serving.join()

        test.addCleanup(close)


def camera_tool(folder: Path, does: str) -> str:
    """A program that stands in for the camera tool, and does *does*. What it
    was asked is in ``asked``, beside it."""
    tool = folder / "rpicam-still"
    tool.write_text(f'#!/bin/sh\necho "$@" >> "{folder}/asked"\n{does}\n')
    tool.chmod(stat.S_IRWXU)
    return str(tool)
