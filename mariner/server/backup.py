"""All that was set from the page, in one file, to be put back later: on another
card, after a mistake.

Each module says what a backup holds of what it keeps (``saved``), and makes of
that what is to be kept (``restored``), by the rules it has for the page. What
is kept as a password, a token or a key is left out of the file, which ends up
in a folder of downloads: those kept here stay where they still go with what is
put back, and the others are to be typed again. The password of the page,
access keys, the one-time code and what telephones know of HomeKit are not
touched at all.

Putting back is all or nothing, and only while nothing goes on: it changes how
the printer is spoken to.
"""

import contextlib
import json
import logging
import os
import threading
import time
from dataclasses import asdict
from typing import (
    Any,
    Callable,
    Dict,
    Iterator,
    List,
    NamedTuple,
    Optional,
    Tuple,
    Type,
)

from flask import Blueprint, Response, jsonify, make_response, request

from mariner import config
from mariner.own_version import own_version
from mariner.server import (
    apps,
    cameras,
    growth,
    home_assistant,
    mqtt,
    printer_access,
    printed_files,
    printer_models,
    resins,
    robots,
    settings,
    state,
    timelapse,
    updating,
    upkeep,
)
from mariner.server.providers.sdcp.history import HistoryStore, TaskRecord, recorder
from mariner.server.wear import Worn

logger: logging.Logger = logging.getLogger(__name__)

# Of the file. One that is higher was made by a Meepearl to come.
FORMAT = 1
# The web server takes in no more than 512 KiB of what is not a file to print:
# see ``early``.
_LARGEST_FILE = 500_000
_LONGEST_WHY = 200


class NotABackup(ValueError):
    pass


class MadeByANewer(NotABackup):
    """A later Meepearl made it."""


class _Part(NamedTuple):
    """What a module keeps in a file of its own."""

    saved: Callable[[], Any]
    # What to keep, and whether something secret is to be typed again.
    restored: Callable[[Any], Tuple[Any, bool]]
    kept_as: str
    # What ``saved`` gives.
    kind: Type[Any]
    lock: threading.Lock


def _nothing_secret(restored: Callable[[Any], Any]) -> Callable[[Any], Any]:
    return lambda given: (restored(given), False)


# By their name in the file. The locks are taken in this order: a model that is
# changed holds its own, then that of the settings.
_PARTS: Dict[str, _Part] = {
    "printer_models": _Part(
        printer_models.saved,
        _nothing_secret(printer_models.restored),
        printer_models._KEPT_AS,
        list,
        printer_models._change_lock,
    ),
    "settings": _Part(
        settings.saved,
        settings.restored,
        settings._KEPT_AS,
        dict,
        settings._change_lock,
    ),
    "resins": _Part(
        resins.saved,
        _nothing_secret(resins.restored),
        resins._KEPT_AS,
        dict,
        resins._change_lock,
    ),
    "upkeep": _Part(
        upkeep.saved,
        _nothing_secret(upkeep.restored),
        upkeep._KEPT_AS,
        dict,
        upkeep._change_lock,
    ),
    "home_assistant": _Part(
        home_assistant.saved,
        home_assistant.restored,
        home_assistant._KEPT_AS,
        dict,
        home_assistant._change_lock,
    ),
    "mqtt": _Part(mqtt.saved, mqtt.restored, mqtt._KEPT_AS, dict, mqtt._change_lock),
    "robots": _Part(
        robots.saved, robots.restored, robots._KEPT_AS, list, robots._change_lock
    ),
    "cameras": _Part(
        cameras.saved, cameras.restored, cameras._KEPT_AS, list, cameras._change_lock
    ),
    "timelapse": _Part(
        timelapse.saved,
        _nothing_secret(timelapse.restored),
        timelapse._KEPT_AS,
        dict,
        # Its settings are kept whole, in one go.
        threading.Lock(),
    ),
    "growth": _Part(
        growth.saved,
        _nothing_secret(growth.restored),
        growth._KEPT_AS,
        dict,
        threading.Lock(),
    ),
}


@contextlib.contextmanager
def _nothing_changes() -> Iterator[None]:
    """While this is held, nothing of all that is changed from elsewhere."""
    with contextlib.ExitStack() as held:
        for part in _PARTS.values():
            held.enter_context(part.lock)
        yield


def _number(text: str) -> Optional[float]:
    """A number of the file; none if it is larger than any that is kept here,
    which would only fail further on."""
    if len(text) > 40:
        return None
    number = float(text) if set(text) & set(".eE") else int(text)
    return number if abs(number) < 1e15 else None


def _read(raw: bytes) -> Any:
    """What is written in *raw*; ValueError if it cannot be read."""
    try:
        return json.loads(
            raw,
            parse_int=_number,
            parse_float=_number,
            # NaN and the like, which JSON does not have.
            parse_constant=lambda _: None,
        )
    except RecursionError:
        raise ValueError("too deep") from None


# -- the prints ---------------------------------------------------------------

# The upkeep counts from their sums: one goes with the other.
_PRINTS = "prints"
_HISTORY, _FILES, _WEAR = "sdcp_history.json", "printed_files.json", "wear.json"
_OF_PRINTS: Dict[str, Type[Any]] = {_HISTORY: list, _FILES: dict, _WEAR: dict}


def _prints_are_here() -> bool:
    """Whether they are kept with the rest, and not in a place of their own."""
    return config.get_sdcp_history_enabled() and config.get_sdcp_history_path() is None


def _ended_task(one: Any) -> Optional[Dict[str, Any]]:
    """*one*, if it is a print that ended as it is written."""
    if not isinstance(one, dict):
        return None
    try:
        task = vars(TaskRecord(**one))
    except TypeError:
        return None
    usual = vars(TaskRecord("", "", 0))
    if any(type(task[name]) is not type(usual[name]) for name in usual):
        return None
    if not task["end_time"]:
        # One that goes on ends without this file.
        return None
    extra = {
        name: value
        for name, value in task["extra"].items()
        # Nothing deeper is ever noted.
        if not any(
            isinstance(one, (list, dict))
            for one in (value if isinstance(value, list) else [value])
        )
    }
    return {**task, "extra": extra}


def _wear(kept: Any) -> Optional[Dict[str, Any]]:
    """*kept*, if it is what ``wear`` writes."""
    try:
        worn, since, last = asdict(Worn(**kept["worn"])), kept["since"], kept["last"]
    except (KeyError, TypeError):
        return None
    if not all(type(n) in (int, float) and 0 <= n < 1e12 for n in worn.values()):
        return None
    if not (since is None or type(since) is int) or not isinstance(last, str):
        return None
    return {"worn": worn, "since": since, "last": last}


def _checked_prints(given: Any) -> Dict[str, Any]:
    """The prints that can be read in *given*: the others are passed over, as
    where they are kept."""
    if not isinstance(given, dict) or not all(
        name in _OF_PRINTS and isinstance(one, _OF_PRINTS[name])
        for name, one in given.items()
    ):
        raise NotABackup("the prints are not as they are written")
    tasks = {
        task["task_id"]: task
        for task in map(_ended_task, reversed(given.get(_HISTORY, [])))
        if task is not None
    }
    files = {
        name: asdict(printed)
        for name, one in given.get(_FILES, {}).items()
        if (printed := printed_files._read(one)) is not None
    }
    held: Dict[str, Any] = {_HISTORY: list(reversed(tasks.values()))}
    if _FILES in given:
        versions = printed_files.read_versions(given[_FILES])
        held[_FILES] = {
            **files,
            **printed_files.beside(
                {name: one for name, one in versions.items() if name in files}
            ),
        }
    if (worn := _wear(given.get(_WEAR))) is not None:
        held[_WEAR] = worn
    return held


def _saved_prints() -> Dict[str, Any]:
    held: Dict[str, Any] = {}
    for name, kind in _OF_PRINTS.items():
        # Looking makes no folder.
        if not state.exists(name):
            continue
        # Not by ``state.read``: the history does not close its files to others,
        # the folder does.
        try:
            read = _read((state.directory() / name).read_bytes())
        except FileNotFoundError:
            continue
        except ValueError:
            logger.warning("Of the prints, %s is left out: it cannot be read", name)
            continue
        if isinstance(read, kind):
            held[name] = read
    return _checked_prints(held)


def _with_fewer_prints(prints: Dict[str, Any]) -> Dict[str, Any]:
    """*prints* without a quarter of them, those of longest ago."""
    counts = prints.get(_FILES, {})
    files = sorted(
        # Without what is kept beside the counts.
        (one for one in counts.items() if "last_end_time" in one[1]),
        key=lambda one: -one[1]["last_end_time"],
    )
    fewer = {
        _HISTORY: prints[_HISTORY][: len(prints[_HISTORY]) * 3 // 4],
        _FILES: {
            **dict(files[: len(files) * 3 // 4]),
            **printed_files.beside(printed_files.read_versions(counts)),
        },
    }
    return _checked_prints({**prints, **fewer})


@contextlib.contextmanager
def _history_read_again(is_put_back: bool) -> Iterator[None]:
    """Around what puts the history back. The one recorder there is goes on
    with it: the service of the slicers holds it for good, and would write what
    it knows over what is put back."""
    known = recorder() if is_put_back else None
    if known is None:
        yield
        return
    store = known.store
    with store._lock:
        yield
        read = HistoryStore(store._path, store._limit)
        store._tasks, store._printed = read._tasks, read._printed
        store._wear, store.last_closed_at = read._wear, 0


# -- the file -----------------------------------------------------------------


def saved() -> Dict[str, Any]:
    with _nothing_changes():
        parts = {name: part.saved() for name, part in _PARTS.items()}
    if _prints_are_here():
        parts[_PRINTS] = _saved_prints()
    return {
        "meepearl_backup": FORMAT,
        "made_at": int(time.time()),
        "version": own_version(),
        "parts": parts,
    }


def _file() -> bytes:
    """What is saved, no larger than what is taken back."""
    held = saved()
    while True:
        # In plain ASCII: the name of a file can hold half of a character,
        # which cannot be sent otherwise.
        written = json.dumps(held, indent=1).encode("ascii")
        prints = held["parts"].get(_PRINTS, {})
        if len(written) <= _LARGEST_FILE or not (
            prints.get(_HISTORY) or prints.get(_FILES)
        ):
            return written
        held["parts"][_PRINTS] = _with_fewer_prints(prints)


def _parts_of(raw: bytes) -> Dict[str, Any]:
    try:
        held = _read(raw)
    except ValueError:
        raise NotABackup("the file cannot be read") from None
    made_with = held.get("meepearl_backup") if isinstance(held, dict) else None
    if type(made_with) is not int or made_with < 1:
        raise NotABackup("this is not a backup of Meepearl")
    parts = held.get("parts")
    if made_with > FORMAT or (
        isinstance(parts, dict) and set(parts) - {*_PARTS, _PRINTS}
    ):
        raise MadeByANewer("it was made by a newer Meepearl")
    if not isinstance(parts, dict) or not parts:
        raise NotABackup("there is nothing in it")
    return parts


def _written(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True).encode("utf-8")


# What to write, by the name it is kept under; None for what is to go.
_Kept = Dict[str, Optional[bytes]]


def _to_keep(parts: Dict[str, Any]) -> Tuple[_Kept, List[str]]:
    """What to keep, and the parts of which something is to be typed again."""
    kept: _Kept = {}
    missing: List[str] = []
    for name, given in parts.items():
        try:
            if name == _PRINTS:
                prints = _checked_prints(given)
                if _prints_are_here():
                    for one in _OF_PRINTS:
                        # Those of this card are not to be mixed with them.
                        kept[one] = _written(prints[one]) if one in prints else None
                continue
            if not isinstance(given, _PARTS[name].kind):
                raise TypeError(name)
            value, is_missing = _PARTS[name].restored(given)
        except (ValueError, KeyError, TypeError, AttributeError) as error:
            # What is not of the right kind at all has nothing to say for itself.
            why = f": {error}" if isinstance(error, ValueError) else ""
            raise NotABackup(
                f"its part {name!r} cannot be used{why[:_LONGEST_WHY]}"
            ) from None
        kept[_PARTS[name].kept_as] = _written(value)
        if is_missing:
            missing.append(name)
    return kept, missing


_BEFORE, _AFTER = ".before", ".after"


def _keep_all(kept: _Kept) -> None:
    """All of them, or things as they were.

    All is written aside first: a drive that is full is found out before
    anything is changed, and what was there has its name given back."""
    folder = state.directory()
    changed: List[str] = []
    try:
        with state.keeping():
            for name, content in kept.items():
                # Left there by a power cut, it would be of another time.
                state.remove(name + _BEFORE)
                state.set_aside(name, name + _BEFORE)
                if content is not None:
                    state.write(name + _AFTER, content)
            for name, content in kept.items():
                changed.append(name)
                if content is None:
                    state.remove(name)
                else:
                    os.replace(folder / (name + _AFTER), folder / name)
    except OSError:
        for name in changed:
            try:
                if state.exists(name + _BEFORE):
                    os.replace(folder / (name + _BEFORE), folder / name)
                else:
                    state.remove(name)
            except OSError as error:
                logger.error("%s could not be put as it was: %s", name, error)
        raise
    finally:
        for name in kept:
            for aside in (_BEFORE, _AFTER):
                with contextlib.suppress(OSError):
                    state.remove(name + aside)


def restore(raw: bytes) -> List[str]:
    """Put back what *raw* holds. The parts of which something is to be typed
    again. NotABackup, or OSError, and then nothing was changed."""
    parts = _parts_of(raw)
    with _nothing_changes():
        kept, missing = _to_keep(parts)
        with _history_read_again(_HISTORY in kept):
            _keep_all(kept)
    settings.apply()
    # What was known may be of another printer.
    printer_access.forget_printer()
    # Those who go on until Meepearl is started again.
    home_assistant.is_set_up_anew()
    mqtt.is_set_up_anew()
    robots.is_set_up_anew()
    return missing


# -- the page -----------------------------------------------------------------

backup_api = Blueprint("backup", __name__, url_prefix="/api/backup")
backup_api.register_error_handler(OSError, home_assistant.out_of_reach)


def _something_goes_on() -> bool:
    if printer_access.held_back():
        return True
    why: Optional[str] = updating.why_not_now()
    if why == "update_printer_silent":
        # On a new card, it is the backup that says how to reach it.
        return printer_access.may_be_printing()
    return why is not None


_NOT_NOW = {
    "code": "restore_not_now",
    "title": "Not Now",
    "description": "Nothing was changed: settings can be put back only when nothing "
    "is printing, waiting to be printed, moving or heating.",
}


_TOO_NEW = {
    "code": "backup_too_new",
    "title": "Not Put Back",
    "description": "Nothing was changed: this backup was made by a newer Meepearl. "
    "Update this one first.",
}


@backup_api.route("", methods=["GET"])
def download() -> Response:
    response = make_response(_file())
    response.headers["Content-Type"] = "application/json"
    day = time.strftime("%Y-%m-%d")
    response.headers["Content-Disposition"] = (
        f'attachment; filename="meepearl-{day}.json"'
    )
    return response


def _sent() -> bytes:
    """What was sent, or a little more of it than is taken."""
    raw = b""
    # It may come in pieces.
    while len(raw) <= _LARGEST_FILE:
        more = request.stream.read(_LARGEST_FILE + 1 - len(raw))
        if not more:
            break
        raw += more
    return raw


@backup_api.route("", methods=["POST"])
def put_back() -> Response:
    raw = _sent()
    try:
        if len(raw) > _LARGEST_FILE:
            raise NotABackup("the file is too large")
        # No print can begin meanwhile.
        with printer_access.no_print_begins():
            if _something_goes_on():
                return make_response(jsonify(_NOT_NOW), 409)
            missing = restore(raw)
    except MadeByANewer:
        return make_response(jsonify(_TOO_NEW), 400)
    except NotABackup as error:
        body = {
            "code": "backup_not_valid",
            "title": "Not Put Back",
            "description": f"Nothing was changed: {error}.",
        }
        return make_response(jsonify(body), 400)
    logger.warning("Settings were put back from a backup by %s", request.remote_addr)
    # What is under way still goes by what was set before.
    restarts = settings._can_restart()
    if restarts:
        settings._stop_soon()
    else:
        # Nobody would see otherwise why the applications get no answer.
        apps.is_set_up_anew()
    return jsonify({"to_type_again": missing, "restarts": restarts})
