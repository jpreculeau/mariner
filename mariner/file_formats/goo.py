"""The ``.goo`` format of ELEGOO, which its networked printers print.

Written from the description of the format that ELEGOO publishes (V1.2,
https://github.com/elegooofficial/GOO), with none of its text or code, and
checked against the files UVtools makes. The goo library of Connor Slade was
read as well, for what the description leaves open: it is under the MIT
license, Copyright (c) 2024 Connor Slade (https://github.com/connorslade/goo).

Numbers are big-endian. Everything before the layers has a fixed place, the
two previews included. The layers have no table: each has a head of its own
that says how long it is, and the next one follows. So they are gone through
from the first, a few bytes read for each and the rest passed over.

A layer ends with a sum of its bytes, which tells whether it is whole.
"""

import os
import pathlib
import struct
from dataclasses import dataclass
from typing import BinaryIO, Iterator, NamedTuple, Tuple

import png
from typedstruct import BigEndianStruct, StructType, struct_field

from mariner.file_formats import SlicedModelFile
from mariner.file_formats.reading import (
    MalformedFile,
    check_layer_count,
    read_bytes,
    read_struct,
    size_of,
)

_MAGIC = b"\x07\x00\x00\x00DLP\x00"
_DELIMITER = b"\r\n"
_PREVIEW_SIDE = 290
_PREVIEW_BYTES: int = 2 * _PREVIEW_SIDE * _PREVIEW_SIDE
_MM3_IN_ML = 1000

# Of a layer: how it is to be exposed and moved, which is not read, then the
# delimiter, how long its picture is, and the byte every picture begins with.
_LAYER_HEAD = struct.Struct(">64x2sIB")
_PICTURE_BEGINS = 0x55
# With the byte it begins with and its sum, and the delimiter after it.
SHORTEST_LAYER: int = _LAYER_HEAD.size + 1 + len(_DELIMITER)


@dataclass(frozen=True)
class GooOpening(BigEndianStruct):
    version: bytes = struct_field("4s", bytes)
    magic: bytes = struct_field("8s", bytes)
    software: bytes = struct_field("32s", bytes)
    software_version: bytes = struct_field("24s", bytes)
    file_time: bytes = struct_field("24s", bytes)
    printer_name: bytes = struct_field("32s", bytes)
    printer_type: bytes = struct_field("32s", bytes)
    resin_profile: bytes = struct_field("32s", bytes)
    anti_alias_level: int = StructType.uint16()
    grey_level: int = StructType.uint16()
    blur_level: int = StructType.uint16()


# The small preview, of 116 points a side, comes first.
_PREVIEW_AT: int = GooOpening.get_size() + 2 * 116 * 116 + len(_DELIMITER)
_SETTINGS_AT: int = _PREVIEW_AT + _PREVIEW_BYTES + len(_DELIMITER)


@dataclass(frozen=True)
class GooSettings(BigEndianStruct):
    layer_count: int = StructType.uint32()
    resolution_x: int = StructType.uint16()
    resolution_y: int = StructType.uint16()
    mirrored: bytes = struct_field("2s", bytes)
    bed_size_x_mm: float = StructType.float32()
    bed_size_y_mm: float = StructType.float32()
    bed_size_z_mm: float = StructType.float32()
    layer_height_mm: float = StructType.float32()
    layer_exposure: float = StructType.float32()
    # The light off time and the waits: a choice between them, 7 numbers.
    waits: bytes = struct_field("29s", bytes)
    bottom_exposure: float = StructType.float32()
    bottom_count: int = StructType.uint32()
    # How far and how fast the plate goes, 16 numbers.
    moves: bytes = struct_field("64s", bytes)
    # The power of the light, and whether each layer has settings of its own.
    light: bytes = struct_field("5s", bytes)
    print_time: int = StructType.uint32()
    volume_mm3: float = StructType.float32()
    weight_gr: float = StructType.float32()
    price: bytes = struct_field("12s", bytes)
    layers_offset: int = StructType.uint32()
    # Greys go from 0 to 255, or to 15 where this is 0.
    full_greys: int = StructType.unsigned_char()
    transition_layers: int = StructType.uint16()


class Stored(NamedTuple):
    """Where the runs of a layer are, with the sum that comes right after."""

    offset: int
    length: int


def read_settings(file: BinaryIO) -> GooSettings:
    settings = read_struct(file, GooSettings, _SETTINGS_AT, "header")
    if settings.layers_offset < _SETTINGS_AT + GooSettings.get_size():
        raise MalformedFile("the layers begin within the header")
    check_layer_count(
        file, settings.layer_count, settings.layers_offset, SHORTEST_LAYER
    )
    return settings


def layers(file: BinaryIO, settings: GooSettings) -> Iterator[Stored]:
    """Each layer, in order, found from the one before.

    Read past what the file object keeps: it would take some thousand bytes
    from the card for each of the few needed.
    """
    size = size_of(file)
    at = settings.layers_offset
    for number in range(1, settings.layer_count + 1):
        which = f"layer {number} of {settings.layer_count}"
        head = os.pread(file.fileno(), _LAYER_HEAD.size, at)
        if len(head) < _LAYER_HEAD.size:
            raise MalformedFile(
                f"{which} lies outside the file: the file is incomplete"
            )
        delimiter, length, begins = _LAYER_HEAD.unpack(head)
        if delimiter != _DELIMITER or length < 2 or begins != _PICTURE_BEGINS:
            raise MalformedFile(f"{which} is not where the one before it ends")
        stored = Stored(at + _LAYER_HEAD.size, length - 1)
        at = _end_of(stored)
        if at > size:
            raise MalformedFile(
                f"{which} lies outside the file: the file is incomplete"
            )
        yield stored


def _end_of(stored: Stored) -> int:
    return stored.offset + stored.length + len(_DELIMITER)


def is_whole(total: int) -> bool:
    """Whether a layer is as it was written, from the total of the bytes of a
    ``Stored``: its last byte makes up what the others lack."""
    return total & 0xFF == 0xFF


def runs(data: bytes, full_greys: bool = True) -> Iterator[Tuple[int, int]]:
    """The (brightness, length) runs *data* stores, one after the other.

    A brightness is given from 0 to 127, as in a ``.ctb`` file, and is above 0
    as soon as there is any light.
    """
    shades = 0x100 if full_greys else 0x10
    position = 0
    size = len(data)
    shade = 0
    try:
        while position < size:
            code = data[position]
            position += 1
            kind = code >> 6
            length = code & 0x0F
            if kind == 0b10:
                # So much lighter or darker than the run before.
                shade += -length if code & 0x20 else length
                if not 0 <= shade <= 0xFF:
                    raise MalformedFile("a layer is brighter or darker than can be")
                length = 1
                if code & 0x10:
                    length = data[position]
                    position += 1
            else:
                if kind == 0b01:
                    shade = data[position]
                    position += 1
                else:
                    shade = 0xFF if kind else 0
                for shift in range(8 * (code >> 4 & 0b11) - 4, 0, -8):
                    length |= data[position] << shift
                    position += 1
            if length:
                yield min(0x7F, shade * 0x80 // shades or int(shade > 0)), length
    except IndexError:
        raise MalformedFile("a layer is cut short") from None


def _text(stored: bytes) -> str:
    return stored.split(b"\0", 1)[0].decode("utf-8", errors="replace").strip()


def _read_opening(file: BinaryIO) -> GooOpening:
    opening = read_struct(file, GooOpening, 0, "header")
    if opening.magic != _MAGIC:
        raise MalformedFile("the file does not begin as a .goo file does")
    return opening


class GooFile(SlicedModelFile):
    @classmethod
    def read(cls, path: pathlib.Path) -> "GooFile":
        with open(path, "rb") as file:
            opening = _read_opening(file)
            settings = read_settings(file)
            return cls(
                filename=path.name,
                bed_size_mm=(
                    round(settings.bed_size_x_mm, 4),
                    round(settings.bed_size_y_mm, 4),
                    round(settings.bed_size_z_mm, 4),
                ),
                height_mm=settings.layer_height_mm * settings.layer_count,
                layer_height_mm=settings.layer_height_mm,
                layer_count=settings.layer_count,
                resolution=(settings.resolution_x, settings.resolution_y),
                print_time_secs=settings.print_time,
                end_byte_offset_by_layer=[
                    _end_of(stored) for stored in layers(file, settings)
                ],
                slicer_version=_text(opening.software_version),
                printer_name=_text(opening.printer_name),
                volume_ml=settings.volume_mm3 / _MM3_IN_ML,
                weight_g=settings.weight_gr,
                exposure_secs=settings.layer_exposure,
                bottom_exposure_secs=settings.bottom_exposure,
                bottom_layers=settings.bottom_count,
            )

    @classmethod
    def read_preview(cls, path: pathlib.Path) -> png.Image:
        with open(path, "rb") as file:
            _read_opening(file)
            data = read_bytes(file, _PREVIEW_AT, _PREVIEW_BYTES, "preview")
        side = _PREVIEW_SIDE
        points = struct.unpack(f">{side * side}H", data)
        colors = bytearray(3 * len(points))
        # Of the six bits of green, the five that a picture of this kind takes.
        for color, shift in enumerate((11, 6, 0)):
            colors[color::3] = bytes(point >> shift & 0x1F for point in points)
        view = memoryview(colors)
        return png.from_array(
            [view[start:][: 3 * side] for start in range(0, len(colors), 3 * side)],
            "RGB;5",
            info={"width": side, "height": side},
        )
