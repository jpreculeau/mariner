"""Holding a print back until it is warm enough, or until it is time for it to
end when it was wanted, and starting it then.

Only where that was asked for, of the page, and for one print at a time. The
printer then moves with nobody next to it: whenever something is not as it was
when that was asked, or is not known, the print is not started, and that is
said. It is never tried twice.

The wait is kept in memory alone: a Meepearl that starts again starts no print.
The name kept on the disk is there to say so, and for nothing else.

Locks, in this order: the one here, the plate's, the heater's,
``printer_access``'s. Nothing slow is done under the one here but starting the
print, or the plate, so that whoever gives
up is told whether it was in time.

A print that is to start hours later waits for its time first, and heats
nothing meanwhile. Where prints wait to be warm, it then does as any other, a
little before that time.

Where that was asked for, the plate stirs the resin once the wait is over, and
the print begins after that: the wait goes on until then, for nothing else to
come in between. Should the resin not be stirred to the end, no print begins.
"""

import logging
import math
import os
import secrets
import threading
import time
from typing import Any, Callable, Dict, NamedTuple, Optional, Tuple

from flask import Blueprint, Response, jsonify, make_response, request

from mariner.exceptions import (
    CommandNotSent,
    FileNotSelected,
    PlateMoves,
    PrintAlreadyRunning,
    SomethingMoves,
    UpdateUnderWay,
)
from mariner.printer import PrintStatus
from mariner import config
from mariner.server import (
    heating,
    home_assistant,
    printer_access,
    provenance,
    sending,
    standing,
    state,
)
from mariner.server.files import (
    NotPrintable,
    printable_relative_path,
    resolve_in_files_directory,
)
from mariner.server.home_assistant import Event, Held, Problem
from mariner.server.providers.sdcp.history import recorder

logger: logging.Logger = logging.getLogger(__name__)

EVERY_SECS: float = 15.0
# Looks further apart than this say nothing of what it was in between.
LONGEST_GAP_SECS: float = 60.0
# So many in a row that say nothing, of the sensor or of the printer.
MISSED_AT_MOST = 3
# That the plate is clear was said at the start: it does not stay true for ever.
LONGEST_MINUTES = 60

# For a print that starts at a given time. Somebody said when, hours before: no
# later than this: a day, which has 25 hours when the clocks go back.
LATEST_SECS: int = 25 * 3600
# How long before its time it begins to be made warm, at most.
_WARMED_BEFORE_SECS: float = 30 * 60.0
# How late it may start, where it does not wait to be warm.
_LATE_SECS: float = 10 * 60.0
# What stirring takes besides its minutes: to find the bottom of the vat from
# the very top, and to end the last move.
STIR_BESIDES_SECS = 90
# How many looks in a row may say nothing of the printer in all those hours.
_MISSED_BEFORE_ITS_TIME = 20

_KEPT_AS = "waiting"

# What the wait goes by: another value of any of these, and it is over.
_GOES_BY = (
    "enabled",
    "address",
    "token",
    "sensor",
    "heater",
    "heater_timer",
    "heat_wait_minutes",
    "wait_warm",
    "warm_from",
    "warm_to",
    "warm_minutes",
)

# Why a print was not started. The heater is left to ``heating`` after these:
# a print is under way, or may be.
_MAYBE_PRINTING = ("printing", "unsure")

TOO_COLD, TOO_HOT, UNKNOWN = "too_cold", "too_hot", "temperature_unknown"


class Refused(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class _NotAsItWas(Exception):
    """Found just before the print command: *why* it is not sent."""

    def __init__(self, why: str) -> None:
        super().__init__(why)
        self.why = why


# Which file it is, and in which version.
_Version = Tuple[str, int, int]


class _Wait:
    def __init__(
        self,
        held: Held,
        name: str,
        version: _Version,
        check_adhesion: Optional[bool],
        said: Optional[home_assistant.Reading],
        heats: bool,
        may_switch_off: bool,
        starts_in: Optional[float] = None,
        stir: Optional[int] = None,
    ) -> None:
        self.id: str = secrets.token_hex(8)
        self.held: Held = held
        self.name: str = name
        self.version: _Version = version
        self.check_adhesion = check_adhesion
        self.said = said
        # Whether it has the heater on, which one that is to start later has
        # not until its time comes near.
        self.heats: bool = heats
        self.may_switch_off: bool = may_switch_off
        self.warms: bool = is_on(held)
        # Over a little before the heater would be switched off for good.
        lasts = 60.0 * longest_minutes(held) - 45 if self.warms else _LATE_SECS
        now = time.monotonic()
        self.start_at: Optional[float] = None
        # When there is to be a look at how warm it is. Stays there for as long
        # as the heater is still to come on, which it does only in the cold.
        self.warm_at: Optional[float] = None
        if starts_in is not None:
            self.start_at = now + starts_in
            if self.warms:
                before = min(_WARMED_BEFORE_SECS, lasts / 2, starts_in)
                self.warm_at = now + starts_in - before
                lasts += starts_in - before
            else:
                lasts += starts_in
        self.over_at: float = now + lasts
        # For how many minutes the resin is stirred before it starts, if it is.
        self.stir: Optional[int] = stir
        # While it is: what stops that.
        self.stops_stirring: Optional[Callable[[], None]] = None
        # What was left of the wait when that began, which does not count.
        self.left: float = 0.0
        # Whether somebody started it, or another one, before it was time.
        self.is_by_hand = False
        # Whether nothing is printed after it: the heater is for it no more.
        self.is_given_up = False
        # How often somebody had switched the heater off when it was asked on.
        self.switched_off = 0
        self.warm_since: Optional[float] = None
        self.looked_at: float = time.monotonic()
        self.sensor_missed = self.printer_missed = self.heater_missed = 0


class _Ended(NamedTuple):
    id: str
    file: str
    # None once started.
    why: Optional[str]
    heater_left_on: bool


_lock = threading.Lock()
# Held by whoever is asking for a wait: that takes a while.
_asking = threading.Lock()
_current: Optional[_Wait] = None
_ended: Optional[_Ended] = None


def longest_minutes(held: Held) -> int:
    """How long a print may wait: no longer than the heater, where there is
    one, may stay on for it."""
    if not held["heater"]:
        return LONGEST_MINUTES
    return min(held["heat_wait_minutes"], LONGEST_MINUTES)


def is_on(held: Held) -> bool:
    return bool(held["enabled"] and held["wait_warm"] and held["sensor"])


def _celsius(said: home_assistant.Reading) -> float:
    degrees, unit = said
    return (degrees - 32) / 1.8 if unit == "°F" else degrees


def _against(held: Held, said: home_assistant.Reading) -> Optional[str]:
    """What is wrong with the temperature, if anything is."""
    degrees = round(_celsius(said), 1)
    if degrees < held["warm_from"]:
        return TOO_COLD
    return TOO_HOT if degrees > held["warm_to"] else None


def question() -> Optional[Dict[str, Any]]:
    """What is to be asked before a print is started now, if anything is."""
    held = home_assistant.set_up()
    if not is_on(held):
        return None
    said: Optional[home_assistant.Reading] = None
    try:
        said = home_assistant.read_sensor(held)
        wrong = _against(held, said)
    except Problem:
        wrong = UNKNOWN
    if wrong is None:
        return None
    return {
        "code": wrong,
        "temperature": _shown_reading(said),
        "from": held["warm_from"],
        "to": held["warm_to"],
        "heats": bool(held["heater"]),
    }


def _version_of(name: str) -> Optional[_Version]:
    path = resolve_in_files_directory(name)
    if path is None:
        return None
    try:
        said = os.stat(path)
    except OSError:
        return None
    return (str(path), said.st_size, said.st_mtime_ns)


def later() -> Optional[Dict[str, Any]]:
    """What a print that starts at a given time waits for as well, if anything."""
    held = home_assistant.set_up()
    if not is_on(held):
        return None
    return {
        "from": held["warm_from"],
        "to": held["warm_to"],
        "heats": bool(held["heater"]),
    }


def can_be_stirred() -> Optional[Dict[str, Any]]:
    """For how many minutes the resin is stirred before a print unless told
    otherwise, 0 if it is not; how many the settings say for when it is; and for
    how long it has stood. None where the plate cannot do it."""
    # Here, not at the top, as below: it imports this module.
    from mariner.server import plate

    if not plate.is_possible():
        return None
    minutes = config.get_stir_before_print()
    rested = standing.rested_secs()
    is_early = rested is not None and rested < 3600 * config.get_stir_after_hours()
    return {
        "minutes": 0 if is_early else minutes,
        "setting_minutes": minutes,
        "rested_secs": rested,
    }


def ask(
    filename: str,
    check_adhesion: Optional[bool],
    starts_in: Optional[float] = None,
    stir: Optional[int] = None,
) -> None:
    """Start printing *filename* once it is warm enough or, where that is
    given, in *starts_in* seconds; and once the resin was stirred for *stir*
    minutes, if that is given. Raises ``Refused``, or what
    ``printable_relative_path`` does, if that cannot be."""
    if not _asking.acquire(blocking=False):
        raise Refused("already_waiting")
    try:
        _ask(filename, check_adhesion, starts_in, stir)
    finally:
        _asking.release()


def _ask(
    filename: str,
    check_adhesion: Optional[bool],
    starts_in: Optional[float],
    stir: Optional[int],
) -> None:
    if printer_access.held_back():
        # It would not outlast the restart, and heat for nothing.
        raise UpdateUnderWay()
    printer_access.check_nothing_moves()
    if _current is not None:
        raise Refused("already_waiting")
    held = home_assistant.set_up()
    if starts_in is None and not is_on(held):
        raise Refused("wait_not_set_up")
    name = printable_relative_path(filename)
    version = _version_of(name)
    status, _ = printer_access.read_status()
    just_started = (
        printer_access.file_just_started() is not None
        or sending.path_under_way() is not None
    )
    idle = printer_access.is_confirmed_idle(status) and not just_started
    if version is None or not idle:
        raise Refused("printer_not_ready")
    history = recorder()
    if history and history.store.seen_printing_within(heating.SEEN_WITHIN_SECS):
        # One has only just ended: the heater is still taken to be on for it.
        raise Refused("printer_not_ready")
    if starts_in is not None:
        if is_on(held) and held["heater"] and not heating.can_be_seen_to():
            # Known now, rather than in the night.
            raise Refused("wait_no_heater")
        _wait(
            _Wait(
                held,
                name,
                version,
                check_adhesion,
                None,
                False,
                False,
                starts_in,
                stir,
            )
        )
        return
    try:
        said = home_assistant.read_sensor(held)
    except Problem:
        raise Refused(UNKNOWN) from None
    if _against(held, said) == TOO_HOT:
        raise Refused(TOO_HOT)
    heats = bool(held["heater"])
    was_wanted = heats and heating.is_wanted()
    if heats:
        try:
            # Again if it is on already: it could go off before the wait is over.
            heating.switch(held, True)
        except Problem as problem:
            logger.warning("No print waits: the heater failed (%s)", problem.code)
            if not was_wanted:
                _switch_off(held)
            raise Refused("wait_no_heater") from None
    try:
        _wait(
            _Wait(
                held,
                name,
                version,
                check_adhesion,
                said,
                heats,
                not was_wanted,
                None,
                stir,
            )
        )
    except SomethingMoves:
        if heats and not was_wanted:
            _switch_off(held)
        raise


def _wait(wait: _Wait) -> None:
    global _current, _ended
    # Again, now that none can begin to move: asking took a while.
    with _lock, printer_access.no_print_begins():
        printer_access.check_nothing_moves()
        _current, _ended = wait, None
        sending.forget_ended()
        _keep(wait.name)
    logger.info(
        "%r is printed %s",
        wait.name,
        "once it is warm enough" if wait.start_at is None else "later, as asked",
    )
    _woken.set()


def _keep(name: str) -> None:
    try:
        with state.keeping():
            state.write(_KEPT_AS, name.encode("utf-8", "surrogateescape"))
    except OSError as error:
        logger.warning("Could not keep that a print waits: %s", error)


def _drop() -> None:
    """The wait is over. OSError if that cannot be kept."""
    global _current
    _current = None
    if state.exists(_KEPT_AS):
        with state.keeping():
            state.remove(_KEPT_AS)


def _switch_off(held: Held) -> bool:
    """Whether the heater was asked to go off."""
    try:
        heating.switch(held, False)
        return True
    except Problem as problem:
        logger.warning("The heater was not switched off: %s", problem.code)
        return False


def _over(wait: _Wait, why: Optional[str], name: Optional[str] = None) -> None:
    """See to what is left of a wait that was dropped already.

    *name* is the file it ended with, if another took the place of its own.
    """
    global _ended
    name = name or wait.name
    left_on = False
    if why is not None and why not in _MAYBE_PRINTING:
        # Coming on just now for a print by hand, it is for none any more.
        wait.is_by_hand = False
        _warm_no_more(wait)
    if (
        wait.heats
        and why is not None
        and why not in _MAYBE_PRINTING
        and (wait.may_switch_off or why == TOO_HOT)
    ):
        left_on = not _switch_off(wait.held)
    with _lock:
        if _current is None:
            _ended = _Ended(wait.id, name, why, left_on)
    if why is None:
        logger.info("%r is being printed, after waiting", name)
        home_assistant.tell(Event.PRINT_LAUNCHED, name)
    else:
        logger.warning("%r was not printed after waiting: %s", name, why)
        home_assistant.tell(Event.PRINT_NOT_LAUNCHED, name)


def _give_up(wait: _Wait, why: str, is_stirred: bool = False) -> None:
    with _lock:
        stops = wait.stops_stirring
        if _current is not wait or (stops is not None) != is_stirred:
            # Found before the resin began to be stirred, or was done: what
            # matters is looked at again.
            return
        if stops is not None:
            stops()
        try:
            _drop()
        except OSError as error:
            logger.warning("Could not forget that a print waited: %s", error)
    _over(wait, why)


def _keep_warm(wait: _Wait, minutes: float) -> None:
    """Have a heater that is on for a print, whoever asked for it, stay so while
    the resin is stirred too, and until the print is seen after that."""
    heating.stays_on(math.ceil(minutes) + 5)
    if wait.is_given_up:
        # While that was asked.
        heating.stays_on_no_more()


def _warm_no_more(wait: _Wait) -> None:
    """Nothing is printed after *wait*: a heater that somebody else has on goes
    off when it would have, had no resin been stirred."""
    wait.is_given_up = True
    heating.stays_on_no_more()


def _begin_to_stir(wait: _Wait) -> None:
    """To be called with the lock. Raises what ``plate.begin`` does."""
    from mariner.server import plate

    minutes = wait.stir
    if minutes is not None:
        wait.stops_stirring = plate.begin(
            plate.STIR,
            minutes,
            then=lambda why, is_stopped: _stirred(wait, why, is_stopped),
        )
        now = time.monotonic()
        wait.left = max(0.0, wait.over_at - now)
        wait.over_at = now + 60 * minutes + STIR_BESIDES_SECS + wait.left
        logger.info("%r is printed once the resin is stirred", wait.name)


def _stir(wait: _Wait, minutes: int) -> None:
    """The wait is over, but for the resin to be stirred."""
    from mariner.server import plate

    try:
        _keep_warm(wait, minutes)
    except Problem as problem:
        # A look at the heater takes its time: the next one tries again.
        logger.warning("The resin is not stirred yet: %s", problem.code)
        return
    with _lock:
        if _current is not wait or wait.stops_stirring is not None:
            return
        try:
            _begin_to_stir(wait)
            return
        except plate.Refused as error:
            logger.warning("The resin is not stirred: %s", error.code)
    _give_up(wait, "not_stirred")


def _stirred(wait: _Wait, why: Optional[str], is_stopped: bool) -> None:
    """The plate is done, or stopped before that: *why*, or as somebody asked."""
    if why is None and not is_stopped:
        if not wait.warms or wait.is_by_hand:
            _launch(wait)
            return
        with _lock:
            # It is warm enough still, or it waits to be: a look says so.
            wait.stops_stirring = wait.stir = None
            # However long that took: with the time for a look or two at least.
            wait.over_at = time.monotonic() + max(wait.left, 2 * EVERY_SECS)
        _woken.set()
        return
    with _lock:
        if _current is not wait:
            return
        try:
            _drop()
        except OSError as error:
            logger.warning("Could not forget that a print waited: %s", error)
    if why is not None:
        _over(wait, why if why in _MAYBE_PRINTING else "not_stirred")
        return
    logger.info("%r is not printed: the plate was stopped", wait.name)
    _warm_no_more(wait)
    if wait.heats and wait.may_switch_off:
        _switch_off(wait.held)


def stirred_for() -> Optional[str]:
    """What is printed once the resin is stirred, while it is."""
    wait = _current
    return None if wait is None or wait.stops_stirring is None else wait.name


def _why_not(error: Exception) -> str:
    """Why a print was not started, by what starting it raised."""
    if isinstance(error, _NotAsItWas):
        return error.why
    if isinstance(error, SomethingMoves):
        # Asked for at that very moment. Nothing prints: no heater is left on.
        logger.warning("The print does not begin: %s", error)
        return "failed"
    if isinstance(error, PrintAlreadyRunning):
        return "printing"
    if isinstance(error, (ValueError, NotPrintable)):
        return "file_changed"
    if isinstance(error, (FileNotSelected, CommandNotSent, state.WriteFailed)):
        return "failed"
    logger.warning("A print may have started: %s", type(error).__name__)
    return "unsure"


def _launch(wait: _Wait) -> None:
    def still_so(status: PrintStatus) -> None:
        if not printer_access.is_confirmed_idle(status):
            raise _NotAsItWas("printer_silent")
        if _version_of(wait.name) != wait.version:
            raise _NotAsItWas("file_changed")

    why: Optional[str] = None
    is_sent = False
    with _lock:
        if _current is not wait:
            return
        try:
            # First, so that it cannot be started a second time.
            _drop()
            _, is_sent = printer_access.launch(
                wait.name,
                wait.check_adhesion,
                still_so,
                lambda why: _sent(wait, why),
                wait.id,
            )
        except Exception as error:
            why = _why_not(error)
    if not is_sent:
        _over(wait, why)


def _sent(wait: _Wait, why: Optional[str], name: Optional[str] = None) -> None:
    """The file of a wait that was dropped went to the printer first."""
    if why != sending.GIVEN_UP:
        _over(wait, why, name)
        return
    wait.is_by_hand = False
    _warm_no_more(wait)
    if wait.heats and wait.may_switch_off:
        _switch_off(wait.held)


def look() -> None:
    """See to the wait, if there is one. Takes its time."""
    wait = _current
    if wait is None:
        return
    is_stirred = wait.stops_stirring is not None
    why: Optional[str] = None
    try:
        if not is_stirred or (wait.warms and not wait.is_by_hand):
            why = _consider(wait, is_stirred)
    except Exception as error:
        # Its kind alone, as wherever the token is at hand.
        logger.warning("A print stops waiting: %s", type(error).__name__)
        why = "failed"
    if is_stirred:
        # Warm enough or not by now, it starts once that is done, no sooner.
        if why:
            _give_up(wait, why, is_stirred)
            return
        try:
            # Again: it may have come on since, or been given less time.
            _keep_warm(wait, max(0.0, wait.over_at - time.monotonic()) / 60)
        except Problem as problem:
            logger.warning("The heater may go off meanwhile: %s", problem.code)
    elif why == "" and wait.stir is not None:
        _stir(wait, wait.stir)
    elif why == "":
        _launch(wait)
    elif why is not None:
        _give_up(wait, why)


def _heat(wait: _Wait) -> Optional[str]:
    """Have the heater on for a print whose time comes near. Why to give up."""
    was_wanted = heating.is_wanted()
    with _lock:
        if _current is not wait:
            return None
        if not wait.heats:
            # From here on it may be on, whatever is answered.
            wait.heats, wait.may_switch_off = True, not was_wanted
            wait.switched_off = heating.times_switched_off()
    try:
        heating.switch(wait.held, True, wait.switched_off)
        wait.warm_at, wait.heater_missed = None, 0
    except Problem as problem:
        if problem.code == "switched_off":
            # By somebody, before it came on for certain: it stays off.
            return "heater_off"
        logger.warning("The heater is not on yet for a print: %s", problem.code)
        wait.heater_missed += 1
    with _lock:
        if _current is wait:
            return "heater_silent" if wait.heater_missed >= MISSED_AT_MOST else None
        given_up = wait.may_switch_off and not wait.is_by_hand
    if given_up:
        # Whoever did may have asked that it goes off before it came on.
        _switch_off(wait.held)
    return None


def _consider(wait: _Wait, is_stirred: bool = False) -> Optional[str]:
    """Why to give up; "" to start the print now, None to go on waiting. While
    the resin *is_stirred* for it ``plate`` sees to the printer."""
    now = time.monotonic()
    apart, wait.looked_at = now - wait.looked_at, now
    held = home_assistant.set_up()
    if (wait.warms or is_on(held)) and any(
        held[name] != wait.held[name] for name in _GOES_BY
    ):
        return "settings_changed"
    if now >= wait.over_at and not is_stirred:
        # Ready, it would have started by then, but for the temperature.
        return "too_long" if wait.warms else "printer_silent"
    if _version_of(wait.name) != wait.version:
        return "file_changed"
    idle = in_time = True
    if not is_stirred:
        status, _ = printer_access.read_status()
        if printer_access.is_printing(status) or sending.path_under_way() is not None:
            # Or another file is on its way to be, as a slicer asked.
            return "printing"
        idle = printer_access.is_confirmed_idle(status)
        wait.printer_missed = 0 if idle else wait.printer_missed + 1
        in_time = wait.start_at is None or now >= wait.start_at
        is_near = in_time or (wait.warms and wait.warm_at is None) or wait.heats
        if wait.printer_missed >= (
            MISSED_AT_MOST if is_near else _MISSED_BEFORE_ITS_TIME
        ):
            return "printer_silent"
    if not wait.warms:
        return "" if idle and in_time else None
    if wait.warm_at is not None:
        if now < wait.warm_at:
            return None
        if not idle:
            # The sensor is not looked at either: what it said does not count.
            wait.warm_since = None
            return None
        if not held["heater"]:
            wait.warm_at = None
        elif wait.heats and heating.times_switched_off() != wait.switched_off:
            # Tried once, and switched off by somebody since.
            return "heater_off"
    if wait.heats and wait.warm_at is None:
        if not heating.is_wanted():
            return "heater_off"
        try:
            heater = home_assistant.state_of(held, held["heater"])
        except Problem:
            heater = None
        # Some plugs take a moment to say that they are on.
        wait.heater_missed = 0 if heater == "on" else wait.heater_missed + 1
        if heater == "off" and wait.heater_missed > 1:
            return "heater_off"
        if wait.heater_missed >= MISSED_AT_MOST:
            return "heater_silent"
    try:
        wait.said = home_assistant.read_sensor(held)
    except Problem:
        wait.warm_since = None
        wait.sensor_missed += 1
        return UNKNOWN if wait.sensor_missed >= MISSED_AT_MOST else None
    wait.sensor_missed = 0
    wrong = _against(held, wait.said)
    if wrong == TOO_HOT:
        return TOO_HOT
    if wrong is not None:
        wait.warm_since = None
        # It is given a moment to say that it is on.
        return None if wait.warm_at is None else _heat(wait)
    if wait.warm_since is None or apart > LONGEST_GAP_SECS:
        wait.warm_since = now
    if now - wait.warm_since < 60 * held["warm_minutes"]:
        return None
    # Not on the strength of an answer that is missing.
    is_told = wait.warm_at is not None or not wait.heater_missed
    return "" if idle and in_time and is_told else None


def _stir_by_hand(
    filename: str, check_adhesion: Optional[bool], stir: int, wanted: Optional[str]
) -> bool:
    """As ``start_by_hand``, once the resin is stirred. What waited goes on
    waiting if that cannot begin."""
    global _current, _ended
    # That of the wait is looked at as such: it may be there no more.
    name = filename if wanted is not None else printable_relative_path(filename)
    version = _version_of(name)
    held = home_assistant.set_up()
    with _lock:
        waited = _current
        if waited is not None and waited.stops_stirring is not None:
            raise PlateMoves()
        if wanted is not None:
            if waited is None or waited.id != wanted:
                raise Refused("wait_over")
            if waited.version != version:
                raise Refused("wait_file_changed")
            if waited.stir is None:
                # Done since that was asked: once more, and it starts.
                raise PlateMoves()
            _begin_to_stir(waited)
            waited.is_by_hand = True
            wait = waited
        else:
            if version is None:
                raise Refused("printer_not_ready")
            wait = _Wait(
                held, name, version, check_adhesion, None, False, False, 0, stir
            )
            if waited is not None:
                # The heater is for this print.
                wait.held, wait.heats = waited.held, waited.heats
                wait.may_switch_off = waited.may_switch_off
                waited.is_by_hand = True
            wait.is_by_hand = True
            _current = wait
            try:
                _begin_to_stir(wait)
            except BaseException:
                _current = waited
                if waited is not None:
                    waited.is_by_hand = False
                raise
            _ended = None
            sending.forget_ended()
            _keep(name)
    # From here on the looks see to it that the heater stays on.
    try:
        _keep_warm(wait, stir)
    except Problem as problem:
        # Whoever asks wants it now, the heater on or not.
        logger.warning("The heater may go off meanwhile: %s", problem.code)
    _woken.set()
    return True


def start_by_hand(
    filename: str,
    check_adhesion: Optional[bool],
    wanted: Optional[str] = None,
    stir: Optional[int] = None,
    is_near: bool = True,
) -> bool:
    """Start printing *filename* now, as somebody asks, or the print that waits
    if it is the one *wanted*. Raises what ``start_print`` does.

    Once the resin was stirred for *stir* minutes, if that is given, or if it
    was for the one that waits: then only if whoever asks *is_near*, on the local
    network. Whether the resin is stirred first.

    Nothing waits any more then, nor is anything said of the last wait: the
    heater is for this print. Should it not start, the wait ends as any other.
    """
    global _ended
    if wanted is None:
        # A file that cannot be printed takes the place of none.
        printable_relative_path(filename)
    asked = _current
    if wanted is not None and asked is not None and asked.id == wanted:
        filename, stir = asked.name, asked.stir
    if stir is not None:
        if not is_near:
            from mariner.server import plate

            raise plate.Refused("stir_local_only")
        return _stir_by_hand(filename, check_adhesion, stir, wanted)
    with _lock:
        wait: Optional[_Wait] = _current
        if wait is not None and wait.stops_stirring is not None:
            raise PlateMoves()
        if wanted is not None:
            if wait is None or wait.id != wanted:
                raise Refused("wait_over")
            if _version_of(wait.name) != wait.version:
                raise Refused("wait_file_changed")
            filename, check_adhesion = wait.name, wait.check_adhesion
        failed: Optional[Exception] = None
        try:
            if wait is not None:
                wait.is_by_hand = True
                _drop()
            _ended = None

            def sent(why: Optional[str]) -> None:
                if why is not None and wait is not None:
                    _sent(wait, why, filename)

            printer_access.launch(
                filename,
                check_adhesion,
                None,
                None if wait is None else sent,
                # Another file is not the one that waited.
                wanted,
            )
        except Exception as error:
            failed = error
    if failed is not None:
        if wait is not None:
            _over(wait, _why_not(failed))
        raise failed
    return False


def cancel(wanted: object) -> None:
    """Give up the wait *wanted*, or stop saying how it ended."""
    global _ended
    if sending.cancel(wanted):
        return
    with _lock:
        wait = _current
        if wait is None or wait.id != wanted:
            if sending.cancel(wanted):
                # Its file began to be sent while this waited for the lock.
                return
            if sending.is_starting(wanted):
                raise Refused("wait_started")
            if _ended is None or _ended.id != wanted:
                raise Refused("wait_over")
            if _ended.why is None:
                raise Refused("wait_started")
            _ended = None
            return
        if wait.stops_stirring is not None:
            wait.stops_stirring()
        try:
            _drop()
        except OSError as error:
            logger.warning("Could not forget that a print waited: %s", error)
    logger.info("%r is not printed: whoever asked gave up", wait.name)
    _warm_no_more(wait)
    if wait.heats and wait.may_switch_off and not _switch_off(wait.held):
        raise Refused("wait_heater_left")


def _shown_reading(
    said: Optional[home_assistant.Reading],
) -> Optional[Dict[str, Any]]:
    return None if said is None else {"degrees": said[0], "unit": said[1]}


def _by_the_clock(at: Optional[float]) -> Optional[int]:
    """In seconds since 1970, by the clock as it is now: that of a small
    computer can be put right while a print waits."""
    return None if at is None else round(time.time() + at - time.monotonic())


def shown() -> Dict[str, Any]:
    wait, ended = _current, _ended
    waiting = ended_as = None
    if wait is not None:
        steady_in = None
        is_stirred = wait.stops_stirring is not None
        # By now it starts when the plate is done, which ``plate`` tells.
        start_at = None if is_stirred else wait.start_at
        is_late = wait.warms and start_at is not None and time.monotonic() >= start_at
        if wait.warm_since is not None and not is_stirred:
            starts_at = wait.warm_since + 60 * wait.held["warm_minutes"]
            if wait.start_at is not None:
                starts_at = max(starts_at, wait.start_at)
            if starts_at < wait.over_at:
                steady_in = max(0, int(starts_at - time.monotonic()))
        waiting = {
            "id": wait.id,
            "file": wait.name,
            "temperature": _shown_reading(wait.said),
            "from": wait.held["warm_from"],
            "to": wait.held["warm_to"],
            "ends_at": _by_the_clock(wait.over_at),
            # When it is to start, if that was given; None if once it is warm.
            # Nor any more once it is past, and only the cold holds it up.
            "starts_at": None if is_late else _by_the_clock(start_at),
            # For how many minutes the resin is stirred before, None if it is
            # not, and whether it is being so.
            "stir": wait.stir,
            "stirring": is_stirred,
            # Whether it is made warm, or waits to be, before it starts.
            "warms": wait.warms,
            # Whether the heater is still to come on for it, should it be cold.
            "will_heat": wait.warm_at is not None and bool(wait.held["heater"]),
            "heats": wait.heats,
            # How long it is still to stay warm; None while it is not, or if
            # that would be too late.
            "steady_in": steady_in,
        }
    elif ended is not None and ended.why is not None:
        ended_as = {
            "id": ended.id,
            "file": ended.file,
            "why": ended.why,
            "heater_left_on": ended.heater_left_on,
        }
    sent = sending.shown()
    if sent["ended"] is not None:
        ended_as = {**sent["ended"], "heater_left_on": False}
    said = {"waiting": waiting, "ended": ended_as}
    if sent["sending"] is not None:
        said["sending"] = sent["sending"]
    return said


waiting_api = Blueprint("waiting", __name__, url_prefix="/api/waiting")
waiting_api.register_error_handler(OSError, home_assistant.out_of_reach)

_REFUSALS = [
    {
        "code": "already_waiting",
        "title": "Already Waiting",
        "description": "Another print is already waiting to start. Give it up "
        "first, on the home page.",
    },
    {
        "code": "finish_too_soon",
        "title": "Too Soon",
        "description": "The print takes longer than that. Choose a later time, or "
        "start it now.",
    },
    {
        "code": "finish_too_late",
        "title": "Too Late",
        "description": "A print can start at most 24 hours from now. Choose an "
        "earlier time.",
    },
    {
        "code": "finish_unknown",
        "title": "Length Unknown",
        "description": "The file does not say how long its print takes, so you cannot "
        "choose when it ends.",
    },
    {
        "code": "wait_not_set_up",
        "title": "Not Set Up",
        "description": "Waiting for the right temperature is not set up. See "
        "Settings, Equipment, Home Assistant.",
    },
    {
        "code": "wait_local_only",
        "title": "Local Network Only",
        "description": "A print can be made to wait only from the local network.",
    },
    {
        "code": "printer_not_ready",
        "title": "Printer Not Ready",
        "description": "The printer does not say that it is ready, or a print has "
        "only just ended: no print can wait for it. Check that it "
        "is on and idle, and try again in a moment.",
    },
    {
        "code": "wait_no_heater",
        "title": "Heater Not On",
        "description": "The heater could not be switched on, and nothing was "
        "started. See Settings, Equipment, Home Assistant.",
    },
    {
        "code": "wait_heater_left",
        "title": "Heater Maybe On",
        "description": "The print was given up, but the heater could not be switched "
        "off. Go and check it.",
    },
    {
        "code": "wait_over",
        "title": "No Longer Waiting",
        "description": "This print is not waiting any more.",
    },
    {
        "code": "wait_started",
        "title": "Already Started",
        "description": "Too late: the print has started.",
    },
    {
        "code": "wait_file_changed",
        "title": "File Changed",
        "description": "The file is no longer the one that was to be printed. "
        "Start it again from the files.",
    },
    {
        "code": "too_cold",
        "title": "Too Cold",
        "description": "It is too cold to print.",
    },
    {
        "code": "too_hot",
        "title": "Too Hot",
        "description": "It is too hot to print.",
    },
    {
        "code": "temperature_unknown",
        "title": "Temperature Unknown",
        "description": "The sensor does not say how warm it is.",
    },
]


def refusal(code: str, **more: Any) -> Response:
    [said] = [one for one in _REFUSALS if one["code"] == code]
    status = 403 if code == "wait_local_only" else 409
    return make_response(jsonify({**said, **more}), status)


@waiting_api.route("", methods=["GET"])
def show() -> Response:
    return jsonify(shown())


@waiting_api.route("/question", methods=["GET"])
def show_question() -> Response:
    """What would be asked if a print were started now, and what one that
    starts later would wait for; null if nothing. And whether the resin can be
    stirred before, null if not."""
    is_near = provenance.is_local(request.remote_addr)
    return jsonify(
        {
            "question": question(),
            "later": later(),
            "stir": can_be_stirred() if is_near else None,
        }
    )


@waiting_api.route("/cancel", methods=["POST"])
def cancel_it() -> Response:
    asked = request.get_json(silent=True)
    try:
        cancel(asked.get("id") if isinstance(asked, dict) else None)
    except Refused as error:
        return refusal(error.code)
    return jsonify(shown())


# Set when a print begins to wait.
_woken = threading.Event()


def _say_what_was_lost() -> None:
    """A print that waited when Meepearl stopped is not started: say so."""
    global _ended
    try:
        kept = state.read(_KEPT_AS)
        if kept is None:
            return
        name = kept.decode("utf-8", "replace")
        with _lock:
            _ended = _Ended(secrets.token_hex(8), name, "restarted", False)
        home_assistant.tell(Event.PRINT_NOT_LAUNCHED, name)
        with state.keeping():
            state.remove(_KEPT_AS)
    except OSError as error:
        logger.warning("Could not look for a print that waited: %s", error)


def _look_for_ever() -> None:
    while True:
        if _current is None:
            _woken.wait()
        _woken.clear()
        try:
            look()
        except Exception as error:
            logger.warning("The wait was not seen to: %s", type(error).__name__)
        time.sleep(EVERY_SECS)


def forget() -> None:
    """As if Meepearl had just started. For tests."""
    global _current, _ended
    _current = _ended = None
    _woken.clear()


def start() -> None:
    _say_what_was_lost()
    threading.Thread(target=_look_for_ever, name="waiting", daemon=True).start()
