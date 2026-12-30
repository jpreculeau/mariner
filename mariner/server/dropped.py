"""Noticing what is done in the folder without passing through Meepearl.

The folder can be shared on the network (``mariner3d-setup-pi --only share``),
and files copied into it over ssh. Once such a file is whole, it is told of as
one sent from the page is: written out to the drive, which the printer reads by
itself, then announced, which has it looked over (see ``arrival``). One that is
renamed, moved or deleted there is written out as well: the printer goes by the
names on the drive.

Nobody says when such a copy is over. It is taken to be once the file has
stayed the same between two looks and nobody has it open to write in it. The
folders and the dates are looked at, never what the files hold.
"""

import logging
import os
import stat
import threading
import time
from collections import deque
from pathlib import Path
from typing import Deque, Dict, FrozenSet, List, Optional, Set, Tuple

from mariner import config
from mariner.file_formats.utils import get_file_extension
from mariner.printer import is_safe_for_printer
from mariner.server import files, home_assistant, printer_access
from mariner.server.files import Version, is_hidden_entry, stored_here, walk
from mariner.server.home_assistant import Event
from mariner.server.links import printed_extensions

logger: logging.Logger = logging.getLogger(__name__)

EVERY_SECS = 5.0
WHILE_PRINTING_SECS = 30.0
# Where the system cannot tell whether a file is still open to be written, how
# many looks it has to stay the same.
UNCHANGED_LOOKS = 6


class Watch:
    """What was in the folder at the last look, and what may be arriving."""

    def __init__(self) -> None:
        self._known: Dict[str, Version] = {}
        # Those that are new or changed, and for how many looks they have not.
        self._waiting: Dict[str, int] = {}
        # What went away lately: a file that has its size and its date was
        # moved. Not only at the last look, as a move can happen during one.
        self._gone: Deque[FrozenSet[Version]] = deque(maxlen=3)
        # What could not be read: what is found there later may be old.
        self._unread: Set[str] = set()
        # Which folder on which drive, for which files. Another one, and
        # everything in it was there already.
        self._place: Optional[Tuple[str, int, FrozenSet[str]]] = None

    def look(self) -> None:
        """Look at the folder, write out what changed, and tell of what has
        arrived."""
        try:
            root = str(config.get_files_directory().resolve())
            place = (root, os.stat(root).st_dev, frozenset(printed_extensions()))
        except OSError:
            # The drive is not there.
            self._place = None
            files.note_arriving(())
            return
        unread: Set[str] = set()
        found = self._files(root, place[2], unread)
        if place != self._place:
            self._gone.clear()
            self._waiting = {}
            arrived: List[str] = []
            has_gone = False
        else:
            arrived = self._arrived(found)
            has_gone = any(
                path not in found and not _is_under(path, unread)
                for path in self._known
            )
        self._place, self._known, self._unread = place, found, unread
        files.note_arriving(self._waiting)
        if arrived or has_gone:
            # The printer reads the same drive.
            os.sync()
        for path in arrived:
            _tell(Path(path).relative_to(root).as_posix())

    def _files(
        self, root: str, extensions: FrozenSet[str], unread: Set[str]
    ) -> Dict[str, Version]:
        found: Dict[str, Version] = {}
        for folder, folders, names in walk(
            root, onerror=lambda error: unread.add(str(error.filename))
        ):
            folders[:] = [name for name in folders if not _is_hidden(name)]
            for name in names:
                if _is_hidden(name) or get_file_extension(name) not in extensions:
                    continue
                path = os.path.join(folder, name)
                try:
                    status = os.lstat(path)
                except FileNotFoundError:
                    continue
                except OSError:
                    unread.add(path)
                    continue
                if stat.S_ISREG(status.st_mode):
                    found[path] = (status.st_size, status.st_mtime_ns)
        return found

    def _arrived(self, found: Dict[str, Version]) -> List[str]:
        self._gone.append(
            frozenset(
                version
                for path, version in self._known.items()
                # One that was arriving is still to be told of, by its new name.
                if path not in found and path not in self._waiting
            )
        )
        moved = frozenset().union(*self._gone)
        waiting: Dict[str, int] = {}
        arrived = []
        for path, version in found.items():
            same = self._known.get(path) == version
            if same and path not in self._waiting:
                continue
            if version in moved or stored_here(path, version):
                continue
            if _is_under(path, self._unread):
                continue
            looks = self._waiting.get(path, 0) + 1 if same else 0
            closed = files.is_closed(path) if same else False
            if closed or (closed is None and looks >= UNCHANGED_LOOKS):
                arrived.append(path)
            else:
                waiting[path] = looks
        self._waiting = waiting
        return arrived


def _is_under(path: str, folders: Set[str]) -> bool:
    return any(path == one or path.startswith(one + os.sep) for one in folders)


def _is_hidden(name: str) -> bool:
    """With what the computers that open the folder keep in it for themselves:
    ``._model.ctb`` beside ``model.ctb``, and what is in ``.Trashes``."""
    return name.startswith(".") or is_hidden_entry(name)


def _tell(file: str) -> None:
    if is_safe_for_printer(file):
        logger.info("A file was put in the folder: %r", file)
        home_assistant.tell(Event.FILE_RECEIVED, file)
        return
    # The page refuses it. It is here all the same.
    logger.warning(
        "A file whose name or folder the printer cannot be given was put in the "
        "folder: %r. Give it a name without an apostrophe",
        file,
    )
    home_assistant.tell(
        Event.FILE_TO_SEE, file.encode("utf-8", "replace").decode("utf-8")
    )


def _every() -> float:
    known = printer_access.last_known()
    if known is not None and printer_access.is_printing(known[0]):
        return WHILE_PRINTING_SECS
    return EVERY_SECS


def _look_for_ever() -> None:
    watch = Watch()
    failed = False
    while True:
        try:
            watch.look()
            failed = False
        except Exception as error:
            if not failed:
                logger.warning("The folder of the files is not looked at: %r", error)
            failed = True
        time.sleep(_every())


def start() -> None:
    threading.Thread(target=_look_for_ever, name="dropped", daemon=True).start()
