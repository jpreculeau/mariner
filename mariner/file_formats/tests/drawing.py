"""Small ``.ctb`` files drawn for a test: what each layer holds is known."""

import dataclasses
import functools
import struct
from typing import Any, List, Sequence, Tuple, Type

from typedstruct import Struct

from mariner.file_formats.ctb import CTBHeader, CTBLayerDef

# Left, top, right, bottom, in points; the last two are not included.
Box = Tuple[int, int, int, int]

WIDTH = 400
HEIGHT = 300
# Of a millimetre: a support of a square millimetre is ten points a side.
POINT_MM = 0.1


def _packed(struct_type: Type[Struct], **values: Any) -> bytes:
    fields = dataclasses.fields(struct_type)  # type: ignore[arg-type]
    layout = struct_type.FORMAT_PREFIX + "".join(f.metadata["format"] for f in fields)
    return struct.pack(layout, *(values.get(field.name, 0) for field in fields))


def run(brightness: int, length: int) -> bytes:
    """*length* points alike, the way the file format stores them."""
    if length == 1:
        return bytes((brightness,))
    if length < 0x80:
        return bytes((brightness | 0x80, length))
    if length < 0x4000:
        return bytes((brightness | 0x80, 0x80 | length >> 8, length & 0xFF))
    return bytes(
        (brightness | 0x80, 0xC0 | length >> 16, length >> 8 & 0xFF, length & 0xFF)
    )


def draw(boxes: Sequence[Box], brightness: int = 0x7F) -> bytes:
    return _drawn(tuple(boxes), brightness)


@functools.lru_cache(maxsize=64)
def _drawn(boxes: Tuple[Box, ...], brightness: int) -> bytes:
    points = bytearray(WIDTH * HEIGHT)
    for left, top, right, bottom in boxes:
        for row in range(top, bottom):
            for at in range(row * WIDTH + left, row * WIDTH + right):
                points[at] = brightness
    data = bytearray()
    since = 0
    for at in range(1, len(points) + 1):
        if at == len(points) or points[at] != points[since]:
            data += run(points[since], at - since)
            since = at
    return bytes(data)


def ctb_file(layers: Sequence[bytes], bottom_count: int = 3, **header: Any) -> bytes:
    """A ``.ctb`` file of *layers*, each as ``draw`` gives it."""
    table = CTBHeader.get_size()
    at = table + len(layers) * CTBLayerDef.get_size()
    entries: List[bytes] = []
    for layer in layers:
        entries.append(_packed(CTBLayerDef, image_offset=at, image_length=len(layer)))
        at += len(layer)
    values = {
        "magic": 0x12FD0086,
        "version": 3,
        "bed_size_x_mm": WIDTH * POINT_MM,
        "bed_size_y_mm": HEIGHT * POINT_MM,
        "bed_size_z_mm": 100.0,
        "height_mm": len(layers) * 0.05,
        "layer_height_mm": 0.05,
        "bottom_count": bottom_count,
        "resolution_x": WIDTH,
        "resolution_y": HEIGHT,
        "layer_defs_offset": table,
        "layer_count": len(layers),
        "print_time": 10 * len(layers),
        **header,
    }
    return _packed(CTBHeader, **values) + b"".join(entries) + b"".join(layers)
