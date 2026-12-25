"""Print task history backing SDCP commands 320 and 321.

Mariner itself keeps no record of past prints, so the provider observes them:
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
from mariner.server import state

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


class HistoryStore:
    """Thread-safe, bounded, JSON-persisted task history."""

    _path: Path
    _limit: int
    _lock: threading.Lock
    # Newest first, matching the ordered list command 320 expects.
    _tasks: List[TaskRecord]

    def __init__(self, path: Path, limit: int = 50) -> None:
        self._path = path
        self._limit = max(1, limit)
        self._lock = threading.Lock()
        self._tasks = []
        self._load()

    def _trim(self) -> None:
        """Drop the oldest tasks beyond the configured limit."""
        while len(self._tasks) > self._limit:
            self._tasks.pop()

    # -- persistence ----------------------------------------------------

    def _load(self) -> None:
        try:
            raw = self._path.read_text(encoding="utf-8")
        except OSError:
            return
        try:
            data = json.loads(raw)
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
                isinstance(record.filename, str) and isinstance(record.task_id, str)
            ):
                continue
            loaded.append(record)
        self._tasks = loaded
        self._trim()

    def _save_locked(self) -> None:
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
            self._tasks.insert(0, record)
            self._trim()
            self._save_locked()
            logger.info("SDCP: opened history task for %s", filename)
            return record.task_id

    def update_progress(self, filename: str, layer: int, total_layer: int) -> None:
        with self._lock:
            task = self._open_task_locked()
            if task is None or task.filename != filename:
                return
            changed = False
            if layer > task.already_print_layer:
                task.already_print_layer = layer
                changed = True
            if total_layer and total_layer != task.total_layer:
                task.total_layer = total_layer
                changed = True
            if changed:
                self._save_locked()

    def finish_task(self, status: int) -> None:
        """Close the open task, if any, with *status*."""
        with self._lock:
            task = self._open_task_locked()
            if task is None:
                return
            self._close_locked(task, status)
            self._save_locked()
            logger.info(
                "SDCP: closed history task for %s (status %s)", task.filename, status
            )

    def _close_locked(self, task: TaskRecord, status: int) -> None:
        task.end_time = int(time.time())
        # A print that reached its last layer completed; anything else that
        # stopped early is recorded as stopped rather than completed.
        if status == TaskStatus.COMPLETED or (
            task.total_layer and task.already_print_layer >= task.total_layer
        ):
            task.status = TaskStatus.COMPLETED
        else:
            task.status = status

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

    def latest_finished(self) -> Optional[TaskRecord]:
        """A copy of the newest task that has ended, if there is one."""
        with self._lock:
            return next((replace(t) for t in self._tasks if t.finished), None)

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
        when the file cannot be read. Both are deliberately called outside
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
            estimate = resin_estimate(task.filename) if resin_estimate else None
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
# the poll interval, if longer), before a history task is closed. A serial
# read that fails reads as idle, and the page and SDCP both observe, so a
# count alone would close a print on one blip seen by both.
IDLE_SAMPLES_BEFORE_CLOSE: int = 2
MIN_IDLE_SECONDS: float = 10.0


class PrintRecorder:
    """Opens, advances and closes history tasks from the statuses observed.

    Whatever reads the printer's status (the page, an SDCP client's
    connection) tells it what it saw: there is no reading of its own. One
    recorder serves the whole process (see ``recorder``), so that the same
    print is not recorded twice.
    """

    def __init__(self, store: HistoryStore) -> None:
        self.store = store
        self._lock = threading.Lock()
        self._idle_observations = 0
        self._idle_since: Optional[float] = None

    def _reset_idle(self) -> None:
        self._idle_observations = 0
        self._idle_since = None

    def observe(
        self,
        printing: bool,
        filename: str,
        layer: int,
        total: int,
        busy: bool = False,
    ) -> None:
        """Record one status. *busy*: the printer is doing something else
        than printing (a file transfer), so it is not at rest."""
        with self._lock:
            if printing:
                if not filename:
                    # Printing but the name read failed: still a sign the
                    # printer is working, so it breaks the idle streak.
                    self._reset_idle()
                    return
                self._reset_idle()
                self.store.start_task(filename, total)
                self.store.update_progress(filename, layer, total)
                return
            if busy:
                self._reset_idle()
                return

            # Close only on several idle observations spread over enough
            # time. Mariner cannot see the difference between a finished
            # print and a cancelled one, so the store infers it from layers
            # reached.
            now = time.monotonic()
            if self._idle_since is None:
                self._idle_since = now
            self._idle_observations += 1
            wait = max(2 * config.get_sdcp_poll_interval_secs(), MIN_IDLE_SECONDS)
            if (
                self._idle_observations >= IDLE_SAMPLES_BEFORE_CLOSE
                and now - self._idle_since >= wait
            ):
                self.store.finish_task(TaskStatus.STOPPED)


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


def _finite(value: float) -> float:
    """*value*, or 0 if it is not a finite number: JSON cannot carry that."""
    return value if math.isfinite(value) else 0.0
