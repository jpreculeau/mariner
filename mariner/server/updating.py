"""The update of Meepearl, asked for from its page.

Nothing is installed from here. The program that does it runs as root, in a
service of its own (`dist/scripts/update`), and takes nothing from this one: it
finds the newer version and checks its signature by itself. Meepearl starts that
service, says whether the printer is at rest when the service asks, and holds
prints back until it is over. Started again on the new version, it says so.
"""

import json
import logging
import subprocess
import threading
import time
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from flask import Blueprint, Response, jsonify, make_response, request

from mariner import config
from mariner.exceptions import MarinerException
from mariner.server import heating, printer_access, provenance, sending, state, waiting

logger: logging.Logger = logging.getLogger(__name__)

PROGRAM = Path("/usr/lib/mariner3d/update")
KEYS = Path("/usr/lib/mariner3d/update-keys")
# Written by the service, for this to read.
TOLD = Path("/var/lib/mariner3d-update/state")
# Where the service looks for what Meepearl answers, and nowhere else.
ANSWERED_IN = Path("/var/lib/mariner")
SERVICE = "mariner3d-update.service"
RESUMES = "mariner3d-update-resume.service"
_ANSWERED_AS = "update-answer"

# What the service says of itself while it is at work.
UNDER_WAY = ("looking", "fetching", "asking", "installing", "checking", "undoing")
LOOK_EVERY_SECS: float = 1.0
# The service gives up by itself well before.
LONGEST_SECS: float = 2 * 3600.0
# Started, it says so at once: past this, it did not start.
STARTS_WITHIN_SECS: float = 30.0
# A service that is stopped says nothing of it: it is looked at now and then.
AT_WORK_EVERY_SECS: float = 15.0
_CHECK_SECS = 120
_COMMAND_SECS = 15


class Refused(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


_lock = threading.Lock()
_looking = threading.Lock()


def is_possible() -> bool:
    """Whether this Meepearl came with the program, and a key to check with,
    and is heard by the service."""
    return (
        PROGRAM.is_file()
        and any(KEYS.glob("*.pem"))
        and Path(config.get_state_directory()).resolve() == ANSWERED_IN.resolve()
    )


def told() -> Dict[str, str]:
    """What the service last said, or nothing."""
    try:
        said = json.loads(TOLD.read_bytes())
    except (OSError, ValueError):
        return {}
    if not isinstance(said, dict):
        return {}
    return {key: str(said.get(key, "")) for key in ("phase", "version", "asked")}


def _is_at_work() -> bool:
    """Whether a service is there to go on with what was last said. A power cut
    leaves its last word behind it."""
    try:
        done = subprocess.run(
            ["systemctl", "is-active", SERVICE, RESUMES],
            capture_output=True,
            timeout=_COMMAND_SECS,
        )
    except (OSError, subprocess.TimeoutExpired):
        return True
    said = done.stdout.decode("ascii", "replace").split()
    return not said or any(
        one in ("active", "activating", "deactivating", "reloading") for one in said
    )


def why_not_now() -> Optional[str]:
    """What keeps an update from being made now, if anything does."""
    if waiting.shown()["waiting"] is not None or sending.path_under_way():
        return "update_print_waiting"
    if printer_access.plate_is_moving():
        return "update_plate_moving"
    if printer_access.robot_is_working():
        return "update_robot_at_work"
    if heating.in_use() and heating.is_wanted():
        return "update_heater_on"
    if printer_access.file_just_started() is not None:
        return "update_printing"
    try:
        status, _ = printer_access.read_status()
    except MarinerException:
        return "update_printer_silent"
    if printer_access.is_printing(status):
        return "update_printing"
    if not printer_access.is_confirmed_idle(status):
        return "update_printer_silent"
    return None


def ask() -> None:
    """Have Meepearl updated. Raises Refused, and then nothing was begun."""
    if not is_possible():
        raise Refused("update_not_possible")
    with _lock:
        # No print can begin between the look and the hold.
        with printer_access.no_print_begins():
            if printer_access.held_back():
                raise Refused("update_under_way")
            why_not = why_not_now()
            if why_not is not None:
                raise Refused(why_not)
            printer_access.hold_back(True)
        try:
            before = _written()
            _start_service()
        except BaseException:
            printer_access.hold_back(False)
            raise
        threading.Thread(
            target=_see_through, args=(before,), name="updating", daemon=True
        ).start()


def _written() -> Optional[Tuple[int, int]]:
    try:
        found = TOLD.stat()
    except OSError:
        return None
    return (found.st_mtime_ns, found.st_ino)


def _start_service() -> None:
    command = ["systemctl", "--no-ask-password", "--no-block", "start", SERVICE]
    try:
        done = subprocess.run(command, capture_output=True, timeout=_COMMAND_SECS)
    except (OSError, subprocess.TimeoutExpired) as error:
        logger.warning("The update was not started: %s", type(error).__name__)
        raise Refused("update_not_started") from error
    if done.returncode != 0:
        logger.warning("The update was not started: %r", done.stderr[:500])
        raise Refused("update_not_started")


def _see_through(before: Optional[Tuple[int, int]]) -> None:
    """Answer the service until it is over; then prints may begin again."""
    began = looked = time.monotonic()
    answered = ""
    try:
        while time.monotonic() - began < LONGEST_SECS:
            if _written() == before:
                if time.monotonic() - began > STARTS_WITHIN_SECS:
                    logger.warning("The update did not begin")
                    return
            else:
                said = told()
                if said.get("phase") not in UNDER_WAY:
                    return
                if time.monotonic() - looked > AT_WORK_EVERY_SECS:
                    if not _is_at_work():
                        logger.warning("The update stopped in the middle")
                        return
                    looked = time.monotonic()
                if said["phase"] == "asking" and said["asked"] != answered:
                    if why_not_now() is None:
                        answered = said["asked"]
                        _answer("rest", answered)
            time.sleep(LOOK_EVERY_SECS)
    except Exception as error:
        logger.warning("The update was not followed: %s", type(error).__name__)
    finally:
        printer_access.hold_back(False)


def _answer(word: str, asked: str) -> None:
    with state.keeping():
        state.write(_ANSWERED_AS, f"{word} {asked}".encode())


def take_up() -> None:
    """Before it serves: an update that restarted Meepearl is not over, and no
    print may begin until it is."""
    if told().get("phase") in UNDER_WAY and _is_at_work():
        printer_access.hold_back(True)
        threading.Thread(
            target=_see_through, args=(None,), name="updating", daemon=True
        ).start()


def say_up() -> None:
    """Once it serves: tell a service that waits for it that Meepearl is up."""
    said = told()
    if said.get("phase") == "checking" and said["asked"]:
        try:
            _answer("up", said["asked"])
        except OSError as error:
            logger.warning("Could not say that Meepearl is up: %s", error)


def look() -> Optional[str]:
    """The newer version there is, if there is one. Raises Refused."""
    if not is_possible():
        raise Refused("update_not_possible")
    # One at a time: those that wait would each keep the page from answering.
    if not _looking.acquire(blocking=False):
        raise Refused("update_looking")
    try:
        done = subprocess.run(
            [str(PROGRAM), "check"], capture_output=True, timeout=_CHECK_SECS
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise Refused("update_unreachable") from error
    finally:
        _looking.release()
    said = done.stdout.decode("ascii", "replace").strip()
    if done.returncode == 0 and said == "none":
        return None
    word, _, version = said.partition(" ")
    if done.returncode == 0 and word == "available" and version:
        return version
    logger.warning("No newer version could be looked for: %s", said[:100])
    raise Refused("update_untrusted" if said == "untrusted" else "update_unreachable")


updating_api = Blueprint("updating", __name__, url_prefix="/api/update")

_REFUSALS = [
    {
        "code": "update_local_only",
        "title": "Not Updated",
        "description": "Meepearl can only be updated from the local network.",
    },
    {
        "code": "update_not_possible",
        "title": "Not Updated",
        "description": "This Meepearl cannot be updated from its page.",
    },
    {
        "code": "update_under_way",
        "title": "Not Updated",
        "description": "Meepearl is being updated. Wait until it is over.",
    },
    {
        "code": "update_printing",
        "title": "Not Updated",
        "description": "The printer is printing. Update Meepearl once it is over.",
    },
    {
        "code": "update_print_waiting",
        "title": "Not Updated",
        "description": "A print is waiting to start. Update Meepearl once that print "
        "is over, or give it up on the home page.",
    },
    {
        "code": "update_plate_moving",
        "title": "Not Updated",
        "description": "The plate is moving. Update Meepearl once it is over, or "
        "stop it, on the home page.",
    },
    {
        "code": "update_robot_at_work",
        "title": "Not Updated",
        "description": "A robot is at work at the printer. Update Meepearl once it "
        "is done.",
    },
    {
        "code": "update_heater_on",
        "title": "Not Updated",
        "description": "The heater is on. Switch it off, then update Meepearl.",
    },
    {
        "code": "update_printer_silent",
        "title": "Not Updated",
        "description": "The printer does not say that it is at rest. Check that "
        "it is switched on, then try again.",
    },
    {
        "code": "update_not_started",
        "title": "Not Updated",
        "description": "The computer Meepearl runs on did not start the update.",
    },
    {
        "code": "update_looking",
        "title": "Not Looked For",
        "description": "Meepearl is already looking for a newer version. Wait a "
        "moment, then try again.",
    },
    {
        "code": "update_unreachable",
        "title": "Not Updated",
        "description": "Meepearl could not look for newer versions. Check that the "
        "computer it runs on can reach the Internet.",
    },
    {
        "code": "update_untrusted",
        "title": "Not Updated",
        "description": "What was found is not signed by the makers of Meepearl. "
        "Nothing was installed.",
    },
]


def refusal(code: str) -> Response:
    [said] = [one for one in _REFUSALS if one["code"] == code]
    status = 403 if code == "update_local_only" else 409
    return make_response(jsonify(said), status)


def _shown() -> Dict[str, Any]:
    said = told()
    phase = said.get("phase", "")
    under_way = printer_access.held_back()
    if phase in UNDER_WAY and not under_way:
        under_way = _is_at_work()
        if not under_way:
            changed = phase in ("installing", "checking", "undoing")
            # Marked: it goes on at the next start.
            phase = "interrupted" if changed else "failed"
    return {
        "possible": is_possible(),
        "under_way": under_way,
        "phase": phase or None,
        "version": said.get("version") or None,
    }


@updating_api.route("", methods=["GET"])
def show() -> Response:
    return jsonify(_shown())


@updating_api.route("/check", methods=["POST"])
def check() -> Response:
    if not provenance.is_local(request.remote_addr):
        return refusal("update_local_only")
    try:
        return jsonify({"available": look()})
    except Refused as error:
        return refusal(error.code)


@updating_api.route("/install", methods=["POST"])
def install() -> Response:
    if not provenance.is_local(request.remote_addr):
        return refusal("update_local_only")
    try:
        ask()
    except Refused as error:
        return refusal(error.code)
    return jsonify(_shown())
