import pathlib
import tempfile
from typing import Any, Dict, List
from unittest import TestCase
from unittest.mock import patch

from pyexpect import expect

from mariner.file_formats import layers
from mariner.file_formats.layers import LayerReader, UnreadableLayers, resting_on
from mariner.file_formats.reading import MalformedFile
from mariner.file_formats.tests.drawing import HEIGHT, WIDTH, ctb_file, draw, run

HERE: pathlib.Path = pathlib.Path(__file__).parent


class RealFilesTest(TestCase):
    def _areas(self, name: str, number: int) -> List[int]:
        """In tenths of a square millimetre."""
        path = HERE / name
        with open(path, "rb") as file:
            reader = LayerReader(file, path)
            layer = reader.layer(number)
        return sorted(round(points * reader.point_mm2 * 10) for points in layer.points)

    def test_a_plain_file(self) -> None:
        for number in (0, 1, 5):
            expect(self._areas("stairs.ctb", number)).to_equal([5008])

    def test_an_encrypted_file(self) -> None:
        for number in (0, 1, 30):
            expect(self._areas("bolts.ctb", number)).to_equal([245, 245, 306, 306])

    def test_a_layer_with_nothing_on_it(self) -> None:
        expect(self._areas("bracket.ctb", 0)).to_equal([])

    def test_the_layers_of_the_base_are_told(self) -> None:
        for name in ("stairs.ctb", "bolts.ctb"):
            with open(HERE / name, "rb") as file:
                expect(LayerReader(file, HERE / name).bottom_count).to_equal(5)

    def test_other_formats_are_not_looked_into(self) -> None:
        for name in ("stairs.fdg", "stairs.photon", "pyramid.cbddlp"):
            with self.subTest(name=name), open(HERE / name, "rb") as file:
                with self.assertRaises(UnreadableLayers):
                    LayerReader(file, HERE / name)


class DrawnFilesTest(TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = pathlib.Path(directory.name) / "drawn.ctb"

    def _layer(self, data: bytes) -> layers.Layer:
        self.path.write_bytes(ctb_file([data]))
        with open(self.path, "rb") as file:
            return LayerReader(file, self.path).layer(0)

    def test_sections_that_touch_are_one(self) -> None:
        cases = (
            ("apart", [(0, 0, 10, 10), (11, 0, 21, 10)], [100, 100]),
            ("side by side", [(0, 0, 10, 10), (10, 0, 20, 10)], [200]),
            ("one over the other", [(0, 0, 10, 10), (5, 10, 15, 20)], [200]),
            ("by a corner only", [(0, 0, 10, 10), (10, 10, 20, 20)], [100, 100]),
            ("a row between", [(0, 0, 10, 10), (0, 11, 10, 21)], [100, 100]),
            ("a U", [(0, 0, 5, 20), (15, 0, 20, 20), (0, 20, 20, 25)], [300]),
            ("across the edge", [(390, 0, 400, 1), (0, 1, 10, 2)], [10, 10]),
            ("whole rows", [(0, 0, 400, 3)], [1200]),
            ("the last point", [(399, 299, 400, 300)], [1]),
        )
        for name, boxes, points in cases:
            with self.subTest(name):
                expect(sorted(self._layer(draw(boxes)).points)).to_equal(points)

    def _picture(self, data: bytes, most: int) -> layers.Picture:
        self.path.write_bytes(ctb_file([data]))
        with open(self.path, "rb") as file:
            return LayerReader(file, self.path).picture(0, most)

    def test_a_picture_of_a_layer(self) -> None:
        # Ten times smaller: a hair of a support is still there.
        boxes = [(0, 0, 20, 10), (205, 101, 206, 102), (390, 299, 400, 300)]
        width, rows = self._picture(draw(boxes), 40)
        expect((width, len(rows))).to_equal((40, 30))
        lit = [
            (x, y) for y, row in enumerate(rows) for x, light in enumerate(row) if light
        ]
        expect(lit).to_equal([(0, 0), (1, 0), (20, 10), (39, 29)])

    def test_a_picture_that_does_not_come_out_even(self) -> None:
        width, rows = self._picture(draw([(0, 0, WIDTH, HEIGHT)]), 60)
        # A point stands for seven.
        expect((width, len(rows))).to_equal((58, 43))
        expect(all(row == b"\xff" * 58 for row in rows)).to_equal(True)

    def test_a_picture_of_what_does_not_hold_together(self) -> None:
        whole = WIDTH * HEIGHT
        for data in (run(0, whole - 2), run(0, whole - 5) + run(0x7F, 10), b""):
            with self.assertRaises(MalformedFile):
                self._picture(data, 40)

    def test_soft_edges_are_not_counted(self) -> None:
        expect(self._layer(draw([(0, 0, 10, 10)], brightness=0x3F)).points).to_equal([])
        expect(self._layer(draw([(0, 0, 10, 10)], brightness=0x40)).points).to_equal(
            [100]
        )

    def test_what_a_section_rests_on(self) -> None:
        below = self._layer(draw([(0, 0, 10, 10), (20, 0, 30, 10), (50, 0, 60, 10)]))
        over = self._layer(draw([(5, 5, 25, 15), (52, 2, 58, 8), (100, 0, 110, 10)]))
        found = {
            points: sorted(below.points[section] for section in under)
            for points, under in zip(over.points, resting_on(over, below))
        }
        expect(found).to_equal({200: [100, 100], 36: [100], 100: []})

    def test_a_layer_that_does_not_hold_together(self) -> None:
        whole = WIDTH * HEIGHT
        for name, data in (
            ("too short", run(0, whole - 2)),
            ("too long", run(0, whole + 1)),
            ("lit past the end", run(0, whole - 5) + run(0x7F, 10)),
            ("cut in a run", run(0, whole)[:-1]),
            ("empty", b""),
        ):
            with self.subTest(name), self.assertRaises(MalformedFile):
                self._layer(data)
        # Some slicers leave out the last point.
        expect(self._layer(run(0, whole - 1)).points).to_equal([])

    def test_a_layer_that_holds_too_much(self) -> None:
        data = draw([(0, 0, 10, 10)])
        for ceiling, value in (("MAX_SPANS", 9), ("MAX_LAYER_BYTES", len(data) - 1)):
            with self.subTest(ceiling), patch.object(layers, ceiling, value):
                with self.assertRaises(UnreadableLayers):
                    self._layer(data)

    def test_all_the_layers_together_hold_too_much(self) -> None:
        drawn = [draw([(0, 0, 10, 10)])] * 3
        self.path.write_bytes(ctb_file(drawn))
        with patch.object(layers, "MAX_BYTES_READ", 2 * len(drawn[0])):
            with open(self.path, "rb") as file:
                reader = LayerReader(file, self.path)
                reader.layer(0)
                reader.layer(1)
                with self.assertRaises(UnreadableLayers):
                    reader.layer(2)

    def test_a_dark_run_of_no_length_separates_nothing(self) -> None:
        rest = WIDTH * HEIGHT - 10
        split = run(0x7F, 5) + b"\x80\x00" + run(0x7F, 5) + run(0, rest)
        expect(self._layer(split).points).to_equal([10])

    def test_a_screen_that_cannot_be(self) -> None:
        drawn = [draw([])]
        headers: List[Dict[str, Any]] = [
            {"resolution_x": 0},
            {"resolution_y": layers.MAX_SCREEN_SIDE + 1},
            {"bed_size_x_mm": 0.0},
            {"bed_size_x_mm": float("nan")},
            {"bed_size_x_mm": float("inf")},
        ]
        for header in headers:
            self.path.write_bytes(ctb_file(drawn, **header))
            with self.subTest(header), open(self.path, "rb") as file:
                with self.assertRaises((MalformedFile, UnreadableLayers)):
                    LayerReader(file, self.path)
