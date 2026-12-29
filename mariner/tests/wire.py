"""A serial line with a board at the far end that answers from a script.

For tests that need to see exactly what goes over the wire: every call the
code makes on the port is kept, in order, in ``ScriptedBoard.calls``.
"""

from collections import deque
from typing import Callable, Deque, List, Optional

from mariner.printer import SerialConnection

# What the board says to a command, without its line end. None: nothing.
Reply = Callable[[str], Optional[str]]


def _ok(command: str) -> Optional[str]:
    return "ok"


class ScriptedBoard:
    def __init__(self, reply: Reply = _ok) -> None:
        self.reply = reply
        self.calls: List[str] = []
        # Raised by the next write, and by every one after it.
        self.write_fails: Optional[Exception] = None
        # Raised when the port is opened.
        self.open_fails: Optional[Exception] = None
        self._rx: Deque[bytes] = deque()

    @property
    def written(self) -> List[str]:
        """The commands sent, without their line end."""
        return [call[6:] for call in self.calls if call.startswith("write ")]

    def connection(self) -> SerialConnection:
        # pyre-ignore[6]: ScriptedPort stands in for serial.Serial
        return SerialConnection(port_factory=lambda: ScriptedPort(self))


class ScriptedPort:
    """The subset of serial.Serial that ChiTuPrinter uses."""

    def __init__(self, board: ScriptedBoard) -> None:
        self._board = board
        self.port: Optional[str] = None
        self._timeout = 0.1

    @property
    def timeout(self) -> float:
        return self._timeout

    @timeout.setter
    def timeout(self, value: float) -> None:
        self._board.calls.append(f"timeout {value}")
        self._timeout = value

    def open(self) -> None:
        if self._board.open_fails is not None:
            raise self._board.open_fails

    def close(self) -> None:
        pass

    @property
    def in_waiting(self) -> int:
        self._board.calls.append("in_waiting")
        return sum(len(line) for line in self._board._rx)

    def reset_input_buffer(self) -> None:
        self._board.calls.append("reset_input_buffer")
        self._board._rx.clear()

    def reset_output_buffer(self) -> None:
        self._board.calls.append("reset_output_buffer")

    def write(self, data: bytes) -> int:
        command = data.decode().strip()
        self._board.calls.append(f"write {command}")
        if self._board.write_fails is not None:
            raise self._board.write_fails
        answer = self._board.reply(command)
        if answer is not None:
            self._board._rx.append((answer + "\r\n").encode())
        return len(data)

    def readline(self) -> bytes:
        self._board.calls.append("readline")
        return self._board._rx.popleft() if self._board._rx else b""

    def read(self, size: int = 1) -> bytes:
        self._board.calls.append("read")
        data = b""
        while self._board._rx and len(data) < size:
            data += self._board._rx.popleft()
        return data
