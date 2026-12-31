"""Room on the drive the files are kept on, and which files could make some.

Nothing is removed from here. The page shows the files that were printed to
their end, and whoever reads it removes those they choose, as they would any
other (``POST /api/delete_file``, which refuses one that is in use).
"""

import os
import shutil
import stat
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Set, Tuple

from flask import Blueprint, Response, jsonify

from mariner import config
from mariner.server import printer_access, sending, waiting
from mariner.server.files import (
    is_being_written,
    is_hidden_entry,
    resolve_in_files_directory,
)
from mariner.server.printed_files import COMPLETED
from mariner.server.providers.sdcp.history import HistoryStore, outcome_of, recorder

tidying_api = Blueprint("tidying", __name__, url_prefix="/api/tidying")

# Room is short below a tenth of the drive, or below 1 GB on one larger than
# 10 GB: a few sliced files take that much.
SHORT_BELOW_SHARE = 10
SHORT_BELOW_BYTES: int = 1024**3


def _short_by(free: int, total: int) -> int:
    """How many bytes more are to be free for room not to be short any more."""
    return max(0, min(total // SHORT_BELOW_SHARE, SHORT_BELOW_BYTES) - free)


def _to_be_kept(store: HistoryStore) -> List[Path]:
    """The files the printer reads, is about to or has selected, as far as is
    known without asking it: whoever removes one has it asked."""
    names = [printer_access.last_selected()]
    last_seen = printer_access.last_seen_printing()
    if last_seen is not None:
        names.append(last_seen.get("selected_file"))
    under_way = store.open_task()
    if under_way is not None:
        names.append(under_way.filename)
    # The print that waits for its time, or for the resin to be warm.
    waits = waiting.shown()["waiting"]
    if waits is not None:
        names.append(waits["file"])
    kept = [resolve_in_files_directory(name) for name in names if name]
    kept += [printer_access.file_just_started(), sending.path_under_way()]
    return [path for path in kept if path is not None]


def _found(root: Path, name: str) -> Optional[Tuple[Path, os.stat_result]]:
    """The file printed as *name*, if it is still there, under that very path:
    neither a link, nor reached through one, nor hidden."""
    path = root / name
    try:
        status = os.lstat(path)
        if not stat.S_ISREG(status.st_mode) or path.resolve() != path:
            return None
    except (OSError, ValueError, RuntimeError):
        return None
    if root not in path.parents:
        return None
    if any(is_hidden_entry(part) for part in path.relative_to(root).parts):
        return None
    return path, status


def _printed(store: HistoryStore) -> Iterator[Dict[str, Any]]:
    """The files printed to their end as they are now, the one printed longest
    ago first. Looked for by the names the history knows, 500 at most, rather
    than by going through the drive; none is read."""
    root = config.get_files_directory().resolve()
    # A file is counted by its name. Of one stopped or not followed the last
    # time, the count does not tell when it was completed: it may have been
    # before it was sliced again. These do.
    completed: Dict[str, int] = {}
    for task in store.finished_tasks():
        if outcome_of(task) == COMPLETED:
            completed[task.filename] = max(
                task.end_time, completed.get(task.filename, 0)
            )
    kept = _to_be_kept(store)
    seen: Set[Tuple[int, int]] = set()
    for name, printed in reversed(store.printed_files()):
        found = _found(root, name)
        if found is None:
            continue
        path, status = found
        completed_at = (
            printed.last_end_time
            if printed.last_outcome == COMPLETED
            else completed.get(name, 0)
        )
        if completed_at < status.st_mtime:
            # Never, or it was sliced again since.
            continue
        # One file answers to its name in another case.
        itself = (status.st_dev, status.st_ino)
        if (
            itself in seen
            or any(printer_access.same_file(path, one) for one in kept)
            or is_being_written(path)
        ):
            continue
        seen.add(itself)
        yield {
            "path": name,
            "size_bytes": status.st_size,
            "last_end_time": printed.last_end_time,
            "prints": printed.prints,
        }


@tidying_api.route("", methods=["GET"])
def show() -> Response:
    room = shutil.disk_usage(config.get_files_directory())
    short_by = _short_by(room.free, room.total)
    history = recorder()
    return jsonify(
        {
            "free_bytes": room.free,
            "total_bytes": room.total,
            "is_short": short_by > 0,
            "short_by_bytes": short_by,
            "files": list(_printed(history.store)) if history else [],
        }
    )
