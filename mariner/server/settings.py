"""The settings that can be changed from Meepearl's page.

A few, of those in the configuration file: the ones somebody is likely to
want without opening a terminal. They are kept in the folder Meepearl
keeps for itself and come before what the file says, which Meepearl's
account often cannot write.
"""

import json
import logging
import os
import signal
import threading
from typing import Any, Dict, List, Mapping, Tuple

from flask import Blueprint, Response, jsonify, make_response, request

from mariner import config
from mariner.printer import has_control_character
from mariner.server import (
    auth,
    links,
    printer_access,
    profiles,
    provenance,
    state,
)

logger: logging.Logger = logging.getLogger(__name__)

_KEPT_AS = "settings.json"
_LONGEST_NAME = 64
_SWITCHES = (
    "uvtools_enabled",
    "sdcp_enabled",
    "octoprint_enabled",
    "assume_printer_off",
    "adhesion_check",
    # Asked which printer this is, somebody put it off.
    "printer_later",
)
# Read when Meepearl starts: changed, they wait for the next start.
_READ_AT_START = ("uvtools_enabled", "sdcp_enabled")
# What lets others at the printer, off while what was set cannot be read.
_SHUT = {"uvtools_enabled": False, "sdcp_enabled": False, "octoprint_enabled": False}


_change_lock = threading.Lock()


class NotASetting(ValueError):
    pass


def _checked(given: Mapping[str, Any]) -> Dict[str, Any]:
    """*given* as it is kept; NotASetting if any of it cannot be."""
    kept: Dict[str, Any] = {}
    for name, value in given.items():
        if name in _SWITCHES:
            if not isinstance(value, bool):
                raise NotASetting(f"{name} is switched with true or false")
            kept[name] = value
        elif name == "printer_display_name":
            if not isinstance(value, str):
                raise NotASetting("the name of the printer is text")
            name_given = value.strip()
            if len(name_given) > _LONGEST_NAME:
                raise NotASetting(
                    f"the name of the printer has at most {_LONGEST_NAME} characters"
                )
            if has_control_character(name_given):
                raise NotASetting("the name of the printer is on one line")
            # Empty: back to what the configuration file says.
            kept[name] = name_given or None
        elif name == "stir_before_print":
            if type(value) is not int or not 0 <= value <= config.LONGEST_STIR_MINUTES:
                raise NotASetting(
                    f"{name} is a whole number of minutes from 0 to "
                    f"{config.LONGEST_STIR_MINUTES}"
                )
            kept[name] = value
        elif name == "stir_after_hours":
            longest = config.LONGEST_STIR_AFTER_HOURS
            if type(value) is not int or not 0 <= value <= longest:
                raise NotASetting(
                    f"{name} is a whole number of hours from 0 to {longest}"
                )
            kept[name] = value
        elif name == "printer_profile":
            try:
                kept[name] = None if value is None else profiles.checked(value)
            except profiles.NotAProfile as error:
                raise NotASetting(f"this is not a printer profile: {error}") from None
        elif name == "printer_link":
            try:
                kept[name] = None if value is None else links.checked(value)
            except links.NotALink as error:
                raise NotASetting(
                    f"the printer cannot be reached so: {error}"
                ) from None
        else:
            raise NotASetting(f"{name} is not a setting that is changed here")
    return kept


def _kept() -> Dict[str, Any]:
    """What was changed from the page, as far as it can be read.

    OSError when the folder cannot be read just now: that is neither
    "nothing was changed" nor "it cannot be used"."""
    raw = None if state.is_makeshift() else state.read(_KEPT_AS)
    if raw is None:
        if state.is_makeshift() or state.exists(_KEPT_AS):
            # Something was set that cannot be read. The slicers'
            # interfaces may have been switched off there: on by default,
            # they would come back on by a folder changing hands.
            logger.warning(
                "The settings changed from the page cannot be read: the "
                "slicers' interfaces stay off"
            )
            return dict(_SHUT)
        return {}
    try:
        held = json.loads(raw)
        if not isinstance(held, dict):
            raise ValueError("not an object")
    except ValueError as error:
        # As above: damaged, it may have held the slicers switched off.
        logger.warning(
            "The settings changed from the page cannot be read (%s): the "
            "slicers' interfaces stay off",
            error,
        )
        return dict(_SHUT)
    good: Dict[str, Any] = {}
    for name, value in held.items():
        try:
            if value is None and name == "printer_display_name":
                continue
            good.update(_checked({name: value}))
        except NotASetting as error:
            logger.warning("A setting changed from the page is passed over: %s", error)
    return good


def apply() -> None:
    """Have the configuration answer with what was changed from the page."""
    # Put in place in one go: emptied first, a request served meanwhile
    # would find a setting gone.
    try:
        kept = _kept()
    except OSError as error:
        # What was set cannot be told just now: as where it cannot be
        # used, the slicers' interfaces stay off.
        logger.warning(
            "The settings changed from the page cannot be read just now "
            "(%s): the slicers' interfaces stay off",
            error,
        )
        kept = dict(_SHUT)
    config.overrides = {
        name: value for name, value in kept.items() if value is not None
    }


def current() -> Dict[str, Any]:
    """The settings as they stand: the page's changes over the file."""
    apply()
    return {
        "printer_display_name": config.get_printer_display_name(),
        "uvtools_enabled": config.get_uvtools_enabled(),
        "sdcp_enabled": config.get_sdcp_enabled(),
        "assume_printer_off": config.get_assume_printer_off(),
        "adhesion_check": config.get_adhesion_check(),
        "stir_before_print": config.get_stir_before_print(),
        "stir_after_hours": config.get_stir_after_hours(),
        "printer_profile": config.get_printer_profile(),
    }


def change(given: Any) -> Dict[str, Any]:
    """Keep the changes in *given*, all of them or none."""
    if not isinstance(given, dict) or not given:
        raise NotASetting("send the settings to change in a JSON object")
    changes = _checked(given)
    # One at a time: of two changes made at once, neither is lost.
    with _change_lock:
        before = _kept()
        held = {**before, **changes}
        link, last = changes.get("printer_link"), before.get("printer_link")
        if (
            link
            and last
            and "password" not in given["printer_link"]
            and (link["kind"], link["address"]) == (last["kind"], last["address"])
        ):
            # Not given again, it stays; another printer is not told it.
            held["printer_link"] = last
        held = {name: value for name, value in held.items() if value is not None}
        with state.keeping():
            state.write(_KEPT_AS, json.dumps(held, sort_keys=True).encode("utf-8"))
        return current()


def saved() -> Dict[str, Any]:
    """What a backup holds of this: all but the password of the printer."""
    held = {name: value for name, value in _kept().items() if value is not None}
    link = dict(held.get("printer_link") or {})
    if link:
        link["password_set"] = bool(link.pop("password", ""))
        held["printer_link"] = link
    return held


def restored(given: Any) -> Tuple[Dict[str, Any], bool]:
    """What to keep of what ``saved`` gave, and whether a password is to be
    typed again: the one that is kept stays for the same printer."""
    had_one = False
    if isinstance(link := given.get("printer_link"), dict):
        had_one = link.get("password_set", False)
        if not isinstance(had_one, bool):
            raise NotASetting("password_set is true or false")
        # Never one that a file brings.
        without = ("password", "password_set")
        link = {name: value for name, value in link.items() if name not in without}
        given = {**given, "printer_link": link}
    held = {name: value for name, value in _checked(given).items() if value is not None}
    to, now = held.get("printer_link"), _kept().get("printer_link")
    if to and now and now.get("password"):
        if (to["kind"], to["address"]) == (now["kind"], now["address"]):
            return {**held, "printer_link": now}, False
    return held, had_one


# What Meepearl was started with, of the settings read at start.
_running: Dict[str, Any] = {}


def note_what_runs() -> None:
    now = current()
    _running.clear()
    _running.update({name: now[name] for name in _READ_AT_START})


def _ask_which_printer() -> bool:
    """Whether the page is to ask which printer this is, by itself."""
    return config.get_printer_profile() is None and not config.get_printer_later()


def _waiting_for_restart() -> List[str]:
    """The names of the settings kept that Meepearl runs without, as yet."""
    now = current()
    return [
        name for name in _READ_AT_START if now[name] != _running.get(name, now[name])
    ]


def _restart_needed() -> bool:
    return bool(_waiting_for_restart())


def _can_restart() -> bool:
    """Whether something starts Meepearl again when it stops.

    A service does (systemd names each run). Run by hand, or in a
    container whose policy is not known from inside, Meepearl would stop
    and stay stopped.
    """
    return bool(os.environ.get("INVOCATION_ID"))


def _stop_soon() -> None:
    """Stop once the answer has left; the service starts Meepearl again."""

    def stop() -> None:
        logger.warning("Stopping, to be started again: asked from the page")
        os.kill(os.getpid(), signal.SIGTERM)

    threading.Timer(0.5, stop).start()


settings_api = Blueprint("settings", __name__, url_prefix="/api")


def _shown() -> Response:
    is_local = provenance.is_local(request.remote_addr)
    link: Dict[str, Any] = dict(zip(("kind", "address"), config.get_printer_link()))
    # Whether there is one, and never what it is.
    link["password_set"] = bool(config.get_printer_link_password())
    return jsonify(
        {
            # Neither told nor changed from afar.
            "printer_link": link if is_local else None,
            "settings": current(),
            # They go by how the printer is reached.
            "supported_extensions": sorted(links.printed_extensions()),
            "restart_needed": _restart_needed(),
            "can_restart": _can_restart(),
            "ask_which_printer": _ask_which_printer(),
        }
    )


@settings_api.route("/settings", methods=["GET"])
def show() -> Response:
    return _shown()


@settings_api.route("/settings", methods=["POST"])
def save() -> Response:
    given = request.get_json(silent=True)
    if isinstance(given, dict) and "printer_link" in given:
        # What Meepearl speaks to is not to be chosen from afar.
        if not provenance.is_local(request.remote_addr):
            return make_response(
                jsonify(provenance.local_only("Changing how to reach the printer")), 403
            )
    try:
        if isinstance(given, dict) and "octoprint_enabled" in given:
            # Its port is opened and shut with it, and at home alone.
            raise NotASetting("applications are switched on and off at /api/apps")
        change(given)
    except NotASetting as error:
        body = {
            "code": "setting_not_valid",
            "title": "Setting Not Taken",
            "description": f"Nothing was changed: {error}.",
        }
        return make_response(jsonify(body), 400)
    except state.WriteFailed as error:
        logger.error("Could not write to the state directory: %s", error)
        return make_response(jsonify(state.NOT_WRITTEN), 500)
    except OSError as error:
        # What is kept cannot be read just now: nothing was written.
        logger.warning("What is kept cannot be read just now (%s)", error)
        return make_response(jsonify(auth._unavailable()), 503)
    logger.warning("Settings were changed from %s", request.remote_addr)
    if "printer_link" in given:
        # What was known is of another printer.
        printer_access.forget_printer()
    waiting = _waiting_for_restart()
    if waiting:
        # Names only: the values are not told.
        logger.warning(
            "Meepearl goes on running with the old value of %s until it restarts",
            ", ".join(waiting),
        )
    return _shown()


@settings_api.route("/restart", methods=["POST"])
def restart() -> Response:
    if not _can_restart():
        body = {
            "code": "restart_not_available",
            "title": "Restart By Hand",
            "description": "Meepearl is not run as a service here, so nothing "
            "would start it again: restart it the way it was started.",
        }
        return make_response(jsonify(body), 409)
    _stop_soon()
    return jsonify({"success": True})
