import io
from typing import Any, List
from unittest import TestCase

import png
from pyexpect import expect

from mariner.tests.pixels import decode_png


def _encode(rows: List[Any], compression: int) -> bytes:
    out = io.BytesIO()
    png.Writer(4, 2, greyscale=False, bitdepth=8, compression=compression).write(
        out, rows
    )
    return out.getvalue()


class DecodePNGTest(TestCase):
    ROWS: List[List[int]] = [
        [10, 20, 30] * 4,
        [200, 100, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9],
    ]

    def test_the_same_pixels_give_one_digest_whatever_the_compression(self) -> None:
        fast = _encode(self.ROWS, 1)
        best = _encode(self.ROWS, 9)
        decoded = decode_png(fast)
        expect(decoded.pixel_digest).to_equal(decode_png(best).pixel_digest)
        expect((decoded.width, decoded.height)).to_equal((4, 2))
        expect((decoded.planes, decoded.bitdepth, decoded.alpha)).to_equal(
            (3, 8, False)
        )

    def test_another_pixel_gives_another_digest(self) -> None:
        changed = [list(row) for row in self.ROWS]
        changed[1][11] += 1
        digest = decode_png(_encode(changed, 6)).pixel_digest
        expect(digest == decode_png(_encode(self.ROWS, 6)).pixel_digest).to_equal(False)
