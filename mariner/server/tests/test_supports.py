import pathlib
import tempfile
from typing import List, Sequence
from unittest import TestCase
from unittest.mock import patch

from pyexpect import expect

from mariner.file_formats.reading import MalformedFile
from mariner.file_formats.tests.drawing import Box, ctb_file, draw
from mariner.server import supports
from mariner.server.supports import Stretch, find_stretch

TESTS: pathlib.Path = pathlib.Path(__file__).parents[2] / "file_formats" / "tests"

RAFT: List[Box] = [(20, 20, 380, 280)]


def columns(count: int = 12, side: int = 9, more: int = 0) -> List[Box]:
    """*count* supports in rows of six, the last of them *more* wider."""
    boxes = [
        (left, top, left + side, top + side)
        for left, top in ((30 + 55 * (i % 6), 30 + 60 * (i // 6)) for i in range(count))
    ]
    left, top, right, bottom = boxes[-1]
    boxes[-1] = (left, top, right + more, bottom)
    return boxes


class FindStretchTest(TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = pathlib.Path(directory.name) / "drawn.ctb"
        self.enterContext(patch.object(supports, "_REST_SECS", 0))

    def _find(self, *layers: Sequence[Box], bottom_count: int = 3) -> object:
        self.path.write_bytes(
            ctb_file([draw(boxes) for boxes in layers], bottom_count=bottom_count)
        )
        return find_stretch(self.path)

    def test_a_few_layers_into_the_supports(self) -> None:
        # Layers 4 to 23 are supports; the model begins on layer 24.
        found = self._find(*[RAFT] * 3, *[columns()] * 20, *[RAFT] * 5)
        expect(found).to_equal(Stretch(pause_at=9, no_later_than=19))

    def test_a_raft_that_goes_on_past_the_first_layers(self) -> None:
        found = self._find(*[RAFT] * 9, *[columns()] * 20, *[RAFT] * 5)
        expect(found).to_equal(Stretch(pause_at=15, no_later_than=25))

    def test_a_short_stretch_is_used_to_its_end_and_no_further(self) -> None:
        for supports_layers, expected in (
            (8, Stretch(pause_at=6, no_later_than=7)),
            (7, Stretch(pause_at=5, no_later_than=6)),
            (6, None),
            (1, None),
        ):
            with self.subTest(supports_layers=supports_layers):
                found = self._find(
                    *[RAFT] * 3, *[columns()] * supports_layers, *[RAFT] * 5
                )
                expect(found).to_equal(expected)

    def test_the_stretch_ends_where_the_model_may_begin(self) -> None:
        begins = [
            ("grows on a support", [columns(more=i) for i in (3, 7, 12, 20)]),
            ("starts on nothing", [columns() + [(200, 200, 205, 205)]] * 4),
            ("starts as a speck", [columns() + [(200, 200, 202, 202)]] * 4),
            ("is large", [columns() + [(200, 200, 240, 240)]] * 4),
            ("is empty", [[]] * 4),
        ]
        for name, model in begins:
            with self.subTest(name):
                found = self._find(*[RAFT] * 3, *[columns()] * 20, *model)
                if name == "is empty":
                    expect(found).to_equal(None)
                    continue
                assert isinstance(found, Stretch)
                # 23 is the last layer of supports. The tip that grows is
                # noticed on its second layer.
                last = 24 if name == "grows on a support" else 23
                expect(found.no_later_than).to_equal(last - supports.LAYERS_TO_SPARE)

    def test_supports_may_get_thinner(self) -> None:
        thinner = [columns(side=side) for side in (9, 9, 8, 8, 7, 7, 7, 7, 7, 7, 7, 7)]
        found = self._find(*[RAFT] * 3, *thinner, *[RAFT] * 5)
        expect(found).to_equal(Stretch(9, 11))

    def test_supports_that_meet_are_supports_still(self) -> None:
        joined = columns()
        left, top, _, bottom = joined[0]
        joined[0:2] = [(left, top, joined[1][2], bottom)]
        # Two supports of 9 points a side, and 46 points between them.
        found = self._find(*[RAFT] * 3, *[columns()] * 12, *[joined] * 5)
        expect(found).to_equal(Stretch(9, 11))

    def test_what_is_not_supports(self) -> None:
        for name, boxes in (
            ("a block", RAFT),
            ("the legs of a figure", columns(count=2, side=20)),
            ("few", columns(count=7)),
            ("a wall among pins", columns() + [(30, 200, 90, 260)]),
            ("thick", columns(side=15)),
        ):
            with self.subTest(name):
                expect(self._find(*[RAFT] * 3, *[boxes] * 30, *[RAFT] * 5)).to_equal(
                    None
                )

    def test_eight_supports_are_enough(self) -> None:
        found = self._find(*[RAFT] * 3, *[columns(count=8)] * 20, *[RAFT] * 5)
        expect(found).to_equal(Stretch(9, 19))

    def test_what_carries_nothing_is_the_model(self) -> None:
        """Letters or pins on a plate printed flat."""
        for name, layers in (
            ("to the end of the file", [columns()] * 30),
            ("one goes on", [columns()] * 20 + [columns()[:1]] * 20),
            ("one ends", [columns()] * 20 + [columns()[1:]] * 20 + [RAFT] * 5),
            ("all end under nothing", [columns()] * 20 + [[(385, 285, 395, 295)]] * 5),
        ):
            with self.subTest(name):
                expect(self._find(*[RAFT] * 3, *layers)).to_equal(None)

    def test_how_far_is_looked_for_what_they_carry(self) -> None:
        with patch.object(supports, "_MAX_LAYERS_LOOKED_AT", 25):
            for tall, expected in ((24, Stretch(9, 23)), (25, None)):
                with self.subTest(tall):
                    found = self._find(*[RAFT] * 3, *[columns()] * tall, *[RAFT] * 9)
                    expect(found).to_equal(expected)

    def test_no_raft_no_stretch(self) -> None:
        # Pins printed straight on the plate are the model.
        expect(self._find(*[columns()] * 30, *[RAFT] * 5)).to_equal(None)

    def test_supports_that_begin_too_far_from_the_plate(self) -> None:
        for raft, wanted in ((122, True), (123, False)):
            with self.subTest(raft):
                found = self._find(
                    *[RAFT] * raft, *[columns()] * 20, *[RAFT] * 5, bottom_count=3
                )
                expect(found is not None).to_equal(wanted)

    def test_a_file_of_the_first_layers_only(self) -> None:
        expect(self._find(RAFT, RAFT, bottom_count=2)).to_equal(None)
        expect(self._find(RAFT, RAFT, bottom_count=4_000_000)).to_equal(None)

    def test_real_files_printed_flat(self) -> None:
        for name in ("stairs.ctb", "bolts.ctb", "bracket.ctb"):
            with self.subTest(name):
                expect(find_stretch(TESTS / name)).to_equal(None)

    def test_given_up_once_not_wanted(self) -> None:
        self.path.write_bytes(
            ctb_file([draw(boxes) for boxes in [RAFT] * 3 + [columns()] * 20])
        )
        asked = iter([True, True, False])
        expect(find_stretch(self.path, lambda: next(asked))).to_equal(None)

    def test_a_damaged_layer_is_said(self) -> None:
        self.path.write_bytes(ctb_file([draw(RAFT)] * 3 + [b"\x00"] * 5))
        with self.assertRaises(MalformedFile):
            find_stretch(self.path)
