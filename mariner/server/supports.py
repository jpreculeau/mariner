"""Where, near its beginning, a print is made of nothing but supports.

Asked before a print is paused to see whether it holds on the plate: a pause
can leave a line on what is being printed, which does not matter on a support
and does on the model.

A file does not say what is a support. It is told from its shape, layer after
layer from the plate: first large sections, the raft, then many small ones
that keep their size. The first thing that does not fit (a section that
starts on nothing, that is large, or that grows) ends the stretch, since the
model may begin there. When in doubt there is no such stretch, and no pause.

A plate printed flat with letters or pins on it looks the same from below. What
tells is above: a support always carries something, so where one of the small
sections ends with nothing over it, or all go on to the end of the file or
further than is looked at, they are the model. This is looked at up to where
the model begins and no further: a small part printed flat beside a model on
supports can still pass for one of them. Following each to its top would mean
reading most of the file, and giving up on files that are fine.
"""

import pathlib
import time
from typing import Callable, List, NamedTuple, Optional

from mariner.file_formats.layers import Layer, LayerReader, resting_on

# How far from the plate supports may begin: past the first few millimetres,
# what does not hold has long come off.
_MAX_LAYERS_BEFORE_SUPPORTS = 120
# How far to look for what they carry: 15 to 20 mm, where a model is often held
# 5 to 10 mm above the plate.
_MAX_LAYERS_LOOKED_AT = 400

# The largest section taken for a support: some 3 mm across.
_MAX_SUPPORT_MM2 = 8.0
# Most supports are much thinner than that. The legs of a figure standing on
# its base are not, and are fewer.
_MAX_USUAL_SUPPORT_MM2 = 2.0
_MIN_SUPPORTS = 8
# How much a support may grow over the smallest it has been, times and plus.
# The tip of a model on a support grows past that within a few layers.
_MAX_GROWTH = 1.6
_MAX_GROWTH_MM2 = 0.1

# After the first layer of supports, those left for them to take hold.
_LAYERS_TO_HOLD = 5
# The pause comes a layer or two after it is asked for, and the layer under
# way is known to within one: the stretch goes on at least this far past it.
LAYERS_TO_SPARE = 4

# Between two layers, so that the printer and the page are served meanwhile.
_REST_SECS = 0.05


class Stretch(NamedTuple):
    """Layers of nothing but supports, numbered from 1 as a print counts them."""

    # Where to pause.
    pause_at: int
    # The last at which a pause may still be asked for.
    no_later_than: int


def _looks_like_supports(areas: List[float]) -> bool:
    return (
        len(areas) >= _MIN_SUPPORTS
        and max(areas) <= _MAX_SUPPORT_MM2
        and sorted(areas)[len(areas) // 2] <= _MAX_USUAL_SUPPORT_MM2
    )


def find_stretch(
    path: pathlib.Path, wanted: Callable[[], bool] = lambda: True
) -> Optional[Stretch]:
    """Where the print of *path* can be paused in its supports, if anywhere.

    Takes seconds on a small board. Raises MalformedFile or UnreadableLayers
    if the layers cannot be read. Gives up, as if there were none, as soon as
    it is no longer *wanted*.
    """
    with open(path, "rb") as file:
        reader = LayerReader(file, path)
        # The first layers are exposed longer: the raft, or part of it.
        start = number = max(1, reader.bottom_count)
        end = min(reader.layer_count, start + _MAX_LAYERS_LOOKED_AT)
        if number >= end or not _has_raft(reader, number - 1):
            return None

        first: Optional[int] = None
        below: Optional[Layer] = None
        # For each section of the layer below, the smallest it has been.
        smallest: List[float] = []
        while number < end:
            if not wanted():
                return None
            layer = reader.layer(number)
            areas: List[float] = [points * reader.point_mm2 for points in layer.points]
            if not areas:
                return None
            fits = _looks_like_supports(areas)
            if below is None:
                if number - start >= _MAX_LAYERS_BEFORE_SUPPORTS:
                    return None
                if fits:
                    first, below, smallest = number, layer, areas
            else:
                under = resting_on(layer, below)
                if len(set().union(*under)) < len(below.points):
                    return None
                held = [sum(smallest[section] for section in found) for found in under]
                if not fits or not all(
                    found and area <= _MAX_GROWTH * least + _MAX_GROWTH_MM2
                    for found, area, least in zip(under, areas, held)
                ):
                    break
                below = layer
                smallest = [min(area, least) for area, least in zip(areas, held)]
            number += 1
            time.sleep(_REST_SECS)

    if first is None or number == end:
        return None
    # The layers first to number - 1, counted from 0, are supports. Counted
    # from 1 that is first + 1 to number.
    no_later_than = number - LAYERS_TO_SPARE
    # A layer earlier than the last one that will do: a look can miss one.
    pause_at = min(first + 1 + _LAYERS_TO_HOLD, no_later_than - 1)
    if pause_at <= first + 1:
        return None
    return Stretch(pause_at, no_later_than)


def _has_raft(reader: LayerReader, number: int) -> bool:
    """Whether the layer *number* has a large section, as a raft does."""
    points = reader.layer(number).points
    return max(points, default=0) * reader.point_mm2 > _MAX_SUPPORT_MM2
