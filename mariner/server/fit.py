"""Whether a file was sliced for the printer it is about to be printed on.

Nobody has to say what the printer is: its screen is told by the files whose
print completed on it. It is known before any print where a profile is chosen
for the printer, or ``[sdcp] resolution`` and ``xyz_size`` are set. Without
any of these, nothing is said of any file.
"""

import math
import re
from typing import Any, Dict, List, Optional, Sequence

from mariner import config
from mariner.file_formats import SlicedModelFile
from mariner.server.providers.sdcp.history import Screen, recorder

# Slicers do not all round the size of a screen alike.
_SIZE_TOLERANCE = 0.02
# Nor do they all count the few columns some screens have beyond what they
# show: 4096 for one, 4098 for the other.
_PIXEL_TOLERANCE = 0.001
# Of a height, which is worked out from the layers.
_HEIGHT_TOLERANCE_MM = 0.1


def screen_of(sliced: SlicedModelFile) -> Screen:
    """The screen *sliced* was made for: its pixels, and its size in mm."""
    return (sliced.resolution, (sliced.bed_size_mm[0], sliced.bed_size_mm[1]))


def _numbers(text: str) -> List[float]:
    parts = re.split(r"\s*[xX]\s*", text.strip())
    try:
        numbers = [float(part) for part in parts]
    except ValueError:
        return []
    return numbers if all(math.isfinite(n) for n in numbers) else []


def _configured() -> Optional[Screen]:
    """The screen the settings give, 0 by 0 for the half they do not."""
    pixels = _numbers(config.get_sdcp_resolution())
    size = _numbers(config.get_sdcp_xyz_size())
    if len(pixels) != 2 and len(size) != 3:
        return None
    return (
        (int(pixels[0]), int(pixels[1])) if len(pixels) == 2 else (0, 0),
        (size[0], size[1]) if len(size) == 3 else (0.0, 0.0),
    )


def _alike(one: Sequence[float], other: Sequence[float], tolerance: float) -> bool:
    """Whether two pairs agree, in either order, or one of them says nothing.

    Which side of a screen comes first depends on the slicer.
    """
    if min(one) <= 0 or min(other) <= 0:
        return True
    return all(
        abs(a - b) <= tolerance * max(a, b) for a, b in zip(sorted(one), sorted(other))
    )


def _same_pixels(one: Screen, other: Screen) -> bool:
    return _alike(one[0], other[0], _PIXEL_TOLERANCE)


def _same_size(one: Screen, other: Screen) -> bool:
    return _alike(one[1], other[1], _SIZE_TOLERANCE)


def fits(sliced: SlicedModelFile) -> bool:
    """Whether *sliced* is positively for the printer that the settings give.

    Not the opposite of ``misfit``, which says nothing where nothing is known.
    """
    printer, made_for = _configured(), screen_of(sliced)
    return (
        printer is not None
        and all(min(sides) > 0 for sides in (*printer, *made_for))
        and _same_pixels(made_for, printer)
        and _same_size(made_for, printer)
    )


def misfit(sliced: SlicedModelFile) -> Optional[Dict[str, Any]]:
    """What tells that *sliced* is for another printer, or None.

    A file is let through on the least match: this is for the one sliced
    with the wrong printer chosen, and must not cry wolf.
    """
    history = recorder()
    known = history.store.screens_printed_on() if history else []
    configured = _configured()
    if configured is not None:
        known.insert(0, configured)
    if not known:
        return None
    made_for = screen_of(sliced)
    if any(_same_pixels(made_for, k) and _same_size(made_for, k) for k in known):
        return None
    # Said against the screen it comes closest to.
    closest = next((k for k in known if _same_pixels(made_for, k)), known[0])
    differs, sides = (
        ("size", (made_for[1], closest[1]))
        if _same_pixels(made_for, closest)
        else ("resolution", (made_for[0], closest[0]))
    )
    return {
        "differs": differs,
        "file": list(sides[0]),
        "printer": list(sides[1]),
        "sliced_for": sliced.printer_name or None,
    }


def too_tall(sliced: SlicedModelFile) -> Optional[float]:
    """How high the printer goes, in mm, where *sliced* is taller than that."""
    size = _numbers(config.get_sdcp_xyz_size())
    if len(size) != 3 or not 0 < size[2] < sliced.height_mm - _HEIGHT_TOLERANCE_MM:
        return None
    return size[2]


def vat_exceeded(sliced: SlicedModelFile) -> Optional[float]:
    """What the vat holds, in ml, where *sliced* takes more than that."""
    vat_ml = config.get_vat_ml()
    return vat_ml if vat_ml is not None and sliced.volume_ml > vat_ml else None
