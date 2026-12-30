"""What Meepearl can tell of itself, for the diagnostics page.

``report`` is what the page shows and what it offers to download. Every
field comes from a source named here and fits a pattern: nothing is copied
from the configuration, the requests or the log, so that no password, name,
address or path can get in. A part that cannot be read is None.

The problems it noted since it started: what it said at WARNING or above,
in the log, as far as it is safe to show. The log itself is out of reach of
the account Meepearl runs under, and holds addresses.
"""

import importlib.metadata
import logging
import platform
import re
import shutil
from collections import deque
from pathlib import Path
from typing import Any, Callable, Deque, Dict, List, Optional

from mariner import config, exchanges, printer
from mariner.server import links, printer_access

_KEPT = 20
_PATTERN_CHARS = 200

_MODEL = Path("/proc/device-tree/model")
_OS_RELEASE = Path("/etc/os-release")
_HWMON = Path("/sys/class/hwmon")
_WORDS: re.Pattern[str] = re.compile(r"[A-Za-z0-9 .,()+/_-]{1,80}")
# Only the short names: a name under /dev/serial/by-id has the serial number
# of the adapter in it.
_DEVICE: re.Pattern[str] = re.compile(r"/dev/(?:tty(?:AMA|S|USB|ACM)\d{1,3}|serial\d)")
_PRETTY_NAME: re.Pattern[str] = re.compile(r'PRETTY_NAME="?([^"\n]*)"?', re.MULTILINE)

Note = Dict[str, Any]


class ProblemNotes(logging.Handler):
    """Keep the last problems the code of Meepearl said, and count them all.

    Of a record only when, the level, the logger, the pattern of the message
    and the class of the exception are kept; never the values that fill the
    pattern in, nor the exception's message. That is safe because every such
    call of the code gives its pattern as a literal (a test sees to it): a
    pattern built from values before it is given would carry them in.
    """

    def __init__(self) -> None:
        super().__init__(level=logging.WARNING)
        self._notes: Deque[Note] = deque(maxlen=_KEPT)
        self.since_start = 0

    def emit(self, record: logging.LogRecord) -> None:
        self.since_start += 1
        pattern = record.msg if isinstance(record.msg, str) else "(not a text)"
        kind = record.exc_info[0] if record.exc_info else None
        self._notes.append(
            {
                "at": int(record.created),
                "level": record.levelname,
                "where": record.name,
                "what": pattern[:_PATTERN_CHARS],
                "error": kind.__name__ if kind else None,
            }
        )

    def recent(self) -> List[Note]:
        """The notes, the newest first."""
        return list(reversed(self._notes))


problems = ProblemNotes()


def note_problems() -> None:
    """Start noting the problems of Meepearl. Safe to call again."""
    mariner_logger = logging.getLogger("mariner")
    if problems not in mariner_logger.handlers:
        mariner_logger.addHandler(problems)


def _words(text: Optional[str]) -> Optional[str]:
    """*text* if it is plain words, else None."""
    return text if text is not None and _WORDS.fullmatch(text) else None


def _read(path: Path) -> Optional[str]:
    try:
        return path.read_text(errors="replace").strip("\0 \r\n")
    except OSError:
        return None


def _under_voltage() -> Optional[bool]:
    """Whether the supply is under voltage now, if this computer says."""
    try:
        sensors = sorted(_HWMON.glob("hwmon*"))
    except OSError:
        return None
    for sensor in sensors:
        if _read(sensor / "name") == "rpi_volt":
            alarm = _read(sensor / "in0_lcrit_alarm")
            return None if alarm not in ("0", "1") else alarm == "1"
    return None


def _meepearl() -> Dict[str, Any]:
    try:
        version: Optional[str] = importlib.metadata.version("meepearl")
    except importlib.metadata.PackageNotFoundError:
        version = None
    return {"version": _words(version)}


def _computer() -> Dict[str, Any]:
    release = _read(_OS_RELEASE)
    pretty = _PRETTY_NAME.search(release) if release else None
    return {
        "model": _words(_read(_MODEL)),
        "system": _words(pretty.group(1) if pretty else None),
        "kernel": _words(platform.release()),
        "python": platform.python_version(),
        "under_voltage": _under_voltage(),
    }


# As the printers reached over the network tell it: not in four numbers, as an
# address is.
_VERSION: re.Pattern[str] = re.compile(
    r"[Vv]?[0-9]{1,5}(\.[0-9]{1,5}){1,2}([+-]?[A-Za-z][0-9A-Za-z.+-]{0,20})?"
)


def _printer() -> Dict[str, Any]:
    port = config.get_printer_serial_port()
    known = printer_access.last_known()
    firmware = printer_access.firmware_version()
    port_state, port_error = printer.port_state()
    port = port if _DEVICE.fullmatch(port) else "(other)"
    link, _ = config.get_printer_link()
    # Shown only in the shape of a version, whatever the printer said.
    shape = exchanges.FIRMWARE_VERSION if link == links.SERIAL else _VERSION
    if firmware is not None and not shape.fullmatch(firmware):
        firmware = None
    if link != links.SERIAL:
        # Which way, and not where to.
        port = link if link in links.KINDS else "(other)"
        port_state, port_error = "network", None
    return {
        "port": port,
        "baudrate": config.get_printer_baudrate(),
        "port_state": port_state,
        "port_error": port_error,
        "state": known[0].state.name if known else None,
        "state_age_secs": int(known[1]) if known else None,
        # True only when the last answer carried the print counters and
        # showed nothing printing; a bare "ok" does not confirm it.
        "idle_confirmed": bool(
            known
            and known[0].state == printer.PrinterState.IDLE
            and known[0].counters_seen
        ),
        "firmware": firmware,
    }


def _room(folder: Any) -> Optional[Dict[str, int]]:
    try:
        usage = shutil.disk_usage(folder)
    except OSError:
        return None
    return {"free_bytes": usage.free, "total_bytes": usage.total}


def _safely(read: Callable[[], Any]) -> Any:
    try:
        return read()
    except (OSError, ValueError):
        return None


def report() -> Dict[str, Any]:
    """What the diagnostics page shows. The parts are read one by one: a
    part that cannot be read is None, the others are given."""
    return {
        "meepearl": _safely(_meepearl),
        "computer": _safely(_computer),
        "printer": _safely(_printer),
        "room": {
            "files": _safely(lambda: _room(config.get_files_directory())),
            "spool": _safely(lambda: _room(config.get_spool_directory())),
        },
        "exchanges": exchanges.recent(),
        "problems": problems.recent(),
        "problems_since_start": problems.since_start,
    }
