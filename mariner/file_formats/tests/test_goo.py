import gzip
import io
import pathlib
import tempfile
from typing import Any, Dict, List, Tuple
from unittest import TestCase
from unittest.mock import patch

import png
from pyexpect import expect

from mariner.file_formats import goo
from mariner.file_formats.goo import GooFile
from mariner.file_formats.layers import LayerReader, UnreadableLayers
from mariner.file_formats.reading import MalformedFile
from mariner.file_formats.tests.drawing import (
    GOO_LAYERS_AT,
    HEIGHT,
    WIDTH,
    goo_draw,
    goo_file,
    goo_layer,
    goo_run,
)
from mariner.file_formats.utils import get_file_format

HERE: pathlib.Path = pathlib.Path(__file__).parent
SQUARE: bytes = goo_layer(goo_draw([(10, 10, 60, 60)]))
_PREVIEW_AT: int = 0xC2 + 2 * 116 * 116 + 2


class GooTestCase(TestCase):
    def setUp(self) -> None:
        self.folder = pathlib.Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path = self.folder / "a.goo"

    def _read(self, content: bytes) -> GooFile:
        self.path.write_bytes(content)
        return GooFile.read(self.path)

    def _refused(self, content: bytes, why: str) -> None:
        with self.assertRaisesRegex(MalformedFile, why):
            self._read(content)


class RealFileTest(GooTestCase):
    """bolts.ctb, made into a ``.goo`` file by UVtools 7.2.4."""

    def setUp(self) -> None:
        super().setUp()
        self.path.write_bytes(gzip.decompress((HERE / "bolts.goo.gz").read_bytes()))

    def test_what_it_says(self) -> None:
        read = get_file_format(str(self.path)).read(self.path)
        expect(read.filename).to_equal("a.goo")
        expect(read.bed_size_mm).to_equal((143.43, 89.6, 175.0))
        expect(read.height_mm).close_to(5.5, max_delta=1e-6)
        expect(read.layer_height_mm).close_to(0.05, max_delta=1e-6)
        expect(read.layer_count).to_equal(110)
        expect(read.resolution).to_equal((4098, 2560))
        expect(read.print_time_secs).to_equal(1208)
        expect(read.slicer_version).to_equal("7.2.4")
        expect(read.printer_name).to_equal("Unknown")
        # Told in cubic millimetres.
        expect(read.volume_ml).close_to(0.5609, max_delta=1e-4)
        expect(read.weight_g).close_to(0.557, max_delta=1e-4)
        expect((read.exposure_secs, read.bottom_exposure_secs)).to_equal((3.0, 35.0))
        expect(read.bottom_layers).to_equal(5)

    def test_the_layers_follow_one_another_up_to_the_end(self) -> None:
        ends = GooFile.read(self.path).end_byte_offset_by_layer
        expect(len(ends)).to_equal(110)
        expect(list(ends)).to_equal(sorted(set(ends)))
        expect(ends[-1]).to_equal(self.path.stat().st_size - 11)

    def test_the_layers_are_those_of_the_file_it_was_made_from(self) -> None:
        other = HERE / "bolts.ctb"
        with open(self.path, "rb") as made, open(other, "rb") as from_it:
            here, there = LayerReader(made, self.path), LayerReader(from_it, other)
            expect(here.bottom_count).to_equal(there.bottom_count)
            for number in (0, 1, 30, 109):
                with self.subTest(number):
                    expect(here.layer(number)).to_equal(there.layer(number))
                    expect(here.picture(number, 1000)).to_equal(
                        there.picture(number, 1000)
                    )

    def test_little_is_read_of_each_layer(self) -> None:
        with patch.object(goo.os, "pread", wraps=goo.os.pread) as read:
            GooFile.read(self.path)
        expect(read.call_count).to_equal(110)
        expect({call.args[1] for call in read.call_args_list}).to_equal({71})


class ReadingTest(GooTestCase):
    def test_what_is_told(self) -> None:
        read = self._read(
            goo_file([SQUARE] * 4, volume_mm3=1500.0, weight_gr=float("nan"))
        )
        expect(read.printer_name).to_equal("ELEGOO Drawn")
        expect(read.volume_ml).to_equal(1.5)
        expect(read.weight_g).to_equal(0.0)
        expect(read.end_byte_offset_by_layer).to_equal(
            [GOO_LAYERS_AT + len(SQUARE) * number for number in (1, 2, 3, 4)]
        )

    def test_the_layers_may_begin_further_on(self) -> None:
        content = goo_file([SQUARE], layers_offset=GOO_LAYERS_AT + 7)
        head, rest = content[:GOO_LAYERS_AT], content[GOO_LAYERS_AT:]
        read = self._read(head + bytes(7) + rest)
        expect(read.end_byte_offset_by_layer[0]).to_equal(
            GOO_LAYERS_AT + 7 + len(SQUARE)
        )

    def test_the_preview(self) -> None:
        content = bytearray(goo_file([SQUARE]))
        # Red, green, blue, then white at the very end.
        content[slice(_PREVIEW_AT, _PREVIEW_AT + 6)] = b"\xf8\x00\x07\xe0\x00\x1f"
        last = _PREVIEW_AT + 2 * 290 * 290 - 2
        content[slice(last, last + 2)] = b"\xff\xff"
        self.path.write_bytes(content)
        written = io.BytesIO()
        GooFile.read_preview(self.path).write(written)
        width, height, read, _ = png.Reader(bytes=written.getvalue()).asRGB8()
        rows = [list(row) for row in read]
        expect((width, height, len(rows))).to_equal((290, 290, 290))
        expect(rows[0][:12]).to_equal([255, 0, 0, 0, 255, 0, 0, 0, 255, 0, 0, 0])
        expect(rows[-1][-6:]).to_equal([0, 0, 0, 255, 255, 255])


class HostileFileTest(GooTestCase):
    def test_a_file_cut_at_any_of_its_parts(self) -> None:
        whole = goo_file([SQUARE] * 3)
        second = GOO_LAYERS_AT + len(SQUARE)
        for kept in (
            *(0, 5, 11, 100, 0xC2, 50_000, _PREVIEW_AT, 100_000),
            *(GOO_LAYERS_AT - 167, GOO_LAYERS_AT - 1, GOO_LAYERS_AT),
            *(second, second + 1, second + 65, second + 70, second + 71),
            *(second + 100, len(whole) - 12),
        ):
            with self.subTest(kept):
                with self.assertRaises(MalformedFile):
                    self._read(whole[:kept])
                if kept < _PREVIEW_AT + 2 * 290 * 290:
                    with self.assertRaises(MalformedFile):
                        GooFile.read_preview(self.path)

    def test_another_kind_of_file(self) -> None:
        self._refused(goo_file([SQUARE], magic=b"\x07\0\0\0DLX\0"), "does not begin")
        with self.assertRaises(MalformedFile):
            GooFile.read_preview(self.path)

    def test_a_layer_count_the_file_cannot_hold(self) -> None:
        for count, why in (
            (0, "no layer"),
            (0xFFFFFFFF, "claims"),
            (100_001, "claims"),
            (99_999, "outside the file"),
            (4, "layer 4 of 4"),
        ):
            with self.subTest(count):
                self._refused(goo_file([SQUARE] * 3, layer_count=count), why)

    def test_layers_said_to_be_elsewhere(self) -> None:
        for at in (0, GOO_LAYERS_AT - 1, GOO_LAYERS_AT + 1, 0xFFFFFFFF):
            with self.subTest(at), self.assertRaises(MalformedFile):
                self._read(goo_file([SQUARE] * 3, layers_offset=at))

    def test_a_layer_that_does_not_say_what_it_should(self) -> None:
        data = goo_draw([(10, 10, 60, 60)])
        for wrong, why in (
            ({"length": 0xFFFFFFFF}, "layer 2 of 3 lies outside"),
            ({"length": 0}, "layer 2 of 3 is not where"),
            ({"length": 1}, "layer 2 of 3 is not where"),
            ({"length": len(data)}, "layer 3 of 3 is not where"),
            ({"begins": 0x54}, "layer 2 of 3 is not where"),
            ({"delimiter": b"\n\r"}, "layer 2 of 3 is not where"),
        ):
            with self.subTest(wrong):
                layers = [SQUARE, goo_layer(data, **wrong), SQUARE]
                self._refused(goo_file(layers), why)

    def test_measures_that_are_no_numbers(self) -> None:
        for name in ("layer_height_mm", "bed_size_x_mm"):
            with self.subTest(name), self.assertRaises(MalformedFile):
                told: Dict[str, Any] = {name: float("inf")}
                self._read(goo_file([SQUARE], **told))


class RunsTest(TestCase):
    def _runs(self, data: bytes, **how: Any) -> List[Tuple[int, int]]:
        return list(goo.runs(data, **how))

    def test_each_kind_of_run(self) -> None:
        for data, wanted in (
            (b"\x05", [(0, 5)]),
            (b"\x3a\x12\x34\x56", [(0, 0x123456A)]),
            (b"\x7c\x90\x21\x43\x65", [(0x48, 0x214365C)]),
            (b"\xf7\x0b\x1c\x2d", [(0x7F, 0xB1C2D7)]),
            (b"\xd2\x01\xe3\x01\x02", [(0x7F, 0x12), (0x7F, 0x1023)]),
            # From 0x80, up 4 for one point, then down 8 for 0xee of them.
            (b"\x41\x80\x84\xb8\xee", [(0x40, 1), (0x42, 1), (0x3E, 0xEE)]),
            (b"\x41\x80\x9f\x03", [(0x40, 1), (0x47, 3)]),
            # Of no length: nothing.
            (b"\x00\xc0\x90\x00\x01", [(0, 1)]),
        ):
            with self.subTest(data.hex()):
                expect(self._runs(data)).to_equal(wanted)

    def test_the_least_light_is_light(self) -> None:
        expect(self._runs(b"\x41\x01")).to_equal([(1, 1)])

    def test_where_there_are_sixteen_shades(self) -> None:
        data = b"\x41\x01\x41\x07\x41\x08\x41\x0f\xc1"
        expect([shade for shade, _ in self._runs(data, full_greys=False)]).to_equal(
            [8, 56, 64, 120, 127]
        )

    def test_lighter_or_darker_than_can_be(self) -> None:
        for data in (b"\xa1", b"\xc1\x81", b"\x41\x05\xa6", b"\x41\xfe\x92\x04"):
            with self.subTest(data.hex()), self.assertRaises(MalformedFile):
                self._runs(data)

    def test_a_run_cut_short(self) -> None:
        for data in (b"\x4f", b"\x11", b"\xf1\x01\x02", b"\x71\x20\x01", b"\x91"):
            with self.subTest(data.hex()), self.assertRaises(MalformedFile):
                self._runs(data)


class LayerTest(GooTestCase):
    def _reader(self, *layers: bytes, **told: Any) -> LayerReader:
        self.path.write_bytes(goo_file(layers, **told))
        file = open(self.path, "rb")
        self.addCleanup(file.close)
        return LayerReader(file, self.path)

    def test_a_layer_is_read(self) -> None:
        reader = self._reader(SQUARE, goo_layer(goo_draw([(0, 0, 10, 10)] * 1)))
        # Whatever the order they are asked for in.
        expect(reader.layer(1).points).to_equal([100])
        expect(reader.layer(0).points).to_equal([2500])
        expect(reader.point_mm2).close_to(0.01, max_delta=1e-6)
        with self.assertRaises(IndexError):
            reader.layer(2)

    def test_a_soft_edge_joins_nothing(self) -> None:
        for shade, wanted in ((0x7F, []), (0x80, [100])):
            data = goo_draw([(0, 0, 10, 10)], shade)
            expect(self._reader(goo_layer(data)).layer(0).points).to_equal(wanted)

    def test_a_file_cut_under_its_reader(self) -> None:
        reader = self._reader(SQUARE, SQUARE)
        with open(self.path, "r+b") as file:
            file.truncate(GOO_LAYERS_AT + len(SQUARE) + 20)
        for _ in range(2):
            with self.assertRaises(MalformedFile):
                reader.layer(1)

    def test_a_layer_whose_sum_is_wrong(self) -> None:
        data = goo_draw([(10, 10, 60, 60)])
        reader = self._reader(goo_layer(data, total=sum(data) & 0xFF))
        for look in (reader.lights, reader.layer, lambda n: reader.picture(n, 100)):
            with self.assertRaises(MalformedFile):
                look(0)

    def test_runs_that_do_not_end_where_the_screen_does(self) -> None:
        points = WIDTH * HEIGHT
        for data in (
            b"",
            goo_run(0xFF, points + 1),
            goo_run(0xFF, points - 2),
            goo_run(0xFF, 0xFFFFFFF) * 100,
            goo_run(0, 0xFFFFFFF),
        ):
            reader = self._reader(goo_layer(data))
            for look in (reader.lights, reader.layer, lambda n: reader.picture(n, 9)):
                with self.subTest(data[:4]), self.assertRaises(MalformedFile):
                    look(0)

    def test_a_layer_too_large_to_be_looked_at(self) -> None:
        reader = self._reader(goo_layer(bytes(500_001)))
        with self.assertRaises(UnreadableLayers):
            reader.layer(0)

    def test_a_screen_without_a_size(self) -> None:
        with self.assertRaises(MalformedFile):
            self._reader(SQUARE, resolution_x=0)
        with self.assertRaises(UnreadableLayers):
            self._reader(SQUARE, bed_size_x_mm=0.0)

    def test_the_head_is_as_long_as_the_format_says(self) -> None:
        expect(goo._SETTINGS_AT + goo.GooSettings.get_size()).to_equal(GOO_LAYERS_AT)
        expect(goo.GooOpening.get_size()).to_equal(0xC2)
