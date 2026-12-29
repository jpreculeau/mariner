"""The printer models the page offers: those that come with Meepearl, and
those somebody added, by hand or from a file.

What is added is a profile like the others (see ``profiles``), and is kept
with the rest of what Meepearl keeps: an update leaves it alone. A model is
known by its brand and name: there is one of each. One that comes with Meepearl
is not written over: changed, say to give what its vat holds, it is kept as one
that was added, which is offered in its place until it is removed.

The printer in use has its own copy of its profile, in the settings. So that
the two do not drift apart, a model that is changed is changed there as well,
and one that is removed is no longer the one in use.
"""

import contextlib
import json
import logging
import threading
from typing import Any, Dict, List

from flask import Blueprint, Response, jsonify, make_response, request

from mariner import config
from mariner.server import home_assistant, profiles, settings, state
from mariner.server.profiles import NotAProfile, name_of

logger: logging.Logger = logging.getLogger(__name__)

_KEPT_AS = "printer_models.json"
# Far more than anybody has, and little enough to be read each time.
ADDED_AT_MOST = 50

_change_lock = threading.Lock()


def _added() -> List[Dict[str, Any]]:
    """Those that were added, as far as they can be read. OSError when they
    cannot be just now."""
    raw = None if state.is_makeshift() else state.read(_KEPT_AS)
    if raw is None:
        return []
    try:
        held = json.loads(raw)
        if not isinstance(held, list):
            raise ValueError("not a list")
    except (ValueError, RecursionError) as error:
        logger.warning("The printer models added cannot be read: %s", error)
        return []
    good = []
    for one in held:
        try:
            good.append(profiles.checked(one))
        except NotAProfile as error:
            logger.warning("A printer model added is passed over: %s", error)
    return good


def _keep(added: List[Dict[str, Any]]) -> None:
    with state.keeping():
        state.write(_KEPT_AS, json.dumps(added).encode("utf-8"))


def saved() -> List[Dict[str, Any]]:
    return _added()


def restored(given: Any) -> List[Dict[str, Any]]:
    """What to keep of what ``saved`` gave."""
    added = [profiles.checked(one) for one in given]
    if len(added) > ADDED_AT_MOST or len({name_of(one) for one in added}) < len(added):
        raise NotAProfile("there is one model of each brand and name")
    return added


def _change(was: List[Dict[str, Any]], to: List[Dict[str, Any]], **use: Any) -> None:
    """Keep those there are now, and which one is in use if that changes: both
    or neither."""
    _keep(to)
    if use:
        try:
            settings.change(use)
        except OSError:
            with contextlib.suppress(OSError):
                _keep(was)
            raise


def _is_in_use(profile: Dict[str, Any]) -> bool:
    used = config.get_printer_profile()
    return used is not None and name_of(used) == name_of(profile)


printer_models_api = Blueprint("printer_models", __name__, url_prefix="/api/profiles")
printer_models_api.register_error_handler(OSError, home_assistant.out_of_reach)


def _offered(added: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Those *added* and those that come with Meepearl. Of one that comes with
    it and was changed, or that came with it since: the one that was added."""
    names = {name_of(one) for one in added}
    others = [one for one in profiles.shipped() if name_of(one) not in names]
    return profiles.in_order(added + others)


def _shown(**more: Any) -> Response:
    added = _added()
    shown = {"profiles": _offered(added), "added": profiles.in_order(added)}
    return jsonify({**shown, **more})


@printer_models_api.route("", methods=["GET"])
def show() -> Response:
    return _shown()


_EXISTS = {
    "code": "profile_exists",
    "title": "Already There",
    "description": "Nothing was changed: there is already a model of this brand "
    "and name. Change that one, or give this one another name.",
}
_FULL = {
    "code": "profiles_full",
    "title": "Too Many Models",
    "description": "Nothing was changed: too many models are added already. "
    "Remove one first.",
}
_NOT_FOUND = {
    "code": "profile_not_found",
    "title": "Not There",
    "description": "This model is no longer among those that were added.",
}


def _named(given: Any) -> Dict[str, Any]:
    """The brand and model *given* to say which one. NotAProfile if not."""
    if not isinstance(given, dict):
        raise NotAProfile("the brand and the model are to be said")
    for part in ("brand", "model"):
        if not isinstance(given.get(part), str):
            raise NotAProfile(f"{part} is missing", part)
    return given


@printer_models_api.route("/added", methods=["POST"])
def add() -> Response:
    """Add a model, or put it in the place of the one that *was* there."""
    asked = request.get_json(silent=True)
    try:
        if not isinstance(asked, dict):
            raise NotAProfile("a profile is a set of fields")
        profile = profiles.checked(asked.get("profile"))
        was = None if asked.get("was") is None else _named(asked["was"])
    except NotAProfile as error:
        return profiles.not_valid(error)
    with _change_lock:
        added = _added()
        settings.apply()
        in_use = was is not None and _is_in_use(was)
        if was is None:
            if profile in _offered(added):
                # Given again, as from the same file: nothing to add.
                return _shown(profile=profile)
            rest = added
        else:
            # The one in use may be from a file that was not added then.
            if not in_use and name_of(was) not in map(name_of, _offered(added)):
                return make_response(jsonify(_NOT_FOUND), 404)
            rest = [one for one in added if name_of(one) != name_of(was)]
        taken = {name_of(one) for one in _offered(rest)}
        if was is not None:
            # Its own name, which one that comes with Meepearl may have.
            taken.discard(name_of(was))
        if name_of(profile) in taken:
            return make_response(jsonify(_EXISTS), 409)
        kept = rest if profile in profiles.shipped() else rest + [profile]
        if len(kept) > ADDED_AT_MOST:
            return make_response(jsonify(_FULL), 409)
        _change(added, kept, **({"printer_profile": profile} if in_use else {}))
    logger.warning("A printer model was added or changed from %s", request.remote_addr)
    return _shown(profile=profile)


@printer_models_api.route("/added/remove", methods=["POST"])
def remove() -> Response:
    """Remove a model that was added. In use, it no longer is, unless one of
    that name comes with Meepearl."""
    try:
        named = _named(request.get_json(silent=True))
    except NotAProfile as error:
        return profiles.not_valid(error)
    with _change_lock:
        added = _added()
        rest = [one for one in added if name_of(one) != name_of(named)]
        if len(rest) == len(added):
            return make_response(jsonify(_NOT_FOUND), 404)
        settings.apply()
        use = {}
        if _is_in_use(named):
            left = [one for one in profiles.shipped() if name_of(one) == name_of(named)]
            use = {"printer_profile": left[0] if left else None}
        _change(added, rest, **use)
    logger.warning("A printer model was removed from %s", request.remote_addr)
    return _shown()
