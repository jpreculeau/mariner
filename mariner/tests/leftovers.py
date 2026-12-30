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

# Where Meepearl keeps things when run as a service, and where run by hand.
PLACES_NEVER_MADE: Tuple[str, str] = (
    "/var/lib/meepearl",
    os.path.expanduser("~/.meepearl"),
)

# Where temporary files go at the start: a test that sends them elsewhere
# for the rest of the run (``tempfile.tempdir`` is global) must put it back.
TEMPDIR_AT_START: str = tempfile.gettempdir()


def state_folders() -> List[str]:
    """The folders ``mariner.server.state`` makes when it has no other."""
    # Where temporary files went at the start and where they go now: some
    # runners give each of their processes a temporary folder of its own.
    places = {TEMPDIR_AT_START, tempfile.gettempdir()}
    return sorted(
        path
        for place in places
        for path in glob.glob(os.path.join(place, "meepearl-state-*"))
    )


STATE_FOLDERS_AT_START: List[str] = state_folders()
EXISTED_AT_START: Dict[str, bool] = {
    path: os.path.lexists(path) for path in PLACES_NEVER_MADE
}
