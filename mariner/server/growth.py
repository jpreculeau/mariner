"""Telling that nothing seems to grow under the plate any more.

Off until a camera is chosen for it. A print that comes off the plate goes on
to its end for nothing: resin and hours lost, and cured pieces on the film. A
picture is taken as the print begins, the plate still high, then others every
few minutes at the top of a lift, and what is empty under the plate is told
from them (see ``under_the_plate``). The file says whether something that can
be seen was to grow meanwhile: thin supports and tips lead to nothing.

Nothing is concluded before ``CLEAR_MM`` of such layers in a row, from the
first layer or since the last thin ones, nor since the print drew back by more
than ``DRAWS_BACK_MM``: a loss at the beginning is told of later, and a low
print is not watched. The pause of ``adhesion`` is what covers the beginning.

It is only ever said, once for each print: nothing is paused, stopped nor moved
for it. When in doubt nothing is said, and the page says what keeps the print
from being watched. All the pictures are compared here, in a few small greys
held in memory.

It has only been tried on drawn pictures, not on a real print yet.
"""

import json
import logging
import math
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, NamedTuple, Optional, Tuple

from flask import Blueprint, Response, jsonify, make_response, request

from mariner import config
from mariner.file_formats.layers import Layer, LayerReader, Span, UnreadableLayers
from mariner.file_formats.reading import MalformedFile
from mariner.printer import PrinterState
from mariner.server import cameras, film, home_assistant, state, timelapse
from mariner.server.files import resolve_in_files_directory
from mariner.server.outgoing import Problem
from mariner.server.printer_access import last_known
from mariner.server.providers.sdcp.history import FIRST_LAYERS, TaskRecord, recorder
from mariner.server.under_the_plate import (
    HEIGHT,
    PICTURES_TO_TELL,
    WIDTH,
    CannotTell,
    check_light,
    empty_rows,
    is_left_behind,
)
from mariner.server.utils import read_cached_sliced_model_file

logger: logging.Logger = logging.getLogger(__name__)

_KEPT_AS = "growth.json"
_SEEN_KEPT_AS = "not_growing.json"

EVERY_SECS = 2.0
# Of what the printer was last seen doing.
_SEEN_WITHIN_SECS = 30.0
# As the first picture is taken: under a plate lower than that, too little of
# what is behind the model is seen.
HIGH_MM = 60.0
# Between two pictures: a few rows of them for the plate to climb, and time for
# a small computer to do something else.
NEW_HEIGHT_MM = 4.0
LEAST_SECS = 180.0
# Pictures of the first layer show no lift yet.
_FROM_LAYER = 2

# So much of what can be seen is printed in a row before anything is concluded.
# A camera is seldom level with the plate: seen from a little above, the edge
# of the plate that is nearest hides the model at first, and climbs as if
# nothing were there. In drawn scenes that lasts up to some 40 mm, and longer
# for a camera higher than a third of its distance, or that does not face a long
# side of the plate: the guides ask for less, and for that side. Then the vat
# hides what is lowest: the thin supports it hid come into sight while
# wide layers are printed, and it is less deep than that.
CLEAR_MM = 45.0
# The same is seen when a part ends before another one behind it: its end climbs
# with the plate, over nothing. Once the print, or what is wide of it, is so far
# within where it was on a side or at a corner, these begin anew. A slow slope
# adds up to it as well: in drawn scenes, a model that leans away from the camera
# ends up looking lost too.
DRAWS_BACK_MM = 10.0
# Lower than that, a print is over before three pictures could tell.
_LOWEST_MM: float = CLEAR_MM + PICTURES_TO_TELL * NEW_HEIGHT_MM

# From any side or corner the camera may look: the four sides of the screen, and
# halfway between them.
_DIRECTIONS: List[Tuple[float, float]] = [
    (math.cos(turn * math.pi / 4), math.sin(turn * math.pi / 4)) for turn in range(8)
]
# How far something goes in each of these, in points.
_Reach = Tuple[float, ...]

# Smaller than that, both ways, a piece may not be seen for sure.
SEEN_FROM_MM = 5.0
# So many of the layers printed between two pictures are read in the file.
_LAYERS_READ = 4
# Between two of them, so that the printer and the page are served meanwhile.
_REST_SECS = 0.05


class NotValid(ValueError):
    """A setting that cannot be kept."""


# -- what is kept -------------------------------------------------------------


def _checked(given: Any) -> Dict[str, Any]:
    if not isinstance(given, dict) or "camera" not in given:
        raise NotValid("send the camera in a JSON object")
    camera = given["camera"]
    if camera is not None and not isinstance(camera, str):
        raise NotValid("the camera is the id of one, or null")
    return {"camera": camera}


def saved() -> Dict[str, Any]:
    raw = None if state.is_makeshift() else state.read(_KEPT_AS)
    try:
        return _checked(json.loads(raw)) if raw is not None else {"camera": None}
    except (ValueError, RecursionError):
        return {"camera": None}


def restored(given: Any) -> Dict[str, Any]:
    """What to keep of what ``saved`` gave. A camera that is no longer there
    watches nothing."""
    return _checked(given)


def _camera(kept: Dict[str, Any]) -> Optional[cameras.Camera]:
    """The one chosen, if it is still there."""
    for camera in cameras.cameras():
        if camera["id"] == kept["camera"]:
            return camera
    return None


# -- what was seen ------------------------------------------------------------


class Stopped(NamedTuple):
    """The print where nothing seemed to grow: the one under way, or the last."""

    print_id: str
    file: str
    since: int
    # Somebody has read it: the page no longer says it.
    is_read: bool = False


# Never held while anybody is told. Changed under it, and replaced whole.
_lock = threading.Lock()
_stopped: Optional[Stopped] = None


def _keep(stopped: Stopped) -> None:
    with state.keeping():
        state.write(_SEEN_KEPT_AS, json.dumps(stopped._asdict()).encode("utf-8"))


def _load() -> None:
    """Take up what was written down before Meepearl started."""
    global _stopped
    try:
        raw = None if state.is_makeshift() else state.read(_SEEN_KEPT_AS)
        if raw is None:
            return
        kept = Stopped(**json.loads(raw))
        if [type(one) for one in kept] != [str, str, int, bool]:
            raise ValueError("not what is written here")
    except (OSError, ValueError, TypeError, RecursionError) as error:
        logger.warning(
            "What was noted of a print cannot be read: %s", type(error).__name__
        )
        return
    with _lock:
        _stopped = kept


def _forget_another_than(print_id: str) -> None:
    """A print is under way: what was seen in the one before is old news."""
    global _stopped
    with _lock:
        if _stopped is None or _stopped.print_id == print_id:
            return
        _stopped = None
        try:
            state.remove(_SEEN_KEPT_AS)
        except OSError as error:
            logger.warning("What was noted of the last print stays: %s", error)


def _tell(task: TaskRecord) -> None:
    global _stopped
    stopped = Stopped(task.task_id, task.filename, int(time.time()))
    with _lock:
        _stopped = stopped
    logger.warning("The camera sees nothing growing under the plate")
    home_assistant.tell(home_assistant.Event.PRINT_NOT_GROWING, stopped.file)
    try:
        with _lock:
            _keep(_stopped or stopped)
    except OSError as error:
        logger.warning("Could not keep that the print does not grow: %s", error)


# -- watching a print ---------------------------------------------------------


class _Watch:
    """One print, through one camera. Held in memory alone: a print that was
    under way when Meepearl started has no first picture, and is left alone."""

    def __init__(self, print_id: str, camera_id: str) -> None:
        self.print_id = print_id
        self.camera_id = camera_id
        # The place as it is without a print, in small and in greys.
        self.before: Optional[bytes] = None
        # What keeps it from being watched just now, as the page is told.
        self.why: Optional[str] = None
        # There is nothing more to do until the next print.
        self.is_over = False
        # Which rows were empty in each picture, since something that can be
        # seen is growing.
        self.seen: List[List[bool]] = []
        # The layer of the last of these, and when the last one was tried.
        self.layer = 0
        self.layer_mm = 0.0
        # The last layer before those that can all be seen, and how far they
        # went at most since.
        self.wide_after = 0
        self.farthest: Optional[_Reach] = None
        # Since when a picture of the timelapse is waited for.
        self.waits_since: Optional[float] = None
        self.tried_at: Optional[float] = None

    def begin_anew(self, layer: int, farthest: Optional[_Reach] = None) -> None:
        """What was printed up to *layer* no longer counts."""
        self.wide_after, self.farthest = layer, farthest
        self.seen = []

    def end(self, why: Optional[str] = None) -> None:
        self.why = why
        self.is_over = True
        self.before = None
        self.seen = []


_watch: Optional[_Watch] = None


def _could_not(watch: _Watch, error: OSError) -> None:
    """A picture was lost to this computer: short of memory, for instance."""
    if watch.why != "not_read":
        logger.warning("A picture could not be read: %s", type(error).__name__)
    watch.why = "not_read"


def _take_the_first(watch: _Watch, task: TaskRecord, camera: cameras.Camera) -> None:
    """The picture of the place, while the plate comes down to its first layer.
    Tried again as long as it is high enough."""
    if task.already_print_layer > FIRST_LAYERS:
        watch.end(watch.why or "late")
        return
    try:
        height = timelapse.height()
        if height is None or height < HIGH_MM:
            watch.end(watch.why or ("no_height" if height is None else "low"))
            return
        picture = cameras.take(camera)
        height = timelapse.height()
    except timelapse.NotPrinting:
        return
    except Problem as problem:
        watch.why = problem.code
        return
    if height is None or height < HIGH_MM:
        # It went down meanwhile: where it was in the picture is not known.
        watch.end("low")
        return
    try:
        small = film.small_grey(picture, WIDTH, HEIGHT)
    except OSError as error:
        _could_not(watch, error)
        return
    if small is None:
        watch.why = "not_a_picture"
        return
    try:
        check_light(small)
    except CannotTell as reason:
        watch.end(reason.why)
        return
    watch.before, watch.why = small, None


def _has_grown(watch: _Watch, layer: int) -> bool:
    """Whether there is enough new at *layer* to look at."""
    return layer >= _FROM_LAYER and (
        not watch.layer or (layer - watch.layer) * watch.layer_mm >= NEW_HEIGHT_MM
    )


def _kept_by_timelapse(watch: _Watch) -> Optional[timelapse.Kept]:
    """The last picture of the timelapse, if it is of this print and newer
    than the last one compared."""
    kept = timelapse.last_kept()
    if kept is None or (kept.print_id, kept.camera_id) != (
        watch.print_id,
        watch.camera_id,
    ):
        return None
    return kept if _has_grown(watch, kept.layer) else None


def _is_under_way(watch: _Watch) -> bool:
    """Whether the print goes on as this is asked, by the printer's word: it
    may have been stopped while the pictures were taken."""
    history = recorder()
    if history is None or history.store.open_task_id() != watch.print_id:
        return False
    try:
        timelapse.height()
    except timelapse.NotPrinting:
        return False
    return True


def _reach(spans: List[Span]) -> _Reach:
    """How far *spans* go, which are in the order they are stored in: of each
    row, the first one begins it and the last one ends it."""
    ends = {row: end for row, _, end in spans}
    starts = {row: start for row, start, _ in reversed(spans)}
    corners = [*ends.items(), *starts.items()]
    return tuple(
        max(across * column + down * row for row, column in corners)
        for across, down in _DIRECTIONS
    )


def _reach_of(layer: Layer, points: float) -> Optional[_Reach]:
    """How far *layer* goes, then its wide pieces alone: the thinnest is seen
    from some places and not from others. None without a single one at least so
    many points wide and deep: from which side the camera looks is not known,
    and many small ones are not taken for a large one."""
    pieces: Dict[int, List[int]] = {}
    for (row, start, end), section in zip(layer.spans, layer.section_of):
        # First and last row, first and last column.
        piece = pieces.setdefault(section, [row, row, start, end])
        piece[1] = row
        if start < piece[2]:
            piece[2] = start
        if end > piece[3]:
            piece[3] = end
    wide = {
        section
        for section, (top, bottom, left, right) in pieces.items()
        if bottom + 1 - top >= points and right - left >= points
    }
    if not wide:
        return None
    return _reach(layer.spans) + _reach(
        [
            span
            for span, section in zip(layer.spans, layer.section_of)
            if section in wide
        ]
    )


def _path_of(task: TaskRecord) -> Path:
    path = resolve_in_files_directory(task.filename)
    if path is None:
        raise UnreadableLayers("the file is not here")
    return path


def _heights(task: TaskRecord) -> Tuple[float, float]:
    """How thick a layer is and how high the whole print, of a file whose
    layers can be read."""
    path = _path_of(task)
    with open(path, "rb") as file:
        count = LayerReader(file, path).layer_count
    layer_mm = read_cached_sliced_model_file(path).layer_height_mm
    return layer_mm, count * layer_mm


def _follow(watch: _Watch, task: TaskRecord, until: int) -> None:
    """Note since which layer something wide enough is printed that does not
    draw back, up to *until*, counted from 1. A few layers are looked at."""
    path = _path_of(task)
    with open(path, "rb") as file:
        reader = LayerReader(file, path)
        per_mm = 1 / math.sqrt(reader.point_mm2)
        last = min(until, reader.layer_count)
        first = min(watch.layer + 1, last)
        steps = _LAYERS_READ - 1
        for number in sorted(
            {first + (last - first) * i // steps for i in range(_LAYERS_READ)}
        ):
            # Counted from 0 in the file.
            reach = _reach_of(reader.layer(number - 1), SEEN_FROM_MM * per_mm)
            farthest = watch.farthest or reach
            if reach is None or farthest is None:
                watch.begin_anew(number)
            elif max(map(float.__sub__, farthest, reach)) > DRAWS_BACK_MM * per_mm:
                watch.begin_anew(number, reach)
            else:
                watch.farthest = tuple(map(max, farthest, reach))
            time.sleep(_REST_SECS)


# What a file whose layers cannot be read raises.
_UNREADABLE = (MalformedFile, UnreadableLayers, OSError)


def _compare(watch: _Watch, task: TaskRecord, camera: cameras.Camera) -> None:
    """Look at the print, if it is time to. Tell it if nothing grows."""
    before = watch.before
    now = time.monotonic()
    if before is None or (
        watch.tried_at is not None and now - watch.tried_at < LEAST_SECS
    ):
        return
    layer = task.already_print_layer
    if not _has_grown(watch, layer):
        return
    kept: Optional[timelapse.Kept] = None
    if timelapse.takes_from(camera["id"]):
        # Its last picture does, rather than having the camera take another.
        kept = _kept_by_timelapse(watch)
        if kept is not None:
            layer = kept.layer
            watch.waits_since = None
        elif watch.waits_since is None:
            watch.waits_since = now
            return
        elif now - watch.waits_since < LEAST_SECS:
            # Once none came in all that time, no other is waited for.
            return
    watch.tried_at = now
    if not watch.layer_mm:
        try:
            watch.layer_mm, height = _heights(task)
        except _UNREADABLE as error:
            logger.info("The camera does not watch this print: %s", error)
            watch.end("layers")
            return
        if height < _LOWEST_MM:
            watch.end("short")
            return
    try:
        if kept is not None:
            taken = timelapse.Taken(kept.path.read_bytes(), kept.at_the_top)
        else:
            found = timelapse.picture_at_the_top(camera)
            if found is None:
                return
            taken = found
    except timelapse.NotPrinting:
        return
    except Problem as problem:
        watch.why = problem.code
        return
    except OSError as error:
        _could_not(watch, error)
        return
    if not taken.at_the_top:
        watch.why = "no_lift"
        return
    try:
        small = film.small_grey(taken.picture, WIDTH, HEIGHT)
    except OSError as error:
        _could_not(watch, error)
        return
    if small is None:
        watch.why = "not_a_picture"
        return
    try:
        rows = empty_rows(before, small)
    except CannotTell as reason:
        watch.why = reason.why
        return
    watch.why = None
    try:
        _follow(watch, task, layer)
    except _UNREADABLE as error:
        logger.info("Nothing is said of these layers: %s", error)
        watch.why = "layers"
        watch.begin_anew(layer)
    watch.layer = layer
    if (layer - watch.wide_after) * watch.layer_mm < CLEAR_MM:
        return
    watch.seen.append(rows)
    if is_left_behind(watch.seen) and _is_under_way(watch):
        watch.end()
        _tell(task)


def look() -> None:
    """Take and compare the picture that is due, if any."""
    global _watch
    history = recorder()
    if history is None or state.is_makeshift():
        return
    task = history.store.open_task()
    if task is None:
        _watch = None
        return
    _forget_another_than(task.task_id)
    camera = _camera(saved())
    if camera is None:
        _watch = None
        return
    watch = _watch
    if watch is None or (watch.print_id, watch.camera_id) != (
        task.task_id,
        camera["id"],
    ):
        watch = _watch = _Watch(task.task_id, camera["id"])
    known = last_known()
    if (
        # Said already, once for all.
        _stopped is not None
        or watch.is_over
        or known is None
        or known[0].state != PrinterState.PRINTING
        or known[1] > _SEEN_WITHIN_SECS
    ):
        return
    if not film.can_be_made():
        watch.why = "no_video_tool"
    elif watch.before is None:
        _take_the_first(watch, task, camera)
    else:
        _compare(watch, task, camera)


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
                logger.warning("The camera could not watch the print: %s", kind)
            told = kind


def start() -> None:
    _load()
    threading.Thread(target=_look_for_ever, name="growth", daemon=True).start()


def forget() -> None:
    """As if Meepearl had just been started. For tests."""
    global _stopped, _watch
    _stopped = _watch = None


# -- the page -----------------------------------------------------------------


def shown() -> Optional[Dict[str, Any]]:
    """What the home page says of it; None if there is nothing to say."""
    stopped = _stopped
    if stopped is None or stopped.is_read:
        return None
    return {
        "id": stopped.print_id,
        "file": stopped.file.rsplit("/", 1)[-1],
        "since": stopped.since,
    }


growth_api = Blueprint("growth", __name__, url_prefix="/api")
growth_api.register_error_handler(OSError, cameras.out_of_reach)


@growth_api.route("/growth/seen", methods=["POST"])
def say_seen() -> Response:
    """Somebody has read it. For another print than *id*, nothing changes."""
    global _stopped
    asked = request.get_json(silent=True)
    wanted = asked.get("id") if isinstance(asked, dict) else None
    with _lock:
        known = _stopped
        if known is not None and known.print_id == wanted and not known.is_read:
            read = known._replace(is_read=True)
            _keep(read)
            _stopped = read
    return jsonify({"not_growing": shown()})


def _settings() -> Response:
    camera = _camera(saved())
    watch = _watch
    return jsonify(
        {
            "camera": camera["id"] if camera is not None else None,
            "can_be_made": film.can_be_made(),
            # Without that, nobody sees the prints begin and end.
            "prints_followed": config.get_follow_enabled()
            and config.get_sdcp_history_enabled(),
            # Of the print under way; never that all is well with it.
            "watching": watch is not None and watch.before is not None,
            "why_not": watch.why if watch is not None else None,
        }
    )


# From the local network alone, as the cameras: see ``provenance``.
@growth_api.route("/cameras/settings/growth", methods=["GET"])
def show_settings() -> Response:
    return _settings()


@growth_api.route("/cameras/settings/growth", methods=["POST"])
def save_settings() -> Response:
    try:
        wanted = _checked(request.get_json(silent=True))
        if wanted["camera"] is not None and _camera(wanted) is None:
            raise NotValid("there is no such camera")
    except NotValid as error:
        body = {
            "code": "growth_not_valid",
            "title": "Not Taken",
            "description": f"Nothing was changed: {error}.",
        }
        return make_response(jsonify(body), 400)
    with state.keeping():
        state.write(_KEPT_AS, json.dumps(wanted).encode("utf-8"))
    return _settings()
