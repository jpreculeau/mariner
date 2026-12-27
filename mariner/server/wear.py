"""What prints wear: the film of the vat, by the layers pulled off it, and the
screen, by the time it is lit.

Every layer counts, of prints that were stopped or failed as well. The sums only
go up: what was changed, and when, is for ``upkeep`` to know. They are kept
apart from the history, which holds the last prints only.
"""

import json
import logging
import os
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable, Optional, Tuple

from mariner.file_formats import SlicedModelFile

logger: logging.Logger = logging.getLogger(__name__)

# How long a layer is exposed, the first ones, and how many these are.
Exposure = Tuple[float, float, int]


def exposure_of(sliced: SlicedModelFile) -> Optional[Exposure]:
    """What *sliced* says of it; None if it does not."""
    if not sliced.exposure_secs:
        return None
    first = sliced.bottom_exposure_secs or sliced.exposure_secs
    return (sliced.exposure_secs, first, sliced.bottom_layers)


@dataclass(frozen=True)
class Worn:
    layers: int = 0
    exposed_secs: float = 0.0
    # Layers of files that do not say for how long.
    unexposed_layers: int = 0
    print_secs: int = 0

    def __add__(self, other: "Worn") -> "Worn":
        return Worn(
            self.layers + other.layers,
            self.exposed_secs + other.exposed_secs,
            self.unexposed_layers + other.unexposed_layers,
            self.print_secs + other.print_secs,
        )


@dataclass(frozen=True)
class Done:
    """What was done of a print."""

    task_id: str
    begin_time: int
    layers: int
    secs: int
    exposure: Optional[Exposure]

    def worn(self) -> Worn:
        layers = max(0, self.layers)
        secs = max(0, self.secs)
        if self.exposure is None:
            return Worn(layers, 0.0, layers, secs)
        each, first, how_many = self.exposure
        bottom = min(layers, how_many)
        return Worn(layers, bottom * first + (layers - bottom) * each, 0, secs)


class Wear:
    """Not safe for threads by itself: the history calls it under its lock."""

    def __init__(self, path: Path, history: Iterable[Done]) -> None:
        """*history*: the prints known already, the last one first, for when
        nothing was kept."""
        self._path = path
        self.worn = Worn()
        # When the first print that is counted began.
        self.since: Optional[int] = None
        # The print counted last: written before the history is, it could be
        # closed again after a power cut.
        self._last: Optional[str] = None
        # Whether what was kept could be read, or there was none. If not, it may
        # be the next time: nothing is written over it.
        self.is_known = True
        if not self._load():
            for done in reversed(list(history)):
                self._add(done)
            # Now: the history lets go of its oldest print with the next one.
            self._write()

    def _load(self) -> bool:
        try:
            kept = json.loads(self._path.read_bytes().decode("utf-8"))
            worn = Worn(**kept["worn"])
            since, last = kept["since"], kept["last"]
        except FileNotFoundError:
            return False
        except OSError as error:
            logger.warning("The count of layers cannot be read: %s", error)
            self.is_known = False
            return False
        except (ValueError, RecursionError, KeyError, TypeError):
            logger.warning("Starting the count of layers again: not readable")
            return False
        numbers = asdict(worn).values()
        if not all(type(n) in (int, float) and 0 <= n < 1e12 for n in numbers):
            return False
        if not (since is None or type(since) is int):
            return False
        self.worn, self.since, self._last = worn, since, last
        return True

    def _add(self, done: Done) -> None:
        self.worn += done.worn()
        self._last = done.task_id
        if self.since is None:
            self.since = done.begin_time

    def has(self, task_id: str) -> bool:
        """Whether that print is the one counted last."""
        return task_id == self._last

    def note(self, done: Done) -> None:
        """Count a print that ended."""
        if self.has(done.task_id):
            return
        self._add(done)
        self._write()

    def _write(self) -> None:
        if not self.is_known or self._last is None:
            return
        kept = {"worn": asdict(self.worn), "since": self.since, "last": self._last}
        being_written = self._path.with_suffix(".tmp")
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            with open(being_written, "w", encoding="utf-8") as file:
                json.dump(kept, file)
                file.flush()
                # The power often goes with the printer once its print is over.
                os.fsync(file.fileno())
            os.replace(being_written, self._path)
        except OSError as error:
            logger.warning("Could not keep the count of layers: %s", error)
