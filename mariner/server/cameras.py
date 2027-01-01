"""Pictures of the printer, from one or more cameras. None to begin with.

A camera is one on the ribbon connector of the Pi, or the address of a picture
that another device gives. The pictures are taken by a thread of its own, one
after the other, and only while somebody looks at them: a request is answered
with what there is, and never waits for a camera, as the few threads that
answer requests also serve the slicers and the commands to the printer. Only
the last picture of each is held, in memory, and forgotten once nobody looks.

What follows "?" in an address can hold a password: it is neither shown again
nor logged.
"""

import http.client
import json
import logging
import os
import random
import re
import secrets
import socket
import subprocess
import tempfile
import threading
import time
from contextlib import closing
from pathlib import Path
from typing import Any, Dict, Generator, List, Mapping, NamedTuple, Optional, Tuple
from urllib.parse import urlsplit

from flask import Blueprint, Response, jsonify, make_response, request

from mariner.printer import has_control_character
from mariner.server import auth, state
from mariner.server.outgoing import Problem, connect, connection_to, host_of

logger: logging.Logger = logging.getLogger(__name__)

# What is kept of a camera: "id", "name", "kind", and what goes with its kind.
Camera = Mapping[str, Any]
RIBBON, NETWORK = "ribbon", "network"
MOST_CAMERAS = 4

# A new picture of each at least this often, for as long after somebody looked.
EVERY_SECS = 20.0
LOOKED_WITHIN_SECS = 30.0
# At no set pace: in step with the layers, a plate that goes up and down would
# be at the same place in every picture.
LEAST_SECS = 10.0

_KEPT_AS = "cameras.json"
_LONGEST_NAME = 40
_ID: "re.Pattern[str]" = re.compile(r"[0-9a-f]{8}")
# What usual cameras are asked after "?": anything else there could be a
# password.
_TELLS_NOTHING = ("action=stream", "action=snapshot")
_LONGEST_ADDRESS = 1000
# The connectors of a Pi, counted as its camera tool does.
_NUMBERS = range(4)
_ADDRESS: re.Pattern[str] = re.compile(r"[!-~]+")

_STEP_SECS = 5.0
# For the whole of a picture, however slowly it comes.
_PICTURE_SECS = 15.0
_LARGEST_PICTURE: int = 4 * 1024 * 1024
_JPEG, _JPEG_END = b"\xff\xd8\xff", b"\xff\xd9"
# Wide enough to see a print that fails, and light enough for a Pi Zero.
_WIDTH, _HEIGHT = 1280, 960

_STILL = "rpicam-still"
# Time for the colours and the light to settle.
_SETTLING_MS = 1500
_NOT_FOUND = 127
# The camera tool has the ribbon to itself: a second one would be refused.
_ribbon = threading.Lock()

# One picture after the other: no faster, and no longer.
_NEXT_SECS = 0.5
# Longer than a first layer is exposed, and the lift that follows.
_BURST_SECS = 90.0
# In memory, where the system has such a folder: a burst is dozens of pictures.
_IN_MEMORY = "/dev/shm"


class NotValid(ValueError):
    """A camera that cannot be kept."""


# -- what is kept -------------------------------------------------------------


def _address(given: str) -> str:
    text = given.strip()
    refused = NotValid("the address is like http://camera.local/picture.jpg")
    if len(text) > _LONGEST_ADDRESS or not _ADDRESS.fullmatch(text):
        raise refused
    try:
        parts = urlsplit(text if "://" in text else f"http://{text}")
        host, port = host_of(parts), parts.port
    except ValueError:
        raise refused from None
    if "@" in parts.netloc:
        raise NotValid("the address cannot have a name and a password before the host")
    if parts.scheme not in ("http", "https") or "#" in text:
        raise refused
    at = host if port is None else f"{host}:{port}"
    query = f"?{parts.query}" if parts.query else ""
    return f"{parts.scheme}://{at}{parts.path or '/'}{query}"


def _checked(given: Any) -> Dict[str, Any]:
    """*given* as a camera is kept, but for its id."""
    if not isinstance(given, dict):
        raise NotValid("send the camera in a JSON object")
    name, kind = given.get("name"), given.get("kind")
    if not isinstance(name, str) or not name.strip():
        raise NotValid("the camera needs a name")
    name = name.strip()
    if len(name) > _LONGEST_NAME or has_control_character(name):
        raise NotValid(f"the name has {_LONGEST_NAME} characters at most")
    if kind == NETWORK:
        address = given.get("address")
        if not isinstance(address, str):
            raise NotValid("the camera needs an address")
        return {"name": name, "kind": kind, "address": _address(address)}
    if kind == RIBBON:
        number, upside_down = given.get("number"), given.get("upside_down")
        if type(number) is not int or number not in _NUMBERS:
            raise NotValid(f"the number is from 0 to {_NUMBERS[-1]}")
        if not isinstance(upside_down, bool):
            raise NotValid("upside_down is true or false")
        return {
            "name": name,
            "kind": kind,
            "number": number,
            "upside_down": upside_down,
        }
    raise NotValid(f"the kind is {RIBBON} or {NETWORK}")


_told_unreadable = False


def cameras() -> List[Camera]:
    """The cameras there are; none if what is kept cannot be used. OSError
    when it cannot be read just now."""
    global _told_unreadable
    raw = None if state.is_makeshift() else state.read(_KEPT_AS)
    if raw is None:
        return []
    try:
        kept = json.loads(raw)
        found: List[Camera] = [{**_checked(one), "id": str(one["id"])} for one in kept]
        return found[:MOST_CAMERAS]
    except (ValueError, TypeError, KeyError, RecursionError):
        if not _told_unreadable:
            _told_unreadable = True
            logger.warning("The cameras that were set up cannot be read: there is none")
        return []


_change_lock = threading.Lock()


def _keep(kept: List[Camera]) -> None:
    with state.keeping():
        state.write(_KEPT_AS, json.dumps(kept, sort_keys=True).encode("utf-8"))


def _without_secret(camera: Camera) -> Camera:
    """*camera* as a backup holds it: what follows ``?`` may be a password."""
    address, mark, asked = str(camera.get("address", "")).partition("?")
    if not mark or asked in _TELLS_NOTHING:
        return camera
    return {**camera, "address": address, "address_cut": True}


def saved() -> List[Camera]:
    """What a backup holds of this."""
    return [_without_secret(camera) for camera in cameras()]


def restored(given: Any) -> Tuple[List[Camera], bool]:
    """What to keep of what ``saved`` gave, and whether a camera is to be set
    up again: one whose address was cut stays as it is here, if it is here."""
    now = {
        (camera["id"], _without_secret(camera).get("address")): camera
        for camera in cameras()
    }
    kept: List[Camera] = []
    ids: List[str] = []
    is_missing = False
    for one in given:
        camera = {**_checked(one), "id": one.get("id")}
        if not isinstance(camera["id"], str) or not _ID.fullmatch(camera["id"]):
            raise NotValid("each camera has an id")
        was_cut = one.get("address_cut", False)
        if not isinstance(was_cut, bool) or (was_cut and camera["kind"] != NETWORK):
            raise NotValid("address_cut is true or false, of an address")
        ids.append(camera["id"])
        if was_cut:
            here = now.get((camera["id"], camera["address"]))
            if here is None:
                is_missing = True
                continue
            camera["address"] = here["address"]
        kept.append(camera)
    if len(ids) > MOST_CAMERAS or len(set(ids)) < len(ids):
        raise NotValid(f"there are {MOST_CAMERAS} cameras at most, each with its id")
    return kept, is_missing


def add(given: Any) -> None:
    camera = {**_checked(given), "id": secrets.token_hex(4)}
    with _change_lock:
        kept = cameras()
        if len(kept) >= MOST_CAMERAS:
            raise NotValid(f"there are {MOST_CAMERAS} cameras at most")
        _keep([*kept, camera])


def remove(camera_id: Any) -> bool:
    """Whether there was such a camera."""
    with _change_lock:
        there = cameras()
        left = [camera for camera in there if camera["id"] != camera_id]
        if len(left) == len(there):
            return False
        _keep(left)
        return True


# -- taking a picture ---------------------------------------------------------


class _Deadline:
    """Hangs up after *seconds*, whatever comes meanwhile."""

    def __init__(self, connection: http.client.HTTPConnection, seconds: float) -> None:
        self._connection = connection
        self._line: Optional[socket.socket] = None
        self._over = threading.Event()
        self._clock = threading.Timer(seconds, self._hang_up)
        self._clock.daemon = True

    def __enter__(self) -> "_Deadline":
        self._clock.start()
        return self

    def __exit__(self, *_: object) -> None:
        self._clock.cancel()

    def connected(self) -> None:
        # Kept here: ``http.client`` lets go of it once the answer begins.
        self._line = self._connection.sock
        self.check()

    def check(self) -> None:
        if self._over.is_set():
            raise Problem("no_answer")

    def _hang_up(self) -> None:
        self._over.set()
        # While it connects, the line is still where it was made.
        line = self._line or self._connection.sock
        if line is not None:
            try:
                # On the socket itself, under TLS as well: nothing is said to
                # whoever does not answer.
                socket.socket.shutdown(line, socket.SHUT_RDWR)
            except OSError:
                pass


def _from_network(address: str) -> bytes:
    parts = urlsplit(address)
    connection = connection_to(parts, _STEP_SECS)
    try:
        with _Deadline(connection, _PICTURE_SECS) as deadline:
            connect(connection)
            deadline.connected()
            query = f"?{parts.query}" if parts.query else ""
            connection.request("GET", f"{parts.path}{query}")
            response = connection.getresponse()
            if response.status in (401, 403):
                raise Problem("refused")
            if response.status != 200:
                raise Problem("failed")
            # First of all: a page or a video, that may never end, is told as
            # what it is.
            picture = response.read(len(_JPEG))
            deadline.check()
            if response.length and len(picture) < len(_JPEG):
                raise Problem("no_answer")
            if picture != _JPEG:
                raise Problem("not_a_picture")
            picture += response.read(_LARGEST_PICTURE + 1 - len(_JPEG))
            if len(picture) > _LARGEST_PICTURE:
                raise Problem("too_large")
            # Hung up on, it can look like the end of the picture.
            deadline.check()
            if response.length:
                raise Problem("no_answer")
            return picture
    except (OSError, http.client.HTTPException):
        raise Problem("no_answer") from None
    finally:
        connection.close()


def _tool(camera: Camera, *more: str) -> List[str]:
    """The camera tool of Raspberry Pi OS: a program of its own, that gives
    way to everything else, following the print to begin with."""
    command = ["nice", "-n", "15", _STILL, "--camera", str(camera["number"])]
    command += ["--nopreview", "--thumb", "none", "--quality", "85"]
    command += ["--width", str(_WIDTH), "--height", str(_HEIGHT)]
    command += ["--rotation", "180" if camera["upside_down"] else "0"]
    return [*command, *more]


def _tool_failed(returncode: int, said: bytes) -> Problem:
    if returncode == _NOT_FOUND:
        return Problem("no_tool")
    said = said.lower()
    absent = b"no cameras available" in said or b"camera is not available" in said
    return Problem("no_camera" if absent else "failed")


def _from_ribbon(camera: Camera) -> bytes:
    command = _tool(camera, "--timeout", str(_SETTLING_MS), "--output", "-")
    try:
        with _ribbon:
            done = subprocess.run(command, capture_output=True, timeout=_PICTURE_SECS)
    except subprocess.TimeoutExpired:
        raise Problem("no_answer") from None
    except OSError:
        raise Problem("failed") from None
    if done.returncode != 0:
        raise _tool_failed(done.returncode, done.stderr)
    return done.stdout


def take(camera: Camera) -> bytes:
    """A picture, as a JPEG file. Takes its time, or raises a Problem."""
    if camera["kind"] == NETWORK:
        picture = _from_network(camera["address"])
    else:
        picture = _from_ribbon(camera)
    if not picture.startswith(_JPEG):
        raise Problem("not_a_picture")
    return picture


def _burst_from_ribbon(camera: Camera) -> Generator[bytes, None, None]:
    memory = _IN_MEMORY if os.access(_IN_MEMORY, os.W_OK) else None
    with _ribbon, tempfile.TemporaryDirectory("-meepearl", dir=memory) as made:
        folder = Path(made)
        command = _tool(
            camera,
            *("--timelapse", str(int(_NEXT_SECS * 1000))),
            *("--timeout", str(int(_BURST_SECS * 1000))),
            *("--output", str(folder / "%04d.jpg")),
        )
        with open(folder / "said", "wb") as said:
            process = subprocess.Popen(
                command, stdin=subprocess.DEVNULL, stdout=said, stderr=said
            )
        try:
            number, waited_since = 0, time.monotonic()
            while True:
                ended = process.poll() is not None
                path = folder / f"{number:04d}.jpg"
                picture = path.read_bytes() if path.exists() else b""
                # Written to its end.
                if picture.startswith(_JPEG) and picture.endswith(_JPEG_END):
                    path.unlink()
                    number, waited_since = number + 1, time.monotonic()
                    # One that is late already would pass for the next one.
                    if not (folder / f"{number:04d}.jpg").exists():
                        yield picture
                elif ended:
                    if process.returncode != 0:
                        said_last = (folder / "said").read_bytes()
                        raise _tool_failed(process.returncode, said_last)
                    return
                elif time.monotonic() - waited_since > _PICTURE_SECS:
                    raise Problem("no_answer")
                else:
                    time.sleep(0.05)
        finally:
            process.kill()
            process.wait()


def burst(camera: Camera) -> Generator[bytes, None, None]:
    """Pictures one after the other, for as long as they are asked for and
    not much longer. To be closed: it can hold the camera."""
    if camera["kind"] == RIBBON:
        try:
            with closing(_burst_from_ribbon(camera)) as pictures:
                for picture in pictures:
                    if _is_looked_at():
                        # The page's own would have to wait for the ribbon.
                        now = time.monotonic(), int(time.time())
                        _shots[camera["id"]] = Shot(*now, picture, None)
                    yield picture
        except OSError:
            raise Problem("failed") from None
        return
    end = time.monotonic() + _BURST_SECS
    while time.monotonic() < end:
        began = time.monotonic()
        yield take(camera)
        time.sleep(max(0.0, began + _NEXT_SECS - time.monotonic()))


# -- while somebody looks -----------------------------------------------------


class Shot(NamedTuple):
    """What came of the last try: a picture, or a problem."""

    tried: float
    taken_at: int
    picture: Optional[bytes]
    problem: Optional[str]
    # How long until the next.
    wait: float = EVERY_SECS

    def is_due(self) -> bool:
        return time.monotonic() - self.tried >= self.wait


_shots: Dict[str, Shot] = {}
_looked_at: Optional[float] = None
_somebody = threading.Event()


def _is_looked_at() -> bool:
    looked_at = _looked_at
    return looked_at is not None and time.monotonic() - looked_at <= LOOKED_WITHIN_SECS


def _cameras_looked_at() -> List[Camera]:
    """The cameras, for somebody who looks: pictures of them are taken."""
    global _looked_at
    there = cameras()
    if there:
        _looked_at = time.monotonic()
        _somebody.set()
    return there


def latest() -> Optional[Shot]:
    """What came of the last try with the first camera, for who looks at one
    alone. Asking has another picture taken."""
    there = _cameras_looked_at()
    return _shots.get(there[0]["id"]) if there else None


def _shoot(camera: Camera) -> Shot:
    picture, problem = None, None
    try:
        picture = take(camera)
    except Problem as found:
        problem = found.code
    before = _shots.get(camera["id"])
    if problem is not None and (before is None or before.problem != problem):
        logger.warning("The camera %r gives no picture: %s", camera["name"], problem)
    wait = random.uniform(LEAST_SECS, EVERY_SECS)  # nosec B311
    return Shot(time.monotonic(), int(time.time()), picture, problem, wait)


def look() -> None:
    """Take the pictures that are due, or forget them all."""
    if not _is_looked_at():
        _shots.clear()
        return
    there = cameras()
    for gone in set(_shots) - {camera["id"] for camera in there}:
        del _shots[gone]
    for camera in there:
        if camera["kind"] == RIBBON and _ribbon.locked():
            # Taken for a timelapse, and shown from there.
            continue
        last = _shots.get(camera["id"])
        if last is None or last.is_due():
            _shots[camera["id"]] = _shoot(camera)


def _look_for_ever() -> None:
    while True:
        # Nothing to do until somebody looks, once all is forgotten.
        _somebody.wait(1.0 if _shots or _is_looked_at() else None)
        _somebody.clear()
        try:
            look()
        except Exception as error:
            # Its kind alone: what it says could hold an address.
            logger.warning("No picture was taken: %s", type(error).__name__)


def start() -> None:
    threading.Thread(target=_look_for_ever, name="cameras", daemon=True).start()


def forget() -> None:
    """As if Meepearl had just been started. For tests."""
    global _looked_at, _told_unreadable
    _looked_at, _told_unreadable = None, False
    _shots.clear()
    _somebody.clear()


# -- the page -----------------------------------------------------------------

cameras_api = Blueprint("cameras", __name__, url_prefix="/api/cameras")


@cameras_api.errorhandler(OSError)
def out_of_reach(error: OSError) -> Response:
    if isinstance(error, state.WriteFailed):
        logger.error("Could not write to the state directory: %s", error)
        return make_response(jsonify(state.NOT_WRITTEN), 500)
    logger.warning("What is kept cannot be read just now (%s)", error)
    return make_response(jsonify(auth._unavailable()), 503)


@cameras_api.route("", methods=["GET"])
def watch() -> Response:
    """The cameras, and when the picture there is of each was taken. Asking
    has others taken."""
    there = _cameras_looked_at()
    shown = []
    for camera in there:
        shot = _shots.get(camera["id"])
        shown.append(
            {
                "id": camera["id"],
                "name": camera["name"],
                "taken_at": shot.taken_at if shot and shot.picture else None,
                "problem": shot.problem if shot else None,
            }
        )
    return jsonify({"cameras": shown})


@cameras_api.route("/<camera_id>/picture", methods=["GET"])
def picture_of(camera_id: str) -> Response:
    shot = _shots.get(camera_id)
    if shot is None or shot.picture is None:
        body = {
            "code": "no_picture",
            "title": "No Picture",
            "description": "There is no picture from this camera just now.",
        }
        return make_response(jsonify(body), 404)
    return Response(shot.picture, mimetype="image/jpeg")


def _settings() -> Response:
    shown = []
    for camera in cameras():
        one = dict(camera)
        if camera["kind"] == NETWORK:
            one["address"], cut, _ = camera["address"].partition("?")
            one["address_cut"] = bool(cut)
        shown.append(one)
    return jsonify({"cameras": shown, "most": MOST_CAMERAS})


# From the local network alone, as they have Meepearl speak to another device:
# see ``provenance``.
@cameras_api.route("/settings", methods=["GET"])
def show_settings() -> Response:
    return _settings()


@cameras_api.route("/settings", methods=["POST"])
def add_one() -> Response:
    try:
        add(request.get_json(silent=True))
    except NotValid as error:
        body = {
            "code": "camera_not_valid",
            "title": "Not Taken",
            "description": f"Nothing was changed: {error}.",
        }
        return make_response(jsonify(body), 400)
    logger.warning("A camera was added from %s", request.remote_addr)
    return _settings()


@cameras_api.route("/settings/remove", methods=["POST"])
def remove_one() -> Response:
    given = request.get_json(silent=True)
    if remove(given.get("id") if isinstance(given, dict) else None):
        logger.warning("A camera was removed from %s", request.remote_addr)
    return _settings()
