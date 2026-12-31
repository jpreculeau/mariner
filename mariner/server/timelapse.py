"""A video of each print, made of pictures taken from layer to layer.

Off until a camera is chosen for it. The picture of a layer is taken with the
plate at the top of its lift: elsewhere the model is hidden in the vat, and at
different heights the video would jump. The printer says how high the plate is
along with its state: it is asked after each of the pictures taken until a
lift is over, and the one taken the highest is kept.

All of it is done by a thread of its own. The printer's line is held for the
time of one question, never while a picture is taken. The video is made once
no print is under way.
"""

import json
import logging
import threading
import time
from contextlib import closing
from pathlib import Path
from typing import Any, Dict, NamedTuple, Optional, Set, Tuple

from flask import Blueprint, Response, jsonify, make_response, request, send_file

from mariner import config
from mariner.printer import PrinterState
from mariner.server import cameras, film, state
from mariner.server.outgoing import Problem
from mariner.server.printer_access import last_known, read_status
from mariner.server.providers.sdcp.history import HistoryStore, TaskRecord, recorder

logger: logging.Logger = logging.getLogger(__name__)

_KEPT_AS = "timelapse.json"
SHORTEST_SECS, USUAL_SECS, LONGEST_SECS = 5, 15, 60

# How often it is looked whether a picture is due.
EVERY_SECS = 2.0
# Of what the printer was last seen doing.
_SEEN_WITHIN_SECS = 30.0
# Between two pictures, where the layers are not known.
_BLIND_SECS = 30.0
# The plate is on its way when it moved by this much. More than a layer.
_MOVED_MM = 1.0


class NotValid(ValueError):
    """A setting that cannot be kept."""


# -- what is kept -------------------------------------------------------------


def _checked(given: Any) -> Dict[str, Any]:
    if not isinstance(given, dict):
        raise NotValid("send the settings in a JSON object")
    camera, secs = given.get("camera"), given.get("secs")
    if camera is not None and not isinstance(camera, str):
        raise NotValid("the camera is the id of one, or null")
    if type(secs) is not int or not SHORTEST_SECS <= secs <= LONGEST_SECS:
        raise NotValid(f"the length is from {SHORTEST_SECS} to {LONGEST_SECS} seconds")
    return {"camera": camera, "secs": secs}


def _kept() -> Dict[str, Any]:
    raw = None if state.is_makeshift() else state.read(_KEPT_AS)
    try:
        return _checked(json.loads(raw)) if raw is not None else _usual()
    except (ValueError, RecursionError):
        return _usual()


def saved() -> Dict[str, Any]:
    return _kept()


def restored(given: Any) -> Dict[str, Any]:
    """What to keep of what ``saved`` gave. A camera that is no longer there
    takes no picture."""
    return _checked(given)


def _usual() -> Dict[str, Any]:
    return {"camera": None, "secs": USUAL_SECS}


def _camera(kept: Dict[str, Any]) -> Optional[cameras.Camera]:
    """The one chosen, if it is still there."""
    for camera in cameras.cameras():
        if camera["id"] == kept["camera"]:
            return camera
    return None


# -- taking the pictures ------------------------------------------------------


class Taken(NamedTuple):
    picture: bytes
    # Whether the plate was seen to go up, and this is the highest it was.
    at_the_top: bool


class Kept(NamedTuple):
    """The last picture that was kept, and what it is of."""

    camera_id: str
    print_id: str
    layer: int
    at_the_top: bool
    path: Path


# The print of the last picture, its layer, and when it was taken.
_last: Tuple[str, int, float] = ("", 0, 0.0)
# For who looks at the same print through the same camera (see ``growth``).
_last_kept: Optional[Kept] = None
# One at a time: a lift is waited for with a question every half second, and a
# camera may serve two.
_taking = threading.Lock()
# What last went wrong, as the page is told; None once it goes well.
_problem: Optional[str] = None
# The videos that could not be made: tried again when Meepearl starts again.
_given_up: Set[str] = set()


def _note(problem: Optional[str]) -> None:
    global _problem
    if problem is not None and problem != _problem:
        logger.warning("The timelapse has a problem: %s", problem)
    # A video that waits for the next start goes on being told of.
    _problem = problem or ("no_video" if _given_up else None)


class NotPrinting(Exception):
    """The print was paused, or is over."""


def height() -> Optional[float]:
    """How high the plate is, in mm; None where the printer does not say."""
    status, _ = read_status()
    if status.state != PrinterState.PRINTING:
        raise NotPrinting()
    return status.z_pos_mm


def picture_at_the_top(camera: cameras.Camera) -> Optional[Taken]:
    with _taking:
        return _picture_at_the_top(camera)


def _picture_at_the_top(camera: cameras.Camera) -> Optional[Taken]:
    """The picture taken the highest in a lift of the plate. The camera is at
    work before the lift begins: it can be slower to start than the plate to
    go up and down."""
    best: Optional[bytes] = None
    last: Optional[bytes] = None
    before = lowest = highest = 0.0
    goes_up = False
    try:
        with closing(cameras.burst(camera)) as pictures:
            for picture in pictures:
                now = height()
                if now is None:
                    # The printer does not tell: any is better than none.
                    return Taken(best or picture, best is not None)
                if last is None:
                    before = lowest = now
                last = picture
                # Taken between the two questions: no lower than the lower one.
                taken_at, before = min(before, now), now
                lowest = min(lowest, now)
                goes_up = goes_up or now >= lowest + _MOVED_MM
                if not goes_up:
                    continue
                if best is None or taken_at >= highest:
                    best, highest = picture, taken_at
                elif now <= highest - _MOVED_MM:
                    break
    except (Problem, NotPrinting):
        # What was taken already is as good: the last of a print, often.
        if best is None:
            raise
    if best is not None:
        return Taken(best, True)
    return None if last is None else Taken(last, False)


def last_kept() -> Optional[Kept]:
    return _last_kept


def takes_from(camera_id: str) -> bool:
    """Whether pictures of the print under way come from that camera."""
    # A video that failed is one of before: the pictures go on.
    return _kept()["camera"] == camera_id and _problem in (None, "no_video")


def _is_due(task: TaskRecord, secs: int) -> bool:
    task_id, layer, taken = _last
    if not task.total_layer:
        # A file that cannot be read says nothing of its layers.
        return task_id != task.task_id or time.monotonic() - taken >= _BLIND_SECS
    if not task.already_print_layer:
        return False
    every = max(1, round(task.total_layer / (secs * film.PICTURES_PER_SEC)))
    return task_id != task.task_id or task.already_print_layer >= layer + every


def _shoot(task: TaskRecord, camera: cameras.Camera, secs: int) -> None:
    global _last, _last_kept
    if not _is_due(task, secs):
        return
    if not film.has_room():
        _note("no_room")
        return
    # Whatever comes of it, the next one is for later.
    _last = (task.task_id, task.already_print_layer or 0, time.monotonic())
    try:
        taken = picture_at_the_top(camera)
    except NotPrinting:
        return
    except Problem as problem:
        _note(problem.code)
        return
    if taken is not None:
        path = film.keep_picture(task.task_id, taken.picture)
        _last_kept = Kept(camera["id"], *_last[:2], taken.at_the_top, path)
        _note(None)


def _make_videos(store: HistoryStore) -> None:
    known = store.task_ids()
    if known:
        # None at all is more likely a history that could not be read.
        film.forget_all_but(known)
    waiting = film.to_be_made()
    _given_up.intersection_update(waiting)
    for name in waiting:
        if name in _given_up:
            continue
        if not film.can_be_made():
            _note("no_video_tool")
            return

        def go_on() -> bool:
            return store.open_task_id() is None

        if film.make(name, go_on):
            _note(None)
        elif go_on():
            _given_up.add(name)
            _note("no_video")
        else:
            return


def look() -> None:
    """Take the picture that is due, or make the videos there are pictures for."""
    history = recorder()
    if history is None or state.is_makeshift():
        return
    task = history.store.open_task()
    if task is None:
        _make_videos(history.store)
        return
    kept = _kept()
    camera = _camera(kept)
    known = last_known()
    if (
        camera is not None
        and known is not None
        and known[0].state == PrinterState.PRINTING
        and known[1] <= _SEEN_WITHIN_SECS
    ):
        _shoot(task, camera, kept["secs"])


def _look_for_ever() -> None:
    told = ""
    while True:
        time.sleep(EVERY_SECS)
        try:
            look()
            told = ""
        except Exception as error:
            # Its kind alone, once: what it says could hold an address.
            kind = type(error).__name__
            if kind != told:
                logger.warning("The timelapse could not go on: %s", kind)
            told = kind


def start() -> None:
    threading.Thread(target=_look_for_ever, name="timelapse", daemon=True).start()


def forget() -> None:
    """As if Meepearl had just been started. For tests."""
    global _last, _last_kept, _problem
    _last, _last_kept, _problem = ("", 0, 0.0), None, None
    _given_up.clear()


# -- the page -----------------------------------------------------------------

timelapse_api = Blueprint("timelapse", __name__, url_prefix="/api")
timelapse_api.register_error_handler(OSError, cameras.out_of_reach)


def _settings() -> Response:
    kept = _kept()
    return jsonify(
        {
            **kept,
            "camera": kept["camera"] if _camera(kept) is not None else None,
            "shortest_secs": SHORTEST_SECS,
            "longest_secs": LONGEST_SECS,
            "can_be_made": film.can_be_made(),
            # Without that, nobody sees the prints begin and end.
            "prints_followed": config.get_follow_enabled()
            and config.get_sdcp_history_enabled(),
            "problem": _problem,
        }
    )


# From the local network alone, as the cameras: see ``provenance``.
@timelapse_api.route("/cameras/settings/timelapse", methods=["GET"])
def show_settings() -> Response:
    return _settings()


@timelapse_api.route("/cameras/settings/timelapse", methods=["POST"])
def save_settings() -> Response:
    try:
        wanted = _checked(request.get_json(silent=True))
        if wanted["camera"] is not None and _camera(wanted) is None:
            raise NotValid("there is no such camera")
    except NotValid as error:
        body = {
            "code": "timelapse_not_valid",
            "title": "Not Taken",
            "description": f"Nothing was changed: {error}.",
        }
        return make_response(jsonify(body), 400)
    with state.keeping():
        state.write(_KEPT_AS, json.dumps(wanted, sort_keys=True).encode("utf-8"))
    _note(None)
    return _settings()


@timelapse_api.route("/history/<name>/timelapse", methods=["GET"])
def video(name: str) -> Response:
    path = film.video_of(name)
    if path is None:
        body = {
            "code": "no_timelapse",
            "title": "No Video",
            "description": "There is no video of this print.",
        }
        return make_response(jsonify(body), 404)
    return send_file(path, mimetype="video/mp4", conditional=True)
