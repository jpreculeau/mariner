"""Comparing pictures by what they show, not by the bytes of the file.

The bytes of a PNG depend on the zlib that compressed it: another build
(zlib-ng, say) makes a different file from the same pixels. What matters
is the picture, so tests decode the file and compare its size, its kind
and a digest of the pixels it holds.
"""

import hashlib
from typing import NamedTuple

import png


class DecodedPNG(NamedTuple):
    width: int
    height: int
    bitdepth: int
    greyscale: bool
    alpha: bool
    planes: int
    # SHA-256 of every row of decoded pixels, top to bottom.
    pixel_digest: str


def decode_png(data: bytes) -> DecodedPNG:
    """What the PNG *data* shows: its size, its kind, a digest of its pixels."""
    width, height, rows, info = png.Reader(bytes=data).read()
    digest = hashlib.sha256()
    for row in rows:
        digest.update(bytes(row))
    return DecodedPNG(
        width=width,
        height=height,
        bitdepth=info["bitdepth"],
        greyscale=info["greyscale"],
        alpha=info["alpha"],
        planes=info["planes"],
        pixel_digest=digest.hexdigest(),
    )
