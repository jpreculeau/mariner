"""What is empty under the plate, as told by two pictures of one camera.

The plate goes up as the print grows, and the model hangs from it. At the top
of a lift what is lowest of a sound model is always at the same height. In the
picture it stays where it is once two things are over: the edge of the plate
that is nearest no longer hides it, for a camera a little above, and whatever
the vat hid of it that is too thin to be seen has come out. ``growth`` waits for
that. Once the model came off, only the plate is there, or what is left on it:
it climbs, and leaves behind rows of the picture where nothing is but what the
camera saw before the print. Those rows are looked for here, by comparing with a
picture taken while the plate was still high.

A row is said to be empty only where it looks the same as before: a shadow, a
reflection, a resin one can nearly see through all count as something. What is
missed that way is not told of; the contrary would call somebody for nothing.

Only numbers here: neither camera, nor printer, nor clock.
"""

from itertools import islice
from statistics import median
from typing import List, NamedTuple, Sequence

# The pictures compared: small, in greys, a byte for each point. Fewer rows
# would not show the plate going up by a few millimetres.
WIDTH, HEIGHT = 320, 240
SIZE: int = WIDTH * HEIGHT

# Darker than that on average, the camera sees its own noise.
_DARK = 20
# So is a picture that is all of one grey, or nearly.
_LEAST_CONTRAST = 20
# Brought to the light of the other by more than that, noise is brought too.
_MOST_GAIN = 4.0
# Neither lost in the dark nor in the light: what the light is told from.
_TELLING = range(8, 248)
# One point out of so many is enough for that. Not a divisor of the width, for
# all the columns to have their say.
_ONE_OUT_OF = 7

# A point that differs by this much is something; by that many times the noise,
# where there is more of it. A thin support is a point or two across.
_POINT, _TIMES_THE_NOISE = 15.0, 6.0
_POINTS = 2
# With more noise than that, a pale resin is lost in it.
_MOST_NOISE = 8.0
# So is a piece of a row that differs by that little on average.
_PIECE_WIDTH = 10
_PIECE = 5.0
_PIECES: int = WIDTH // _PIECE_WIDTH
# On either side, the pieces where neither the plate nor the model should be,
# and the share of the rows that may differ there, or of all the pieces
# anywhere, before it is taken for another view or another light.
_SIDE = 2
_MOST_CHANGED_ASIDE = 0.4
_MOST_CHANGED = 0.6

# How much emptier it has to be than it was: 15 rows, that is 6 % of the
# picture, or some 10 to 15 mm of a view that holds a whole printer. The edge
# of the plate is found to within a row or two, and a reflection that comes and
# goes takes a few more.
ROWS_TO_TELL: int = round(0.06 * HEIGHT) + 1
# In so many pictures in a row, the plate leaving more behind in each.
PICTURES_TO_TELL = 3
# From the first of these to the last. With less it may as well stand still.
_ROWS_CLIMBED = 3
# Between two rows a gap is looked for from: far fewer than are to be told.
_ROWS_APART = 4


class CannotTell(Exception):
    """The picture says nothing: *why* is ``dark`` or ``changed``."""

    def __init__(self, why: str) -> None:
        super().__init__(why)
        self.why = why


def check_light(picture: bytes) -> None:
    """Raise CannotTell if there is too little to see in *picture*."""
    some = sorted(picture[::_ONE_OUT_OF])
    contrast = some[len(some) * 95 // 100] - some[len(some) * 5 // 100]
    if sum(some) < _DARK * len(some) or contrast < _LEAST_CONTRAST:
        raise CannotTell("dark")


def _gain(before: bytes, now: bytes) -> float:
    """What brings *now* to the light of *before*. The median: what moved
    between the two is less than half of the picture."""
    ratios = [
        a / b
        for a, b in zip(before[::_ONE_OUT_OF], now[::_ONE_OUT_OF])
        if a in _TELLING and b in _TELLING
    ]
    if len(ratios) < SIZE // _ONE_OUT_OF // 4:
        raise CannotTell("changed")
    gain = median(ratios)
    if not 1 / _MOST_GAIN <= gain <= _MOST_GAIN:
        raise CannotTell("dark" if gain > 1 else "changed")
    return gain


def empty_rows(before: bytes, now: bytes) -> List[bool]:
    """For each row from the top, whether nothing is there in *now* that was
    not in *before*. Raises CannotTell."""
    check_light(now)
    gain = _gain(before, now)
    lit: Sequence[float] = [gain * value for value in range(256)]
    differs = [lit[b] - a for a, b in zip(before, now)]
    noise = 1.5 * median(abs(one) for one in differs[::_ONE_OUT_OF])
    if noise > _MOST_NOISE:
        raise CannotTell("changed")
    point = max(_POINT, _TIMES_THE_NOISE * noise)
    # Of an average of so many points, the noise is that much less.
    piece = _PIECE_WIDTH * max(_PIECE, 5 * noise / _PIECE_WIDTH**0.5)
    empty: List[bool] = []
    changed = left = right = 0
    for start in range(0, SIZE, WIDTH):
        end = start + WIDTH
        row = differs[start:end]
        points_left = iter(row)
        pieces = [
            abs(sum(islice(points_left, _PIECE_WIDTH))) > piece for _ in range(_PIECES)
        ]
        changed += sum(pieces)
        left += any(pieces[:_SIDE])
        right += any(pieces[-_SIDE:])
        points = sum(difference > point or -difference > point for difference in row)
        empty.append(points < _POINTS and not any(pieces))
    if (
        changed > _MOST_CHANGED * _PIECES * HEIGHT
        or max(left, right) > _MOST_CHANGED_ASIDE * HEIGHT
    ):
        raise CannotTell("changed")
    # A row unlike both its neighbours is a speck, or a gap.
    around = zip(empty, empty[1:], empty[2:])
    return [empty[0], *(sum(three) >= 2 for three in around), empty[-1]]


class _Gap(NamedTuple):
    """Empty rows on end, from *top* to *bottom*, both included."""

    top: int
    bottom: int


def _gap_at(empty: List[bool], row: int) -> _Gap:
    """The one *row* is in; without rows, just under it, if it is not empty."""
    top = bottom = row
    if not empty[row]:
        return _Gap(row + 1, row)
    while top > 0 and empty[top - 1]:
        top -= 1
    while bottom < HEIGHT - 1 and empty[bottom + 1]:
        bottom += 1
    return _Gap(top, bottom)


def is_left_behind(pictures: List[List[bool]]) -> bool:
    """Whether the plate goes up and leaves nothing under it. *pictures*: the
    empty rows of each, in the order they were taken, all while something that
    can be seen was to grow.

    What is told is a gap whose upper edge climbs from picture to picture. A
    gap that climbs as a whole is a hole in the model, or supports too thin to
    be seen; one that does not climb is part of the scene.
    """
    if len(pictures) <= PICTURES_TO_TELL:
        return False
    # From any row of it, as a reflection can cut the gap in two.
    return any(
        pictures[-1][row] and _climbs_from(pictures, row)
        for row in range(HEIGHT - 1, 0, -_ROWS_APART)
    )


def _climbs_from(pictures: List[List[bool]], row: int) -> bool:
    """Whether what is empty from *row* up is more in each picture."""
    last = [_gap_at(empty, row) for empty in pictures[-PICTURES_TO_TELL:]]
    climbed = last[0].top - last[-1].top
    if (
        climbed < _ROWS_CLIMBED
        or any(gap.top <= after.top for gap, after in zip(last, last[1:]))
        or last[0].bottom - last[-1].bottom > climbed / 3
    ):
        return False
    # As it was before it began to climb, to stop no more.
    began = last[0].top
    for empty in reversed(pictures[:-PICTURES_TO_TELL]):
        top = _gap_at(empty, row).top
        if top <= began:
            break
        began = top
    return began - last[0].top >= ROWS_TO_TELL
