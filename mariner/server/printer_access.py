"""The one way in to the printer's serial port.

The web UI polls the printer every few seconds, the SDCP service does the
same for its clients, and a slicer can send a command at any moment. They all
share a single serial line on which a command is followed by its answer, so
two conversations at once read each other's answers. Everything that talks to
the printer goes through this module and therefore waits its turn.

The port itself is kept open from one conversation to the next by
``mariner.printer.SerialConnection``, which has a lock of its own, taken
after this module's and for no longer: it is what opens the port again
after the cable was pulled.

This module also answers the question every file operation has to ask before
replacing or removing a file: is the printer reading it right now? See
``usage_of`` and ``unless_in_use``.

The answer comes from the printer itself, so it is the same whether the print
was started from Meepearl, from a slicer or from the printer's own screen. When
the printer does not give a clear answer, the question cannot be settled, and
an existing file is treated as in use until it can be.

Three locks, always taken in this order, never the other way round:

1. ``_change_lock`` makes "check that a file is free, then change it" and
   "start a print" exclude each other.
2. ``_serial_lock`` is held for the length of one conversation with the
   printer, which can be seconds.
3. ``_memory_lock`` guards the two things remembered between conversations,
   and is never held while anything else happens.

A status poll takes the second, then the third. A file operation that needs
nothing from the printer, such as storing a new file, does not ask the
printer itself. It can still wait behind a print that is being started, or
behind another file operation that has to ask the printer again, for as
long as the printer takes to answer: seconds when it is silent.
"""

import os
import threading
import time
from contextlib import contextmanager, nullcontext
from enum import Enum
from pathlib import Path
from typing import (
    Any,
    Callable,
    ContextManager,
    Dict,
    Iterator,
    Optional,
    Tuple,
    Type,
    cast,
)

import serial
from pyre_extensions import none_throws

from mariner import config
from mariner.exceptions import (
    CommandNotSent,
    FileNotSelected,
    PlateMoves,
    PrintAlreadyRunning,
    RobotWorks,
    UpdateUnderWay,
    PrintJustStarted,
    UnexpectedPrinterResponse,
)
from mariner.printer import (
    ChiTuPrinter,
    PrinterState,
    PrintStatus,
    forget_firmware_version,
    retained_firmware_version,
)
from mariner.server import links, sending
from mariner.server.files import printable_relative_path, resolve_in_files_directory
from mariner.server.utils import retry

TRANSIENT_ERRORS: Tuple[Type[Exception], ...] = (
    UnexpectedPrinterResponse,
    serial.SerialException,
)

_ACTIVE_STATES: Tuple[PrinterState, PrinterState, PrinterState] = (
    PrinterState.STARTING_PRINT,
    PrinterState.PRINTING,
    PrinterState.PAUSED,
)

# How long a status read stays good enough to decide whether a file is in
# use. Long enough for a check before an upload and another as it completes,
# or for a batch of deletions, to share one conversation with the printer;
# short enough that a print started from the printer's own screen is noticed
# almost at once.
_STATUS_MAX_AGE_SECS = 1.0

# Giving up on a printer that stays silent takes several seconds. That
# silence is kept longer, so that the same refusal is not paid for again on
# every attempt. Keeping it errs on the safe side: while it lasts, existing
# files stay protected. It is replaced by the next status read, and it is
# never enough to grant an override (see ``unless_in_use``). Any other
# answer, however unclear, is kept no longer than a clear one, so that
# trying again a moment later does ask again.
_SILENCE_MAX_AGE_SECS = 30.0

# How old a status may be to be shown or recorded without asking the printer
# again. The page, a slicer's connection and ``following`` each look every few
# seconds: when they do so at about the same time, one reading serves them all.
# Shorter than the intervals they come with, so that each look brings news.
_SHARED_STATUS_SECS = 2.5

# How old a status may be for the printer to be asked its firmware version
# on the strength of it (see ``firmware_version``). The dashboard reads the
# status every 5 seconds, so what it left behind is still good when the
# diagnostics are opened from it. Short, because a print may be started
# from the printer's own screen at any time. The diagnostics part of the
# page (``FIRMWARE_ASKED_WITHIN_SECS``) says when it is not asked.
_FIRMWARE_STATUS_MAX_AGE_SECS = 10.0

# For a moment after being told to print, the printer still reports that it
# is idle. A file Meepearl has just started printing is treated as in use for
# this long, or until the printer reports a print itself.
_START_GRACE_SECS = 30.0

# The first two are reentrant, so that code holding one of them can call the
# helpers below. The third is never held across a call.
_change_lock = threading.RLock()
_serial_lock = threading.RLock()
_memory_lock = threading.Lock()

# The last status read and when. Guarded by _memory_lock.
_last_status: Optional[Tuple[float, PrintStatus, str]] = None

# The file Meepearl last started printing and when, until the printer reports
# a print itself or the grace period runs out. Only one: no other print is
# started meanwhile (see ``start_print``). Guarded by _memory_lock.
_just_started: Optional[Tuple[Path, float]] = None

# What was last known of a print, for as long as the printer has not said since
# that it is over: when, by the clock and by the time that went by, and what the
# page was told. Too long ago, it says nothing of now.
LAST_PRINTING_MAX_AGE_SECS: float = 12 * 3600.0
_last_printing: Optional[Tuple[float, float, Dict[str, Any]]] = None
# When a print was started from here that the printer has not spoken of since:
# nothing to show, but no rest either.
_last_started: Optional[float] = None
# When a print was last told to stop from here, until it is at rest
# or another begins: the printer may speak of it for a while, as the plate goes up.
_STOPPING_SECS: float = 5 * 60.0
_stop_asked: Optional[float] = None
# Whether it was known since Meepearl started: until then, the history tells.
_printing_known = False


def note_printing(told: Dict[str, Any]) -> None:
    """The printer was just seen printing: *told* is what the page is told."""
    global _last_printing, _last_started, _printing_known
    stop_asked = _stop_asked
    if stop_asked is not None and time.monotonic() - stop_asked < _STOPPING_SECS:
        return
    _last_printing = (time.time(), time.monotonic(), told)
    _last_started = None
    _printing_known = True


def forget_last_printing() -> None:
    global _last_printing, _last_started, _printing_known, _stop_asked
    _last_printing = None
    _stop_asked = None
    _last_started = None
    _printing_known = True


def last_seen_printing() -> Optional[Dict[str, Any]]:
    """What a printer that no longer answers was last seen printing."""
    known = _last_printing
    # The clock of the computer may be set meanwhile; not the time gone by.
    if known is None or time.monotonic() - known[1] >= LAST_PRINTING_MAX_AGE_SECS:
        return None
    return {**known[2], "seen_at": int(known[0])}


def may_be_printing() -> bool:
    """Whether a printer that does not say was printing, last it did."""
    # Here, not at the top: it imports this module.
    from mariner.server.providers.sdcp.history import recorder

    started = _last_started
    if started is not None and time.monotonic() - started < LAST_PRINTING_MAX_AGE_SECS:
        return True
    if _printing_known:
        return last_seen_printing() is not None
    history = recorder()
    return history is not None and history.store.seen_printing_within(
        LAST_PRINTING_MAX_AGE_SECS
    )


class Usage(Enum):
    """What the print in progress means for a file or folder."""

    # Positively not being read by the printer.
    FREE = "free"
    # The printer is reading it, or something inside it.
    PRINTING = "printing"
    # Meepearl sent the command to print it a moment ago, and the printer
    # has yet to report that print. Cancelling does not lift this: nothing
    # the printer says in that moment tells a print that was stopped from
    # one that is about to begin.
    JUST_STARTED = "print just started"
    # A print is running, but which file it reads could not be established.
    UNIDENTIFIED_PRINT = "unidentified print"
    # No clear word from the printer: it answered something that settles
    # nothing, or the serial port could not be used.
    PRINTER_UNCLEAR = "printer answer unclear"
    # The printer was asked and nothing at all came back, or its serial
    # device is not there: it is off, or unplugged.
    PRINTER_UNREACHABLE = "printer unreachable"


class FileInUse(Exception):
    """Raised when a file operation could disturb a print in progress.

    ``usage`` says why, and is never ``Usage.FREE``.
    """

    def __init__(self, path: Path, usage: Usage) -> None:
        # The name is quoted: it comes from a client and ends up in logs,
        # where a line break in it would start a line of its own.
        super().__init__(f"{path.name!r}: {usage.value}")
        self.path = path
        self.usage = usage


def forget_everything() -> None:
    """Drop everything remembered about the printer.

    The next check then asks the printer, and a print started a moment ago
    is no longer assumed. Used by tests to start from a clean slate.
    """
    global _last_status, _just_started, _printing_known
    hold_back(False)
    forget_last_printing()
    _printing_known = False
    with _memory_lock:
        _last_status = None
        _just_started = None
    sending.forget_everything()
    forget_firmware_version()


def forget_printer() -> None:
    """Forget what the printer said: another one is spoken to from now on."""
    forget_status()
    forget_last_printing()
    forget_firmware_version()


def forget_status() -> None:
    global _last_status
    with _memory_lock:
        _last_status = None


@contextmanager
def _open_printer() -> Iterator[ChiTuPrinter]:
    with _serial_lock:
        with _printer() as printer:
            yield printer


def _printer() -> Any:
    kind, address = config.get_printer_link()
    if kind == links.SERIAL:
        return ChiTuPrinter()
    return links.open_link(kind, address)


@contextmanager
def printer_session() -> Iterator[ChiTuPrinter]:
    """Open the printer for one conversation, exclusively.

    For sending commands. What the printer was last known to be doing is
    forgotten afterwards, since a command may have changed it. To read the
    status, use ``read_status``, which remembers its answer.
    """
    with _open_printer() as printer:
        try:
            yield printer
        finally:
            forget_status()


def stop_print() -> None:
    """Tell the printer to stop the print under way.

    Every interface stops a print through here: a print that was told to
    stop is recorded as stopped, however close to its end. Raises whatever
    ``ChiTuPrinter.stop_printing`` raises, and then nothing is recorded: the
    print may be going on.
    """
    global _stop_asked
    # Here, not at the top: these import this module.
    from mariner.server import adhesion
    from mariner.server.providers.sdcp.history import recorder

    is_given_up = sending.give_up()
    if (plate_stops := _plate_stops) is not None:
        # Whoever asks that way, a slicer or a script, wants nothing to move.
        plate_stops()
        is_given_up = True
    if is_given_up and read_status()[0].state == PrinterState.IDLE:
        # It has not begun. Another print may have, from the printer's screen:
        # unless the printer says that it is at rest, it is told to stop.
        return
    # About to begin, it is stopped once it has.
    about_to_begin = sending.path_under_way() is not None
    with _change_lock if about_to_begin else nullcontext():
        with printer_session() as printer:
            printer.stop_printing()
            adhesion.forget()
            forget_last_printing()
            _stop_asked = time.monotonic()
            # Before anybody can read the status the command led to.
            history = recorder()
            if history is not None:
                history.stop_asked()


def pause_print_if(still: Callable[[PrintStatus, str], bool]) -> bool:
    """Pause the print under way if *still* says so of a status read for it.

    For a pause nobody presses a button for. The printer is asked, and paused
    if need be, in one conversation: no command comes between the two.
    Returns whether it was told to pause, and raises whatever
    ``ChiTuPrinter.pause_printing`` raises.
    """
    with _serial_lock:
        if not still(*read_status()):
            return False
        with printer_session() as printer:
            printer.pause_printing()
    return True


def is_printing(status: PrintStatus) -> bool:
    """Whether the printer reports a print, be it paused."""
    return status.state in _ACTIVE_STATES


# Set while Meepearl is being updated: no print begins.
_held_back = False


def no_print_begins() -> ContextManager[Any]:
    """While this is held, no print is started from here, nor a file changed."""
    return cast(ContextManager[Any], _change_lock)


def hold_back(held: bool) -> None:
    global _held_back
    _held_back = held


def held_back() -> bool:
    return _held_back


# Set while the plate moves for something else than a print (see ``plate``):
# what stops it.
_plate_stops: Optional[Callable[[], None]] = None


def plate_moves(stops: Optional[Callable[[], None]]) -> None:
    global _plate_stops
    _plate_stops = stops


def plate_is_moving() -> bool:
    return _plate_stops is not None


# Set while another machine is at work at the printer (see ``robots``).
_robot_works = False


def robot_works(works: bool) -> None:
    global _robot_works
    _robot_works = works


def robot_is_working() -> bool:
    return _robot_works


def check_nothing_moves() -> None:
    """Raise ``SomethingMoves`` if something but a print does."""
    if _plate_stops is not None:
        raise PlateMoves()
    if _robot_works:
        raise RobotWorks()


def start_print(
    name: str,
    check_adhesion: Optional[bool] = None,
    only_if: Optional[Callable[[PrintStatus], None]] = None,
) -> str:
    """Tell the printer to print the file a client calls *name*.

    Every interface starts a print through here. Returns the path that was
    sent to the printer, relative to the files directory, which is how the
    printer knows the file; see ``files.printable_relative_path``, whose
    NotPrintable this raises if *name* does not lead to a file that can be
    printed. That is checked here, with file changes held off, so that the
    file cannot be removed between the check and the command.

    The file counts as in use from the moment the print command is sent,
    before the printer reports the print. That holds even if the printer's
    answer to that command is lost and this raises: the print may well be
    starting, and wrongly protecting a file for a moment is harmless.

    Nothing is remembered when the print cannot have started: the name was
    refused outright (``ValueError``), the printer did not select the file
    (``FileNotSelected``), which comes before the print command and
    includes a printer that is switched off, or the line failed before the
    print command was written (``CommandNotSent``).

    Raises ``PrintAlreadyRunning``, sending no print command, if the
    printer reports a print under way, and ``PrintJustStarted`` if Meepearl
    started one a moment ago that the printer has yet to report: the
    printer might select the new file while still reading the old one, and
    the file it then names would no longer be the one to protect.

    A printer whose answer settles nothing is still sent the command, and
    turns it down itself if it cannot print. Refusing on anything short of
    a clear "idle" would be safer still, but would leave a board that
    answers tersely unable to print at all.

    Otherwise raises whatever ``ChiTuPrinter.start_printing`` raises.

    *check_adhesion* says whether to pause this print early on to see that it
    holds (see ``adhesion``); None leaves it to the settings.

    *only_if* is given what the printer just reported, once no file can change
    any more: whatever it raises is raised here, and nothing was sent.

    A printer that prints from its own memory is sent the file first: that goes
    on after this returned (see ``launch``).
    """
    return launch(name, check_adhesion, only_if)[0]


def launch(
    name: str,
    check_adhesion: Optional[bool] = None,
    only_if: Optional[Callable[[PrintStatus], None]] = None,
    when_over: Optional[sending.Over] = None,
    asked_as: Optional[str] = None,
) -> Tuple[str, bool]:
    """As ``start_print``, and whether the file is being sent to the printer.

    The print is then started later, if nothing has changed: *when_over* is
    told how that went, and only then (see ``sending``, for *asked_as* too).
    """
    with _change_lock:
        if _held_back:
            raise UpdateUnderWay()
        check_nothing_moves()
        relative_path = printable_relative_path(name)
        if config.get_printer_link()[0] == links.SERIAL:
            return (_start_now(relative_path, check_adhesion, only_if), False)
        status, _ = read_status()
        if status.state in _ACTIVE_STATES or sending.path_under_way() is not None:
            raise PrintAlreadyRunning()
        if file_just_started() is not None:
            raise PrintJustStarted()
        if only_if is not None:
            only_if(status)
        path: Path = none_throws(resolve_in_files_directory(relative_path))
        version: Tuple[int, int] = _version(path)
        link: Tuple[str, str] = config.get_printer_link()

        def still_so(status: PrintStatus) -> None:
            if config.get_printer_link() != link:
                raise sending.NotAsItWas("settings_changed")
            if not is_confirmed_idle(status):
                raise sending.NotAsItWas("printer_silent")
            try:
                same = _version(path) == version
            except OSError:
                same = False
            if not same:
                raise sending.NotAsItWas("file_changed")
            sending.commit()

        sending.begin(
            relative_path,
            path,
            _printer().send,
            lambda: not read_status()[0].receiving,
            lambda: _start_now(relative_path, check_adhesion, still_so),
            when_over,
            asked_as,
        )
        return (relative_path, True)


def _version(path: Path) -> Tuple[int, int]:
    said = path.stat()
    return (said.st_size, said.st_mtime_ns)


def _start_now(
    relative_path: str,
    check_adhesion: Optional[bool],
    only_if: Optional[Callable[[PrintStatus], None]],
) -> str:
    """Give the printer the command to print, as ``start_print`` has it."""
    # Here, not at the top: these import this module.
    from mariner.server import adhesion
    from mariner.server.providers.sdcp.history import recorder

    with _change_lock:
        status, _ = read_status()
        if status.state in _ACTIVE_STATES:
            raise PrintAlreadyRunning()
        if file_just_started() is not None:
            raise PrintJustStarted()
        if only_if is not None:
            only_if(status)
        with printer_session() as printer:
            try:
                printer.start_printing(relative_path)
            except (ValueError, FileNotSelected, CommandNotSent):
                # The print command never reached the printer.
                raise
            except BaseException:
                # It may have: only its answer is known to be missing. The
                # print being recorded, if any, may be going on.
                _remember_started(relative_path)
                adhesion.forget()
                raise
            _remember_started(relative_path)
            history = recorder()
            if history is not None:
                history.print_started()
            adhesion.print_started(relative_path, check_adhesion)
    return relative_path


def _remember_started(relative_path: str) -> None:
    global _just_started, _last_started, _stop_asked
    _last_started, _stop_asked = time.monotonic(), None
    started = resolve_in_files_directory(relative_path)
    if started is not None:
        with _memory_lock:
            _just_started = (started, time.monotonic())


def _query_printer() -> Tuple[PrintStatus, str]:
    with _open_printer() as printer:
        # Asked once here: the printer class makes its own three attempts
        # and reports a line failure as CLOSED instead of raising.
        status = printer.get_print_status()
        if status.state == PrinterState.CLOSED:
            return (status, "")
        try:
            selected_file = retry(
                printer.get_selected_file, TRANSIENT_ERRORS, num_retries=3
            )
        except TRANSIENT_ERRORS:
            selected_file = ""
        return (status, _named_here(selected_file or ""))


def _named_here(told: str) -> str:
    """The name Meepearl has for the file that the printer calls *told*: one
    that was sent the file does not know the folder it came from."""
    if not told or config.get_printer_link()[0] == links.SERIAL:
        return told
    # Here, not at the top: it imports this module.
    from mariner.server.providers.sdcp.history import recorder

    history = recorder()
    # The second outlasts a restart.
    for name in (sending.last_name(), history.store.open_print()[0] if history else ""):
        if os.path.basename(name) == told:
            return name
    return told


def read_status() -> Tuple[PrintStatus, str]:
    """Ask the printer for its print status and its selected file.

    A printer that cannot be reached, or whose answers cannot be read after
    a few attempts, is reported as CLOSED with no selected file, so callers
    never have to handle a serial failure themselves. An answer of nothing
    but ``ok`` is reported as IDLE with ``counters_seen`` False, which
    settles nothing either (see ``is_confirmed_idle``).

    If the status is known but the selected file cannot be read, the status
    is kept and the file is reported as ``""``: knowing that a print is
    running matters even when its file is unknown.
    """
    global _last_status, _just_started
    # Held until the answer is stored, not only while asking: otherwise an
    # answer read just before a print is started could be stored just
    # after, and be taken for the printer's word on that print.
    with _serial_lock:
        try:
            status, selected_file = _query_printer()
        except TRANSIENT_ERRORS + (OSError,):
            status, selected_file = PrintStatus(state=PrinterState.CLOSED), ""
        with _memory_lock:
            _last_status = (time.monotonic(), status, selected_file)
            if status.state in _ACTIVE_STATES:
                # The printer now reports a print itself, and names its
                # file. What Meepearl assumed since it started one is no
                # longer needed, whoever asked.
                _just_started = None
        if status.state == PrinterState.CLOSED:
            # Switched off, maybe to come back with another firmware.
            forget_firmware_version()
        return (status, selected_file)


def _remembered_status() -> Optional[Tuple[PrintStatus, str]]:
    """The last status read, if it is recent enough to rely on."""
    with _memory_lock:
        if _last_status is None:
            return None
        read_at, status, selected_file = _last_status
    max_age = _SILENCE_MAX_AGE_SECS if status.silent else _STATUS_MAX_AGE_SECS
    if time.monotonic() - read_at >= max_age:
        return None
    return (status, selected_file)


def shared_status() -> Tuple[PrintStatus, str]:
    """The status to show or record: read by whoever looked a moment ago, or now.

    A command forgets what was read, so what follows one is always news. That
    the printer did not answer is only taken from who was asking when this
    was called: whoever looks again, to try again, has it asked again.
    """
    called_at = time.monotonic()
    with _serial_lock:
        # Looked at once the line is free: whoever held it may have read it.
        with _memory_lock:
            if _last_status is not None:
                read_at, status, selected_file = _last_status
                good_since = (
                    called_at
                    if status.state == PrinterState.CLOSED
                    else time.monotonic() - _SHARED_STATUS_SECS
                )
                if read_at > good_since:
                    return (status, selected_file)
        return read_status()


def last_known() -> Optional[Tuple[PrintStatus, float]]:
    """What the printer was last known to be doing, and how many seconds ago.

    From memory: the printer is not asked. None if nothing is remembered, as
    after a command, which may have changed it.
    """
    with _memory_lock:
        if _last_status is None:
            return None
        read_at, status, _ = _last_status
    return (status, time.monotonic() - read_at)


def last_selected() -> str:
    """The file the printer last said it has selected, "" if that is not known.

    From memory too, and however long ago.
    """
    with _memory_lock:
        return _last_status[2] if _last_status is not None else ""


def _may_ask_firmware() -> bool:
    """Whether a command that is no part of a print may go to the printer.

    Only when the printer positively said a short while ago that it is idle,
    and Meepearl has not told it to print since.
    """
    known = last_known()
    return (
        known is not None
        and known[1] < _FIRMWARE_STATUS_MAX_AGE_SECS
        and is_confirmed_idle(known[0])
        and file_just_started() is None
    )


def firmware_version() -> Optional[str]:
    """The printer's firmware version, if it is known or may be asked for.

    What the printer already said (the SDCP service asks when it starts) is
    given without a word on the line. Otherwise it is asked once, and only
    if ``_may_ask_firmware``, checked again with file changes and print
    starts held off: the print that is about to begin goes through there
    too. None if it may not be asked, or the printer does not say.
    """
    retained = retained_firmware_version()
    if retained is not None or not _may_ask_firmware():
        return retained
    with _change_lock:
        if not _may_ask_firmware():
            return None
        try:
            with _open_printer() as printer:
                return printer.get_firmware_version()
        except TRANSIENT_ERRORS + (OSError,):
            return None


def _recent_status() -> Tuple[PrintStatus, str]:
    """The status, asking the printer only if nothing recent is remembered.

    If someone else is talking to the printer, this waits for them, and then
    looks again before asking: a status poll that just finished has left its
    answer behind, and that answer will do.
    """
    remembered = _remembered_status()
    if remembered is not None:
        return remembered
    with _serial_lock:
        return _remembered_status() or read_status()


def file_just_started() -> Optional[Path]:
    """The file Meepearl started printing, while the printer has yet to say so.

    Forgotten by ``read_status`` as soon as the printer reports a print,
    and after the grace period if the printer never does.
    """
    global _just_started
    with _memory_lock:
        if _just_started is None:
            return None
        started, started_at = _just_started
        if time.monotonic() - started_at >= _START_GRACE_SECS:
            _just_started = None
            return None
        return started


def same_file(a: Path, b: Path) -> bool:
    """Whether two paths name the same file as the printer sees it.

    The printer reads a FAT filesystem, where one file answers to several
    names: any mix of upper and lower case, and a short ``MODEL~1.CTB``
    alias. So the filesystem is asked whether the two paths lead to the same
    file. Only when it cannot say, because one of them does not exist, are
    the names compared instead, without regard to case.
    """
    try:
        return os.path.samefile(a, b)
    except OSError:
        return str(a).casefold() == str(b).casefold()


def is_inside(file: Path, directory: Path) -> bool:
    """Whether *file* is somewhere under *directory*, however it is named."""
    return any(same_file(parent, directory) for parent in file.parents)


def _concerns(printing: Path, path: Path) -> bool:
    """Whether changing *path* would change the file being printed."""
    return same_file(printing, path) or is_inside(printing, path)


def is_confirmed_idle(status: PrintStatus) -> bool:
    """Whether the printer positively reported that nothing is printing.

    A printer also reads as IDLE when it answered with nothing but "ok",
    which says nothing about a print. Only an answer that carried the print
    counters counts.
    """
    return status.state == PrinterState.IDLE and status.counters_seen


def usage_of(path: Path) -> Usage:
    """What replacing or removing *path* would mean for the print in progress.

    The printer reads its file layer by layer for the whole print, so that
    file, and any folder holding it, must stay as they are until the print is
    over. *path* may be a file or a folder.

    A path that does not exist yet is always FREE, without asking the
    printer: nothing can be reading it, so a new file can be stored whatever
    the printer is doing.

    For an existing path the result is FREE only on positive evidence: the
    printer reports that it is idle, or reports a print whose file is found
    and is another one. Otherwise the path is in use, for one of the reasons
    the result tells apart. Refusing a harmless change costs a
    retry; allowing a harmful one costs the print.

    A printer that Meepearl sends its files to prints from its own memory:
    what it does not say clearly, or at all, keeps nothing here from changing.
    Only the file being sent to it is read, and the one it is known to print
    keeps its name and its place while it does. Where a printer that is only
    watched reads its files is not known.
    """
    if not os.path.lexists(path):
        return Usage.FREE

    # Being sent, it is read here, whatever the printer is doing.
    under_way = sending.path_under_way()
    if under_way is not None and _concerns(under_way, path):
        return Usage.JUST_STARTED

    status, selected_file = _recent_status()
    has_its_own = config.get_printer_link()[0] in links.SENT_TO

    if status.state in _ACTIVE_STATES:
        printing = resolve_in_files_directory(selected_file) if selected_file else None
        if printing is not None and os.path.lexists(printing):
            return Usage.PRINTING if _concerns(printing, path) else Usage.FREE
        if not has_its_own:
            return Usage.UNIDENTIFIED_PRINT

    started = file_just_started()
    if started is not None and _concerns(started, path):
        return Usage.JUST_STARTED
    if has_its_own or is_confirmed_idle(status):
        return Usage.FREE
    return Usage.PRINTER_UNREACHABLE if status.silent else Usage.PRINTER_UNCLEAR


@contextmanager
def unless_in_use(path: Path, *, even_if_unreachable: bool = False) -> Iterator[None]:
    """Run the block only if *path* is free, raising FileInUse otherwise.

    Starting a print through Meepearl is held off for the whole block, so a
    print cannot begin on *path* between the check and the change the block
    makes. Keep the block short, a rename or a single removal.

    *even_if_unreachable* lets the block run although the printer is
    positively silent (``Usage.PRINTER_UNREACHABLE``). It is for a user who
    knows the printer is switched off and says so explicitly. It is granted
    only on silence observed after this request arrived, never on silence
    remembered from before, and never when the printer answered anything
    at all or could not be asked.
    """
    asked_at: Optional[float] = None
    if os.path.lexists(path):
        # The printer is asked before the lock is taken, so that operations
        # that need nothing from it are not held up meanwhile.
        if even_if_unreachable:
            read_status()
            asked_at = time.monotonic()
        else:
            _recent_status()

    with _change_lock:
        usage = usage_of(path)
        if usage is Usage.PRINTER_UNREACHABLE and even_if_unreachable:
            if asked_at is None or time.monotonic() - asked_at >= _STATUS_MAX_AGE_SECS:
                # The wait for the lock outlasted the answer. Ask again.
                read_status()
                usage = usage_of(path)
            if usage is Usage.PRINTER_UNREACHABLE:
                usage = Usage.FREE
        if usage is not Usage.FREE:
            raise FileInUse(path, usage)
        yield
