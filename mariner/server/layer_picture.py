"""The picture of the layer being printed, as the screen of the printer lights it.

It is read from the file, made small, and drawn once for whoever asks. Drawing
takes from a tenth of a second to more than one on a small board, which has a
print to follow meanwhile: one is drawn at a time, never two for the same
layer, and rests come in between, several times as long as the drawing took.
Whoever asks during a rest is told to ask later, and keeps the picture before.
"""

import io
import threading
import time
from pathlib import Path
from typing import NamedTuple, Optional

import png

from mariner.file_formats.layers import LayerReader

# On the longer side: twice what a phone shows it at.
SIDE = 640
# Drawing takes a fifth of the time at most.
_RESTS = 4.0


class Later(Exception):
    """Another one is being drawn, or was just now."""


class _Drawn(NamedTuple):
    path: Path
    date: int
    size: int
    number: int
    picture: bytes


_drawing = threading.Lock()
# Both are changed by whoever holds ``_drawing``.
_last: Optional[_Drawn] = None
_rests_until = 0.0


def draw(path: Path, number: int) -> bytes:
    """The PNG of the layer *number* of the file, the first being 0.

    Raises Later, IndexError where there is no such layer, UnreadableLayers or
    MalformedFile where it cannot be read, and OSError.
    """
    global _last, _rests_until
    there = path.stat()
    asked = (path, there.st_mtime_ns, there.st_size, number)
    last = _last
    if last is not None and last[:4] == asked:
        return last.picture
    if not _drawing.acquire(blocking=False):
        raise Later()
    try:
        if time.monotonic() < _rests_until:
            raise Later()
        began = time.monotonic()
        try:
            with open(path, "rb") as file:
                picture = _drawn(file, path, number)
        finally:
            took = time.monotonic() - began
            _rests_until = began + took * (1 + _RESTS)
        _last = _Drawn(*asked, picture)
        return picture
    finally:
        _drawing.release()


def _drawn(file: io.BufferedReader, path: Path, number: int) -> bytes:
    width, rows = LayerReader(file, path).picture(number, SIDE)
    out = io.BytesIO()
    png.Writer(width, len(rows), greyscale=True, compression=1).write(out, rows)
    return out.getvalue()


def forget() -> None:
    global _last, _rests_until
    _last, _rests_until = None, 0.0
