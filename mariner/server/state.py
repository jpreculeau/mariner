"""What Meepearl keeps from one start to the next, and nobody else reads.

The key that signs sessions, the password's hash, the settings changed
from the page. All in one folder of the account Meepearl runs under,
closed to every other: what is there says who may drive the printer.
"""

import contextlib
import errno
import logging
import os
import secrets
import stat
import tempfile
from pathlib import Path
from typing import Any, Iterator, List, Optional, Tuple, cast

from mariner import config

logger: logging.Logger = logging.getLogger(__name__)

SESSION_KEY_BYTES = 32

# Where to keep things when the folder asked for cannot be used: in the
# home of the account, which stays from one start to the next.
_FALLBACKS: List[str] = config.STATE_FALLBACKS

_directory: Optional[Path] = None
# Whether the folder in use is not the one that holds what was kept: the
# one asked for is there and cannot be used, or nothing better than a
# folder that goes at the next restart was found.
_makeshift = False
# The key of sessions, while it could not be written.
_unkept_key: Optional[bytes] = None
# Whether that one was made because the key kept could not be read: it is
# looked at again, and the one kept is used once it can be read.
_unkept_for_a_read = False

# What is answered when something could not be written here.
NOT_WRITTEN = {
    "code": "state_not_written",
    "title": "Not Kept",
    "description": "Meepearl could not save this: the folder where it keeps its "
    "password and settings cannot be written to. The drive may be full or "
    "read-only. Nothing was changed.",
}


def forget() -> None:
    """Look for the folder again at the next use. For tests."""
    global _directory, _makeshift, _unkept_key, _unkept_for_a_read
    _directory = None
    _makeshift = False
    _unkept_key = None
    _unkept_for_a_read = False


def is_makeshift() -> bool:
    """Whether what was kept may be out of reach.

    Then "no password is kept" does not mean that none was ever set, and
    must not open the door: see ``mariner.server.auth``.
    """
    if _directory is not None:
        # Looked at each time: given to another account while Meepearl
        # runs, by a restore say, it is out of reach from then on.
        return _makeshift or not _still_usable(_directory)
    # Not yet looked for, and not made for the sake of asking: the one
    # asked for is there and cannot be used.
    wanted = os.path.expanduser(config.get_state_directory())
    if os.path.lexists(wanted):
        return not _usable(wanted)
    # Nor is there anywhere to make one that lasts.
    return not any(_can_be_made(one) for one in [wanted] + _FALLBACKS)


def _can_be_made(wanted: str) -> bool:
    """Whether a folder could be made at *wanted*, without making it."""
    return config.state_directory_can_be_made(wanted)


def _still_usable(folder: Path) -> bool:
    """Whether the folder in use is still there and this account's.

    Nothing is made, nor put right: made again after it went, it would
    be empty, and say that no password was ever chosen. Whether it can
    be written is not asked: on a drive gone read-only the password is
    still read, and the page must go on showing and stopping a print;
    what cannot be kept is said when keeping it is asked for.
    """
    try:
        status = os.lstat(folder)
    except OSError:
        return False
    return (
        stat.S_ISDIR(status.st_mode)
        and status.st_uid == os.geteuid()
        and os.access(folder, os.R_OK | os.X_OK)
    )


def _usable(wanted: str) -> bool:
    """Whether *wanted* is, or can be made, a folder of this account alone."""
    wanted = os.path.expanduser(wanted)
    if os.path.realpath(wanted) != os.path.abspath(wanted):
        # Reached through a link: it could lead to where another account
        # reads or writes.
        return False
    try:
        os.makedirs(wanted, mode=0o700, exist_ok=True)
        status = os.lstat(wanted)
        if not stat.S_ISDIR(status.st_mode) or status.st_uid != os.geteuid():
            return False
        if stat.S_IMODE(status.st_mode) != 0o700:
            os.chmod(wanted, 0o700)
    except OSError:
        return False
    return os.access(wanted, os.R_OK | os.W_OK | os.X_OK)


def directory() -> Path:
    """The folder things are kept in, made if need be.

    The one the configuration names; failing that one in the home of the
    account; failing that one that lasts until the computer restarts, so
    that Meepearl starts all the same.
    """
    global _directory, _makeshift
    if _directory is not None:
        # Even gone: another is not taken in its place while Meepearl
        # runs (see ``is_makeshift``).
        return _directory
    wanted = config.get_state_directory()
    # Looked at before anything is made: was something kept there?
    was_there = os.path.lexists(os.path.expanduser(wanted))
    asked: List[str] = []

    def usable(folder: str) -> bool:
        asked.append(folder)
        return _usable(folder)

    chosen = config.state_directory_to_write(_FALLBACKS, usable)
    if chosen is not None:
        made = Path(chosen)
        _directory = made
        if len(asked) == 1:
            _makeshift = False
            return made
        _makeshift = was_there
        logger.warning(
            "Not keeping settings in %r; using %r%s",
            wanted,
            str(made),
            (
                ". What was kept there cannot be read: Meepearl's page "
                "stays shut until that folder belongs to the account "
                "Meepearl runs under and can be written"
                if was_there
                else ""
            ),
        )
        return made
    made = Path(tempfile.mkdtemp(prefix="meepearl-state-"))
    _directory = made
    _makeshift = True
    logger.warning(
        "Not keeping settings in %r; using %r, which does not outlast a "
        "restart of the computer. Meepearl's page stays shut until it has "
        "a folder to keep its password in",
        wanted,
        str(made),
    )
    return made


def _checked(name: str) -> str:
    if not name or name in (".", "..") or "/" in name or "\x00" in name:
        raise ValueError(f"not the name of something kept: {name!r}")
    return name


def _path(name: str) -> Path:
    return directory() / _checked(name)


def _existing() -> Optional[Path]:
    """The folder to look in, if there is one: none is made for looking.

    The one that is found is the one in use from then on, as if
    something had been kept in it: at a start where everything is
    already kept, nothing is written for a long time, and what holds
    while Meepearl runs (see ``is_makeshift``) must hold all the same.
    """
    global _directory, _makeshift
    if _directory is not None:
        return _directory
    wanted = os.path.expanduser(config.get_state_directory())
    chosen = config.state_directory_to_read(_FALLBACKS, _usable)
    found: Optional[Path] = Path(chosen) if chosen is not None else None
    if found is not None and chosen != wanted:
        logger.warning("Not keeping settings in %r; using %r", wanted, str(found))
    if found is not None:
        _directory, _makeshift = found, False
    return found


def in_use() -> Optional[Path]:
    """The folder in use, where one was settled on; none is looked for."""
    return _directory


def exists(name: str) -> bool:
    """Whether anything is kept under *name*, usable or not. An error of
    any kind other than "nothing there" is raised."""
    folder = _existing()
    if folder is None:
        _checked(name)
        return False
    try:
        os.lstat(folder / _checked(name))
    except (FileNotFoundError, NotADirectoryError):
        return False
    return True


def read(name: str) -> Optional[bytes]:
    """What is kept under *name*, or None where nothing usable is.

    An error that stops it being read just now (too many files open, a
    card that fails) is raised: it is not "nothing there".

    Only a plain file of this account that no other can read or write: one
    left otherwise is not trusted, and reads as nothing. Looking makes no
    folder: only keeping something does.
    """
    folder = _existing()
    if folder is None:
        _checked(name)
        return None
    path = folder / _checked(name)
    try:
        # Not held up by a pipe put in the place of a file.
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        return None
    except OSError as error:
        # A link, or a pipe with nobody to write to it: not to be used.
        # Any other failure is that the file cannot be read just now,
        # which says nothing of what is in it: it is raised.
        if error.errno == errno.ELOOP:
            logger.warning("%r is a link and is not followed", str(path))
            return None
        if error.errno == errno.ENXIO:
            return None
        raise
    try:
        status = os.fstat(descriptor)
        if (
            not stat.S_ISREG(status.st_mode)
            or status.st_uid != os.geteuid()
            or stat.S_IMODE(status.st_mode) & 0o077
        ):
            logger.warning(
                "%r can be read or written by another account and is not used",
                str(path),
            )
            return None
        with os.fdopen(descriptor, "rb", closefd=False) as file:
            return file.read()
    finally:
        os.close(descriptor)


def version(name: str) -> Optional[Tuple[int, int]]:
    """Which file is kept under *name*, and when it last changed: its
    inode and the time its inode last changed, in nanoseconds; None where
    nothing is: no folder, or no file. An error of any other kind (a card
    that fails, say) is raised: it is not "nothing there".

    Another process that replaces it (as ``write`` does) gives it a new
    inode; one that rewrites it in place changes the time. The time is
    the ``ctime``, not the ``mtime``: it cannot be set back by hand or
    by a copy that keeps times. A link is not followed, as in ``read``,
    and looking makes no folder.
    """
    folder = _existing()
    if folder is None:
        _checked(name)
        return None
    try:
        status = os.lstat(folder / _checked(name))
    except FileNotFoundError:
        return None
    return status.st_ino, status.st_ctime_ns


class WriteFailed(OSError):
    """An OSError of keeping something, as against one of reading it."""


@contextlib.contextmanager
def keeping() -> Iterator[None]:
    """Around what writes or removes what is kept: whatever OSError it
    raises is raised as a ``WriteFailed``, with the same cause."""
    try:
        yield
    except WriteFailed:
        raise
    except OSError as error:
        raise WriteFailed(*error.args) from error


def write(name: str, content: bytes) -> None:
    """Keep *content* under *name*: whole, or not at all.

    Written aside and moved into place, so that a card pulled half-way
    leaves what was there.
    """
    path = _path(name)
    descriptor, scratch = tempfile.mkstemp(dir=path.parent, prefix=".writing-")
    try:
        with os.fdopen(descriptor, "wb") as file:
            os.fchmod(file.fileno(), 0o600)
            file.write(content)
            file.flush()
            os.fsync(file.fileno())
        os.replace(scratch, path)
    except BaseException:
        try:
            os.unlink(scratch)
        except OSError:
            pass
        raise


def since(name: str) -> Optional[float]:
    """When what is kept under *name* was last put, moved or changed, as
    seconds since 1970; None where nothing is. A link is not followed, and
    looking makes no folder."""
    folder = _existing()
    if folder is None:
        _checked(name)
        return None
    try:
        # The type checker does not know of st_ctime.
        return cast(Any, os.lstat(folder / _checked(name))).st_ctime
    except OSError:
        return None


def _copied(source: Path, scratch: Path, ours: bool = False) -> None:
    """Copy what is kept at *source* to *scratch*, a new file closed to
    others. A plain file only, and a link is not followed. With *ours*,
    only a file of this account, as it proves to be once opened."""
    # Not opened as a pipe or a device: a pipe would hold up.
    reading = os.open(source, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        opened = os.fstat(reading)
        if not stat.S_ISREG(opened.st_mode):
            raise OSError(errno.EINVAL, "Not a plain file", str(source))
        if ours and opened.st_uid != os.geteuid():
            raise OSError(errno.EPERM, "Not a file of this account", str(source))
        writing = os.open(scratch, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(writing, "wb") as copy:
            while True:
                chunk = os.read(reading, 65536)
                if not chunk:
                    break
                copy.write(chunk)
            copy.flush()
            os.fsync(copy.fileno())
    finally:
        os.close(reading)


def _forget(scratch: Path) -> None:
    try:
        os.unlink(scratch)
    except OSError:
        pass


def _second_name(source: Path, scratch: Path) -> None:
    """Give what is kept at *source* a second name, *scratch*, and leave the
    first where it is. A link is not followed. Where the file system will
    not link, or the file is this account's and open to others, a copy is
    made instead, closed to others; the rights of the file itself are not
    changed. What is another's is not opened, and what cannot be copied
    keeps the second name it was given."""
    try:
        os.link(source, scratch, follow_symlinks=False)
    except OSError as error:
        if error.errno not in (
            errno.EPERM,
            errno.EXDEV,
            errno.ENOTSUP,
            errno.EOPNOTSUPP,
        ):
            raise
        _copied(source, scratch, ours=True)
        return
    found = os.lstat(scratch)
    if (
        not stat.S_ISREG(found.st_mode)
        or not found.st_mode & 0o077
        or found.st_uid != os.geteuid()
    ):
        return
    closed = scratch.with_name(f".aside-{secrets.token_hex(8)}")
    try:
        _copied(scratch, closed, ours=True)
        os.replace(closed, scratch)
    except OSError:
        _forget(closed)


def set_aside(name: str, aside: str) -> None:
    """Keep what is kept under *name*, usable or not, under *aside* as well,
    in place of what was there. The record stays under *name*: the write
    that replaces it does so whole, and where that write fails, nothing was
    lost. A link is not followed, and what cannot be read is not read.
    Nothing kept is no trouble. What is set aside is closed to other
    accounts where it can be copied; where it cannot, that is said.
    """
    source, moved = _path(name), _path(aside)
    scratch = source.parent / f".aside-{secrets.token_hex(8)}"
    try:
        _second_name(source, scratch)
        os.replace(scratch, moved)
    except FileNotFoundError:
        _forget(scratch)
        return
    except BaseException:
        _forget(scratch)
        raise
    try:
        found = os.lstat(moved)
    except OSError:
        return
    if stat.S_ISREG(found.st_mode) and found.st_mode & 0o077:
        logger.warning(
            "What was set aside as %s is open to other accounts (mode %o)",
            aside,
            stat.S_IMODE(found.st_mode),
        )


def remove(name: str) -> None:
    try:
        os.unlink(_path(name))
    except FileNotFoundError:
        pass


def session_key() -> bytes:
    """The key sessions are signed with, the same at every start.

    Made the first time. A page left open then goes on working after
    Meepearl restarts, and whoever is signed in stays so.
    """
    global _unkept_key, _unkept_for_a_read
    if _unkept_key is not None and not _unkept_for_a_read:
        return _unkept_key
    try:
        kept = read("session.key")
        if kept is not None and len(kept) == SESSION_KEY_BYTES:
            _unkept_key = None
            _unkept_for_a_read = False
            return kept
        there = kept is not None or exists("session.key")
    except OSError as error:
        # The key kept cannot be read just now: it is left as it is, and
        # sessions are signed with another until it can be read.
        logger.warning("The key of sessions cannot be read just now: %s", error)
        if _unkept_key is None:
            _unkept_key = secrets.token_bytes(SESSION_KEY_BYTES)
        _unkept_for_a_read = True
        return _unkept_key
    if there:
        logger.warning("The key of sessions could not be used; making a new one")
    return new_session_key()


def session_key_is_kept() -> bool:
    """Whether the key sessions are signed with is the one on the disk:
    False after ``new_session_key`` could not write it."""
    return _unkept_key is None


def new_session_key() -> bytes:
    """Make and keep a new key: every session signed with the old ends."""
    global _unkept_key, _unkept_for_a_read
    key = secrets.token_bytes(SESSION_KEY_BYTES)
    _unkept_for_a_read = False
    try:
        write("session.key", key)
        _unkept_key = None
    except OSError as error:
        # Sessions then end when Meepearl stops, as they used to. The one
        # that is kept, which this one replaces, is not read back.
        logger.warning("The key of sessions could not be kept: %s", error)
        _unkept_key = key
    return key
