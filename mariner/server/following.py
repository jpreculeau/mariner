"""Following a print from its beginning to its end, whoever is looking.

The history of prints learns from the readings of the printer's status. The
page and a slicer's connection read it while they are there; this reads it
when they are not, so that a print is recorded to its end with no page open.

The status is asked for through the same way in as everybody else (see
``printer_access``), and only if nobody's reading was recorded lately: with a
page open, this one asks the printer nothing. The one command this can lead
to is the pause of a print whose adhesion is to be checked (see ``adhesion``),
which is then looked at every time.
"""

import logging
import threading
import time
from time import sleep
from typing import Optional

from mariner import config
from mariner.printer import PrinterState
from mariner.server import adhesion, home_assistant
from mariner.server.api import note_status
from mariner.server.printer_access import last_known, shared_status
from mariner.server.providers.sdcp.history import PrintRecorder, recorder

logger: logging.Logger = logging.getLogger(__name__)

# A printer that does not answer is asked half as often each time, down to
# once in this long: being told nothing holds the line for seconds. With those
# seconds it stays under ``history.MAX_UNWATCHED_SECONDS``, past which nobody
# is taken to have been looking.
SILENT_INTERVAL_SECS: float = 40.0
# A printer silent for this long in the middle of a print is worth a visit.
SILENT_PRINT_SECS: float = 120.0


class Follower(threading.Thread):
    def __init__(self) -> None:
        super().__init__(name="print-follower", daemon=True)
        # How many readings in a row the printer has not answered.
        self._unanswered = 0
        # When looking last failed, and whether that was said.
        self._failed_at: Optional[float] = None
        # Whether the printer was said to be silent, since it last printed.
        self._silence_told = False

    def run(self) -> None:
        while True:
            # The shorter of the two waits, whatever the printer is doing:
            # a print started from Meepearl is then noticed early.
            sleep(config.get_follow_printing_secs())
            self.look_if_due()

    def _tell_of_silence(self, history: PrintRecorder) -> None:
        """Have it known, once, that the printer went silent while printing."""
        if history.unseen_for() < SILENT_PRINT_SECS:
            self._silence_told = False
            return
        known = last_known()
        if self._silence_told or known is None:
            return
        if known[0].state == PrinterState.CLOSED:
            self._silence_told = True
            home_assistant.tell(
                home_assistant.Event.PRINTER_SILENT, history.store.open_print()[0]
            )

    def look_if_due(self) -> None:
        """Read and record the status, if nobody has done so lately."""
        try:
            history = recorder()
            if history is None:
                return
            self._tell_of_silence(history)
            if not self._due(history):
                return
            status, selected_file = shared_status()
            _, details = note_status(status, selected_file)
            adhesion.look(status, selected_file, details.get("current_layer"))
        except Exception:
            # Whatever it is, the prints to come are to be followed.
            if self._failed_at is None:
                logger.warning("Could not follow the printer", exc_info=True)
            self._failed_at = time.monotonic()
            return
        self._failed_at = None
        if status.state == PrinterState.CLOSED:
            self._unanswered += 1

    def _due(self, history: PrintRecorder) -> bool:
        now = time.monotonic()
        if self._failed_at is not None:
            return now - self._failed_at >= SILENT_INTERVAL_SECS
        if adhesion.under_way() and not self._unanswered:
            return True
        known = last_known()
        observed_at = history.observed_at
        if known is None or observed_at is None:
            # Nothing yet, or a command since that may have changed it all.
            return True
        state = known[0].state
        if state != PrinterState.CLOSED:
            self._unanswered = 0
        if (
            state in (PrinterState.IDLE, PrinterState.CLOSED)
            # Until the end of a print is settled, it is followed as one.
            and history.store.open_task_id() is None
        ):
            interval = config.get_follow_idle_secs()
        else:
            interval = config.get_follow_printing_secs()
        for _ in range(1, self._unanswered):
            interval = min(2 * interval, SILENT_INTERVAL_SECS)
        return now - observed_at >= interval


def start() -> None:
    """Follow the printer for as long as Meepearl runs, unless told not to."""
    if config.get_follow_enabled() and config.get_sdcp_history_enabled():
        Follower().start()
