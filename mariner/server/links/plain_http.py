"""Requests to a printer that speaks HTTP, on the local network.

What answers may be anything: every answer has a longest size and a longest
time, and a redirection is an answer like another, never followed.
"""

import http.client
import json
import os
import secrets
import select
import socket
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, NamedTuple, Optional
from urllib.parse import urlencode

from mariner.exceptions import CommandNotSent, UnexpectedPrinterResponse
from mariner.server.links import NotAPrinterAddress, NotSent, resolve

CONNECT_SECS = 4.0
ANSWER_SECS = 6.0
MOST_BYTES = 1_000_000
PIECE_BYTES = 256 * 1024
# To take a piece, and to see to the whole file once it has it.
PIECE_SECS = 60.0
_TOLD_EVERY_SECS = 0.5

_ERRORS = (OSError, http.client.HTTPException, NotAPrinterAddress)


class Answer(NamedTuple):
    status: int
    body: bytes

    def read(self) -> Dict[str, Any]:
        """What it says, an object. Raises UnexpectedPrinterResponse."""
        try:
            said = json.loads(self.body)
        except (ValueError, RecursionError):
            said = None
        if self.status != 200 or not isinstance(said, dict):
            raise UnexpectedPrinterResponse(f"HTTP {self.status}")
        return said


class Http:
    def __init__(self, address: str, port: int) -> None:
        self._address, self._port = address, port

    @contextmanager
    def _connected(self) -> Iterator[http.client.HTTPConnection]:
        """Raises CommandNotSent if nobody answers."""
        try:
            ip = resolve(self._address)
            connection = http.client.HTTPConnection(ip, self._port, CONNECT_SECS)
            connection.connect()
        except (OSError, NotAPrinterAddress) as error:
            raise CommandNotSent("") from error
        try:
            yield connection
        finally:
            connection.close()

    def ask(self, method: str, path: str, **query: str) -> Answer:
        """Raises CommandNotSent if it was not sent, UnexpectedPrinterResponse
        if whether it was obeyed is not known."""
        with self._connected() as connection:
            try:
                return self._answered(connection, method, path, query)
            except _ERRORS as error:
                raise UnexpectedPrinterResponse(type(error).__name__) from error

    def _answered(
        self,
        connection: http.client.HTTPConnection,
        method: str,
        path: str,
        query: Dict[str, str],
    ) -> Answer:
        with _no_longer_than(connection.sock, ANSWER_SECS):
            connection.request(
                method,
                f"{path}?{urlencode(query)}" if query else path,
                headers={"Accept": "application/json", "Connection": "close"},
            )
            return _whole(connection.getresponse())

    def send(
        self, path: str, field: str, file: Path, told: Callable[[int, int], bool]
    ) -> Answer:
        """Send *file* as a form does, in *field*.

        *told* is given how many bytes went, of how many, again and again, and
        says whether to go on. Raises NotSent.
        """
        if '"' in file.name or "\\" in file.name:
            raise NotSent()
        mark = secrets.token_hex(16)
        head = (
            f"--{mark}\r\n"
            f'Content-Disposition: form-data; name="{field}"; '
            f'filename="{file.name}"\r\n'
            "Content-Type: application/octet-stream\r\n\r\n"
        ).encode()
        tail = f"\r\n--{mark}--\r\n".encode()
        try:
            with open(file, "rb") as opened, self._connected() as connection:
                size = os.fstat(opened.fileno()).st_size
                connection.sock.settimeout(PIECE_SECS)
                connection.putrequest("POST", path)
                connection.putheader(
                    "Content-Type", f"multipart/form-data; boundary={mark}"
                )
                connection.putheader(
                    "Content-Length", str(len(head) + size + len(tail))
                )
                connection.putheader("Connection", "close")
                connection.endheaders(head)
                sent = 0
                while sent < size:
                    piece = opened.read(min(PIECE_BYTES, size - sent))
                    if not piece or not told(sent, size):
                        # Cut short meanwhile, or given up.
                        raise NotSent()
                    connection.send(piece)
                    sent += len(piece)
                connection.send(tail)
                _wait(connection.sock, lambda: told(size, size))
                with _no_longer_than(connection.sock, ANSWER_SECS):
                    return _whole(connection.getresponse())
        except (*_ERRORS, CommandNotSent, UnexpectedPrinterResponse) as error:
            raise NotSent() from error


@contextmanager
def _no_longer_than(sock: socket.socket, secs: float) -> Iterator[None]:
    """However slowly the answer comes: a time for each byte is not enough."""

    is_cut = threading.Event()

    def cut() -> None:
        is_cut.set()
        try:
            sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass

    timer = threading.Timer(secs, cut)
    timer.daemon = True
    timer.start()
    try:
        yield
        if is_cut.is_set():
            # What came may look whole, without a length to hold it to.
            raise TimeoutError()
    finally:
        timer.cancel()


def _wait(sock: socket.socket, goes_on: Callable[[], bool]) -> None:
    """Until there is an answer to read."""
    gives_up_at = time.monotonic() + PIECE_SECS
    while not select.select([sock], [], [], _TOLD_EVERY_SECS)[0]:
        if time.monotonic() >= gives_up_at or not goes_on():
            raise NotSent()


def _whole(response: http.client.HTTPResponse) -> Answer:
    body = response.read(MOST_BYTES + 1)
    if len(body) > MOST_BYTES:
        raise UnexpectedPrinterResponse("too long")
    # Cut short, what is there is no answer.
    left: Optional[int] = response.length
    if left:
        raise UnexpectedPrinterResponse("cut short")
    return Answer(response.status, body)
