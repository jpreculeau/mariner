"""What is to be changed now and then: the charcoal filter of the fan, the film
of the vat, the screen.

What each has done is counted, never guessed. That it was changed is said with
one press, which can be taken back: it notes where the sums stood. A reminder
comes after as much as somebody chose, stops nothing, and says to have a look:
a count does not tell what is worn.

The fan goes on after the printer is off, and Meepearl with it, and may be
switched by hand. So how long it was on is read from the history Home Assistant
keeps, from where it was read up to: nothing is counted twice, nor missed while
Meepearl was off. What Home Assistant no longer knows is said not to be known. A
fan of the printer's own is taken to be on while it prints.
"""

import copy
import json
import logging
import threading
import time
from dataclasses import asdict
from typing import Any, Dict, List, Optional, Tuple

from flask import Blueprint, Response, jsonify, make_response, request

from mariner.server import home_assistant, profiles, state
from mariner.server.home_assistant import Problem
from mariner.server.providers.sdcp.history import recorder
from mariner.server.wear import Worn

logger: logging.Logger = logging.getLogger(__name__)

_KEPT_AS = "upkeep.json"
FILM, SCREEN, FILTER = "film", "screen", "filter"
PARTS: Tuple[str, str, str] = (FILM, SCREEN, FILTER)

EVERY_SECS: float = 3600.0
# For the network to be there, and the clock to be right, after a start.
FIRST_AFTER_SECS: float = 90.0
# Without an answer for this long, it is said up to when the fan is counted.
LATE_SECS: float = 3 * EVERY_SECS
# Home Assistant takes some seconds to write down what happened.
WRITTEN_WITHIN_SECS = 60
# How long somebody who says that the filter was changed waits for that history.
WAITED_FOR_SECS: float = 5.0
_DAY: int = 24 * 3600
# Beyond, it is not asked: it keeps ten days unless told otherwise.
ASKED_BACK_SECS: int = 31 * _DAY
# Looked at and found good, it is to be looked at again after this much of what
# it was to be reminded after.
_GOOD_FOR = 0.1
# In layers for the film, in hours for the others.
_MOST: Dict[str, int] = {FILM: 10_000_000, SCREEN: 1_000_000, FILTER: 1_000_000}

Kept = Dict[str, Any]

_change_lock = threading.Lock()


class NotUpkeep(ValueError):
    pass


def _nothing() -> Kept:
    return {
        "fan": "",
        "fan_secs": 0.0,
        "fan_unknown_secs": 0.0,
        # When it began to be counted, and up to when it was.
        "fan_since": None,
        "fan_to": None,
        "parts": {
            part: {"at": {}, "changed_at": None, "before": None, "limit": None}
            for part in PARTS
        },
    }


def _is_number(given: Any) -> bool:
    # In layers, or in seconds: up to thirty thousand years.
    return type(given) in (int, float) and 0 <= given < 1e12


def _is_when(given: Any) -> bool:
    return given is None or _is_number(given)


def _is_mark(given: Any) -> bool:
    return (
        isinstance(given, dict)
        and isinstance(given.get("at"), dict)
        and all(_is_number(sum_) for sum_ in given["at"].values())
        and _is_when(given.get("changed_at"))
        and _is_when(given.get("good_until"))
    )


def _checked(kept: Any) -> Kept:
    """*kept*, if it is what is written here; ValueError if not."""
    whole = (
        isinstance(kept, dict)
        and isinstance(kept.get("fan"), str)
        and _is_number(kept.get("fan_secs"))
        and _is_number(kept.get("fan_unknown_secs"))
        and _is_when(kept.get("fan_since", ""))
        and _is_when(kept.get("fan_to", ""))
        and isinstance(kept.get("parts"), dict)
        and all(
            _is_mark(kept["parts"].get(part))
            and _is_when(kept["parts"][part].get("limit", ""))
            and (
                kept["parts"][part].get("before") is None
                or _is_mark(kept["parts"][part]["before"])
            )
            for part in PARTS
        )
    )
    if not whole:
        raise ValueError("not what is written here")
    good: Kept = kept
    return good


def _held() -> Kept:
    """What is kept, as far as it can be read. OSError when it cannot be just
    now."""
    raw = None if state.is_makeshift() else state.read(_KEPT_AS)
    if raw is None:
        return _nothing()
    try:
        return _checked(json.loads(raw))
    except (ValueError, RecursionError) as error:
        logger.warning("The upkeep cannot be read: %s", error)
        return _nothing()


def saved() -> Kept:
    return _held()


def restored(given: Any) -> Kept:
    """What to keep of what ``saved`` gave, and nothing that is not known."""
    kept = _checked(given)
    if kept["fan"] and not home_assistant.is_fan(kept["fan"]):
        raise NotUpkeep("the fan is not the name of one")
    sums: Tuple[str, ...] = (*asdict(Worn()), "fan_secs", "fan_unknown_secs")

    def mark_of(one: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "at": {what: at for what, at in one["at"].items() if what in sums},
            "changed_at": one.get("changed_at"),
            "good_until": one.get("good_until"),
        }

    held = {name: kept[name] for name in _nothing()}
    held["parts"] = {
        part: {
            **mark_of(mark := kept["parts"][part]),
            "limit": mark["limit"],
            "before": mark_of(mark["before"]) if mark.get("before") else None,
        }
        for part in PARTS
    }
    return held


def _keep(held: Kept) -> None:
    with state.keeping():
        state.write(_KEPT_AS, json.dumps(held).encode("utf-8"))


# -- how long the fan was on ---------------------------------------------------


def on_and_unknown(
    said: List[Tuple[float, str]], start: float, end: float
) -> Tuple[float, float]:
    """For how many seconds it was on from *start* to *end*, and for how many
    that is not known. *said*: when it began to be in each state."""
    on = 0.0
    known = 0.0
    changes = sorted(said, key=lambda one: one[0])
    for (since, was), until in zip(changes, [at for at, _ in changes[1:]] + [end]):
        lasted = max(0.0, min(until, end) - max(since, start))
        if was in ("on", "off"):
            known += lasted
        if was == "on":
            on += lasted
    return on, max(0.0, end - start - known)


def _count_up_to(
    until: float, fan: str, on: float, unknown: float, start: Optional[float]
) -> None:
    """Add what the fan did from *start* to *until*, and go on with *fan*."""
    with _change_lock:
        kept = _held()
        if kept["fan_to"] != start:
            # Counted by somebody else meanwhile.
            return
        kept["fan"], kept["fan_to"] = fan, until
        if kept["fan_since"] is None:
            kept["fan_since"] = until
        kept["fan_secs"] += on
        kept["fan_unknown_secs"] += unknown
        _keep(kept)


def count_fan(within_secs: Optional[float] = None) -> None:
    """Count what the fan did since it was counted last, a day at a time.

    Raises Problem where Home Assistant does not say, and it is asked again
    later. With *within_secs*, somebody waits: what it has not said by then is
    not known, for good.
    """
    held = home_assistant.set_up()
    fan = held["fan"] if held["enabled"] else ""
    if not fan:
        # What it does meanwhile is read once it is set up again.
        return
    began = time.monotonic()
    now = time.time() - WRITTEN_WITHIN_SECS
    while True:
        kept = _held()
        start, before = kept["fan_to"], kept["fan"]
        if start is None:
            _count_up_to(now, fan, 0, 0, None)
            break
        # A clock that was set back waits until it has caught up.
        if start >= now:
            break
        too_old = now - ASKED_BACK_SECS - start
        if too_old > 0:
            _count_up_to(start + too_old, before, 0, too_old, start)
            continue
        until = min(now, start + _DAY)
        try:
            if within_secs is not None and time.monotonic() - began > within_secs:
                raise Problem("no_answer")
            said = home_assistant.history_of(held, before, start, until)
            on, unknown = on_and_unknown(said, start, until)
        except Problem as problem:
            # A plug that is no longer used may not be there any more.
            gone = fan != before and problem.code == "unknown_target"
            if within_secs is None and not gone:
                raise
            until, on, unknown = now, 0, now - start
        _count_up_to(until, fan if until == now else before, on, unknown, start)
    home_assistant.clear_note("upkeep")


# -- what each has done --------------------------------------------------------


def _sums(kept: Kept) -> Tuple[Dict[str, float], Optional[int]]:
    """All that is counted, none of which ever goes down, and since when prints
    are."""
    history = recorder()
    worn, since = history.store.worn() if history else (Worn(), None)
    fan = {"fan_secs": kept["fan_secs"], "fan_unknown_secs": kept["fan_unknown_secs"]}
    return {**asdict(worn), **fan}, since


def _within(kept: Kept, sums: Dict[str, float]) -> Kept:
    """*kept*, with none of its marks above *sums*."""
    for part in kept["parts"].values():
        for mark in (part, part["before"] or {"at": {}}):
            for what, at in mark["at"].items():
                mark["at"][what] = min(at, sums.get(what, at))
    return kept


# For each: what is counted, how long it was in use, and what is not known.
_COUNTS: Dict[str, Tuple[str, str, Optional[str]]] = {
    FILM: ("layers", "print_secs", None),
    SCREEN: ("exposed_secs", "exposed_secs", "unexposed_layers"),
}
_BY_PLUG = ("fan_secs", "fan_secs", "fan_unknown_secs")
_WHILE_PRINTING: Tuple[str, str, None] = ("print_secs", "print_secs", None)


def _of(part: str) -> Optional[Tuple[str, str, Optional[str]]]:
    if part != FILTER:
        return _COUNTS[part]
    held = home_assistant.set_up()
    if held["enabled"] and held["fan"]:
        return _BY_PLUG
    return _WHILE_PRINTING if "fan" in profiles.built_in() else None


def _counted_to(kept: Kept) -> Optional[int]:
    """Up to when the fan is counted, where that is not about now."""
    to = kept["fan_to"]
    late = to is not None and time.time() - to > LATE_SECS
    return int(to) if late else None


def _remind_at(part: str, mark: Dict[str, Any]) -> Optional[float]:
    """At how much use somebody is to be reminded of *part*, if at all."""
    limit: Optional[int] = mark["limit"]
    if limit is None:
        return None
    return max(limit * (1 if part == FILM else 3600), mark.get("good_until") or 0)


def _one(part: str, kept: Kept) -> Optional[Dict[str, Any]]:
    counted = _of(part)
    if counted is None:
        return None
    sums: Dict[str, float]
    sums, prints_since = _sums(kept)
    mark: Dict[str, Any] = kept["parts"][part]

    def done(what: Optional[str]) -> float:
        return max(0.0, sums[what] - mark["at"].get(what, 0)) if what else 0

    what, lasted, unknown = counted
    began = kept["fan_since"] if counted is _BY_PLUG else prints_since
    limit = mark["limit"]
    used = done(what)
    # As it is counted: in layers, or in seconds.
    remind_at = _remind_at(part, mark)
    return {
        "id": part,
        # Layers for the film, seconds for the others.
        "used": int(used),
        "secs": int(done(lasted)),
        "total": int(sums[what]),
        "unknown": int(done(unknown)),
        "since": int(mark["changed_at"] or began or 0) or None,
        "changed": mark["changed_at"] is not None,
        "can_undo": mark["before"] is not None,
        "limit": limit,
        "remind_at": None if remind_at is None else int(remind_at),
        "due": remind_at is not None and used >= remind_at,
        "while_printing": counted is _WHILE_PRINTING,
        "counted_to": _counted_to(kept) if counted is _BY_PLUG else None,
    }


def _lower_marks() -> None:
    """Have no mark above what is counted: a count that was lost, with the card
    say, begins again lower, and would hide all that is done since."""
    history = recorder()
    if history is None or not history.store.is_wear_known():
        return
    with _change_lock:
        kept = _held()
        lowered = _within(copy.deepcopy(kept), _sums(kept)[0])
        if lowered == kept:
            return
        try:
            _keep(lowered)
        except OSError as error:
            # Tried again the next time: this is only looked at.
            logger.warning("The upkeep was not corrected: %s", error)


def shown() -> Dict[str, Any]:
    _lower_marks()
    kept = _held()
    found = (_one(part, kept) for part in PARTS) if recorder() else ()
    return {"parts": [one for one in found if one is not None]}


def change(part: str, given: Any) -> None:
    """Note that *part* was changed, or is still good, take back that it was
    changed, or set after how much to be reminded of it."""
    if not isinstance(given, dict) or len(given) != 1:
        raise NotUpkeep("say one thing at a time")
    ((what, value),) = given.items()
    if what in ("changed", "undo", "good"):
        if value is not True:
            raise NotUpkeep(f"{what} is only ever true")
    elif what != "limit":
        raise NotUpkeep("this is not something to say of it")
    elif value is not None and not (type(value) is int and 0 < value <= _MOST[part]):
        raise NotUpkeep(f"a whole number from 1 to {_MOST[part]}, or none")
    if what == "changed" and part == FILTER:
        # What the fan did up to now was with the one before.
        count_fan(WAITED_FOR_SECS)
    with _change_lock:
        kept = _held()
        mark = kept["parts"][part]
        if what == "good":
            one = _one(part, kept)
            # Said twice, or of what was changed meanwhile: nothing to put off.
            if one is None or not one["due"]:
                return
            whole = mark["limit"] * (1 if part == FILM else 3600)
            mark["good_until"] = one["used"] + _GOOD_FOR * whole
        elif what == "limit":
            mark["limit"], mark["good_until"] = value, None
            if mark["before"] is not None:
                mark["before"]["good_until"] = None
        elif what == "changed":
            mark["before"] = {
                name: mark.get(name) for name in ("at", "changed_at", "good_until")
            }
            mark["at"], mark["changed_at"] = _sums(kept)[0], int(time.time())
            mark["good_until"] = None
        elif mark["before"] is not None:
            mark.update(mark["before"], before=None)
        _keep(kept)


upkeep_api = Blueprint("upkeep", __name__, url_prefix="/api/upkeep")
upkeep_api.register_error_handler(OSError, home_assistant.out_of_reach)


@upkeep_api.errorhandler(NotUpkeep)
def _not_valid(error: NotUpkeep) -> Response:
    body = {
        "code": "upkeep_not_valid",
        "title": "Not Noted",
        "description": f"Nothing was changed: {error}.",
    }
    return make_response(jsonify(body), 400)


_NOT_FOUND = {
    "code": "upkeep_not_found",
    "title": "Not Followed",
    "description": "This is not something Meepearl follows for this printer.",
}


@upkeep_api.route("", methods=["GET"])
def show() -> Response:
    return jsonify(shown())


@upkeep_api.route("/<part>", methods=["POST"])
def note(part: str) -> Response:
    if recorder() is None or part not in PARTS or _of(part) is None:
        return make_response(jsonify(_NOT_FOUND), 404)
    change(part, request.get_json(silent=True))
    return jsonify(shown())


# -- again and again -----------------------------------------------------------

_begun = threading.Event()


def _wait() -> bool:
    time.sleep(EVERY_SECS if _begun.is_set() else FIRST_AFTER_SECS)
    _begun.set()
    return False


def _look_for_ever() -> None:
    home_assistant.look_for_ever("upkeep", lambda _: count_fan(), _wait, logger)


def start() -> None:
    threading.Thread(target=_look_for_ever, name="upkeep", daemon=True).start()
