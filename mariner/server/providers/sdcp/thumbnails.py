"""Thumbnail images in the shape SDCP clients expect.

ChituManager does not point an ``<img>`` at the Thumbnail address. It hands
the address to its native side, which downloads the file and saves it under
the address's last path segment, then the page loads it back as
``Download/<segment>`` from a small local HTTP server. Where the native side
saves it depends on the address: only one that contains ``bmp`` goes straight
into ``Download/``, anything else goes into ``Download/OtherFile/``, where the
page never looks. ChiTu firmware serves BMP thumbnails, so the client was
only ever written for those.

So the address ends in ``.bmp``, and what is behind it really is a BMP: the
PNG preview Meepearl already renders, re-encoded here.
"""

import functools
import io
import struct

import png

# BITMAPFILEHEADER (14 bytes) followed by a BITMAPINFOHEADER (40 bytes).
_FILE_HEADER_SIZE: int = 14
_INFO_HEADER_SIZE: int = 40
_PIXELS_OFFSET: int = _FILE_HEADER_SIZE + _INFO_HEADER_SIZE
_BITS_PER_PIXEL: int = 24
# 2835 pixels per metre is 72 DPI, the usual filler for screen images.
_PIXELS_PER_METRE: int = 2835


# Few are kept: one can take three megabytes, and the preview behind it is
# remembered already.
@functools.lru_cache(maxsize=4)
def png_to_bmp(png_bytes: bytes) -> bytes:
    """Re-encode a PNG as an uncompressed 24-bit BMP.

    Memoized on the PNG bytes, which the preview cache already keys on the
    file's version, so a replaced model gets a fresh conversion.
    """
    width, height, rows, _info = png.Reader(bytes=png_bytes).asRGB8()
    # Each BMP row is padded to a multiple of four bytes.
    row_size = (width * 3 + 3) & ~3
    padding = bytes(row_size - width * 3)

    body = io.BytesIO()
    # BMP stores rows bottom-up and each pixel as BGR.
    for row in reversed(list(rows)):
        rgb = bytearray(row)
        bgr = bytearray(len(rgb))
        bgr[0::3] = rgb[2::3]
        bgr[1::3] = rgb[1::3]
        bgr[2::3] = rgb[0::3]
        body.write(bgr)
        body.write(padding)
    pixels = body.getvalue()

    file_header = struct.pack(
        "<2sIHHI", b"BM", _PIXELS_OFFSET + len(pixels), 0, 0, _PIXELS_OFFSET
    )
    info_header = struct.pack(
        "<IiiHHIIiiII",
        _INFO_HEADER_SIZE,
        width,
        height,
        1,  # colour planes
        _BITS_PER_PIXEL,
        0,  # BI_RGB, no compression
        len(pixels),
        _PIXELS_PER_METRE,
        _PIXELS_PER_METRE,
        0,  # palette size
        0,  # important colours
    )
    return file_header + info_header + pixels
