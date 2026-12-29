"""What is told elsewhere of the print under way, in one place.

Taken from the last reading of the printer's status, whoever asked for it:
telling others how a print goes never asks the printer anything.
"""

import threading
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Mapping, Optional, Tuple

from mariner.printer import PrinterState

# What each state is called outside of Meepearl.
_NAMES: Dict[PrinterState, str] = {
    PrinterState.IDLE: "idle",
    PrinterState.STARTING_PRINT: "starting",
    PrinterState.PRINTING: "printing",
    PrinterState.PAUSED: "paused",
    PrinterState.CLOSED: "unreachable",
}
# In that order wherever the possible ones are listed.
STATES: Tuple[str, ...] = tuple(_NAMES.values())

_1970 = datetime(1970, 1, 1, tzinfo=timezone.utc)

_lock = threading.Lock()
_told: Optional[Dict[str, Any]] = None


def note(
    state: PrinterState, file: str, progress: float, details: Mapping[str, Any]
) -> None:
    """Take in what was just read of the printer."""
    global _told
    printing = state not in (PrinterState.IDLE, PrinterState.CLOSED)
    known = printing and not details.get("progress_unknown")
    ends_at = details.get("ends_at")
    left = details.get("time_left_secs")
    told = {
        "state": _NAMES[state],
        "file": file.rsplit("/", 1)[-1] if printing and file else None,
        "progress": round(progress, 1) if known else None,
        "layer": details.get("current_layer"),
        "layers": details.get("layer_count"),
        # To the minute: it moves by a few seconds at every reading.
        "minutes_left": None if left is None else round(left / 60),
        "ends_at": None if ends_at is None else _moment(60 * round(ends_at / 60)),
    }
    with _lock:
        _told = told


def _moment(secs: int) -> str:
    # A file can say that it takes a century, which the clock of a 32-bit
    # system does not go to.
    return (_1970 + timedelta(seconds=secs)).isoformat()


def now() -> Optional[Dict[str, Any]]:
    """How it goes, to be put in JSON; None before the first reading."""
    # Here, not at the top: it imports what tells this module.
    from mariner.server import waiting

    with _lock:
        told = _told
    if told is None:
        return None
    waits = waiting.shown()["waiting"]
    starts_at = None if waits is None else waits["starts_at"]
    if starts_at is not None and waits["stir"]:
        # The print, not the stirring before it.
        starts_at += 60 * waits["stir"] + waiting.STIR_BESIDES_SECS
    return {
        **told,
        # The print set for later, or that waits to be warm.
        "waiting": None if waits is None else waits["file"],
        "starts_at": None if starts_at is None else _moment(60 * round(starts_at / 60)),
    }


def forget() -> None:
    """As if Meepearl had just been started. For tests."""
    global _told
    with _lock:
        _told = None
