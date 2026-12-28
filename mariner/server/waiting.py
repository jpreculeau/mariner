"""Holding a print back until it is warm enough, and starting it then.

Only where that was asked for, of the page, and for one print at a time. The
printer then moves with nobody next to it: whenever something is not as it was
when that was asked, or is not known, the print is not started, and that is
said. It is never tried twice.

The wait is kept in memory alone: a Meepearl that starts again starts no print.
The name kept on the disk is there to say so, and for nothing else.

Locks, in this order: the one here, the heater's, ``printer_access``'s. Nothing
slow is done under the one here but starting the print, so that whoever gives
up is told whether it was in time.
"""

import logging
import os
import secrets
import threading
import time
from typing import Any, Dict, NamedTuple, Optional, Tuple

from flask import Blueprint, Response, jsonify, make_response, request

from mariner.exceptions import (
    CommandNotSent,
    FileNotSelected,
    PrintAlreadyRunning,
    UpdateUnderWay,
)
from mariner.printer import PrintStatus
from mariner.server import heating, home_assistant, printer_access, sending, state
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
        said: home_assistant.Reading,
        heats: bool,
        may_switch_off: bool,
    ) -> None:
        self.id: str = secrets.token_hex(8)
        self.held: Held = held
        self.name: str = name
        self.version: _Version = version
        self.check_adhesion = check_adhesion
        self.said = said
        self.heats: bool = heats
        self.may_switch_off: bool = may_switch_off
        # Over a little before the heater would be switched off for good.
        lasts = 60.0 * longest_minutes(held) - 45
        self.over_at: float = time.monotonic() + lasts
        self.ends_at = int(time.time() + lasts)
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


def ask(filename: str, check_adhesion: Optional[bool]) -> None:
    """Start printing *filename* once it is warm enough. Raises ``Refused``,
    or what ``printable_relative_path`` does, if that cannot be."""
    if not _asking.acquire(blocking=False):
        raise Refused("already_waiting")
    try:
        _ask(filename, check_adhesion)
    finally:
        _asking.release()


def _ask(filename: str, check_adhesion: Optional[bool]) -> None:
    global _current, _ended
    if printer_access.held_back():
        # It would not outlast the restart, and heat for nothing.
        raise UpdateUnderWay()
    if _current is not None:
        raise Refused("already_waiting")
    held = home_assistant.set_up()
    if not is_on(held):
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
    wait = _Wait(held, name, version, check_adhesion, said, heats, not was_wanted)
    with _lock:
        _current, _ended = wait, None
        sending.forget_ended()
        _keep(name)
    logger.info("%r is printed once it is warm enough", name)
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
        logger.info("%r is being printed: it is warm enough", name)
        home_assistant.tell(Event.PRINT_LAUNCHED, name)
    else:
        logger.warning("%r was not printed after waiting: %s", name, why)
        home_assistant.tell(Event.PRINT_NOT_LAUNCHED, name)


def _give_up(wait: _Wait, why: str) -> None:
    with _lock:
        if _current is not wait:
            return
        try:
            _drop()
        except OSError as error:
            logger.warning("Could not forget that a print waited: %s", error)
    _over(wait, why)


def _why_not(error: Exception) -> str:
    """Why a print was not started, by what starting it raised."""
    if isinstance(error, _NotAsItWas):
        return error.why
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
    elif wait.heats and wait.may_switch_off:
        _switch_off(wait.held)


def look() -> None:
    """See to the wait, if there is one. Takes its time."""
    wait = _current
    if wait is None:
        return
    try:
        why = _consider(wait)
    except Exception as error:
        # Its kind alone, as wherever the token is at hand.
        logger.warning("A print stops waiting: %s", type(error).__name__)
        why = "failed"
    if why == "":
        _launch(wait)
    elif why is not None:
        _give_up(wait, why)


def _consider(wait: _Wait) -> Optional[str]:
    """Why to give up; "" to start the print now, None to go on waiting."""
    now = time.monotonic()
    apart, wait.looked_at = now - wait.looked_at, now
    held = home_assistant.set_up()
    if any(held[name] != wait.held[name] for name in _GOES_BY):
        return "settings_changed"
    if now >= wait.over_at:
        return "too_long"
    if _version_of(wait.name) != wait.version:
        return "file_changed"
    status, _ = printer_access.read_status()
    if printer_access.is_printing(status) or sending.path_under_way() is not None:
        # Or another file is on its way to be, as a slicer asked.
        return "printing"
    idle = printer_access.is_confirmed_idle(status)
    wait.printer_missed = 0 if idle else wait.printer_missed + 1
    if wait.printer_missed >= MISSED_AT_MOST:
        return "printer_silent"
    if wait.heats:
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
        return None
    if wait.warm_since is None or apart > LONGEST_GAP_SECS:
        wait.warm_since = now
    if now - wait.warm_since < 60 * held["warm_minutes"]:
        return None
    # Not on the strength of an answer that is missing.
    return "" if idle and not wait.heater_missed else None


def start_by_hand(
    filename: str, check_adhesion: Optional[bool], wanted: Optional[str] = None
) -> None:
    """Start printing *filename* now, as somebody asks, or the print that waits
    if it is the one *wanted*. Raises what ``start_print`` does.

    Nothing waits any more then, nor is anything said of the last wait: the
    heater is for this print. Should it not start, the wait ends as any other.
    """
    global _ended
    if wanted is None:
        # A file that cannot be printed takes the place of none.
        printable_relative_path(filename)
    with _lock:
        wait: Optional[_Wait] = _current
        if wanted is not None:
            if wait is None or wait.id != wanted:
                raise Refused("wait_over")
            if _version_of(wait.name) != wait.version:
                raise Refused("wait_file_changed")
            filename, check_adhesion = wait.name, wait.check_adhesion
        failed: Optional[Exception] = None
        try:
            if wait is not None:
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
        try:
            _drop()
        except OSError as error:
            logger.warning("Could not forget that a print waited: %s", error)
    logger.info("%r is not printed: whoever asked gave up", wait.name)
    if wait.heats and wait.may_switch_off and not _switch_off(wait.held):
        raise Refused("wait_heater_left")


def _shown_reading(
    said: Optional[home_assistant.Reading],
) -> Optional[Dict[str, Any]]:
    return None if said is None else {"degrees": said[0], "unit": said[1]}


def shown() -> Dict[str, Any]:
    wait, ended = _current, _ended
    waiting = ended_as = None
    if wait is not None:
        steady_in = None
        if wait.warm_since is not None:
            starts_at = wait.warm_since + 60 * wait.held["warm_minutes"]
            if starts_at < wait.over_at:
                steady_in = max(0, int(starts_at - time.monotonic()))
        waiting = {
            "id": wait.id,
            "file": wait.name,
            "temperature": _shown_reading(wait.said),
            "from": wait.held["warm_from"],
            "to": wait.held["warm_to"],
            "ends_at": wait.ends_at,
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
        "description": "Another print is waiting for the right temperature "
        "already. Give it up first, on the home page.",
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
        "description": "A print can be made to wait from the local network alone.",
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
        "description": "The print is given up, but the heater could not be "
        "switched off. Go and see it.",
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
    """What would be asked if a print were started now; null if nothing."""
    return jsonify({"question": question()})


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
