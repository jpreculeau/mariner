"""What the first layers of a sliced file hold: their sections.

A section is one closed patch of cured resin on a layer: a raft is one large
section, a support a small one. They are found without ever building the
picture of a layer, which has millions of points: a layer is stored as runs
of lit points, and working on the runs takes the memory of what is drawn, not
of the screen.

Only the two ``.ctb`` variants are read. Whatever else is asked for, or does
not hold together, raises MalformedFile or UnreadableLayers: nothing is
guessed.
"""

import pathlib
import struct
from itertools import chain
from typing import BinaryIO, Dict, Iterator, List, NamedTuple, Set, Tuple

from mariner.file_formats.ctb import CTBFile, CTBHeader, CTBLayerDef
from mariner.file_formats.ctb_encrypted import (
    CTBEncryptedFile,
    CTBEncryptedLayerDef,
    CTBLayerPointer,
    read_settings,
)
from mariner.file_formats.reading import (
    MalformedFile,
    check_layer_count,
    read_bytes,
    read_struct,
)
from mariner.file_formats.utils import get_file_format

# A layer of supports takes less than a hundred kilobytes. More than this is a
# dense picture, which is no layer of supports.
MAX_LAYER_BYTES = 500_000
# For all the layers read of a file: some minutes of work on a small board.
MAX_BYTES_READ = 24_000_000
MAX_SPANS = 150_000
# The largest screens in use have some 16 000 points a side.
MAX_SCREEN_SIDE = 32_768

# A point is lit from half of its light on: dimmer, it is the soft edge
# anti-aliasing draws around a section, and would join two that do not touch.
_LIT = 0x40


# Of the plain variant. The formats it comes from store layers differently, and
# may be found under its extension.
_CTB_MAGIC = (0x12FD0086, 0x12FD0106)


class UnreadableLayers(ValueError):
    """The layers cannot be looked at: another format, or too much in them."""


class Span(NamedTuple):
    """Lit points next to each other on a row: from ``start`` up to ``end``."""

    row: int
    start: int
    end: int


class Picture(NamedTuple):
    """Rows of one byte a point: dark, 0, or lit, 255."""

    width: int
    rows: List[bytearray]


class Layer(NamedTuple):
    """The lit spans of a layer, and which section each of them is part of."""

    spans: List[Span]
    # For each span, the number of its section, from 0.
    section_of: List[int]
    # For each section, its area in points.
    points: List[int]


def _unmask(data: bytes, seed: int, layer: int) -> bytes:
    """*data* without the mask a ``.ctb`` file lays over the layer *layer*."""
    if not seed:
        return data
    step = (seed * 0x2D83CDAC + 0xD8A83423) & 0xFFFFFFFF
    first = (((layer * 0x1E1530CD + 0xEC3D47CD) & 0xFFFFFFFF) * step) & 0xFFFFFFFF
    count = (len(data) + 3) // 4
    mask = struct.pack(
        f"<{count}I", *((first + i * step) & 0xFFFFFFFF for i in range(count))
    )
    size = len(data)
    return (
        int.from_bytes(data, "little") ^ int.from_bytes(mask[:size], "little")
    ).to_bytes(size, "little")


def _runs(data: bytes) -> Iterator[Tuple[int, int]]:
    """The (brightness, length) runs *data* stores, one after the other."""
    position = 0
    size = len(data)
    try:
        while position < size:
            code = data[position]
            position += 1
            length = 1
            if code & 0x80:
                code &= 0x7F
                head = data[position]
                position += 1
                if head < 0x80:
                    length = head
                else:
                    # The number of leading ones says how many bytes follow.
                    more = 1 if head < 0xC0 else 2 if head < 0xE0 else 3
                    length = head & (0x3F >> (more - 1))
                    for _ in range(more):
                        length = (length << 8) | data[position]
                        position += 1
            if length:
                yield code, length
    except IndexError:
        raise MalformedFile("a layer is cut short") from None


def _spans(data: bytes, width: int, height: int) -> List[Span]:
    spans: List[Span] = []
    position = 0
    # Where the lit points under way began, if any are.
    since = None
    # A last dark run closes what is lit up to the end.
    for brightness, length in chain(_runs(data), ((0, 0),)):
        if brightness >= _LIT:
            if since is None:
                since = position
        elif since is not None:
            if position > width * height:
                raise MalformedFile("a layer does not cover the screen")
            while since < position:
                row, start = divmod(since, width)
                end = min(width, start + position - since)
                spans.append(Span(row, start, end))
                since += end - start
                if len(spans) > MAX_SPANS:
                    raise UnreadableLayers("a layer holds too much")
            since = None
        position += length
    # The mask or the format taken for another gives noise, and noise does
    # not end where the screen does. Some slicers leave out the last point.
    if not 0 <= width * height - position <= 1:
        raise MalformedFile("a layer does not cover the screen")
    return spans


def _lights(data: bytes, width: int, height: int) -> bool:
    """Whether a layer lights anything, however dimly, its runs gone through to
    the end."""
    if not data:
        return False
    position, lit = 0, False
    for brightness, length in _runs(data):
        position += length
        lit = lit or brightness > 0
    if not 0 <= width * height - position <= 1:
        raise MalformedFile("a layer does not cover the screen")
    return lit


def _shrunk(data: bytes, width: int, height: int, step: int) -> Picture:
    """The picture of a layer, *step* times smaller each way.

    A point of it is lit as soon as one of those it stands for is, so that no
    support is too thin to be seen.
    """
    across = (width + step - 1) // step
    rows = [bytearray(across) for _ in range((height + step - 1) // step)]
    position = 0
    for brightness, length in _runs(data):
        begin, position = position, position + length
        if position > width * height:
            raise MalformedFile("a layer does not cover the screen")
        if brightness < _LIT:
            continue
        while begin < position:
            row, start = divmod(begin, width)
            end = min(width, start + position - begin)
            first, last = start // step, (end - 1) // step + 1
            rows[row // step][first:last] = b"\xff" * (last - first)
            begin += end - start
    if width * height - position > 1:
        raise MalformedFile("a layer does not cover the screen")
    return Picture(across, rows)


def _gather(spans: List[Span]) -> Layer:
    """*spans*, in the order of the rows, gathered into those that touch."""
    parent: List[int] = list(range(len(spans)))

    def root(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    above = 0
    for i, span in enumerate(spans):
        # Past those that end before this one, on the row above or further up.
        while above < i and (
            spans[above].row < span.row - 1
            or (spans[above].row == span.row - 1 and spans[above].end <= span.start)
        ):
            above += 1
        j = above
        while j < i and spans[j].row == span.row - 1 and spans[j].start < span.end:
            parent[root(i)] = root(j)
            j += 1
    numbers: Dict[int, int] = {}
    section_of = [numbers.setdefault(root(i), len(numbers)) for i in range(len(spans))]
    points = [0] * len(numbers)
    for span, section in zip(spans, section_of):
        points[section] += span.end - span.start
    return Layer(spans, section_of, points)


def resting_on(layer: Layer, below: Layer) -> List[Set[int]]:
    """For each section of *layer*, the sections of *below* it lies over."""
    under: List[Set[int]] = [set() for _ in layer.points]
    first = 0
    for span, section in zip(layer.spans, layer.section_of):
        while first < len(below.spans) and (
            below.spans[first].row < span.row
            or (
                below.spans[first].row == span.row
                and below.spans[first].end <= span.start
            )
        ):
            first += 1
        i = first
        while (
            i < len(below.spans)
            and below.spans[i].row == span.row
            and below.spans[i].start < span.end
        ):
            under[section].add(below.section_of[i])
            i += 1
    return under


class LayerReader:
    """The layers of an open ``.ctb`` file, read one at a time.

    Layers are numbered from 0, as the file does.
    """

    def __init__(self, file: BinaryIO, path: pathlib.Path) -> None:
        self._file = file
        self._bytes_left: int = MAX_BYTES_READ
        file_format = get_file_format(str(path))
        self._encrypted: bool = file_format is CTBEncryptedFile
        if self._encrypted:
            _, settings = read_settings(file)
            self._seed: int = settings.layer_xor_key
            self._table: int = settings.layer_table_offset
            entry = CTBLayerPointer.get_size()
            self.bottom_count: int = settings.bottom_layer_count
            self.layer_count: int = settings.layer_count
            self._width: int = settings.resolution_x
            self._height: int = settings.resolution_y
            screen_mm2 = settings.display_width * settings.display_height
        elif file_format is CTBFile:
            header = read_struct(file, CTBHeader, 0, "header")
            if header.magic not in _CTB_MAGIC:
                raise UnreadableLayers("only .ctb files are looked into")
            self._seed = header.encryption_seed
            self._table = header.layer_defs_offset
            entry = CTBLayerDef.get_size()
            self.bottom_count = header.bottom_count
            self.layer_count = header.layer_count
            self._width, self._height = header.resolution_x, header.resolution_y
            screen_mm2 = header.bed_size_x_mm * header.bed_size_y_mm
        else:
            raise UnreadableLayers("only .ctb files are looked into")
        check_layer_count(file, self.layer_count, self._table, entry)
        if not (
            0 < self._width <= MAX_SCREEN_SIDE and 0 < self._height <= MAX_SCREEN_SIDE
        ):
            raise MalformedFile(f"the screen is {self._width} by {self._height}")
        # The area of a point of the screen, in square millimetres.
        self.point_mm2: float = screen_mm2 / (self._width * self._height)
        # Also refuses what is not a number.
        if not 0 < self.point_mm2 < 1:
            raise UnreadableLayers("the file does not tell the size of its screen")

    def layer(self, number: int) -> Layer:
        return _gather(_spans(self._stored(number), self._width, self._height))

    def lights(self, number: int) -> bool:
        """Whether the layer lights anything. MalformedFile if it does not
        hold together."""
        return _lights(self._stored(number), self._width, self._height)

    def stored_bytes(self, number: int) -> int:
        """How much the layer takes in the file. It is not read."""
        return self._place_of(number)[1]

    def picture(self, number: int, most: int) -> Picture:
        """What the layer lights, on *most* points a side at most."""
        step = -(-max(self._width, self._height) // most)
        return _shrunk(self._stored(number), self._width, self._height, step)

    def _stored(self, number: int) -> bytes:
        """The runs of a layer, as they were before they were masked."""
        if not 0 <= number < self.layer_count:
            raise IndexError(number)
        offset, length = self._place_of(number)
        if length > MAX_LAYER_BYTES:
            raise UnreadableLayers("a layer holds too much")
        self._bytes_left -= length
        if self._bytes_left < 0:
            raise UnreadableLayers("the layers hold too much")
        data = read_bytes(self._file, offset, length, "layer")
        return _unmask(data, self._seed, number)

    def _place_of(self, number: int) -> Tuple[int, int]:
        if not self._encrypted:
            place = self._table + number * CTBLayerDef.get_size()
            plain = read_struct(self._file, CTBLayerDef, place, "layer table")
            return plain.image_offset, plain.image_length
        place = self._table + number * CTBLayerPointer.get_size()
        pointer = read_struct(self._file, CTBLayerPointer, place, "layer table")
        described = read_struct(
            self._file, CTBEncryptedLayerDef, pointer.layer_offset, "layer"
        )
        if described.encrypted_data_length:
            # Some layers may be encrypted further. No file at hand has any.
            raise UnreadableLayers("a layer is encrypted in a way that is not known")
        return described.layer_def_offset, described.data_length
