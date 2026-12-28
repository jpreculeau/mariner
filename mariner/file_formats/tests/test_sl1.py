import io
import pathlib
import struct
import tempfile
import zipfile
import zlib
from typing import Dict, List, Optional, Tuple
from unittest import TestCase
from unittest.mock import patch

import png
from pyexpect import expect

from mariner.file_formats.reading import MalformedFile
from mariner.file_formats.sl1 import SL1File

CONFIG = """action = print
jobDir = stairs
expTime = 7.5
expTimeFirst = 35
layerHeight = 0.05
materialName = Some resin
numFade = 10
numFast = 3
printTime = 1234.56
printerModel = SL1
prusaSlicerVersion = PrusaSlicer-2.9.0
usedMaterial = 12.34
"""
SLICER = """; made by a slicer
display_height = 68.04
display_width = 120.96
display_pixels_x = 2560
display_pixels_y = 1440
max_print_height = 150
"""


def picture(width: int, height: int, color: int = 0) -> bytes:
    written = io.BytesIO()
    png.Writer(width, height, greyscale=False, bitdepth=8).write(
        written, [[color] * (3 * width)] * height
    )
    return written.getvalue()


def write_sl1(
    path: pathlib.Path, changes: Optional[Dict[str, Optional[bytes]]] = None
) -> pathlib.Path:
    """A file of three layers, with *changes*: None leaves an entry out."""
    entries: Dict[str, Optional[bytes]] = {
        "config.ini": CONFIG.encode(),
        "prusaslicer.ini": SLICER.encode(),
        # Not in order, as an archive may hold them.
        **{f"stairs0000{n}.png": picture(9, 16) for n in (2, 0, 1)},
        "thumbnail/thumbnail400x400.png": picture(40, 30, 200),
        "thumbnail/thumbnail800x480.png": picture(80, 48, 100),
        **(changes or {}),
    }
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in entries.items():
            if content is not None:
                archive.writestr(name, content)
    return path


class SL1FileTest(TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = pathlib.Path(folder.name) / "stairs.sl1"

    def test_what_it_says(self) -> None:
        read = SL1File.read(write_sl1(self.path))
        expect(read.filename).to_equal("stairs.sl1")
        expect(read.layer_count).to_equal(3)
        expect(read.layer_height_mm).to_equal(0.05)
        expect(read.height_mm).close_to(0.15, max_delta=1e-9)
        expect(read.resolution).to_equal((9, 16))
        # On its side in the settings, turned as the pictures are.
        expect(read.bed_size_mm).to_equal((68.04, 120.96, 150.0))
        expect(read.print_time_secs).to_equal(1235)
        expect(read.volume_ml).to_equal(12.34)
        expect((read.exposure_secs, read.bottom_exposure_secs)).to_equal((7.5, 35.0))
        expect(read.bottom_layers).to_equal(10)
        expect(read.printer_name).to_equal("SL1")
        expect(read.slicer_version).to_equal("PrusaSlicer-2.9.0")

    def test_without_the_settings_of_the_slicer(self) -> None:
        read = SL1File.read(write_sl1(self.path, {"prusaslicer.ini": None}))
        expect(read.bed_size_mm).to_equal((0.0, 0.0, 0.0))
        expect(read.resolution).to_equal((9, 16))

    def test_numbers_that_are_none(self) -> None:
        config = CONFIG.replace("1234.56", "nan").replace("12.34", "-3")
        read = SL1File.read(
            write_sl1(self.path, {"config.ini": config.encode() + b"expTime = x\n"})
        )
        expect((read.print_time_secs, read.volume_ml, read.exposure_secs)).to_equal(
            (0, 0.0, 0.0)
        )

    def test_numbers_beyond_belief(self) -> None:
        config = CONFIG.replace("1234.56", "1e308").replace("= 10", "= 1e300")
        read = SL1File.read(write_sl1(self.path, {"config.ini": config.encode()}))
        expect((read.print_time_secs, read.bottom_layers)).to_equal((0, 0))

    def test_the_preview(self) -> None:
        image = SL1File.read_preview(write_sl1(self.path))
        written = io.BytesIO()
        image.write(written)
        width, height, rows, _ = png.Reader(bytes=written.getvalue()).asRGB8()
        expect((width, height)).to_equal((40, 30))
        expect({point for row in rows for point in row}).to_equal({200})

    def test_what_is_no_such_file(self) -> None:
        no_height = CONFIG.replace("layerHeight", "other").encode()
        each: List[Dict[str, Optional[bytes]]] = [
            {"config.ini": None},
            {"config.ini": no_height},
            {"config.ini": b"a = 1\n" * 200_000},
            {f"stairs0000{n}.png": None for n in range(3)},
            {"stairs00000.png": b"\x89PNG"},
            {"stairs00000.png": b"x" * 100},
        ]
        for changes in each:
            with self.subTest(changes=list(changes)):
                write_sl1(self.path, changes)
                with self.assertRaises(MalformedFile):
                    SL1File.read(self.path)

    def test_no_preview_to_show(self) -> None:
        small, large = (
            "thumbnail/thumbnail400x400.png",
            "thumbnail/thumbnail800x480.png",
        )
        cut = picture(40, 30)[:60]
        # Says it is small, and unpacks to a hundred megabytes.
        packed = zlib.compress(bytes(100_000_000))
        header = struct.pack(">2L5B", 40, 30, 8, 2, 0, 0, 0)
        bomb = b"\x89PNG\r\n\x1a\n" + b"".join(
            struct.pack(">L", len(content))
            + kind
            + content
            + struct.pack(">L", zlib.crc32(kind + content))
            for kind, content in ((b"IHDR", header), (b"IDAT", packed), (b"IEND", b""))
        )
        each: List[Dict[str, Optional[bytes]]] = [
            {small: None, large: None},
            {small: picture(1025, 1)},
            {small: cut},
            {small: b"x" * 50},
        ]
        for changes in each:
            write_sl1(self.path, changes)
            with self.assertRaises(MalformedFile):
                SL1File.read_preview(self.path)
        write_sl1(self.path, {small: bomb})
        with patch("png.Reader.asRGBA8") as decodes:
            with self.assertRaises(MalformedFile):
                SL1File.read_preview(self.path)
        decodes.assert_not_called()

    def test_a_damaged_archive(self) -> None:
        whole = write_sl1(self.path).read_bytes()
        wrongs = [b"", b"PK", whole[: len(whole) // 2], whole[:-10]]
        # Anywhere in the table, and in the first entry.
        for at in [*range(0, 80, 3), *range(len(whole) - 400, len(whole), 7)]:
            wrong = bytearray(whole)
            wrong[at] = 0xFF
            wrongs.append(bytes(wrong))
        for wrong in wrongs:
            self.path.write_bytes(wrong)
            for read in (SL1File.read, SL1File.read_preview):
                try:
                    read(self.path)
                except MalformedFile:
                    pass

    def test_what_unpacks_without_bounds_is_not_unpacked(self) -> None:
        for packed_as in (zipfile.ZIP_BZIP2, zipfile.ZIP_LZMA):
            for name, read in (
                ("config.ini", SL1File.read),
                ("prusaslicer.ini", SL1File.read),
                ("stairs00000.png", SL1File.read),
                ("thumbnail/thumbnail400x400.png", SL1File.read_preview),
            ):
                write_sl1(self.path, {name: None})
                with zipfile.ZipFile(self.path, "a", packed_as) as archive:
                    archive.writestr(name, b"any")
                with self.subTest(name, packed_as=packed_as), patch(
                    "zipfile._get_decompressor",
                    side_effect=vars(zipfile)["_get_decompressor"],
                ) as unpacks:
                    with self.assertRaises(MalformedFile):
                        read(self.path)
                    used = {call.args[0] for call in unpacks.call_args_list}
                    expect(packed_as in used).to_equal(False)

    def test_too_many_files_are_not_listed(self) -> None:
        whole = write_sl1(self.path).read_bytes()
        end = whole.rindex(b"PK\x05\x06")
        # It says that it holds one.
        one = bytearray(whole)
        struct.pack_into("<2H", one, end + 8, 1, 1)
        self.path.write_bytes(one)
        with patch("mariner.file_formats.sl1.MAX_ENTRIES", 6), patch(
            "zipfile.ZipFile", side_effect=AssertionError
        ):
            with self.assertRaises(MalformedFile):
                SL1File.read(self.path)

    def test_a_table_told_elsewhere_is_not_read(self) -> None:
        whole = write_sl1(self.path).read_bytes()
        end = whole.rindex(b"PK\x05\x06")
        elsewhere = struct.pack("<4sLQL", b"PK\x06\x07", 0, 0, 1)
        self.path.write_bytes(whole[:end] + elsewhere + whole[end:])
        with patch("zipfile.ZipFile", side_effect=AssertionError):
            with self.assertRaises(MalformedFile):
                SL1File.read(self.path)

    def test_a_preview_of_sixteen_bits(self) -> None:
        written = io.BytesIO()
        png.Writer(20, 20, greyscale=False, alpha=True, bitdepth=16).write(
            written, [[0xFFFF] * 80] * 20
        )
        write_sl1(self.path, {"thumbnail/thumbnail400x400.png": written.getvalue()})
        shown = io.BytesIO()
        SL1File.read_preview(self.path).write(shown)
        _, _, rows, _ = png.Reader(bytes=shown.getvalue()).asRGB8()
        expect({point for row in rows for point in row}).to_equal({255})

    def test_a_preview_with_see_through_parts(self) -> None:
        written = io.BytesIO()
        row = [200, 100, 50, 255, 200, 100, 50, 0, 200, 100, 50, 51]
        png.Writer(3, 2, greyscale=False, alpha=True).write(written, [row, row])
        write_sl1(self.path, {"thumbnail/thumbnail400x400.png": written.getvalue()})
        shown = io.BytesIO()
        SL1File.read_preview(self.path).write(shown)
        _, _, rows, _ = png.Reader(bytes=shown.getvalue()).asRGB8()
        expect([list(one) for one in rows]).to_equal(
            [[200, 100, 50, 0, 0, 0, 40, 20, 10]] * 2
        )

    def test_a_preview_larger_than_it_says(self) -> None:
        def made(*parts: Tuple[bytes, bytes]) -> bytes:
            written = io.BytesIO()
            png.write_chunks(written, [*parts, (b"IEND", b"")])
            return written.getvalue()

        def header(width: int, height: int, depth: int) -> Tuple[bytes, bytes]:
            told = struct.pack(">2L5B", width, height, depth, 0, 0, 0, 0)
            return b"IHDR", told

        def rows(count: int) -> Tuple[bytes, bytes]:
            return b"IDAT", zlib.compress(bytes(2 * count))

        good = made(header(8, 8, 1), rows(8))
        name = "thumbnail/thumbnail400x400.png"
        SL1File.read_preview(write_sl1(self.path, {name: good}))
        for wrong in (
            made(header(8, 8, 1), header(8, 9, 1), rows(8)),
            made(header(8, 8, 1), rows(9)),
            made(header(8, 8, 1), rows(7)),
        ):
            write_sl1(self.path, {name: wrong})
            with patch("png.Reader.asRGBA8") as decodes:
                with self.assertRaises(MalformedFile):
                    SL1File.read_preview(self.path)
            decodes.assert_not_called()

    def test_a_preview_that_cannot_be_decoded(self) -> None:
        # Colours that its palette does not hold.
        palette = io.BytesIO()
        png.Writer(4, 4, palette=[(0, 0, 0), (1, 1, 1)], bitdepth=8).write(
            palette, [[0, 1, 0, 1]] * 4
        )
        content = palette.getvalue()
        start = content.index(b"IDAT")
        packed = zlib.compress(b"\0\7\7\7\7" * 4)
        beyond = (
            content[: start - 4]
            + struct.pack(">L", len(packed))
            + b"IDAT"
            + packed
            + struct.pack(">L", zlib.crc32(b"IDAT" + packed))
            + content[-12:]
        )
        interlaced = io.BytesIO()
        png.Writer(8, 8, greyscale=False, interlace=True).write(
            interlaced, [[0] * 24] * 8
        )
        for wrong in (beyond, interlaced.getvalue()):
            write_sl1(self.path, {"thumbnail/thumbnail400x400.png": wrong})
            with self.assertRaises(MalformedFile):
                SL1File.read_preview(self.path)

    def test_a_table_too_large_is_not_read(self) -> None:
        write_sl1(self.path)
        with patch("mariner.file_formats.sl1.MAX_TABLE_BYTES", 10), patch(
            "zipfile.ZipFile", side_effect=AssertionError
        ):
            for read in (SL1File.read, SL1File.read_preview):
                with self.assertRaises(MalformedFile):
                    read(self.path)
