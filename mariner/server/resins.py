"""The resins somebody has, and which one is in the vat.

That is said once, when the vat is filled, and holds until another is: nothing
is asked at each print. A print that ends keeps the name of the resin that was
in the vat, and a light can take its colour.

Nothing of this is shown where no resin was added.
"""

import json
import logging
import re
import threading
from typing import Any, Dict, Optional

from flask import Blueprint, Response, jsonify, make_response, request

from mariner.printer import has_control_character
from mariner.server import home_assistant, state

logger: logging.Logger = logging.getLogger(__name__)

_KEPT_AS = "resins.json"
# More than a shelf holds.
AT_MOST = 50
_LONGEST_NAME = 60
_COLOUR: re.Pattern[str] = re.compile(r"#[0-9a-f]{6}")

_change_lock = threading.Lock()


class NotAResin(ValueError):
    pass


def _name(given: Any) -> str:
    name = given.strip() if isinstance(given, str) else ""
    if not 0 < len(name) <= _LONGEST_NAME or has_control_character(name):
        raise NotAResin(f"a name has 1 to {_LONGEST_NAME} characters, on one line")
    return name


def _checked(given: Any) -> Dict[str, str]:
    if not isinstance(given, dict):
        raise NotAResin("a resin has a name and a colour")
    colour = given.get("colour")
    colour = colour.lower() if isinstance(colour, str) else ""
    if not _COLOUR.fullmatch(colour):
        raise NotAResin("a colour is written #rrggbb")
    return {"name": _name(given.get("name")), "colour": colour}


def _held() -> Dict[str, Any]:
    """The resins and the name of the one in the vat, as far as they can be
    read. OSError when they cannot be just now."""
    raw = None if state.is_makeshift() else state.read(_KEPT_AS)
    held: Dict[str, Any] = {"resins": [], "in_vat": None}
    if raw is None:
        return held
    try:
        kept = json.loads(raw)
        held["resins"] = [_checked(one) for one in kept["resins"]]
        in_vat = kept["in_vat"]
    except (ValueError, RecursionError, KeyError, TypeError) as error:
        logger.warning("The resins cannot be read: %s", error)
        return {"resins": [], "in_vat": None}
    if any(one["name"] == in_vat for one in held["resins"]):
        held["in_vat"] = in_vat
    return held


def _keep(held: Dict[str, Any]) -> None:
    held["resins"].sort(key=lambda one: one["name"].casefold())
    with state.keeping():
        state.write(_KEPT_AS, json.dumps(held).encode("utf-8"))


def saved() -> Dict[str, Any]:
    return _held()


def restored(given: Any) -> Dict[str, Any]:
    """What to keep of what ``saved`` gave."""
    if not isinstance(given["resins"], list):
        raise NotAResin("the resins are in a list")
    resins = [_checked(one) for one in given["resins"]]
    names = [one["name"] for one in resins]
    if len(resins) > AT_MOST or len(set(names)) < len(names):
        raise NotAResin("each resin has a name of its own")
    in_vat = given["in_vat"]
    if not (in_vat is None or isinstance(in_vat, str)):
        raise NotAResin("the resin in the vat is given by its name")
    return {"resins": resins, "in_vat": in_vat if in_vat in names else None}


def in_vat() -> Optional[Dict[str, str]]:
    """The resin in the vat; None if that was not said, or is not known now."""
    try:
        held = _held()
    except OSError:
        return None
    named = (one for one in held["resins"] if one["name"] == held["in_vat"])
    return next(named, None)


resins_api = Blueprint("resins", __name__, url_prefix="/api/resins")
resins_api.register_error_handler(OSError, home_assistant.out_of_reach)


@resins_api.errorhandler(NotAResin)
def _not_valid(error: NotAResin) -> Response:
    body = {
        "code": "resin_not_valid",
        "title": "Not A Resin",
        "description": f"Nothing was changed: {error}.",
    }
    return make_response(jsonify(body), 400)


_FULL = {
    "code": "resins_full",
    "title": "Too Many Resins",
    "description": "Nothing was changed: there are too many resins already. "
    "Remove one first.",
}
_NOT_FOUND = {
    "code": "resin_not_found",
    "title": "Not There",
    "description": "This resin is no longer in the list.",
}


@resins_api.route("", methods=["GET"])
def show() -> Response:
    return jsonify(_held())


@resins_api.route("", methods=["POST"])
def add() -> Response:
    """Add a resin, or give another colour to the one of that name. The first
    one is taken to be in the vat."""
    resin = _checked(request.get_json(silent=True))
    with _change_lock:
        held = _held()
        rest = [one for one in held["resins"] if one["name"] != resin["name"]]
        if len(rest) >= AT_MOST:
            return make_response(jsonify(_FULL), 409)
        if not held["resins"]:
            held["in_vat"] = resin["name"]
        held["resins"] = rest + [resin]
        _keep(held)
    return jsonify(held)


def _named() -> Any:
    given = request.get_json(silent=True)
    if not isinstance(given, dict) or "name" not in given:
        raise NotAResin("give the name of the resin")
    return given["name"]


@resins_api.route("/remove", methods=["POST"])
def remove() -> Response:
    """Prints that ended keep its name."""
    name = _named()
    with _change_lock:
        held = _held()
        rest = [one for one in held["resins"] if one["name"] != name]
        if len(rest) == len(held["resins"]):
            return make_response(jsonify(_NOT_FOUND), 404)
        held["resins"] = rest
        if held["in_vat"] == name:
            held["in_vat"] = None
        _keep(held)
    return jsonify(held)


@resins_api.route("/in_vat", methods=["POST"])
def put_in_vat() -> Response:
    """Say which one is in the vat; null for one that is not said."""
    name = _named()
    with _change_lock:
        held = _held()
        if name is not None and all(one["name"] != name for one in held["resins"]):
            return make_response(jsonify(_NOT_FOUND), 404)
        held["in_vat"] = name
        _keep(held)
    return jsonify(held)
