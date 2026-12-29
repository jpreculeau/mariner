"""The plate going up and down: to stir the resin, or to have it drip off.

Only ever because somebody asked for it on the page, from the local network,
for a few minutes, and only on a printer reached by its cable. Resin that
stood for hours is stirred by a plate that goes up and down in it, with nothing
on it: whoever asks has looked. After a print, small and quick shakes high
above the vat have the resin drip off the plate and what hangs from it sooner.

A move is sent only once the printer says that the last one brought the plate
where it was to go. If it does not, or says nothing, or prints, nothing more is
sent and that is said.

While the plate moves no print begins from here. Nothing is kept on the disk: a
Meepearl that stops leaves the plate where its last move ends.
"""

import logging
import secrets
import threading
import time
from typing import Any, Callable, Dict, List, NamedTuple, Optional

from flask import Blueprint, Response, abort, jsonify, make_response, request

from mariner import config
from mariner.exceptions import UnexpectedPrinterResponse
from mariner.server import links, printer_access, sending, waiting

logger: logging.Logger = logging.getLogger(__name__)

STIR, DRIP = "stir", "drip"
LONGEST_MINUTES = 15

# In millimetres from the film. Never down to it: a plate that comes near
# presses on it, and pulls at it when it goes. Not out of the resin of a vat
# that is filled as it should, which would bring air into it.
_LOW, _HIGH = 3.0, 15.0
# In millimetres a minute, as the printers' own files have it.
_STIR_SPEED = 300
_SHAKE_SPEED = 600
_SHAKE_MM = 2.0
# Lower than this, what hangs from the plate may still be in the vat.
_DRIP_FROM = 40.0

_NEAR_MM = 0.4
# A plate that stands is seen there twice, that long apart.
_STANDS_MM = 0.05
_STANDS_SECS: float = 1.0
_LOOK_EVERY_SECS: float = 0.4
_SHAKE_LOOK_SECS: float = 0.05
# More than a move takes, and than finding the bottom does from the very top.
_LATE_SECS: float = 8.0
_HOME_SECS: float = 120.0


class _Moves:
    def __init__(self, what: str, minutes: int) -> None:
        self.id: str = secrets.token_hex(8)
        self.what: str = what
        self.minutes: int = minutes
        self.over_at: float = 0.0
        self.count_from_now()
        # What comes before the minutes that were asked takes its own time.
        self.is_counted: bool = what != STIR
        self.stopped = threading.Event()

    def count_from_now(self) -> None:
        self.over_at = time.monotonic() + 60 * self.minutes
        self.is_counted = True

    def goes_on(self) -> bool:
        return not self.stopped.is_set() and time.monotonic() < self.over_at


class _Ended(NamedTuple):
    id: str
    what: str
    # None once it went on for as long as asked, or was stopped.
    why: Optional[str]


class _GiveUp(Exception):
    def __init__(self, why: str) -> None:
        super().__init__(why)
        self.why = why


class Refused(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


_lock = threading.Lock()
_current: Optional[_Moves] = None
_ended: Optional[_Ended] = None


def is_possible() -> bool:
    return bool(config.get_printer_link()[0] == links.SERIAL)


def _look(printer: Any) -> Optional[float]:
    """Where the plate is, None if the printer does not say. Raises
    ``_GiveUp`` if it prints."""
    status = printer.get_print_status()
    if printer_access.is_printing(status):
        # From its own screen: from here none can begin.
        raise _GiveUp("printing")
    return status.z_pos_mm if printer_access.is_confirmed_idle(status) else None


def _height(printer: Any) -> float:
    height = _look(printer)
    if height is None:
        raise _GiveUp("printer_silent")
    return height


def _once_at(
    height: float,
    within: float,
    every: float,
    then: Callable[[Any], object] = lambda printer: None,
    is_believed: Callable[[Any], bool] = lambda printer: True,
) -> None:
    """Do *then* as soon as the plate is seen there, in the same conversation:
    nothing else is said to the printer between the look and the move. Nothing
    more is sent to one that is not believed."""
    late_at = time.monotonic() + within
    while True:
        with printer_access.printer_session() as printer:
            now = _look(printer)
            if not is_believed(printer):
                raise _GiveUp("printer_silent")
            if now is not None and abs(now - height) <= _NEAR_MM:
                then(printer)
                return
        if time.monotonic() > late_at:
            raise _GiveUp("printer_silent" if now is None else "not_followed")
        # Not cut short by a stop: it is there in a moment, and known to be.
        time.sleep(every)


def _go(
    at: float,
    height: float,
    speed: int,
    within: float,
    every: float,
    moves: Optional[_Moves] = None,
) -> bool:
    """From *at*, where it is seen first, to *height*: where *moves* is given,
    only if they still go on by then. Whether it goes."""
    goes: List[bool] = []

    def move(printer: Any) -> None:
        goes.append(moves is None or moves.goes_on())
        if goes[0]:
            printer.move_plate(height, speed)

    _once_at(at, within, every, move)
    return goes[0]


def _stir(moves: _Moves) -> None:
    # Nothing begins on a printer that does not say where its plate is. One
    # that says 0 may only have been switched on: then it has to answer.
    with printer_access.printer_session() as printer:
        before = _height(printer)
        if not moves.goes_on():
            return
        is_taken: bool = printer.find_bottom()
        unanswered: int = printer.unanswered
    if abs(before) <= _NEAR_MM and not is_taken:
        raise _GiveUp("refused")

    # Switched off and on again on its way down, it says 0 as well. One that
    # had answered is not silent for another reason, whoever asked; of one that
    # had not, a stop has to be enough for nothing more to move.
    def is_believed(printer: Any) -> bool:
        never_silent = printer.unanswered == unanswered
        return never_silent or not (is_taken or moves.stopped.is_set())

    _once_at(
        0.0,
        _HOME_SECS,
        _LOOK_EVERY_SECS,
        lambda printer: printer.move_plate(_HIGH, _STIR_SPEED),
        is_believed,
    )
    # It may have said 0 and "ok" with all of the way down still to go.
    _once_at(_HIGH, _HOME_SECS, _LOOK_EVERY_SECS)
    moves.count_from_now()
    within = 60 * _HIGH / _STIR_SPEED + _LATE_SECS
    # What goes down comes up again; it is high that it stops.
    while _go(_HIGH, _LOW, _STIR_SPEED, within, _LOOK_EVERY_SECS, moves):
        _go(_LOW, _HIGH, _STIR_SPEED, within, _LOOK_EVERY_SECS)


def _drip(moves: _Moves) -> None:
    # The bottom is not looked for: that would crush what hangs there.
    with printer_access.printer_session() as printer:
        top = _height(printer)
    if top < _DRIP_FROM:
        raise _GiveUp("too_low")
    # From where it stands, and not from where it goes by.
    time.sleep(_STANDS_SECS)
    with printer_access.printer_session() as printer:
        if abs(_height(printer) - top) > _STANDS_MM:
            raise _GiveUp("moves_already")
    low = top - _SHAKE_MM
    while _go(top, low, _SHAKE_SPEED, _LATE_SECS, _SHAKE_LOOK_SECS, moves):
        _go(low, top, _SHAKE_SPEED, _LATE_SECS, _SHAKE_LOOK_SECS)


def _run(moves: _Moves) -> None:
    global _current, _ended
    why: Optional[str] = None
    try:
        (_stir if moves.what == STIR else _drip)(moves)
    except _GiveUp as error:
        why = error.why
    except UnexpectedPrinterResponse as error:
        logger.warning("The printer did not take a move of the plate: %s", error)
        why = "refused"
    except Exception as error:
        logger.warning("The plate stops: %s", type(error).__name__)
        why = "failed"
    finally:
        with _lock:
            _current, _ended = None, _Ended(moves.id, moves.what, why)
            printer_access.plate_moves(None)
    logger.info("The plate moves no more: %s", why or "over")


def why_not_now() -> Optional[str]:
    """What keeps something else than a print from moving at the printer. To be
    asked while no print can begin."""
    if waiting.shown()["waiting"] is not None:
        return "already_waiting"
    if printer_access.held_back():
        return "plate_not_ready"
    status, _ = printer_access.read_status()
    if (
        not printer_access.is_confirmed_idle(status)
        or printer_access.file_just_started() is not None
        or sending.path_under_way() is not None
    ):
        return "plate_not_ready"
    return None


def begin(what: str, minutes: int) -> None:
    global _current, _ended
    if not is_possible():
        raise Refused("plate_by_cable_only")
    with _lock:
        if _current is not None:
            raise Refused("plate_moving")
        # No print begins between this look and the first move.
        with printer_access.no_print_begins():
            if printer_access.robot_is_working():
                raise Refused("robot_at_work")
            if (why := why_not_now()) is not None:
                raise Refused(why)
            moves = _Moves(what, minutes)
            printer_access.plate_moves(moves.stopped.set)
        _current, _ended = moves, None
        try:
            threading.Thread(
                target=_run, args=(moves,), name="plate", daemon=True
            ).start()
        except BaseException:
            _current = None
            printer_access.plate_moves(None)
            raise
    logger.info("The plate moves for %d minutes: %s", minutes, what)


def shown() -> Dict[str, Any]:
    moves, ended = _current, _ended
    return {
        "possible": is_possible(),
        "moving": (
            None
            if moves is None
            else {
                "id": moves.id,
                "what": moves.what,
                # Not known while the bottom is looked for.
                "ends_at": (
                    round(time.time() + moves.over_at - time.monotonic())
                    if moves.is_counted
                    else None
                ),
                "stops": moves.stopped.is_set(),
            }
        ),
        "ended": None if ended is None or ended.why is None else ended._asdict(),
    }


def forget() -> None:
    """As if Meepearl had just started. For tests."""
    global _current, _ended
    _current = _ended = None
    printer_access.plate_moves(None)


plate_api = Blueprint("plate", __name__, url_prefix="/api/plate")

_REFUSALS = [
    {
        "code": "plate_by_cable_only",
        "title": "By Cable Only",
        "description": "The plate can be moved from here on a printer reached by "
        "its cable alone.",
    },
    {
        "code": "plate_moving",
        "title": "Plate Moving",
        "description": "The plate is moving already. Wait until it is over, or "
        "stop it.",
    },
    {
        "code": "plate_not_empty",
        "title": "Plate Not Empty",
        "description": "The resin is stirred with nothing on the plate. Take the "
        "last print off first, and say so.",
    },
    {
        "code": "plate_not_ready",
        "title": "Plate Not Moved",
        "description": "The printer does not say that it is at rest: the plate "
        "was not moved. Check that it is on and idle, and try again in a moment.",
    },
    {
        "code": "robot_at_work",
        "title": "Robot at Work",
        "description": "A robot is at work at the printer. Wait until it is done, "
        "or go and see it, then say so on the home page.",
    },
    {
        "code": "plate_over",
        "title": "Plate Still",
        "description": "The plate is not moving any more.",
    },
]


def refusal(code: str) -> Response:
    for said in _REFUSALS:
        if said["code"] == code:
            return make_response(jsonify(said), 409)
    return waiting.refusal(code)


@plate_api.route("", methods=["GET"])
def show() -> Response:
    return jsonify(shown())


@plate_api.route("", methods=["POST"])
def move() -> Response:
    asked = request.get_json(silent=True)
    if (
        not isinstance(asked, dict)
        or set(asked) != {"what", "minutes", "plate_empty"}
        or asked["what"] not in (STIR, DRIP)
        or type(asked["minutes"]) is not int
        or not 1 <= asked["minutes"] <= LONGEST_MINUTES
        or type(asked["plate_empty"]) is not bool
    ):
        abort(400)
    if asked["what"] == STIR and not asked["plate_empty"]:
        return refusal("plate_not_empty")
    try:
        begin(asked["what"], asked["minutes"])
    except Refused as error:
        return refusal(error.code)
    return jsonify(shown())


@plate_api.route("/stop", methods=["POST"])
def stop() -> Response:
    """Stop the moves of that id, or say no more how they ended."""
    global _ended
    asked = request.get_json(silent=True)
    wanted = asked.get("id") if isinstance(asked, dict) else None
    with _lock:
        if _current is not None and _current.id == wanted:
            _current.stopped.set()
        elif _ended is not None and _ended.id == wanted:
            _ended = None
        else:
            return refusal("plate_over")
    return jsonify(shown())
