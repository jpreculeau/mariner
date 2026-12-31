"""Pausing a print early on, to see that it holds on the plate.

A print that comes off the plate goes on to its end for nothing, resin and
hours lost, and is best seen in its first millimetres. When asked to, for all
prints or for one, Meepearl pauses the print once, in layers of nothing but
supports (see ``supports``), and leaves it so: whoever comes and looks resumes
it, or cancels it.

What it never does: pause a print it was not started for, pause twice, or
pause late. Past the layers that were found to do, there is no pause. Nothing
is kept from one start of Meepearl to the next, so a restart drops the pause.

``following`` is what looks at the print and calls ``look``.
"""

import logging
import threading
import time
from enum import Enum
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from mariner import config
from mariner.exceptions import CommandNotSent
from mariner.file_formats.layers import UnreadableLayers
from mariner.file_formats.reading import MalformedFile
from mariner.printer import PrinterState, PrintStatus
from mariner.server import home_assistant
from mariner.server.files import resolve_in_files_directory
from mariner.server.printer_access import (
    TRANSIENT_ERRORS,
    file_just_started,
    pause_print_if,
    same_file,
)
from mariner.server.supports import Stretch, find_stretch

logger: logging.Logger = logging.getLogger(__name__)


# Without an answer for this long, the printer may have been switched off and the
# same file started again on its own screen: that print is not ours to pause.
_SILENCE_SECS = 30.0
# So is one whose layers begin again. By less, it is a first layer read too high.
_LAYERS_BACK = 5


class Progress(Enum):
    """How far the check of a print has come, as the page is told."""

    # The file is being read to find where to pause.
    SEARCHING = "searching"
    PLANNED = "planned"
    # The file has no stretch of supports to pause in, as far as can be told.
    NOWHERE = "nowhere"
    # The command was sent; the printer has yet to say that it is paused.
    ASKED = "asked"
    PAUSED = "paused"
    # The print went past before the pause could be asked for.
    MISSED = "missed"
    # The pause was asked for and the print went on.
    FAILED = "failed"
    # Paused and resumed, by whoever: there is nothing more to say.
    DONE = "done"


# The pause is still to be made.
_TO_COME: Tuple[Progress, ...] = (Progress.SEARCHING, Progress.PLANNED, Progress.ASKED)


class _Check:
    """The check of one print. Changed under ``_lock`` only."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.progress: Progress = Progress.SEARCHING
        self.stretch: Optional[Stretch] = None
        # The last layer it was seen printing.
        self.printed: Optional[int] = None
        # When the printer last answered.
        self.answered_at: float = time.monotonic()


# Never held while the printer is spoken to or a file is read.
_lock = threading.Lock()
# That of the last print started from Meepearl, until it ends. Guarded by _lock.
_check: Optional[_Check] = None
# One file is read at a time: two would take twice the memory.
_searching = threading.Lock()


def can_be_done() -> bool:
    """Whether prints are followed: without that, nobody would pause them."""
    return config.get_follow_enabled() and config.get_sdcp_history_enabled()


def can_be_done_for(relative_path: str) -> bool:
    """Whether the print of this file could be paused: only the layers of a
    ``.ctb`` or of a ``.goo`` are read."""
    return can_be_done() and relative_path.lower().endswith((".ctb", ".goo"))


def forget() -> None:
    """The print that was to be checked is no more, or may not be."""
    global _check
    with _lock:
        _check = None


def print_started(relative_path: str, wanted: Optional[bool]) -> None:
    """Meepearl started a print, to be checked if *wanted* or the settings say."""
    global _check
    path = resolve_in_files_directory(relative_path)
    if wanted is None:
        wanted = config.get_adhesion_check()
    if not wanted or path is None or not can_be_done():
        forget()
        return
    check = _Check(path)
    with _lock:
        _check = check
    # Not here: it takes seconds, and the first layers take minutes.
    threading.Thread(
        target=_search, args=(check,), name="adhesion-check", daemon=True
    ).start()


def _search(check: _Check) -> None:
    stretch = None
    try:
        with _searching:
            if _check is check:
                # Given up once the print is no more: the next one waits.
                stretch = find_stretch(check.path, lambda: _check is check)
    except (MalformedFile, UnreadableLayers) as error:
        logger.info("No pause to check adhesion: %s", error)
    except Exception:
        logger.warning("Could not look for where to pause", exc_info=True)
    with _lock:
        check.stretch = stretch
        check.progress = Progress.NOWHERE if stretch is None else Progress.PLANNED


def under_way() -> bool:
    """Whether there is a print to look at every time."""
    check = _check
    return check is not None and check.progress in (*_TO_COME, Progress.PAUSED)


def _is_of(check: _Check, selected_file: str) -> bool:
    printing = resolve_in_files_directory(selected_file) if selected_file else None
    return printing is not None and same_file(printing, check.path)


def look(status: PrintStatus, selected_file: str, layer: Optional[int]) -> None:
    """Take in how far the print has come, and pause it if this is the time."""
    check = _check
    if check is None or status.state == PrinterState.CLOSED:
        return
    now = time.monotonic()
    if now - check.answered_at >= _SILENCE_SECS:
        if (status.state == PrinterState.IDLE and not status.counters_seen) or (
            status.state != PrinterState.IDLE and (not selected_file or layer is None)
        ):
            # It answers again, but not enough to tell: the next one may.
            return
        logger.info("The printer was out of reach: no pause to check adhesion")
        if (
            check.progress in _TO_COME
            and status.state == PrinterState.PRINTING
            and layer is not None
            and layer >= (check.printed or 0)
            and _is_of(check, selected_file)
        ):
            # The same print by all appearances, though not surely: told of,
            # but not paused.
            _went_on(check)
        _end(check)
        return
    check.answered_at = now
    if status.state == PrinterState.IDLE:
        # For a moment after a print is started, the printer still rests.
        if status.counters_seen and file_just_started() is None:
            _end(check)
        return
    if status.state not in (PrinterState.PRINTING, PrinterState.PAUSED):
        return
    if not selected_file or layer is None:
        return
    if not _is_of(check, selected_file):
        # Started from the printer's own screen, after the one to check.
        _end(check)
        return
    if (
        status.state == PrinterState.PRINTING
        and check.printed is not None
        and layer < check.printed - _LAYERS_BACK
    ):
        _end(check)
        return
    if _moved_on(check, status.state, layer):
        _pause(check)


def _end(check: _Check) -> None:
    global _check
    with _lock:
        if _check is check:
            _check = None


def _moved_on(check: _Check, state: PrinterState, layer: int) -> bool:
    """Note how far *check* has come. Whether it is time to pause."""
    paused = state == PrinterState.PAUSED
    with _lock:
        stretch = check.stretch
        if not paused:
            check.printed = layer
        elif check.printed is None:
            return False
        else:
            # The plate is up: how high says nothing of the layer.
            layer = check.printed
        if stretch is None:
            return False
        if check.progress == Progress.PLANNED:
            if paused:
                # Paused there by somebody: they are looking at it. It may
                # have gone on by a layer since it was last looked at.
                if layer + 1 >= stretch.pause_at:
                    check.progress = Progress.DONE
            elif layer > stretch.no_later_than:
                check.progress = Progress.MISSED
                logger.warning("Too late to pause the print to check adhesion")
                _went_on(check)
            elif layer >= stretch.pause_at:
                return True
        elif check.progress == Progress.ASKED:
            if paused:
                _is_paused(check)
            elif layer > stretch.no_later_than + 1:
                check.progress = Progress.FAILED
                logger.warning("The print went on after it was told to pause")
                _went_on(check)
        elif check.progress == Progress.PAUSED and not paused:
            check.progress = Progress.DONE
    return False


def _is_paused(check: _Check) -> None:
    """The printer did pause: somebody is to go and look."""
    check.progress = Progress.PAUSED
    home_assistant.tell(home_assistant.Event.CHECK_PAUSE, check.path.name)


def _went_on(check: _Check) -> None:
    """Whoever counted on the pause to look at the plate waits for nothing."""
    home_assistant.tell(home_assistant.Event.CHECK_MISSED, check.path.name)


def _pause(check: _Check) -> None:
    # Here, not at the top: it imports this module.
    from mariner.server.api import note_status

    def still(status: PrintStatus, selected_file: str) -> bool:
        """Whether all that made it the time holds for the status just read."""
        _, details = note_status(status, selected_file)
        layer = details.get("current_layer")
        if (
            status.state != PrinterState.PRINTING
            or layer is None
            or not _is_of(check, selected_file)
        ):
            return False
        with _lock:
            stretch = check.stretch
            if (
                _check is not check
                or check.progress != Progress.PLANNED
                or stretch is None
                or not stretch.pause_at <= layer <= stretch.no_later_than
            ):
                return False
            # Before it is sent: whatever comes of it, it is sent once.
            check.progress = Progress.ASKED
        return True

    try:
        if pause_print_if(still):
            logger.info("Paused the print to check that it holds on the plate")
    except CommandNotSent:
        # The printer never got it: the next look may still be in time.
        with _lock:
            check.progress = Progress.PLANNED
    except TRANSIENT_ERRORS:
        # It may have: what it does next will tell.
        logger.warning("The printer did not confirm the pause")


def shown(status: PrintStatus, selected_file: str) -> Optional[Dict[str, Any]]:
    """What the page is told of the check of the print under way, if any."""
    check = _check
    if check is None or status.state in (PrinterState.IDLE, PrinterState.CLOSED):
        return None
    if not _is_of(check, selected_file):
        return None
    with _lock:
        if check.progress == Progress.ASKED and status.state == PrinterState.PAUSED:
            # Told to the page before it is looked at again, and resumed.
            _is_paused(check)
        progress, stretch = check.progress, check.stretch
    if progress == Progress.DONE:
        return None
    return {
        "progress": progress.value,
        "pause_at": None if stretch is None else stretch.pause_at,
    }
