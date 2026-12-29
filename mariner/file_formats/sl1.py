"""The ``.sl1`` format: a zip archive, with one PNG picture a layer.

It is what printers made by Prusa print, and those that run Odyssey. Beside
the layers, ``config.ini`` says how to expose them; ``prusaslicer.ini`` holds
all the settings of the slicer, among them the screen. The latter is left out
by some slicers: what only it tells is then not known, and reads as 0.
"""

import os
import pathlib
import re
import struct
import zipfile
import zlib
from typing import IO, BinaryIO, Dict, List, Tuple

import png

from mariner.file_formats import SlicedModelFile
from mariner.file_formats.reading import (
    MAX_LAYER_COUNT,
    MAX_PREVIEW_POINTS,
    MAX_PREVIEW_SIDE,
    MalformedFile,
    size_of,
)

# A few hundred lines; the settings of the slicer are some hundred kilobytes
# where they hold the shape of a bed.
MAX_SETTINGS_BYTES = 1_000_000
MAX_PREVIEW_BYTES = 4_000_000
# An entry of the table of an archive takes some 60 bytes.
MAX_TABLE_BYTES: int = 100 * MAX_LAYER_COUNT
# Besides the layers: the settings, the previews.
MAX_ENTRIES: int = MAX_LAYER_COUNT + 100
# What slicers write. Unpacked by the others, a kilobyte can fill the memory
# before the first byte of it is given.
_PACKED_AS: Tuple[int, int] = (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)

# Of anything told in a number: a year in seconds, and more.
_MOST = 1e8

_END = struct.Struct("<4s4H2LH")
_END_MAGIC = b"PK\x05\x06"
_ENTRY_MAGIC = b"PK\x01\x02"
_ZIP64_MAGIC = b"PK\x06\x07"
_ZIP64_BYTES = 20
_LONGEST_COMMENT = 0xFFFF
_LINE: re.Pattern[str] = re.compile(r"([A-Za-z0-9_]+) *= *(.*)")
_PNG_HEADER = struct.Struct(">8sL4s2L")
_PNG_INTERLACED_AT = 28
_PNG_MAGIC = b"\x89PNG\r\n\x1a\n"

# What reading a damaged archive raises, or one packed in an odd way.
_ZIP_ERRORS = (
    zipfile.BadZipFile,
    zlib.error,
    EOFError,
    NotImplementedError,
    OSError,
    RuntimeError,
    ValueError,
)


def _check_table(file: BinaryIO) -> None:
    """Refuse a table of contents too large to be read, before it is."""
    size = size_of(file)
    start = max(0, size - _END.size - _LONGEST_COMMENT - _ZIP64_BYTES)
    file.seek(start)
    tail = file.read()
    at = tail.rfind(_END_MAGIC)
    if at < 0 or len(tail) - at < _END.size:
        raise MalformedFile("the file is not a whole archive")
    table_bytes = _END.unpack_from(tail, at)[5]
    # Told elsewhere, for an archive of four gigabytes or of more layers than
    # are printed: what is said here would not be what is read.
    told_elsewhere = tail.startswith(_ZIP64_MAGIC, max(0, at - _ZIP64_BYTES))
    if told_elsewhere or table_bytes > MAX_TABLE_BYTES:
        raise MalformedFile("the table of the archive is too large")
    # How many entries it says is not looked at when it is read: counted.
    file.seek(max(0, start + at - table_bytes))
    if file.read(table_bytes).count(_ENTRY_MAGIC) > MAX_ENTRIES:
        raise MalformedFile("the archive holds too many files")


def _open(archive: zipfile.ZipFile, name: str) -> IO[bytes]:
    if archive.getinfo(name).compress_type not in _PACKED_AS:
        raise MalformedFile(f"{name} is packed in an odd way")
    return archive.open(name)


def _read(archive: zipfile.ZipFile, name: str, most: int) -> bytes:
    """An entry whole, however small it claims to be."""
    with _open(archive, name) as entry:
        data = entry.read(most + 1)
    if len(data) > most:
        raise MalformedFile(f"{name} is too large")
    return data


def _settings(archive: zipfile.ZipFile, name: str) -> Dict[str, str]:
    text = _read(archive, name, MAX_SETTINGS_BYTES).decode("utf-8", errors="replace")
    matches = (_LINE.fullmatch(line.strip()) for line in text.splitlines())
    return {match[1]: match[2].strip() for match in matches if match}


def _number(settings: Dict[str, str], name: str) -> float:
    try:
        number = float(settings.get(name, "0"))
    except ValueError:
        return 0.0
    return number if 0 < number <= _MOST else 0.0


def _picture_size(data: bytes) -> Tuple[int, int]:
    if len(data) < _PNG_HEADER.size:
        raise MalformedFile("a picture is cut short")
    magic, _, kind, width, height = _PNG_HEADER.unpack_from(data)
    if magic != _PNG_MAGIC or kind != b"IHDR":
        raise MalformedFile("a picture is no PNG")
    return width, height


def layer_names(archive: zipfile.ZipFile) -> List[str]:
    """The pictures of the layers, from the first to the last."""
    names = sorted(
        name
        for name in archive.namelist()
        if name.lower().endswith(".png") and "/" not in name
    )
    if not names:
        raise MalformedFile("the file holds no layer")
    return names


class SL1File(SlicedModelFile):
    @classmethod
    def read(cls, path: pathlib.Path) -> "SL1File":
        with open(path, "rb") as file:
            _check_table(file)
            try:
                with zipfile.ZipFile(file) as archive:
                    return cls._from(archive, path)
            except MalformedFile:
                raise
            except KeyError as error:
                raise MalformedFile("config.ini is missing") from error
            except _ZIP_ERRORS as error:
                raise MalformedFile("the archive cannot be read") from error

    @classmethod
    def _from(cls, archive: zipfile.ZipFile, path: pathlib.Path) -> "SL1File":
        told = _settings(archive, "config.ini")
        slicer: Dict[str, str] = {}
        if "prusaslicer.ini" in archive.namelist():
            slicer = _settings(archive, "prusaslicer.ini")
        names = layer_names(archive)
        with _open(archive, names[0]) as first:
            pixels = _picture_size(first.read(_PNG_HEADER.size))
        layer_mm = _number(told, "layerHeight")
        if not layer_mm:
            raise MalformedFile("the file does not say how thick a layer is")
        screen = [_number(slicer, "display_width"), _number(slicer, "display_height")]
        # As the picture lies: the settings may tell the screen on its side.
        if (screen[0] < screen[1]) != (pixels[0] < pixels[1]):
            screen.reverse()
        return cls(
            filename=os.path.basename(path),
            bed_size_mm=(screen[0], screen[1], _number(slicer, "max_print_height")),
            height_mm=layer_mm * len(names),
            layer_height_mm=layer_mm,
            layer_count=len(names),
            resolution=pixels,
            print_time_secs=round(_number(told, "printTime")),
            # Nothing prints it by the byte.
            end_byte_offset_by_layer=(),
            slicer_version=told.get("prusaSlicerVersion", "")[:100],
            printer_name=told.get("printerModel", "")[:100],
            volume_ml=_number(told, "usedMaterial"),
            exposure_secs=_number(told, "expTime"),
            bottom_exposure_secs=_number(told, "expTimeFirst"),
            bottom_layers=round(_number(told, "numFade")),
        )

    @classmethod
    def read_preview(cls, path: pathlib.Path) -> png.Image:
        with open(path, "rb") as file:
            _check_table(file)
            try:
                with zipfile.ZipFile(file) as archive:
                    names = sorted(
                        name
                        for name in archive.namelist()
                        if name.startswith("thumbnail/") and name.endswith(".png")
                    )
                    if not names:
                        raise MalformedFile("the file holds no preview")
                    return _decode(_read(archive, names[0], MAX_PREVIEW_BYTES))
            except MalformedFile:
                raise
            except Exception as error:
                # A damaged picture has what decodes it raise about anything.
                raise MalformedFile("the preview cannot be read") from error


def _without_alpha(row: bytes) -> bytes:
    """A row of RGBA, on black, as the previews of the other formats are."""
    shown = bytearray(len(row) // 4 * 3)
    alphas = row[3::4]
    for color in range(3):
        values = row[color::4]
        if alphas.count(255) != len(alphas):
            values = bytes(value * alpha // 255 for value, alpha in zip(values, alphas))
        shown[color::3] = values
    return bytes(shown)


def _decode(data: bytes) -> png.Image:
    width, height = _picture_size(data)
    if (
        not (0 < width <= MAX_PREVIEW_SIDE and 0 < height <= MAX_PREVIEW_SIDE)
        or width * height > MAX_PREVIEW_POINTS
    ):
        raise MalformedFile(f"the preview claims to be {width} by {height}")
    if len(data) <= _PNG_INTERLACED_AT or data[_PNG_INTERLACED_AT]:
        # No slicer does, and it takes seconds to put in order.
        raise MalformedFile("the preview is interlaced")
    parts = list(png.Reader(bytes=data).chunks())
    if [kind for kind, _ in parts].count(b"IHDR") != 1:
        # What decodes it goes by the last one, and not by the one just read.
        raise MalformedFile("the preview says its size more than once")
    # What decodes it unpacks it whole, whatever its size: seen to before.
    told = png.Reader(bytes=data)
    told.preamble()
    size = height * (told.row_bytes + 1)
    packed = b"".join(content for kind, content in parts if kind == b"IDAT")
    if len(zlib.decompressobj().decompress(packed, size + 1)) != size:
        raise MalformedFile("the preview does not hold what it says")
    _, _, rows, _ = png.Reader(bytes=data).asRGBA8()
    return png.Image(
        [_without_alpha(bytes(row)) for row in rows],
        {
            "width": width,
            "height": height,
            "greyscale": False,
            "alpha": False,
            "bitdepth": 8,
        },
    )
