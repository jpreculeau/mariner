"""A printer drawn as its camera would see it, for tests: small and in greys.

Far tidier than a real one. ``picture`` draws it flat, as from far away: the
plate goes up by 1.2 rows for each millimetre printed, which is a view some
200 mm high. ``seen_from`` draws it with its depth, as a camera close by has it.
"""

import math
import random
from typing import Callable, List, NamedTuple, Optional, Tuple

from mariner.server.under_the_plate import HEIGHT, WIDTH

ROWS_PER_MM = 1.2
# The lowest part of a sound model, at the top of a lift: just over the vat.
LOWEST = 196
_VAT, _VAT_BOTTOM = 200, 226
_MIDDLE = 160
# How high the plate is as a print begins.
BEFORE_MM = 125.0

# Left, top, right, bottom, in points; the last two are not included.
Box = Tuple[float, float, float, float]
# For each height that was printed, from the plate down, how wide it is there
# and how far from the middle: several where there are several pieces.
Model = Callable[[float], List[Tuple[float, float]]]


def column(width: float) -> Model:
    return lambda height: [(width, 0.0)]


def supports(until: float, model: Model, each: float = 1.0) -> Model:
    """Thin ones for so many millimetres, then *model*."""
    return lambda height: (
        [(each, x) for x in (-40.0, -24.0, -8.0, 8.0, 24.0, 40.0)]
        if height < until
        else model(height)
    )


def tapering(widest: float, over_mm: float) -> Model:
    return lambda height: [(max(1.0, widest * (1 - height / over_mm)), 0.0)]


class Look(NamedTuple):
    """What is at the printer, and how it is lit, in one picture."""

    printed_mm: float
    model: Optional[Model] = None
    # Below that height, nothing is left on the plate.
    left_mm: float = 1000.0
    # What lies in the vat and sticks out of it, in rows.
    fallen: int = 0
    resin: int = 60
    light: float = 1.0
    # A lamp on the left, that lights that side alone.
    lamp: float = 0.0
    # The camera was pushed: everything is so many rows higher.
    pushed: int = 0
    # The rim of the vat hides so many millimetres of what is lowest.
    rim: float = 0.0
    noise: float = 3.0
    reflection: float = 0.35


def _plain() -> List[List[float]]:
    """The printer without its plate: a back wall, a rail, a lid, a vat."""
    rows = []
    for y in range(HEIGHT):
        row = [130.0 + 30 * y / HEIGHT - abs(x - _MIDDLE) / 8 for x in range(WIDTH)]
        for x in [*range(20, 26), *range(294, 300)]:
            row[x] = 205.0
        for x in [*range(150, 154), *range(166, 170)]:
            row[x] = 95.0
        if _VAT <= y < _VAT_BOTTOM:
            row[50:270] = [48.0] * 220
        elif y >= _VAT_BOTTOM:
            row[30:290] = [80.0 + (x % 37) for x in range(260)]
        rows.append(row)
    return rows


def _fill(rows: List[List[float]], box: Box, grey: float, share: float = 1.0) -> None:
    left, top, right, bottom = (math.floor(one) for one in box)
    for y in range(max(0, top), min(HEIGHT, bottom)):
        for x in range(max(0, left), min(WIDTH, right)):
            rows[y][x] += share * (grey - rows[y][x])


def picture(look: Look, seed: int = 1) -> bytes:
    rows = _plain()
    plate = LOWEST - ROWS_PER_MM * look.printed_mm
    boxes: List[Tuple[Box, float]] = [
        ((_MIDDLE - 15, plate - 200, _MIDDLE + 15, plate - 14), 70.0),
        ((_MIDDLE - 70, plate - 14, _MIDDLE + 70, plate), 190.0),
    ]
    if look.model is not None:
        # From the plate down, in the order it was printed.
        for y in range(round(plate), LOWEST):
            height = (y - plate) / ROWS_PER_MM
            if height < look.left_mm:
                for width, aside in look.model(height):
                    left = _MIDDLE + aside - width / 2
                    boxes.append(((left, y, left + max(1.0, width), y + 1), look.resin))
    for (left, top, right, bottom), grey in boxes:
        _fill(rows, (left, top, right, bottom), grey)
        # In the resin, as in a mirror.
        mirrored = (left, 2 * _VAT - bottom, right, min(2 * _VAT - top, _VAT_BOTTOM))
        _fill(
            rows,
            (mirrored[0], max(_VAT, mirrored[1]), mirrored[2], mirrored[3]),
            grey,
            look.reflection,
        )
    if look.fallen:
        _fill(rows, (130, _VAT - look.fallen, 190, _VAT), look.resin)
    if look.rim:
        _fill(rows, (50, LOWEST - ROWS_PER_MM * look.rim, 270, _VAT), 48.0)
    if look.pushed:
        down = [list(rows[-1]) for _ in range(look.pushed)]
        rows = [*rows, *down][-HEIGHT:]
    draws = random.Random(seed)
    return bytes(
        min(
            255,
            max(
                0,
                round(
                    value * (look.light + look.lamp * (1 - x / WIDTH))
                    + draws.gauss(0, look.noise)
                ),
            ),
        )
        for row in rows
        for x, value in enumerate(row)
    )


# As far as the middle of the picture is from the eye, in points.
_FOCAL = 246.0
# The plate, the vat, and how far the rim of the vat is under what is lowest.
_PLATE_MM, _VAT_MM = (218.0, 123.0), (260.0, 160.0)
_RIM_MM: float = -5.0

# Of a column: how far it is from the middle to the right and to the back, then
# its width and its depth.
Column = Tuple[float, float, float, float]
# From which height that was printed to which other, and what is there.
Piece = Tuple[float, float, Column]
_Point = Tuple[float, float]


def _shape(rows: List[List[float]], points: List[_Point], grey: float) -> None:
    """Fill the shape, without a hollow, that has these corners."""
    for y in range(HEIGHT):
        crossed = [
            x0 + (y + 0.5 - y0) * (x1 - x0) / (y1 - y0)
            for (x0, y0), (x1, y1) in zip(points, points[1:] + points[:1])
            if (y0 <= y + 0.5) != (y1 <= y + 0.5)
        ]
        if crossed:
            left, right = max(0, round(min(crossed))), min(WIDTH, round(max(crossed)))
            rows[y][left:right] = [grey] * max(0, right - left)


def _around(points: List[_Point]) -> List[_Point]:
    """The corners of the smallest shape without a hollow that holds *points*."""

    def side(ordered: List[_Point]) -> List[_Point]:
        kept: List[_Point] = []
        for x, y in ordered:
            while len(kept) > 1:
                (x0, y0), (x1, y1) = kept[-2:]
                if (x1 - x0) * (y - y0) > (y1 - y0) * (x - x0):
                    break
                kept.pop()
            kept.append((x, y))
        return kept[:-1]

    ordered = sorted(points)
    return side(ordered) + side(ordered[::-1])


def seen_from(
    distance: float, up: float, *pieces: Piece, turned: float = 0
) -> Callable[[Look, int], bytes]:
    """What draws a look for a camera that far from the middle of the plate and
    that high over the lowest part of a sound model, turned towards the
    printer: to the front of it, or so many degrees around it. The model is made
    of *pieces*; of the look, only the height, the resin and the noise count."""
    tilt: float = math.atan2(up - 40, distance)
    around: float = math.radians(turned)

    def behind(x: float, y: float) -> float:
        """How far that is behind the middle, as the camera has it."""
        return x * math.sin(around) + y * math.cos(around)

    def at(x: float, y: float, z: float) -> _Point:
        aside = x * math.cos(around) - y * math.sin(around)
        away, above = behind(x, y) + distance, z - up
        depth = max(1.0, away * math.cos(tilt) - above * math.sin(tilt))
        height = above * math.cos(tilt) + away * math.sin(tilt)
        return WIDTH / 2 + _FOCAL * aside / depth, HEIGHT / 2 - _FOCAL * height / depth

    def flat(where: Column, z: float) -> List[_Point]:
        x, y, width, deep = where
        return [
            at(x + right * width / 2, y + far * deep / 2, z)
            for right, far in ((-1, -1), (1, -1), (1, 1), (-1, 1))
        ]

    def block(
        rows: List[List[float]],
        where: Column,
        low: float,
        high: float,
        greys: Tuple[float, float, float],
    ) -> None:
        """Its sides, then what is under or over it if that is seen."""
        sides, under, over = greys
        _shape(rows, _around(flat(where, low) + flat(where, high)), sides)
        if low > up:
            _shape(rows, flat(where, low), under)
        elif high < up:
            _shape(rows, flat(where, high), over)

    # What is nearest is drawn last.
    far_first: List[Piece] = sorted(
        pieces, key=lambda piece: -behind(piece[2][0], piece[2][1])
    )

    def model(rows: List[List[float]], look: Look) -> None:
        z, resin = look.printed_mm, look.resin
        for since, until, where in far_first if look.model is not None else ():
            if since < z:
                greys = (resin, 0.8 * resin, resin)
                block(rows, where, z - min(until, z), z - since, greys)

    def drawn(look: Look, seed: int = 1) -> bytes:
        rows = [
            [140 + 20 * y / HEIGHT - abs(x - WIDTH / 2) / 10 for x in range(WIDTH)]
            for y in range(HEIGHT)
        ]
        z = look.printed_mm
        _shape(rows, flat((0.0, 0.0, *_VAT_MM), _RIM_MM), 45)
        if z <= up:
            # The plate hides the model that hangs from it, and not from below.
            model(rows, look)
        block(rows, (0.0, 0.0, *_PLATE_MM), z, z + 12, (190, 140, 200))
        if z > up:
            model(rows, look)
        block(rows, (0.0, 0.0, 40.0, 20.0), z + 12, z + 300, (80, 80, 80))
        draws = random.Random(seed)
        return bytes(
            min(255, max(0, round(value + draws.gauss(0, look.noise))))
            for row in rows
            for value in row
        )

    return drawn
