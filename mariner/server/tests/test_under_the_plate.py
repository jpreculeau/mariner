"""What is told, and what is not, of prints drawn as a camera would see them."""

from functools import lru_cache
from typing import Any, Callable, List, Optional
from unittest import TestCase

from pyexpect import expect

from mariner.server.tests.scene import (
    BEFORE_MM,
    Look,
    Model,
    column,
    picture,
    supports,
    tapering,
)
from mariner.server.under_the_plate import (
    HEIGHT,
    SIZE,
    CannotTell,
    empty_rows,
    is_left_behind,
)

# One picture every so many millimetres, up to there.
_STEP, _UNTIL = 5, 80
_HALFWAY = 40
_WIDE: Model = column(60)
_drawn: Callable[..., bytes] = lru_cache(maxsize=None)(picture)


class SceneTest(TestCase):
    def setUp(self) -> None:
        # What kept a picture of the last print from being compared.
        self.why: List[str] = []

    def _told(
        self,
        at: Callable[[int], Look],
        is_thin: Callable[[int], bool] = lambda height: False,
        noise: float = 3.0,
    ) -> Optional[int]:
        """How high the print was once it was told; None if it was not."""
        self.why.clear()
        before = _drawn(Look(BEFORE_MM, noise=noise), 99)
        seen: List[List[bool]] = []
        for height in range(1, _UNTIL, _STEP):
            try:
                empty = empty_rows(before, _drawn(at(height), height))
            except CannotTell as reason:
                self.why.append(reason.why)
                continue
            if is_thin(height):
                seen = []
            seen.append(empty)
            if is_left_behind(seen):
                return height
        return None

    def test_nothing_is_said_of_sound_prints(self) -> None:
        models = {
            "a column": _WIDE,
            "as wide as the plate": column(136),
            "5 mm wide": column(6),
            "ever thinner": tapering(90, 80),
            "in two parts": lambda height: [(20.0, -40.0), (20.0, 40.0)],
            "on supports": supports(15, _WIDE),
        }
        for name, model in models.items():
            told = self._told(lambda height: Look(height, model))
            expect((name, told, self.why)).to_equal((name, None, []))

    def test_supports_that_the_camera_does_not_see_are_not_missed(self) -> None:
        def unseen(height: float) -> List[Any]:
            return [] if height < 20 else [(60.0, 0.0)]

        def at(height: int) -> Look:
            return Look(height, unseen)

        # The file says that they are thin: nothing is concluded from them.
        expect(self._told(at, is_thin=lambda height: height <= 21)).to_equal(None)
        # Were they not looked for in the file, it would be told.
        expect(self._told(at)).to_equal(16)

    def test_a_print_that_never_held_is_told(self) -> None:
        # Six in a hundred of the picture, then two pictures more.
        expect(self._told(Look)).to_equal(16)

    def test_a_print_lost_halfway_is_told(self) -> None:
        def at(height: int) -> Look:
            return Look(height, _WIDE, left_mm=1000 if height < _HALFWAY else 0)

        # Seen without it at 41, 46 and 51.
        expect(self._told(at)).to_equal(51)

    def test_so_is_one_that_breaks_and_leaves_a_part_on_the_plate(self) -> None:
        def at(height: int) -> Look:
            return Look(height, _WIDE, left_mm=1000 if height < _HALFWAY else 20)

        expect(self._told(at)).to_equal(51)

    def test_so_is_one_that_sticks_out_of_the_vat_it_fell_in(self) -> None:
        def at(height: int) -> Look:
            fell = height >= _HALFWAY
            return Look(height, None if fell else _WIDE, fallen=12 if fell else 0)

        expect(self._told(at)).to_equal(51)

    def test_one_that_fills_the_place_where_it_fell_is_told_later(self) -> None:
        def at(height: int) -> Look:
            fell = height >= _HALFWAY
            return Look(height, None if fell else _WIDE, fallen=40 if fell else 0)

        told = self._told(at)
        expect(told is None or told >= 51).to_equal(True)

    def test_a_pale_resin_is_still_seen(self) -> None:
        for resin in (120, 140, 150, 160):
            told = self._told(lambda height: Look(height, _WIDE, resin=resin))
            expect((resin, told)).to_equal((resin, None))

    def test_a_reflection_changes_nothing(self) -> None:
        for reflection in (0.0, 0.8):
            sound = self._told(lambda h: Look(h, _WIDE, reflection=reflection))
            lost = self._told(lambda h: Look(h, reflection=reflection))
            expect((sound, lost in (16, 21, 26))).to_equal((None, True))

    def test_dimmer_light_changes_nothing(self) -> None:
        def light(height: int) -> float:
            return 1.0 if height < 10 else 0.6

        sound = self._told(lambda height: Look(height, _WIDE, light=light(height)))
        expect((sound, self.why)).to_equal((None, []))
        lost = self._told(lambda height: Look(height, light=light(height)))
        expect((lost, self.why)).to_equal((16, []))

    def test_in_the_dark_nothing_is_told(self) -> None:
        def at(height: int) -> Look:
            return Look(height, light=1.0 if height < 10 else 0.05)

        expect(self._told(at)).to_equal(None)
        expect(set(self.why)).to_equal({"dark"})

    def test_a_lamp_on_one_side_keeps_from_telling(self) -> None:
        for model in (_WIDE, None):
            told = self._told(lambda h: Look(h, model, lamp=0 if h < 10 else 0.5))
            expect((told, set(self.why))).to_equal((None, {"changed"}))

    def test_a_camera_that_was_pushed_does_not_make_a_sound_print_a_lost_one(
        self,
    ) -> None:
        for rows in (3, 10, 20, 40):
            told = self._told(
                lambda h: Look(h, _WIDE, pushed=0 if h < _HALFWAY else rows)
            )
            expect((rows, told)).to_equal((rows, None))

    def test_a_picture_with_much_noise_says_nothing(self) -> None:
        told = self._told(lambda height: Look(height, noise=14), noise=14)
        expect((told, set(self.why))).to_equal((None, {"changed"}))

    def test_a_resin_of_the_colour_of_what_is_behind_is_told_wrongly(self) -> None:
        """What is known not to work: to the camera, nothing is there."""
        expect(self._told(lambda height: Look(height, lambda _: []))).to_equal(16)


class PicturesTest(TestCase):
    def test_a_picture_of_one_grey_says_nothing(self) -> None:
        before = _drawn(Look(BEFORE_MM), 99)
        for grey, why in ((0, "dark"), (128, "dark"), (255, "dark")):
            with self.assertRaises(CannotTell) as raised:
                empty_rows(before, bytes([grey]) * SIZE)
            expect((grey, raised.exception.why)).to_equal((grey, why))

    def test_the_same_picture_is_empty_all_over(self) -> None:
        before = _drawn(Look(BEFORE_MM), 99)
        expect(empty_rows(before, before)).to_equal([True] * HEIGHT)

    def test_a_few_pictures_are_not_enough(self) -> None:
        rows = [[False] * (HEIGHT - gap) + [True] * gap for gap in (0, 20, 40, 60)]
        expect(is_left_behind([])).to_equal(False)
        expect(is_left_behind(rows[:3])).to_equal(False)
        expect(is_left_behind(rows)).to_equal(True)
        # Once it no longer climbs, it is something else.
        expect(is_left_behind([*rows, rows[-1]])).to_equal(False)
