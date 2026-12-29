"""How fast the layers of the print in progress go by.

The time a sliced file says a print takes is the slicer's guess. Once a few
layers have gone by, the time they took says more. This only looks at the
layers shown by the status reads there are: it asks the printer nothing.
"""

from collections import deque
from typing import Deque, Optional, Tuple

# How many layer changes are remembered: enough to even out the polls that
# see a layer a moment late, few enough to follow a print whose layers change
# pace (the first ones are exposed much longer).
_KEEP = 10
# How many layers must lie between the oldest and the newest of what is
# remembered before they are trusted.
_MIN_LAYERS = 5


class LayerPace:
    """The pace of a print, from when each layer was first seen."""

    def __init__(self) -> None:
        # (time, layer), oldest first.
        self._seen: Deque[Tuple[float, int]] = deque(maxlen=_KEEP)

    def clear(self) -> None:
        self._seen.clear()

    def observe(self, layer: int, now: float) -> None:
        """Note that *layer* was current at *now* (a monotonic time)."""
        if self._seen:
            last = self._seen[-1][1]
            if layer == last:
                return
            if layer < last:
                # Another print, or the same read again from the top.
                self._seen.clear()
        self._seen.append((now, layer))

    def seconds_per_layer(self) -> Optional[float]:
        """The pace of the latest layers, or None while they are too few."""
        if len(self._seen) < 2:
            return None
        (first_at, first_layer), (last_at, last_layer) = self._seen[0], self._seen[-1]
        if last_layer - first_layer < _MIN_LAYERS or last_at <= first_at:
            return None
        return (last_at - first_at) / (last_layer - first_layer)
