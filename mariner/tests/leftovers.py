"""What the tests must not leave behind, or touch outside a temporary folder.

The state of the places is taken when this module is first imported, which
is when the first test module of the run is: ``mariner.tests`` imports it
before anything else. ``test_zz_nothing_left_behind`` compares it with what
is there at the end of the run.
"""

import glob
import os
import tempfile
from typing import Dict, List, Tuple

# Where Mariner keeps things when run as a service, and where run by hand.
PLACES_NEVER_MADE = ("/var/lib/mariner", os.path.expanduser("~/.mariner"))
CACHE_DIRECTORY = "/var/cache/mariner"

Snapshot = Dict[str, Tuple[int, int]]

# Where temporary files go at the start: a test that sends them elsewhere
# for the rest of the run (``tempfile.tempdir`` is global) must put it back.
TEMPDIR_AT_START = tempfile.gettempdir()


def state_folders() -> List[str]:
    """The folders ``mariner.server.state`` makes when it has no other."""
    return sorted(glob.glob(os.path.join(TEMPDIR_AT_START, "mariner-state-*")))


def snapshot(root: str) -> Snapshot:
    """Every file and folder under *root*, with its size and modification time."""
    found: Snapshot = {}
    if not os.path.lexists(root):
        return found
    for directory, names, files in os.walk(root):
        for name in names + files:
            path = os.path.join(directory, name)
            try:
                status = os.lstat(path)
            except OSError:
                continue
            found[path] = (status.st_size, status.st_mtime_ns)
    status = os.lstat(root)
    found[root] = (0, status.st_mtime_ns)
    return found


STATE_FOLDERS_AT_START = state_folders()
CACHE_AT_START = snapshot(CACHE_DIRECTORY)
EXISTED_AT_START = {path: os.path.lexists(path) for path in PLACES_NEVER_MADE}
