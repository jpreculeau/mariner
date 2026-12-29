"""Looking a file over when it arrives, before somebody counts on it.

What can be told at once is told at once: that it cannot be read, that it was
sliced for another printer, that it is taller than the printer goes, or takes
more resin than the vat holds. Then the file itself is gone through, for a hole
or a layer with nothing on it (see ``soundness``), while nothing prints: the
printer reads its file from the same drive.

Nothing is refused nor held up for it: what was found is said, beside the file
and to whoever Home Assistant tells, and the person decides. A file that came
another way, or before Meepearl started, is gone through once somebody asks for
its details. What was found is kept in memory only.
"""

import errno
import logging
import threading
import time
from collections import OrderedDict
from pathlib import Path
from typing import Any, Callable, Dict, NamedTuple, Optional, Tuple

from mariner import config
from mariner.file_formats import SlicedModelFile
from mariner.file_formats.reading import MalformedFile
from mariner.file_formats.soundness import DAMAGED, Finding, find
from mariner.file_formats.utils import get_file_extension
from mariner.printer import PrinterState
from mariner.server import fit, home_assistant, printer_access, sending
from mariner.server.home_assistant import Event
from mariner.server.links import printed_extensions
from mariner.server.utils import read_cached_sliced_model_file

logger: logging.Logger = logging.getLogger(__name__)

# Of the files gone through, those that are remembered; and those that wait.
AT_MOST = 200
WAITING_AT_MOST = 50
# How often it is looked whether the printer is at rest again.
AGAIN_AFTER_SECS: float = 30.0
# Older than this, what the printer said is asked for again: nobody may be
# following it. Longer than there is between two looks of who does.
_LONG_AGO_SECS = 90.0
# A piece of work is followed by a rest as long, for a small board to do the
# rest of what it has to do.
_LONGEST_REST_SECS = 1.0

# When it was last changed, and its size.
_Version = Tuple[int, int]


class _Looked(NamedTuple):
    version: _Version
    found: Optional[Finding]


class _PutOff(Exception):
    """Something prints: later."""


_lock = threading.Lock()
_looked: "OrderedDict[Path, _Looked]" = OrderedDict()
# Those to go through, and whether what is found is to be told: a file that is
# asked about is told of by the page.
_to_do: "OrderedDict[Path, bool]" = OrderedDict()
# The one that is gone through just now.
_under_way: Optional[Path] = None
_woken = threading.Event()


def _version_of(path: Path) -> _Version:
    status = path.stat()
    return (status.st_mtime_ns, status.st_size)


def _is_at_rest() -> bool:
    known = printer_access.last_known()
    if known is None or known[1] > _LONG_AGO_SECS:
        now = printer_access.shared_status()[0]
    else:
        now = known[0]
    if now.state == PrinterState.CLOSED:
        # It says nothing: by what it was last known to do.
        prints = printer_access.may_be_printing()
    else:
        prints = printer_access.is_printing(now)
    return not (
        prints
        or printer_access.file_just_started() is not None
        or sending.path_under_way() is not None
    )


def _known(path: Path) -> Optional[_Looked]:
    with _lock:
        looked = _looked.get(path)
    try:
        return looked if looked and looked.version == _version_of(path) else None
    except OSError:
        # Gone since.
        return None


def _wait(path: Path, told: bool) -> None:
    with _lock:
        if path in _to_do or len(_to_do) < WAITING_AT_MOST:
            _to_do[path] = told or _to_do.get(path, False)


def _ask(path: Path, told: bool) -> None:
    _wait(path, told)
    _woken.set()


def about(path: Path) -> Dict[str, Any]:
    """What is known of the inside of a file that can be read: what the page
    shows of it. Has it gone through, later, if it was not yet."""
    looked = _known(path)
    if looked is None:
        if path != _under_way:
            _ask(path, told=False)
        return {"done": False, "found": None, "layer": None}
    what, layer = looked.found or (None, None)
    return {"done": True, "found": what, "layer": layer}


def _is_to_be_seen(sliced: SlicedModelFile) -> bool:
    return (
        fit.misfit(sliced) is not None
        or fit.too_tall(sliced) is not None
        or fit.vat_exceeded(sliced) is not None
    )


def _tell(path: Path) -> None:
    logger.warning("A file that arrived is to be looked at: %r", path.name)
    home_assistant.tell(Event.FILE_TO_SEE, path.name)


def heard(event: Event, file: str) -> None:
    """A file arrived: called by whoever tells of it, and holds nobody up."""
    if event is Event.FILE_RECEIVED:
        _ask(config.get_files_directory().resolve() / file, told=True)


def _rest() -> Callable[[], None]:
    since = time.monotonic()

    def rest() -> None:
        nonlocal since
        if not _is_at_rest():
            raise _PutOff()
        time.sleep(min(time.monotonic() - since, _LONGEST_REST_SECS))
        since = time.monotonic()

    return rest


def _look_at(path: Path, told: bool) -> None:
    """Go through one file, or have it wait again while something prints.

    Raises OSError where the file is gone, or the drive fails."""
    version = _version_of(path)
    try:
        sliced = read_cached_sliced_model_file(path)
    except MalformedFile:
        if told:
            _tell(path)
        return
    if told and _is_to_be_seen(sliced):
        _tell(path)
        # Once is enough, whatever is found inside.
        told = False
    try:
        if not _is_at_rest():
            raise _PutOff()
        found = find(path, sliced, _rest())
    except _PutOff:
        _wait(path, told)
        return
    except OSError as error:
        if error.errno != errno.EIO:
            raise
        # The drive cannot give it back: nor would it to the printer.
        found = Finding(DAMAGED, None)
    except Exception as error:
        # Once is enough: whoever has the page open would have it read again
        # and again.
        logger.warning("%r could not be looked over: %r", path.name, error)
        found = None
    if _version_of(path) != version:
        # Another one took its place, which is told of by itself.
        return
    with _lock:
        _looked[path] = _Looked(version, found)
        _looked.move_to_end(path)
        while len(_looked) > AT_MOST:
            _looked.popitem(last=False)
    if told and found is not None:
        _tell(path)


def look_at_all() -> bool:
    """Go through those that wait. Whether some still do, for a print."""
    global _under_way
    with _lock:
        waiting = list(_to_do)
    for path in waiting:
        with _lock:
            told = _to_do.pop(path)
            _under_way = path
        try:
            # Somebody asked about it: it was printed on another printer.
            if not told or get_file_extension(path.name) in printed_extensions():
                _look_at(path, told)
        except Exception as error:
            # Moved, removed, or a drive that fails: said where it is opened.
            logger.info("%r was not looked over: %s", path.name, error)
        finally:
            _under_way = None
    with _lock:
        return bool(_to_do)


def _look_for_ever() -> None:
    some_wait = False
    while True:
        _woken.wait(AGAIN_AFTER_SECS if some_wait else None)
        _woken.clear()
        some_wait = look_at_all()


def start() -> None:
    home_assistant.heard_by(heard)
    threading.Thread(target=_look_for_ever, name="arrival", daemon=True).start()


def forget() -> None:
    """As if Meepearl had just been started. For tests."""
    with _lock:
        _looked.clear()
        _to_do.clear()
    _woken.clear()
