"""Print task history backing SDCP commands 320 and 321.

Meepearl itself keeps no record of past prints, so the provider observes them:
a task opens when a print starts and closes when the printer goes idle. The
store is persisted as JSON so history survives a restart, and bounded so it
cannot grow without limit.
"""

import json
import logging
import math
import os
import threading
import time
import uuid
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from mariner import config
from mariner.server import home_assistant, resins, state
from mariner.server.files import KeptVersion, resolve_in_files_directory, version_of
from mariner.server.printed_files import (
    COMPLETED,
    STOPPED,
    UNKNOWN,
    Ended,
    Printed,
    PrintedFiles,
    moved_name,
)
from mariner.server.wear import Done, Exposure, Wear, Worn

logger: logging.Logger = logging.getLogger(__name__)


class TaskStatus:
    """``TaskStatus`` values from the spec."""

    OTHER = 0
    COMPLETED = 1
    EXCEPTION = 2
    STOPPED = 3


def default_path() -> Path:
    """Where the history is kept: the service writes it, the page reads it."""
    return config.get_sdcp_history_path() or state.directory() / "sdcp_history.json"


# In a task's ``extra``: when it was last seen printing (seconds since 1970).
SEEN_AT: str = "seen_at"
# Between the last look at a print and its end, when nothing was missed.
END_SEEN_SECONDS: int = 120
# And when Meepearl told the printer to stop it. The print is over then,
# unless it is still seen printing after this many seconds: the plate has to
# go up first.
STOP_ASKED_AT: str = "stop_asked_at"
# The name of the resin that was in the vat, where that was said.
RESIN_NAME: str = "resin_name"
STOP_TAKES_SECONDS: int = 120

# How long the progress of a print may go without being written to the disk:
# one writing for each layer would wear the card.
UNSAVED_PROGRESS_SECONDS: float = 60.0

# How much lower a layer may read than it did, for one and the same print. After
# this many seconds unwatched, a print seen at its first layers only is allowed
# less: it has gone further since, unless it was paused.
LAYER_MISREAD: int = 10
LAYER_MISREAD_SECONDS: float = 600.0


# A screen as a file gives it: its pixels, and its size in millimetres.
Screen = Tuple[Tuple[int, int], Tuple[float, float]]

# Where a task keeps the screen its file was made for: four numbers.
SCREEN: str = "Screen"

# What a whole print takes of resin, as its file gives it: millilitres, then
# grams, 0 for what the file does not say.
Resin = Tuple[float, float]

# Where a task keeps the resin of its file, which may be gone or replaced by
# the time the history is read.
RESIN: str = "Resin"

# Where a task keeps how long its layers are exposed: see ``wear``.
EXPOSURE: str = "Exposure"

# Where a task keeps how warm it was meanwhile, where a sensor says so: the
# lowest, the highest, and their unit.
TEMPERATURE: str = "Temperature"

# Where a task keeps the seconds its file says it takes, or 0 if it was not
# seen from its first layers on, and whether it was seen paused: see
# ``durations``.
SLICED_FOR_SECS: str = "SlicedForSecs"
PAUSED: str = "Paused"
FIRST_LAYERS: int = 3

# Where a task keeps which file it was when the print began: its size and its
# date. Not there if the print was first seen further than its first layers:
# the file may have been replaced since it began.
VERSION: str = "Version"

# By more seconds than this, the clock was put right.
CLOCK_PUT_RIGHT: float = 30.0


class TimeLapseStatus:
    NOT_SHOT = 0


@dataclass
class TaskRecord:
    task_id: str
    filename: str
    begin_time: int
    end_time: int = 0
    status: int = TaskStatus.OTHER
    total_layer: int = 0
    already_print_layer: int = 0
    error_status_reason: int = 0
    md5: str = ""
    extra: Dict[str, Any] = field(default_factory=dict)

    @property
    def finished(self) -> bool:
        return self.end_time != 0


# What Home Assistant is told of the end of a print; of any other, that it
# ended.
_ENDS: Dict[int, home_assistant.Event] = {
    TaskStatus.COMPLETED: home_assistant.Event.PRINT_FINISHED,
    TaskStatus.STOPPED: home_assistant.Event.PRINT_STOPPED,
}


class HistoryStore:
    """Thread-safe, bounded, JSON-persisted task history."""

    _path: Path
    _limit: int
    _lock: threading.Lock
    # Newest first, matching the ordered list command 320 expects.
    _tasks: List[TaskRecord]
    # When a task was last closed here, which may be long after it ended;
    # 0 since Meepearl started.
    last_closed_at: int

    def __init__(self, path: Path, limit: int = 50) -> None:
        self._path = path
        self._limit = max(1, limit)
        self._lock = threading.Lock()
        self._tasks = []
        self.last_closed_at = 0
        # How far the clock was from the time that only goes on, when a print
        # was last seen.
        self._clock: Optional[float] = None
        self._saved_at: float = time.monotonic()
        self._load()
        self._printed = PrintedFiles(
            path.with_name("printed_files.json"),
            [_ended(task) for task in self._tasks if task.finished],
        )
        self._wear = Wear(
            path.with_name("wear.json"),
            [_done(task) for task in self._tasks if task.finished],
        )

    def _trim(self) -> None:
        """Drop the oldest tasks beyond the configured limit."""
        while len(self._tasks) > self._limit:
            self._tasks.pop()

    # -- persistence ----------------------------------------------------

    def _load(self) -> None:
        try:
            raw = self._path.read_bytes()
        except OSError:
            return
        try:
            data = json.loads(raw.decode("utf-8"))
        except ValueError:
            logger.warning("SDCP: discarding unreadable history at %s", self._path)
            return
        if not isinstance(data, list):
            return
        loaded: List[TaskRecord] = []
        for entry in data:
            if not isinstance(entry, dict):
                continue
            try:
                record = TaskRecord(**entry)
            except TypeError:
                # A record written by a different version; skip rather than
                # throw the whole history away.
                continue
            if not _has_integer_counters(record):
                continue
            if not (
                isinstance(record.filename, str)
                and isinstance(record.task_id, str)
                and isinstance(record.extra, dict)
            ):
                continue
            loaded.append(record)
        self._tasks = loaded
        self._trim()

    def _save_locked(self) -> None:
        self._saved_at = time.monotonic()
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self._path.with_suffix(self._path.suffix + ".tmp")
            tmp.write_text(
                json.dumps([asdict(t) for t in self._tasks], indent=2),
                encoding="utf-8",
            )
            os.replace(tmp, self._path)
        except OSError as exc:
            logger.warning("SDCP: could not persist history: %s", exc)

    # -- lifecycle ------------------------------------------------------

    def start_task(self, filename: str, total_layer: int = 0) -> Optional[str]:
        """Open a task for *filename*, or return the id of the open one."""
        if not filename:
            return None
        with self._lock:
            open_task = self._open_task_locked()
            if open_task is not None:
                if open_task.filename == filename:
                    if total_layer and not open_task.total_layer:
                        open_task.total_layer = total_layer
                        self._save_locked()
                    return open_task.task_id
                # A different file started without us seeing the old one end.
                self._close_locked(open_task, TaskStatus.OTHER)

            record = TaskRecord(
                task_id=uuid.uuid4().hex,
                filename=filename,
                begin_time=int(time.time()),
                total_layer=total_layer,
            )
            version = _version_now(filename)
            if version is not None:
                record.extra[VERSION] = [*version]
            self._tasks.insert(0, record)
            self._clock = time.time() - time.monotonic()
            self._trim()
            self._save_locked()
            logger.info("SDCP: opened history task for %s", filename)
            home_assistant.tell(home_assistant.Event.PRINT_STARTED, filename)
            return record.task_id

    def update_progress(
        self,
        filename: str,
        layer: int,
        total_layer: int,
        screen: Optional[Screen] = None,
        resin: Optional[Resin] = None,
        exposure: Optional[Exposure] = None,
        sliced_for_secs: Optional[int] = None,
        paused: bool = False,
    ) -> None:
        with self._lock:
            task = self._open_task_locked()
            if task is None or task.filename != filename:
                return
            now = int(time.time())
            task.extra[SEEN_AT] = now
            asked = task.extra.get(STOP_ASKED_AT)
            if type(asked) is int and abs(now - asked) > STOP_TAKES_SECONDS:
                del task.extra[STOP_ASKED_AT]
            # Written to the disk at once if it says where the print is for
            # the first time, or that it is at its last layer.
            at_once = False
            if layer > task.already_print_layer:
                if not task.already_print_layer and layer > FIRST_LAYERS:
                    task.extra.pop(VERSION, None)
                at_once = not task.already_print_layer or 0 < total_layer <= layer
                task.already_print_layer = layer
            if screen is not None:
                task.extra[SCREEN] = [*screen[0], *screen[1]]
            if resin is not None:
                task.extra[RESIN] = [*resin]
            if exposure is not None:
                task.extra[EXPOSURE] = [*exposure]
            clock = time.time() - time.monotonic()
            if self._clock is not None and abs(clock - self._clock) > CLOCK_PUT_RIGHT:
                # How long the print takes can no longer be told by it.
                task.extra[SLICED_FOR_SECS] = 0
            self._clock = clock
            if (
                sliced_for_secs is not None
                and SLICED_FOR_SECS not in task.extra
                # Some printers take a moment to say which one they are at.
                and task.already_print_layer
            ):
                from_the_first = task.already_print_layer <= FIRST_LAYERS
                task.extra[SLICED_FOR_SECS] = sliced_for_secs if from_the_first else 0
            if paused:
                task.extra[PAUSED] = True
            _note_resin_name(task)
            if total_layer and total_layer != task.total_layer:
                task.total_layer = total_layer
                at_once = True
            if at_once or time.monotonic() - self._saved_at >= UNSAVED_PROGRESS_SECONDS:
                self._save_locked()

    def note_temperature(self, degrees: float, unit: str) -> None:
        """Note how warm it is during the open task. Goes to the disk with its
        progress, not by itself."""
        with self._lock:
            task = self._open_task_locked()
            if task is None:
                return
            low, high, kept_unit = kept_temperature(task) or (degrees, degrees, unit)
            if kept_unit != unit:
                low = high = degrees
            task.extra[TEMPERATURE] = [min(low, degrees), max(high, degrees), unit]

    def stop_asked(self) -> None:
        """The printer has taken the command to stop the open task."""
        with self._lock:
            task = self._open_task_locked()
            if task is not None:
                task.extra[STOP_ASKED_AT] = int(time.time())
                self._save_locked()

    def finish_task(self, status: int, end_time: Optional[int] = None) -> None:
        """Close the open task, if any, with *status*.

        It ended at *end_time*, or now; with OTHER, when it was last seen.
        """
        with self._lock:
            task = self._open_task_locked()
            if task is None:
                return
            self._close_locked(task, status, end_time)
            self._save_locked()
            logger.info(
                "SDCP: closed history task for %s (status %s)", task.filename, status
            )

    def close_if_started_over(
        self, filename: str, layer: int, longest_gap: float
    ) -> None:
        """Close the open task of *filename* if *layer* is of a new print.

        Only for a print unwatched for longer than *longest_gap*. The same
        one is further on, give or take what the layer is misread by.
        """
        with self._lock:
            task = self._open_task_locked()
            if task is None or task.filename != filename:
                return
            unwatched = time.time() - _seen_at(task, task.begin_time)
            if unwatched <= longest_gap:
                return
            misread = LAYER_MISREAD
            if unwatched > LAYER_MISREAD_SECONDS:
                misread = min(misread, (task.already_print_layer - 1) // 2)
            if 0 < layer < task.already_print_layer - misread:
                self._close_locked(task, TaskStatus.OTHER)

    def open_print(self) -> Tuple[str, int]:
        """The open task's file and the furthest layer seen, or ``("", 0)``."""
        with self._lock:
            task = self._open_task_locked()
            if task is None:
                return ("", 0)
            return (task.filename, task.already_print_layer)

    def last_end_was_seen(self) -> bool:
        """Whether the print that ended last was seen printing just before. One
        that ended while the printer was silent is only heard of later."""
        # It takes two looks at rest to say that it ended.
        within = END_SEEN_SECONDS + 2 * config.get_sdcp_poll_interval_secs()
        with self._lock:
            ended = [task for task in self._tasks if task.finished][:1]
            return any(
                abs(self.last_closed_at - _seen_at(task, task.begin_time)) <= within
                for task in ended
            )

    def open_task(self) -> Optional[TaskRecord]:
        """The print under way, as it stands, or None."""
        with self._lock:
            task = self._open_task_locked()
            return replace(task) if task is not None else None

    def layers_left(self) -> Optional[int]:
        """How many layers of the open task have not been seen, if known."""
        with self._lock:
            task = self._open_task_locked()
            if task is None or not task.total_layer:
                return None
            return max(0, task.total_layer - task.already_print_layer)

    def _close_locked(
        self, task: TaskRecord, status: int, end_time: Optional[int] = None
    ) -> None:
        self.last_closed_at = int(time.time())
        if end_time is None:
            end_time = self.last_closed_at
            if status == TaskStatus.OTHER:
                end_time = _seen_at(task, end_time)
        # The clock may have been set back since the print began.
        task.end_time = max(end_time, task.begin_time)
        # A print that reached its last layer completed, unless it was told to
        # stop; anything else that stopped early is recorded as stopped rather
        # than completed.
        if STOP_ASKED_AT in task.extra:
            task.status = TaskStatus.STOPPED
        elif status == TaskStatus.COMPLETED or (
            task.total_layer and task.already_print_layer >= task.total_layer
        ):
            task.status = TaskStatus.COMPLETED
            task.already_print_layer = task.total_layer or task.already_print_layer
        else:
            task.status = status
        # Counted already, if a power cut undid the end of this print in the
        # history alone. In this order: cut short between the two, the print
        # is not missing from the first count.
        if not self._wear.has(task.task_id):
            self._printed.note(_ended(task))
        self._wear.note(_done(task))
        home_assistant.tell(
            _ENDS.get(task.status, home_assistant.Event.PRINT_ENDED),
            task.filename,
            expected=STOP_ASKED_AT in task.extra,
        )

    def _open_task_locked(self) -> Optional[TaskRecord]:
        for task in self._tasks:
            if not task.finished:
                return task
        return None

    # -- queries --------------------------------------------------------

    def open_task_id(self) -> Optional[str]:
        with self._lock:
            task = self._open_task_locked()
            return task.task_id if task else None

    def seen_printing_within(self, seconds: float) -> bool:
        """Whether a print is under way, and was seen so lately. An open task
        alone does not say so: it stays open while the printer is off."""
        with self._lock:
            task = self._open_task_locked()
            if task is None:
                return False
            return abs(time.time() - _seen_at(task, task.begin_time)) <= seconds

    def task_ids(self) -> List[str]:
        with self._lock:
            return [t.task_id for t in self._tasks]

    def finished_task_ids(self) -> List[str]:
        """Ids of the tasks that have ended, newest first.

        ChituManager stores each history entry once, the first time it sees
        its id, and never asks for it again. A task listed while still open
        would be kept with no end time forever.
        """
        with self._lock:
            return [t.task_id for t in self._tasks if t.finished]

    def latest_task(self) -> Optional[TaskRecord]:
        """A copy of the newest task, open or finished, if there is one."""
        with self._lock:
            return replace(self._tasks[0]) if self._tasks else None

    def last_seen_at(self) -> Optional[int]:
        """When the newest print ended, or was last seen if it has not, in
        seconds since 1970. One that a power cut left open is not under way."""
        with self._lock:
            if not self._tasks:
                return None
            task = self._tasks[0]
            return task.end_time or _seen_at(task, task.begin_time)

    def finished_tasks(self) -> List[TaskRecord]:
        """Copies of the tasks that have ended, newest first."""
        with self._lock:
            return [replace(task) for task in self._tasks if task.finished]

    def printed_files(self) -> List[Tuple[str, Printed]]:
        """How often each file was printed, the one printed last first."""
        with self._lock:
            return self._printed.newest_first()

    def completed_versions(self) -> Dict[str, KeptVersion]:
        """Which file it was, by its size and its date, that was last printed
        to its end under each name, where that is known."""
        with self._lock:
            return self._printed.completed_versions()

    def is_wear_known(self) -> bool:
        """Whether what is counted there is all there was to read."""
        return self._wear.is_known

    def worn(self) -> Tuple[Worn, Optional[int]]:
        """What all prints wore, the one under way included, and since when
        that is counted."""
        with self._lock:
            worn, since = self._wear.worn, self._wear.since
            task = self._open_task_locked()
            if task is not None and not self._wear.has(task.task_id):
                worn += _done(task).worn()
                since = task.begin_time if since is None else since
            return worn, since

    def printed(self, filename: str) -> Optional[Printed]:
        with self._lock:
            return self._printed.of(filename)

    def file_moved(self, old: str, new: str) -> None:
        """A file or a folder has another name or place: its prints follow."""
        with self._lock:
            moved = False
            for task in self._tasks:
                name = moved_name(task.filename, old, new)
                if name is not None:
                    task.filename = name
                    moved = True
            if moved:
                self._save_locked()
            self._printed.file_moved(old, new)

    def screens_printed_on(self) -> List[Screen]:
        """The screens that files whose print completed were made for."""
        with self._lock:
            kept = [
                task.extra.get(SCREEN)
                for task in self._tasks
                if task.finished and task.status == TaskStatus.COMPLETED
            ]
        screens: List[Screen] = []
        for numbers in kept:
            if (
                isinstance(numbers, list)
                and len(numbers) == 4
                and all(type(n) in (int, float) and 0 <= n < 1e6 for n in numbers)
            ):
                x, y, width, height = numbers
                screen: Screen = ((int(x), int(y)), (width, height))
                if screen not in screens:
                    screens.append(screen)
        return screens

    def filename_for(self, task_id: str) -> Optional[str]:
        with self._lock:
            for task in self._tasks:
                if task.task_id == task_id:
                    return task.filename
            return None

    def details(
        self,
        task_ids: List[str],
        thumbnail_url: Any,
        resin_estimate: Any = None,
    ) -> List[Dict[str, Any]]:
        """Render the requested tasks as ``HistoryDetailList`` entries.

        *thumbnail_url* takes ``(task_id, filename)`` and returns an address,
        or "" when no preview can be produced. *resin_estimate* takes a
        filename and returns the slicer's ``(volume_ml, weight_g)``, or None
        when the file cannot be read; it is asked only for a task that has
        not kept its own. Both are deliberately called outside
        the lock: they touch the filesystem, and a callback that re-entered
        this store would deadlock on the non-reentrant lock.
        """
        with self._lock:
            wanted = list(task_ids) if task_ids else [t.task_id for t in self._tasks]
            by_id = {t.task_id: t for t in self._tasks}
            # Each id once, in the order asked.
            selected = [by_id[t] for t in dict.fromkeys(wanted) if t in by_id]

        entries: List[Dict[str, Any]] = []
        for task in selected:
            estimate = kept_resin(task)
            if estimate is None and resin_estimate:
                estimate = resin_estimate(task.filename)
            entries.append(
                {
                    "Thumbnail": thumbnail_url(task.task_id, task.filename),
                    "TaskName": task.filename,
                    "BeginTime": task.begin_time,
                    "EndTime": task.end_time,
                    "TaskStatus": task.status,
                    "SliceInformation": _slice_information(task, estimate),
                    "AlreadyPrintLayer": task.already_print_layer,
                    "TaskId": task.task_id,
                    "MD5": task.md5,
                    "CurrentLayerTalVolume": _printed_volume(task, estimate),
                    "TimeLapseVideoStatus": TimeLapseStatus.NOT_SHOT,
                    "TimeLapseVideoUrl": "",
                    "ErrorStatusReason": task.error_status_reason,
                }
            )
        return entries


# Idle observations in a row, and at least this many seconds of them (or twice
# the poll interval, if longer), before a history task is closed. An answer
# cut short reads as idle, and one reading can be observed by several, so a
# count alone would close a print on one blip seen by all.
IDLE_SAMPLES_BEFORE_CLOSE: int = 2
MIN_IDLE_SECONDS: float = 10.0

# How long (or twice the poll interval, if longer) a print may go unseen
# before the printer is found at rest, and still be said to have ended then.
# Beyond, it is said to have lasted until it was last seen.
MAX_UNWATCHED_SECONDS: float = 60.0

# Faster than any printer exposes, lifts and lowers: a print whose last layers
# may have gone by between two readings is not said to have stopped early. With
# no more than this many seconds between them, it is said to have completed.
MAX_LAYERS_PER_SECOND: float = 1.0
CLOSELY_WATCHED_SECONDS: float = 15.0
# The layer read may be this far behind the one being printed.
LAYERS_READ_LATE: int = 5


class PrintRecorder:
    """Opens, advances and closes history tasks from the statuses observed.

    Whatever reads the printer's status (the page, an SDCP client's
    connection, ``following``) tells it what it saw: there is no reading of
    its own. One
    recorder serves the whole process (see ``recorder``), so that the same
    print is not recorded twice.
    """

    def __init__(self, store: HistoryStore) -> None:
        self.store = store
        self._lock = threading.Lock()
        self._idle_observations = 0
        self._idle_since: Optional[float] = None
        # Whether the printer itself said, since then, that it prints nothing.
        self._rest_told = False
        # When the printer was last seen printing; None since Meepearl started.
        self._printing_seen: Optional[float] = None
        # When a status was last recorded, whatever it said.
        self.observed_at: Optional[float] = None
        # Whether nobody looked for a while since the print was last seen.
        self._looked_away = False

    def _reset_idle(self) -> None:
        self._idle_observations = 0
        self._idle_since = None
        self._rest_told = False

    def _is_another_print(self, filename: str, layer: int) -> bool:
        """Whether a print seen just after a rest is not the open task's.

        An answer cut short reads as a rest too, so the same file must then
        be seen well below the layer it had reached, unless the printer did
        say that it was printing nothing.
        """
        open_file, reached = self.store.open_print()
        if self._idle_since is None or not open_file or not filename:
            return False
        if filename != open_file:
            return True
        if self._rest_told:
            return layer < reached
        return 0 < layer < reached - LAYER_MISREAD

    def observe(
        self,
        printing: bool,
        filename: str,
        layer: int,
        total: int,
        busy: bool = False,
        answered: bool = True,
        rest_told: bool = False,
        screen: Optional[Screen] = None,
        resin: Optional[Resin] = None,
        exposure: Optional[Exposure] = None,
        sliced_for_secs: Optional[int] = None,
        paused: bool = False,
    ) -> None:
        """Record one status.

        *busy*: a file is being sent, so it is not taken for a printer at
        rest. *answered*: whether the printer said anything that can be
        read. If not, a print may well be going on, unless the printer had
        said it was at rest. *rest_told*: whether it says so now, with
        counters at zero: an answer cut short to "ok" only looks like it.
        *screen*: the one the file being printed was made for. *resin*:
        what that file says the whole print takes. *exposure*: how long it
        says its layers are exposed. *sliced_for_secs*: how long it says
        the whole print takes. *paused*: whether the print is paused.
        """
        with self._lock:
            two_polls = 2 * config.get_sdcp_poll_interval_secs()
            longest_gap = max(two_polls, MAX_UNWATCHED_SECONDS)
            now = time.monotonic()
            if self.observed_at is not None and now - self.observed_at > longest_gap:
                self._looked_away = True
            self.observed_at = now
            if printing:
                idle_since = self._idle_since
                if self._is_another_print(filename, layer) and idle_since is not None:
                    # Started before the end of the other was settled.
                    self._close(now - idle_since, longest_gap)
                self._printing_seen = now
                self._looked_away = False
                if not filename:
                    # Printing but the name read failed: still a sign the
                    # printer is working, so it breaks the idle streak.
                    self._reset_idle()
                    return
                self._reset_idle()
                self.store.close_if_started_over(filename, layer, longest_gap)
                self.store.start_task(filename, total)
                self.store.update_progress(
                    filename,
                    layer,
                    total,
                    screen,
                    resin,
                    exposure,
                    sliced_for_secs,
                    paused,
                )
                return
            if busy or (not answered and not self._rest_told):
                return
            self._rest_told = self._rest_told or rest_told

            # Close only on several idle observations spread over enough
            # time. Meepearl cannot see the difference between a finished
            # print and one cancelled on the printer, so it infers it from
            # the layers reached.
            idle_since = self._idle_since
            if idle_since is None:
                idle_since = self._idle_since = now
            self._idle_observations += 1
            wait = max(two_polls, MIN_IDLE_SECONDS)
            if (
                self._idle_observations >= IDLE_SAMPLES_BEFORE_CLOSE
                and now - idle_since >= wait
            ):
                self._close(now - idle_since, longest_gap)

    def unseen_for(self) -> float:
        """For how many seconds the print under way was not seen going on; 0
        where there is none."""
        with self._lock:
            seen = self._printing_seen
            if seen is None or self.store.open_task_id() is None:
                return 0.0
            return time.monotonic() - seen

    def print_started(self) -> None:
        """Meepearl has started a print: whatever task is open was another."""
        with self._lock:
            two_polls = 2 * config.get_sdcp_poll_interval_secs()
            now = time.monotonic()
            # The printer took the new print: the other one is over by now.
            idle_since = self._idle_since
            idle_secs = 0.0 if idle_since is None else now - idle_since
            self._close(idle_secs, max(two_polls, MAX_UNWATCHED_SECONDS))
            self._reset_idle()

    def stop_asked(self) -> None:
        """The printer has taken Meepearl's command to stop the print."""
        with self._lock:
            if self._idle_since is None:
                self.store.stop_asked()

    def _close(self, idle_secs: float, longest_gap: float) -> None:
        """End the open task, at rest for *idle_secs*.

        It is said to have stopped if the layers left were too many to go by
        since it was last seen, and to have completed if it was watched to
        its end. Unseen for longer than *longest_gap*, it is said to have
        stopped only if the printer was asked all along and did not answer:
        it was off, and the print lasted until it was last seen.
        """
        now = time.monotonic()
        looked_away = self._looked_away or (
            self.observed_at is not None and now - self.observed_at > longest_gap
        )
        left = self.store.layers_left()
        seen = self._printing_seen
        if seen is not None and left is not None:
            gap = now - idle_secs - seen
            ended = int(time.time() - idle_secs)
            too_many = left > max(gap * MAX_LAYERS_PER_SECOND, LAYERS_READ_LATE)
            if too_many and (gap <= longest_gap or not looked_away):
                if gap > longest_gap:
                    ended = int(ended - gap)
                self.store.finish_task(TaskStatus.STOPPED, ended)
                return
            if gap <= CLOSELY_WATCHED_SECONDS:
                self.store.finish_task(TaskStatus.COMPLETED, ended)
                return
        self.store.finish_task(TaskStatus.OTHER)


_recorder_lock = threading.Lock()
_recorder: Optional[Tuple[Tuple[Path, int], PrintRecorder]] = None


def recorder() -> Optional[PrintRecorder]:
    """The recorder of this process, or None where no history is kept."""
    global _recorder
    if not config.get_sdcp_history_enabled():
        return None
    where = (default_path(), config.get_sdcp_history_limit())
    with _recorder_lock:
        if _recorder is None or _recorder[0] != where:
            _recorder = (where, PrintRecorder(HistoryStore(*where)))
        return _recorder[1]


def forget_recorder() -> None:
    """Make the next ``recorder`` read the history again. For tests."""
    global _recorder
    with _recorder_lock:
        _recorder = None


def outcome_of(task: TaskRecord) -> str:
    """How a print that ended went, as the page is told."""
    if task.status == TaskStatus.COMPLETED:
        return COMPLETED
    if task.status == TaskStatus.STOPPED and task.total_layer:
        return STOPPED
    # Its end was not watched, its last layers may have gone by unseen, or
    # its file cannot be read.
    return UNKNOWN


def _ended(task: TaskRecord) -> Ended:
    return Ended(
        task.filename,
        outcome_of(task),
        task.end_time,
        kept_resin_name(task),
        _kept_version(task),
    )


def _version_now(filename: str) -> Optional[KeptVersion]:
    path = resolve_in_files_directory(filename)
    try:
        return version_of(path.stat()) if path is not None else None
    except OSError:
        return None


def _kept_version(task: TaskRecord) -> Optional[KeptVersion]:
    kept = task.extra.get(VERSION)
    if isinstance(kept, list) and len(kept) == 2 and all(type(n) is int for n in kept):
        return (kept[0], kept[1])
    return None


def _done(task: TaskRecord) -> Done:
    end = task.end_time or _seen_at(task, task.begin_time)
    return Done(
        task.task_id,
        task.begin_time,
        task.already_print_layer,
        end - task.begin_time,
        _kept_exposure(task),
    )


def _kept_exposure(task: TaskRecord) -> Optional[Exposure]:
    kept = task.extra.get(EXPOSURE)
    if (
        isinstance(kept, list)
        and len(kept) == 3
        # An hour a layer is no exposure.
        and all(type(n) in (int, float) and 0 <= n <= 3600 for n in kept)
    ):
        return (kept[0], kept[1], int(kept[2]))
    return None


def _note_resin_name(task: TaskRecord) -> None:
    """While it is printed, not once it is over: that can be found out long
    after, with another resin in the vat."""
    in_vat = resins.in_vat()
    if in_vat is None:
        task.extra.pop(RESIN_NAME, None)
    else:
        task.extra[RESIN_NAME] = in_vat["name"]


def kept_resin_name(task: TaskRecord) -> Optional[str]:
    """The name of the resin *task* was printed with, if it was said."""
    kept = task.extra.get(RESIN_NAME)
    return kept if isinstance(kept, str) else None


def _slice_information(
    task: TaskRecord, estimate: Optional[Tuple[float, float]]
) -> Dict[str, Any]:
    """The ``SliceInformation`` ChituManager reads for a task.

    It shows ``volume * resin_density`` as the estimated consumption,
    ``CurrentLayerTalVolume * resin_density`` as the weight used, and
    ``AlreadyPrintLayer / total_layer_numbers`` as the progress ring. Every
    missing field becomes NaN on screen, so all are sent, as 0 when the
    file does not say. Sliced files carry no resin name.
    """
    volume, weight = estimate or (0.0, 0.0)
    rounded = _finite(round(volume, 3))
    return {
        "volume": rounded,
        "resin_density": _finite(round(weight / rounded, 4) if rounded > 0 else 0.0),
        "resin_name": "",
        "total_layer_numbers": task.total_layer,
    }


def kept_resin(task: TaskRecord) -> Optional[Resin]:
    """The resin of the whole print *task* has kept, or None if it has not."""
    kept = task.extra.get(RESIN)
    if (
        isinstance(kept, list)
        and len(kept) == 2
        and all(type(n) in (int, float) and 0 <= n < 1e6 for n in kept)
    ):
        return (kept[0], kept[1])
    return None


def kept_temperature(task: TaskRecord) -> Optional[Tuple[float, float, str]]:
    """The lowest and the highest during *task*, and their unit, if noted."""
    kept = task.extra.get(TEMPERATURE)
    if (
        isinstance(kept, list)
        and len(kept) == 3
        and all(type(n) in (int, float) and abs(n) <= 1000 for n in kept[:2])
        and kept[2] in ("°C", "°F")
    ):
        return (kept[0], kept[1], kept[2])
    return None


def printed_share(task: TaskRecord) -> float:
    """The share of the file's resin a task used, from 0 to 1.

    Files give only the total, so a print that has not finished is
    estimated by the share of layers it reached.
    """
    if task.status == TaskStatus.COMPLETED:
        return 1.0
    if task.total_layer <= 0:
        return 0.0
    return max(0, min(task.already_print_layer, task.total_layer)) / task.total_layer


def _printed_volume(task: TaskRecord, estimate: Optional[Tuple[float, float]]) -> float:
    """Resin used so far, in ml."""
    volume = (estimate or (0.0, 0.0))[0]
    return _finite(round(volume * printed_share(task), 3))


def _has_integer_counters(record: TaskRecord) -> bool:
    """True when the time and layer fields are real integers (not bool)."""
    values = (
        record.begin_time,
        record.end_time,
        record.total_layer,
        record.already_print_layer,
    )
    return all(isinstance(v, int) and not isinstance(v, bool) for v in values)


def _seen_at(task: TaskRecord, otherwise: int) -> int:
    """When *task* was last seen printing, or *otherwise* if that is not kept."""
    seen_at = task.extra.get(SEEN_AT)
    return seen_at if type(seen_at) is int else otherwise


def _finite(value: float) -> float:
    """*value*, or 0 if it is not a finite number: JSON cannot carry that."""
    return value if math.isfinite(value) else 0.0
