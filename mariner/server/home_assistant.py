"""Telling Home Assistant how prints go. Optional, and off to begin with.

Meepearl speaks to the REST API of Home Assistant, with a long-lived access
token its owner makes for it: nothing to install on either side, where MQTT
asks for a broker. It calls an action that notifies, when somebody has
something to do, and a script that is told of everything, for automations;
``thermometer``, ``heating`` and ``fan`` go through here as well.
Events are not fired on Home Assistant's own bus: that is kept for
administrators, and the token is better one of an account that is not.

Whatever happens here never holds a print up: ``tell`` leaves the event in a
short queue, and a thread of its own sends it. Meepearl asks nothing of Home
Assistant that a print depends on.

The token is kept with the rest of what Meepearl keeps (see ``state``), and is
neither shown, nor logged, nor sent to another address than the one it was
given for.
"""

import http.client
import json
import logging
import math
import queue
import re
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from enum import Enum
from time import sleep
from typing import (
    Any,
    Callable,
    Dict,
    Generic,
    Iterator,
    List,
    Mapping,
    Optional,
    Tuple,
    TypeVar,
)
from urllib.parse import quote, urlsplit

from flask import Blueprint, Response, jsonify, make_response, request

from mariner import config
from mariner.printer import has_control_character
from mariner.server import auth, profiles, state
from mariner.server.outgoing import (
    Problem,
    all_within,
    connect,
    connection_to,
    host_of,
)

logger: logging.Logger = logging.getLogger(__name__)


class Event(Enum):
    """What happens, under the name the script is given."""

    FILE_RECEIVED = "file_received"
    # Something may be wrong with it: see ``arrival``.
    FILE_TO_SEE = "file_to_see"
    PRINT_STARTED = "print_started"
    # After waiting to be warm, or for its time: see ``waiting``.
    PRINT_LAUNCHED = "print_launched"
    PRINT_NOT_LAUNCHED = "print_not_launched"
    PRINT_FINISHED = "print_finished"
    PRINT_STOPPED = "print_stopped"
    # Over, without Meepearl having seen how.
    PRINT_ENDED = "print_ended"
    CHECK_PAUSE = "check_pause"
    CHECK_MISSED = "check_missed"
    # By a camera, and not for sure: see ``growth``.
    PRINT_NOT_GROWING = "print_not_growing"
    PRINTER_SILENT = "printer_silent"
    # Of this computer, in a print: see ``supply``.
    UNDER_VOLTAGE = "under_voltage"
    HEATER_NOT_OFF = "heater_not_off"
    FAN_NOT_ON = "fan_not_on"
    # The file is the name of the robot: see ``robots``.
    ROBOT_NOT_DONE = "robot_not_done"


# Only what asks somebody to do something is notified; {} is the file.
_MESSAGES: Dict[str, Dict[Event, str]] = {
    "en": {
        Event.FILE_TO_SEE: "a file that arrived is to be looked at before it is "
        "printed, {}. Meepearl says why.",
        Event.PRINT_LAUNCHED: "the print that waited has begun, {}.",
        Event.PRINT_NOT_LAUNCHED: "a print was not started, {}. Meepearl says why.",
        Event.PRINT_FINISHED: "print finished, {}. It can be taken off the plate.",
        Event.PRINT_STOPPED: "the print stopped before its end, {}. "
        "Go and see the printer.",
        Event.CHECK_PAUSE: "print paused, {}. Go and see that it holds on the "
        "plate, then resume it or stop it.",
        Event.CHECK_MISSED: "the print did not pause for its hold on the plate to "
        "be checked, and goes on, {}. Go and see it if you can.",
        Event.PRINT_NOT_GROWING: "the camera sees nothing growing under the plate "
        "any more, {}. The print goes on. Go and see it.",
        Event.PRINTER_SILENT: "the printer no longer answers in the middle of a "
        "print, {}. Go and see it.",
        Event.UNDER_VOLTAGE: "the power supply of Meepearl's computer weakened "
        "during a print, {}. The print can fail. Leave it to its end, then see to "
        "the supply.",
        Event.HEATER_NOT_OFF: "the heater was asked to switch off, and does not "
        "say that it did. Go and see it.",
        Event.FAN_NOT_ON: "the fan was asked to switch on, and does not say that "
        "it did. Go and see it.",
        Event.ROBOT_NOT_DONE: "a robot did not do what it was to do at the "
        "printer, or does not say that it did, {}. Go and see it.",
    },
    "fr": {
        Event.FILE_TO_SEE: "un fichier reçu est à regarder avant de l'imprimer, "
        "{}. Meepearl dit pourquoi.",
        Event.PRINT_LAUNCHED: "l'impression qui attendait a commencé, {}.",
        Event.PRINT_NOT_LAUNCHED: "une impression n'a pas été lancée, {}. "
        "Meepearl dit pourquoi.",
        Event.PRINT_FINISHED: "impression terminée, {}. "
        "Elle peut être retirée du plateau.",
        Event.PRINT_STOPPED: "l'impression s'est arrêtée avant la fin, {}. "
        "Allez voir l'imprimante.",
        Event.CHECK_PAUSE: "impression en pause, {}. Allez voir si elle tient sur "
        "le plateau, puis reprenez-la ou arrêtez-la.",
        Event.CHECK_MISSED: "l'impression ne s'est pas mise en pause pour vérifier "
        "son accroche au plateau, et continue, {}. Allez la voir si vous le pouvez.",
        Event.PRINT_NOT_GROWING: "la caméra ne voit plus rien grandir sous le "
        "plateau, {}. L'impression continue. Allez la voir.",
        Event.PRINTER_SILENT: "l'imprimante ne répond plus en pleine impression, "
        "{}. Allez la voir.",
        Event.UNDER_VOLTAGE: "l'alimentation de l'ordinateur de Meepearl a faibli "
        "pendant une impression, {}. L'impression peut échouer. Laissez-la finir, "
        "puis voyez l'alimentation.",
        Event.HEATER_NOT_OFF: "le chauffage a reçu l'ordre de s'éteindre, et ne "
        "dit pas l'avoir fait. Allez le voir.",
        Event.FAN_NOT_ON: "la ventilation a reçu l'ordre de s'allumer, et ne dit "
        "pas l'avoir fait. Allez la voir.",
        Event.ROBOT_NOT_DONE: "un robot n'a pas fait ce qu'il devait faire à "
        "l'imprimante, ou ne dit pas l'avoir fait, {}. Allez le voir.",
    },
}
_TRIAL = {
    "en": "this is a trial. Messages will come here when there is something to do.",
    "fr": "ceci est un essai. Les messages arriveront ici quand il y aura "
    "quelque chose à faire.",
}
_FILE_CHARS = 120

_KEPT_AS = "home_assistant.json"
# What is set up, whole: see ``_NOTHING``.
Held = Mapping[str, Any]
_NOTHING: Dict[str, Any] = {
    "enabled": False,
    "address": "",
    "token": "",
    "notify": "",
    "script": "",
    "sensor": "",
    "heater": "",
    "heater_timer": "",
    "heat_on_file": False,
    "heat_wait_minutes": 60,
    # Whether a print waits for it to be warm enough: see ``waiting``.
    "wait_warm": False,
    "warm_from": 22,
    "warm_to": 35,
    "warm_minutes": 5,
    "fan": "",
    "fan_timer": "",
    "fan_minutes": 30,
    "light": "",
    "light_follows": False,
    "light_resin": False,
    "language": "en",
}
# The settings that are a number, of minutes or of degrees Celsius: the least,
# and the most.
_NUMBERS = {
    "heat_wait_minutes": (5, 240),
    "fan_minutes": (5, 240),
    "warm_from": (10, 40),
    "warm_to": (15, 50),
    "warm_minutes": (1, 30),
}
_USUAL_PORT = 8123
_LONGEST_ADDRESS = 200
# As a header carries it: nothing in it can end the line.
_TOKEN: re.Pattern[str] = re.compile(r"[A-Za-z0-9._~+/=-]{1,2000}")
# The kinds of entity each setting may name.
_KINDS = {
    "notify": ("notify",),
    "script": ("script",),
    "sensor": ("sensor",),
    "heater": ("switch",),
    "heater_timer": ("timer",),
    "fan": ("switch", "fan"),
    "fan_timer": ("timer",),
    "light": ("light", "switch"),
}


def _names(setting: str, text: str) -> bool:
    """Whether *text* is the name of an entity that *setting* may be."""
    kind, _, name = text.partition(".")
    return kind in _KINDS[setting] and bool(re.fullmatch(r"[a-z0-9_]{1,200}", name))


def is_script(text: str) -> bool:
    return _names("script", text)


def is_fan(text: str) -> bool:
    return _names("fan", text)


# For each step of a request: connecting, sending, being answered.
_TIMEOUT_SECS = 10.0
# Waits before trying again, when nothing can have been done.
AGAIN_AFTER_SECS: Tuple[float, ...] = (10.0, 60.0)
HELD_AT_MOST = 50
# Of an answer that is read: what a sensor says takes a few hundred bytes.
_LONGEST_ANSWER: int = 64 * 1024


class NotValid(ValueError):
    """A setting that cannot be used. Its words never repeat the token."""


# -- what is kept -------------------------------------------------------------


def _address(given: str) -> str:
    """*given* as it is kept: scheme, host and port, and nothing else."""
    refused = NotValid(
        "the address is like http://homeassistant.local:8123, with nothing after "
        "the port"
    )
    text = given.strip()
    if not text:
        return ""
    if len(text) > _LONGEST_ADDRESS or has_control_character(text):
        raise refused
    bare = "://" not in text
    try:
        parts = urlsplit(f"http://{text}" if bare else text)
        host, port = host_of(parts), parts.port
    except ValueError:
        raise refused from None
    if (
        parts.scheme not in ("http", "https")
        or "@" in parts.netloc
        or parts.path not in ("", "/")
        or "?" in text
        or "#" in text
    ):
        raise refused
    if bare and port is None:
        port = _USUAL_PORT
    return f"{parts.scheme}://{host}" + ("" if port is None else f":{port}")


def _checked(given: Mapping[str, Any]) -> Dict[str, Any]:
    kept: Dict[str, Any] = {}
    for name, value in given.items():
        if name in (
            "enabled",
            "heat_on_file",
            "wait_warm",
            "light_follows",
            "light_resin",
        ):
            if not isinstance(value, bool):
                raise NotValid(f"{name} is true or false")
            kept[name] = value
            continue
        if name in _NUMBERS:
            least, most = _NUMBERS[name]
            if type(value) is not int or not least <= value <= most:
                raise NotValid(f"{name} is from {least} to {most}")
            kept[name] = value
            continue
        if name not in _NOTHING:
            raise NotValid("there is no such setting")
        if not isinstance(value, str):
            raise NotValid("what is typed in is text")
        text = value.strip()
        if name == "address":
            text = _address(text)
        elif name == "token":
            if text and not _TOKEN.fullmatch(text):
                raise NotValid("this is not a token of Home Assistant")
        elif name == "language":
            if text not in _MESSAGES:
                raise NotValid("the language is en or fr")
        elif text and not _names(name, text):
            begins = " or ".join(f"{kind}." for kind in _KINDS[name])
            raise NotValid(f"the name begins with {begins} and has no space or capital")
        kept[name] = text
    return kept


def _held() -> Dict[str, Any]:
    """What is set up; nothing if it cannot be used. OSError when it cannot
    be read just now."""
    raw = None if state.is_makeshift() else state.read(_KEPT_AS)
    if raw is None:
        return dict(_NOTHING)
    try:
        held = json.loads(raw)
        if not isinstance(held, dict):
            raise ValueError("not an object")
        return {**_NOTHING, **_checked(held)}
    except ValueError:
        logger.warning("What was set up for Home Assistant cannot be read: it is off")
        return dict(_NOTHING)


def a_heater(kept: Optional[bytes]) -> Optional[str]:
    """*kept* as the name of a heater, if it is one."""
    name = (kept or b"").decode("ascii", "replace")
    return name if _names("heater", name) else None


def set_up() -> Held:
    """What is set up, for those who act through here. As ``_held``."""
    return _held()


def _check_whole(held: Held) -> None:
    """Whether what is set up goes together: NotValid if not."""
    if held["enabled"] and not (held["address"] and held["token"]):
        raise NotValid("the address and the token are both needed")
    if held["heater"] and not held["heater_timer"]:
        # Without it, a heater would stay on for as long as Meepearl is off.
        raise NotValid("the heater needs a timer of Home Assistant")
    if held["fan"] and not held["fan_timer"]:
        # Meepearl goes off with the printer: nothing else would stop it.
        raise NotValid("the fan needs a timer of Home Assistant")
    if held["heater"] and held["fan"]:
        if held["heater_timer"] == held["fan_timer"]:
            raise NotValid("the heater and the fan each need a timer of their own")
        if held["heater"] == held["fan"]:
            raise NotValid("the heater and the fan are not the same plug")
    if held["light"] and held["light"] in (held["heater"], held["fan"]):
        # Switched as a light, a heater would stay on with nothing to stop it.
        raise NotValid("the light is not the plug of the heater or of the fan")
    if held["light_follows"] and not held["light"].startswith("light."):
        raise NotValid("only an entity that begins with light. takes colours")
    if held["warm_from"] >= held["warm_to"]:
        raise NotValid("the lowest temperature is below the highest")
    if (
        held["wait_warm"]
        and held["heater"]
        and held["warm_minutes"] >= held["heat_wait_minutes"]
    ):
        raise NotValid("the heater goes off before it was warm for long enough")


def saved() -> Dict[str, Any]:
    """What a backup holds of this: all but the token."""
    held = _held()
    return {**held, "token": "", "token_set": bool(held["token"])}


def restored(given: Any) -> Tuple[Dict[str, Any], bool]:
    """What to keep of what ``saved`` gave, and whether the token is to be typed
    again: the one that is kept stays for the same address. Without it, this
    is off."""
    given = dict(given)
    had_one = given.pop("token_set")
    if not isinstance(had_one, bool):
        raise NotValid("token_set is true or false")
    held = {**_NOTHING, **_checked({**given, "token": ""})}
    now = _held()
    if held["address"] == now["address"]:
        held["token"] = now["token"]
    is_missing = had_one and not held["token"]
    if is_missing:
        held["enabled"] = False
    _check_whole(held)
    return held, is_missing


_change_lock = threading.Lock()


def is_set_up_anew() -> None:
    """It went as it did with what was set up before."""
    global _last
    _last = None


def change(given: Any) -> None:
    """Keep the changes in *given*, all of them or none."""
    if not isinstance(given, dict) or not given:
        raise NotValid("send the settings to change in a JSON object")
    changes = _checked(given)
    with _change_lock:
        before = _held()
        after = {**before, **changes}
        if after["address"] != before["address"] and "token" not in changes:
            # Given for the other address: it is not sent to this one.
            after["token"] = ""
        _check_whole(after)
        with state.keeping():
            state.write(_KEPT_AS, json.dumps(after, sort_keys=True).encode("utf-8"))
    is_set_up_anew()


# -- speaking to Home Assistant -----------------------------------------------


def _ask(
    held: Held,
    path: str,
    body: Optional[Dict[str, Any]] = None,
    may_be_missing: bool = False,
    wanted: bool = False,
) -> Optional[bytes]:
    """Ask for *path*, or tell it *body*. None if it is not there.

    Of the answer, only the status is read, unless it is *wanted*. No proxy is
    gone through, and no redirection is followed: either would be told the
    token.
    """
    connection = connection_to(urlsplit(held["address"]), _TIMEOUT_SECS)
    try:
        connect(connection)
        with all_within(connection, 2 * _TIMEOUT_SECS):
            connection.request(
                "GET" if body is None else "POST",
                path,
                None if body is None else json.dumps(body).encode("utf-8"),
                {
                    "Authorization": f"Bearer {held['token']}",
                    "Content-Type": "application/json",
                },
            )
            response = connection.getresponse()
            status = response.status
            said = response.read(_LONGEST_ANSWER) if wanted else b""
    except (OSError, http.client.HTTPException):
        # It may have been done all the same: not asked again.
        raise Problem("no_answer") from None
    finally:
        connection.close()
    if status in (200, 201):
        return said
    if status == 404 and may_be_missing:
        return None
    if status in (401, 403):
        raise Problem("token_refused")
    if status in (400, 404):
        raise Problem("unknown_target")
    if status == 503:
        raise Problem("unreachable", again=True)
    raise Problem("failed")


def _exists(held: Held, entity: str) -> bool:
    return _ask(held, f"/api/states/{entity}", may_be_missing=True) is not None


def _said_of(held: Held, entity: str) -> Any:
    """What Home Assistant says of *entity*, as it is: to be checked."""
    said = _ask(held, f"/api/states/{entity}", may_be_missing=True, wanted=True)
    if said is None:
        raise Problem("unknown_target")
    try:
        return json.loads(said)
    except (ValueError, RecursionError):
        return None


def state_of(held: Held, entity: str) -> Optional[str]:
    """The state of *entity*, such as "off"; None if none can be read."""
    known: Optional[str] = read(held, entity)["state"]
    return known


def read(held: Held, entity: str) -> Dict[str, Any]:
    """*entity* as Home Assistant says it is: its "state", None if there is
    none, and all the rest unchecked."""
    said = _said_of(held, entity)
    if not isinstance(said, dict) or not isinstance(said.get("state"), str):
        return {"state": None}
    return said


def history_of(
    held: Held, entity: str, start: float, end: float
) -> List[Tuple[float, str]]:
    """The states of *entity* from *start* to *end*, seconds since 1970, each
    with when it began. Empty where Home Assistant no longer knows."""
    since, until = (
        quote(datetime.fromtimestamp(at, timezone.utc).isoformat())
        for at in (start, end)
    )
    asked = f"filter_entity_id={entity}&end_time={until}"
    path = f"/api/history/period/{since}?{asked}&minimal_response&no_attributes"
    said = _ask(held, path, wanted=True)
    try:
        states = json.loads(said or b"")[0]
        return [
            (datetime.fromisoformat(one["last_changed"]).timestamp(), str(one["state"]))
            for one in states
        ]
    except (ValueError, TypeError, KeyError, IndexError, OverflowError, RecursionError):
        # Nothing that far back, or nothing that can be read.
        return []


def runs_out_at(held: Held, timer: str) -> Optional[float]:
    """When *timer* runs out, in seconds since 1970; None if it is not running."""
    said = _said_of(held, timer)
    try:
        if said["state"] != "active":
            return None
        return datetime.fromisoformat(said["attributes"]["finishes_at"]).timestamp()
    except (ValueError, TypeError, KeyError, OverflowError):
        return None


def act(held: Held, action: str, entity: str, **more: Any) -> None:
    """Have Home Assistant do *action*, such as "switch.turn_off"."""
    path = f"/api/services/{action.replace('.', '/')}"
    _ask(held, path, {"entity_id": entity, **more})


def start_timer(held: Held, timer: str, minutes: int) -> None:
    """Have *timer* run for *minutes* from now, whatever it was doing."""
    lasts = f"{minutes // 60:02}:{minutes % 60:02}:00"
    act(held, "timer.start", timer, duration=lasts)
    # Told of a timer it does not have, Home Assistant says all is well.
    try:
        runs = state_of(held, timer) == "active"
    except Problem as problem:
        if problem.code != "unknown_target":
            raise
        runs = False
    if not runs:
        raise Problem("no_timer")


# A temperature, and its unit.
Reading = Tuple[float, str]


def read_sensor(held: Held) -> Reading:
    """What the sensor says. Problem if that is not a temperature."""
    entity = _said_of(held, held["sensor"])
    try:
        degrees = float(entity["state"])
        unit = entity["attributes"]["unit_of_measurement"]
    except (ValueError, TypeError, KeyError, OverflowError):
        # "unavailable", for one: the sensor may be out of battery.
        raise Problem("no_temperature") from None
    if unit not in ("°C", "°F") or not math.isfinite(degrees) or abs(degrees) > 1000:
        raise Problem("no_temperature")
    # Not "-0.0".
    return (round(degrees, 1) + 0.0, unit)


def temperature() -> Optional[Reading]:
    """What the sensor says now; None if there is none, or it says nothing."""
    held = _held()
    if not (held["enabled"] and held["sensor"]):
        return None
    try:
        return read_sensor(held)
    except Problem as problem:
        logger.info("The temperature was not read: %s", problem.code)
        return None


def _plain(text: str) -> str:
    """*text* on one line, and with no braces: an action of Home Assistant
    may take what is between them for a template to run."""
    return "".join(
        " " if has_control_character(character) or character in "{}" else character
        for character in text
    )


def _notify(held: Held, words: str, file: str = "") -> None:
    colon = "\u00a0: " if held["language"] == "fr" else ": "
    name = _plain(config.get_printer_display_name() or "Meepearl")
    if len(file) > _FILE_CHARS:
        file = file[: _FILE_CHARS - 1] + "…"
    message = name + colon + words.format(file)
    target = held["notify"]
    # Told of an entity it does not have, Home Assistant says all is well.
    if _exists(held, target):
        body = {"entity_id": target, "message": message}
        _ask(held, "/api/services/notify/send_message", body)
    else:
        # The older kind: an action of its own, with no entity.
        action = target.split(".", 1)[1]
        _ask(held, f"/api/services/notify/{action}", {"message": message})


def _run_script(held: Held, event: Event, file: str) -> None:
    if not _exists(held, held["script"]):
        raise Problem("unknown_target")
    _ask(
        held,
        "/api/services/script/turn_on",
        {
            "entity_id": held["script"],
            "variables": {
                "meepearl_event": event.value,
                "meepearl_file": file,
                # What they were called first: scripts there may read them.
                "mariner_event": event.value,
                "mariner_file": file,
            },
        },
    )


# How the last thing sent went, for the page. Replaced whole.
_last: Optional[Dict[str, Any]] = None


# What of it ``note`` put there, and for what.
_noted: Optional[Dict[str, Any]] = None
_noted_for = ""


def note(what: str, problem: str) -> None:
    """Have the page say that something else than telling did not work:
    *what*, such as the heater."""
    global _last, _noted, _noted_for
    _last = _noted = {"at": int(time.time()), "problem": problem}
    _noted_for = what


def clear_note(what: str, but: Optional[str] = None) -> None:
    """*what* works again: the page no longer says that it did not, unless
    what it says is *but*."""
    global _last
    if _noted is None or _last is not _noted or _noted_for != what:
        return
    if _noted["problem"] != but:
        _last = None


def _insist(target: str, do: Callable[[Held], None]) -> Optional[str]:
    """Do it, again if need be, with what is set up by then, unless *target*
    was removed meanwhile. What went wrong."""
    for wait in (*AGAIN_AFTER_SECS, None):
        held = _held()
        if not (held["enabled"] and held[target]):
            return None
        try:
            do(held)
            return None
        except Problem as problem:
            if not problem.again or wait is None:
                return problem.code
        sleep(wait)
    return None


def send(event: Event, file: str, expected: bool = False) -> None:
    """Tell Home Assistant of *event*, if it is to be told. Takes its time.

    *expected*: whoever would be notified brought it about.
    """
    global _last
    held = _held()
    if not held["enabled"]:
        return
    # Without its folder, which only some of those who tell of it give.
    file = _plain(file.rsplit("/", 1)[-1])
    words = None if expected else _MESSAGES[held["language"]].get(event)
    problems: List[Optional[str]] = []
    if held["notify"] and words is not None:
        said = words
        problems.append(_insist("notify", lambda now: _notify(now, said, file)))
    if held["script"]:
        problems.append(_insist("script", lambda now: _run_script(now, event, file)))
    if not problems:
        return
    problem = next((one for one in problems if one is not None), None)
    if problem is not None:
        logger.warning("Home Assistant was not told of %s: %s", event.value, problem)
    _last = {"at": int(time.time()), "problem": problem}


# -- without holding anybody up -----------------------------------------------

_waiting: "queue.Queue[Tuple[Event, str, bool]]" = queue.Queue(HELD_AT_MOST)
_started = False
# Set when a file arrives: see ``heating``.
file_arrived = threading.Event()


# Others who are told of the same, whatever is set up here: see ``mqtt``. None
# of them waits nor fails.
_listeners: List[Callable[[Event, str], None]] = []


def heard_by(listener: Callable[[Event, str], None]) -> None:
    if listener not in _listeners:
        _listeners.append(listener)


def tell(event: Event, file: str, expected: bool = False) -> None:
    """Have Home Assistant told of *event*, later, by another thread.

    Never waits nor fails: this is called in the middle of following a print.
    """
    for listener in _listeners:
        listener(event, file)
    if not _started:
        return
    if event is Event.FILE_RECEIVED:
        file_arrived.set()
    try:
        _waiting.put_nowait((event, file, expected))
    except queue.Full:
        logger.warning("Too much is waiting for Home Assistant: something is not told")


def send_next() -> None:
    event, file, expected = _waiting.get()
    try:
        send(event, file, expected)
    except Exception as error:
        # Its kind alone: what it says could hold the token.
        logger.warning("Could not tell Home Assistant: %s", type(error).__name__)


def _send_all() -> None:
    while True:
        send_next()


def start() -> None:
    """Send what is told, for as long as Meepearl runs."""
    global _started
    _started = True
    threading.Thread(target=_send_all, name="home-assistant", daemon=True).start()


Kept = TypeVar("Kept")


class OneAtATime(Generic[Kept]):
    """Something that both a thread of Meepearl's and the page have a hand in."""

    def __init__(self, make: Callable[[], Kept]) -> None:
        self._make = make
        self._made: Optional[Kept] = None
        self._lock = threading.Lock()

    @contextmanager
    def held(self) -> Iterator[Kept]:
        """It, for whoever asked first. Problem if that takes too long."""
        if not self._lock.acquire(timeout=2 * _TIMEOUT_SECS):
            raise Problem("no_answer")
        try:
            if self._made is None:
                self._made = self._make()
            yield self._made
        finally:
            self._lock.release()

    def known(self) -> Optional[Kept]:
        """It, if it was needed yet: for looking at, without waiting."""
        return self._made

    def forget(self) -> None:
        self._made = None


def look_for_ever(
    what: str,
    look: Callable[[bool], None],
    wait: Callable[[], bool],
    log: logging.Logger,
) -> None:
    """See to *what* again and again: each look is told what *wait* returned."""
    failed: Optional[str] = None
    while True:
        told = wait()
        try:
            look(told)
            failed = None
        except Exception as error:
            # Its kind alone, as wherever the token is at hand; and once.
            why = error.code if isinstance(error, Problem) else type(error).__name__
            if why != failed:
                log.warning("The %s was not seen to: %s", what, why)
                failed = why
            if isinstance(error, Problem):
                note(what, why)


def forget() -> None:
    """As if Meepearl had just been started. For tests."""
    global _last, _started
    _last, _started = None, False
    _listeners.clear()
    file_arrived.clear()
    while not _waiting.empty():
        _waiting.get_nowait()


# -- the page -----------------------------------------------------------------

home_assistant_api = Blueprint(
    "home_assistant", __name__, url_prefix="/api/home_assistant"
)


def _not_valid(why: str) -> Response:
    body = {
        "code": "home_assistant_not_valid",
        "title": "Not Taken",
        "description": f"Nothing was changed: {why}.",
    }
    return make_response(jsonify(body), 400)


def _shown() -> Response:
    held = _held()
    return jsonify(
        {
            "enabled": held["enabled"],
            "address": held["address"],
            "token_set": bool(held["token"]),
            "notify": held["notify"],
            "script": held["script"],
            "sensor": held["sensor"],
            "heater": held["heater"],
            "heater_timer": held["heater_timer"],
            "heat_on_file": held["heat_on_file"],
            "heat_wait_minutes": held["heat_wait_minutes"],
            "wait_warm": held["wait_warm"],
            "warm_from": held["warm_from"],
            "warm_to": held["warm_to"],
            "warm_minutes": held["warm_minutes"],
            "fan": held["fan"],
            "fan_timer": held["fan_timer"],
            "fan_minutes": held["fan_minutes"],
            "light": held["light"],
            "light_follows": held["light_follows"],
            "light_resin": held["light_resin"],
            # Without that, nothing is known of how prints go.
            "prints_followed": config.get_follow_enabled()
            and config.get_sdcp_history_enabled(),
            "last": _last,
            # What the printer has of its own needs nothing of all this.
            "built_in": profiles.built_in(),
        }
    )


@home_assistant_api.errorhandler(OSError)
def out_of_reach(error: OSError) -> Response:
    if isinstance(error, state.WriteFailed):
        logger.error("Could not write to the state directory: %s", error)
        return make_response(jsonify(state.NOT_WRITTEN), 500)
    logger.warning("What is kept cannot be read just now (%s)", error)
    return make_response(jsonify(auth._unavailable()), 503)


@home_assistant_api.route("", methods=["GET"])
def show() -> Response:
    return _shown()


@home_assistant_api.route("", methods=["POST"])
def save() -> Response:
    try:
        change(request.get_json(silent=True))
    except NotValid as error:
        return _not_valid(str(error))
    logger.warning(
        "The link to Home Assistant was changed from %s", request.remote_addr
    )
    return _shown()


@home_assistant_api.route("/test", methods=["POST"])
def try_it() -> Response:
    """Try what is set up, switched on or not, and say what is wrong."""
    held = _held()
    if not (held["address"] and held["token"]):
        return _not_valid("the address and the token are both needed")
    problem, reading = None, None
    try:
        if _ask(held, "/api/", may_be_missing=True) is None:
            # Something else answers there.
            raise Problem("unreachable")
        # Looked for and no more: nothing is run nor switched by a trial.
        for named in ("script", "heater", "heater_timer", "fan", "fan_timer", "light"):
            if held[named] and not _exists(held, held[named]):
                raise Problem("unknown_target")
        if held["notify"]:
            _notify(held, _TRIAL[held["language"]])
        # Last: a sensor out of battery does not keep the message from coming.
        if held["sensor"]:
            reading = read_sensor(held)
    except Problem as found:
        problem = found.code
    read = None if reading is None else {"degrees": reading[0], "unit": reading[1]}
    return jsonify({"problem": problem, "temperature": read})
