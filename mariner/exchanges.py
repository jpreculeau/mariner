"""The last words between Meepearl and the printer, kept in memory.

For the diagnostics page, to see why the printer does not answer or refuses
a file. An entry is put into shape when it is noted, so that what is kept
is never a file name, nor a value given to a command: only the verb of the
command, the shape of a file name (its extension when it is one of those
Meepearl reads, its length, whether it is in a folder, whether it is
ASCII) and what the printer said back: in full when it has one of the known
forms that cannot carry a name, otherwise only how it begins, when that is
one of its usual words, and its length.

The steady polls (M4000, M4006) have a short list of their own, so that the
one that comes every few seconds does not push out the command that was
refused. Nothing is written to disk, and nothing here takes a lock or waits:
it is called on the line to the printer, where a print comes first. A
``deque`` with a bound takes an entry at once and drops the oldest.
"""

import itertools
import re
import time
from collections import deque
from typing import Any, Deque, Dict, Iterator, List, Optional, Tuple

from mariner.file_formats.utils import get_file_extension, get_supported_extensions

_STEADY_KEPT = 10
_OTHER_KEPT = 40
_COMMAND_CHARS = 64
_ANSWER_CHARS = 120

# What is asked every few seconds.
_STEADY = ("M4000", "M4006")
# Commands that carry a file name, and commands whose answer repeats one.
_NAMES_A_FILE = ("M23", "M6030")
_ANSWER_NAMES_A_FILE = ("M23", "M6030", "M4006")
# How a reply to one of them opens, when what follows may be a file name.
# Only these words are kept of it, so that a name written after them with no
# mark between is not.
_OPENINGS: re.Pattern[str] = re.compile(
    r"(?:File selected|File opened|ErrN|Error|Er|ok)(?![A-Za-z])"
)
# The whole answers that cannot carry a file name: each is matched in full,
# and a name cannot take any of these shapes.
_NUMBER = r"-?\d+(?:\.\d+)?"
# As "V4.5.0_1.0", "V4.3.4_LCDC" or "V4.5.1_1.1_e25_LCDE1": numbers, then
# short words with a few digits, with no dot after a word, so that no name
# with an extension fits.
FIRMWARE_VERSION: re.Pattern[str] = re.compile(
    r"V\d+(?:\.\d+)*(?:_(?:\d+(?:\.\d+)*|[A-Za-z]{1,5}\d{0,3}))*"
)
_KNOWN_ANSWERS: re.Pattern[str] = re.compile(
    # "ok", alone or with fields such as "B:0/0", "Z:1.500", "N:0".
    rf"ok(?: [A-Za-z]:{_NUMBER}(?:/{_NUMBER})*)*"
    # Printed bytes, and no print.
    r"|SD printing byte \d+/\d+|Not SD printing"
    # The firmware version.
    rf"|ok {FIRMWARE_VERSION.pattern}"
    # Numbered errors, and the one fixed error phrase.
    r"|Err? ?N:\d+|Error:It's not printing now!"
)

Entry = Dict[str, Any]
# Told apart by a number, to put the two lists in order again.
_steady: Deque[Tuple[int, Entry]] = deque(maxlen=_STEADY_KEPT)
_other: Deque[Tuple[int, Entry]] = deque(maxlen=_OTHER_KEPT)
_numbers: Iterator[int] = itertools.count()


def printable(text: str, limit: int) -> str:
    """*text* with all but printable ASCII written out, as ``\\x1b`` or ``\\xe9``.

    At most *limit* characters: an escape is left out whole rather than cut.
    """
    kept: List[str] = []
    length = 0
    for character in text:
        piece = (
            character
            if " " <= character <= "~"
            else character.encode("unicode_escape").decode("ascii")
        )
        length += len(piece)
        if length > limit:
            break
        kept.append(piece)
    return "".join(kept)


def _shape_of(name: str) -> str:
    extension = get_file_extension(name)
    kind = f"file {extension}" if extension in get_supported_extensions() else "file"
    parts = [kind, f"{len(name)} chars"]
    if "/" in name:
        parts.append("in a folder")
    if not name.isascii():
        parts.append("not ASCII")
    return "<" + ", ".join(parts) + ">"


def record(
    command: bytes,
    answer: Optional[str],
    started: float,
    error: Optional[BaseException] = None,
) -> None:
    """Note one exchange, when the answer is in or the line failed.

    *started* is ``time.monotonic()`` from before the command went out.
    *answer* is None for a command that is not answered, such as a reboot.
    """
    verb, _, argument = command.decode("utf-8", errors="replace").partition(" ")
    shown = verb
    if verb in _NAMES_A_FILE:
        shown += " " + _shape_of(argument.lstrip("/").strip("'"))
    said = (answer or "").rstrip("\r\n")
    if said and (verb in _ANSWER_NAMES_A_FILE or not _KNOWN_ANSWERS.fullmatch(said)):
        opening = _OPENINGS.match(said)
        said = f"{opening.group() if opening else ''} ... ({len(said)} chars)"
    if error is not None:
        outcome = f"port_error:{type(error).__name__}"
    elif answer is None:
        outcome = "sent"
    else:
        outcome = "answered" if said else "silent"
    entry: Entry = {
        "at": int(time.time()),
        "command": printable(shown, _COMMAND_CHARS),
        "answer": printable(said, _ANSWER_CHARS),
        "ms": round((time.monotonic() - started) * 1000),
        "outcome": outcome,
    }
    (_steady if verb in _STEADY else _other).append((next(_numbers), entry))


def recent() -> List[Entry]:
    """The exchanges kept, the newest first. They are not to be changed."""
    # A copy of a deque is made without letting go of the interpreter, so
    # nothing is added meanwhile.
    kept = list(_steady) + list(_other)
    return [entry for _, entry in sorted(kept, key=lambda each: -each[0])]


def clear() -> None:
    _steady.clear()
    _other.clear()
