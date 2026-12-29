"""Telling an MQTT broker how prints go. Optional, and off to begin with.

For whoever does not have Home Assistant, or would rather not give Meepearl a
token of it: openHAB, Node-RED, Matterbridge and Home Assistant itself all
listen to a broker. Meepearl says there what the printer is doing and what
happens; it listens to nothing, so that nobody on the broker can have the
printer do anything.

As with Home Assistant (see ``home_assistant``), whatever happens here never
holds a print up, the password is neither shown nor logged, and nothing is sent
in the clear outside of the local network.
"""

import contextlib
import json
import logging
import math
import os
import re
import secrets
import signal
import socket
import ssl
import threading
import time
from collections import deque
from typing import Any, Deque, Dict, List, Mapping, NamedTuple, Optional, Tuple
from urllib.parse import urlsplit

import paho.mqtt.client as paho
from flask import Blueprint, Response, jsonify, make_response, request
from paho.mqtt.enums import CallbackAPIVersion

from mariner import config
from mariner.printer import has_control_character
from mariner.server import home_assistant, homekit, how_it_goes, state
from mariner.server.outgoing import Problem, host_of, is_near
from mariner.server.own_version import own_version

logger: logging.Logger = logging.getLogger(__name__)

_KEPT_AS = "mqtt.json"
_NOTHING: Dict[str, Any] = {
    "enabled": False,
    "host": "",
    "port": 1883,
    "secured": False,
    "user": "",
    "password": "",
    # What the names of all that is told begin with.
    "topic": "meepearl",
    # Whether to have Home Assistant make a device of it by itself.
    "discovery": True,
    # Whether to have Matterbridge make sensors of it, for Matter.
    "matterbridge": False,
    "language": "en",
    # Tells this Meepearl from another one, once and for all.
    "id": "",
}
_FLAGS = ("enabled", "secured", "discovery", "matterbridge")
_TOPIC: "re.Pattern[str]" = re.compile(r"[A-Za-z0-9_-]+(/[A-Za-z0-9_-]+)*")
_ID: "re.Pattern[str]" = re.compile(r"[0-9a-f]{12}")
_LONGEST = {"host": 200, "user": 200, "password": 1000, "topic": 100}

# How long the broker is given to answer, and how often there is a look at
# whether something changed.
TIMEOUT_SECS: float = 10.0
EVERY_SECS: float = 1.0
# Also how long a secured connection may take to be made.
KEEP_ALIVE_SECS = 15
# What happened longer ago than this is not told any more.
NEWS_SECS: float = 300.0
LEAVE_SECS: float = 2.0
# After it could not be spoken to: twice as long each time.
AGAIN_AFTER_SECS: float = 5.0
AGAIN_AT_MOST_SECS: float = 300.0

Held = Dict[str, Any]


class NotValid(ValueError):
    """A setting that cannot be used. Its words never repeat the password."""


# -- what is kept -------------------------------------------------------------


def _host(given: str) -> str:
    try:
        parts = urlsplit(f"mqtt://{given}")
        host = host_of(parts) if given else ""
        if given and (parts.port is not None or "@" in given or parts.netloc != given):
            raise ValueError("more than a host")
    except ValueError:
        raise NotValid(
            "the broker is a name or an address alone, like 192.168.1.20"
        ) from None
    return host


def _checked(given: Mapping[str, Any]) -> Dict[str, Any]:
    kept: Dict[str, Any] = {}
    for name, value in given.items():
        if name not in _NOTHING or name == "id":
            raise NotValid("there is no such setting")
        if name in _FLAGS:
            if not isinstance(value, bool):
                raise NotValid(f"{name} is true or false")
        elif name == "port":
            if type(value) is not int or not 1 <= value <= 65535:
                raise NotValid("port is from 1 to 65535")
        elif not isinstance(value, str):
            raise NotValid("what is typed in is text")
        elif name == "language":
            if value not in _WORDS:
                raise NotValid("the language is en or fr")
        else:
            # A password can begin or end with a space.
            value = value if name == "password" else value.strip()
            if (
                len(value) > _LONGEST[name]
                or has_control_character(value)
                # Half of a character, which cannot be sent.
                or any("\ud800" <= one <= "\udfff" for one in value)
            ):
                raise NotValid(f"the {name} cannot be used")
            if name == "host":
                value = _host(value)
            if name == "topic" and not _TOPIC.fullmatch(value):
                raise NotValid(
                    "the topic is made of letters, digits, _ and -, with / between"
                )
        kept[name] = value
    return kept


def _held() -> Held:
    """What is set up; nothing if it cannot be used. OSError when it cannot
    be read just now."""
    raw = None if state.is_makeshift() else state.read(_KEPT_AS)
    if raw is None:
        return dict(_NOTHING)
    try:
        held = json.loads(raw)
        if not isinstance(held, dict):
            raise ValueError("not an object")
        known = held.pop("id", "")
        if not isinstance(known, str) or not _ID.fullmatch(known):
            raise ValueError("no identity")
        return {**_NOTHING, **_checked(held), "id": known}
    except ValueError:
        logger.warning("What was set up for MQTT cannot be read: it is off")
        return dict(_NOTHING)


def _check_whole(held: Held) -> None:
    if held["enabled"] and not held["host"]:
        raise NotValid("the address of the broker is needed")
    if held["password"] and not held["user"]:
        raise NotValid("a password goes with a user")


def saved() -> Dict[str, Any]:
    """What a backup holds of this: all but the password."""
    held = _held()
    return {**held, "password": "", "password_set": bool(held["password"])}


def restored(given: Any) -> Tuple[Held, bool]:
    """What to keep of what ``saved`` gave, and whether the password is to be
    typed again: the one that is kept stays for the same broker and user.
    Without it, this is off."""
    given = dict(given)
    known, had_one = given.pop("id"), given.pop("password_set")
    if not isinstance(had_one, bool):
        raise NotValid("password_set is true or false")
    if known != "" and not (isinstance(known, str) and _ID.fullmatch(known)):
        raise NotValid("this is no identity")
    held = {**_NOTHING, **_checked({**given, "password": ""}), "id": known}
    now = _held()
    if all(held[name] == now[name] for name in ("host", "port", "secured", "user")):
        held["password"] = now["password"]
    _check_whole(held)
    is_missing = had_one and not held["password"]
    if is_missing:
        held["enabled"] = False
    held["id"] = known or now["id"] or secrets.token_hex(6)
    return held, is_missing


_change_lock = threading.Lock()


def is_set_up_anew() -> None:
    """Have the thread that speaks to the broker go by what is kept now."""
    global _last
    _last = None
    _changed.set()


def change(given: Any) -> None:
    """Keep the changes in *given*, all of them or none."""
    if not isinstance(given, dict) or not given:
        raise NotValid("send the settings to change in a JSON object")
    changes = _checked(given)
    with _change_lock:
        before = _held()
        after = {**before, **changes, "id": before["id"] or secrets.token_hex(6)}
        moved = any(after[name] != before[name] for name in ("host", "port", "secured"))
        if moved and "password" not in changes:
            # Given for the other broker: it is not sent to this one.
            after["password"] = ""
        _check_whole(after)
        with state.keeping():
            state.write(_KEPT_AS, json.dumps(after, sort_keys=True).encode("utf-8"))
    is_set_up_anew()


# -- speaking to the broker ---------------------------------------------------


def _where(held: Held) -> List[str]:
    """Where to connect to: in the clear, addresses of the local network.

    Looked for here, and not left to the client: a name could lead somewhere
    else by the time it asks, and it says who it is as soon as it is there.
    """
    host = held["host"].strip("[]")
    if held["secured"]:
        return [host]
    try:
        found = socket.getaddrinfo(host, held["port"], type=socket.SOCK_STREAM)
    except (OSError, UnicodeError):
        raise Problem("unreachable") from None
    near = [str(there[0]) for *_, there in found if is_near(str(there[0]))]
    if not near:
        raise Problem("not_secured")
    return near


class _Happened(NamedTuple):
    at: float
    event: str
    file: str


class _Talk:
    """One conversation with the broker, all of it in the thread that has it."""

    def __init__(self, held: Held, of: str = "") -> None:
        self.held = held
        self._answer: Optional[str] = None
        self._lost = False
        # What the broker has yet to say that it has.
        self.unheard: Dict[int, Optional[_Happened]] = {}
        self.client: paho.Client = paho.Client(
            CallbackAPIVersion.VERSION2, client_id=f"meepearl-{held['id']}{of}"
        )
        self.client.connect_timeout = TIMEOUT_SECS
        self.client.on_connect = self._answered
        self.client.on_disconnect = self._cut
        self.client.on_publish = self._taken
        if held["user"]:
            self.client.username_pw_set(held["user"], held["password"] or None)
        if held["secured"]:
            self.client.tls_set()

    def _answered(self, _c: Any, _u: Any, _f: Any, reason: Any, _p: Any) -> None:
        self._answer = "refused" if reason.is_failure else ""

    def _cut(self, *_: Any) -> None:
        self._lost = True

    def _taken(self, _c: Any, _u: Any, number: int, *_: Any) -> None:
        happened = self.unheard.pop(number, None)
        with _events_lock:
            if happened in _events:
                _events.remove(happened)

    def topic(self, last: str) -> str:
        return f"{self.held['topic']}/{last}"

    def begin(self, tells: bool = False) -> None:
        """Have the broker take this in, or say with a Problem why not."""
        if tells:
            # Said by the broker, once nothing comes from here any more.
            self.client.will_set(self.topic("availability"), "offline", 1, True)
        why: Optional[str] = None
        for address in _where(self.held):
            why = self._reach(address)
            if why is None:
                break
        if why is not None:
            raise Problem(why)
        until = time.monotonic() + TIMEOUT_SECS
        while self._answer is None:
            if time.monotonic() >= until:
                raise Problem("no_answer")
            try:
                self.go_on(0.2)
            except Problem:
                # It took the call and hung up, as a secured port does when it
                # is spoken to in the clear.
                raise Problem("no_answer") from None
        if self._answer:
            raise Problem(self._answer)

    def _reach(self, address: str) -> Optional[str]:
        """Connect to *address*; else why not."""
        try:
            self.client.connect(address, self.held["port"], KEEP_ALIVE_SECS)
        except ssl.SSLCertVerificationError:
            # Before the others: it is one of each.
            return "certificate"
        except (OSError, ValueError) as error:
            # Reached, but not by something that speaks as was asked.
            is_there = isinstance(
                error, (ssl.SSLError, ConnectionResetError, BrokenPipeError)
            ) or "handshake" in str(error)
            return "no_answer" if is_there else "unreachable"
        # The address before this one may have cut it short.
        self._lost = False
        return None

    def go_on(self, secs: float) -> None:
        """Take in and send what there is, for *secs*."""
        try:
            result = self.client.loop(secs)
        except (OSError, ValueError):
            # It connects again by itself, to speak an older MQTT.
            raise Problem("unreachable") from None
        if self._answer:
            return
        if self._lost or result != paho.MQTT_ERR_SUCCESS:
            raise Problem("unreachable")

    def say(
        self,
        topic: str,
        words: str,
        kept: bool = False,
        happened: Optional[_Happened] = None,
    ) -> None:
        said = self.client.publish(topic, words, qos=1, retain=kept)
        self.unheard[said.mid] = happened

    def end(self) -> None:
        """Take leave, once what was said is through."""
        until = time.monotonic() + LEAVE_SECS
        try:
            while self.unheard and time.monotonic() < until:
                self.go_on(0.1)
        except Problem:
            pass
        # Told so, the broker does not say in our name that we are gone.
        self.client.disconnect()
        self.client.loop(0.1)
        # They hold each other: let go, its sockets are closed at once.
        client = self.client
        client.on_connect = client.on_disconnect = client.on_publish = None


# -- what is said -------------------------------------------------------------

_WORDS: Dict[str, Dict[str, str]] = {
    "en": {
        "state": "State",
        "file": "File",
        "progress": "Progress",
        "layer": "Layer",
        "layers": "Layers",
        "minutes_left": "Time left",
        "ends_at": "End",
        "waiting": "Print waiting",
        "starts_at": "Start",
        "event": "Event",
    },
    "fr": {
        "state": "État",
        "file": "Fichier",
        "progress": "Avancement",
        "layer": "Couche",
        "layers": "Couches",
        "minutes_left": "Temps restant",
        "ends_at": "Fin",
        "waiting": "Impression en attente",
        "starts_at": "Départ",
        "event": "Événement",
    },
}
_AS: Dict[str, Dict[str, Any]] = {
    "state": {"device_class": "enum", "options": list(how_it_goes.STATES)},
    "file": {"icon": "mdi:file-outline"},
    "progress": {"unit_of_measurement": "%", "icon": "mdi:progress-clock"},
    "layer": {"icon": "mdi:layers"},
    "layers": {"icon": "mdi:layers-triple"},
    "minutes_left": {"device_class": "duration", "unit_of_measurement": "min"},
    "ends_at": {"device_class": "timestamp"},
    "waiting": {"icon": "mdi:timer-sand"},
    "starts_at": {"device_class": "timestamp"},
}


def _discovery_topic(held: Held) -> str:
    return f"homeassistant/device/meepearl_{held['id']}/config"


def _device(held: Held) -> Dict[str, Any]:
    """What Home Assistant makes a device of, by itself."""
    words, topic = _WORDS[held["language"]], held["topic"]
    unique = f"meepearl_{held['id']}"
    profile = config.get_printer_profile() or {}
    device = {
        "identifiers": [unique],
        "name": config.get_printer_display_name() or "Meepearl",
        "manufacturer": profile.get("brand"),
        "model": profile.get("model"),
    }
    components: Dict[str, Any] = {
        name: {
            "platform": "sensor",
            "unique_id": f"{unique}_{name}",
            "name": words[name],
            "state_topic": f"{topic}/state",
            "value_template": f"{{{{ value_json.{name} }}}}",
            **more,
        }
        for name, more in _AS.items()
    }
    components["event"] = {
        "platform": "event",
        "unique_id": f"{unique}_event",
        "name": words["event"],
        "state_topic": f"{topic}/event",
        "event_types": [event.value for event in home_assistant.Event],
    }
    return {
        "device": {name: value for name, value in device.items() if value},
        "origin": {
            "name": "Meepearl",
            "sw_version": own_version(),
            "support_url": "https://github.com/jpreculeau/meepearl",
        },
        "availability_topic": f"{topic}/availability",
        "components": components,
    }


# What Matter knows a device by is no longer.
_MATTER_NAME_AT_MOST_BYTES = 32
# How long Matterbridge may take to make a sensor, deaf to its state meanwhile.
MADE_WITHIN_SECS: float = 5.0


def _cut(words: str, room: int = _MATTER_NAME_AT_MOST_BYTES) -> str:
    return words.encode(errors="ignore")[: max(room, 0)].decode(errors="ignore").strip()


def _sensors(held: Held) -> List[Tuple[str, str]]:
    """The topic and the name of what Matterbridge makes a sensor of. The
    plugin matterbridge-mqtt listens there unless it is told otherwise."""
    return [
        (f"matterbridge/meepearl_{held['id']}_{which}", name)
        for which, name in homekit.WORDS[held["language"]].items()
    ]


def _whose(printer: str, room: int, held: Held) -> str:
    """The name of the printer, in *room* bytes. Matterbridge refuses a second
    sensor of the same name: where the end is cut off, what tells this
    Meepearl from another one stands for it."""
    if len(printer.encode(errors="ignore")) <= room:
        return _cut(printer, room)
    end = held["id"][-4:]
    return f"{_cut(printer, room - len(end) - 1)} {end}"


def _described(held: Held) -> Dict[str, str]:
    """What Matterbridge makes the sensors of, by topic."""
    profile = config.get_printer_profile() or {}
    printer = config.get_printer_display_name() or ""
    devices: Dict[str, str] = {}
    for topic, name in _sensors(held):
        room = _MATTER_NAME_AT_MOST_BYTES - len(f"{name} ()".encode())
        whose = _whose(printer, room, held)
        about = {
            "nodeLabel": f"{name} ({whose})" if whose else name,
            "serialNumber": topic.partition("/")[2],
            "vendorName": profile.get("brand") or "Meepearl",
            "productName": profile.get("model") or "Meepearl",
            "softwareVersionString": own_version(),
        }
        device = {
            "deviceTypes": ["OccupancySensor"],
            "clusters": {
                "BridgedDeviceBasicInformation": {
                    what: _cut(words) for what, words in about.items()
                }
            },
        }
        devices[f"{topic}/config/root"] = json.dumps(device)
    return devices


def _tell_sensors(talk: _Talk, shown: Tuple[Optional[bool], Optional[bool]]) -> None:
    """None for what is not known: Matter has a word for that, and the sensor
    does not go off, which would tell of the end of a print."""
    for (topic, _), is_on in zip(_sensors(talk.held), shown):
        now: Dict[str, Any] = {
            "BridgedDeviceBasicInformation": {"reachable": is_on is not None}
        }
        if is_on is not None:
            now["OccupancySensing"] = {"occupancy": {"occupied": is_on}}
        talk.say(f"{topic}/state/root", json.dumps(now), kept=True)


def _tell_all(talk: _Talk) -> None:
    """Say how it goes, until something else is set up. Problem if cut off."""
    global _last, _left_there
    held = talk.held
    _left_there = held
    _last = {"at": int(time.time()), "problem": None}
    talk.say(talk.topic("availability"), "online", kept=True)
    device: Optional[Dict[str, Any]] = None
    said: Optional[Dict[str, Any]] = None
    described: Dict[str, str] = {}
    sensors: Optional[homekit.Shown] = None
    made_at = time.monotonic() + MADE_WITHIN_SECS
    while not _changed.is_set():
        if held["discovery"] and device != _device(held):
            # The printer can be given another name meanwhile.
            device = _device(held)
            talk.say(_discovery_topic(held), json.dumps(device), kept=True)
        if held["matterbridge"] and described != (devices := _described(held)):
            for topic, words in devices.items():
                talk.say(topic, words, kept=True)
            described = devices
        now = how_it_goes.now()
        if now is not None and now != said:
            talk.say(talk.topic("state"), json.dumps(now), kept=True)
            said = now
        if time.monotonic() >= made_at:
            sensors, made_at = None, math.inf
        if held["matterbridge"] and sensors != (shown := homekit.shown()):
            _tell_sensors(talk, shown)
            sensors = shown
        _tell_events(talk)
        talk.go_on(EVERY_SECS)
    # The broker does not say it for who takes leave, and what comes next may
    # not work.
    talk.say(talk.topic("availability"), "offline", kept=True)
    if held["matterbridge"]:
        _tell_sensors(talk, (None, None))


def _tell_events(talk: _Talk) -> None:
    with _events_lock:
        while _events and time.monotonic() - _events[0].at > NEWS_SECS:
            # Said now, it would pass for something that happens now.
            _events.popleft()
        told = list(_events)
    for one in told:
        # Each stays there until the broker has it, whatever is cut off.
        if one not in talk.unheard.values():
            words = {"event_type": one.event, "file": one.file or None}
            talk.say(talk.topic("event"), json.dumps(words), happened=one)


def _withdraw(after: Held) -> None:
    """Leave nothing on a broker that what is set up now does not keep up.

    Tried once: a broker that is gone for good is not to hold up the next.
    """
    global _left_there
    held = _left_there
    if held is None:
        return
    same_place = after["enabled"] and all(
        after[name] == held[name] for name in ("host", "port")
    )
    topics: List[str] = []
    if not (same_place and after["topic"] == held["topic"]):
        topics = [f"{held['topic']}/{last}" for last in ("availability", "state")]
    # Put back from a backup, it may be known by another name.
    same_name = same_place and after["id"] == held["id"]
    if held["discovery"] and not (same_name and after["discovery"]):
        topics.append(_discovery_topic(held))
    if held["matterbridge"] and not (same_name and after["matterbridge"]):
        topics += [
            f"{topic}/{what}/root"
            for topic, _ in _sensors(held)
            for what in ("config", "state")
        ]
    if not topics:
        return
    _left_there = None
    why: Optional[str] = None
    talk = _Talk(held)
    try:
        talk.begin()
        for topic in topics:
            talk.say(topic, "", kept=True)
    except Problem as problem:
        why = problem.code
    finally:
        talk.end()
    if why is None and talk.unheard:
        why = "no_answer"
    if why is not None:
        logger.warning("Something is left on the MQTT broker: %s", why)


# -- without holding anybody up -----------------------------------------------

# What happened, for the broker; if nobody listens, the oldest goes first.
_events: Deque[_Happened] = deque(maxlen=50)
_events_lock = threading.Lock()
_changed = threading.Event()
# Meepearl is being stopped: nothing more is begun.
_leaving = threading.Event()
_last: Optional[Dict[str, Any]] = None
# What was set up when something was last said, which stays on the broker.
_left_there: Optional[Held] = None


def note_event(event: home_assistant.Event, file: str) -> None:
    """Have *event* told later, by another thread. Never waits nor fails."""
    name = file.rsplit("/", 1)[-1]
    with _events_lock:
        _events.append(_Happened(time.monotonic(), event.value, name))


def _once() -> None:
    """Speak to the broker for as long as it goes."""
    _changed.clear()
    if _leaving.is_set():
        return
    held = _held()
    if _left_there != held:
        _withdraw(held)
    if not held["enabled"]:
        _changed.wait()
        return
    talk = _Talk(held)
    try:
        talk.begin(tells=True)
        _tell_all(talk)
    finally:
        talk.end()


class _Tries:
    """One conversation after another, further and further apart as they fail."""

    def __init__(self) -> None:
        self.wait: float = AGAIN_AFTER_SECS
        self.said: Optional[str] = None

    def one_more(self) -> None:
        global _last
        began = time.monotonic()
        try:
            _once()
            self.wait, self.said = AGAIN_AFTER_SECS, None
            return
        except Exception as error:
            # Its kind alone, as wherever the password is at hand; and once.
            why = error.code if isinstance(error, Problem) else type(error).__name__
        if time.monotonic() - began > AGAIN_AT_MOST_SECS:
            # It had gone well. Not so of a broker that takes the call and
            # hangs up each time.
            self.wait, self.said = AGAIN_AFTER_SECS, None
        if why != self.said:
            logger.warning("The MQTT broker is not told how prints go: %s", why)
            self.said = why
        _last = {"at": int(time.time()), "problem": why}
        self.wait = (
            AGAIN_AFTER_SECS
            if _changed.wait(self.wait)
            else min(2 * self.wait, AGAIN_AT_MOST_SECS)
        )


def _take_up() -> None:
    """What was set up before Meepearl was stopped may still be told of."""
    global _left_there
    try:
        held = _held()
    except OSError:
        return
    if held["enabled"]:
        _left_there = held


def _go_on_for_ever() -> None:
    _take_up()
    tries = _Tries()
    while not _leaving.is_set():
        tries.one_more()
    # What was put back from a backup is taken up by the next start, which
    # knows nothing of what was said before.
    with contextlib.suppress(OSError):
        _withdraw(_held())


def start() -> None:
    """Tell the broker, if there is one, for as long as Meepearl runs."""
    home_assistant.heard_by(note_event)
    thread: threading.Thread = threading.Thread(
        target=_go_on_for_ever, name="mqtt", daemon=True
    )
    thread.start()
    # Stopped by the system, or by hand with Ctrl-C. What does not stop Meepearl,
    # as Ctrl-C where a script runs it in the background, is left alone.
    before: Dict[int, Any] = {
        asked: handler
        for asked in (signal.SIGTERM, signal.SIGINT)
        if (handler := signal.getsignal(asked)) is not signal.SIG_IGN
    }

    def stop(asked: int, _: Any) -> None:
        """Take leave, then stop as without this. The broker says in our name
        that Meepearl is gone, but not that of the sensors: it has one word to
        say for each who talks to it."""
        _leaving.set()
        _changed.set()
        thread.join(EVERY_SECS + LEAVE_SECS + 1)
        for one, handler in before.items():
            signal.signal(one, handler)
        os.kill(os.getpid(), asked)

    for one in before:
        signal.signal(one, stop)


def forget() -> None:
    """As if Meepearl had just been started. For tests."""
    global _last, _left_there
    _last = _left_there = None
    _changed.clear()
    _leaving.clear()
    _events.clear()


# -- the page -----------------------------------------------------------------

mqtt_api = Blueprint("mqtt", __name__, url_prefix="/api/mqtt")
mqtt_api.register_error_handler(OSError, home_assistant.out_of_reach)


def _not_valid(why: str) -> Response:
    body = {
        "code": "mqtt_not_valid",
        "title": "Not Taken",
        "description": f"Nothing was changed: {why}.",
    }
    return make_response(jsonify(body), 400)


def _shown() -> Response:
    held = _held()
    told = {name: held[name] for name in _NOTHING if name not in ("password", "id")}
    return jsonify(
        {
            **told,
            "password_set": bool(held["password"]),
            "prints_followed": config.get_follow_enabled()
            and config.get_sdcp_history_enabled(),
            "last": _last,
        }
    )


@mqtt_api.route("", methods=["GET"])
def show() -> Response:
    return _shown()


@mqtt_api.route("", methods=["POST"])
def save() -> Response:
    try:
        change(request.get_json(silent=True))
    except NotValid as error:
        return _not_valid(str(error))
    logger.warning("The link to MQTT was changed from %s", request.remote_addr)
    return _shown()


@mqtt_api.route("/test", methods=["POST"])
def try_it() -> Response:
    """Have the broker take us in, and say what is wrong. Nothing is told."""
    held = _held()
    if not held["host"]:
        return _not_valid("the address of the broker is needed")
    problem = None
    talk = _Talk(held, "-trial")
    try:
        talk.begin()
    except Problem as found:
        problem = found.code
    finally:
        talk.end()
    return jsonify({"problem": problem})
