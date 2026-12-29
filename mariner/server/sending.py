"""Sending a file to a printer that prints from its own memory, then starting it.

It takes minutes: whoever asked for the print is answered at once, and the page
shows how far it is. One file at a time. The print is started once, when the
whole file is there and the printer still says that it is at rest: otherwise
nothing moves, and that is said. A Meepearl that starts again starts no print.
"""

import logging
import secrets
import threading
import time
from pathlib import Path
from typing import Any, Callable, Dict, NamedTuple, Optional

from mariner.exceptions import CommandNotSent, FileNotSelected, PrintAlreadyRunning
from mariner.server import home_assistant
from mariner.server.files import NotPrintable
from mariner.server.links import NotSent

logger: logging.Logger = logging.getLogger(__name__)

GIVEN_UP = "given_up"


class NotAsItWas(Exception):
    """The file is another one, or the printer does not say it is at rest."""

    def __init__(self, why: str) -> None:
        super().__init__(why)
        self.why = why


# Sends the file, asking after each step whether to go on.
Send = Callable[[Path, Callable[[int, int], bool]], None]
# Given why the print did not start, or None once it has.
Over = Callable[[Optional[str]], None]

# Once it has the file, the printer may take a while to check it.
READY_WITHIN_SECS = 120.0
READY_EVERY_SECS = 1.0


class _Sending:
    def __init__(self, name: str, path: Path, asked_as: Optional[str]) -> None:
        self.id: str = asked_as or secrets.token_hex(8)
        self.name: str = name
        self.path: Path = path
        self.sent = 0
        self.size: int = path.stat().st_size
        self.given_up = False
        # About to be started: it is too late to give up.
        self.starting = False


class _Ended(NamedTuple):
    id: str
    file: str
    why: str


_lock = threading.Lock()
_current: Optional[_Sending] = None
_ended: Optional[_Ended] = None
# The file sent last, as Meepearl names it: the printer leaves out its folder.
_last_name = ""


def last_name() -> str:
    return _last_name


def path_under_way() -> Optional[Path]:
    """The file being sent, or about to be started, if there is one."""
    current = _current
    return None if current is None else current.path


def begin(
    name: str,
    path: Path,
    send: Send,
    is_ready: Callable[[], bool],
    start: Callable[[], object],
    when_over: Optional[Over] = None,
    asked_as: Optional[str] = None,
) -> None:
    """Have *send* carry the file at *path* over, and *start* it once *is_ready*.

    *start* is to call ``commit`` first, when nothing can come in between any
    more. How it went is said to *when_over*; without one, it is said here.
    *asked_as* is the id whoever asked knows it by, if they have one already.
    Raises PrintAlreadyRunning if another file is being sent.
    """
    global _current, _ended, _last_name
    with _lock:
        if _current is not None:
            raise PrintAlreadyRunning()
        sending: _Sending = _Sending(name, path, asked_as)
        _current = sending
        _ended = None
        _last_name = name

    def carry_over() -> None:
        why: Optional[str] = None
        try:
            send(path, lambda sent, size: _told(sending, sent, size))
            _wait_until(is_ready, sending)
            start()
        except Exception as error:
            why = _why_not(error)
        _over(sending, why, when_over)

    threading.Thread(target=carry_over, name="file-sender", daemon=True).start()


def _told(sending: _Sending, sent: int, size: int) -> bool:
    sending.sent, sending.size = sent, size
    return not sending.given_up


def _wait_until(is_ready: Callable[[], bool], sending: _Sending) -> None:
    gives_up_at = time.monotonic() + READY_WITHIN_SECS
    while not is_ready():
        if time.monotonic() >= gives_up_at:
            raise NotAsItWas("printer_silent")
        time.sleep(READY_EVERY_SECS)
        if sending.given_up:
            raise NotSent()


def commit() -> None:
    """The print is about to be started. Raises NotSent if it was given up."""
    with _lock:
        if _current is not None:
            if _current.given_up:
                raise NotSent()
            _current.starting = True


def _over(sending: _Sending, why: Optional[str], when_over: Optional[Over]) -> None:
    global _current, _ended
    with _lock:
        _current = None
        if why is not None and not sending.given_up and when_over is None:
            _ended = _Ended(sending.id, sending.name, why)
    if sending.given_up:
        why = GIVEN_UP
        logger.info("%r is not printed: whoever asked gave up", sending.name)
    if when_over is not None:
        when_over(why)
    elif why not in (None, GIVEN_UP):
        logger.warning("%r was sent but not printed: %s", sending.name, why)
        home_assistant.tell(home_assistant.Event.PRINT_NOT_LAUNCHED, sending.name)


def _why_not(error: Exception) -> str:
    if isinstance(error, NotSent):
        return "not_sent"
    if isinstance(error, NotAsItWas):
        return error.why
    if isinstance(error, PrintAlreadyRunning):
        return "printing"
    if isinstance(error, (ValueError, NotPrintable)):
        return "file_changed"
    if isinstance(error, (FileNotSelected, CommandNotSent)):
        return "failed"
    logger.warning("A print may have started: %s", type(error).__name__)
    return "unsure"


def give_up() -> bool:
    """Give up what is being sent, whichever it is. Whether there was one, that
    was not about to be started."""
    with _lock:
        if _current is None or _current.starting:
            return False
        _current.given_up = True
        return True


def cancel(wanted: object) -> bool:
    """Give up sending *wanted*, or stop saying how it ended. Whether it was
    there to be given up."""
    global _ended
    if _ended is not None and _ended.id == wanted:
        _ended = None
        return True
    current = _current
    return current is not None and current.id == wanted and give_up()


def forget_ended() -> None:
    """Say no more of how the last one ended: something else is under way."""
    global _ended
    with _lock:
        _ended = None


def is_starting(wanted: object) -> bool:
    """Whether *wanted* is about to be started: too late to give it up."""
    current = _current
    return current is not None and current.id == wanted and current.starting


def shown() -> Dict[str, Any]:
    current, ended = _current, _ended
    if current is not None and current.given_up:
        # It is over for whoever gave it up, if not yet for the printer.
        current = None
    return {
        "sending": current
        and {
            "id": current.id,
            "file": current.name,
            "sent": current.sent,
            "size": current.size,
        },
        "ended": ended and ended._asdict(),
    }


def forget_everything() -> None:
    """For tests to start from a clean slate."""
    global _current, _ended, _last_name
    with _lock:
        _current = _ended = None
        _last_name = ""
