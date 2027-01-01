"""What is answered to the applications, put as OctoPrint's documentation has it.

Everything in here may wait for the printer or the drive: the service calls it
from a thread. What is not known is said to be unknown (null, or an empty
object), and never made up: a resin printer has neither a nozzle nor a bed.
"""

import os
import shutil
import time
from itertools import islice
from pathlib import Path
from typing import Any, Callable, Dict, List, NamedTuple, Optional, Tuple
from urllib.parse import quote

from mariner import config
from mariner.file_formats.utils import get_file_extension
from mariner.own_version import own_version
from mariner.printer import PrinterState, PrintStatus
from mariner.server import links, printer_access, sending
from mariner.server.api import note_status
from mariner.server.files import (
    is_hidden_entry,
    is_macos_companion,
    printable_files,
    resolve_in_files_directory,
)
from mariner.server.links import printed_extensions
from mariner.server.printer_access import printer_session, read_status, shared_status
from mariner.server.providers.sdcp.history import recorder
from mariner.server.utils import read_cached_sliced_model_file

API_VERSION = "0.1"
# The applications go by it to know what they may ask for. They compare it as
# text: "1.10" would come before "1.9".
AS_VERSION = "1.9.3"

# What is told of the files, for an answer that a Raspberry Pi can make.
MOST_FILES = 1000

_TEXTS: Dict[PrinterState, str] = {
    PrinterState.IDLE: "Operational",
    PrinterState.STARTING_PRINT: "Starting",
    PrinterState.PRINTING: "Printing",
    PrinterState.PAUSED: "Paused",
    PrinterState.CLOSED: "Offline",
}
# Where the time left comes from: see ``note_status``.
_ORIGINS: Dict[Optional[str], str] = {
    "observed": "estimate",
    "history": "average",
    "file": "analysis",
}


class Look(NamedTuple):
    """How the printer was found, for everybody who asks at about that time."""

    state: PrinterState
    file: str
    # None where the printer does not say.
    progress: Optional[float]
    details: Dict[str, Any]
    position: Optional[int]
    height: Optional[float]
    begun_at: Optional[int]
    # How high the print is and will be, where its file tells.
    heights: Optional[Tuple[float, float]] = None

    @property
    def answers(self) -> bool:
        return self.state != PrinterState.CLOSED

    @property
    def is_printing(self) -> bool:
        return self.state not in (PrinterState.IDLE, PrinterState.CLOSED)


# Said when the printer has yet to be heard, and takes long to answer.
UNHEARD = Look(PrinterState.CLOSED, "", None, {}, None, None, None)


def _heights(path: str, layer: Optional[int]) -> Optional[Tuple[float, float]]:
    here = resolve_in_files_directory(path) if layer is not None else None
    if here is None or layer is None:
        return None
    try:
        # Read once already, for the progress.
        there = read_cached_sliced_model_file(here)
        return round(layer * there.layer_height_mm, 2), round(there.height_mm, 2)
    except Exception:
        # Reported, with the reason, where the file is listed on the page.
        return None


def look() -> Look:
    """Read the status as the page does, which is also how prints are followed."""
    status, selected = shared_status()
    progress, details = note_status(status, selected)
    printing = printer_access.is_printing(status)
    history = recorder() if printing else None
    task = history.store.open_task() if history is not None else None
    known = printing and not details.get("progress_unknown")
    return Look(
        state=status.state,
        file=selected if printing else "",
        progress=progress if known else None,
        details=details,
        position=status.current_byte if printing else None,
        height=status.z_pos_mm if printing else None,
        begun_at=task.begin_time if task and task.filename == selected else None,
        heights=_heights(selected, details.get("current_layer")) if printing else None,
    )


# -- the printer --------------------------------------------------------------


def state_of(look: Look) -> Dict[str, Any]:
    paused = look.state == PrinterState.PAUSED
    return {
        "text": _TEXTS[look.state],
        "flags": {
            "operational": look.answers,
            "printing": look.is_printing and not paused,
            "paused": paused,
            "pausing": False,
            "resuming": False,
            "cancelling": False,
            "finishing": False,
            "ready": look.state == PrinterState.IDLE,
            "error": False,
            "closedOrError": not look.answers,
            "sdReady": False,
        },
    }


def warmth(celsius: Optional[float]) -> Dict[str, Any]:
    """What the sensor says, as that of an enclosure; nothing without one."""
    if celsius is None:
        return {}
    return {"chamber": {"actual": celsius, "target": None, "offset": 0}}


def printer(look: Look, celsius: Optional[float]) -> Dict[str, Any]:
    return {
        "state": state_of(look),
        "temperature": warmth(celsius),
        "sd": {"ready": False},
    }


def _file_of(path: str) -> Dict[str, Any]:
    if not path:
        return dict.fromkeys(("name", "display", "path", "origin", "size", "date"))
    size, date = None, None
    # The printer may print a file that is not here.
    here = resolve_in_files_directory(path)
    if here is not None:
        try:
            found = os.stat(here)
            size, date = found.st_size, int(found.st_mtime)
        except OSError:
            pass
    name = os.path.basename(path)
    return {
        "name": name,
        "display": name,
        "path": path,
        "origin": "local",
        "size": size,
        "date": date,
    }


def job(look: Look) -> Dict[str, Any]:
    details = look.details
    whole = details.get("expected_secs") or details.get("print_time_secs")
    return {
        "job": {
            "file": _file_of(look.file),
            "estimatedPrintTime": whole,
            "averagePrintTime": details.get("expected_secs"),
            "lastPrintTime": None,
            "filament": {},
            "user": None,
        },
        "progress": _progress(look),
        "state": _TEXTS[look.state],
    }


def _progress(look: Look) -> Dict[str, Any]:
    if look.state == PrinterState.IDLE:
        # Not null: OctoPod goes on showing the last figures while it gets none.
        # That nothing prints is said by the flags of the state.
        nothing: Dict[str, Any] = {"filepos": None, "printTimeLeftOrigin": None}
        return {**nothing, "completion": 0.0, "printTime": 0, "printTimeLeft": 0}
    left = look.details.get("time_left_secs")
    begun = look.begun_at
    return {
        "completion": None if look.progress is None else round(look.progress, 2),
        "filepos": look.position,
        "printTime": None if begun is None else max(0, int(time.time()) - begun),
        "printTimeLeft": left,
        "printTimeLeftOrigin": (
            None if left is None else _ORIGINS.get(look.details.get("time_left_source"))
        ),
    }


def current(look: Look, celsius: Optional[float]) -> Dict[str, Any]:
    """What is sent again and again through the socket."""
    now, told = time.time(), job(look)
    said = warmth(celsius)
    return {
        "state": state_of(look),
        "job": told["job"],
        "progress": told["progress"],
        "currentZ": look.height,
        "offsets": {},
        "resends": {"count": 0, "transmitted": 0, "ratio": 0},
        "temps": [{"time": int(now), **said}] if said else [],
        "logs": [],
        "messages": [],
        "busyFiles": (
            [{"origin": "local", "path": look.file}] if look.is_printing else []
        ),
        "markings": [],
        "serverTime": now,
    }


def layers(look: Look) -> Optional[Dict[str, Any]]:
    """The layer, in the words of an addition to OctoPrint that the applications
    listen to (DisplayLayerProgress): OctoPrint itself has none for it."""
    layer = look.details.get("current_layer")
    if not look.is_printing or layer is None:
        return None
    count = look.details.get("layer_count")
    # All four are needed, and as text.
    height, whole = look.heights or (None, None)
    return {
        "plugin": "DisplayLayerProgress-websocket-payload",
        "data": {
            "currentLayer": str(layer),
            "totalLayer": "-" if count is None else str(count),
            "currentHeightFormatted": "-" if height is None else f"{height:g} mm",
            "totalHeightFormatted": "-" if whole is None else f"{whole:g} mm",
        },
    }


class Refused(Exception):
    def __init__(self, status: int, text: str) -> None:
        super().__init__(text)
        self.status = status
        self.text = text


NOT_ANSWERING = "The printer does not answer."
NOT_FROM_HERE = (
    "Not from an application: only pausing, resuming and stopping a print are. For "
    "the rest, use Meepearl's page."
)
_START_ON_THE_PAGE = (
    "Start prints on Meepearl's page: it asks whether the plate is empty first."
)


def _can_be_stopped(status: PrintStatus) -> bool:
    return (
        printer_access.is_printing(status)
        # Not begun yet, or not said to be.
        or sending.path_under_way() is not None
        or printer_access.file_just_started() is not None
        or printer_access.plate_is_moving()
        # Silent, or it answers without a word of a print.
        or (
            not printer_access.is_confirmed_idle(status)
            and printer_access.may_be_printing()
        )
    )


def command(given: Dict[str, Any], is_still_let: Callable[[], bool]) -> str:
    """Do what is asked of the print under way, as the page's buttons do; what
    was done. Raises Refused, or what the printer led to.

    *is_still_let* says whether the key is still good, and this still on. It is
    asked last: the printer can take seconds to answer, and either end meanwhile.
    """

    def make_sure() -> None:
        if not is_still_let():
            raise Refused(403, "This is no longer allowed.")

    asked, action = given.get("command"), given.get("action", "toggle")
    if asked in ("start", "restart"):
        raise Refused(409, _START_ON_THE_PAGE)
    if asked not in ("pause", "cancel") or (
        asked == "pause" and action not in ("pause", "resume", "toggle")
    ):
        raise Refused(400, "There is no such command.")
    if links.only_watched():
        raise Refused(409, "This printer is only watched: it is sent nothing.")
    # Read now: what to do goes by it.
    status, _ = read_status()
    if asked == "cancel":
        if not _can_be_stopped(status):
            raise Refused(409, "Nothing is printing.")
        make_sure()
        printer_access.stop_print()
        return "stop"
    if status.state == PrinterState.CLOSED:
        raise Refused(409, NOT_ANSWERING)
    if not printer_access.is_printing(status):
        raise Refused(409, "Nothing is printing.")
    paused = status.state == PrinterState.PAUSED
    if action == "toggle":
        action = "resume" if paused else "pause"
    if (action == "pause") != paused:
        with printer_session() as printer:
            make_sure()
            if paused:
                printer.resume_printing()
            else:
                printer.pause_printing()
    return str(action)


# -- the files ----------------------------------------------------------------


def _address(base: str, path: str) -> str:
    # From its bytes: a name need not be in UTF-8.
    return f"{base}/api/files/local/{quote(os.fsencode(path))}"


def _entry(path: str, base: str) -> Dict[str, Any]:
    return {
        **_file_of(path),
        "type": "machinecode",
        "typePath": ["machinecode", "gcode"],
        "refs": {"resource": _address(base, path)},
        "gcodeAnalysis": {},
        "prints": {},
    }


def _tree(base: str) -> List[Dict[str, Any]]:
    root: List[Dict[str, Any]] = []
    folders: Dict[str, List[Dict[str, Any]]] = {"": root}
    top = config.get_files_directory().resolve()

    def inside(folder: str) -> List[Dict[str, Any]]:
        if folder not in folders:
            above, _, name = folder.rpartition("/")
            folders[folder] = []
            inside(above).append(
                {
                    "name": name,
                    "display": name,
                    "path": folder,
                    "origin": "local",
                    "type": "folder",
                    "typePath": ["folder"],
                    "children": folders[folder],
                    "size": None,
                    "date": None,
                    "refs": {"resource": _address(base, folder)},
                }
            )
        return folders[folder]

    for path in islice(printable_files(), MOST_FILES):
        relative = path.relative_to(top).as_posix()
        inside(relative.rpartition("/")[0]).append(_entry(relative, base))
    return root


def _without_what_is_inside(entries: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return [
        {**one, "children": []} if one["type"] == "folder" else one for one in entries
    ]


def files(base: str, recursive: bool) -> Dict[str, Any]:
    entries = _tree(base)
    try:
        room = shutil.disk_usage(config.get_files_directory())
        free, total = room.free, room.total
    except OSError:
        free, total = None, None
    return {
        "files": entries if recursive else _without_what_is_inside(entries),
        "free": free,
        "total": total,
    }


def file(base: str, path: str, recursive: bool) -> Optional[Dict[str, Any]]:
    """A file, or a folder with what is in it; None if it is not listed."""
    here = _listed_file(path)
    if here is not None:
        return _with_its_time(_entry(path, base), here)
    entries, found = _tree(base), None
    parts = Path(path).parts
    for part in parts:
        found = next((one for one in entries if one["name"] == part), None)
        if found is None:
            return None
        entries = found.get("children", [])
    if found is None or found["type"] != "folder":
        return None
    return (
        found if recursive else {**found, "children": _without_what_is_inside(entries)}
    )


def _listed_file(path: str) -> Optional[Path]:
    """The file at *path*, if it is one that ``printable_files`` gives: without
    going through all of them."""
    here = resolve_in_files_directory(path)
    if (
        here is None
        or any(
            one in ("", ".", "..") or is_hidden_entry(one) for one in path.split("/")
        )
        or get_file_extension(path) not in printed_extensions()
        or is_macos_companion(here)
    ):
        return None
    try:
        return here if here.is_file() else None
    except OSError:
        # A name too long for the drive, for one.
        return None


def _with_its_time(found: Dict[str, Any], here: Path) -> Dict[str, Any]:
    try:
        secs = read_cached_sliced_model_file(here).print_time_secs
    except Exception:
        # Reported, with the reason, where the file is listed on the page.
        secs = None
    if secs:
        found["gcodeAnalysis"] = {"estimatedPrintTime": secs}
    return found


# -- the server ---------------------------------------------------------------


def _name() -> str:
    return config.get_printer_display_name() or "Meepearl"


def version() -> Dict[str, Any]:
    return {
        "api": API_VERSION,
        "server": AS_VERSION,
        "text": f"Meepearl {own_version()}, not OctoPrint",
    }


def connected() -> Dict[str, Any]:
    """The first thing said through the socket."""
    said = version()
    return {
        "version": said["server"],
        "display_version": said["text"],
        "branch": None,
        "python_version": "",
        "plugin_hash": "",
        "config_hash": "",
        "debug": False,
        "safe_mode": None,
        "online": True,
        "permissions": [],
    }


GUEST: Dict[str, Any] = {
    "name": None,
    "groups": ["guests"],
    "permissions": [],
    "needs": {},
}


def user(name: str, sees: bool) -> Dict[str, Any]:
    """Who holds a key, and what it is good for."""
    return {
        "name": name,
        "groups": ["users"],
        "permissions": ["STATUS", "SETTINGS_READ", "FILES_LIST", "PRINT"]
        + (["WEBCAM"] if sees else []),
        "needs": {},
    }


def settings(camera: Optional[str]) -> Dict[str, Any]:
    """*camera* is the address its pictures begin with, if there is one."""
    return {
        "api": {"allowCrossOrigin": False},
        "appearance": {
            "name": _name(),
            "color": "default",
            "colorTransparent": False,
            "colorIcon": True,
            "defaultLanguage": "_default",
            "showFahrenheitAlso": False,
            "fuzzyTimes": True,
            "closeModalsWithClick": True,
        },
        "feature": {
            "temperatureGraph": False,
            "sdSupport": False,
            "keyboardControl": False,
            "gcodeViewer": False,
            "printStartConfirmation": True,
            "printCancelConfirmation": True,
        },
        "folder": {},
        "gcodeAnalysis": {},
        "plugins": {},
        "printer": {},
        "scripts": {"gcode": {}},
        "serial": {},
        "server": {"commands": {}, "onlineCheck": {}, "pluginBlacklist": {}},
        "slicing": {},
        "system": {"actions": [], "events": None},
        "temperature": {"profiles": [], "cutoff": 0, "sendAutomatically": False},
        "terminalFilters": [],
        "webcam": {
            "webcamEnabled": camera is not None,
            "timelapseEnabled": False,
            "streamUrl": f"{camera}/stream" if camera else None,
            "snapshotUrl": f"{camera}/picture" if camera else None,
            "streamRatio": "4:3",
            "streamTimeout": 5,
            "streamWebrtcIceServers": [],
            "snapshotTimeout": 15,
            "flipH": False,
            "flipV": False,
            "rotate90": False,
            "bitrate": "",
            "ffmpegPath": "",
            "watermark": False,
        },
    }


def _volume() -> Dict[str, Any]:
    said = str((config.get_printer_profile() or {}).get("xyz_size") or "")
    try:
        width, depth, height = (float(one) for one in said.lower().split("x"))
    except ValueError:
        width = depth = height = 0.0
    return {
        "formFactor": "rectangular",
        "origin": "lowerleft",
        "width": width,
        "depth": depth,
        "height": height,
        "custom_box": False,
    }


def printer_profiles(base: str, is_warmth_known: bool) -> Dict[str, Any]:
    profile = config.get_printer_profile() or {}
    model = f"{profile.get('brand') or ''} {profile.get('model') or ''}".strip()
    axis = {"speed": 0, "inverted": False}
    return {
        "profiles": {
            "_default": {
                "id": "_default",
                "name": _name(),
                "model": model or "Meepearl",
                "color": "default",
                "default": True,
                "current": True,
                "resource": f"{base}/api/printerprofiles/_default",
                "heatedBed": False,
                "heatedChamber": is_warmth_known,
                "volume": _volume(),
                "axes": {name: dict(axis) for name in ("x", "y", "z", "e")},
                "extruder": {
                    "count": 0,
                    "offsets": [],
                    "nozzleDiameter": 0.0,
                    "sharedNozzle": False,
                },
            }
        }
    }


def connection(look: Look) -> Dict[str, Any]:
    port = "Meepearl"
    return {
        "current": {
            "state": _TEXTS[look.state],
            "port": port if look.answers else None,
            "baudrate": None,
            "printerProfile": "_default",
        },
        "options": {
            # OctoApp asks again and again to connect where there is one.
            "ports": [port] if look.answers else [],
            "baudrates": [],
            "printerProfiles": [{"id": "_default", "name": _name()}],
            "portPreference": port,
            "baudratePreference": None,
            "printerProfilePreference": "_default",
            "autoconnect": True,
        },
    }
