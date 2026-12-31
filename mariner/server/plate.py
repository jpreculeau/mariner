"""The plate going up and down: to stir the resin, or to have it drip off.

Only ever because somebody asked for it on the page, from the local network,
for a few minutes, and only on a printer reached by its cable. Resin that
stood for hours is stirred by a plate that goes up and down in it, with nothing
on it: whoever asks has looked. Low in the vat, where pigments settle, it
vibrates as well, then goes on down until it nearly touches the film, which
drives what has settled there to the sides. Between a plate and a film that come
close, resin has less and less room to leave by, and pushes on both: by
calculation as the speed, and as the inverse of the cube of what is left between
them. So it goes the slower the nearer it is, both ways, as it would pull at the
film on its way up. After a print it vibrates high above the vat, for the resin to
drip off it, and off what hangs from it, sooner.

Where a heater is set up it can be on meanwhile, if that is asked for too: warm
resin runs better.

Resin is thick: a drop of it does not swing on its own, and there is no one
frequency that makes it fall. Calculated for usual resins, 5 to 15 vibrations a
second do most, fewer the thicker it is; quicker than that it does not follow.
That is little at the speed of a plate, and next to nothing for what stays
between supports and in small details: time does more, then warmth. Nothing here
measures it, nor what the arm of the plate does. So it goes from wide and slow
to small and quick and back, and passes by all of these. At that speed resin is
not thrown: it would take some ten times as much.

A move is sent only once the printer says that the last one brought the plate
where it was to go; vibrations, by half a second of them. If it does not, or says
nothing, or prints, nothing more is sent and that is said.

While the plate moves no print begins from here. Nothing is kept on the disk but
when the resin was last stirred to the end: a Meepearl that stops leaves the plate
where its last move ends.
"""

import logging
import secrets
import threading
import time
from itertools import cycle
from typing import Any, Callable, Dict, List, NamedTuple, Optional

from flask import Blueprint, Response, abort, jsonify, make_response, request

from mariner import config
from mariner.exceptions import UnexpectedPrinterResponse
from mariner.server import (
    heating,
    home_assistant,
    links,
    printer_access,
    sending,
    standing,
    waiting,
)

logger: logging.Logger = logging.getLogger(__name__)

STIR, DRIP = "stir", "drip"
LONGEST_MINUTES: int = config.LONGEST_STIR_MINUTES

# In millimetres from the film. Not out of the resin of a vat that is filled as
# it should, which would bring air into it.
_LOW, _HIGH = 3.0, 15.0
# In millimetres a minute, as the printers' own files have it.
# Many go no quicker, whatever they are told.
_SPEED = 300
# From low in the vat to the film, or nearly: one step at a time, each at the
# speed that its lowest point allows.
_NEARER = (2.0, 1.4, 1.0, 0.7, 0.5)
_FILM = 0.0
# At 0.5 mm, in millimetres a minute: about 5 kg on a plate of 192 x 120 mm, in
# usual resins. On the film itself it goes no quicker.
_SLOWEST = 6
# For what was pushed aside to be on its way before the plate comes up.
_STAYS_NEAR_SECS: float = 2.0
# So many times down to the film, where that is asked for: it is spared then.
_TOUCHES = 3
# How far it is told to go at the slowest speed, to see that it is as slow as
# told: a printer that is not would crush the resin. That takes 4 seconds. When
# it is first asked where it is: a printer three times too quick is there by then,
# and one that says nothing until it is there does so before it is given up. For
# how long it is to be seen on its way, at least; and how many times it is tried:
# an answer that is lost says nothing.
_TRIED_MM = 0.4
_ASKED_AFTER_SECS: float = 1.5
_TAKES_SECS: float = 1.0
_TRIES = 2
# Nobody else can ask the printer anything meanwhile: not for longer than that.
_TRIED_SECS: float = 15
_SHAKE_MM = 2.0
# The smaller the vibration, the quicker: at this speed, from 5 a second to 15.
# Small enough, low in the vat, not to pull at the film.
_VIBRATIONS_MM = (0.5, 0.4, 0.3, 0.25, 0.2, 0.17)
_SWEEP: List[float] = [*_VIBRATIONS_MM, *_VIBRATIONS_MM[-2:0:-1]]
# Between two looks at the printer.
_VIBRATES_SECS = 0.5
# So many of these each time that it is low in the vat.
_VIBRATES_LOW = 4
# After each sweep, for new drops to gather, and to spare what holds the plate.
_RESTS_SECS: float = 20.0
# Lower than this, what hangs from the plate may still be in the vat.
_DRIP_FROM = 40.0

_NEAR_MM = 0.4
# Where the steps are small.
_CLOSE_MM = 0.1
# A plate that stands is seen there twice, that long apart; or so many times in
# a row, as one that vibrates may be seen at the same height twice by chance.
_STANDS_MM = 0.05
_STANDS_LOOKS = 4
_STANDS_SECS: float = 1.0
_LOOK_EVERY_SECS: float = 0.4
_SHAKE_LOOK_SECS: float = 0.05
# More than a move takes, and than finding the bottom does from the very top.
_LATE_SECS: float = 8.0
_HOME_SECS: float = 120.0
# To go from low to high in the vat: some printers go much slower than told.
_STIR_SECS: float = 60.0


Then = Callable[[Optional[str], bool], None]


class _Moves:
    def __init__(
        self,
        what: str,
        minutes: int,
        heats: bool,
        touches: bool,
        then: Optional[Then],
    ) -> None:
        self.id: str = secrets.token_hex(8)
        self.what: str = what
        self.minutes: int = minutes
        self.heats: bool = heats
        # How many times it is still to go down to the film.
        self.touches: int = _TOUCHES if touches else 0
        # Told once it is over why it was before time, if it was, and whether
        # somebody stopped it.
        self.then: Optional[Then] = then
        # Whether the heater came on, once that is known.
        self.is_heated: Optional[bool] = None
        self.over_at: float = 0.0
        self.count_from_now()
        # What comes before the minutes that were asked takes its own time.
        self.is_counted: bool = what != STIR
        self.stopped = threading.Event()
        # How many times a second it vibrates; None if it does not, or if that
        # is not known.
        self.per_second: Optional[float] = None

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
    near: float = _NEAR_MM,
) -> None:
    """Do *then* as soon as the plate is seen to stand there, in the same
    conversation: nothing else is said to the printer between the look and the
    move. Nothing more is sent to one that is not believed.

    It stands once some looks in a row agree. Some boards say yes to moves long
    before they are made, and make them slower than told: vibrating, it goes by
    there again and again. Between looks others have their turn to ask something."""
    late_at = time.monotonic() + within
    seen: List[float] = []
    while True:
        with printer_access.printer_session() as printer:
            now = _look(printer)
            if not is_believed(printer):
                raise _GiveUp("printer_silent")
            is_near = now is not None and abs(now - height) <= near
            if now is None or not is_near:
                seen.clear()
            elif seen and abs(now - seen[0]) > _STANDS_MM:
                seen.clear()
            else:
                seen.append(now)
            if len(seen) >= _STANDS_LOOKS:
                then(printer)
                return
        # Late or not, one that seems to stand is looked at to the end.
        if not seen and time.monotonic() > late_at:
            raise _GiveUp("printer_silent" if now is None else "not_followed")
        # Not cut short by a stop: it is there in a moment, and known to be.
        time.sleep(_SHAKE_LOOK_SECS if is_near else every)


def _go(
    at: float,
    height: float,
    speed: int,
    within: float,
    every: float,
    moves: Optional[_Moves] = None,
    near: float = _NEAR_MM,
) -> bool:
    """From *at*, where it is seen first, to *height*: where *moves* is given,
    only if they still go on by then. Whether it goes."""
    goes: List[bool] = []

    def move(printer: Any) -> None:
        goes.append(moves is None or moves.goes_on())
        if goes[0]:
            printer.move_plate(height, speed)

    _once_at(at, within, every, move, near=near)
    return goes[0]


def _vibrate(moves: _Moves, at: float, width: float, within: float) -> bool:
    """For a moment, from *at*, where it is seen first, to *width* above it, or
    below if that is negative. Whether *moves* still went on by then."""
    goes: List[bool] = []
    times: int = max(1, round(_VIBRATES_SECS * _SPEED / 60 / (2 * abs(width))))

    def vibrate(printer: Any) -> None:
        goes.append(moves.goes_on())
        if goes[0]:
            moves.per_second = printer.vibrate_plate(
                at, at + width, _SPEED, times, _VIBRATES_SECS
            )

    _once_at(at, within, _SHAKE_LOOK_SECS, vibrate)
    if goes[0] and moves.per_second is None:
        # Not a word: it comes back once it is seen there.
        _go(at + width, at, _SPEED, _LATE_SECS, _SHAKE_LOOK_SECS)
    return goes[0]


def _slow(height: float) -> int:
    """How quickly it may go that near the film, in millimetres a minute."""
    return max(_SLOWEST, min(_SPEED, round(_SLOWEST * (height / _NEARER[-1]) ** 3)))


def _takes_its_time() -> bool:
    """Whether the plate, just told to go a little lower, is slow to: seen still
    on its way after a while; or, by a printer that says nothing until it is
    there, waited for. One seen too late to tell, or not at all, is not."""
    seen_at: Optional[float] = None
    late_at = time.monotonic() + _TRIED_SECS
    while True:
        with printer_access.printer_session() as printer:
            unanswered: int = printer.unanswered
            asked_at = time.monotonic()
            now = _look(printer)
            waited = time.monotonic() - asked_at
            is_answered = now is not None and printer.unanswered == unanswered
        if now is not None and now <= _LOW - _TRIED_MM + _CLOSE_MM:
            return is_answered and waited >= _TAKES_SECS
        if is_answered:
            if seen_at is None:
                seen_at = asked_at
            elif asked_at - seen_at >= _TAKES_SECS:
                return True
        if time.monotonic() > late_at:
            return False
        time.sleep(_SHAKE_LOOK_SECS)


def _rises(at: float, heights: List[float], within: float) -> None:
    """From *at* up to each of *heights*, whatever is asked meanwhile: the slower
    the nearer it is to the film, as it would pull at it."""
    for height in heights:
        _go(at, height, _slow(at), within, _SHAKE_LOOK_SECS, near=_CLOSE_MM)
        at = height


def _is_slow_when_told() -> bool:
    """Whether the printer goes as slowly as it is told, seen from low in the
    vat, where it does no harm if not. It is a little lower then."""
    low: float = _LOW
    lower: float = _LOW - _TRIED_MM
    asked_at: List[float] = []

    def move(printer: Any) -> None:
        asked_at.append(time.monotonic() + _ASKED_AFTER_SECS)
        printer.move_plate(lower, _SLOWEST)

    for tries_left in reversed(range(_TRIES)):
        _once_at(low, _STIR_SECS, _LOOK_EVERY_SECS, near=_CLOSE_MM)
        # Nobody else asks the printer something until that is told: one that
        # says nothing until it is there would have waited for them.
        with printer_access.printer_session():
            _once_at(low, _LATE_SECS, _LOOK_EVERY_SECS, move, near=_CLOSE_MM)
            time.sleep(max(0.0, asked_at[-1] - time.monotonic()))
            is_slow = _takes_its_time()
        _once_at(lower, _STIR_SECS, _SHAKE_LOOK_SECS, near=_CLOSE_MM)
        if is_slow:
            return True
        if tries_left:
            _go(lower, low, _SPEED, _STIR_SECS, _SHAKE_LOOK_SECS, near=_CLOSE_MM)
    return False


def _down_to() -> float:
    """How near the film it goes to stir the resin. No nearer than where it
    vibrates if it was to stop before where the slowest speed is tried."""
    height: float = config.get_stir_down_to_mm()
    return height if height <= _LOW - _TRIED_MM else _LOW


def _nears(moves: _Moves, at: float) -> None:
    """From *at*, on down until it nearly touches the film, or does if that was
    asked for, and back to low in the vat."""
    down_to = _down_to()
    goes_through = [height for height in _NEARER if height > down_to] + [down_to]
    if moves.touches > 0:
        moves.touches -= 1
        goes_through = [*_NEARER, _FILM]
    is_at: float = at
    been: List[float] = [_LOW]
    for height in goes_through:
        if height >= is_at:
            continue
        if not _go(
            is_at,
            height,
            _slow(height),
            _STIR_SECS,
            _SHAKE_LOOK_SECS,
            moves,
            near=_CLOSE_MM,
        ):
            break
        is_at = height
        been.append(height)
    else:
        _once_at(is_at, _STIR_SECS, _SHAKE_LOOK_SECS, near=_CLOSE_MM)
        moves.stopped.wait(_STAYS_NEAR_SECS)
    _rises(is_at, [height for height in reversed(been) if height > is_at], _STIR_SECS)


def _stir(moves: _Moves) -> None:
    # Nothing begins on a printer that does not say where its plate is. One
    # that says 0 may only have been switched on: then it has to answer.
    with printer_access.printer_session() as printer:
        before = _height(printer)
        if moves.stopped.is_set():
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

    first, *others = [*reversed(_NEARER), _LOW, _HIGH]
    _once_at(
        _FILM,
        _HOME_SECS,
        _LOOK_EVERY_SECS,
        lambda printer: printer.move_plate(first, _slow(_FILM)),
        is_believed,
    )
    # It may have said 0 and "ok" with all of the way down still to go.
    _rises(first, others, _HOME_SECS)
    _once_at(_HIGH, _HOME_SECS, _LOOK_EVERY_SECS)
    moves.count_from_now()
    # What goes down comes up again; it is high that it stops.
    widths = cycle(_SWEEP)
    goes_nearer = moves.touches > 0 or _down_to() < _LOW
    is_tried = False
    while _go(_HIGH, _LOW, _SPEED, _STIR_SECS, _LOOK_EVERY_SECS, moves):
        for _ in range(_VIBRATES_LOW):
            if not _vibrate(moves, _LOW, next(widths), _STIR_SECS):
                break
        moves.per_second = None
        at = _LOW
        if goes_nearer and moves.goes_on():
            if not is_tried:
                is_tried, is_slow = True, _is_slow_when_told()
                at = _LOW - _TRIED_MM
                if not is_slow:
                    _go(at, _HIGH, _SPEED, _STIR_SECS, _LOOK_EVERY_SECS)
                    raise _GiveUp("too_quick")
            _nears(moves, at)
            at = _LOW
        _go(at, _HIGH, _SPEED, _STIR_SECS, _LOOK_EVERY_SECS)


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
    while _go(top, low, _SPEED, _LATE_SECS, _SHAKE_LOOK_SECS, moves):
        # Seen low once each time: smaller, whether it follows does not show.
        _go(low, top, _SPEED, _LATE_SECS, _SHAKE_LOOK_SECS)
        for width in _SWEEP:
            if not _vibrate(moves, top, -width, _LATE_SECS):
                break
        moves.per_second = None
        moves.stopped.wait(min(_RESTS_SECS, max(0.0, moves.over_at - time.monotonic())))


def _run(moves: _Moves) -> None:
    global _current, _ended
    why: Optional[str] = None
    try:
        if moves.heats:
            is_on = heating.drips(moves.minutes, moves.stopped.is_set)
            if not moves.stopped.is_set():
                moves.is_heated = is_on
            # Home Assistant may have taken its time to answer.
            moves.count_from_now()
        (_stir if moves.what == STIR else _drip)(moves)
        if moves.what == STIR and not moves.stopped.is_set():
            # While the plate is still held: the card may be slow, and nothing
            # else is to begin before the print that waits for it.
            standing.was_stirred()
    except _GiveUp as error:
        why = error.why
    except UnexpectedPrinterResponse as error:
        logger.warning("The printer did not take a move of the plate: %s", error)
        why = "refused"
    except Exception as error:
        logger.warning("The plate stops: %s", type(error).__name__)
        why = "failed"
    finally:
        if moves.heats:
            # Before another can be asked for, which would have it on again.
            heating.drips_no_more()
        with _lock:
            _current, _ended = None, _Ended(moves.id, moves.what, why)
            printer_access.plate_moves(None)
    logger.info("The plate moves no more: %s", why or "over")
    if moves.then is not None:
        moves.then(why, moves.stopped.is_set())


def why_not_now(for_a_print: bool = False) -> Optional[str]:
    """What keeps something else than a print from moving at the printer, but
    for the print that waits if it is *for_a_print*, that one. To be asked while
    no print can begin."""
    if not for_a_print and waiting.shown()["waiting"] is not None:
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


def begin(
    what: str,
    minutes: int,
    heats: bool = False,
    touches: bool = False,
    then: Optional[Then] = None,
) -> Callable[[], None]:
    """What stops it. *then* is told how it ended, if it begins: it is for the
    print that waits."""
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
            if (why := why_not_now(then is not None)) is not None:
                raise Refused(why)
            moves = _Moves(what, minutes, heats, touches, then)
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
    return moves.stopped.set


def _can_heat() -> bool:
    held = home_assistant.set_up()
    return bool(held["enabled"] and held["heater"]) and heating.can_be_seen_to()


def can_touch() -> bool:
    """Whether the plate can be asked to go down to the film: not where it is
    kept higher up, for a plate or a resin that its speeds do not suit."""
    return bool(config.get_stir_down_to_mm() <= config.LOWEST_STIR_MM)


def shown() -> Dict[str, Any]:
    moves, ended = _current, _ended
    # Once: it may be known no more a moment later.
    rate = None if moves is None else moves.per_second
    heated = None if moves is None else moves.is_heated
    if heated and not heating.is_wanted():
        # Somebody switched it off since.
        heated = None
    return {
        "possible": is_possible(),
        "can_heat": _can_heat(),
        "stirs_down_to": _down_to(),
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
                "heated": heated,
                "per_second": rate and round(rate, 1),
                # What is printed once it is over, if anything.
                "then": waiting.stirred_for(),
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
        "description": "The plate can be moved from here only on a printer reached by "
        "its cable.",
    },
    {
        "code": "plate_moving",
        "title": "Plate Moving",
        "description": "The plate is already moving. Wait until it has finished, or "
        "stop it.",
    },
    {
        "code": "plate_not_empty",
        "title": "Plate Not Empty",
        "description": "The resin can be stirred only with nothing on the plate. Take "
        "the last print off first, and say so.",
    },
    {
        "code": "vat_not_checked",
        "title": "Vat Not Checked",
        "description": "Something hard in the vat can go through the film and "
        "break the screen when the plate goes down to it. Filter the resin, go "
        "over the film with a plastic scraper, and say so.",
    },
    {
        "code": "film_out_of_reach",
        "title": "Kept Above the Film",
        "description": "The plate is kept higher up than usual when it stirs the "
        "resin: it cannot be asked to go down to the film.",
    },
    {
        "code": "stir_local_only",
        "title": "Local Network Only",
        "description": "The resin can be stirred before a print only if that print is "
        "started from the local network. Nothing was started.",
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
            status = 403 if code == "stir_local_only" else 409
            return make_response(jsonify(said), status)
    return waiting.refusal(code)


@plate_api.route("", methods=["GET"])
def show() -> Response:
    return jsonify(shown())


@plate_api.route("", methods=["POST"])
def move() -> Response:
    asked = request.get_json(silent=True)
    if isinstance(asked, dict):
        # Not said by a page that was open before Meepearl was updated.
        asked = {"touch_film": False, "vat_checked": False, **asked}
    if (
        not isinstance(asked, dict)
        or set(asked)
        != {"what", "minutes", "plate_empty", "heat", "touch_film", "vat_checked"}
        or asked["what"] not in (STIR, DRIP)
        or type(asked["minutes"]) is not int
        or not 1 <= asked["minutes"] <= LONGEST_MINUTES
        or type(asked["plate_empty"]) is not bool
        or type(asked["heat"]) is not bool
        # Resin is stirred before a print, which has its own wait for it.
        or (asked["heat"] and asked["what"] != DRIP)
        or type(asked["touch_film"]) is not bool
        or type(asked["vat_checked"]) is not bool
        or (asked["touch_film"] and asked["what"] != STIR)
    ):
        abort(400)
    if asked["what"] == STIR and not asked["plate_empty"]:
        return refusal("plate_not_empty")
    if asked["touch_film"] and not can_touch():
        return refusal("film_out_of_reach")
    if asked["touch_film"] and not asked["vat_checked"]:
        return refusal("vat_not_checked")
    try:
        begin(asked["what"], asked["minutes"], asked["heat"], asked["touch_film"])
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
        elif _ended is not None and _ended.id == wanted and _ended.why is not None:
            _ended = None
        else:
            return refusal("plate_over")
    return jsonify(shown())
