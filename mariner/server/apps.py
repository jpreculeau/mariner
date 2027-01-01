"""What the page asks and says of the applications made for OctoPrint.

They are answered elsewhere (see ``providers.octoprint``). Here somebody who is
signed in, at home, switches that on or off, says who may have a key, and takes
keys back.
"""

import logging
import threading
import time
from typing import Any, Dict, Optional, Type

from flask import Blueprint, Response, abort, current_app, jsonify, make_response
from flask import request

from mariner import config
from mariner.server import app_keys, home_assistant, journal, settings
from mariner.server.providers import octoprint

logger: logging.Logger = logging.getLogger(__name__)

# Switched on by one and off by another at once, it ends as it is kept.
_switch_lock = threading.Lock()

apps_api = Blueprint("apps", __name__, url_prefix="/api/apps")
apps_api.register_error_handler(OSError, home_assistant.out_of_reach)


def _overview() -> Dict[str, Any]:
    now = time.monotonic()
    return {
        "enabled": config.get_octoprint_enabled(),
        "running": octoprint.is_running(),
        "problem": octoprint.problem(),
        "port": config.get_octoprint_port(),
        "https": current_app.config.get("HTTPS_PORT") is not None,
        "keys": app_keys.listed(),
        "most": app_keys.MOST_KEYS,
        "requests": [
            {
                "id": one.id,
                "name": one.name,
                "from": one.address,
                # The page can still take that back, until the key is fetched.
                "allowed": one.allowed,
                "secs_left": max(0, round(one.asked_at + app_keys.REQUEST_SECS - now)),
            }
            for one in app_keys.waiting()
        ],
    }


def _given(**kinds: Type[object]) -> Dict[str, Any]:
    given: Optional[Any] = request.get_json(silent=True)
    if (
        not isinstance(given, dict)
        or set(given) != set(kinds)
        or any(type(given[name]) is not kind for name, kind in kinds.items())
    ):
        abort(400)
    return given


def _too_many_keys() -> Response:
    body = {
        "code": "app_keys_full",
        "title": "Too Many Keys",
        "description": f"{app_keys.MOST_KEYS} applications have a key, which is the "
        "most. Take one back first.",
    }
    return make_response(jsonify(body), 409)


def _do_as_set() -> None:
    # Anew when it is on already: something may have kept it from serving.
    octoprint.stop()
    if config.get_octoprint_enabled():
        octoprint.start()
    else:
        app_keys.forget_requests()


def is_set_up_anew() -> None:
    """The settings were put back from a backup, and Meepearl goes on."""
    with _switch_lock:
        _do_as_set()


@apps_api.route("", methods=["GET"])
def show() -> Response:
    return jsonify(_overview())


@apps_api.route("", methods=["POST"])
def switch() -> Response:
    enabled = _given(enabled=bool)["enabled"]
    with _switch_lock:
        settings.change({"octoprint_enabled": enabled})
        _do_as_set()
    logger.warning(
        "Answering applications was switched %s from %s",
        "on" if enabled else "off",
        request.remote_addr,
    )
    return jsonify(_overview())


@apps_api.route("/answer", methods=["POST"])
def answer() -> Response:
    given = _given(id=str, allow=bool)
    try:
        asked = app_keys.answer(given["id"], given["allow"])
    except app_keys.TooMany:
        return _too_many_keys()
    if asked is None:
        body = {
            "code": "app_request_gone",
            "title": "No Longer Asked",
            "description": "This application no longer waits for an answer. Ask again "
            "from the application.",
        }
        return make_response(jsonify(body), 409)
    logger.warning(
        "The application %r at %s was %s from %s",
        asked.name,
        asked.address,
        "let in" if given["allow"] else "refused",
        request.remote_addr,
    )
    if given["allow"]:
        journal.note("app_key_given", request.remote_addr)
    return jsonify(_overview())


@apps_api.route("/keys", methods=["POST"])
def make_a_key() -> Response:
    """A key to type in the application: told here, and never again."""
    name = _given(name=str)["name"]
    try:
        key = app_keys.make(name)
    except app_keys.TooMany:
        return _too_many_keys()
    logger.warning(
        "A key was made for the application %r from %s",
        app_keys.clean_name(name),
        request.remote_addr,
    )
    journal.note("app_key_given", request.remote_addr)
    response = jsonify({**_overview(), "key": key})
    response.headers["Cache-Control"] = "no-store"
    return response


@apps_api.route("/keys/remove", methods=["POST"])
def remove_a_key() -> Response:
    key_id = _given(id=str)["id"]
    if app_keys.remove(key_id):
        octoprint.key_removed(key_id)
        logger.warning(
            "The key of an application was taken back from %s", request.remote_addr
        )
        journal.note("app_key_removed", request.remote_addr)
    return jsonify(_overview())
