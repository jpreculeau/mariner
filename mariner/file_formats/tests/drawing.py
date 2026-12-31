"""Small ``.ctb`` and ``.goo`` files drawn for a test: what each layer holds is
known."""

import dataclasses
import functools
import struct
from typing import Any, List, Sequence, Tuple, Type

from typedstruct import Struct

from mariner.file_formats.ctb import CTBHeader, CTBLayerDef
from mariner.file_formats.goo import GooOpening, GooSettings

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


GOO_LAYERS_AT = 0x2FB95


def goo_run(shade: int, length: int) -> bytes:
    """*length* points alike, of a shade up to 255."""
    kind = {0: 0x00, 0xFF: 0xC0}.get(shade, 0x40)
    more = next(count for count in range(4) if length < 1 << (4 + 8 * count))
    return (
        bytes((kind | more << 4 | length & 0x0F,))
        + (bytes((shade,)) if kind == 0x40 else b"")
        + (length >> 4).to_bytes(more, "big")
    )


def goo_draw(boxes: Sequence[Box], shade: int = 0xFF) -> bytes:
    """As ``draw``, the way a ``.goo`` file stores it."""
    marks = {0}
    for left, top, right, bottom in boxes:
        for row in range(top, bottom):
            marks |= {row * WIDTH + left, row * WIDTH + right}
    data = b""
    for since, until in zip(sorted(marks), [*sorted(marks)[1:], WIDTH * HEIGHT]):
        row, at = divmod(since, WIDTH)
        lit = any(b[0] <= at < b[2] and b[1] <= row < b[3] for b in boxes)
        data += goo_run(shade if lit else 0, until - since)
    return data


def goo_layer(data: bytes, **wrong: Any) -> bytes:
    """A layer with its head, its sum and its end; *wrong* is told instead."""
    values = {
        "delimiter": b"\r\n",
        "length": len(data) + 2,
        "begins": 0x55,
        "total": ~sum(data) & 0xFF,
        **wrong,
    }
    return (
        bytes(64)
        + values["delimiter"]
        + struct.pack(">IB", values["length"], values["begins"])
        + data
        + bytes((values["total"],))
        + b"\r\n"
    )


def goo_file(
    layers: Sequence[bytes], magic: bytes = b"\x07\0\0\0DLP\0", **told: Any
) -> bytes:
    """A ``.goo`` file of *layers*, each as ``goo_layer`` gives it."""
    values = {
        "mirrored": b"",
        "waits": b"",
        "moves": b"",
        "light": b"",
        "price": b"$",
        "layer_count": len(layers),
        "resolution_x": WIDTH,
        "resolution_y": HEIGHT,
        "bed_size_x_mm": WIDTH * POINT_MM,
        "bed_size_y_mm": HEIGHT * POINT_MM,
        "bed_size_z_mm": 100.0,
        "layer_height_mm": 0.05,
        "bottom_count": 3,
        "print_time": 10 * len(layers),
        "layers_offset": GOO_LAYERS_AT,
        "full_greys": 1,
        **told,
    }
    texts = ("software", "file_time", "printer_type", "resin_profile")
    opening = _packed(
        GooOpening,
        version=b"V3.0",
        magic=magic,
        software_version=b"1.2.3",
        printer_name=b"ELEGOO Drawn",
        **dict.fromkeys(texts, b""),
    )
    settings = _packed(GooSettings, **values)
    previews = bytes(GOO_LAYERS_AT - len(opening) - len(settings))
    return opening + previews + settings + b"".join(layers) + b"\0\0\0" + magic
