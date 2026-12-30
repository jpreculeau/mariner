"""Translation layer between SDCP concepts and Meepearl's printer/file code.

Everything in here is blocking (serial I/O, filesystem walks). The asyncio
service calls it through an executor so the event loop keeps serving the
WebSocket while the printer is being polled.
"""

import logging
import os
import shutil
import uuid as uuid_module
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple, Type

from mariner import config
from mariner.file_formats.utils import get_file_extension
from mariner.server.links import printed_extensions
from mariner.exceptions import PrintAlreadyRunning
from mariner.printer import PrinterState, has_control_character
from mariner.server.api import _layer_from_byte_offset
from mariner.server.files import (
    NotPrintable,
    holds_a_transfer_in_progress,
    is_directory,
    is_kept_by_macos,
    is_regular_file,
    move_aside,
    remove_entry,
    resolve_entry_in_files_directory,
    resolve_in_files_directory,
    stays_in_files_directory,
)
from mariner.server.fit import screen_of
from mariner.server.printer_access import (
    TRANSIENT_ERRORS as _TRANSIENT_ERRORS,
    FileInUse,
    printer_session,
    shared_status,
    start_print,
    stop_print,
    unless_in_use,
)
from mariner.server.providers.sdcp import constants, identity
from mariner.server.providers.sdcp.history import Resin, Screen
from mariner.server.resin import resin_of
from mariner.server.wear import Exposure, exposure_of
from mariner.server.providers.sdcp.thumbnails import png_to_bmp
from mariner.server.utils import (
    read_cached_preview,
    read_cached_sliced_model_file,
    retry,
)

logger: logging.Logger = logging.getLogger(__name__)

_FAILURES: Tuple[Type[Exception], ...] = _TRANSIENT_ERRORS + (OSError,)

# Hardware the protocol can describe but that most MSLA printers do not
# have. Reported only when config says the machine is fitted with it, since
# SDCP's 0 means "disconnected" rather than "not fitted".
# How many recent files to try when deriving the machine's resolution and
# build volume. More than one so a single unreadable file does not leave the
# printer advertising 0x0.
GEOMETRY_SAMPLE_FILES: int = 5

# Only used when the board cannot be reached and config sets nothing.
FALLBACK_FIRMWARE_VERSION: str = "V1.0.0"

OPTIONAL_DEVICES: Dict[str, str] = {
    "x_motor": "XMotorStatus",
    "rotate_motor": "RotateMotorStatus",
}

# Meepearl's printer state maps onto an SDCP top-level status plus a printing
# sub-status. Meepearl cannot see the lift/drop phases the protocol models, so
# an active print always reports EXPOSURING.
_STATE_MAP: Dict[PrinterState, Tuple[int, int]] = {
    PrinterState.IDLE: (
        constants.MachineStatus.IDLE,
        constants.PrintStatus.IDLE,
    ),
    PrinterState.CLOSED: (
        constants.MachineStatus.IDLE,
        constants.PrintStatus.IDLE,
    ),
    PrinterState.STARTING_PRINT: (
        constants.MachineStatus.PRINTING,
        constants.PrintStatus.HOMING,
    ),
    PrinterState.PRINTING: (
        constants.MachineStatus.PRINTING,
        constants.PrintStatus.EXPOSURING,
    ),
    PrinterState.PAUSED: (
        constants.MachineStatus.PRINTING,
        constants.PrintStatus.PAUSED,
    ),
}


def strip_storage_prefix(path: str) -> str:
    """Drop the ``/local/`` or ``/usb/`` prefix SDCP uses for storage roots.

    Meepearl has a single files directory, so both roots resolve to it.
    """
    value = path or ""
    if not has_control_character(value):
        # Only then: trimming would quietly drop a line break at either
        # end, and turn a name that must be refused for printing into
        # another one that is not.
        value = value.strip()
    for prefix in (constants.LOCAL_PREFIX, constants.USB_PREFIX):
        if value.startswith(prefix):
            return value.removeprefix(prefix)
        # The storage itself, as the client names it when opening it.
        if value == prefix.rstrip("/"):
            return ""
    return value.lstrip("/")


class PrinterBridge:
    """Renders SDCP payloads from the printer and file state.

    Access to the printer itself is serialized by ``printer_access``.
    """

    def __init__(self) -> None:
        self._previous_status: int = int(constants.MachineStatus.IDLE)
        # Read once from the board and kept: it cannot change while running,
        # and every attribute report would otherwise cost a serial round trip.
        self._firmware_version: Optional[str] = None
        # And of the printer reached that way.
        self._firmware_of: Tuple[str, str] = config.get_printer_link()
        # Whether the last status read was an answer of the printer.
        self.printer_answered: bool = True
        # The layer under way, where the printer says so itself.
        self.told_layer: Optional[int] = None
        self.told_layer_count: Optional[int] = None
        # Whether it said, counters included, that it is printing nothing.
        self.rest_told: bool = False
        # The screen that the file being printed was made for, if known.
        self.screen: Optional[Screen] = None
        # And what it says the whole print takes of resin.
        self.resin: Optional[Resin] = None
        # And how long it says its layers are exposed.
        self.exposure: Optional[Exposure] = None

    # -- printer reads -------------------------------------------------

    def _read_printer(self) -> Tuple[PrinterState, str, int, int, Optional[float]]:
        status, selected = shared_status()
        self.printer_answered = status.state != PrinterState.CLOSED
        self.told_layer = status.layer
        self.told_layer_count = status.layer_count
        self.rest_told = status.state == PrinterState.IDLE and status.counters_seen
        return (
            status.state,
            selected or "",
            status.current_byte or 0,
            status.total_bytes or 0,
            status.z_pos_mm,
        )

    def snapshot_status(self, *, transferring: bool = False) -> Dict[str, Any]:
        state, selected, current_byte, total_bytes, _z = self._read_printer()
        machine_status, print_status = _STATE_MAP.get(
            state,
            (constants.MachineStatus.IDLE, constants.PrintStatus.IDLE),
        )

        if transferring:
            machine_status = constants.MachineStatus.FILE_TRANSFERRING

        self.screen = None
        self.resin = None
        self.exposure = None
        current_layer = 0
        total_layer = 0
        total_ticks = 0
        current_ticks = 0

        if selected and state not in (PrinterState.IDLE, PrinterState.CLOSED):
            sliced = self._read_sliced(selected)
            if sliced is not None:
                self.screen = screen_of(sliced)
                self.resin = resin_of(sliced)
                self.exposure = exposure_of(sliced)
                total_layer = sliced.layer_count or 0
                current_layer = _layer_from_byte_offset(
                    current_byte, sliced.end_byte_offset_by_layer
                )
                if self.told_layer is not None:
                    current_layer = min(max(1, self.told_layer), max(1, total_layer))
                total_ticks = int((sliced.print_time_secs or 0) * 1000)
                if total_layer:
                    progress = max(0.0, min(1.0, (current_layer - 1) / total_layer))
                    current_ticks = int(total_ticks * progress)
            elif self.told_layer and self.told_layer_count:
                # The file is not here: what the printer says of it is.
                total_layer = self.told_layer_count
                current_layer = min(self.told_layer, total_layer)

        payload = {
            "CurrentStatus": [int(machine_status)],
            "PreviousStatus": int(self._previous_status),
            "PrintScreen": 0,
            "ReleaseFilm": 0,
            "TempOfUVLED": 0,
            "TimeLapseStatus": 0,
            "TempOfBox": 0,
            "TempTargetBox": 0,
            "PrintInfo": {
                "Status": int(print_status),
                "CurrentLayer": current_layer,
                "TotalLayer": total_layer,
                "CurrentTicks": current_ticks,
                "TotalTicks": total_ticks,
                "Filename": selected,
                "ErrorNumber": int(constants.PrintError.NONE),
                "TaskId": self._task_id(selected),
            },
        }
        self._previous_status = int(machine_status)
        return payload

    def snapshot_attributes(self) -> Dict[str, Any]:
        files_dir = config.get_files_directory()
        try:
            usage = shutil.disk_usage(files_dir)
            remaining = usage.free
        except OSError:
            remaining = 0

        firmware = self.firmware_version()
        resolution, xyz_size = self._machine_geometry()

        return {
            "Name": self.printer_name(),
            "MachineName": config.get_sdcp_machine_name(),
            "BrandName": config.get_sdcp_brand_name(),
            "ProtocolVersion": constants.PROTOCOL_VERSION,
            "FirmwareVersion": firmware,
            "Resolution": resolution,
            "XYZsize": xyz_size,
            "MainboardIP": identity.get_local_ip(),
            "MainboardID": identity.get_mainboard_id(),
            "NumberOfVideoStreamConnected": 0,
            "MaximumVideoStreamAllowed": 0,
            "NetworkStatus": "eth",
            "UsbDiskStatus": 1,
            # Meepearl proxies files and print control but has no camera.
            "Capabilities": ["FILE_TRANSFER", "PRINT_CONTROL"],
            "SupportFileType": [
                ext.lstrip(".").upper() for ext in printed_extensions()
            ],
            "DevicesStatus": self._devices_status(),
            "ReleaseFilmMax": 0,
            "TempOfUVLEDMax": 0,
            "CameraStatus": 0,
            "RemainingMemory": remaining,
            "TLPNoCapPos": 0.0,
            "TLPStartCapPos": 0.0,
            "TLPInterLayers": 0,
        }

    def printer_name(self) -> str:
        return config.get_printer_display_name() or "Meepearl"

    def firmware_version(self) -> str:
        """The board's real firmware version, e.g. ``V4.5.0_1.0_e13_LCDE1``.

        Config wins if set. Otherwise it is read from the board once via
        M4002, falling back to a placeholder only if the board cannot be
        reached, so clients see the measured value rather than an invented
        one.
        """
        configured = config.get_sdcp_firmware_version()
        if configured:
            return configured

        link = config.get_printer_link()
        if self._firmware_version is None or self._firmware_of != link:
            self._firmware_version = self._read_firmware_version()
            self._firmware_of = link
        return self._firmware_version or FALLBACK_FIRMWARE_VERSION

    def known_firmware_version(self) -> str:
        """The firmware version if it is already known, without asking.

        For callers that must not wait on the printer, such as the discovery
        reply, which is sent from the event loop. Returns the placeholder
        until ``firmware_version`` has read the real one.
        """
        return (
            config.get_sdcp_firmware_version()
            or self._firmware_version
            or FALLBACK_FIRMWARE_VERSION
        )

    def _read_firmware_version(self) -> Optional[str]:
        try:
            with printer_session() as printer:
                version = retry(
                    printer.get_firmware_version,
                    _TRANSIENT_ERRORS,
                    num_retries=2,
                )
        except _TRANSIENT_ERRORS:
            return None
        except OSError as exc:
            logger.debug("SDCP: could not read firmware version: %s", exc)
            return None
        logger.info("SDCP: printer firmware version is %s", version)
        return str(version)

    def _devices_status(self) -> Dict[str, int]:
        """The device self-check report.

        Meepearl cannot read any of these sensors over the ChiTu serial link,
        so this reports "no fault detected" rather than inventing failures.
        Hardware that is not fitted is omitted instead of being reported as
        0, which the protocol defines as disconnected and clients surface as
        an error.
        """
        devices: Dict[str, int] = {
            "TempSensorStatusOfUVLED": 1,
            "LCDStatus": 1,
            "SgStatus": 1,
            "ZMotorStatus": 1,
            "RelaseFilmState": 1,
        }
        fitted = config.get_sdcp_optional_devices()
        for name, field in OPTIONAL_DEVICES.items():
            if name in fitted:
                devices[field] = 1
        return devices

    def _machine_geometry(self) -> Tuple[str, str]:
        """Resolution and build volume, from config or a sliced file.

        Several files are tried, newest first, because a single unreadable
        one (truncated, or a format variant this build cannot parse) would
        otherwise leave the machine reporting 0x0.
        """
        resolution = config.get_sdcp_resolution()
        xyz_size = config.get_sdcp_xyz_size()
        if resolution and xyz_size:
            return (resolution, xyz_size)

        derived_resolution = ""
        derived_xyz = ""
        for filename in self._printable_files_newest_first(GEOMETRY_SAMPLE_FILES):
            sliced = self._read_sliced(filename)
            if sliced is None:
                continue
            try:
                width, height = sliced.resolution
                bed = sliced.bed_size_mm
                derived_resolution = f"{width}x{height}"
                derived_xyz = f"{bed[0]:g}x{bed[1]:g}x{bed[2]:g}"
            except (TypeError, ValueError, IndexError):
                continue
            break

        return (
            resolution or derived_resolution or "0x0",
            xyz_size or derived_xyz or "0x0x0",
        )

    def _printable_files_newest_first(self, limit: int) -> List[str]:
        files_dir = config.get_files_directory()
        supported = printed_extensions()
        candidates: List[Tuple[float, str]] = []
        try:
            with os.scandir(files_dir) as entries:
                for entry in entries:
                    if not is_regular_file(entry):
                        continue
                    if get_file_extension(entry.name) not in supported:
                        continue
                    if is_kept_by_macos(entry.path):
                        continue
                    candidates.append((entry.stat().st_mtime, entry.name))
        except OSError:
            return []
        candidates.sort(reverse=True)
        return [name for _mtime, name in candidates[:limit]]

    def _read_sliced(self, filename: str) -> Optional[Any]:
        path = resolve_in_files_directory(filename)
        if path is None or not os.path.isfile(path):
            return None
        try:
            return read_cached_sliced_model_file(path)
        except Exception as exc:  # parsing failures must not break status
            logger.debug("SDCP: could not parse %s: %s", filename, exc)
            return None

    def resin_estimate(self, filename: str) -> Optional[Tuple[float, float]]:
        """The slicer's (volume in ml, weight in g) for *filename*, if known."""
        sliced = self._read_sliced(filename)
        return resin_of(sliced) if sliced is not None else None

    def has_preview(self, filename: str) -> bool:
        """Whether a preview for *filename* can actually be produced.

        Rendering rather than trusting the extension: a supported extension
        is no guarantee the file parses, and advertising a Thumbnail address
        that then 404s leaves the client showing a broken image. The render
        is remembered, so the GET that follows costs nothing extra.
        """
        path = resolve_in_files_directory(filename)
        if path is None or not os.path.isfile(path):
            return False
        if get_file_extension(filename) not in printed_extensions():
            return False
        return self.render_preview(filename) is not None

    def render_preview(self, filename: str) -> Optional[bytes]:
        """PNG preview bytes for *filename*, or None if it cannot be made."""
        path = resolve_in_files_directory(filename)
        if path is None or not os.path.isfile(path):
            return None
        try:
            return read_cached_preview(path)
        except Exception as exc:
            logger.debug("SDCP: no preview for %s: %s", filename, exc)
            return None

    def render_thumbnail(self, filename: str) -> Optional[bytes]:
        """BMP thumbnail bytes for *filename*, or None if it cannot be made.

        See ``thumbnails`` for why SDCP clients get a BMP rather than the PNG
        the web interface uses.
        """
        preview = self.render_preview(filename)
        if preview is None:
            return None
        try:
            return png_to_bmp(preview)
        except Exception as exc:
            logger.debug("SDCP: could not convert the preview of %s: %s", filename, exc)
            return None

    def _task_id(self, filename: str) -> str:
        if not filename:
            return ""
        seed = f"{identity.get_mainboard_id()}:{filename}"
        return uuid_module.uuid5(uuid_module.NAMESPACE_URL, seed).hex

    # -- print control -------------------------------------------------

    def start_print(self, filename: str, start_layer: int = 0) -> int:
        try:
            start_print(strip_storage_prefix(filename))
        except NotPrintable as error:
            if error.reason == NotPrintable.UNSUPPORTED:
                return int(constants.PrintCtrlAck.UNKNOWN_FORMAT)
            if error.reason == NotPrintable.INCOMPLETE:
                logger.warning("SDCP: start print refused: the file is not whole yet")
                return int(constants.PrintCtrlAck.FILEIO_FAILED)
            return int(constants.PrintCtrlAck.NOT_FOUND)
        except PrintAlreadyRunning:
            logger.warning("SDCP: start print refused: a print is running")
            return int(constants.PrintCtrlAck.BUSY)
        except _TRANSIENT_ERRORS as exc:
            logger.warning("SDCP: start print failed: %r", exc)
            return int(constants.PrintCtrlAck.FILEIO_FAILED)
        except OSError as exc:
            logger.warning("SDCP: start print failed: %r", exc)
            return int(constants.PrintCtrlAck.BUSY)
        return int(constants.PrintCtrlAck.OK)

    @staticmethod
    def _acknowledged(action: str, command: Callable[[], None]) -> int:
        """Run *command* and give the ack code for how it went."""
        try:
            command()
        except _FAILURES as exc:
            logger.warning("SDCP: %s failed: %r", action, exc)
            return int(constants.PrintCtrlAck.BUSY)
        return int(constants.PrintCtrlAck.OK)

    @staticmethod
    def _pause() -> None:
        with printer_session() as printer:
            printer.pause_printing()

    @staticmethod
    def _resume() -> None:
        with printer_session() as printer:
            printer.resume_printing()

    def pause_print(self) -> int:
        return self._acknowledged("pause", self._pause)

    def stop_print(self) -> int:
        return self._acknowledged("stop", stop_print)

    def resume_print(self) -> int:
        return self._acknowledged("resume", self._resume)

    # -- file management -----------------------------------------------

    def list_files(self, url: str) -> List[Dict[str, Any]]:
        if url.strip() in ("", "/"):
            return self._list_storages()
        relative = strip_storage_prefix(url)
        directory = resolve_in_files_directory(relative)
        if directory is None or not os.path.isdir(directory):
            return []

        files_dir = config.get_files_directory().resolve()
        try:
            usage = shutil.disk_usage(directory)
            total_size = usage.total
        except OSError:
            total_size = 0

        supported = printed_extensions()
        entries: List[Dict[str, Any]] = []
        try:
            with os.scandir(directory) as scan:
                for entry in sorted(scan, key=lambda e: e.name):
                    if entry.name.startswith("."):
                        continue
                    # Only a link can lead elsewhere, and only links are
                    # checked: the check looks through the whole folder.
                    if entry.is_symlink() and not stays_in_files_directory(
                        Path(entry.path)
                    ):
                        # A symbolic link leading out of the files
                        # directory, or to a transfer in progress. Not
                        # something a client may be shown.
                        continue
                    # Under its own name, which is the one a client can
                    # print or delete it by, not the name of its target.
                    rel = (directory / entry.name).relative_to(files_dir)
                    display = f"{constants.LOCAL_PREFIX}{rel.as_posix()}"
                    if is_directory(entry):
                        entries.append(
                            {
                                "name": display,
                                "usedSize": 0,
                                "totalSize": total_size,
                                "storageType": 0,
                                "type": 0,
                            }
                        )
                    elif get_file_extension(entry.name) in supported:
                        try:
                            size = entry.stat().st_size
                        except OSError:
                            # A link whose target is gone. It must not cut
                            # the listing short.
                            continue
                        entries.append(
                            {
                                "name": display,
                                "usedSize": size,
                                "totalSize": total_size,
                                "storageType": 0,
                                "type": 1,
                            }
                        )
        except OSError as exc:
            logger.warning("SDCP: listing %s failed: %s", directory, exc)
        return entries

    def _list_storages(self) -> List[Dict[str, Any]]:
        """The storages at the root of the file tree.

        ChituManager draws every entry of the "/" listing as a storage card
        and opens it by name, so files listed here show up as storages that
        open empty. Meepearl has one files directory, offered as the internal
        storage.
        """
        try:
            usage = shutil.disk_usage(config.get_files_directory())
            used, total = usage.used, usage.total
        except OSError:
            used, total = 0, 0
        return [
            {
                "name": constants.LOCAL_PREFIX.rstrip("/"),
                "usedSize": used,
                "totalSize": total,
                "storageType": 0,
                "type": 0,
            }
        ]

    def delete(self, file_list: Any, folder_list: Any) -> List[Any]:
        """Delete the given paths, returning the ones that could not be removed.

        Both arguments come straight from the client and are expected to be
        lists of path strings. Anything else is reported as a failure and
        left alone, as is the file of the print in progress or a folder
        holding it.
        """
        failures: List[Any] = []

        for raw in _as_list(file_list):
            path = self._deletable(raw)
            if path is None or not (os.path.isfile(path) or os.path.islink(path)):
                failures.append(raw)
                continue
            try:
                with unless_in_use(path):
                    remove_entry(path)
            except (FileInUse, OSError) as exc:
                logger.warning("SDCP: not deleting %r: %s", raw, exc)
                failures.append(raw)

        for raw in _as_list(folder_list):
            path = self._deletable(raw)
            if path is None or not os.path.isdir(path):
                failures.append(raw)
                continue
            if os.path.islink(path):
                # A link to a folder is listed as one, so this is how a
                # client removes it. The link goes; what it leads to stays.
                try:
                    with unless_in_use(path):
                        remove_entry(path)
                except (FileInUse, OSError) as exc:
                    logger.warning("SDCP: not deleting %r: %s", raw, exc)
                    failures.append(raw)
                continue
            if holds_a_transfer_in_progress(path):
                # An upload through another interface is being written in
                # there. Removing the folder would take it away with it.
                # (One that begins after this check is not seen; it then
                # fails for want of its folder, and nothing else is lost.)
                logger.warning("SDCP: not deleting %r: a transfer is in progress", raw)
                failures.append(raw)
                continue
            # Removing a large folder takes time, and the guard holds off
            # print starts and other guarded changes meanwhile. So the
            # folder is only moved aside under the guard, which is instant,
            # and removed once they are no longer held off.
            try:
                with unless_in_use(path):
                    doomed = move_aside(path)
            except (FileInUse, OSError) as exc:
                logger.warning("SDCP: not deleting %r: %s", raw, exc)
                failures.append(raw)
                continue
            try:
                shutil.rmtree(doomed)
            except OSError as exc:
                # Part of it could not be removed. What is left goes back
                # under its own name, so it stays visible and can be dealt
                # with, instead of lingering under a hidden one.
                logger.warning("SDCP: could not delete all of %r: %s", raw, exc)
                failures.append(raw)
                try:
                    os.rename(doomed, path)
                except OSError:
                    pass

        return failures

    @staticmethod
    def _deletable(raw: Any) -> Optional[Path]:
        """The entry *raw* names inside the files directory, if it names one.

        The entry itself: for a symbolic link, the link and not its target.
        """
        if not isinstance(raw, str):
            return None
        return resolve_entry_in_files_directory(strip_storage_prefix(raw))


def _as_list(value: Any) -> List[Any]:
    """*value* if the client sent a list, otherwise a list holding it.

    A bare string must not be walked character by character as if each one
    were a path to delete.
    """
    if value is None:
        return []
    return value if isinstance(value, list) else [value]
