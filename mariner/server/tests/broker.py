"""An MQTT broker as small as can be, for tests: it keeps what it is told."""

import socket
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Tuple
from unittest import TestCase


class Broker:
    """Listens on this computer for as long as a test runs."""

    def __init__(self, test: TestCase) -> None:
        self.said: List[Tuple[str, str, bool]] = []
        # What a newcomer would be told.
        self.kept: Dict[str, str] = {}
        self.names: List[str] = []
        self.users: List[Tuple[Optional[str], Optional[str]]] = []
        self.left = 0
        # What it answers to whoever comes: 0 to let them in, None for nothing.
        self.answer: Optional[int] = 0
        # Whether it no longer says what it got.
        self.deaf = False
        # Whether it hangs up on whoever comes, or on whoever says something.
        self.hangs_up = ""
        self._open: List[socket.socket] = []
        self._listening: socket.socket = socket.create_server(("127.0.0.1", 0))
        self.port: int = self._listening.getsockname()[1]
        test.addCleanup(self._close)
        threading.Thread(target=self._listen, daemon=True).start()

    def _close(self) -> None:
        self._listening.close()
        self.cut()

    def cut(self) -> None:
        """As if the network went."""
        for one in self._open:
            try:
                one.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
        self._open.clear()

    def _listen(self) -> None:
        while True:
            try:
                there, _ = self._listening.accept()
            except OSError:
                return
            self._open.append(there)
            threading.Thread(target=self._talk, args=(there,), daemon=True).start()

    def _talk(self, there: socket.socket) -> None:
        will: Optional[Tuple[str, str]] = None
        try:
            with there, there.makefile("rb") as stream:
                while True:
                    kind, body = self._packet(stream)
                    if kind >> 4 == 1:
                        will = self._comes(body)
                        if self.hangs_up == "at once":
                            return
                        if self.answer != 0:
                            # Only of who is let in.
                            will = None
                        if self.answer is not None:
                            there.sendall(bytes([0x20, 2, 0, self.answer]))
                    elif kind >> 4 == 3:
                        if self.hangs_up == "when told":
                            raise EOFError
                        topic, rest = _text(body)
                        number = b""
                        if kind & 0x06:
                            number, rest = rest[:2], rest[2:]
                        # Kept, then said to be: whoever is told looks at once.
                        self._take(topic, rest.decode(), bool(kind & 1))
                        if number and not self.deaf:
                            there.sendall(b"\x40\x02" + number)
                    elif kind >> 4 == 12:
                        there.sendall(b"\xd0\x00")
                    elif kind >> 4 == 14:
                        self.left += 1
                        return
        except (OSError, EOFError):
            if will is not None:
                self._take(*will, True)

    def _packet(self, stream: Any) -> Tuple[int, bytes]:
        kind = stream.read(1)
        if not kind:
            raise EOFError
        length = shift = 0
        while True:
            more = stream.read(1)[0]
            length |= (more & 0x7F) << shift
            shift += 7
            if not more & 0x80:
                return kind[0], stream.read(length)

    def _comes(self, body: bytes) -> Optional[Tuple[str, str]]:
        _, rest = _text(body)
        flags, rest = rest[1], rest[4:]
        name, rest = _text(rest)
        self.names.append(name)
        will = None
        if flags & 0x04:
            topic, rest = _text(rest)
            words, rest = _text(rest)
            will = (topic, words)
        user = password = None
        if flags & 0x80:
            user, rest = _text(rest)
        if flags & 0x40:
            password, rest = _text(rest)
        self.users.append((user, password))
        return will

    def _take(self, topic: str, words: str, kept: bool) -> None:
        self.said.append((topic, words, kept))
        if kept and words:
            self.kept[topic] = words
        elif kept:
            self.kept.pop(topic, None)


def _text(body: bytes) -> Tuple[str, bytes]:
    length = int.from_bytes(body[:2], "big")
    rest = body[2:]
    return rest[:length].decode(), rest[length:]


def until(true: Callable[[], object], secs: float = 5.0) -> None:
    """Wait for what another thread does."""
    end = time.monotonic() + secs
    while not true():
        if time.monotonic() > end:
            raise AssertionError("it did not happen")
        time.sleep(0.01)
