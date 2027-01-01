import itertools
import logging
import os
import shutil
import subprocess
import threading
import time
import urllib.parse
from enum import Enum
from functools import partial
from pathlib import Path
from typing import (
    Any,
    Callable,
    ContextManager,
    Dict,
    Iterator,
    List,
    NoReturn,
    Optional,
    Sequence,
    Tuple,
    TypeVar,
    Union,
)

from flask import (
    Blueprint,
    Response,
    abort,
    jsonify,
    make_response,
    request,
)
from flask_wtf.csrf import generate_csrf
from pyre_extensions import none_throws

from mariner import config
from mariner.exceptions import (
    MarinerException,
    PlateMoves,
    PrintAlreadyRunning,
    PrinterBusy,
    PrintJustStarted,
    RobotWorks,
    UpdateUnderWay,
)
from mariner.file_formats import SlicedModelFile
from mariner.file_formats.layers import UnreadableLayers
from mariner.file_formats.reading import MalformedFile
from mariner.file_formats.utils import (
    UnsupportedFileFormat,
    get_file_extension,
)
from mariner.printer import PrinterState, PrintStatus, is_safe_for_printer
from mariner.server.links import printed_extensions
from mariner.server import (
    sending,
    adhesion,
    arrival,
    diagnostics,
    film,
    growth,
    home_assistant,
    how_it_goes,
    layer_picture,
    links,
    plate,
    printer_access,
    provenance,
    robots,
    supply,
    updating,
    waiting,
)
from mariner.server.durations import PastPrints
from mariner.server.files import (
    CannotMove,
    NotPrintable,
    folders,
    is_directory,
    move_entry,
    MAX_FOLDER_DEPTH,
    folder_depth,
    is_being_written,
    is_hidden_entry,
    is_kept_by_macos,
    is_macos_companion,
    printable_relative_path,
    size_and_date,
    remove_entry,
    replacing,
    resolve_entry_in_files_directory,
    resolve_in_files_directory,
    safe_filename,
    stays_in_files_directory,
    told_version,
)
from mariner.server.fit import fits, misfit, screen_of, too_tall, vat_exceeded
from mariner.server.printer_access import (
    FileInUse,
    Usage,
    last_known,
    printer_session,
    shared_status,
    stop_print,
    unless_in_use,
)
from mariner.server.pace import LayerPace
from mariner.server.providers.sdcp.history import (
    Resin,
    TaskRecord,
    kept_resin,
    kept_resin_name,
    kept_temperature,
    outcome_of,
    printed_share,
    recorder,
)
from mariner.server.resin import resin_figures, resin_of
from mariner.server.printed_files import Printed
from mariner.server.wear import exposure_of
from mariner.server.utils import (
    preview_at_hand,
    read_cached_preview,
    read_cached_sliced_model_file,
)

logger: logging.Logger = logging.getLogger(__name__)

api = Blueprint("api", __name__, url_prefix="/api")

# Last layer derived from Z, and when it was measured (time.monotonic). Z only
# identifies a layer while that layer is being exposed, so between exposures we
# hold the last known value.
_last_z_layer: Optional[int] = None
_last_z_layer_at: float = 0.0
_last_z_total_bytes: Optional[int] = None
# Requests are served by several threads, and each poll updates the estimate.
_progress_lock = threading.Lock()
# How fast the layers of this print have gone by, for the time left.
# Guarded by _progress_lock.
_pace = LayerPace()

# How close Z must be to a whole number of layers, as a fraction of a layer.
_Z_LAYER_TOLERANCE = 0.1
# Faster than any MSLA printer can expose, lift and lower. Used to tell real
# progress between two polls from a lift, which is tens of layers high.
_MAX_LAYERS_PER_SEC = 1.0
# How long to hold the last layer without a new one. Past this, most likely
# nobody was polling, and the byte position is the better guess.
_Z_LAYER_MAX_AGE_SECS = 30.0


def reset_progress_tracking() -> None:
    """Clear progress tracking state (e.g. when no print is running)."""
    with _progress_lock:
        _reset_progress_tracking_locked()


def _reset_progress_tracking_locked() -> None:
    global _last_z_layer, _last_z_layer_at, _last_z_total_bytes
    _last_z_layer = None
    _last_z_layer_at = 0.0
    _last_z_total_bytes = None
    _pace.clear()


def _layer_from_z_position(
    z_pos_mm: Optional[float],
    layer_height_mm: float,
    layer_count: int,
    total_bytes: int,
    byte_layer: int,
) -> Optional[int]:
    """Derive the layer being exposed from Z, or None if Z can't tell us.

    MSLA printers lift the plate between layers, so a poll can catch Z anywhere
    above the current layer. Most of those readings are not a whole number of
    layers and are skipped, but some are by chance, and would read as a layer
    far ahead of the real one. Two facts sort them out:

    - The plate is never below the layer being exposed, so a Z lower than our
      last layer proves that layer was wrong.
    - A real layer is at most a few ahead of the last one, and can't be past
      ``byte_layer``, because the firmware reads a layer from the file before
      exposing it. One layer of slack, as on a Mars 3 the position sometimes
      lags by that much.
    """
    with _progress_lock:
        return _layer_from_z_position_locked(
            z_pos_mm, layer_height_mm, layer_count, total_bytes, byte_layer
        )


def _layer_from_z_position_locked(
    z_pos_mm: Optional[float],
    layer_height_mm: float,
    layer_count: int,
    total_bytes: int,
    byte_layer: int,
) -> Optional[int]:
    global _last_z_layer, _last_z_layer_at, _last_z_total_bytes

    if _last_z_total_bytes != total_bytes:
        _reset_progress_tracking_locked()
        _last_z_total_bytes = total_bytes

    if z_pos_mm is None or z_pos_mm <= 0 or layer_height_mm <= 0:
        return _last_z_layer

    layer_float = z_pos_mm / layer_height_mm
    now = time.monotonic()
    elapsed_secs = now - _last_z_layer_at
    last_layer = _last_z_layer
    if last_layer is not None and (
        layer_float < last_layer - _Z_LAYER_TOLERANCE
        or elapsed_secs > _Z_LAYER_MAX_AGE_SECS
    ):
        last_layer = _last_z_layer = None

    nearest = round(layer_float)
    if abs(layer_float - nearest) > _Z_LAYER_TOLERANCE:
        return last_layer

    highest_possible = min(byte_layer + 1, layer_count)
    if last_layer is not None:
        reachable = last_layer + 1 + int(elapsed_secs * _MAX_LAYERS_PER_SEC)
        highest_possible = min(highest_possible, reachable)
    if nearest > highest_possible:
        return last_layer

    _last_z_layer = max(1, nearest)
    _last_z_layer_at = now
    return _last_z_layer


def _layer_from_byte_offset(current_byte: int, end_byte_offsets: Sequence[int]) -> int:
    """Fallback layer lookup: find first layer whose end-byte covers current_byte."""
    if current_byte <= 0 or not end_byte_offsets:
        return 1
    for i, end_byte in enumerate(end_byte_offsets):
        if current_byte <= end_byte:
            return i + 1
    return len(end_byte_offsets)


def _resolve_or_400(relative: Optional[str]) -> Path:
    """The path *relative* names inside the files directory, or a 400."""
    if relative is None:
        abort(400)
    path = resolve_in_files_directory(relative)
    if path is None:
        abort(400)
    return path


@api.errorhandler(MarinerException)
def handle_mariner_exception(exception: MarinerException) -> Tuple[Response, int]:
    if isinstance(exception, PrinterBusy):
        # Nothing went wrong: it will take the command in a moment.
        logger.info("The printer is busy: %r refused for now", request.path)
    else:
        # Where it happened goes to the logs, not to whoever asks.
        logger.warning(
            "Printer error while serving %r", request.path, exc_info=exception
        )
    return (
        jsonify(
            {
                "code": exception.get_code(),
                "title": exception.get_title(),
                "description": exception.get_description(),
            }
        ),
        exception.get_http_status(),
    )


_T = TypeVar("_T")


def _read_or_refuse(read: Callable[[Path], _T], path: Path) -> _T:
    """What *read* makes of the file at *path*, for a request about it.

    A file can be listed and still not be readable: cut short by a transfer
    that failed, damaged, or made by a slicer version Meepearl does not
    know. The client is told so in words it can show, and told apart from
    a read that failed for another reason.
    """
    try:
        return read(path)
    except FileNotFoundError:
        # Removed since the request checked that it was there.
        abort(404)
    except UnsupportedFileFormat:
        abort(400)
    except MalformedFile:
        # Reported, with the reason, when the file was read.
        body = {
            "code": "file_unreadable",
            "title": "File Cannot Be Read",
            "description": f"{path.name} cannot be read: it is incomplete, "
            "damaged, or of a kind Meepearl does not know. Transfer it again "
            "from the slicer.",
        }
        abort(make_response(jsonify(body), 422))
    except Exception:
        # The drive or the memory, say: nothing that sending the file again
        # would cure.
        logger.warning("Could not read %r", path.name, exc_info=True)
        body = {
            "code": "file_read_failed",
            "title": "File Could Not Be Read",
            "description": f"Meepearl failed to read {path.name}. Try again; "
            "if it keeps failing, the logs say why.",
        }
        abort(make_response(jsonify(body), 500))


def _read_selected_file(selected_file: str) -> Optional[SlicedModelFile]:
    """The parsed file the printer says it is printing, or None if unusable."""
    if not selected_file:
        return None
    path = resolve_in_files_directory(selected_file)
    if path is None or not os.path.isfile(path):
        return None
    try:
        return read_cached_sliced_model_file(path)
    except MalformedFile:
        return None
    except Exception:
        logger.warning(
            "Could not read %r, which is being printed", selected_file, exc_info=True
        )
        return None


# What to tell the user for each reason a file cannot change, keyed by
# FileInUse.usage. ``code`` lets a client tell the cases apart; the sentence
# is completed with what can be done about it, which depends on the
# operation (see _abort_file_in_use).
_IN_USE_ANSWERS: Dict[Usage, Tuple[str, str, str]] = {
    Usage.PRINTING: (
        "file_in_use",
        "File In Use",
        "{name} is in use by the print in progress. Wait for the print to "
        "finish or stop it first",
    ),
    Usage.JUST_STARTED: (
        "print_just_started",
        "Print Just Started",
        "{name} is in use by a print that was started a moment ago. It stays "
        "protected for half a minute, even if that print was stopped. Try "
        "again then",
    ),
    Usage.UNIDENTIFIED_PRINT: (
        "print_file_unknown",
        "Print In Progress",
        "A print is in progress and the printer did not say from which file, "
        "so {name} was left untouched. Wait for the print to finish or stop "
        "it first",
    ),
    Usage.PRINTER_UNCLEAR: (
        "printer_answer_unclear",
        "Printer Answer Unclear",
        "Meepearl could not get a clear answer from the printer, so there is "
        "no telling whether {name} is being printed, and it was left "
        "untouched. Try again in a moment",
    ),
    Usage.PRINTER_UNREACHABLE: (
        "printer_not_answering",
        "Printer Not Answering",
        "The printer did not answer, so there is no telling whether {name} "
        "is being printed, and it was left untouched. Check that the printer "
        "is on and connected, then try again",
    ),
}


def _abort_file_in_use(error: FileInUse, *, replacing_it: bool) -> NoReturn:
    """Answer 409: the file cannot change now, and say what to do about it.

    *replacing_it* is True for an upload, which has one more way out than a
    deletion: storing the file under another name.

    ``can_be_overridden`` tells the client whether repeating the request
    with ``ignore_unreachable_printer=1`` can go through, which is only the
    case when the printer is positively silent.
    """
    code, title, sentence = _IN_USE_ANSWERS[error.usage]
    description = sentence.format(name=error.path.name)
    description += ", or store the file under another name." if replacing_it else "."
    body = {
        "code": code,
        "title": title,
        "description": description,
        "can_be_overridden": error.usage is Usage.PRINTER_UNREACHABLE,
    }
    abort(make_response(jsonify(body), 409))


def _guard_for_this_request() -> Callable[[Path], ContextManager[None]]:
    """The in-use guard, relaxed if the user vouched that the printer is off.

    A client sends ``ignore_unreachable_printer=1`` after the user was told
    the printer does not answer and confirmed that it is switched off. The
    file is still refused if the printer does answer and is printing it.
    """
    return partial(unless_in_use, even_if_unreachable=_printer_declared_off())


def _printer_declared_off() -> bool:
    """Whether a printer that does not answer is to be taken for off.

    Said for this request by whoever was asked, or once and for all in
    the settings.
    """
    return (
        request.args.get("ignore_unreachable_printer") == "1"
        or config.get_assume_printer_off()
    )


def _refuse_early_if_in_use(destination: Path) -> None:
    """Raise FileInUse before anything is written, when that is already known.

    A refusal then costs nothing. A silent printer the user vouched for is
    not refused here: the guard asks it again at the moment the file is
    moved into place, which is the answer that counts. The silence
    remembered from the request that was refused spares asking here; if
    nothing recent is remembered, this check asks too, and such a request
    waits for the printer twice.
    """
    try:
        with unless_in_use(destination):
            pass
    except FileInUse as error:
        if error.usage is Usage.PRINTER_UNREACHABLE and _printer_declared_off():
            return
        raise


@api.route("/csrf_token", methods=["GET"])
def csrf_token() -> Response:
    """Give the page a token for its requests, as the page itself carries.

    For a page whose own went stale while it was open: Meepearl restarted,
    or the browser's session ended. Another site's page cannot read the
    answer.
    """
    return jsonify({"csrf_token": generate_csrf()})


def _seconds_per_layer(
    state: PrinterState, layer: int, bottom_layers: int
) -> Optional[float]:
    """The pace of the layers so far, once enough of them have been seen.

    The first *bottom_layers* are exposed much longer: they say nothing of the
    pace of the others.

    Only a print that is under way counts: a pause would pass for slow
    layers, so it starts the pace over, and so does a print not yet begun.
    """
    with _progress_lock:
        if state == PrinterState.PRINTING and layer > bottom_layers:
            _pace.observe(layer, time.monotonic())
            return _pace.seconds_per_layer()
        _pace.clear()
        return None


def _expected(expected_secs: Optional[int]) -> Dict[str, int]:
    """How long a print should take, where past prints say it: see
    ``durations``."""
    return {} if expected_secs is None else {"expected_secs": expected_secs}


def note_status(
    print_status: PrintStatus, selected_file: str
) -> Tuple[float, Dict[str, Any]]:
    """Take in what the printer said: the progress, and the print's details.

    What is remembered of the print (its layer, its pace, its place in the
    history) moves on with it. The printer is not asked anything more.
    """
    print_details: Dict[str, Any]
    sliced_model_file: Optional[SlicedModelFile] = None
    if print_status.state not in (PrinterState.IDLE, PrinterState.CLOSED):
        sliced_model_file = _read_selected_file(selected_file)

    if (
        print_status.state == PrinterState.IDLE
        or print_status.state == PrinterState.CLOSED
    ):
        # Forget the last print, or printing the same file again would
        # start from the layer the previous run ended on.
        reset_progress_tracking()
        # At rest a moment after a start, it has yet to begin.
        if (
            printer_access.is_confirmed_idle(print_status)
            and printer_access.file_just_started() is None
        ):
            printer_access.forget_last_printing()
        progress = 0.0
        print_details = {}
    elif sliced_model_file is None or (
        print_status.total_bytes is None and print_status.layer is None
    ):
        # A print is running from a file that cannot be read here: started
        # from the printer's own screen, removed since, or in a format
        # variant this build does not parse. The bytes the printer has
        # consumed still say how far along it is. Or the file is here, but
        # the printer gives neither bytes nor layer to find in it.
        total_bytes = print_status.total_bytes or 0
        progress = (
            100.0 * (print_status.current_byte or 0) / total_bytes
            if total_bytes
            else 0.0
        )
        print_details = {}
        layer, layer_count = print_status.layer, print_status.layer_count
        if layer and layer_count and layer <= layer_count:
            progress = 100.0 * (layer - 1) / layer_count
            print_details = {"current_layer": layer, "layer_count": layer_count}
        elif print_status.percent is not None:
            # Of how many layers is not known.
            progress = print_status.percent
            print_details = {"current_layer": layer} if layer else {}
        elif not total_bytes and (layer != 0 or not layer_count):
            # Not at its beginning: it does not say.
            print_details = {"progress_unknown": True}
            if layer and not layer_count:
                print_details["current_layer"] = layer
    else:
        current_byte = print_status.current_byte or 0
        layer_count = none_throws(sliced_model_file.layer_count)
        layer_height_mm = sliced_model_file.layer_height_mm

        # Z-derived layer is the ground-truth physical layer. ChiTu D: byte
        # position runs ahead of actual exposure (firmware reads/buffers
        # layers before exposing them), so Z is preferred; byte offset is
        # only a fallback for the pre-exposure ramp where Z isn't usable.
        byte_layer = _layer_from_byte_offset(
            current_byte, sliced_model_file.end_byte_offset_by_layer
        )
        z_layer: Optional[int] = None
        if print_status.state in (PrinterState.PRINTING, PrinterState.PAUSED):
            z_layer = _layer_from_z_position(
                print_status.z_pos_mm,
                layer_height_mm,
                layer_count,
                print_status.total_bytes or 0,
                byte_layer,
            )

        current_layer = z_layer if z_layer is not None else byte_layer
        if print_status.layer is not None:
            # The printer says so itself: there is nothing to work out.
            current_layer = min(max(1, print_status.layer), layer_count)

        progress = 100.0 * (current_layer - 1) / layer_count

        # Layers to go, the current one included, as progress counts them.
        layers_left = layer_count - current_layer + 1
        secs_per_layer = _seconds_per_layer(
            print_status.state, current_layer, sliced_model_file.bottom_layers
        )
        expected_secs = PastPrints().expected_secs(selected_file, sliced_model_file)
        whole_secs = expected_secs or sliced_model_file.print_time_secs
        if secs_per_layer is None:
            time_left = round(whole_secs * (100.0 - progress) / 100.0)
        else:
            time_left = round(secs_per_layer * layers_left)

        print_details = {
            "current_layer": current_layer,
            "layer_count": sliced_model_file.layer_count,
            "print_time_secs": sliced_model_file.print_time_secs,
            **_expected(expected_secs),
            "time_left_secs": time_left,
            # Where the time left comes from: the layers seen so far, or
            # while there are too few, the slicer's estimate, corrected by
            # the prints before this one where they say something of it.
            "time_left_source": (
                "observed"
                if secs_per_layer is not None
                else "file" if expected_secs is None else "history"
            ),
            # When the print ends, as seconds since 1970; None while it
            # is paused, which puts it off by the length of the pause.
            "ends_at": (
                None
                if print_status.state == PrinterState.PAUSED
                else int(time.time()) + time_left
            ),
        }

        logger.debug(
            "print_status debug: state=%s file=%r D=(%s/%s) "
            "z=%s z_layer=%s progress=%.3f layer=%s/%s",
            print_status.state.name,
            selected_file,
            current_byte,
            print_status.total_bytes,
            print_status.z_pos_mm,
            z_layer,
            progress,
            current_layer,
            layer_count,
        )

    if printer_access.is_printing(print_status):
        printer_access.note_printing(
            {
                "state": print_status.state.value,
                "selected_file": selected_file,
                "progress": progress,
                **print_details,
            }
        )

    how_it_goes.note(print_status.state, selected_file, progress, print_details)

    history = recorder()
    if history is not None:
        history.observe(
            answered=print_status.state != PrinterState.CLOSED,
            rest_told=(
                print_status.state == PrinterState.IDLE and print_status.counters_seen
            ),
            printing=print_status.state not in (PrinterState.IDLE, PrinterState.CLOSED),
            filename=selected_file,
            layer=print_details.get("current_layer", 0),
            total=print_details.get("layer_count", 0),
            screen=screen_of(sliced_model_file) if sliced_model_file else None,
            resin=resin_of(sliced_model_file) if sliced_model_file else None,
            exposure=exposure_of(sliced_model_file) if sliced_model_file else None,
            sliced_for_secs=(
                sliced_model_file.print_time_secs if sliced_model_file else None
            ),
            paused=print_status.state == PrinterState.PAUSED,
        )
    return (progress, print_details)


@api.route("/print_status", methods=["GET"])
def print_status() -> Union[str, Response]:
    print_status, selected_file = shared_status()
    progress, print_details = note_status(print_status, selected_file)
    last_seen = (
        printer_access.last_seen_printing()
        if print_status.state == PrinterState.CLOSED
        else None
    )
    weakened = supply.shown()
    not_growing = growth.shown()
    return jsonify(
        {
            "state": print_status.state.value,
            "selected_file": selected_file,
            "progress": progress,
            **print_details,
            "adhesion_check": adhesion.shown(print_status, selected_file),
            **({"only_watched": True} if links.only_watched() else {}),
            **({"last_seen": last_seen} if last_seen is not None else {}),
            **({"supply": weakened} if weakened is not None else {}),
            **({"not_growing": not_growing} if not_growing is not None else {}),
        }
    )


def _read_or_none(path: Path) -> Optional[SlicedModelFile]:
    """The file at *path*; None if it cannot be printed.

    A file with a supported extension can still fail to parse: truncated,
    corrupted in transfer, or a format variant this build does not understand.
    That must not take down a whole listing.
    """
    if get_file_extension(path.name) not in printed_extensions():
        return None
    try:
        return None if is_macos_companion(path) else read_cached_sliced_model_file(path)
    except MalformedFile:
        # Reported, with the reason, when it was read.
        return None
    except Exception:
        logger.warning(
            "Could not read %r; listing it as unprintable", path.name, exc_info=True
        )
        return None


@api.route("/list_files", methods=["GET"])
def list_files() -> Union[str, Response]:
    path = _resolve_or_400(request.args.get("path", "."))
    files_directory_resolved = config.get_files_directory().resolve()
    if not os.path.isdir(path):
        _refuse_folder_gone()
    past = PastPrints()
    with os.scandir(path) as dir_entries:
        files = []
        directories = []
        entries = []
        for dir_entry in dir_entries:
            if is_hidden_entry(dir_entry.name):
                # Something on its way in or out, or the SDCP transfer
                # folder. See files.is_hidden_entry.
                continue
            if not dir_entry.is_symlink() and is_kept_by_macos(dir_entry.path):
                continue
            # A link leading out of the files directory is listed, so
            # that it can be removed, but nothing of what it leads to is
            # read or told: not its size or its date, nor its date by
            # where it stands in the list. Only a link can lead elsewhere,
            # and only links are checked: the check looks through the
            # whole folder.
            leads_elsewhere = dir_entry.is_symlink() and not stays_in_files_directory(
                path / dir_entry.name
            )
            size_bytes, last_modified = (
                (0, 0.0) if leads_elsewhere else size_and_date(dir_entry)
            )
            entries.append((last_modified, size_bytes, leads_elsewhere, dir_entry))
        # Newest first, by the date that is told.
        entries.sort(key=lambda entry: entry[0], reverse=True)
        for last_modified, size_bytes, leads_elsewhere, dir_entry in entries:
            if is_directory(dir_entry):
                directories.append(
                    {"dirname": dir_entry.name, "last_modified": last_modified}
                )
            else:
                # Anything that is not a directory is listed as a file, a
                # dangling symbolic link included: it is reported as
                # unprintable instead of as a folder that cannot be opened.
                # (A link to a transfer in progress is listed too. Deleting
                # it removes the link at most, never the transfer, and a
                # link beside the transfer is refused outright. Another
                # name for a transfer, where the filesystem has such
                # names, is listed and opened here like any file.)
                sliced_model_file = (
                    None if leads_elsewhere else _read_or_none(path / dir_entry.name)
                )

                file_data: Dict[str, Any] = {
                    "filename": dir_entry.name,
                    "path": str(
                        (path / dir_entry.name).relative_to(files_directory_resolved)
                    ),
                    "size_bytes": size_bytes,
                    "last_modified": last_modified,
                }

                # One put there by another way than the page can have a name
                # that the printer cannot be given, or not be whole yet: no
                # print starts from it.
                if (
                    sliced_model_file
                    and is_safe_for_printer(file_data["path"])
                    and not is_being_written(path / dir_entry.name)
                ):
                    file_data = {
                        "print_time_secs": sliced_model_file.print_time_secs,
                        **_expected(
                            past.expected_secs(file_data["path"], sliced_model_file)
                        ),
                        "can_be_printed": True,
                        **file_data,
                    }
                else:
                    file_data = {
                        "can_be_printed": False,
                        **file_data,
                    }

                files.append(file_data)
        return jsonify(
            {
                "directories": directories,
                "files": files,
                "free_bytes": shutil.disk_usage(path).free,
            }
        )


def _prints_of(printed: Optional[Printed]) -> Optional[Dict[str, Any]]:
    """How often a file was printed, as the page is told; None if never."""
    if printed is None:
        return None
    return {
        "completed": printed.completed,
        "stopped": printed.stopped,
        "unknown": printed.unknown,
        "last_outcome": printed.last_outcome,
        "last_end_time": printed.last_end_time,
        "last_resin": printed.last_resin,
    }


def _still_there(filename: str) -> Optional[os.stat_result]:
    """The size and the dates of a file printed before; None if it can no
    longer be printed."""
    try:
        # Links are followed already in the path that is given back.
        path = config.get_files_directory().resolve() / printable_relative_path(
            filename
        )
        return os.stat(path)
    except (NotPrintable, OSError):
        return None


@api.route("/printed_files", methods=["GET"])
def printed_files() -> Response:
    """The files printed before that are still there, the last one first.

    No file is read, and no more are looked for than ``limit`` where it is
    given: this is asked for whenever the printer is at rest.
    """
    limit = request.args.get("limit", type=int)
    history = recorder()
    files = []
    for name, printed in history.store.printed_files() if history else []:
        if limit is not None and len(files) >= limit:
            break
        status = _still_there(name)
        if status is None:
            continue
        files.append(
            {
                "filename": os.path.basename(name),
                "path": name,
                "size_bytes": status.st_size,
                "last_modified": status.st_mtime,
                "can_be_printed": True,
                "prints": _prints_of(printed),
            }
        )
    return jsonify({"files": files})


# A file that came longer ago than this, and before the last print, is not
# offered on the dashboard any more.
_RECEIVED_WITHIN_SECS: int = 24 * 3600
# No more than these are opened to find one that can be printed.
_LOOKED_AT = 5


def _waiting_files() -> Iterator[Tuple[float, Path]]:
    """The files not printed since they came, and when that was, the last one
    first. Those of the main folder alone: it is where slicers send them."""
    root = config.get_files_directory().resolve()
    history = recorder()
    if history is None:
        # Nothing tells what was printed.
        return
    last = history.store.latest_task()
    since = time.time() - _RECEIVED_WITHIN_SECS
    if last is not None:
        since = min(since, last.begin_time)
    came = []
    try:
        with os.scandir(root) as dir_entries:
            for entry in dir_entries:
                if (
                    get_file_extension(entry.name) in printed_extensions()
                    and not entry.is_symlink()
                    and entry.is_file()
                ):
                    came.append((size_and_date(entry)[1], entry.name))
    except OSError:
        # The list of files says what is wrong with the folder.
        return
    for when, name in sorted(came, reverse=True):
        if when < since:
            return
        if last is not None and not last.finished and last.filename == name:
            # Its print ended a moment ago, and is not counted yet.
            continue
        printed = history.store.printed(name)
        if printed is None or printed.last_end_time < when:
            yield when, root / name


@api.route("/received_file", methods=["GET"])
def received_file() -> Response:
    """The file received last that waits to be printed, if there is one."""
    for when, path in itertools.islice(_waiting_files(), _LOOKED_AT):
        sliced = _read_or_none(path)
        if sliced is not None:
            found = {
                "filename": path.name,
                "path": path.name,
                "last_modified": when,
                "print_time_secs": sliced.print_time_secs,
                **_expected(PastPrints().expected_secs(path.name, sliced)),
                "can_be_printed": True,
            }
            return jsonify({"file": found})
    return jsonify({"file": None})


@api.route("/file_details", methods=["GET"])
def file_details() -> Union[str, Response]:
    filename = request.args.get("filename")
    path = _resolve_or_400(filename)
    if not os.path.isfile(path):
        abort(400)
    sliced_model_file = _read_or_refuse(read_cached_sliced_model_file, path)
    history = recorder()
    # As the printer is told it, whatever form the request used.
    known_as = path.relative_to(config.get_files_directory().resolve()).as_posix()
    return jsonify(
        {
            "filename": sliced_model_file.filename,
            "path": filename,
            "bed_size_mm": list(sliced_model_file.bed_size_mm),
            "height_mm": round(sliced_model_file.height_mm, 4),
            "layer_count": sliced_model_file.layer_count,
            "layer_height_mm": round(sliced_model_file.layer_height_mm, 4),
            "resolution": list(sliced_model_file.resolution),
            "print_time_secs": sliced_model_file.print_time_secs,
            **_expected(PastPrints().expected_secs(known_as, sliced_model_file)),
            **resin_figures(sliced_model_file.volume_ml, sliced_model_file.weight_g),
            "misfit": misfit(sliced_model_file),
            "fits": fits(sliced_model_file),
            "prints": _prints_of(history.store.printed(known_as) if history else None),
            # What the vat holds, where the print takes more than that.
            "vat_ml": vat_exceeded(sliced_model_file),
            # How high the printer goes, where the print is taller than that.
            "too_tall_mm": too_tall(sliced_model_file),
            "inside": arrival.about(path),
            # Whether its print would be paused to see that it holds, unless
            # told otherwise; None where that cannot be done.
            "adhesion_check": (
                config.get_adhesion_check()
                if adhesion.can_be_done_for(filename or "")
                else None
            ),
        }
    )


def _ended_print(task: TaskRecord, whole: Optional[Resin]) -> Dict[str, Any]:
    """A print that has ended, as the page shows it.

    *whole* is the resin its file gives for all of it, None if not known.
    """
    outcome = outcome_of(task)
    # What it took and used cannot be told where its end is not known.
    told = outcome != "unknown"
    volume, weight = whole if told and whole is not None else (0.0, 0.0)
    share = printed_share(task)
    warmth = kept_temperature(task)
    return {
        "filename": task.filename,
        "file_gone": _still_there(task.filename) is None,
        "outcome": outcome,
        "begin_time": task.begin_time,
        "end_time": task.end_time,
        "duration_secs": max(0, task.end_time - task.begin_time) if told else None,
        "layers_printed": task.already_print_layer,
        "layer_count": task.total_layer,
        **resin_figures(volume * share, weight * share),
        "resin_name": kept_resin_name(task),
        # What its video is asked by, where there is one.
        "timelapse": task.task_id if film.video_of(task.task_id) else None,
        "temperature": (
            dict(zip(("low", "high", "unit"), warmth)) if warmth is not None else None
        ),
    }


def _last_print() -> Optional[Dict[str, Any]]:
    """The newest print, once it has ended, as the page shows it."""
    history = recorder()
    task = history.store.latest_task() if history else None
    if task is None or not task.finished:
        return None
    whole = kept_resin(task)
    if whole is None and outcome_of(task) != "unknown":
        sliced_model_file = _read_selected_file(task.filename)
        whole = resin_of(sliced_model_file) if sliced_model_file else None
    return _ended_print(task, whole)


@api.route("/last_print", methods=["GET"])
def last_print() -> Response:
    """The last print that ended: its file, how it ended, how long, its resin."""
    return jsonify({"last_print": _last_print()})


# The figures of a print that add up from one print to the next.
_ADDED_UP: Tuple[str, ...] = (
    "duration_secs",
    "resin_volume_ml",
    "resin_weight_g",
    "resin_cost",
)


def _totals(prints: List[Dict[str, Any]]) -> Dict[str, Any]:
    """How many *prints* went which way, and the sum of what is known of them."""
    totals: Dict[str, Any] = {
        outcome: sum(ended["outcome"] == outcome for ended in prints)
        for outcome in ("completed", "stopped", "unknown")
    }
    for name in _ADDED_UP:
        known = [ended[name] for ended in prints if ended[name] is not None]
        totals[name] = round(sum(known), 2) if known else None
    # One for all: the costs are worked out from the settings of the moment.
    currencies = (ended["resin_currency"] for ended in prints)
    totals["resin_currency"] = next(filter(None, currencies), None)
    return totals


@api.route("/history", methods=["GET"])
def print_history() -> Response:
    """The prints that ended, newest first, and what they add up to.

    From what was noted during each print alone: no file is read, however
    many prints there are, and the printer is asked nothing.
    """
    history = recorder()
    tasks = history.store.finished_tasks() if history else []
    prints = [_ended_print(task, kept_resin(task)) for task in tasks]
    return jsonify(
        {
            # 0 where the settings say to keep no history.
            "kept_at_most": config.get_sdcp_history_limit() if history else 0,
            "prints": prints,
            "totals": _totals(prints),
        }
    )


@api.route("/upload_file", methods=["POST"])
def upload_file() -> Union[str, Response]:
    file = request.files.get("file")
    if file is None or file.filename == "":
        abort(400)
    # The name as it will be stored, then its extension: the same order as
    # the other interfaces, so that all three agree on a name with spaces
    # around it.
    filename = safe_filename(none_throws(file.filename))
    if filename is None:
        _refuse_name()
    if get_file_extension(filename) not in printed_extensions():
        _refuse_type()

    folder = request.args.get("path", ".")
    if not os.path.isdir(_resolve_or_400(folder)):
        _refuse_folder_gone()

    # The entry of that name in the folder, whatever it is at present.
    destination = resolve_entry_in_files_directory(os.path.join(folder, filename))
    if destination is None:
        abort(400)
    if os.path.isdir(destination):
        # A folder already has that name; a file cannot take its place.
        _refuse_name_is_a_folder()
    try:
        # Checked again by the guard at the moment the file is moved into
        # place, in case a print started while it was being written to disk.
        _refuse_early_if_in_use(destination)
        with replacing(destination, guard=_guard_for_this_request()) as scratch:
            file.save(str(scratch))
    except FileInUse as error:
        _abort_file_in_use(error, replacing_it=True)
    except FileNotFoundError:
        # The folder was removed while the file was being written.
        _refuse_folder_gone()
    except OSError as error:
        # No room left on the drive, most often.
        logger.warning("Could not store %r: %s", filename, error)
        body = {
            "code": "upload_not_stored",
            "title": "File Not Stored",
            "description": f"{filename} could not be stored. Check that the "
            "drive has room for it.",
        }
        abort(make_response(jsonify(body), 500))
    os.sync()
    known_as = destination.relative_to(config.get_files_directory().resolve())
    home_assistant.tell(home_assistant.Event.FILE_RECEIVED, known_as.as_posix())
    return jsonify({"success": True})


@api.route("/delete_file", methods=["POST"])
def delete_file() -> Union[str, Response]:
    filename = request.args.get("filename")
    # The entry itself, not what it leads to: deleting a symbolic link
    # removes the link, whether or not its target still exists.
    path = resolve_entry_in_files_directory(filename) if filename else None
    if path is None:
        abort(400)
    if not os.path.lexists(path):
        # Removed since the list was shown.
        _refuse_gone()
    if not (os.path.isfile(path) or os.path.islink(path)):
        abort(400)
    # Which one was shown, for whoever chose it in a list: another may have
    # taken its name since.
    wanted = request.args.get("version")
    try:
        with _guard_for_this_request()(path):
            if wanted is not None and wanted != told_version(os.lstat(path)):
                _refuse_replaced()
            remove_entry(path)
    except FileInUse as error:
        _abort_file_in_use(error, replacing_it=False)
    except FileNotFoundError:
        # Someone else removed it in the meantime.
        _refuse_gone()
    return jsonify({"success": True})


def _refuse(code: str, title: str, description: str, status: int = 400) -> NoReturn:
    """Refuse a request, saying why in words the page can show.

    With a code by which the page says it in its reader's language.
    """
    body = {
        "code": code,
        "title": title,
        "description": description,
    }
    abort(make_response(jsonify(body), status))


def _refuse_name() -> NoReturn:
    _refuse(
        "name_not_allowed",
        "Name Not Allowed",
        "This name cannot be used. Leave out apostrophes, slashes and the "
        'characters \\ : * ? " < > |, do not end it with a dot, '
        "and keep it under 255 characters.",
    )


def _refuse_only_watched() -> NoReturn:
    _refuse(
        "only_watched",
        "Printer Only Watched",
        "This printer is only watched: Meepearl shows what it does, and sends it "
        "nothing. Use its screen, or the software it came with.",
        409,
    )


def _refuse_type() -> NoReturn:
    if links.only_watched():
        _refuse_only_watched()
    kinds = ", ".join(sorted(printed_extensions()))
    _refuse(
        "type_not_supported",
        "Kind Of File Not Taken",
        f"This is not a file the printer can print. It takes: {kinds}.",
    )


def _refuse_name_is_a_folder() -> NoReturn:
    _refuse(
        "name_is_a_folder",
        "Name Taken By A Folder",
        "This is the name of a folder, not of a file.",
    )


def _refuse_gone() -> NoReturn:
    _refuse(
        "file_gone",
        "File No Longer There",
        "This file is no longer there: it was removed or renamed since the "
        "list was shown.",
        404,
    )


def _refuse_replaced() -> NoReturn:
    _refuse(
        "file_replaced",
        "File Replaced",
        "Another file has taken this name since the list was shown: nothing "
        "was deleted.",
        409,
    )


def _refuse_folder_gone() -> NoReturn:
    _refuse(
        "folder_gone",
        "Folder No Longer There",
        "This folder is no longer there: it was removed or renamed since "
        "the list was shown.",
        404,
    )


_CANNOT_MOVE: Dict[str, Tuple[str, str, str]] = {
    CannotMove.NAME_TAKEN: (
        "name_taken",
        "Name Already Taken",
        "A file or a folder of this name is already there, and nothing was "
        "changed. Choose another name or another folder.",
    ),
    CannotMove.INTO_ITSELF: (
        "folder_into_itself",
        "Folder Into Itself",
        "A folder cannot be moved into itself, or into a folder inside it.",
    ),
    CannotMove.TOO_DEEP: (
        "folder_too_deep",
        "Too Many Folders Deep",
        f"Folders can be {MAX_FOLDER_DEPTH} levels deep at most. Choose a folder "
        "higher up.",
    ),
    CannotMove.TRANSFER: (
        "transfer_in_progress",
        "Transfer In Progress",
        "A file is being sent into this folder. Try again once it is in.",
    ),
}


@api.route("/folders", methods=["GET"])
def list_folders() -> Response:
    """Where a file can be moved to, besides the top folder."""
    return jsonify({"folders": folders()})


@api.route("/move", methods=["POST"])
def move() -> Response:
    """Give a file or a folder another name, another folder, or both."""
    asked = request.args.get("path", "")
    path = resolve_entry_in_files_directory(asked) if asked else None
    if path is None:
        abort(400)
    name = safe_filename(request.args.get("name", path.name))
    if name is None:
        _refuse_name()
    folder = request.args.get("folder")
    # Renamed alone, it stays where it is.
    parent = path.parent if folder is None else _resolve_or_400(folder)
    if not os.path.isdir(parent):
        _refuse_folder_gone()
    if not os.path.lexists(path):
        _refuse_gone()
    if not os.path.isdir(path) and (
        get_file_extension(name) != get_file_extension(path.name)
    ):
        _refuse(
            "kind_changed",
            "End Of The Name Changed",
            "The end of the name, after its last dot, says what the file is: "
            "leave it as it was.",
        )
    destination = resolve_entry_in_files_directory(str(parent / name))
    if destination is None:
        abort(400)
    root = None
    try:
        with _guard_for_this_request()(path):
            move_entry(path, destination)
            root = config.get_files_directory().resolve()
            history = recorder()
            if history:
                history.store.file_moved(
                    path.relative_to(root).as_posix(),
                    destination.relative_to(root).as_posix(),
                )
    except FileInUse as error:
        _abort_file_in_use(error, replacing_it=False)
    except CannotMove as error:
        _refuse(*_CANNOT_MOVE[error.reason])
    except FileNotFoundError:
        _refuse_gone()
    except OSError as error:
        logger.warning("Could not move %r: %s", path.name, error)
        _refuse(
            "not_moved",
            "Not Moved",
            "The name or the folder could not be changed: the name may be too "
            "long, or the drive read-only. Meepearl's log says more.",
        )
    os.sync()
    return jsonify({"path": destination.relative_to(root).as_posix()})


@api.route("/create_directory", methods=["POST"])
def create_directory() -> Union[str, Response]:
    safe_name = safe_filename(request.args.get("name", type=str))
    if safe_name is None:
        _refuse_name()

    parent = _resolve_or_400(request.args.get("path", "."))
    if not os.path.isdir(parent):
        _refuse_folder_gone()
    new_path = parent / safe_name
    if folder_depth(new_path) > MAX_FOLDER_DEPTH:
        _refuse(
            "folder_too_deep",
            "Too Many Folders Deep",
            f"Folders can be {MAX_FOLDER_DEPTH} levels deep at most. Create this one "
            "higher up.",
        )

    try:
        os.mkdir(new_path)
    except FileExistsError:
        _refuse(
            "folder_exists",
            "Name Already Taken",
            "A folder or a file of this name is already there. Give the "
            "folder another name.",
        )
    except OSError as error:
        # A path longer than the system takes, a drive that is full.
        logger.warning("Could not make the folder %r: %s", safe_name, error)
        _refuse(
            "folder_not_created",
            "Folder Not Made",
            "The folder could not be made: its name may be too long, or "
            "the drive full. Meepearl's log says more.",
        )
    return jsonify({"success": True})


def _shown_as(name: str) -> str:
    """A ``Content-Disposition`` header for what is shown, named *name*.

    Shown where it was asked for, and named for whoever saves it. Not sent
    as a file to save: a download starts or not as the file exists or not,
    and a page of another site that has the browser ask could tell which.

    A header carries plain characters only. The name is given in full in
    the form made for any script, and in plain characters, with the others
    replaced, for clients that only know the older form.
    """
    plain = "".join(
        character if " " <= character < "\x7f" and character not in '"\\' else "_"
        for character in name
    )
    encoded = urllib.parse.quote(name, safe="")
    return f"inline; filename=\"{plain}\"; filename*=UTF-8''{encoded}"


def _printing_now() -> bool:
    known = last_known()
    return known is not None and known[0].state in (
        PrinterState.STARTING_PRINT,
        PrinterState.PRINTING,
        PrinterState.PAUSED,
    )


@api.route("/file_preview", methods=["GET"])
def file_preview() -> Response:
    filename = request.args.get("filename")
    path = _resolve_or_400(filename)
    if not os.path.isfile(path):
        abort(400)

    if request.args.get("while_printing") == "0" and _printing_now():
        # One of many, in a list: a print is not to be slowed down for it.
        kept = preview_at_hand(path)
        if kept is None:
            abort(404)
        preview_bytes = kept
    else:
        preview_bytes = _read_or_refuse(read_cached_preview, path)

    response = make_response(preview_bytes)
    response.headers.set("Content-Type", "image/png")
    response.headers.set("Content-Disposition", _shown_as(f"{path.name}.png"))

    return response


@api.route("/layer_picture", methods=["GET"])
def show_layer_picture() -> Response:
    """The picture of one layer of a file, the first being 1."""
    path = _resolve_or_400(request.args.get("filename"))
    layer = request.args.get("layer", type=int)
    if layer is None or layer < 1 or not os.path.isfile(path):
        abort(400)
    picture = None
    try:
        picture = layer_picture.draw(path, layer - 1)
    except layer_picture.Later:
        _refuse(
            "layer_later",
            "Ask Again Later",
            "Another layer was drawn just now. The next one comes in a moment.",
            503,
        )
    except (
        UnreadableLayers,
        UnsupportedFileFormat,
        MalformedFile,
        IndexError,
        OSError,
    ) as error:
        # It may be so of every layer of a print.
        logger.debug("No picture of layer %s of %r: %s", layer, path.name, error)
        _refuse(
            "layer_not_shown",
            "Layer Not Shown",
            "The layers of this file cannot be shown.",
            404,
        )
    response = make_response(picture)
    response.headers.set("Content-Type", "image/png")
    return response


class PrinterCommand(Enum):
    START_PRINT = "start_print"
    PAUSE_PRINT = "pause_print"
    RESUME_PRINT = "resume_print"
    CANCEL_PRINT = "cancel_print"
    REBOOT = "reboot"


def _asked_adhesion_check() -> Optional[bool]:
    """What the request says of the check of adhesion; None if nothing."""
    asked = request.args.get("adhesion_check")
    if asked is None:
        return None
    if asked not in ("true", "false"):
        abort(400)
    return asked == "true"


def _asked_finish() -> Optional[int]:
    """In how many seconds the print is to be over; None if not said."""
    asked = request.args.get("finish_in")
    if asked is None:
        return None
    if not (asked.isascii() and asked.isdigit() and len(asked) <= 7):
        abort(400)
    return int(asked)


def _asked_stir() -> Optional[int]:
    """For how many minutes the resin is to be stirred before; None if not."""
    asked = request.args.get("stir")
    if asked is None:
        return None
    if not (asked.isascii() and asked.isdigit() and len(asked) <= 2):
        abort(400)
    minutes = int(asked)
    if not 1 <= minutes <= plate.LONGEST_MINUTES:
        abort(400)
    return minutes


def _starts_in(filename: str, finish_in: int, stir: Optional[int]) -> int:
    """When to start printing *filename* for it to be over by then."""
    name = printable_relative_path(filename)
    path = resolve_in_files_directory(name)
    if path is None:
        abort(400)
    sliced = _read_or_refuse(read_cached_sliced_model_file, path)
    lasts = PastPrints().expected_secs(name, sliced) or sliced.print_time_secs
    if lasts <= 0:
        raise waiting.Refused("finish_unknown")
    if stir is not None:
        lasts += 60 * stir + waiting.STIR_BESIDES_SECS
    if finish_in < lasts:
        raise waiting.Refused("finish_too_soon")
    if finish_in - lasts > waiting.LATEST_SECS:
        raise waiting.Refused("finish_too_late")
    return finish_in - lasts


def _started_or_waiting(filename: str) -> Optional[Response]:
    """Start printing *filename*, or have it wait until it is warm enough, or
    until it is time for it to be over when it was asked.
    Raises what ``start_print`` does. What is answered, unless it started."""
    warmth, waits = request.args.get("warmth"), request.args.get("waiting")
    check_adhesion = _asked_adhesion_check()
    if warmth not in (None, "wait", "ignore"):
        abort(400)
    finish_in = _asked_finish()
    if finish_in is not None and (warmth is not None or waits is not None):
        abort(400)
    stir = _asked_stir()
    if stir is not None and waits is not None:
        # That was said when it was asked to wait.
        abort(400)
    is_near = provenance.is_local(request.remote_addr)
    if stir is not None:
        if not is_near:
            return plate.refusal("stir_local_only")
        if not plate.is_possible():
            return plate.refusal("plate_by_cable_only")
    is_stirred = False
    try:
        if warmth == "wait" or finish_in is not None:
            if not is_near:
                return waiting.refusal("wait_local_only")
            starts_in = (
                None if finish_in is None else _starts_in(filename, finish_in, stir)
            )
            waiting.ask(filename, check_adhesion, starts_in, stir)
            return jsonify({"success": True, **waiting.shown()})
        if waits is not None:
            is_stirred = waiting.start_by_hand(
                filename, check_adhesion, waits, is_near=is_near
            )
        else:
            asked = waiting.question() if warmth is None else None
            if asked is not None:
                return waiting.refusal(**asked)
            is_stirred = waiting.start_by_hand(filename, check_adhesion, None, stir)
    except waiting.Refused as error:
        return waiting.refusal(error.code)
    except plate.Refused as error:
        return plate.refusal(error.code)
    return jsonify({"success": True, "stirring": True}) if is_stirred else None


@api.route("/printer/command/<command>", methods=["POST"])
def printer_command(command: str) -> Union[str, Response]:
    printer_command = None
    try:
        printer_command = PrinterCommand(command)
    except ValueError:
        abort(404)

    if links.only_watched():
        _refuse_only_watched()

    if printer_command == PrinterCommand.START_PRINT:
        filename = request.args.get("filename")
        if filename is None:
            abort(400)
        try:
            answered = _started_or_waiting(filename)
            if answered is not None:
                return answered
        except NotPrintable as error:
            if error.reason == NotPrintable.MISSING:
                # A folder with a name that looks like a file is there, not
                # gone: said as the upload says it.
                folder = resolve_in_files_directory(filename)
                if folder is not None and os.path.isdir(folder):
                    _refuse_name_is_a_folder()
                _refuse_gone()
            if error.reason == NotPrintable.UNSUPPORTED:
                _refuse_type()
            if error.reason == NotPrintable.INCOMPLETE:
                _refuse(
                    "file_being_written",
                    "File Not Whole Yet",
                    "This file is still being copied. Try again once the copy "
                    "is over.",
                    409,
                )
            _refuse_name()
        except UpdateUnderWay:
            return updating.refusal("update_under_way")
        except PlateMoves:
            return plate.refusal("plate_moving")
        except RobotWorks:
            return robots.refusal("robot_at_work")
        except PrintAlreadyRunning as error:
            just_started = isinstance(error, PrintJustStarted)
            body = {
                "code": "print_just_started" if just_started else "print_in_progress",
                "title": error.get_title(),
                "description": error.get_description(),
            }
            abort(make_response(jsonify(body), 409))
        if config.get_printer_link()[0] != links.SERIAL:
            # It starts once the printer has the file.
            return jsonify({"success": True, "sending": True})
        return jsonify({"success": True})

    if printer_command == PrinterCommand.CANCEL_PRINT:
        stop_print()
        return jsonify({"success": True})

    with printer_session() as printer:
        if printer_command == PrinterCommand.PAUSE_PRINT:
            printer.pause_printing()
        elif printer_command == PrinterCommand.RESUME_PRINT:
            printer.resume_printing()
        elif printer_command == PrinterCommand.REBOOT:
            printer.reboot()
        return jsonify({"success": True})


_HOST_COMMAND_TIMEOUT_SECS = 15


def _run_host_command(command: List[str]) -> None:
    """Run a command that stops or restarts the host; 503 if it is refused.

    The command returns at once when it is accepted. It is refused when the
    account Meepearl runs under has no right to it, which the answer must
    say: started and forgotten, a refusal looked like a host that would
    not go down.
    """
    try:
        done = subprocess.run(
            command, capture_output=True, timeout=_HOST_COMMAND_TIMEOUT_SECS
        )
        failure = None if done.returncode == 0 else done.stderr[:500]
    except (OSError, subprocess.TimeoutExpired) as error:
        failure = error
    if failure is None:
        return
    logger.warning("Host command %r was not carried out: %r", command, failure)
    body = {
        "code": "host_command_refused",
        "title": "Command Refused",
        "description": "The computer Meepearl runs on did not accept the "
        "command. Meepearl may not have the right to stop or restart it.",
    }
    abort(make_response(jsonify(body), 503))


@api.route("/diagnostics", methods=["GET"])
def diagnostic_report() -> Response:
    """What the printer and the computer are, for the diagnostics page.

    Answered on the local network alone (see ``provenance``).
    """
    return jsonify(diagnostics.report())


def _would_lose_a_print() -> bool:
    """Whether a print goes on that needs this computer, as far as is known."""
    if config.get_printer_link()[0] != links.SERIAL:
        # The printer has the whole file, once it was sent.
        return sending.path_under_way() is not None
    if printer_access.file_just_started() is not None:
        return True
    try:
        status, _ = printer_access.read_status()
    except MarinerException:
        return printer_access.may_be_printing()
    if printer_access.is_printing(status):
        return True
    if printer_access.is_confirmed_idle(status):
        return False
    # Silent, or an answer that settles nothing.
    return printer_access.may_be_printing()


def _stop_host(command: List[str]) -> Response:
    """Run what stops or restarts the computer. While a print goes on, only
    where the request says that it is to be lost."""
    # No print begins between the look and the command.
    with printer_access.no_print_begins():
        if printer_access.held_back():
            return updating.refusal("update_under_way")
        if request.args.get("lose_print") != "true" and _would_lose_a_print():
            _refuse(
                "print_would_be_lost",
                "Print Under Way",
                "A print is under way, and needs this computer: it would be lost.",
                409,
            )
        _run_host_command(command)
    return jsonify({"success": True})


@api.route("/host/shutdown", methods=["POST"])
def host_shutdown() -> Union[str, Response]:
    logger.warning("Host shutdown requested via API")
    return _stop_host(["systemctl", "--no-ask-password", "poweroff"])


@api.route("/host/reboot", methods=["POST"])
def host_reboot() -> Union[str, Response]:
    logger.warning("Host reboot requested via API")
    return _stop_host(["systemctl", "--no-ask-password", "reboot"])
