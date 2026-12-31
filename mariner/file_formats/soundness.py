"""Whether a sliced file is whole inside, beyond what its headers say.

Reading a file (see ``reading``) tells that every layer lies within it. A
transfer that was cut in its middle, or a card that fails, can still leave a
hole there: the file is as long as it should be, and part of it was never
written. And a slicer can leave a layer with nothing on it between two others:
what is above it has nothing to hold on to.

Going through every point of every layer would take a small board an hour. The
file is read once from the first layer to the last, for holes, which is quick;
every layer that takes next to no room is looked at, for one with nothing on
it; and of the others a few, from the first to the last. So damage that is
neither a hole nor in one of these is not found: nothing said does not mean
that all is well.

The layers of a ``.ctb`` file are looked at, no others: of the formats it comes
from, only the holes are looked for. Those of a ``.goo`` file are looked at as
well, and each carries a sum: every one of them is read against it. Of a
``.sl1`` file, every part is read against the sum the file carries for it, and
a layer with nothing on it is not looked for.
"""

import pathlib
import zipfile
import zlib
from typing import Callable, Iterable, NamedTuple, Optional

from mariner.file_formats import SlicedModelFile, goo
from mariner.file_formats.layers import LayerReader, UnreadableLayers
from mariner.file_formats.reading import MalformedFile, size_of
from mariner.file_formats.sl1 import PACKED_AS, SL1File

# No layer holds this many zeros in a row: a long run is written in a few
# bytes. It is the least a drive writes at once.
_HOLE = bytes(4096)
_ACROSS: int = len(_HOLE) - 1
_READ_AT_ONCE: int = 1024 * 1024
# A layer with nothing on it is a run or two.
_NEXT_TO_NOTHING = 64
LAYERS_LOOKED_AT = 16
# The pictures of an archive are packed already: one that unpacks to far more
# than it takes is left alone, for it could go on for days.
_UNPACKED_TIMES = 4
_UNPACKED_ANYWAY: int = 64 * 1024 * 1024

DAMAGED, EMPTY_LAYER = "damaged", "empty_layer"


class Finding(NamedTuple):
    what: str
    # From 1, as a print counts them; None where it is not known which.
    layer: Optional[int]


def find(
    path: pathlib.Path, sliced: SlicedModelFile, rest: Callable[[], None]
) -> Optional[Finding]:
    """What is wrong inside the file at *path*, read as *sliced*; None if
    nothing was found.

    *rest* is called again and again, between two pieces of work: it can take
    its time, and give all of it up by raising.
    """
    if isinstance(sliced, SL1File):
        return _in_archive(path, rest)
    if isinstance(sliced, goo.GooFile):
        return _in_sums(path, rest) or _in_layers(path, rest)
    return _hole(path, sliced, rest) or _in_layers(path, rest)


def _in_archive(path: pathlib.Path, rest: Callable[[], None]) -> Optional[Finding]:
    with open(path, "rb") as file:
        try:
            left = _UNPACKED_ANYWAY + _UNPACKED_TIMES * size_of(file)
            with zipfile.ZipFile(file) as archive:
                for entry in archive.infolist():
                    if entry.compress_type not in PACKED_AS:
                        # No layer, or the file would not have been read.
                        continue
                    with archive.open(entry) as unpacked:
                        # Its sum is checked as its end is read.
                        while piece := unpacked.read(_READ_AT_ONCE):
                            left -= len(piece)
                            if left < 0:
                                return None
                            rest()
                    rest()
        except (NotImplementedError, RuntimeError):
            # A part that is not to be read here, as behind a password.
            return None
        except (zipfile.BadZipFile, zlib.error, EOFError):
            return Finding(DAMAGED, None)
    return None


def _in_sums(path: pathlib.Path, rest: Callable[[], None]) -> Optional[Finding]:
    since_rest = 0
    with open(path, "rb") as file:
        stored = goo.layers(file, goo.read_settings(file))
        for number, (offset, left) in enumerate(stored, start=1):
            total = 0
            file.seek(offset)
            while piece := file.read(min(_READ_AT_ONCE, left)):
                left -= len(piece)
                total += sum(piece)
                # The sum of a layer with a hole is right once in 256 times.
                if _HOLE in piece:
                    return Finding(DAMAGED, number)
                since_rest += len(piece)
                if since_rest >= _READ_AT_ONCE:
                    since_rest = 0
                    rest()
            if not goo.is_whole(total):
                return Finding(DAMAGED, number)
    return None


def _hole(
    path: pathlib.Path, sliced: SlicedModelFile, rest: Callable[[], None]
) -> Optional[Finding]:
    ends = sliced.end_byte_offset_by_layer
    if not ends:
        return None
    # What comes before the layers may hold zeros of its own.
    begin, end = min(ends), max(ends)
    before = b""
    with open(path, "rb") as file:
        file.seek(begin)
        while begin < end:
            read = file.read(min(_READ_AT_ONCE, end - begin))
            if not read:
                break
            at = (before + read).find(_HOLE)
            if at >= 0:
                where = begin - len(before) + at
                return Finding(DAMAGED, 1 + sum(1 for one in ends if one <= where))
            begin += len(read)
            # A hole may lie across two of them.
            before = read[-_ACROSS:]
            rest()
    return None


def _in_layers(path: pathlib.Path, rest: Callable[[], None]) -> Optional[Finding]:
    with open(path, "rb") as file:
        try:
            reader = LayerReader(file, path)
            count = reader.layer_count
            nearly_empty = []
            for number in range(count):
                if reader.stored_bytes(number) <= _NEXT_TO_NOTHING:
                    nearly_empty.append(number)
                if number % 500 == 499:
                    rest()
        except (UnreadableLayers, MalformedFile):
            # Headers that make no sense here: nothing is known of the layers.
            return None
        found = _damaged(reader, _some_of(count), rest)
        return found or _nothing_between(reader, nearly_empty, count, rest)


def _some_of(count: int) -> Iterable[int]:
    if count <= LAYERS_LOOKED_AT:
        return range(count)
    return [
        round(step * (count - 1) / (LAYERS_LOOKED_AT - 1))
        for step in range(LAYERS_LOOKED_AT)
    ]


def _damaged(
    reader: LayerReader, numbers: Iterable[int], rest: Callable[[], None]
) -> Optional[Finding]:
    for number in numbers:
        try:
            reader.lights(number)
        except UnreadableLayers:
            # Too much in it to be gone through here, which is no damage.
            continue
        except MalformedFile:
            return Finding(DAMAGED, number + 1)
        rest()
    return None


def _nothing_between(
    reader: LayerReader,
    nearly_empty: Iterable[int],
    count: int,
    rest: Callable[[], None],
) -> Optional[Finding]:
    """The first layer with nothing on it that has something both under it and
    over it. Some slicers begin or end a file with some, on purpose."""
    empty = set()
    for number in nearly_empty:
        try:
            if not reader.lights(number):
                empty.add(number)
        except UnreadableLayers:
            continue
        except MalformedFile:
            return Finding(DAMAGED, number + 1)
        rest()
    first = next((n for n in range(count) if n not in empty), count)
    last = next((n for n in reversed(range(count)) if n not in empty), -1)
    between = [number for number in sorted(empty) if first < number < last]
    return Finding(EMPTY_LAYER, between[0] + 1) if between else None
