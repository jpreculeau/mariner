"""Room on the drive the files are kept on, and which files could make some.

Nothing is removed from here. The page shows the files that were printed to
their end, and whoever reads it removes those they choose, as they would any
other (``POST /api/delete_file``, which refuses one that is in use).
"""

import os
import shutil
import stat
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from flask import Blueprint, Response, jsonify

from mariner import config
from mariner.server import printer_access, sending, waiting
from mariner.server.files import (
    is_being_written,
    is_hidden_entry,
    resolve_in_files_directory,
    told_version,
    version_of,
)
from mariner.server.providers.sdcp.history import HistoryStore, recorder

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


def _printed(store: HistoryStore) -> List[Dict[str, Any]]:
    """The files printed to their end as they are now, the one printed longest
    ago first. Looked for by the names the history knows, 500 at most, rather
    than by going through the drive; none is read."""
    root = config.get_files_directory().resolve()
    kept = _to_be_kept(store)
    # Its date alone would not tell a file sliced again since: a copy can keep
    # that of what it was made from.
    completed = store.completed_versions()
    offered: Set[Tuple[int, int]] = set()
    files: Dict[Tuple[int, int], Dict[str, Any]] = {}
    for name, printed in store.printed_files():
        found = _found(root, name)
        if found is None:
            continue
        path, status = found
        # One file answers to its name in another case: its prints are those
        # of both, the last one first here.
        itself = (status.st_dev, status.st_ino)
        if completed.get(name) == version_of(status):
            offered.add(itself)
        if itself in files:
            files[itself]["prints"] += printed.prints
            continue
        files[itself] = {
            "path": name,
            "version": told_version(status),
            "size_bytes": status.st_size,
            "last_end_time": printed.last_end_time,
            "prints": printed.prints,
        }
    return [
        file
        for itself, file in reversed(files.items())
        if itself in offered
        and not any(printer_access.same_file(root / file["path"], one) for one in kept)
        and not is_being_written(root / file["path"])
    ]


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
            "files": _printed(history.store) if history else [],
        }
    )
