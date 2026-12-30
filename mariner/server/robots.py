"""Asking other machines for something at the printer, and waiting until it is
done: one that opens the lid, one that takes the plate off. Optional, and off
to begin with.

Each is a script of Home Assistant, or something that answers at an address of
the local network. It is only ever Meepearl that asks: a machine is asked for
something, then asked whether it is done, so that nobody can say it in its
place.

While one works no print begins from here, the plate does not move, and no
other is asked for anything. That goes on after a machine that does not say it
is done, until somebody has gone to see. Meepearl cannot stop a machine: that is
for its own switch.

One is asked for something because somebody pressed its button, or some time
after a print that went to its end, where that was set up. That is kept in
memory alone: a Meepearl that starts again asks for nothing.
"""

import http.client
import json
import logging
import re
import secrets
import threading
import time
from collections import deque
from typing import Any, Deque, Dict, List, Mapping, NamedTuple, Optional, Tuple
from urllib.parse import urlsplit

from flask import Blueprint, Response, jsonify, make_response, request

from mariner import config
from mariner.printer import has_control_character
from mariner.server import home_assistant, plate, printer_access, state
from mariner.server.home_assistant import Event
from mariner.server.outgoing import (
    Problem,
    all_within,
    connect,
    connection_to,
    host_of,
)
from mariner.server.plate import Refused
from mariner.server.providers.sdcp import history

logger: logging.Logger = logging.getLogger(__name__)

_KEPT_AS = "robots.json"
_ID: "re.Pattern[str]" = re.compile(r"[0-9a-f]{8}")
AT_MOST = 6
# In minutes: how long one may take, and how long after a print it is asked.
LONGEST_WORK = 60
LONGEST_AFTER = 240
_LONGEST = {"name": 40, "target": 200, "key": 1000}

LOOK_EVERY_SECS: float = 2.0
AGAIN_AFTER_SECS: float = 60.0
_TIMEOUT_SECS = 10.0
_LONGEST_ANSWER = 4096


class NotValid(ValueError):
    """A setting that cannot be used. Its words never repeat the key."""


class ChangedMeanwhile(Exception):
    """What is to be changed is not what is kept any more."""


# One machine, as it is set up: see ``_checked``.
Robot = Mapping[str, Any]


# -- what is kept -------------------------------------------------------------


def _target(text: str) -> str:
    """*text* as a script of Home Assistant, or as an address."""
    if home_assistant.is_script(text):
        return text
    refused = NotValid(
        "what is asked is a script like script.open_lid, or an address like "
        "http://192.168.1.30/lid"
    )
    try:
        parts = urlsplit(text)
        host, port = host_of(parts), parts.port
    except ValueError:
        raise refused from None
    if parts.scheme not in ("http", "https") or "@" in parts.netloc:
        raise refused
    if "?" in text or "#" in text or not text.isascii() or " " in text:
        raise refused
    at = f"{parts.scheme}://{host}" + ("" if port is None else f":{port}")
    return at + (parts.path or "/")


def _text(given: Mapping[str, Any], name: str) -> str:
    text = given[name]
    if not isinstance(text, str) or has_control_character(text):
        raise NotValid(f"{name} is text, on one line")
    text = text.strip()
    if len(text) > _LONGEST[name]:
        raise NotValid(f"{name} is too long")
    return text


def _checked(given: Any) -> Dict[str, Any]:
    if not isinstance(given, dict) or set(given) != {
        "id",
        "name",
        "target",
        "key",
        "minutes",
        "after",
    }:
        raise NotValid("each robot has a name, a target, a key and two times")
    known, name = given["id"], _text(given, "name")
    if not isinstance(known, str) or not name:
        raise NotValid("each robot needs a name")
    key = _text(given, "key")
    if not key.isascii():
        raise NotValid("the key is made of plain letters, digits and signs")
    target = _target(_text(given, "target"))
    if len(target) > _LONGEST["target"]:
        # With the "/" it was given: else it could not be read back.
        raise NotValid("target is too long")
    for what, least, most in (
        ("minutes", 1, LONGEST_WORK),
        ("after", 1, LONGEST_AFTER),
    ):
        value = given[what]
        if value is None and what == "after":
            # Only when its button is pressed.
            continue
        if type(value) is not int or not least <= value <= most:
            raise NotValid(f"{what} is from {least} to {most}")
    return {
        "id": known,
        "name": name,
        "target": target,
        "key": key,
        "minutes": given["minutes"],
        "after": given["after"],
    }


def _held() -> List[Robot]:
    """The machines that are set up; none if that cannot be read. OSError when
    it cannot be read just now."""
    raw = None if state.is_makeshift() else state.read(_KEPT_AS)
    if raw is None:
        return []
    try:
        held = json.loads(raw)
        if not isinstance(held, list):
            raise ValueError("not a list")
        return [_checked(one) for one in held[:AT_MOST]]
    except ValueError:
        logger.warning("The machines that were set up cannot be read: none is asked")
        return []


_change_lock = threading.Lock()


def _as_shown() -> List[Dict[str, Any]]:
    """The machines that are set up, without their keys."""
    return [
        {
            **{what: one[what] for what in one if what != "key"},
            "key_set": bool(one["key"]),
        }
        for one in _held()
    ]


def saved() -> List[Dict[str, Any]]:
    """What a backup holds of this: all but the keys."""
    return _as_shown()


def restored(given: Any) -> Tuple[List[Robot], bool]:
    """What to keep of what ``saved`` gave, and whether a key is to be typed
    again: the one that is kept stays for the same robot. One without its key is
    no longer called after the prints."""
    now = {(one["id"], one["target"]): one["key"] for one in _held()}
    kept: List[Robot] = []
    is_missing = False
    for one in given:
        # Never a key that a file brings.
        one = {**one, "key": ""}
        had_one = one.pop("key_set")
        robot = _checked(one)
        if not isinstance(had_one, bool) or not _ID.fullmatch(robot["id"]):
            raise NotValid("each robot has an id, and key_set is true or false")
        robot["key"] = now.get((robot["id"], robot["target"]), "")
        if had_one and not robot["key"]:
            is_missing = True
            # It is not asked to move until somebody saw to it.
            robot["after"] = None
        kept.append(robot)
    for what in ("id", "name"):
        if len({one[what] for one in kept}) < len(kept):
            raise NotValid("each robot has a name of its own")
    if len(kept) > AT_MOST:
        raise NotValid(f"there are {AT_MOST} robots at most")
    return kept, is_missing


def is_set_up_anew() -> None:
    """None that was to come is asked at a time that nobody expects."""
    _news.append(None)
    _woken.set()


def change(given: Any, instead_of: Any) -> None:
    """Keep these machines and no others, *instead_of* those that were shown."""
    if not isinstance(given, list) or len(given) > AT_MOST:
        raise NotValid(f"send a list of {AT_MOST} robots at most")
    with _change_lock:
        if instead_of != _as_shown():
            # Else one that was taken away from another page would be back.
            raise ChangedMeanwhile
        before = {one["id"]: one for one in _held()}
        after: List[Robot] = []
        for one in given:
            if isinstance(one, dict) and one.get("key") is None:
                # As it was, but never sent to another address than it was for.
                was = before.get(str(one.get("id")), {})
                is_same = was.get("target") == one.get("target")
                one = {**one, "key": was["key"] if was and is_same else ""}
            now = _checked(one)
            if now["id"] not in before:
                now["id"] = secrets.token_hex(4)
            after.append(now)
        for what in ("id", "name"):
            if len({one[what] for one in after}) < len(after):
                raise NotValid("each robot has a name of its own")
        with state.keeping():
            state.write(_KEPT_AS, json.dumps(after, sort_keys=True).encode("utf-8"))
    is_set_up_anew()


# -- speaking to a machine ----------------------------------------------------

WORKING, DONE = "working", "done"


def _speak(robot: Robot, order: str, asks: bool) -> str:
    """Ask the machine at an address for something, or how it goes. Whether it
    is at work still, or done. Problem if it says neither."""
    parts = urlsplit(robot["target"])
    connection = connection_to(parts, _TIMEOUT_SECS)
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if robot["key"]:
        headers["Authorization"] = f"Bearer {robot['key']}"
    body = json.dumps({"id": order, "name": robot["name"]}).encode("utf-8")
    try:
        connect(connection)
        with all_within(connection, _TIMEOUT_SECS):
            if asks:
                connection.request("POST", parts.path, body, headers)
            else:
                connection.request("GET", f"{parts.path}?id={order}", None, headers)
            response = connection.getresponse()
            status, said = response.status, response.read(_LONGEST_ANSWER)
    except (OSError, http.client.HTTPException):
        raise Problem("no_answer") from None
    finally:
        connection.close()
    if status in (401, 403):
        raise Problem("refused", again=asks)
    if not 200 <= status < 300:
        raise Problem("failed")
    try:
        answer = json.loads(said)
        # Not what it says of something it was asked for before.
        now = answer["state"] if answer["id"] == order else None
    except (ValueError, TypeError, KeyError, RecursionError):
        now = None
    if now == "failed":
        raise Problem("failed")
    if now not in (WORKING, DONE):
        raise Problem("not_understood")
    return str(now)


def _script(robot: Robot) -> Dict[str, Any]:
    """How the script is, and when it last ran, by Home Assistant."""
    try:
        held = home_assistant.set_up()
    except OSError:
        # Its settings cannot be read just now.
        raise Problem("no_answer") from None
    if not held["enabled"]:
        raise Problem("no_home_assistant")
    said = home_assistant.read(held, robot["target"])
    attributes = said.get("attributes")
    ran = attributes.get("last_triggered") if isinstance(attributes, dict) else None
    if said["state"] not in ("on", "off"):
        # Home Assistant has it no more, or cannot run it.
        raise Problem("unknown_target")
    return {"held": held, "is_on": said["state"] == "on", "ran": ran}


# By Home Assistant, before it does anything.
_TURNED_AWAY = ("token_refused", "unknown_target", "certificate", "not_secured")
# The rest is about Home Assistant itself, not about the robot.
_SAID_AS_IT_IS = (
    "token_refused",
    "unknown_target",
    "no_home_assistant",
    "at_work_already",
)


class _Order:
    """Something a machine is asked for."""

    def __init__(self, robot: Robot, by_itself: bool) -> None:
        self.id: str = secrets.token_hex(8)
        self.robot: Robot = robot
        # Asked after a print: nobody is there to see that it did not begin.
        self.by_itself: bool = by_itself
        self.late_at: float = time.monotonic() + 60 * robot["minutes"]
        # Once it is not known how it goes: why somebody has to go and see.
        self.why: Optional[str] = None
        self.seen_to = threading.Event()
        # Of a script: when it ran before this, and as it runs for this.
        self._ran: Optional[object] = None
        self._runs: Optional[object] = None
        # Home Assistant was away: as it starts again, it stops its scripts.
        self._in_doubt = False

    def ask(self) -> str:
        if not home_assistant.is_script(self.robot["target"]):
            return _speak(self.robot, self.id, asks=True)
        begun = False
        try:
            now = _script(self.robot)
            if now["is_on"]:
                # Asked again it would do nothing, and be done with something else.
                raise Problem("at_work_already")
            self._ran, begun = now["ran"], True
            home_assistant.act(now["held"], "script.turn_on", self.robot["target"])
        except Problem as problem:
            code = problem.code
            if begun and not problem.again and code not in _TURNED_AWAY:
                raise
            # Only looked at, or turned away: nothing was begun.
            raise Problem(
                code if code in _SAID_AS_IT_IS else "home_assistant_failed", again=True
            ) from None
        return WORKING

    def look(self) -> str:
        if not home_assistant.is_script(self.robot["target"]):
            return _speak(self.robot, self.id, asks=False)
        try:
            now = _script(self.robot)
        except Problem:
            # What became of the script is not said, whatever the answer was.
            self._in_doubt = True
            raise Problem("no_answer") from None
        if now["is_on"]:
            if now["ran"] == self._runs:
                self._in_doubt = False
            elif self._runs is None or not self._in_doubt:
                self._runs = now["ran"]
            return WORKING
        if self._in_doubt or now["ran"] == self._ran:
            # Cut short, perhaps; or Home Assistant took the order and did not
            # run it.
            raise Problem("failed")
        return DONE


class _Ended(NamedTuple):
    id: str
    name: str
    # None once it is done.
    why: Optional[str]


_lock = threading.Lock()
_current: Optional[_Order] = None
_ended: Optional[_Ended] = None
# What happens to prints, for ``_After``; None calls off what is to come.
_news: "Deque[Optional[Tuple[Event, str]]]" = deque(maxlen=20)
_woken = threading.Event()


def _carry_out(order: _Order) -> Optional[str]:
    """Have it done. Why it was not, where nothing can have been begun; if it
    may have been, it is waited for until somebody has gone to see."""
    try:
        said = order.ask()
    except Problem as problem:
        if problem.again or problem.code in ("certificate", "not_secured"):
            return problem.code
        return _wait_for_somebody(order, problem.code)
    answers = True
    while said != DONE:
        if order.seen_to.wait(LOOK_EVERY_SECS):
            return None
        if time.monotonic() >= order.late_at:
            return _wait_for_somebody(order, "late" if answers else "no_answer")
        try:
            said, answers = order.look(), True
        except Problem as problem:
            if problem.code in ("failed", "refused", "not_understood"):
                return _wait_for_somebody(order, problem.code)
            # For a moment, perhaps: it works all the same.
            answers = False
    return None


def _tell(robot: Robot) -> None:
    # Told where others have a file: what comes before a "/" would be left out.
    home_assistant.tell(Event.ROBOT_NOT_DONE, robot["name"].replace("/", "-"))


def _wait_for_somebody(order: _Order, why: str) -> None:
    order.why = why
    logger.warning("A machine does not say that it is done: %s", why)
    _tell(order.robot)
    order.seen_to.wait()


def _run(order: _Order) -> None:
    global _current, _ended
    why: Optional[str] = "failed"
    try:
        why = _carry_out(order)
    except Exception as error:
        # Its kind alone, as wherever the key is at hand.
        logger.warning("A machine was not seen to: %s", type(error).__name__)
        _wait_for_somebody(order, "failed")
        why = None
    finally:
        with _lock:
            _current = None
            _ended = _Ended(order.id, order.robot["name"], why)
            printer_access.robot_works(False)
        if why is not None and order.by_itself:
            _tell(order.robot)
        if why is not None or order.why is not None:
            # The next one counts on what this one did.
            _news.append(None)
        _woken.set()
    logger.info("The machine is no longer waited for: %s", why or "done")


def begin(wanted: object, by_itself: bool = False) -> None:
    """Ask the machine of that id."""
    global _current, _ended
    robot = next((one for one in _held() if one["id"] == wanted), None)
    if robot is None:
        raise Refused("robot_unknown")
    with _lock:
        if _current is not None:
            raise Refused("robot_at_work")
        # No print begins between this look and the order.
        with printer_access.no_print_begins():
            if printer_access.plate_is_moving():
                raise Refused("plate_moving")
            if (why := plate.why_not_now()) is not None:
                raise Refused("robot_not_ready" if why == "plate_not_ready" else why)
            order = _Order(robot, by_itself)
            printer_access.robot_works(True)
        _current, _ended = order, None
        if not by_itself:
            # Somebody is there, and sees to it by hand. The print is over, even
            # where its end has yet to be told: that takes a few looks more.
            _news.append((Event.PRINT_ENDED, ""))
        try:
            threading.Thread(
                target=_run, args=(order,), name="robot", daemon=True
            ).start()
        except BaseException:
            _current = None
            printer_access.robot_works(False)
            raise
    logger.info("A machine is asked for something: %r", robot["name"])


def seen_to(wanted: object) -> None:
    """Somebody went to see the machine, or read how it ended."""
    global _ended
    with _lock:
        if _current is not None and _current.id == wanted:
            if _current.why is None:
                raise Refused("robot_at_work")
            _current.seen_to.set()
        elif _ended is not None and _ended.id == wanted:
            _ended = None
        else:
            raise Refused("robot_over")


# -- after a print ------------------------------------------------------------


def note_event(event: Event, file: str) -> None:
    """What happens, for ``_After``. Never waits nor fails."""
    if event in (Event.PRINT_STARTED, *_ENDS):
        _news.append((event, file.rsplit("/", 1)[-1]))
        _woken.set()


_ENDS: Tuple[Event, ...] = (
    Event.PRINT_FINISHED,
    Event.PRINT_STOPPED,
    Event.PRINT_ENDED,
)


def _was_seen() -> bool:
    """Whether the print that has just been told to be over is only just so.
    Of one that ended while the printer was silent, it is told once it answers
    again: hours later, perhaps with somebody in front of it. Nor does what a
    page or a slicer happens to see count where prints are not followed."""
    recorder = history.recorder() if config.get_follow_enabled() else None
    return recorder is not None and recorder.store.last_end_was_seen()


class _After:
    """Those that follow a print, one after the other. Of one thread alone."""

    def __init__(self) -> None:
        # The print that was seen to begin: the end of another may be old news.
        self.printing: Optional[str] = None
        self.over_at: Optional[float] = None
        self.asked: List[str] = []

    def take_in(self) -> None:
        while _news:
            news = _news.popleft()
            self.over_at = None
            if news is None:
                continue
            event, file = news
            is_known = event is Event.PRINT_FINISHED and file == self.printing
            if is_known and _was_seen():
                self.over_at, self.asked = time.monotonic(), []
            self.printing = file if event is Event.PRINT_STARTED else None

    def next(self) -> Optional[float]:
        """Ask the next one, if it is time. How long until there is something
        to look at again; None if something has to happen first."""
        global _ended
        self.take_in()
        over_at = self.over_at
        if over_at is None or _current is not None:
            return None
        try:
            held = _held()
        except OSError:
            # Not just now: read again a little later.
            return AGAIN_AFTER_SECS
        to_come = [
            one
            for one in held
            if one["after"] is not None and one["id"] not in self.asked
        ]
        if not to_come:
            self.over_at = None
            return None
        # In the order they are in, none before its time.
        robot = to_come[0]
        left = over_at + 60 * robot["after"] - time.monotonic()
        if left > 0:
            return left
        self.asked.append(robot["id"])
        try:
            begin(robot["id"], by_itself=True)
        except Exception as error:
            code = error.code if isinstance(error, Refused) else "failed"
            self.over_at = None
            if code == "robot_at_work":
                # Somebody has just asked one by hand: that calls it off.
                return None
            with _lock:
                _ended = _Ended(secrets.token_hex(8), robot["name"], code)
            logger.warning("A machine is not asked after the print: %s", code)
            _tell(robot)
        return None

    def go_on_for_ever(self) -> None:
        while True:
            left: Optional[float] = None
            _woken.clear()
            try:
                left = self.next()
            except Exception as error:
                self.over_at = None
                logger.warning(
                    "The machines were not seen to: %s", type(error).__name__
                )
            _woken.wait(left)


def start() -> None:
    home_assistant.heard_by(note_event)
    threading.Thread(target=_After().go_on_for_ever, name="robots", daemon=True).start()


def forget() -> None:
    """As if Meepearl had just started. For tests."""
    global _current, _ended
    _current = _ended = None
    _news.clear()
    _woken.clear()
    printer_access.robot_works(False)


# -- the page -----------------------------------------------------------------

robots_api = Blueprint("robots", __name__, url_prefix="/api/robots")
robots_api.register_error_handler(OSError, home_assistant.out_of_reach)

_REFUSALS = [
    {
        "code": "robot_not_ready",
        "title": "Robot Not Asked",
        "description": "The printer does not say that it is at rest: the robot "
        "was asked for nothing. Check that the printer is on and idle, and try "
        "again in a moment.",
    },
    {
        "code": "robot_unknown",
        "title": "No Such Robot",
        "description": "This robot is no longer set up. Reload the page.",
    },
    {
        "code": "robots_changed",
        "title": "Changed Meanwhile",
        "description": "Nothing was changed: the robots were changed from "
        "another page in the meantime. Try again.",
    },
    {
        "code": "robot_over",
        "title": "Nothing to Wait For",
        "description": "Meepearl is no longer waiting for this robot.",
    },
]


def refusal(code: str) -> Response:
    for said in _REFUSALS:
        if said["code"] == code:
            return make_response(jsonify(said), 409)
    return plate.refusal(code)


def shown() -> Dict[str, Any]:
    order, ended = _current, _ended
    return {
        "robots": [{"id": one["id"], "name": one["name"]} for one in _held()],
        # What works, or no longer says how it goes: then "why".
        "working": (
            None
            if order is None
            else {"id": order.id, "name": order.robot["name"], "why": order.why}
        ),
        # Why one was not asked; somebody who went to see knows of the rest.
        "ended": None if ended is None or ended.why is None else ended._asdict(),
    }


def _wanted() -> object:
    asked = request.get_json(silent=True)
    return asked.get("id") if isinstance(asked, dict) else None


@robots_api.route("", methods=["GET"])
def show() -> Response:
    return jsonify(shown())


@robots_api.route("", methods=["POST"])
def ask_one() -> Response:
    try:
        begin(_wanted())
    except Refused as error:
        return refusal(error.code)
    return jsonify(shown())


@robots_api.route("/seen", methods=["POST"])
def say_seen() -> Response:
    try:
        seen_to(_wanted())
    except Refused as error:
        return refusal(error.code)
    return jsonify(shown())


def _settings() -> Response:
    return jsonify(
        {
            "robots": _as_shown(),
            "home_assistant": bool(home_assistant.set_up()["enabled"]),
            "prints_followed": config.get_follow_enabled()
            and config.get_sdcp_history_enabled(),
        }
    )


@robots_api.route("/settings", methods=["GET"])
def show_settings() -> Response:
    return _settings()


@robots_api.route("/settings", methods=["POST"])
def save_settings() -> Response:
    asked = request.get_json(silent=True)
    if not isinstance(asked, dict):
        asked = {}
    try:
        change(asked.get("robots"), asked.get("instead_of"))
    except ChangedMeanwhile:
        return refusal("robots_changed")
    except NotValid as error:
        body = {
            "code": "robots_not_valid",
            "title": "Not Taken",
            "description": f"Nothing was changed: {error}.",
        }
        return make_response(jsonify(body), 400)
    logger.warning("The machines were changed from %s", request.remote_addr)
    return _settings()
