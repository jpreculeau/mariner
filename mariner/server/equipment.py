"""What the page shows and switches of what surrounds the printer: the heater,
the fan and a light, through Home Assistant.

What is shown is what Home Assistant says, never what was asked for. It is
asked only when a page wants it, and one answer serves every page for a
moment: Meepearl may run on a small computer in the middle of a print.

The page names the heater, the fan or the light, and nothing of Home Assistant's: only
what was set up can be switched. How each is limited is for ``heating`` and
``fan`` to say; this goes through them.
"""

import logging
import threading
import time
from typing import Any, Callable, Dict, List, NamedTuple, Optional, Tuple

from flask import Blueprint, Response, jsonify, make_response, request

from mariner import config
from mariner.server import fan, heating, home_assistant, light, provenance
from mariner.server.home_assistant import Problem
from mariner.server.providers.sdcp.history import recorder

logger: logging.Logger = logging.getLogger(__name__)

HEATER, FAN, LIGHT = "heater", "fan", "light"
_SWITCHES: Dict[str, Callable[[home_assistant.Held, bool], None]] = {
    HEATER: heating.switch,
    FAN: fan.switch,
    LIGHT: light.switch,
}

# How long an answer of Home Assistant's serves, and how long its silence:
# finding that out can take seconds.
KEPT_SECS: float = 4.0
SILENCE_KEPT_SECS: float = 30.0

# Nothing more is to be had of a Home Assistant that fails in these ways.
_ABOUT_ONE_NAME = ("unknown_target", "no_temperature")


class _Read(NamedTuple):
    at: float
    held: home_assistant.Held
    said: Dict[str, Any]


_reading = threading.Lock()
_last: Optional[_Read] = None


def _set_up(held: home_assistant.Held) -> List[str]:
    return [kind for kind in _SWITCHES if held["enabled"] and held[kind]]


def _one(held: home_assistant.Held, kind: str) -> Tuple[Dict[str, Any], Optional[str]]:
    """How it is, and what went wrong with finding out when it goes off."""
    said: Dict[str, Any] = {"id": kind, "state": None, "until": None, "off_at": None}
    said["state"] = home_assistant.state_of(held, held[kind])
    if said["state"] not in ("on", "off"):
        # Such as "unavailable": a plug out of reach.
        said["state"] = None
    if said["state"] != "on" or kind == LIGHT:
        # A light stays on until somebody switches it off.
        return said, None
    in_secs = None
    if kind == HEATER:
        said["until"], in_secs = heating.goes_off()
    else:
        said["until"] = fan.stays_for()
    if in_secs is not None:
        said["off_at"] = int(time.time() + in_secs)
    elif said["until"] is None:
        try:
            runs_out_at = home_assistant.runs_out_at(held, held[f"{kind}_timer"])
        except Problem as problem:
            return said, problem.code
        said["off_at"] = None if runs_out_at is None else int(runs_out_at)
    return said, None


def _ask(held: home_assistant.Held) -> Dict[str, Any]:
    kinds = _set_up(held)
    equipment, temperature, problem = [], None, None
    for kind in kinds:
        one = {"id": kind, "state": None, "until": None, "off_at": None}
        if problem in (None, *_ABOUT_ONE_NAME):
            try:
                one, wrong = _one(held, kind)
                problem = wrong or problem
            except Problem as error:
                problem = error.code
        equipment.append(one)
    if kinds and held["sensor"] and problem in (None, *_ABOUT_ONE_NAME):
        try:
            degrees, unit = home_assistant.read_sensor(held)
            temperature = {"degrees": degrees, "unit": unit}
        except Problem as error:
            problem = problem or error.code
    return {"equipment": equipment, "temperature": temperature, "problem": problem}


def _now(anew: bool = False) -> Dict[str, Any]:
    """What Home Assistant says, or said a moment ago unless *anew*."""
    global _last
    held = home_assistant.set_up()
    if not _set_up(held):
        return _ask(held)
    last = _last if _last is not None and _last.held == held else None
    # Somebody else is asking: what was said before does meanwhile.
    if not _reading.acquire(blocking=anew or last is None):
        assert last is not None
        return last.said
    try:
        last = _last if _last is not None and _last.held == held else None
        if last is not None and not anew:
            silent = last.said["problem"] not in (None, *_ABOUT_ONE_NAME)
            kept = SILENCE_KEPT_SECS if silent else KEPT_SECS
            if time.monotonic() - last.at < kept:
                return last.said
        said = _ask(held)
        _last = _Read(time.monotonic(), held, said)
        return said
    finally:
        _reading.release()


def forget() -> None:
    """As if Meepearl had just started. For tests."""
    global _last
    _last = None


def _to_confirm(held: home_assistant.Held, kind: str, on: bool) -> Optional[str]:
    """Why somebody is to be asked whether they mean it, if they are."""
    if kind == HEATER and on and not provenance.is_local(request.remote_addr):
        # Whoever is away does not see what stands next to it.
        return "away"
    if kind == FAN and not on:
        history = recorder() if config.get_follow_enabled() else None
        if history and history.store.seen_printing_within(heating.SEEN_WITHIN_SECS):
            return "printing"
        if held["heater"]:
            try:
                heater = home_assistant.state_of(held, held["heater"])
            except Problem:
                heater = None
            if heater == "on" or (heater != "off" and heating.in_use()):
                return "heating"
    return None


equipment_api = Blueprint("equipment", __name__, url_prefix="/api/equipment")
equipment_api.register_error_handler(OSError, home_assistant.out_of_reach)


@equipment_api.route("", methods=["GET"])
def show() -> Response:
    return jsonify(_now())


_NOT_SET_UP = {
    "code": "equipment_not_set_up",
    "title": "Not Set Up",
    "description": "This is not set up in Meepearl's settings.",
}
_NOT_VALID = {
    "code": "equipment_not_valid",
    "title": "Not Switched",
    "description": "Say whether it should be on or off.",
}


@equipment_api.route("/<kind>", methods=["POST"])
def switch(kind: str) -> Response:
    """Switch it on or off. What is to be confirmed first is said instead."""
    held = home_assistant.set_up()
    if kind not in _set_up(held):
        return make_response(jsonify(_NOT_SET_UP), 404)
    asked = request.get_json(silent=True)
    on = asked.get("on") if isinstance(asked, dict) else None
    if not isinstance(on, bool):
        return make_response(jsonify(_NOT_VALID), 400)
    confirm = None if asked.get("confirmed") is True else _to_confirm(held, kind, on)
    if confirm is not None:
        return jsonify({"confirm": confirm, "problem": None, "now": None})
    problem = None
    try:
        _SWITCHES[kind](held, on)
    except Problem as error:
        problem = error.code
    logger.info(
        "The %s was asked to switch %s from %s%s",
        kind,
        "on" if on else "off",
        request.remote_addr,
        "" if problem is None else f": {problem}",
    )
    if kind == HEATER and on and problem is None and held["fan"]:
        # At once, and not at the next look. That one tries again if need be.
        try:
            fan.switch(held, True)
        except Problem as error:
            logger.warning("The fan was not switched on: %s", error.code)
    return jsonify({"confirm": None, "problem": problem, "now": _now(anew=True)})
