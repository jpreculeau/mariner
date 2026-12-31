import pathlib
import random
import shutil
import tempfile
import zipfile
from typing import Any, List, Optional, Sequence
from unittest import TestCase
from unittest.mock import patch

from pyexpect import expect

from mariner.file_formats.reading import MalformedFile
from mariner.file_formats.soundness import (
    DAMAGED,
    EMPTY_LAYER,
    LAYERS_LOOKED_AT,
    Finding,
    find,
)
from mariner.file_formats.tests.drawing import (
    ctb_file,
    draw,
    goo_draw,
    goo_file,
    goo_layer,
    goo_run,
)
from mariner.file_formats.tests.test_sl1 import write_sl1
from mariner.file_formats.utils import get_file_format

HERE: pathlib.Path = pathlib.Path(__file__).parent
HOLED = ("stairs.fdg", "stairs.photon", "pyramid.cbddlp", "bolts.ctb")
SQUARE: bytes = draw([(10, 10, 60, 60)])
NOTHING: bytes = draw([])


def busy(seed: int) -> bytes:
    """A layer that takes some ten thousand bytes, without a hole."""
    chosen = random.Random(seed)
    return draw(
        [
            (left, row, left + chosen.randint(1, 3), row + 1)
            for row in range(300)
            for left in range(0, 400, 20)
        ]
    )


class SoundnessTest(TestCase):
    def setUp(self) -> None:
        self.folder = pathlib.Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path = self.folder / "a.ctb"
        self.rests = 0

    def _rest(self) -> None:
        self.rests += 1

    def _find(self, path: Optional[pathlib.Path] = None) -> Optional[Finding]:
        path = path or self.path
        return find(path, get_file_format(str(path)).read(path), self._rest)

    def _found_in(self, layers: Sequence[bytes], **header: Any) -> Optional[Finding]:
        self.path.write_bytes(ctb_file(layers, **header))
        return self._find()

    def test_nothing_is_said_of_what_slicers_wrote(self) -> None:
        for name in (
            "stairs.ctb",
            "bolts.ctb",
            "bracket.ctb",
            "stairs.fdg",
            "stairs.photon",
            "pyramid.cbddlp",
        ):
            with self.subTest(name):
                expect(self._find(HERE / name)).to_equal(None)

    def test_a_hole_is_found_wherever_it_is(self) -> None:
        layers = [busy(seed) for seed in range(40)]
        whole = ctb_file(layers)
        begins = len(whole) - sum(map(len, layers))
        # Not one of the layers that are looked at.
        for layer in (4, 25):
            with self.subTest(layer):
                at = begins + sum(map(len, layers[:layer])) + 100
                holed = bytearray(whole)
                holed[slice(at, at + 4096)] = bytes(4096)
                self.path.write_bytes(holed)
                expect(self._find()).to_equal(Finding(DAMAGED, layer + 1))

    def test_a_hole_is_found_in_the_other_formats(self) -> None:
        for name in HOLED:
            with self.subTest(name):
                there = self.folder / name
                shutil.copy(HERE / name, there)
                ends = get_file_format(str(there)).read(there).end_byte_offset_by_layer
                expect(max(ends) - min(ends) >= 8192).to_equal(True)
                with open(there, "r+b") as file:
                    file.seek((max(ends) + min(ends)) // 2 - 2048)
                    file.write(bytes(4096))
                found = self._find(there)
                expect(found and found.what).to_equal(DAMAGED)

    def test_a_layer_that_is_not_one_is_found(self) -> None:
        for wrong in (SQUARE[:-3], SQUARE + SQUARE, b"\xff"):
            with self.subTest(wrong[:4]):
                found = self._found_in([SQUARE, SQUARE, wrong, SQUARE])
                expect(found).to_equal(Finding(DAMAGED, 3))

    def test_the_first_and_the_last_layers_are_among_those_looked_at(self) -> None:
        for wrong in (0, 299):
            layers = [SQUARE] * 300
            layers[wrong] = SQUARE + SQUARE
            found = self._found_in(layers)
            expect(found).to_equal(Finding(DAMAGED, wrong + 1))

    def test_a_layer_with_nothing_on_it_between_two_others_is_found(self) -> None:
        layers = [SQUARE] * 300
        layers[7] = layers[200] = NOTHING
        expect(self._found_in(layers)).to_equal(Finding(EMPTY_LAYER, 8))

    def test_nothing_at_the_beginning_or_at_the_end_is_on_purpose(self) -> None:
        layers = [NOTHING, NOTHING, SQUARE, SQUARE, NOTHING]
        expect(self._found_in(layers)).to_equal(None)
        expect(self._found_in([NOTHING] * 3)).to_equal(None)

    def test_a_plate_that_is_lit_whole_is_no_empty_layer(self) -> None:
        full = draw([(0, 0, 400, 300)])
        expect(self._found_in([SQUARE, full, SQUARE])).to_equal(None)

    def test_a_layer_that_is_dimly_lit_is_no_empty_layer(self) -> None:
        dim = draw([(10, 10, 14, 12)], brightness=0x02)
        expect(self._found_in([SQUARE, dim, SQUARE])).to_equal(None)

    def test_a_layer_that_takes_nothing_has_nothing_on_it(self) -> None:
        expect(self._found_in([SQUARE, b"", SQUARE])).to_equal(Finding(EMPTY_LAYER, 2))
        expect(self._found_in([SQUARE, SQUARE, b""])).to_equal(None)

    def test_a_header_that_makes_no_sense_is_no_damage(self) -> None:
        expect(self._found_in([SQUARE] * 3, resolution_x=0)).to_equal(None)

    def test_it_rests_between_two_pieces_of_work_and_can_be_given_up(self) -> None:
        self._found_in([SQUARE] * 1200)
        expect(self.rests >= LAYERS_LOOKED_AT + 2).to_equal(True)

        def no_more() -> None:
            raise InterruptedError()

        sliced = get_file_format(str(self.path)).read(self.path)
        with self.assertRaises(InterruptedError):
            find(self.path, sliced, no_more)

    def test_a_ctb_file_of_another_make_is_only_read_for_holes(self) -> None:
        layers: List[bytes] = [SQUARE, SQUARE + SQUARE]
        expect(self._found_in(layers, magic=0x12FD0019)).to_equal(None)

    def _found_in_goo(self, layers: Sequence[bytes]) -> Optional[Finding]:
        path = self.folder / "a.goo"
        path.write_bytes(goo_file(layers))
        return self._find(path)

    def test_every_layer_of_a_goo_file_is_read_against_its_sum(self) -> None:
        square = goo_layer(goo_draw([(10, 10, 60, 60)]))
        expect(self._found_in_goo([square] * 40)).to_equal(None)
        for number in (0, 4, 39):
            with self.subTest(number):
                # As long as it was, with one byte that is not the same.
                damaged = square[:100] + bytes((square[100] ^ 1,)) + square[101:]
                layers = [square] * 40
                layers[number] = damaged
                expect(self._found_in_goo(layers)).to_equal(
                    Finding(DAMAGED, number + 1)
                )

    def test_a_hole_in_a_goo_file_whose_sum_is_right_is_found(self) -> None:
        layer = goo_layer(bytes(5000) + goo_draw([(10, 10, 60, 60)]))
        expect(self._found_in_goo([layer])).to_equal(Finding(DAMAGED, 1))

    def test_a_layer_of_a_goo_file_with_nothing_on_it_is_found(self) -> None:
        square = goo_layer(goo_draw([(10, 10, 60, 60)]))
        nothing = goo_layer(goo_run(0, 400 * 300))
        expect(self._found_in_goo([square, nothing, square])).to_equal(
            Finding(EMPTY_LAYER, 2)
        )
        expect(self._found_in_goo([nothing, square, nothing])).to_equal(None)

    def test_a_goo_file_rests_while_it_is_read(self) -> None:
        with patch("mariner.file_formats.soundness._READ_AT_ONCE", 1000):
            self._found_in_goo([goo_layer(goo_draw([(10, 10, 60, 60)]))] * 100)
        expect(self.rests > 20).to_equal(True)

    def test_the_sums_of_an_archive_are_checked(self) -> None:
        there = self.folder / "a.sl1"
        write_sl1(there)
        expect(self._find(there)).to_equal(None)
        raw = bytearray(there.read_bytes())
        sliced = get_file_format(str(there)).read(there)
        at = raw.index(b"stairs00001.png") + 18
        raw[at] ^= 0xFF
        there.write_bytes(raw)
        found = find(there, sliced, self._rest)
        expect(found).to_equal(Finding(DAMAGED, None))

    def test_a_part_packed_another_way_is_no_damage(self) -> None:
        there = self.folder / "a.sl1"
        write_sl1(there)
        with zipfile.ZipFile(there, "a", zipfile.ZIP_BZIP2) as archive:
            archive.writestr("notes.txt", b"hello")
        expect(self._find(there)).to_equal(None)

    def test_an_archive_that_unpacks_to_far_too_much_is_left_alone(self) -> None:
        there = self.folder / "a.sl1"
        write_sl1(there, {"zeros": bytes(3 * 1024 * 1024)})
        self._find(there)
        whole, self.rests = self.rests, 0
        with patch("mariner.file_formats.soundness._UNPACKED_ANYWAY", 0):
            expect(self._find(there)).to_equal(None)
        expect(self.rests < whole).to_equal(True)

    def test_a_file_cut_short_is_not_read_at_all(self) -> None:
        self.path.write_bytes(ctb_file([SQUARE] * 5)[:-10])
        with self.assertRaises(MalformedFile):
            self._find()
