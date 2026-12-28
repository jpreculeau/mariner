"""Requests to a printer that speaks HTTP, on the local network.

What answers may be anything: every answer has a longest size and a longest
time, and a redirection is an answer like another, never followed.
"""

import hashlib
import http.client
import json
import os
import re
import secrets
import select
import socket
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, NamedTuple, Optional, Tuple
from urllib.parse import urlencode

from mariner.exceptions import CommandNotSent, UnexpectedPrinterResponse
from mariner.server.links import NotAPrinterAddress, NotSent, resolve

CONNECT_SECS = 4.0
ANSWER_SECS = 6.0
MOST_BYTES = 1_000_000
PIECE_BYTES: int = 256 * 1024
# To take a piece, and to see to the whole file once it has it.
PIECE_SECS = 60.0
_TOLD_EVERY_SECS = 0.5

# ValueError: the size of a piece that is less than nothing.
_ERRORS = (OSError, http.client.HTTPException, NotAPrinterAddress, ValueError)


_SAID: re.Pattern[str] = re.compile(r'(\w+)=(?:"([^"\r\n]{0,500})"|([^\s",]{1,100}))')


class Answer(NamedTuple):
    status: int
    body: bytes
    # What it asks to be proved, if it does.
    challenge: str = ""

    def read(self) -> Dict[str, Any]:
        """What it says, an object. Raises UnexpectedPrinterResponse."""
        try:
            said = json.loads(self.body)
        except (ValueError, RecursionError):
            said = None
        if self.status != 200 or not isinstance(said, dict):
            raise UnexpectedPrinterResponse(f"HTTP {self.status}")
        return said


class PasswordRefused(UnexpectedPrinterResponse):
    """Or asked for, and there is none."""


class _Challenge:
    """What the printer asked to be proved, for as long as it takes the proof."""

    def __init__(self, asked: str) -> None:
        said = {
            name.lower(): quoted or plain
            for name, quoted, plain in _SAID.findall(asked)
        }
        self.realm: str = said.get("realm", "")
        self.nonce: str = said.get("nonce", "")
        self.opaque: Optional[str] = said.get("opaque")
        self.qop: bool = "auth" in re.split(r"[ ,]+", said.get("qop", ""))
        # Anything else would ask for the password itself, or for more.
        self.is_known: bool = (
            asked.lower().startswith("digest ")
            and bool(self.nonce)
            and said.get("algorithm", "MD5").upper() == "MD5"
        )
        self._uses = 0

    def proof(self, user: str, password: str, method: str, path: str) -> str:
        """That the password is known, for one request, and not what it is."""
        self._uses += 1
        uses, own = f"{self._uses:08x}", secrets.token_hex(8)
        secret = _md5(f"{user}:{self.realm}:{password}")
        what = _md5(f"{method}:{path}")
        between = f"{self.nonce}:{uses}:{own}:auth" if self.qop else self.nonce
        said = {
            "username": user,
            "realm": self.realm,
            "nonce": self.nonce,
            "uri": path,
            "response": _md5(f"{secret}:{between}:{what}"),
        }
        if self.opaque is not None:
            said["opaque"] = self.opaque
        proof = ", ".join(f'{name}="{value}"' for name, value in said.items())
        if self.qop:
            proof += f', qop=auth, nc={uses}, cnonce="{own}"'
        return f"Digest {proof}"


def _md5(text: str) -> str:
    # What the protocol takes; nothing is kept under it.
    return hashlib.md5(text.encode(), usedforsecurity=False).hexdigest()


class Http:
    """*who* is the user and the password, for a printer that asks for them.

    The password is never sent: only the proof that it is known.
    """

    def __init__(
        self, address: str, port: int, who: Optional[Tuple[str, str]] = None
    ) -> None:
        self._address: str = address
        self._port: int = port
        self._who: Optional[Tuple[str, str]] = who
        self._challenge: Optional[_Challenge] = None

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
        path = f"{path}?{urlencode(query)}" if query else path
        answer = self._ask(method, path)
        if answer.status == 401:
            self._challenge = _Challenge(answer.challenge)
            if self._who is None or not self._challenge.is_known:
                self._challenge = None
                raise PasswordRefused("HTTP 401")
            # Not obeyed for want of the proof: asked again, once.
            answer = self._ask(method, path)
            if answer.status == 401:
                raise PasswordRefused("HTTP 401")
        return answer

    def _ask(self, method: str, path: str) -> Answer:
        with self._connected() as connection:
            try:
                with _no_longer_than(connection.sock, ANSWER_SECS):
                    connection.request(
                        method,
                        path,
                        headers={
                            "Accept": "application/json",
                            "Connection": "close",
                            **self._proof(method, path),
                        },
                    )
                    return _whole(connection.getresponse())
            except _ERRORS as error:
                raise UnexpectedPrinterResponse(type(error).__name__) from error

    def _proof(self, method: str, path: str) -> Dict[str, str]:
        if self._who is None or self._challenge is None:
            return {}
        return {"Authorization": self._challenge.proof(*self._who, method, path)}

    def send_form(
        self, path: str, field: str, file: Path, told: Callable[[int, int], bool]
    ) -> Answer:
        """Send *file* as a form does, in *field*. As ``send`` otherwise."""
        if '"' in file.name or "\\" in file.name:
            raise NotSent()
        mark = secrets.token_hex(16)
        head = (
            f"--{mark}\r\n"
            f'Content-Disposition: form-data; name="{field}"; '
            f'filename="{file.name}"\r\n'
            "Content-Type: application/octet-stream\r\n\r\n"
        ).encode()
        return self.send(
            "POST",
            path,
            {"Content-Type": f"multipart/form-data; boundary={mark}"},
            file,
            told,
            head,
            f"\r\n--{mark}--\r\n".encode(),
        )

    def send(
        self,
        method: str,
        path: str,
        headers: Dict[str, str],
        file: Path,
        told: Callable[[int, int], bool],
        head: bytes = b"",
        tail: bytes = b"",
    ) -> Answer:
        """Send *file*, between *head* and *tail*.

        *told* is given how many bytes went, of how many, again and again, and
        says whether to go on. Raises NotSent. Where a password is asked for,
        something else is to have been asked just before.
        """
        try:
            with open(file, "rb") as opened, self._connected() as connection:
                size = os.fstat(opened.fileno()).st_size
                connection.sock.settimeout(PIECE_SECS)
                connection.putrequest(method, path)
                for name, value in {
                    **headers,
                    **self._proof(method, path),
                    "Content-Length": str(len(head) + size + len(tail)),
                    "Connection": "close",
                }.items():
                    connection.putheader(name, value)
                connection.endheaders(head or None)
                sent = 0
                while sent < size:
                    piece = opened.read(min(PIECE_BYTES, size - sent))
                    if not piece or not told(sent, size):
                        # Cut short meanwhile, or given up.
                        raise NotSent()
                    connection.send(piece)
                    sent += len(piece)
                if tail:
                    connection.send(tail)
                _wait(connection.sock, lambda: told(size, size))
                with _no_longer_than(connection.sock, ANSWER_SECS):
                    return _whole(connection.getresponse())
        except (*_ERRORS, CommandNotSent, UnexpectedPrinterResponse) as error:
            raise NotSent() from error


@contextmanager
def _no_longer_than(sock: socket.socket, secs: float) -> Iterator[None]:
    """However slowly the answer comes: a time for each byte is not enough."""

    is_cut: threading.Event = threading.Event()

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
    return Answer(response.status, body, response.headers.get("WWW-Authenticate", ""))
