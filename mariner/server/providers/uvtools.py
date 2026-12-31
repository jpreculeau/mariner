"""UVTools network print provider.

Exposes endpoints compatible with UVTools' remote printer feature.
UVTools sends raw binary file bodies (not multipart) and substitutes
``{0}`` in configured URL paths with the filename.  It only inspects
the HTTP status code, so successful responses return 200 with a short
JSON body.

Recommended UVTools configuration for Meepearl
----------------------------------------------
Host : <Meepearl IP>
Port : the one in the clear, under ``[http]`` (5050 when no configuration
       sets one): not the port of the page over HTTPS
Extensions : ctb;cbddlp;fdg;photon, with ;goo added for a printer that Meepearl
       reaches by SDCP v3

=============  ======  =======================
Operation      Method  Request path
=============  ======  =======================
UploadFile     POST    uvtools/upload/{0}
PrintFile      GET     uvtools/print/{0}
DeleteFile     GET     uvtools/delete/{0}
PausePrint     GET     uvtools/pause
ResumePrint    GET     uvtools/resume
StopPrint      GET     uvtools/stop
GetFiles       GET     uvtools/files
PrintStatus    GET     uvtools/status
PrinterInfo    GET     uvtools/info
=============  ======  =======================
"""

import logging
import os
from pathlib import Path
from typing import IO, Tuple, Union

from flask import Blueprint, Response, abort, jsonify, request

from mariner import config
from mariner.file_formats.utils import get_file_extension
from mariner.server.links import printed_extensions
from mariner.exceptions import MarinerException, PrintAlreadyRunning, PrinterBusy
from mariner.printer import PrinterState
from mariner.server.providers.base import NetworkPrintProvider
from mariner.server import home_assistant
from mariner.server.files import (
    NotPrintable,
    is_kept_by_macos,
    is_regular_file,
    modification_time,
    remove_entry,
    replacing,
    resolve_entry_in_files_directory,
    resolve_in_files_directory,
    safe_filename,
    stays_in_files_directory,
)
from mariner.server.printer_access import (
    FileInUse,
    printer_session,
    shared_status,
    start_print,
    stop_print,
    unless_in_use,
)
from mariner.server.utils import read_cached_sliced_model_file

logger: logging.Logger = logging.getLogger(__name__)

# How much of an upload is read and written at a time.
_PIECE_BYTES: int = 1024 * 1024


def _write_as_it_arrives(stream: IO[bytes], path: Path) -> int:
    """Write what *stream* gives to the file at *path*; how many bytes.

    A piece at a time: the web server has it in a file where uploads
    wait, and read whole into memory it could be larger than what the
    board has. A file past the largest size allowed does
    not get this far: the web server refuses it first.
    """
    received = 0
    with open(path, "wb") as file:
        while True:
            piece = stream.read(_PIECE_BYTES)
            if not piece:
                break
            received += len(piece)
            file.write(piece)
    return received


class UVToolsProvider(NetworkPrintProvider):
    @property
    def name(self) -> str:
        return "uvtools"

    @property
    def enabled(self) -> bool:
        return config.get_uvtools_enabled()

    def register_routes(self, blueprint: Blueprint) -> None:
        blueprint.register_error_handler(MarinerException, self._printer_error)
        blueprint.add_url_rule(
            "/upload/<filename>",
            endpoint="upload_file",
            view_func=self._upload_file,
            methods=["POST", "PUT"],
        )
        blueprint.add_url_rule(
            "/print/<filename>",
            endpoint="print_file",
            view_func=self._print_file,
            methods=["GET", "POST"],
        )
        blueprint.add_url_rule(
            "/delete/<filename>",
            endpoint="delete_file",
            view_func=self._delete_file,
            methods=["GET", "POST"],
        )
        blueprint.add_url_rule(
            "/pause",
            endpoint="pause_print",
            view_func=self._pause_print,
            methods=["GET", "POST"],
        )
        blueprint.add_url_rule(
            "/pause/<filename>",
            endpoint="pause_print_with_file",
            view_func=self._pause_print,
            methods=["GET", "POST"],
        )
        blueprint.add_url_rule(
            "/resume",
            endpoint="resume_print",
            view_func=self._resume_print,
            methods=["GET", "POST"],
        )
        blueprint.add_url_rule(
            "/resume/<filename>",
            endpoint="resume_print_with_file",
            view_func=self._resume_print,
            methods=["GET", "POST"],
        )
        blueprint.add_url_rule(
            "/stop",
            endpoint="stop_print",
            view_func=self._stop_print,
            methods=["GET", "POST"],
        )
        blueprint.add_url_rule(
            "/stop/<filename>",
            endpoint="stop_print_with_file",
            view_func=self._stop_print,
            methods=["GET", "POST"],
        )
        blueprint.add_url_rule(
            "/files",
            endpoint="get_files",
            view_func=self._get_files,
            methods=["GET"],
        )
        blueprint.add_url_rule(
            "/status",
            endpoint="print_status",
            view_func=self._print_status,
            methods=["GET"],
        )
        blueprint.add_url_rule(
            "/info",
            endpoint="printer_info",
            view_func=self._printer_info,
            methods=["GET"],
        )

    # ------------------------------------------------------------------
    # Handlers
    # ------------------------------------------------------------------

    @staticmethod
    def _printer_error(error: MarinerException) -> Tuple[Response, int]:
        """Answer 500 when the printer turns a command down or does not answer.

        Handled here so that it is not left to be logged as an unhandled
        error, with the request path, client text, as it came.
        """
        logger.warning("UVTools: printer command failed: %r", error)
        return jsonify({"success": False}), 500

    def _upload_file(self, filename: str) -> Union[str, Response]:
        """Accept a raw-binary file upload.

        UVTools streams the file bytes directly in the request body
        (no multipart, no form fields).  The filename comes from the
        URL path.
        """
        safe_name = safe_filename(filename)
        if safe_name is None:
            logger.warning("UVTools: refusing unsafe filename %r", filename)
            abort(400)

        ext = get_file_extension(safe_name)
        if ext not in printed_extensions():
            abort(400)

        # The entry of that name, not what it leads to: a file stored onto
        # a symbolic link takes the place of the link.
        dest = resolve_entry_in_files_directory(safe_name)
        if dest is None:
            abort(400)

        if os.path.isdir(dest):
            # A folder already has that name; a file cannot take its place.
            abort(400)
        received = 0
        try:
            # Checked first so a refusal comes before anything is written,
            # and again by the guard as the file is moved into place.
            with unless_in_use(dest):
                pass
            with replacing(dest, guard=unless_in_use) as scratch:
                received = _write_as_it_arrives(request.stream, scratch)
                if received == 0:
                    abort(400)
        except FileNotFoundError:
            # The folder was removed while the file was being written.
            abort(404)
        except OSError as error:
            # No room left, for one. Answered here, so that the request path
            # is not logged as it came by whatever catches it otherwise.
            logger.warning("UVTools: could not store %r: %s", safe_name, error)
            abort(500)
        except FileInUse as error:
            logger.warning(
                "UVTools: not replacing %s: %s", safe_name, error.usage.value
            )
            abort(409)
        try:
            os.sync()
        except AttributeError:
            pass

        logger.info("UVTools upload: %r (%d bytes)", safe_name, received)
        home_assistant.tell(home_assistant.Event.FILE_RECEIVED, safe_name)
        return jsonify({"success": True, "filename": safe_name})

    def _print_file(self, filename: str) -> Union[str, Response]:
        relative = ""
        try:
            relative = start_print(filename)
        except NotPrintable as error:
            logger.warning("UVTools: not printing %r: %s", filename, error.reason)
            statuses = {NotPrintable.MISSING: 404, NotPrintable.INCOMPLETE: 409}
            abort(statuses.get(error.reason, 400))
        except PrintAlreadyRunning:
            logger.warning("UVTools: not printing %r: a print is running", filename)
            abort(409)

        logger.info("UVTools print: %s", relative)
        return jsonify({"success": True})

    def _delete_file(self, filename: str) -> Union[str, Response]:
        # Not safe_filename: that decides which names may be stored. A file
        # that is already there must stay deletable whatever its name, as
        # long as it is an entry of the files directory itself.
        path = None
        if "/" not in filename and "\\" not in filename:
            path = resolve_entry_in_files_directory(filename)
        if path is None:
            logger.warning("UVTools: refusing unsafe filename %r", filename)
            abort(400)

        if not (os.path.isfile(path) or os.path.islink(path)):
            abort(404)
        try:
            with unless_in_use(path):
                remove_entry(path)
        except FileNotFoundError:
            # Someone else removed it in the meantime.
            abort(404)
        except FileInUse as error:
            logger.warning("UVTools: not deleting %r: %s", filename, error.usage.value)
            abort(409)
        logger.info("UVTools delete: %r", filename)
        return jsonify({"success": True})

    def _pause_print(self, filename: str = "") -> Union[str, Response]:
        with printer_session() as printer:
            printer.pause_printing()
        logger.info("UVTools pause")
        return jsonify({"success": True})

    def _resume_print(self, filename: str = "") -> Union[str, Response]:
        try:
            with printer_session() as printer:
                printer.resume_printing()
        except PrinterBusy as exception:
            # Right after a pause the board is still lifting the plate and
            # refuses M24. UVTools only looks at the status code.
            logger.info("UVTools resume refused, printer busy: %r", exception.response)
            response = jsonify({"success": False, "error": exception.get_description()})
            response.status_code = exception.get_http_status()
            return response
        logger.info("UVTools resume")
        return jsonify({"success": True})

    def _stop_print(self, filename: str = "") -> Union[str, Response]:
        stop_print()
        logger.info("UVTools stop")
        return jsonify({"success": True})

    def _get_files(self) -> Union[str, Response]:
        files_dir = config.get_files_directory()
        supported = printed_extensions()
        file_list = []

        with os.scandir(files_dir) as entries:
            for entry in sorted(entries, key=modification_time, reverse=True):
                # A link that leads out of the files folder is not listed:
                # nothing outside it is told of.
                if (
                    not (
                        entry.is_symlink()
                        and not stays_in_files_directory(Path(entry.path))
                    )
                    and is_regular_file(entry)
                    and get_file_extension(entry.name) in supported
                    and not is_kept_by_macos(entry.path)
                ):
                    file_list.append(entry.name)

        return jsonify({"files": file_list})

    def _print_status(self) -> Union[str, Response]:
        status, selected_file = shared_status()
        if status.state == PrinterState.CLOSED:
            return jsonify({"state": PrinterState.CLOSED.value})

        result = {
            "state": status.state.value,
            "selected_file": selected_file,
        }

        if (
            status.state not in (PrinterState.IDLE, PrinterState.CLOSED)
            and selected_file
        ):
            try:
                path = resolve_in_files_directory(selected_file)
                if path is None:
                    raise FileNotFoundError(selected_file)
                sliced = read_cached_sliced_model_file(path)
                layer_count = sliced.layer_count or 0
                progress = 0.0
                if (
                    status.current_byte
                    and status.total_bytes
                    and status.total_bytes > 0
                ):
                    progress = 100.0 * status.current_byte / status.total_bytes
                elif status.layer and layer_count:
                    progress = min(100.0, 100.0 * (status.layer - 1) / layer_count)
                result.update(
                    {
                        "progress": round(progress, 2),
                        "layer_count": layer_count,
                        "print_time_secs": sliced.print_time_secs,
                    }
                )
            except Exception:
                pass

        return jsonify(result)

    def _printer_info(self) -> Union[str, Response]:
        info = {
            "name": config.get_printer_display_name() or "Meepearl",
            "extensions": list(printed_extensions()),
        }

        try:
            with printer_session() as printer:
                info["firmware"] = printer.get_firmware_version()
        except Exception:
            pass

        return jsonify(info)
