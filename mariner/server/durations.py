"""How long a print takes on this printer, by how long those before it took.

A slicer works out the time a print takes for a printer as it is described to
it: how fast the plate really goes, and what the printer does between layers,
it does not know. The prints that went to their end say it: what they took,
against what their files said.
"""

from statistics import median
from typing import List, Optional

from mariner.file_formats import SlicedModelFile
from mariner.server.fit import screen_of
from mariner.server.providers.sdcp.history import (
    PAUSED,
    SCREEN,
    SLICED_FOR_SECS,
    TaskRecord,
    TaskStatus,
    recorder,
)

# How many prints of other files it takes to say something of one, and of how
# many of the last ones it is said.
_AT_LEAST = 3
_AT_MOST = 10
# A print that took so much less or more says nothing of the others: its file
# was wrong, or its time was badly read.
_LEAST_RATIO, _MOST_RATIO = 0.5, 2.5
# Of a print said to be shorter, the start and the end count for too much.
_SHORTEST_SECS = 300


def _ratio(task: TaskRecord) -> Optional[float]:
    """How long *task* took for each second its file said; None if not known."""
    said = task.extra.get(SLICED_FOR_SECS)
    if (
        task.status != TaskStatus.COMPLETED
        or task.extra.get(PAUSED)
        or type(said) is not int
        or said < _SHORTEST_SECS
    ):
        return None
    ratio = (task.end_time - task.begin_time) / said
    return ratio if _LEAST_RATIO <= ratio <= _MOST_RATIO else None


class PastPrints:
    """The prints there are to go by, read once for as many files as wanted."""

    def __init__(self) -> None:
        history = recorder()
        self._tasks: List[TaskRecord] = (
            [task for task in history.store.finished_tasks() if _ratio(task)]
            if history is not None
            else []
        )

    def expected_secs(self, name: str, sliced: SlicedModelFile) -> Optional[int]:
        """How long the print of the file *name* should take, or None where
        nothing says better than the file."""
        said = sliced.print_time_secs
        if not self._tasks or said <= 0:
            return None
        (x, y), (width, height) = screen_of(sliced)
        screen = [x, y, width, height]
        # Those of another printer, had before this one, say nothing of it.
        here = [task for task in self._tasks if task.extra.get(SCREEN) == screen]
        same = [
            task
            for task in here
            if task.filename == name and task.extra[SLICED_FOR_SECS] == said
        ]
        by = same or (here if len(here) >= _AT_LEAST else [])
        if not by:
            return None
        return round(said * median(_ratio(task) or 1.0 for task in by[:_AT_MOST]))
