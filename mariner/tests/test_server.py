import json
import errno
import io
import contextlib
import os
import subprocess
import pathlib
import shutil
import tempfile
import threading
import time
import unittest
from types import FunctionType
from typing import Any, Callable, Dict, List, Optional, Tuple, cast
from unittest.mock import patch, ANY, MagicMock, Mock

from flask.testing import FlaskClient
from freezegun import freeze_time
from pyfakefs.fake_filesystem import FakeFilesystem
from pyexpect import expect
from pyfakefs.fake_filesystem_unittest import TestCase
from pyre_extensions import none_throws
from jinja2 import TemplateNotFound
from werkzeug.datastructures import FileStorage
from werkzeug.test import TestResponse
from whitenoise import WhiteNoise

from mariner import config
from mariner.config import _get_config
from mariner.exceptions import PrinterBusy, UnexpectedPrinterResponse
from mariner.file_formats.utils import get_file_format
from mariner.printer import (
    ChiTuPrinter,
    PrinterState,
    PrintStatus,
)
from mariner.server.api import reset_progress_tracking
from mariner.server import printer_access, refusals, state
from mariner.server.app import app
from mariner.server.home_assistant import Event
from mariner.server.providers.sdcp.history import (
    TaskStatus,
    forget_recorder,
    recorder,
)
from mariner.server.files import is_scratch_file, told_version
from mariner.server.utils import (
    read_cached_preview,
    read_cached_sliced_model_file,
    read_sliced_model_file,
)
from mariner.tests.logs import expect_warnings
from mariner.tests.pixels import decode_png


class ReadCacheTest(unittest.TestCase):
    """Uses real files: the cache is keyed on what the filesystem reports."""

    def setUp(self) -> None:
        self.fixtures = (
            pathlib.Path(__file__).parent.parent.absolute() / "file_formats" / "tests"
        )
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = pathlib.Path(directory.name) / "model.ctb"

    def test_replacing_a_file_under_the_same_name(self) -> None:
        shutil.copy(self.fixtures / "bolts.ctb", self.path)
        expect(read_cached_sliced_model_file(self.path).layer_count).to_equal(110)
        old_preview = read_cached_preview(self.path)

        os.remove(self.path)
        shutil.copy(self.fixtures / "bracket.ctb", self.path)
        expect(read_cached_sliced_model_file(self.path).layer_count).to_equal(220)
        self.assertNotEqual(read_cached_preview(self.path), old_preview)

    def test_an_unchanged_file_is_read_once(self) -> None:
        shutil.copy(self.fixtures / "bolts.ctb", self.path)
        with patch(
            "mariner.server.utils.get_file_format", wraps=get_file_format
        ) as get_file_format_mock:
            read_cached_sliced_model_file(self.path)
            read_cached_sliced_model_file(self.path)
        expect(get_file_format_mock.call_count).to_equal(1)


class MarinerServerTest(TestCase):
    ctb_file_contents: bytes
    fork_file_contents: bytes
    client: FlaskClient
    fs: FakeFilesystem
    printer_mock: Any
    printer_patcher: Any

    def setUp(self) -> None:
        path = (
            pathlib.Path(__file__).parent.parent.absolute()
            / "file_formats"
            / "tests"
            / "stairs.ctb"
        )
        # Set for good once the page is asked for.
        self.page_response: TestResponse = MagicMock()
        with open(path, "rb") as file:
            self.ctb_file_contents = file.read()

        forkpath = (
            pathlib.Path(__file__)
            .parent.parent.absolute()
            .joinpath("file_formats", "tests", "._stairs.ctb")
        )
        with open(forkpath, "rb") as forkfile:
            self.fork_file_contents = forkfile.read()

        self.warned = expect_warnings(
            self,
            "mariner.server.api",
            "mariner.server.refusals",
            "mariner.server.utils",
            "",
        )
        _get_config.cache_clear()
        self.addCleanup(_get_config.cache_clear)
        self.setUpPyfakefs(
            additional_skip_names=["importlib.metadata"],
        )
        # The folder found in the drive of one test is not in the next one's.
        state.forget()
        self.addCleanup(state.forget)
        self.fs.create_file(
            "/mnt/usb_share/foobar.ctb", contents=self.ctb_file_contents
        )
        self.fs.create_file(
            "/mnt/usb_share/._foobar.ctb", contents=self.fork_file_contents
        )

        self.client = app.test_client()
        printer_access.forget_everything()
        app.config["WTF_CSRF_ENABLED"] = False
        # As the page once signed in: what is asked of who is not is in
        # test_auth.
        signed_in = patch("mariner.server.auth.let_in", return_value=True)
        signed_in.start()
        self.addCleanup(signed_in.stop)

        self.printer_mock = Mock(spec=ChiTuPrinter)
        self.printer_patcher = patch("mariner.server.printer_access.ChiTuPrinter")
        printer_constructor_mock = self.printer_patcher.start()
        printer_constructor_mock.return_value = self.printer_mock
        self.printer_mock.__enter__ = Mock(return_value=self.printer_mock)
        self.printer_mock.__exit__ = Mock(return_value=None)
        # An idle printer with nothing selected, unless a test says otherwise.
        self.printer_mock.get_print_status.return_value = PrintStatus(
            state=PrinterState.IDLE, counters_seen=True
        )
        self.printer_mock.get_selected_file.return_value = ""

        # this is so we don't try caching the values returned by this function during
        # tests. this is important because during tests this function returns a Mock,
        # which pickle cannot serialize.
        self._read_ctb_file_patcher = patch(
            "mariner.server.api.read_cached_sliced_model_file",
            side_effect=read_sliced_model_file,
        )
        self._read_ctb_file_patcher.start()
        reset_progress_tracking()
        # Where the history of prints is kept, for /api/last_print.
        forget_recorder()
        self.addCleanup(forget_recorder)
        self.history_path = pathlib.Path("/srv/history/sdcp_history.json")
        self.enterContext(
            patch(
                "mariner.server.providers.sdcp.history.default_path",
                return_value=self.history_path,
            )
        )

    def tearDown(self) -> None:
        self.printer_patcher.stop()
        reset_progress_tracking()

    def test_print_status_while_printing(self) -> None:
        self.printer_mock.get_selected_file.return_value = "foobar.ctb"
        self.printer_mock.get_print_status.return_value = PrintStatus(
            state=PrinterState.PRINTING,
            current_byte=256537,
            total_bytes=832745,
        )
        with freeze_time("2026-01-01"):
            response = self.client.get("/api/print_status")
            ends_at = int(time.time()) + 3808
        expect(response.get_json()).to_equal(
            {
                "state": "PRINTING",
                "adhesion_check": None,
                "selected_file": "foobar.ctb",
                "progress": 32.25,
                "layer_count": 400,
                "current_layer": 130,
                "print_time_secs": 5621,
                "time_left_secs": 3808,
                "time_left_source": "file",
                "ends_at": ends_at,
            }
        )

    def _prints(self, state: PrinterState = PrinterState.PRINTING) -> None:
        self.printer_mock.get_selected_file.return_value = "foobar.ctb"
        self.printer_mock.get_print_status.return_value = PrintStatus(
            state=state, current_byte=256537, total_bytes=832745
        )

    def _says(self, state: PrinterState, **told: Any) -> None:
        printer_access.forget_status()
        self.printer_mock.get_print_status.return_value = PrintStatus(
            state=state, **told
        )

    def test_a_printer_gone_silent_was_last_seen_printing(self) -> None:
        self._prints()
        with freeze_time("2026-01-01 10:00:00") as clock:
            before = self.client.get("/api/print_status").get_json()
            expect("last_seen" in before).to_equal(False)
            seen_at = int(time.time())
            self._says(PrinterState.CLOSED, silent=True)
            clock.tick(600)
            said = self.client.get("/api/print_status").get_json()
            expect(said["state"]).to_equal("CLOSED")
            expect(said["last_seen"]["seen_at"]).to_equal(seen_at)
            for told in ("state", "selected_file", "progress", "ends_at"):
                expect((told, said["last_seen"][told])).to_equal((told, before[told]))
            # Too long ago to say anything of now.
            clock.tick(12 * 3600)
            printer_access.forget_status()
            said = self.client.get("/api/print_status").get_json()
            expect("last_seen" in said).to_equal(False)

    def test_a_print_known_to_be_over_is_not_last_seen(self) -> None:
        self._prints()
        self.client.get("/api/print_status")
        self._says(PrinterState.IDLE, counters_seen=True)
        self.client.get("/api/print_status")
        self._says(PrinterState.CLOSED, silent=True)
        said = self.client.get("/api/print_status").get_json()
        expect("last_seen" in said).to_equal(False)

    def test_a_terse_answer_does_not_say_that_a_print_is_over(self) -> None:
        self._prints()
        self.client.get("/api/print_status")
        # "ok", and nothing of how far it is: not a printer known to be at rest.
        self._says(PrinterState.IDLE)
        self.client.get("/api/print_status")
        expect(self._stops_the_host("/api/host/shutdown")).to_equal((409, 0))
        self._says(PrinterState.CLOSED, silent=True)
        said = self.client.get("/api/print_status").get_json()
        expect("last_seen" in said).to_equal(True)

    def test_what_was_last_seen_outlasts_a_clock_that_is_set(self) -> None:
        self._prints()
        self.client.get("/api/print_status")
        self._says(PrinterState.CLOSED, silent=True)
        for days in (2, -2):
            with patch(
                "mariner.server.printer_access.time.time",
                return_value=time.time() + days * 24 * 3600,
            ):
                expect(self._stops_the_host("/api/host/shutdown")).to_equal((409, 0))

    def test_a_print_seen_before_mariner_was_started_again_counts(self) -> None:
        self._prints()
        self.client.get("/api/print_status")
        printer_access.forget_everything()
        self._says(PrinterState.CLOSED, silent=True)
        expect(self._stops_the_host("/api/host/shutdown")).to_equal((409, 0))
        # Then known to be over: the history has nothing to add.
        self._says(PrinterState.IDLE, counters_seen=True)
        self.client.get("/api/print_status")
        self._says(PrinterState.CLOSED, silent=True)
        expect(self._stops_the_host("/api/host/shutdown")).to_equal((200, 1))

    def test_a_terse_printer_never_seen_printing_lets_the_host_stop(self) -> None:
        self._says(PrinterState.IDLE)
        self.client.get("/api/print_status")
        expect(self._stops_the_host("/api/host/shutdown")).to_equal((200, 1))

    def test_nothing_was_last_seen_once_stopped_elsewhere_or_another_printer(
        self,
    ) -> None:
        over: Callable[[], None]
        for over in (printer_access.stop_print, printer_access.forget_printer):
            printer_access.forget_status()
            self._prints()
            self.client.get("/api/print_status")
            over()
            self._says(PrinterState.CLOSED, silent=True)
            said = self.client.get("/api/print_status").get_json()
            name = cast(FunctionType, over).__name__
            expect((name, "last_seen" in said)).to_equal((name, False))

    def test_a_print_stopped_from_here_is_not_last_seen(self) -> None:
        self._prints()
        self.client.get("/api/print_status")
        expect(
            self.client.post("/api/printer/command/cancel_print").status_code
        ).to_equal(200)
        self._says(PrinterState.CLOSED, silent=True)
        said = self.client.get("/api/print_status").get_json()
        expect("last_seen" in said).to_equal(False)

    def test_a_print_stopped_from_here_may_still_be_told_of_for_a_while(self) -> None:
        with freeze_time("2026-01-01 10:00:00") as clock:
            for asked, wait, known in (
                # The plate goes up, and the printer has yet to say that it is over.
                (True, 4, False),
                # It goes on: the order to stop did nothing.
                (True, 10 * 60, True),
                (False, 4, True),
            ):
                printer_access.forget_everything()
                self._prints()
                self.client.get("/api/print_status")
                if asked:
                    self.client.post("/api/printer/command/cancel_print")
                clock.tick(wait)
                printer_access.forget_status()
                self.client.get("/api/print_status")
                self._says(PrinterState.CLOSED, silent=True)
                said = self.client.get("/api/print_status").get_json()
                expect((asked, wait, "last_seen" in said)).to_equal(
                    (asked, wait, known)
                )

    def test_a_print_begun_after_another_was_stopped_is_last_seen(self) -> None:
        def at_rest() -> None:
            # The other one is begun on the printer's own screen.
            self._says(PrinterState.IDLE, counters_seen=True)
            self.client.get("/api/print_status")

        for begun in (
            lambda: printer_access._remember_started("foobar.ctb"),
            at_rest,
            printer_access.forget_printer,
        ):
            printer_access.forget_everything()
            self._prints()
            self.client.post("/api/printer/command/cancel_print")
            begun()
            self._prints()
            printer_access.forget_status()
            self.client.get("/api/print_status")
            self._says(PrinterState.CLOSED, silent=True)
            said = self.client.get("/api/print_status").get_json()
            expect("last_seen" in said).to_equal(True)

    def _stops_the_host(self, url: str, silent: bool = False) -> Tuple[int, int]:
        def accepts(*_: Any, **__: Any) -> Any:
            # No print can begin meanwhile, from anywhere else.
            taken: List[bool] = []
            lock: threading._RLock = printer_access._change_lock

            def take() -> None:
                taken.append(lock.acquire(blocking=False))
                if taken[0]:
                    lock.release()

            other = threading.Thread(target=take)
            other.start()
            other.join(timeout=5)
            expect(taken).to_equal([False])
            return MagicMock(returncode=0)

        with patch("mariner.server.api.subprocess.run", side_effect=accepts) as run:
            said = self.client.post(url)
        if said.status_code == 409:
            expect(said.get_json()["code"]).to_equal("print_would_be_lost")
        return (said.status_code, run.call_count)

    def test_the_host_is_not_stopped_under_a_print(self) -> None:
        for url in ("/api/host/shutdown", "/api/host/reboot"):
            for doing in (
                PrinterState.STARTING_PRINT,
                PrinterState.PRINTING,
                PrinterState.PAUSED,
            ):
                printer_access.forget_status()
                self._prints(doing)
                expect((doing, self._stops_the_host(url))).to_equal((doing, (409, 0)))
                # Said to be lost, and only so.
                expect(self._stops_the_host(url + "?lose_print=1")).to_equal((409, 0))
                expect(self._stops_the_host(url + "?lose_print=true")).to_equal(
                    (200, 1)
                )
            self._says(PrinterState.IDLE, counters_seen=True)
            self.client.get("/api/print_status")
            expect(self._stops_the_host(url)).to_equal((200, 1))

    def test_the_host_is_not_stopped_under_a_print_of_a_silent_printer(self) -> None:
        url = "/api/host/shutdown"
        # Never seen printing: it is off, most likely.
        self._says(PrinterState.CLOSED, silent=True)
        expect(self._stops_the_host(url)).to_equal((200, 1))
        self._prints()
        printer_access.forget_status()
        self.client.get("/api/print_status")
        self._says(PrinterState.CLOSED, silent=True)
        expect(self._stops_the_host(url)).to_equal((409, 0))
        printer_access.forget_status()
        self.printer_mock.get_print_status.side_effect = UnexpectedPrinterResponse("x")
        expect(self._stops_the_host(url)).to_equal((409, 0))

    def test_the_host_is_not_stopped_under_a_print_just_started(self) -> None:
        with patch(
            "mariner.server.api.printer_access.file_just_started",
            return_value=pathlib.Path("/mnt/usb_share/foobar.ctb"),
        ):
            expect(self._stops_the_host("/api/host/reboot")).to_equal((409, 0))

    def test_a_printer_that_has_the_file_prints_on_without_the_host(self) -> None:
        self._prints()
        with patch(
            "mariner.server.api.config.get_printer_link",
            return_value=("sdcp", "192.0.2.1"),
        ), patch("mariner.server.api.links.only_watched", return_value=False):
            # Seen printing: only the link makes the difference.
            self.client.get("/api/print_status")
            expect(self._stops_the_host("/api/host/reboot")).to_equal((200, 1))
            # Until it has all of it, the print is this computer's to lose.
            with patch(
                "mariner.server.api.sending.path_under_way",
                return_value=pathlib.Path("/mnt/usb_share/foobar.ctb"),
            ):
                expect(self._stops_the_host("/api/host/reboot")).to_equal((409, 0))

    def test_a_print_started_and_never_heard_of_may_go_on(self) -> None:
        url = "/api/host/shutdown"
        with freeze_time("2026-01-01 10:00:00") as clock:
            self._says(PrinterState.IDLE, counters_seen=True)
            self.client.get("/api/print_status")
            printer_access._remember_started("foobar.ctb")
            # Said before it had begun: it settles nothing.
            printer_access.forget_status()
            self.client.get("/api/print_status")
            self._says(PrinterState.CLOSED, silent=True)
            clock.tick(31)
            said = self.client.get("/api/print_status").get_json()
            # Nothing was seen of it: nothing is shown.
            expect("last_seen" in said).to_equal(False)
            expect(self._stops_the_host(url)).to_equal((409, 0))
            clock.tick(12 * 3600)
            expect(self._stops_the_host(url)).to_equal((200, 1))
            printer_access._remember_started("foobar.ctb")
            clock.tick(31)
            self._says(PrinterState.IDLE, counters_seen=True)
            self.client.get("/api/print_status")
            self._says(PrinterState.CLOSED, silent=True)
            expect(self._stops_the_host(url)).to_equal((200, 1))

    def test_the_host_is_not_stopped_during_an_update(self) -> None:
        printer_access.hold_back(True)
        with patch("mariner.server.api.subprocess.run") as run:
            said = self.client.post("/api/host/shutdown?lose_print=true")
        expect((said.status_code, said.get_json()["code"], run.call_count)).to_equal(
            (409, "update_under_way", 0)
        )

    def test_print_status_when_paused(self) -> None:
        self.printer_mock.get_selected_file.return_value = "foobar.ctb"
        self.printer_mock.get_print_status.return_value = PrintStatus(
            state=PrinterState.PAUSED,
            current_byte=256537,
            total_bytes=832745,
        )
        response = self.client.get("/api/print_status")
        expect(response.get_json()).to_equal(
            {
                "state": "PAUSED",
                "adhesion_check": None,
                "selected_file": "foobar.ctb",
                "progress": 32.25,
                "layer_count": 400,
                "current_layer": 130,
                "print_time_secs": 5621,
                "time_left_secs": 3808,
                "time_left_source": "file",
                "ends_at": None,
            }
        )

    def test_print_status_while_starting_print(self) -> None:
        self.printer_mock.get_selected_file.return_value = "foobar.ctb"
        self.printer_mock.get_print_status.return_value = PrintStatus(
            state=PrinterState.STARTING_PRINT,
            current_byte=0,
            total_bytes=832745,
        )
        with freeze_time("2026-01-01"):
            response = self.client.get("/api/print_status")
            ends_at = int(time.time()) + 5621
        expect(response.get_json()).to_equal(
            {
                "state": "STARTING_PRINT",
                "adhesion_check": None,
                "selected_file": "foobar.ctb",
                "progress": 0.0,
                "layer_count": 400,
                "current_layer": 1,
                "print_time_secs": 5621,
                "time_left_secs": 5621,
                "time_left_source": "file",
                "ends_at": ends_at,
            }
        )

    def _poll_layer(
        self,
        z_pos_mm: float,
        state: PrinterState = PrinterState.PRINTING,
        current_byte: int = 256537,
    ) -> int:
        """Poll once and return the layer shown. foobar.ctb: 400 layers of 0.05mm."""
        self.printer_mock.get_selected_file.return_value = "foobar.ctb"
        self.printer_mock.get_print_status.return_value = PrintStatus(
            state=state,
            current_byte=current_byte,
            total_bytes=832745,
            z_pos_mm=z_pos_mm,
        )
        return self.client.get("/api/print_status").get_json()["current_layer"]

    def test_print_status_follows_z(self) -> None:
        with freeze_time("2026-01-01") as clock:
            expect(self._poll_layer(0.50)).to_equal(10)
            clock.tick(5)
            expect(self._poll_layer(0.55)).to_equal(11)
            # Between layers Z is not a whole number of layers: hold.
            clock.tick(5)
            expect(self._poll_layer(3.02)).to_equal(11)
            clock.tick(5)
            expect(self._poll_layer(0.65)).to_equal(13)

    def test_print_status_ignores_a_lift_that_looks_like_a_layer(self) -> None:
        with freeze_time("2026-01-01") as clock:
            expect(self._poll_layer(0.50)).to_equal(10)
            # An 8mm lift from layer 10 stops exactly where layer 170 would be.
            clock.tick(5)
            expect(self._poll_layer(8.50)).to_equal(10)
            clock.tick(5)
            expect(self._poll_layer(0.55)).to_equal(11)

    def test_print_status_ignores_a_lift_on_the_first_poll(self) -> None:
        # The file has only been read up to layer 130, so this can't be 170.
        with freeze_time("2026-01-01") as clock:
            expect(self._poll_layer(8.50)).to_equal(130)
            clock.tick(5)
            expect(self._poll_layer(0.50)).to_equal(10)

    def test_print_status_recovers_from_a_layer_that_was_too_high(self) -> None:
        with freeze_time("2026-01-01") as clock:
            # A 3mm lift from layer 10, within what has been read already.
            expect(self._poll_layer(3.50)).to_equal(70)
            clock.tick(5)
            expect(self._poll_layer(0.55)).to_equal(11)
            clock.tick(5)
            expect(self._poll_layer(0.60)).to_equal(12)

    def test_print_status_catches_up_after_a_gap_between_polls(self) -> None:
        with freeze_time("2026-01-01") as clock:
            expect(self._poll_layer(0.50)).to_equal(10)
            clock.tick(600)
            expect(self._poll_layer(5.00)).to_equal(100)

    def test_print_status_ignores_a_lift_past_what_was_read(self) -> None:
        # Readings from a Mars 3: layer 1, then a lift that looks like layer 8.
        with freeze_time("2026-01-01") as clock:
            expect(self._poll_layer(0.05, current_byte=1)).to_equal(1)
            clock.tick(10)
            expect(self._poll_layer(0.403, current_byte=1)).to_equal(1)
            clock.tick(5)
            expect(self._poll_layer(0.10, current_byte=1)).to_equal(2)

    def test_print_status_does_not_hold_a_layer_across_a_long_gap(self) -> None:
        with freeze_time("2026-01-01") as clock:
            expect(self._poll_layer(0.50)).to_equal(10)
            clock.tick(300)
            # Mid-lift, so Z can't tell: the file position says layer 130.
            expect(self._poll_layer(9.02)).to_equal(130)
            clock.tick(5)
            expect(self._poll_layer(6.40)).to_equal(128)

    def test_print_status_starts_over_when_the_same_file_is_reprinted(self) -> None:
        with freeze_time("2026-01-01") as clock:
            expect(self._poll_layer(0.50)).to_equal(10)
            clock.tick(6000)
            expect(self._poll_layer(20.00, current_byte=832745)).to_equal(400)
            self.printer_mock.get_print_status.return_value = PrintStatus(
                state=PrinterState.IDLE
            )
            self.client.get("/api/print_status")
            clock.tick(60)
            expect(self._poll_layer(5.02, current_byte=1)).to_equal(1)
            expect(self._poll_layer(0.05)).to_equal(1)

    def test_print_status_while_idle(self) -> None:
        self.printer_mock.get_selected_file.return_value = "foobar.ctb"
        self.printer_mock.get_print_status.return_value = PrintStatus(
            state=PrinterState.IDLE,
            current_byte=0,
            total_bytes=0,
        )
        response = self.client.get("/api/print_status")
        expect(response.get_json()).to_equal(
            {
                "state": "IDLE",
                "adhesion_check": None,
                "selected_file": "foobar.ctb",
                "progress": 0.0,
            }
        )

    def test_print_status_returns_closed_when_printer_status_unreadable(self) -> None:
        self.printer_mock.get_print_status.side_effect = UnexpectedPrinterResponse("")
        response = self.client.get("/api/print_status")
        expect(response.status_code).to_equal(200)
        expect(response.get_json()).to_equal(
            {
                "state": "CLOSED",
                "adhesion_check": None,
                "selected_file": "",
                "progress": 0.0,
            }
        )

    def _poll(self, layer: int, state: PrinterState = PrinterState.PRINTING) -> Any:
        """Poll once with the plate at *layer* (foobar.ctb: 0.05 mm layers)."""
        self.printer_mock.get_selected_file.return_value = "foobar.ctb"
        self.printer_mock.get_print_status.return_value = PrintStatus(
            state=state,
            current_byte=256537,
            total_bytes=832745,
            z_pos_mm=round(layer * 0.05, 2),
        )
        return self.client.get("/api/print_status").get_json()

    def _print_for(self, clock: Any, layers: range, secs_per_layer: int = 10) -> Any:
        body = None
        for layer in layers:
            if body is not None:
                clock.tick(secs_per_layer)
            body = self._poll(layer)
        return body

    def test_time_left_follows_the_pace_of_the_layers(self) -> None:
        with freeze_time("2026-01-01") as clock:
            body = self._print_for(clock, range(10, 17))
            # Seven polls, one layer each ten seconds: 385 layers to go.
            expect(body["current_layer"]).to_equal(16)
            expect(body["time_left_secs"]).to_equal(3850)
            expect(body["time_left_source"]).to_equal("observed")
            expect(body["ends_at"]).to_equal(int(time.time()) + 3850)
            # The file is still reported as it says it.
            expect(body["print_time_secs"]).to_equal(5621)
            # One reading of the printer per poll, none added for this.
            expect(self.printer_mock.get_print_status.call_count).to_equal(7)

    def test_time_left_falls_back_on_the_file_with_too_few_layers(self) -> None:
        with freeze_time("2026-01-01") as clock:
            body = self._print_for(clock, range(10, 13))
            expect(body["time_left_source"]).to_equal("file")
            expect(body["time_left_secs"]).to_equal(round(5621 * (400 - 12 + 1) / 400))

    def test_a_pause_starts_the_pace_over(self) -> None:
        with freeze_time("2026-01-01") as clock:
            self._print_for(clock, range(10, 17))
            clock.tick(10)
            paused = self._poll(17, PrinterState.PAUSED)
            expect(paused["ends_at"]).to_equal(None)
            expect(paused["time_left_source"]).to_equal("file")
            clock.tick(600)
            resumed = self._poll(17)
            expect(resumed["time_left_source"]).to_equal("file")
            expect(resumed["ends_at"] is not None).to_equal(True)

    def test_a_finished_print_leaves_no_pace_for_the_next(self) -> None:
        with freeze_time("2026-01-01") as clock:
            self._print_for(clock, range(10, 17))
            self.printer_mock.get_print_status.return_value = PrintStatus(
                state=PrinterState.IDLE, counters_seen=True
            )
            self.client.get("/api/print_status")
            clock.tick(60)
            body = self._poll(10)
            expect(body["time_left_source"]).to_equal("file")

    def test_list_files(self) -> None:
        self.fs.create_dir("/mnt/usb_share/subdir/")
        with freeze_time("2020-03-15"):
            self.fs.create_file("/mnt/usb_share/a.ctb", contents=self.ctb_file_contents)
        with freeze_time("2020-03-17"):
            self.fs.create_file("/mnt/usb_share/b.ctb", contents=self.ctb_file_contents)
        with freeze_time("2020-03-16"):
            self.fs.create_file(
                "/mnt/usb_share/random_file.txt", contents="dummy content"
            )
        with freeze_time("2021-05-14"):
            self.fs.create_file(
                "/mnt/usb_share/README",
                contents=self.ctb_file_contents,
            )
        with freeze_time("2021-05-15"):
            self.fs.create_file(
                "/mnt/usb_share/case.CtB",
                contents=self.ctb_file_contents,
            )

        response = self.client.get("/api/list_files")
        expect(response.get_json()).to_equal(
            {
                "free_bytes": ANY,
                "directories": [{"dirname": "subdir", "last_modified": ANY}],
                "files": [
                    {
                        "filename": "foobar.ctb",
                        "path": "foobar.ctb",
                        "size_bytes": ANY,
                        "last_modified": ANY,
                        "print_time_secs": 5621,
                        "can_be_printed": True,
                    },
                    {
                        "filename": "case.CtB",
                        "path": "case.CtB",
                        "size_bytes": ANY,
                        "last_modified": ANY,
                        "print_time_secs": 5621,
                        "can_be_printed": True,
                    },
                    {
                        "filename": "README",
                        "path": "README",
                        "size_bytes": ANY,
                        "last_modified": ANY,
                        "can_be_printed": False,
                    },
                    {
                        "filename": "b.ctb",
                        "path": "b.ctb",
                        "size_bytes": ANY,
                        "last_modified": ANY,
                        "print_time_secs": 5621,
                        "can_be_printed": True,
                    },
                    {
                        "filename": "random_file.txt",
                        "path": "random_file.txt",
                        "size_bytes": ANY,
                        "last_modified": ANY,
                        "can_be_printed": False,
                    },
                    {
                        "filename": "a.ctb",
                        "path": "a.ctb",
                        "size_bytes": ANY,
                        "last_modified": ANY,
                        "print_time_secs": 5621,
                        "can_be_printed": True,
                    },
                ],
            }
        )

    def test_list_files_under_subdirectory(self) -> None:
        self.fs.create_dir("/mnt/usb_share/foo/bar/subdir/")
        self.fs.create_file(
            "/mnt/usb_share/foo/bar/a.ctb", contents=self.ctb_file_contents
        )
        self.fs.create_file(
            "/mnt/usb_share/foo/bar/b.ctb", contents=self.ctb_file_contents
        )

        response = self.client.get("/api/list_files?path=foo/bar/")
        expect(response.get_json()).to_equal(
            {
                "free_bytes": ANY,
                "directories": [{"dirname": "subdir", "last_modified": ANY}],
                "files": [
                    {
                        "filename": "b.ctb",
                        "path": "foo/bar/b.ctb",
                        "size_bytes": ANY,
                        "last_modified": ANY,
                        "print_time_secs": 5621,
                        "can_be_printed": True,
                    },
                    {
                        "filename": "a.ctb",
                        "path": "foo/bar/a.ctb",
                        "size_bytes": ANY,
                        "last_modified": ANY,
                        "print_time_secs": 5621,
                        "can_be_printed": True,
                    },
                ],
            }
        )

    def test_list_files_reports_size_and_modification_time(self) -> None:
        with freeze_time("2020-03-15 12:00:00"):
            self.fs.create_dir("/mnt/usb_share/models/")
        with freeze_time("2020-03-16 08:30:00"):
            self.fs.create_file("/mnt/usb_share/notes.txt", contents="0123456789")

        response = self.client.get("/api/list_files")
        listing = response.get_json()

        expect(listing["directories"]).to_equal(
            [{"dirname": "models", "last_modified": 1584273600.0}]
        )
        files = {f["filename"]: f for f in listing["files"]}
        expect(files["notes.txt"]["size_bytes"]).to_equal(10)
        expect(files["notes.txt"]["last_modified"]).to_equal(1584347400.0)
        expect(files["foobar.ctb"]["size_bytes"]).to_equal(len(self.ctb_file_contents))

    def test_list_files_survives_an_unparseable_file(self) -> None:
        # A file with a supported extension that cannot be parsed (truncated,
        # corrupted in transfer, or an unsupported format variant) must not
        # take down the whole listing.
        self.fs.create_file(
            "/mnt/usb_share/corrupt.ctb", contents="not really a ctb file"
        )
        response = self.client.get("/api/list_files")
        expect(response.status_code).to_equal(200)

        files = {f["filename"]: f for f in response.get_json()["files"]}
        expect("corrupt.ctb" in files).to_equal(True)
        expect(files["corrupt.ctb"]["can_be_printed"]).to_equal(False)
        # The healthy file alongside it is still reported normally.
        expect(files["foobar.ctb"]["can_be_printed"]).to_equal(True)

    def test_a_name_the_printer_cannot_be_given_is_listed_as_not_printable(
        self,
    ) -> None:
        # The page refuses it. The network folder and ssh do not.
        for path in ("l'an.ctb", "l'an/foobar.ctb"):
            self.fs.create_file(
                f"/mnt/usb_share/{path}", contents=self.ctb_file_contents
            )
        (listed,) = [
            one
            for one in self.client.get("/api/list_files").get_json()["files"]
            if one["filename"] == "l'an.ctb"
        ]
        expect(listed["can_be_printed"]).to_equal(False)
        (within,) = self.client.get(
            "/api/list_files", query_string={"path": "l'an"}
        ).get_json()["files"]
        expect((within["path"], within["can_be_printed"])).to_equal(
            ("l'an/foobar.ctb", False)
        )

    def test_listing_a_file_the_drive_fails_on_keeps_its_name_on_one_log_line(
        self,
    ) -> None:
        # Not a name Meepearl would store, but one that can be on the drive.
        name = "x\u2028FORGED entry.ctb"
        self.fs.create_file(f"/mnt/usb_share/{name}", contents="whatever")
        self.fs.remove("/mnt/usb_share/foobar.ctb")
        self.fs.remove("/mnt/usb_share/._foobar.ctb")
        with patch(
            "mariner.server.api.read_cached_sliced_model_file",
            side_effect=OSError(5, "Input/output error"),
        ), self.assertLogs("mariner.server.api", level="WARNING") as logs:
            response = self.client.get("/api/list_files")
        expect(response.get_json()["files"][0]["can_be_printed"]).to_equal(False)
        messages = [record.getMessage() for record in logs.records]
        expect(len(messages)).to_equal(1)
        expect("\u2028" in messages[0]).to_equal(False)
        expect("FORGED entry.ctb" in messages[0]).to_equal(True)

    def test_listing_an_unparseable_file_does_not_log_it_again(self) -> None:
        self.fs.create_file("/mnt/usb_share/corrupt.ctb", contents="not a ctb file")
        with self.assertNoLogs("mariner.server.api", level="WARNING"):
            self.client.get("/api/list_files")

    def test_list_files_from_missing_directory(self) -> None:
        response = self.client.get("/api/list_files?path=no_such_dir")
        expect(response.status_code).to_equal(404)

    def test_list_files_from_a_file(self) -> None:
        response = self.client.get("/api/list_files?path=foobar.ctb")
        expect(response.status_code).to_equal(404)

    def test_list_files_survives_a_broken_symlink(self) -> None:
        self.fs.create_symlink("/mnt/usb_share/dangling.ctb", "/mnt/usb_share/gone")
        response = self.client.get("/api/list_files")
        expect(response.status_code).to_equal(200)
        listing = response.get_json()
        # Not offered as a folder, which could not be opened.
        expect(listing["directories"]).to_equal([])
        files = {f["filename"]: f for f in listing["files"]}
        expect(files["dangling.ctb"]["can_be_printed"]).to_equal(False)

    def test_list_files_lists_anything_that_is_not_a_directory_as_a_file(self) -> None:
        # pyfakefs reports a dangling link as a file; a real filesystem
        # reports it as neither file nor directory. Both must land in "files".
        entry = Mock()
        entry.name = "dangling.ctb"
        entry.path = "/mnt/usb_share/dangling.ctb"
        entry.is_dir.return_value = False
        entry.is_file.return_value = False
        entry.stat.side_effect = OSError("dangling")
        scan = Mock()
        scan.__enter__ = Mock(return_value=[entry])
        scan.__exit__ = Mock(return_value=None)
        with patch("mariner.server.api.os.scandir", return_value=scan):
            listing = self.client.get("/api/list_files").get_json()
        expect(listing["directories"]).to_equal([])
        expect([f["filename"] for f in listing["files"]]).to_equal(["dangling.ctb"])

    def test_list_files_does_not_open_what_a_link_leads_to_elsewhere(self) -> None:
        self.fs.create_file("/mnt/outside.ctb", contents=self.ctb_file_contents)
        self.fs.create_symlink("/mnt/usb_share/way-out.ctb", "/mnt/outside.ctb")
        with patch(
            "mariner.server.api.read_cached_sliced_model_file",
            wraps=read_cached_sliced_model_file,
        ) as reader:
            response = self.client.get("/api/list_files")
        listed = {entry["filename"]: entry for entry in response.get_json()["files"]}
        expect(listed["way-out.ctb"]["can_be_printed"]).to_equal(False)
        expect(listed["foobar.ctb"]["can_be_printed"]).to_equal(True)
        opened = [str(call.args[0]) for call in reader.call_args_list]
        expect([path for path in opened if "out" in path]).to_equal([])

    def test_list_files_survives_a_link_that_leads_back_to_itself(self) -> None:
        # Asked whether it is a folder, such a link answers with an error.
        # The fake filesystem does not; this entry does.
        class LoopingLink:
            name = "loop.txt"
            path = "/mnt/usb_share/loop.txt"

            def is_dir(self) -> bool:
                raise OSError(40, "Too many levels of symbolic links")

            def is_symlink(self) -> bool:
                return True

            def stat(self) -> None:
                raise OSError(40, "Too many levels of symbolic links")

        class Scan:
            def __enter__(self) -> Any:
                return [LoopingLink()]

            def __exit__(self, *_: Any) -> None:
                return None

        with patch("mariner.server.api.os.scandir", return_value=Scan()):
            response = self.client.get("/api/list_files")
        expect(response.status_code).to_equal(200)
        expect(response.get_json()).to_equal(
            {
                "free_bytes": ANY,
                "directories": [],
                "files": [
                    {
                        "filename": "loop.txt",
                        "path": "loop.txt",
                        "can_be_printed": False,
                        # Nothing to measure: empty, and the oldest.
                        "size_bytes": 0,
                        "last_modified": 0.0,
                    }
                ],
            }
        )

    def test_list_files_only_follows_links(self) -> None:
        # Following an entry means looking through its whole folder. Only
        # a link can lead elsewhere, so only links are followed.
        self.fs.create_file("/mnt/usb_share/second.ctb", contents=b"x")
        self.fs.create_symlink("/mnt/usb_share/alias.ctb", "/mnt/usb_share/foobar.ctb")
        with patch(
            "mariner.server.api.stays_in_files_directory", return_value=True
        ) as followed:
            self.client.get("/api/list_files")
        followed.assert_called_once_with(pathlib.Path("/mnt/usb_share/alias.ctb"))

    def test_list_files_hides_uploads_in_progress(self) -> None:
        self.fs.create_file(
            "/mnt/usb_share/.upload-0123456789abcdef.part", contents=b"partial"
        )
        listing = self.client.get("/api/list_files").get_json()
        names = [f["filename"] for f in listing["files"]]
        expect(".upload-0123456789abcdef.part" in names).to_equal(False)
        expect("foobar.ctb" in names).to_equal(True)

    def test_list_files_hides_the_folder_of_slicer_transfers(self) -> None:
        self.fs.create_file("/mnt/usb_share/.sdcp_uploads/abcd.part", contents=b"x")
        self.fs.create_dir("/mnt/usb_share/models")
        listing = self.client.get("/api/list_files").get_json()
        expect(listing["directories"]).to_equal(
            [{"dirname": "models", "last_modified": ANY}]
        )

    def test_list_files_from_invalid_directory(self) -> None:
        response = self.client.get("/api/list_files?path=../foo/")
        expect(response.status_code).to_equal(400)

    def test_command_start_printing(self) -> None:
        response = self.client.post(
            "/api/printer/command/start_print?filename=foobar.ctb"
        )
        expect(response.get_json()).to_equal({"success": True})
        self.printer_mock.start_printing.assert_called_once_with("foobar.ctb")

    def test_command_start_printing_in_subdirectory(self) -> None:
        self.fs.create_file(
            "/mnt/usb_share/sub/part.ctb", contents=self.ctb_file_contents
        )
        response = self.client.post(
            "/api/printer/command/start_print?filename=sub/part.ctb"
        )
        expect(response.status_code).to_equal(200)
        self.printer_mock.start_printing.assert_called_once_with("sub/part.ctb")

    def test_command_start_printing_sends_the_path_the_printer_knows(self) -> None:
        self.fs.create_file(
            "/mnt/usb_share/sub/part.ctb", contents=self.ctb_file_contents
        )
        for given, sent in (
            ("/mnt/usb_share/foobar.ctb", "foobar.ctb"),
            ("./foobar.ctb", "foobar.ctb"),
            ("sub/../foobar.ctb", "foobar.ctb"),
            ("sub//part.ctb", "sub/part.ctb"),
        ):
            self.printer_mock.start_printing.reset_mock()
            # Each one as the first print of the day.
            printer_access.forget_everything()
            response = self.client.post(
                f"/api/printer/command/start_print?filename={given}"
            )
            expect(response.status_code).to_equal(200)
            self.printer_mock.start_printing.assert_called_once_with(sent)

    def test_command_start_printing_refuses_control_characters(self) -> None:
        # Anything after a line break would reach the mainboard as a command
        # of its own.
        for filename in (
            "foobar.ctb%0D%0AG0%20Z-50",
            "foobar.ctb%0AG28",
            "foobar.ctb%00",
        ):
            response = self.client.post(
                f"/api/printer/command/start_print?filename={filename}"
            )
            expect(response.status_code).to_equal(400)
        self.printer_mock.start_printing.assert_not_called()

    def test_command_start_printing_refuses_a_quote(self) -> None:
        self.fs.create_file("/mnt/usb_share/it's.ctb", contents=b"x")
        response = self.client.post(
            "/api/printer/command/start_print?filename=it%27s.ctb"
        )
        expect(response.status_code).to_equal(400)
        self.printer_mock.start_printing.assert_not_called()

    def test_command_start_printing_without_a_filename(self) -> None:
        response = self.client.post("/api/printer/command/start_print")
        expect(response.status_code).to_equal(400)
        self.printer_mock.start_printing.assert_not_called()

    def test_command_start_printing_outside_files_directory(self) -> None:
        self.fs.create_file("/mnt/other.ctb", contents=self.ctb_file_contents)
        response = self.client.post(
            "/api/printer/command/start_print?filename=../other.ctb"
        )
        expect(response.status_code).to_equal(400)
        self.printer_mock.start_printing.assert_not_called()

    def test_command_start_printing_a_missing_file(self) -> None:
        response = self.client.post(
            "/api/printer/command/start_print?filename=missing.ctb"
        )
        expect(response.status_code).to_equal(404)
        self.printer_mock.start_printing.assert_not_called()

    def test_command_start_printing_an_unsupported_file(self) -> None:
        self.fs.create_file("/mnt/usb_share/notes.txt", contents=b"x")
        response = self.client.post(
            "/api/printer/command/start_print?filename=notes.txt"
        )
        expect(response.status_code).to_equal(400)
        self.printer_mock.start_printing.assert_not_called()

    def test_unknown_command(self) -> None:
        response = self.client.post("/api/printer/command/self_destruct")
        expect(response.status_code).to_equal(404)

    def test_command_pause_print(self) -> None:
        response = self.client.post("/api/printer/command/pause_print")
        expect(response.get_json()).to_equal({"success": True})
        self.printer_mock.pause_printing.assert_called_once_with()

    def test_command_resume_print(self) -> None:
        response = self.client.post("/api/printer/command/resume_print")
        expect(response.get_json()).to_equal({"success": True})
        self.printer_mock.resume_printing.assert_called_once_with()

    def test_a_file_that_is_still_being_copied_is_not_printed(self) -> None:
        # Some give a file its whole size first: it can be read long before
        # it is whole.
        with patch("mariner.server.files.is_closed", return_value=False):
            files = self.client.get("/api/list_files").get_json()["files"]
            expect([one["can_be_printed"] for one in files]).to_equal(
                [False] * len(files)
            )
            response = self.client.post(
                "/api/printer/command/start_print?filename=foobar.ctb"
            )
        expect(response.status_code).to_equal(409)
        expect(response.get_json()["code"]).to_equal("file_being_written")
        self.printer_mock.start_printing.assert_not_called()

    def test_command_start_printing_while_a_print_is_running(self) -> None:
        self._printer_is_printing("other.ctb")
        response = self.client.post(
            "/api/printer/command/start_print?filename=foobar.ctb"
        )
        expect(response.status_code).to_equal(409)
        expect(response.get_json()).to_equal(
            {
                "code": "print_in_progress",
                "title": "Print In Progress",
                "description": "The printer is already printing. Wait for the "
                "print to finish or stop it first.",
            }
        )
        self.printer_mock.start_printing.assert_not_called()

    def test_a_cancelled_print_still_protects_its_file_for_a_moment(self) -> None:
        # Started and cancelled at once, before the printer reported it.
        # Nothing the printer says then tells a print that was stopped from
        # one that is about to begin.
        self.client.post("/api/printer/command/start_print?filename=foobar.ctb")
        cancelled = self.client.post("/api/printer/command/cancel_print")
        expect(cancelled.status_code).to_equal(200)

        response = self.client.post("/api/delete_file?filename=foobar.ctb")
        expect(response.status_code).to_equal(409)
        expect(response.get_json()["code"]).to_equal("print_just_started")

    def test_a_just_started_print_cannot_be_overridden(self) -> None:
        self.client.post("/api/printer/command/start_print?filename=foobar.ctb")
        # The printer goes quiet right after. Set directly: the helper
        # would also forget the print that was just started.
        printer_access.forget_status()
        self.printer_mock.get_print_status.return_value = PrintStatus(
            state=PrinterState.CLOSED, silent=True
        )
        response = self.client.post(
            "/api/delete_file?filename=foobar.ctb&ignore_unreachable_printer=1"
        )
        expect(response.status_code).to_equal(409)
        expect(response.get_json()["code"]).to_equal("print_just_started")

    def test_a_second_print_is_refused_until_the_first_is_reported(self) -> None:
        self.fs.create_file("/mnt/usb_share/other.ctb", contents=self.ctb_file_contents)
        self.client.post("/api/printer/command/start_print?filename=foobar.ctb")
        response = self.client.post(
            "/api/printer/command/start_print?filename=other.ctb"
        )
        expect(response.status_code).to_equal(409)
        expect(response.get_json()).to_equal(
            {
                "code": "print_just_started",
                "title": "Print Just Started",
                "description": "A print was started a moment ago and the "
                "printer has yet to report it. Try again in half a minute.",
            }
        )
        self.printer_mock.start_printing.assert_called_once_with("foobar.ctb")

    def test_a_busy_printer_is_one_line_of_the_log_and_no_trace(self) -> None:
        # Nothing went wrong: the printer will take the command in a moment.
        self.printer_mock.resume_printing.side_effect = PrinterBusy("Er N:12652\r\n")
        with self.assertLogs("mariner.server.api", level="INFO") as logged:
            self.client.post("/api/printer/command/resume_print")
        expect(len(logged.records)).to_equal(1)
        expect(logged.records[0].levelname).to_equal("INFO")
        expect(logged.records[0].exc_info).to_equal(None)

    def test_command_resume_print_while_printer_is_busy(self) -> None:
        self.printer_mock.resume_printing.side_effect = PrinterBusy("Er N:12652\r\n")
        response = self.client.post("/api/printer/command/resume_print")
        expect(response.status_code).to_equal(409)
        body = response.get_json()
        expect(body["title"]).to_equal("Printer Busy")
        expect(body["description"]).to_contain("try again")
        expect(body["description"]).to_contain("'Er N:12652\\r\\n'")
        # Told apart by its code, and nothing of where it happened.
        expect(body["code"]).to_equal("printer_busy")
        expect(sorted(body)).to_equal(["code", "description", "title"])

    def test_command_cancel_print(self) -> None:
        response = self.client.post("/api/printer/command/cancel_print")
        expect(response.get_json()).to_equal({"success": True})
        self.printer_mock.stop_printing.assert_called_once_with()

    def test_error_handling_while_stopping_print(self) -> None:
        self.printer_mock.stop_printing.side_effect = UnexpectedPrinterResponse(
            "foobar\r\n"
        )
        # What went wrong inside goes to the logs, not to whoever asks.
        with self.assertLogs("mariner.server.api", level="WARNING") as logs:
            response = self.client.post("/api/printer/command/cancel_print")
        expect(response.status_code).to_equal(500)
        expect(response.get_json()).to_equal(
            {
                "code": "printer_error",
                "title": "Unexpected Printer Response",
                "description": "The printer returned an unexpected response: "
                + "'foobar\\r\\n'",
            }
        )
        expect(len(logs.records)).to_equal(1)
        expect(logs.records[0].exc_info is not None).to_equal(True)
        self.printer_mock.stop_printing.assert_called_once_with()

    def test_command_reboot(self) -> None:
        response = self.client.post("/api/printer/command/reboot")
        expect(response.get_json()).to_equal({"success": True})
        self.printer_mock.reboot.assert_called_once_with()

    def test_file_details(self) -> None:
        response = self.client.get("/api/file_details?filename=foobar.ctb")
        expect(response.get_json()).to_equal(
            {
                "filename": "foobar.ctb",
                "path": "foobar.ctb",
                "bed_size_mm": [68.04, 120.96, 150.0],
                "height_mm": 20.0,
                "layer_count": 400,
                "layer_height_mm": 0.05,
                "resolution": [1440, 2560],
                "print_time_secs": 5621,
                "resin_volume_ml": 7.77,
                "resin_weight_g": 8.54,
                "resin_cost": None,
                "resin_currency": None,
                "misfit": None,
                "fits": False,
                "vat_ml": None,
                "too_tall_mm": None,
                "inside": {"done": False, "found": None, "layer": None},
                "adhesion_check": False,
                "prints": None,
            }
        )

    def test_file_details_of_a_file_for_another_printer(self) -> None:
        with patch("mariner.config.get_sdcp_resolution", return_value="3840x2400"):
            body = self.client.get("/api/file_details?filename=foobar.ctb").get_json()
        expect(body["misfit"]).to_equal(
            {
                "differs": "resolution",
                "file": [1440, 2560],
                "printer": [3840, 2400],
                "sliced_for": "ELEGOO MARS Pro",
            }
        )

    def test_file_details_with_a_resin_price(self) -> None:
        with patch("mariner.config.get_resin_price_per_kg", return_value=50.0):
            body = self.client.get("/api/file_details?filename=foobar.ctb").get_json()
        expect(body["resin_cost"]).to_equal(0.43)

    def test_file_details_when_the_file_gives_no_resin(self) -> None:
        sliced = read_sliced_model_file(pathlib.Path("/mnt/usb_share/foobar.ctb"))
        object.__setattr__(sliced, "volume_ml", 0.0)
        object.__setattr__(sliced, "weight_g", 0.0)
        with patch(
            "mariner.server.api.read_cached_sliced_model_file", return_value=sliced
        ):
            with patch("mariner.config.get_resin_price_per_kg", return_value=50.0):
                response = self.client.get("/api/file_details?filename=foobar.ctb")
        expect(response.status_code).to_equal(200)
        body = response.get_json()
        expect(
            (body["resin_volume_ml"], body["resin_weight_g"], body["resin_cost"])
        ).to_equal((None, None, None))

    def test_file_details_in_subdirectory(self) -> None:
        self.fs.create_file(
            "/mnt/usb_share/functional/stairs.ctb", contents=self.ctb_file_contents
        )

        response = self.client.get("/api/file_details?filename=functional/stairs.ctb")
        expect(response.get_json()).to_equal(
            {
                "filename": "stairs.ctb",
                "path": "functional/stairs.ctb",
                "bed_size_mm": [68.04, 120.96, 150.0],
                "height_mm": 20.0,
                "layer_count": 400,
                "layer_height_mm": 0.05,
                "resolution": [1440, 2560],
                "print_time_secs": 5621,
                "resin_volume_ml": 7.77,
                "resin_weight_g": 8.54,
                "resin_cost": None,
                "resin_currency": None,
                "misfit": None,
                "fits": False,
                "vat_ml": None,
                "too_tall_mm": None,
                "inside": {"done": False, "found": None, "layer": None},
                "adhesion_check": False,
                "prints": None,
            }
        )

    def test_file_details_with_invalid_path(self) -> None:
        response = self.client.get("/api/file_details?filename=../../etc/passwd")
        expect(response.status_code).to_equal(400)

    def test_file_preview(self) -> None:
        response = self.client.get("/api/file_preview?filename=foobar.ctb")
        expect(response.content_type).to_equal("image/png")
        # The picture, not the bytes of the file: those depend on the zlib
        # that compressed it. The same picture as the one that CTBFile
        # reads from stairs.ctb (see test_ctb).
        decoded = decode_png(response.get_data())
        expect((decoded.width, decoded.height)).to_equal((400, 300))
        expect((decoded.planes, decoded.alpha)).to_equal((3, False))
        expect(decoded.pixel_digest).to_equal(
            "e75a7d7483d30377b1a0aaf9e4fb0047325323c97c21d8fdb0535153e6415a2c"
        )

    def test_file_preview_with_invalid_path(self) -> None:
        response = self.client.get("/api/file_preview?filename=../../etc/passwd")
        expect(response.status_code).to_equal(400)

    def test_details_and_preview_of_an_incomplete_file_say_so(self) -> None:
        # What a transfer that stopped part of the way leaves behind. The
        # picture is stored near the start, so it takes a shorter file for
        # the preview to be missing too.
        half = len(self.ctb_file_contents) // 2
        self.fs.create_file(
            "/mnt/usb_share/half.ctb", contents=self.ctb_file_contents[:half]
        )
        self.fs.create_file(
            "/mnt/usb_share/start.ctb", contents=self.ctb_file_contents[:200]
        )
        for endpoint, name in (
            ("file_details", "half.ctb"),
            ("file_details", "start.ctb"),
            ("file_preview", "start.ctb"),
        ):
            # Not logged here: where the file is read, once, with the reason.
            with self.assertNoLogs("mariner.server.api", level="WARNING"):
                response = self.client.get(f"/api/{endpoint}?filename={name}")
            expect(response.status_code).to_equal(422)
            body = response.get_json()
            expect(body["code"]).to_equal("file_unreadable")
            expect(name in body["description"]).to_equal(True)
            expect("traceback" in body).to_equal(False)

    def test_details_and_preview_of_a_file_that_is_not_a_model_say_so(self) -> None:
        for endpoint in ("file_details", "file_preview"):
            with self.assertNoLogs("mariner.server.api", level="WARNING"):
                response = self.client.get(f"/api/{endpoint}?filename=._foobar.ctb")
            expect(response.status_code).to_equal(422)
            expect(response.get_json()["code"]).to_equal("file_unreadable")

    def test_a_malformed_file_being_printed_is_not_reported_again(self) -> None:
        from mariner.file_formats.reading import MalformedFile
        from mariner.server.api import _read_selected_file

        with patch(
            "mariner.server.api.read_cached_sliced_model_file",
            side_effect=MalformedFile("cut short"),
        ), self.assertNoLogs("mariner.server.api", level="WARNING"):
            expect(_read_selected_file("foobar.ctb")).to_equal(None)

    def test_details_and_preview_when_the_read_itself_fails(self) -> None:
        # The drive, or the memory: not something sending the file again
        # would cure, so the file is not blamed.
        for endpoint, reader in (
            ("file_details", "read_cached_sliced_model_file"),
            ("file_preview", "read_cached_preview"),
        ):
            with patch(
                f"mariner.server.api.{reader}",
                side_effect=OSError(5, "Input/output error"),
            ), self.assertLogs("mariner.server.api", level="WARNING"):
                response = self.client.get(f"/api/{endpoint}?filename=foobar.ctb")
            expect(response.status_code).to_equal(500)
            body = response.get_json()
            expect(body["code"]).to_equal("file_read_failed")
            expect("foobar.ctb" in body["description"]).to_equal(True)
            expect("traceback" in body).to_equal(False)

    def test_details_and_preview_of_an_unsupported_kind_of_file(self) -> None:
        self.fs.create_file("/mnt/usb_share/notes.txt", contents="hello")
        for endpoint in ("file_details", "file_preview"):
            response = self.client.get(f"/api/{endpoint}?filename=notes.txt")
            expect(response.status_code).to_equal(400)

    def test_details_and_preview_of_a_file_removed_meanwhile(self) -> None:
        # Deleted between the check and the read, by another client.
        for endpoint, reader in (
            ("file_details", "read_cached_sliced_model_file"),
            ("file_preview", "read_cached_preview"),
        ):
            with patch(f"mariner.server.api.{reader}", side_effect=FileNotFoundError()):
                response = self.client.get(f"/api/{endpoint}?filename=foobar.ctb")
            expect(response.status_code).to_equal(404)

    def test_nothing_is_told_of_what_a_link_leads_to_outside(self) -> None:
        # Listed, so that it can be removed; neither the size nor the date
        # of what it leads to is anybody's to learn through it.
        self.fs.create_file("/etc/secret", contents=b"x" * 1234)
        self.fs.create_dir("/elsewhere")
        os.utime("/etc/secret", (1000000000, 1000000000))
        os.utime("/elsewhere", (1000000000, 1000000000))
        self.fs.create_symlink("/mnt/usb_share/out.txt", "/etc/secret")
        self.fs.create_symlink("/mnt/usb_share/outdir", "/elsewhere")
        self.fs.create_symlink("/mnt/usb_share/in.ctb", "/mnt/usb_share/foobar.ctb")
        listing = self.client.get("/api/list_files").get_json()
        files = {f["filename"]: f for f in listing["files"]}
        expect(files["out.txt"]["size_bytes"]).to_equal(0)
        expect(files["out.txt"]["last_modified"]).to_equal(0.0)
        for directory in listing["directories"]:
            if directory["dirname"] == "outdir":
                expect(directory["last_modified"]).to_equal(0.0)
        # A link that stays inside tells what its file does.
        expect(files["in.ctb"]["size_bytes"]).to_equal(len(self.ctb_file_contents))

    def test_where_a_link_leading_outside_is_listed_tells_nothing_either(
        self,
    ) -> None:
        # Not between the files its target is older and newer than.
        self.fs.create_file("/etc/secret", contents=b"x")
        os.utime("/etc/secret", (1600000000, 1600000000))
        self.fs.create_file("/mnt/usb_share/old.txt", contents=b"x")
        os.utime("/mnt/usb_share/old.txt", (1300000000, 1300000000))
        self.fs.create_symlink("/mnt/usb_share/out.txt", "/etc/secret")
        listing = self.client.get("/api/list_files").get_json()
        names = [f["filename"] for f in listing["files"]]
        expect(names.index("old.txt") < names.index("out.txt")).to_equal(True)

    def test_a_link_to_nothing_is_listed_as_empty_and_oldest(self) -> None:
        self.fs.create_symlink("/mnt/usb_share/gone.ctb", "/mnt/usb_share/nowhere")
        response = self.client.get("/api/list_files")
        expect(response.status_code).to_equal(200)
        files = {f["filename"]: f for f in response.get_json()["files"]}
        expect(files["gone.ctb"]["size_bytes"]).to_equal(0)
        expect(files["gone.ctb"]["last_modified"]).to_equal(0.0)

    def test_csrf_token_lets_an_upload_through(self) -> None:
        app.config["WTF_CSRF_ENABLED"] = True
        self.addCleanup(app.config.update, {"WTF_CSRF_ENABLED": False})

        def upload(headers: dict[str, str]) -> Any:
            data = {"file": (io.BytesIO(b"abcdef"), "myfile.ctb")}
            return self.client.post("/api/upload_file", data=data, headers=headers)

        expect(upload({}).status_code).to_equal(400)

        response = self.client.get("/api/csrf_token")
        expect(response.status_code).to_equal(200)
        token = response.get_json()["csrf_token"]
        expect(upload({"X-CSRFToken": token}).status_code).to_equal(200)

    def test_upload_file_without_a_file(self) -> None:
        response = self.client.post("/api/upload_file")
        expect(response.status_code).to_equal(400)

    def test_upload_file_with_an_empty_filename(self) -> None:
        data = {"file": (io.BytesIO(b"abcdef"), "")}
        response = self.client.post("/api/upload_file", data=data)
        expect(response.status_code).to_equal(400)

    def test_upload_file_with_an_unsupported_file_extension(self) -> None:
        data = {"file": (io.BytesIO(b"abcdef"), "image.jpg")}
        response = self.client.post("/api/upload_file", data=data)
        expect(response.status_code).to_equal(400)

    def test_an_error_nobody_planned_for_tells_nothing_of_the_inside(self) -> None:
        with patch(
            "mariner.server.api.os.scandir",
            side_effect=RuntimeError("secret /home/meepearl/thing"),
        ), self.assertLogs("mariner.server.app", level="ERROR") as logs:
            response = self.client.get("/api/list_files")
        expect(response.status_code).to_equal(500)
        body = response.get_json()
        expect(body["code"]).to_equal("internal_error")
        expect("secret" in response.get_data(as_text=True)).to_equal(False)
        expect("Traceback" in response.get_data(as_text=True)).to_equal(False)
        # Logged once, with the cause.
        expect(len(logs.records)).to_equal(1)
        expect(logs.records[0].exc_info is not None).to_equal(True)

    def test_refusals_keep_their_own_status(self) -> None:
        # The handler for the unplanned must not swallow the planned.
        expect(self.client.get("/api/nothing-here").status_code).to_equal(404)
        expect(self.client.get("/api/file_details").status_code).to_equal(400)
        expect(self.client.put("/api/list_files").status_code).to_equal(405)

    def test_the_app_does_not_run_in_debug_mode(self) -> None:
        application = self.client.application
        expect(application.debug).to_equal(False)
        expect(bool(application.config.get("PROPAGATE_EXCEPTIONS"))).to_equal(False)

    def test_every_answer_carries_the_protective_headers(self) -> None:
        with patch("mariner.server.render_template", return_value="the page"):
            answers = [
                self.client.get("/"),
                self.client.get("/api/list_files"),
                self.client.get("/api/nothing-here"),
                self.client.get("/api/list_files", headers={"Host": "evil.example"}),
                self.client.get("/api/file_preview?filename=foobar.ctb"),
            ]
        for response in answers:
            headers = response.headers
            expect(headers["X-Content-Type-Options"]).to_equal("nosniff")
            # Not shown inside a page of another site, where a click meant
            # for that page could land on a button of this one.
            expect(headers["X-Frame-Options"]).to_equal("DENY")
            expect(headers["Referrer-Policy"]).to_equal("same-origin")
            expect(headers["Cross-Origin-Resource-Policy"]).to_equal("same-origin")
            policy = headers["Content-Security-Policy"]
            # Nothing is fetched from another site: the page carries its
            # typefaces with it.
            expect("http" in policy).to_equal(False)
            expect("font-src 'self';" in policy).to_equal(True)
            for part in (
                "default-src 'self'",
                "script-src 'self'",
                "object-src 'none'",
                "frame-ancestors 'none'",
                "base-uri 'self'",
                "form-action 'self'",
            ):
                expect(part in policy.split("; ")).to_equal(True)
            expect("'unsafe-eval'" in policy).to_equal(False)
            expect("script-src 'self' 'unsafe-inline'" in policy).to_equal(False)

    def test_what_the_api_tells_is_not_kept_by_browsers_or_proxies(self) -> None:
        response = self.client.get("/api/list_files")
        expect(response.headers["Cache-Control"]).to_equal("no-store")

    def test_static_files_carry_the_headers_too(self) -> None:
        from mariner.server.app import add_static_headers

        headers: Dict[str, str] = {}
        add_static_headers(headers, "/opt/dist/assets/index.js", "/assets/index.js")
        expect(headers["X-Content-Type-Options"]).to_equal("nosniff")
        expect(headers["Cross-Origin-Resource-Policy"]).to_equal("same-origin")
        # A file whose name changes with its content is kept by the
        # browser for good: it is not asked for again at every visit.
        for kept in (
            "/assets/index-Q-zpu2Rs.js",
            "/assets/index-CvogB2Bx.css",
            "/assets/opendyslexic-latin-400-normal-wYUJcbXi.woff2",
        ):
            headers = {"Cache-Control": "max-age=60, public"}
            add_static_headers(headers, "/opt/dist" + kept, kept)
            expect(headers["Cache-Control"]).to_equal(
                "max-age=31536000, public, immutable"
            )
        for not_kept in (
            "/favicon-cyan.svg",
            "/licenses/x-OFL.txt",
            "/assets/plain.js",
            # Named alike, but not by the build.
            "/licenses/Hyperleg-ibleNext.txt",
        ):
            headers = {"Cache-Control": "max-age=60, public"}
            add_static_headers(headers, "/opt/dist" + not_kept, not_kept)
            expect(headers["Cache-Control"]).to_equal("max-age=60, public")
        # And that is what serves them, for the page alone.
        served_by = cast(WhiteNoise, self.client.application.wsgi_app)
        expect(served_by.add_headers_function).to_equal(add_static_headers)
        expect(served_by.allow_all_origins).to_equal(False)

    def test_host_commands_say_whether_they_were_accepted(self) -> None:
        for url, command in (
            # Through the login manager, which the rule of the package
            # answers for the service's account; --no-ask-password so that
            # a missing right is refused at once, not waited for.
            ("/api/host/shutdown", ["systemctl", "--no-ask-password", "poweroff"]),
            ("/api/host/reboot", ["systemctl", "--no-ask-password", "reboot"]),
        ):
            with patch("mariner.server.api.subprocess.run") as run:
                run.return_value.returncode = 0
                response = self.client.post(url)
            expect(response.status_code).to_equal(200)
            expect(run.call_args.args[0]).to_equal(command)
            # Not left to hang a request thread if the command does.
            expect(run.call_args.kwargs["timeout"] <= 30).to_equal(True)

            # Refused: the account Meepearl runs under may not have the right.
            with patch("mariner.server.api.subprocess.run") as run, self.assertLogs(
                "mariner.server.api", level="WARNING"
            ) as logs:
                run.return_value.returncode = 1
                run.return_value.stderr = b"Interactive authentication required.\nX"
                response = self.client.post(url)
            expect(response.status_code).to_equal(503)
            body = response.get_json()
            expect(body["code"]).to_equal("host_command_refused")
            expect("authentication" in response.get_data(as_text=True)).to_equal(False)
            expect("\n" in logs.records[-1].getMessage()).to_equal(False)

            for failure in (
                FileNotFoundError("systemctl"),
                subprocess.TimeoutExpired(command, 15),
            ):
                with patch(
                    "mariner.server.api.subprocess.run", side_effect=failure
                ), self.assertLogs("mariner.server.api", level="WARNING"):
                    response = self.client.post(url)
                expect(response.status_code).to_equal(503)
                expect(response.get_json()["code"]).to_equal("host_command_refused")

    def test_file_preview_of_a_name_in_any_script(self) -> None:
        # The name goes into a header, which carries plain characters only.
        self.fs.create_file(
            "/mnt/usb_share/模型 é.ctb", contents=self.ctb_file_contents
        )
        response = self.client.get("/api/file_preview?filename=模型 é.ctb")
        expect(response.status_code).to_equal(200)
        disposition = response.headers["Content-Disposition"]
        disposition.encode("latin-1")
        expect(disposition.isascii()).to_equal(True)
        expect(
            "filename*=UTF-8''%E6%A8%A1%E5%9E%8B%20%C3%A9.ctb.png" in disposition
        ).to_equal(True)
        # Shown where it is asked for, not saved: a page of another site
        # that had the browser ask could tell, from a download starting
        # or not, whether a file of that name exists.
        expect(disposition.startswith("inline; ")).to_equal(True)
        # An ordinary name is given both ways, for clients that know one.
        response = self.client.get("/api/file_preview?filename=foobar.ctb")
        expect(
            'filename="foobar.ctb.png"' in response.headers["Content-Disposition"]
        ).to_equal(True)

    def test_requests_from_another_site_are_refused(self) -> None:
        elsewhere = {"Sec-Fetch-Site": "cross-site"}
        for method, url in (
            ("get", "/api/print_status"),
            ("get", "/api/list_files"),
            ("post", "/api/printer/command/cancel_print"),
            ("post", "/api/delete_file?filename=foobar.ctb"),
            ("get", "/api/file_preview?filename=foobar.ctb"),
        ):
            response = getattr(self.client, method)(url, headers=elsewhere)
            expect(response.status_code).to_equal(403)
            expect(response.get_json()["code"]).to_equal("cross_site_request")
        expect(os.path.exists("/mnt/usb_share/foobar.ctb")).to_equal(True)
        self.printer_mock.stop_printing.assert_not_called()

    def test_requests_from_the_page_itself_are_served(self) -> None:
        for headers in (
            {"Sec-Fetch-Site": "same-origin"},
            {"Sec-Fetch-Site": "none"},
            {"Origin": "http://localhost"},
            {},
        ):
            response = self.client.get("/api/list_files", headers=headers)
            expect(response.status_code).to_equal(200)

    def test_the_page_s_own_requests_come_from_a_browser(self) -> None:
        # Over plain HTTP they say nothing of the site either.
        browser = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) Chrome/153.0"}
        response = self.client.get("/api/list_files", headers=browser)
        expect(response.status_code).to_equal(200)

    def test_a_folder_that_cannot_be_made_is_refused_not_an_error(self) -> None:
        # A path longer than the system takes, say.
        with patch(
            "mariner.server.api.os.mkdir", side_effect=OSError(36, "File name too long")
        ), self.assertLogs("mariner.server.api", level="WARNING"):
            response = self.client.post("/api/create_directory?path=.&name=sub")
        expect(response.status_code).to_equal(400)

    def test_a_request_is_not_measured_once_it_has_arrived(self) -> None:
        # By then the web server has stored it: what room is left says
        # nothing of whether it fitted. A full drive must not turn away
        # what needs no room either.
        with patch("shutil.disk_usage", return_value=Mock(free=0, total=1, used=1)):
            response = self.client.post("/api/create_directory?path=.&name=sub")
            expect(response.status_code).to_equal(200)
            # Large enough to have been put in a file by the web server.
            data = b"x" * (600 * 1024)
            response = self.client.put("/uvtools/upload/large.ctb", data=data)
            expect(response.status_code != 507).to_equal(True)

    def test_an_upload_with_no_room_to_wait_in_says_so(self) -> None:
        # Raised while the form is read, before the upload route runs.
        with patch(
            "mariner.server.api.safe_filename",
            side_effect=OSError(errno.ENOSPC, "No space left on device"),
        ), self.assertLogs("mariner.server.app", level="WARNING"):
            data = {"file": (io.BytesIO(b"abcdef"), "myfile.ctb")}
            response = self.client.post("/api/upload_file", data=data)
        expect(response.status_code).to_equal(507)
        expect(response.get_json()["code"]).to_equal("upload_not_stored")

    def test_the_site_is_checked_before_anything_of_the_request_is_read(self) -> None:
        # Before the check of the token a form carries, which reads the
        # whole form, file included.
        application = self.client.application
        first = application.before_request_funcs[None][0]
        expect(cast(FunctionType, first).__name__).to_equal("refuse_other_sites")
        with patch.dict(application.config, {"WTF_CSRF_ENABLED": True}):
            response = self.client.post(
                "/api/delete_file?filename=foobar.ctb",
                headers={"Origin": "http://evil.example"},
            )
        expect(response.status_code).to_equal(403)
        expect(response.get_json()["code"]).to_equal("cross_site_request")

    def test_a_browser_under_a_name_not_allowed_is_told_what_to_do(self) -> None:
        # A page to read, not data, where a page was asked for.
        response = self.client.get(
            "/", headers={"Host": "pi.tailnet.ts.net", "Accept": "text/html"}
        )
        expect(response.status_code).to_equal(403)
        expect(response.mimetype).to_equal("text/html")
        expect(response.headers["Cache-Control"]).to_equal("no-store")
        page = response.get_data(as_text=True)
        expect("allowed_hosts" in page).to_equal(True)
        expect("pi.tailnet.ts.net" in page).to_equal(True)
        # The name is the client's text.
        response = self.client.get(
            "/", headers={"Host": "<script>x</script>.example", "Accept": "text/html"}
        )
        page = response.get_data(as_text=True)
        expect("<script>" in page).to_equal(False)
        expect("&lt;script&gt;" in page).to_equal(True)
        # A name with an underscore, which not every library takes for one.
        response = self.client.get(
            "/", headers={"Host": "my_printer.example.org:5000", "Accept": "text/html"}
        )
        expect(
            'allowed_hosts = ["my_printer.example.org"]'
            in response.get_data(as_text=True)
        ).to_equal(True)
        # What a program asks for stays data.
        response = self.client.get(
            "/api/list_files", headers={"Host": "x.example", "Accept": "text/html"}
        )
        expect(response.mimetype).to_equal("application/json")

    def _page_with_its_token(self) -> str:
        """Ask for the page as a browser does; the token it carries."""
        from flask_wtf.csrf import generate_csrf

        with patch(
            "mariner.server.render_template",
            side_effect=lambda *a, **k: generate_csrf(),
        ):
            self.page_response = self.client.get("/")
        return self.page_response.get_data(as_text=True)

    def test_the_cookie_comes_along_when_a_link_to_mariner_is_followed(self) -> None:
        # Kept from requests another site has the browser send, but not
        # from a link followed from one: without it the page would be
        # given a new token, and every tab already open would hold an old
        # one that is refused.
        self._page_with_its_token()
        cookie = self.page_response.headers["Set-Cookie"]
        expect("SameSite=Lax" in cookie).to_equal(True)
        expect("HttpOnly" in cookie).to_equal(True)

    def test_a_page_left_open_can_still_stop_a_print_hours_later(self) -> None:
        import time

        application = self.client.application
        with patch.dict(application.config, {"WTF_CSRF_ENABLED": True}):
            token = self._page_with_its_token()
            for hours in (30, 20 * 24):
                later = time.time() + hours * 3600
                with patch("time.time", return_value=later):
                    response = self.client.post(
                        f"/api/create_directory?path=.&name=after-{hours}",
                        headers={"X-CSRFToken": token},
                    )
                expect(response.status_code).to_equal(200)
            # Without the token it is refused as before, in words the
            # page can show: a token goes stale when Meepearl restarts.
            response = self.client.post("/api/printer/command/cancel_print")
            expect(response.status_code).to_equal(400)
            body = response.get_json()
            expect(body["code"]).to_equal("token_refused")
            expect("Reload" in body["description"]).to_equal(True)
            # And for a script, which has no page to reload.
            expect("/api/csrf_token" in body["description"]).to_equal(True)

    def test_a_page_whose_token_went_stale_can_ask_for_a_new_one(self) -> None:
        # After Meepearl restarted, say: the page then sends its request
        # again without the person having to reload it.
        application = self.client.application
        with patch.dict(application.config, {"WTF_CSRF_ENABLED": True}):
            stale = {"X-CSRFToken": "made by the Meepearl that is gone"}
            response = self.client.post(
                "/api/create_directory?path=.&name=new", headers=stale
            )
            expect(response.get_json()["code"]).to_equal("token_refused")
            response = self.client.get("/api/csrf_token")
            expect(response.status_code).to_equal(200)
            expect(response.headers["Cache-Control"]).to_equal("no-store")
            fresh = {"X-CSRFToken": response.get_json()["csrf_token"]}
            response = self.client.post(
                "/api/create_directory?path=.&name=new", headers=fresh
            )
            expect(response.status_code).to_equal(200)
        # Not for a page of another site to ask for.
        response = self.client.get(
            "/api/csrf_token", headers={"Referer": "http://evil.example/"}
        )
        expect(response.status_code).to_equal(403)

    def test_a_refusal_is_written_to_the_log(self) -> None:
        from mariner.server import refusals

        refusals.said.clear()
        with self.assertLogs("mariner.server.refusals", level="WARNING") as logs:
            self.client.get("/uvtools/files", headers={"User-Agent": "Mozilla/5.0"})
        message = logs.records[0].getMessage()
        for told in ("browser_not_served", "GET", "/uvtools/files", "127.0.0.1"):
            expect(told in message).to_equal(True)

    def test_the_page_is_not_kept_by_browsers_or_proxies(self) -> None:
        # It carries the token its requests are checked against.
        with patch("mariner.server.render_template", return_value="the page"):
            for url in ("/", "/files"):
                response = self.client.get(url)
                expect(response.headers["Cache-Control"]).to_equal("no-store")

    def test_following_a_link_to_the_page_from_another_site_works(self) -> None:
        # Only what acts or tells is refused, not the page.
        with patch("mariner.server.render_template", return_value="the page"):
            response = self.client.get(
                "/files",
                headers={"Sec-Fetch-Site": "cross-site", "Sec-Fetch-Mode": "navigate"},
            )
        expect(response.status_code).to_equal(200)

    def test_requests_under_a_name_from_the_wider_web_are_refused(self) -> None:
        for url in ("/api/list_files", "/"):
            response = self.client.get(url, headers={"Host": "evil.example"})
            expect(response.status_code).to_equal(403)
            expect(response.get_json()["code"]).to_equal("host_not_allowed")

    def test_upload_file_larger_than_allowed(self) -> None:
        data = {"file": (io.BytesIO(b"x" * 5000), "big.ctb")}
        with patch.dict(self.client.application.config, {"MAX_CONTENT_LENGTH": 2000}):
            response = self.client.post("/api/upload_file", data=data)
        expect(response.status_code).to_equal(413)
        body = response.get_json()
        expect(body["code"]).to_equal("file_too_large")
        expect("2048 MB" in body["description"]).to_equal(True)
        expect(os.path.exists("/mnt/usb_share/big.ctb")).to_equal(False)
        expect(self._leftovers()).to_equal([])

    def test_the_web_server_is_told_the_upload_limit(self) -> None:
        # With room for what a form adds around the file.
        limit = self.client.application.config["MAX_CONTENT_LENGTH"]
        expect(limit).to_equal(config.get_max_upload_bytes() + 1024 * 1024)

    def _stored(self, *parts: str) -> bytes:
        with open(config.get_files_directory().joinpath(*parts), "rb") as file:
            return file.read()

    def _leftovers(self, directory: str = "/mnt/usb_share") -> List[str]:
        return [name for name in os.listdir(directory) if name.endswith(".part")]

    @staticmethod
    def _save_half_then_fail(destination: str, *args: Any, **kwargs: Any) -> None:
        with open(destination, "wb") as file:
            file.write(b"abc")
        raise OSError("disk full")

    def test_upload_file(self) -> None:
        data = {"file": (io.BytesIO(b"abcdef"), "myfile.ctb")}
        response = self.client.post("/api/upload_file", data=data)
        expect(response.status_code).to_equal(200)
        expect(response.get_json()).to_equal({"success": True})
        expect(self._stored("myfile.ctb")).to_equal(b"abcdef")
        expect(self._leftovers()).to_equal([])

    def test_home_assistant_is_told_of_a_file_received_and_of_no_other(self) -> None:
        with patch("mariner.server.home_assistant.tell") as told:
            for name in ("myfile.ctb", "myfile.txt"):
                data = {"file": (io.BytesIO(b"abcdef"), name)}
                self.client.post("/api/upload_file", data=data)
        told.assert_called_once_with(Event.FILE_RECEIVED, "myfile.ctb")

    def test_upload_file_with_upper_case_extension(self) -> None:
        data = {"file": (io.BytesIO(b"abcdef"), "myfile.CtB")}
        response = self.client.post("/api/upload_file", data=data)
        expect(response.status_code).to_equal(200)
        expect(self._stored("myfile.CtB")).to_equal(b"abcdef")

    def test_upload_file_keeps_the_name_it_was_given(self) -> None:
        # Rewriting names loses the extension of a non-ASCII name entirely
        # and leaves the user looking for a file that is stored as something
        # else.
        for name in ("ma pièce (v2).ctb", "模型.ctb"):
            data = {"file": (io.BytesIO(b"abcdef"), name)}
            response = self.client.post("/api/upload_file", data=data)
            expect(response.status_code).to_equal(200)
            expect(self._stored(name)).to_equal(b"abcdef")

    def test_upload_file_with_unsafe_filename(self) -> None:
        for name in ("../../../etc/passwd.ctb", "john's model.ctb", "a\rb.ctb"):
            data = {"file": (io.BytesIO(b"abcdef"), name)}
            response = self.client.post("/api/upload_file", data=data)
            expect(response.status_code).to_equal(400)
        expect(os.path.exists("/etc/passwd.ctb")).to_equal(False)

    def test_upload_file_replaces_an_existing_file(self) -> None:
        data = {"file": (io.BytesIO(b"new contents"), "foobar.ctb")}
        response = self.client.post("/api/upload_file", data=data)
        expect(response.status_code).to_equal(200)
        expect(self._stored("foobar.ctb")).to_equal(b"new contents")
        expect(self._leftovers()).to_equal([])

    def test_upload_file_that_fails_leaves_nothing_behind(self) -> None:
        data = {"file": (io.BytesIO(b"abcdef"), "myfile.ctb")}
        # The failure comes after some bytes were written, so the test fails
        # if the half-written scratch file is not removed.
        with patch.object(
            FileStorage, "save", side_effect=self._save_half_then_fail
        ), self.assertLogs("mariner.server.api", level="WARNING") as logs:
            response = self.client.post("/api/upload_file", data=data)
        # Said in words the page can show: the usual cause is a full drive.
        expect(response.status_code).to_equal(500)
        body = response.get_json()
        expect(body["code"]).to_equal("upload_not_stored")
        expect("myfile.ctb" in body["description"]).to_equal(True)
        expect("disk full" in response.get_data(as_text=True)).to_equal(False)
        expect(len(logs.records)).to_equal(1)
        expect(os.path.exists("/mnt/usb_share/myfile.ctb")).to_equal(False)
        expect(self._leftovers()).to_equal([])

    def _printer_is_printing(self, selected_file: str) -> None:
        printer_access.forget_everything()
        self.printer_mock.get_print_status.return_value = PrintStatus(
            state=PrinterState.PRINTING, current_byte=5000, total_bytes=10000
        )
        self.printer_mock.get_selected_file.return_value = selected_file

    def test_upload_file_refuses_to_replace_the_file_being_printed(self) -> None:
        # The printer reads the file layer by layer for the whole print, so
        # swapping it underneath would ruin the print in progress.
        self._printer_is_printing("foobar.ctb")
        data = {"file": (io.BytesIO(b"new contents"), "foobar.ctb")}
        with patch.object(FileStorage, "save") as save_mock:
            response = self.client.post("/api/upload_file", data=data)
        expect(response.status_code).to_equal(409)
        body = response.get_json()
        expect(body["code"]).to_equal("file_in_use")
        expect(body["title"]).to_equal("File In Use")
        expect(body["description"]).to_equal(
            "foobar.ctb is in use by the print in progress. Wait for the print "
            "to finish or stop it first, or store the file under another name."
        )
        # Refused before anything was written.
        save_mock.assert_not_called()
        expect(self._stored("foobar.ctb")).to_equal(self.ctb_file_contents)
        expect(self._leftovers()).to_equal([])

    def test_upload_file_with_another_name_while_printing(self) -> None:
        self._printer_is_printing("foobar.ctb")
        data = {"file": (io.BytesIO(b"abcdef"), "other.ctb")}
        response = self.client.post("/api/upload_file", data=data)
        expect(response.status_code).to_equal(200)
        expect(self._stored("other.ctb")).to_equal(b"abcdef")

    def test_upload_file_replaces_a_file_that_is_selected_but_not_printing(
        self,
    ) -> None:
        self.printer_mock.get_print_status.return_value = PrintStatus(
            state=PrinterState.IDLE, counters_seen=True
        )
        self.printer_mock.get_selected_file.return_value = "foobar.ctb"
        data = {"file": (io.BytesIO(b"new contents"), "foobar.ctb")}
        response = self.client.post("/api/upload_file", data=data)
        expect(response.status_code).to_equal(200)
        expect(self._stored("foobar.ctb")).to_equal(b"new contents")

    def test_upload_file_refuses_when_a_print_starts_while_it_is_written(self) -> None:
        # The first check passes, then a print starts while the file is being
        # written to disk. The check made as the file is moved into place
        # must still catch it.
        self.printer_mock.get_print_status.return_value = PrintStatus(
            state=PrinterState.IDLE, counters_seen=True
        )
        self.printer_mock.get_selected_file.return_value = "foobar.ctb"
        real_save: Callable[..., None] = FileStorage.save

        def save_while_a_print_starts(
            storage: FileStorage, destination: str, *args: Any, **kwargs: Any
        ) -> None:
            real_save(storage, destination, *args, **kwargs)
            # Started from the printer's own screen, and noticed: the
            # remembered status is dropped as it would be once it expired.
            self._printer_is_printing("foobar.ctb")

        data = {"file": (io.BytesIO(b"new contents"), "foobar.ctb")}
        with patch.object(
            FileStorage, "save", autospec=True, side_effect=save_while_a_print_starts
        ):
            response = self.client.post("/api/upload_file", data=data)

        expect(response.status_code).to_equal(409)
        expect(self._stored("foobar.ctb")).to_equal(self.ctb_file_contents)
        expect(self._leftovers()).to_equal([])

    def _printer_is_silent(self) -> None:
        printer_access.forget_everything()
        self.printer_mock.get_print_status.return_value = PrintStatus(
            state=PrinterState.CLOSED, silent=True
        )

    def test_upload_file_does_not_replace_a_file_when_the_printer_is_silent(
        self,
    ) -> None:
        # With no answer there is no telling whether the file is being
        # printed, so it is left alone and the client is told why.
        self._printer_is_silent()
        data = {"file": (io.BytesIO(b"new contents"), "foobar.ctb")}
        response = self.client.post("/api/upload_file", data=data)
        expect(response.status_code).to_equal(409)
        expect(response.get_json()["code"]).to_equal("printer_not_answering")
        expect(self._stored("foobar.ctb")).to_equal(self.ctb_file_contents)
        expect(self._leftovers()).to_equal([])

    def test_upload_file_under_a_new_name_works_when_the_printer_is_silent(
        self,
    ) -> None:
        self._printer_is_silent()
        data = {"file": (io.BytesIO(b"abcdef"), "other.ctb")}
        response = self.client.post("/api/upload_file", data=data)
        expect(response.status_code).to_equal(200)
        expect(self._stored("other.ctb")).to_equal(b"abcdef")
        # A new file cannot be in use, so the printer is not even asked.
        self.printer_mock.get_print_status.assert_not_called()

    def test_upload_file_goes_through_once_the_printer_answers_again(self) -> None:
        self._printer_is_silent()
        data = {"file": (io.BytesIO(b"new contents"), "foobar.ctb")}
        expect(self.client.post("/api/upload_file", data=data).status_code).to_equal(
            409
        )

        # Reading the status asks the printer anew, which is what a client
        # does to retry.
        self.printer_mock.get_print_status.return_value = PrintStatus(
            state=PrinterState.IDLE, counters_seen=True
        )
        self.printer_mock.get_selected_file.return_value = ""
        expect(self.client.get("/api/print_status").get_json()["state"]).to_equal(
            "IDLE"
        )
        data = {"file": (io.BytesIO(b"new contents"), "foobar.ctb")}
        expect(self.client.post("/api/upload_file", data=data).status_code).to_equal(
            200
        )
        expect(self._stored("foobar.ctb")).to_equal(b"new contents")

    def test_upload_file_does_not_replace_a_file_when_the_printing_file_is_unknown(
        self,
    ) -> None:
        self.fs.create_file("/mnt/usb_share/other.ctb", contents=b"old")
        self._printer_is_printing("foobar.ctb")
        self.printer_mock.get_selected_file.side_effect = UnexpectedPrinterResponse(
            "ok\r\n"
        )
        data = {"file": (io.BytesIO(b"abcdef"), "other.ctb")}
        with patch("mariner.server.utils.time.sleep"):
            response = self.client.post("/api/upload_file", data=data)
        expect(response.status_code).to_equal(409)
        body = response.get_json()
        # Not "printer not answering": it answered, and it is printing.
        expect(body["code"]).to_equal("print_file_unknown")
        expect(body["title"]).to_equal("Print In Progress")
        expect(self._stored("other.ctb")).to_equal(b"old")

    def test_a_silent_printer_can_be_overridden_when_the_user_says_it_is_off(
        self,
    ) -> None:
        self._printer_is_silent()
        refused = self.client.post("/api/delete_file?filename=foobar.ctb")
        expect(refused.get_json()["can_be_overridden"]).to_equal(True)

        response = self.client.post(
            "/api/delete_file?filename=foobar.ctb&ignore_unreachable_printer=1"
        )
        expect(response.status_code).to_equal(200)
        expect(os.path.exists("/mnt/usb_share/foobar.ctb")).to_equal(False)

    def test_a_refusal_known_beforehand_writes_nothing(self) -> None:
        # Without the user's word, a silent printer is reason enough.
        self._printer_is_silent()
        with patch.object(FileStorage, "save") as save:
            data = {"file": (io.BytesIO(b"new contents"), "foobar.ctb")}
            response = self.client.post("/api/upload_file", data=data)
        expect(response.status_code).to_equal(409)
        save.assert_not_called()

        # With it, anything but silence still is.
        self._printer_is_printing("foobar.ctb")
        with patch.object(FileStorage, "save") as save:
            data = {"file": (io.BytesIO(b"new contents"), "foobar.ctb")}
            response = self.client.post(
                "/api/upload_file?ignore_unreachable_printer=1", data=data
            )
        expect(response.status_code).to_equal(409)
        save.assert_not_called()

    def test_an_overriding_upload_asks_the_silent_printer_only_once(self) -> None:
        # Giving up on a silent printer takes seconds each time. The first
        # request is the one that was refused and led the user to confirm.
        self._printer_is_silent()
        data = {"file": (io.BytesIO(b"new contents"), "foobar.ctb")}
        expect(self.client.post("/api/upload_file", data=data).status_code).to_equal(
            409
        )
        self.printer_mock.get_print_status.reset_mock()

        data = {"file": (io.BytesIO(b"new contents"), "foobar.ctb")}
        response = self.client.post(
            "/api/upload_file?ignore_unreachable_printer=1", data=data
        )
        expect(response.status_code).to_equal(200)
        expect(self.printer_mock.get_print_status.call_count).to_equal(1)

    def test_upload_file_cannot_reach_a_transfer_under_another_name(self) -> None:
        # Stands for the short alias FAT gives the same entry.
        self.fs.create_file(
            "/mnt/usb_share/.upload-0123456789abcdef.part", contents=b"half"
        )
        self.fs.create_link(
            "/mnt/usb_share/.upload-0123456789abcdef.part", "/mnt/usb_share/alias.ctb"
        )
        data = {"file": (io.BytesIO(b"new contents"), "alias.ctb")}
        response = self.client.post("/api/upload_file", data=data)
        expect(response.status_code).to_equal(400)
        with open("/mnt/usb_share/.upload-0123456789abcdef.part", "rb") as file:
            expect(file.read()).to_equal(b"half")

    def test_only_the_exact_value_asks_for_the_override(self) -> None:
        self._printer_is_silent()
        for value in ("0", "true", "", "11"):
            response = self.client.post(
                f"/api/delete_file?filename=foobar.ctb"
                f"&ignore_unreachable_printer={value}"
            )
            expect(response.status_code).to_equal(409)
        expect(os.path.exists("/mnt/usb_share/foobar.ctb")).to_equal(True)

    def test_delete_file_spares_another_that_took_its_name(self) -> None:
        path = "/mnt/usb_share/foobar.ctb"
        shown = told_version(os.stat(path))
        asked = f"/api/delete_file?filename=foobar.ctb&version={shown}"
        os.utime(path, (5, 5))
        refused = self.client.post(asked)
        expect(refused.status_code).to_equal(409)
        expect(refused.get_json()["code"]).to_equal("file_replaced")
        expect(os.path.exists(path)).to_equal(True)
        shown = told_version(os.stat(path))
        asked = f"/api/delete_file?filename=foobar.ctb&version={shown}"
        expect(self.client.post(asked).status_code).to_equal(200)
        expect(os.path.exists(path)).to_equal(False)

    def test_delete_file_cannot_reach_a_transfer_that_began_meanwhile(self) -> None:
        # Stands for the short alias FAT gives a scratch file, asked for
        # just before the transfer creates it.
        self.fs.create_file("/mnt/usb_share/UPLOAD~1.PAR", contents=b"half")
        with patch("mariner.server.api.remove_entry") as remove:
            remove.side_effect = FileNotFoundError("hidden by now")
            response = self.client.post("/api/delete_file?filename=UPLOAD~1.PAR")
        expect(response.status_code).to_equal(404)
        remove.assert_called_once_with(pathlib.Path("/mnt/usb_share/UPLOAD~1.PAR"))

    def test_upload_file_trims_the_name_before_looking_at_its_extension(
        self,
    ) -> None:
        # As UVtools and slicers have it: "model.ctb " is model.ctb.
        data = {"file": (io.BytesIO(self.ctb_file_contents), "trimmed.ctb ")}
        response = self.client.post("/api/upload_file", data=data)
        expect(response.status_code).to_equal(200)
        expect(self._stored("trimmed.ctb")).to_equal(self.ctb_file_contents)

    def test_upload_onto_a_link_replaces_the_link_and_not_its_target(self) -> None:
        self.fs.create_file("/mnt/usb_share/sub/notes.txt", contents=b"notes")
        self.fs.create_symlink(
            "/mnt/usb_share/linked.ctb", "/mnt/usb_share/sub/notes.txt"
        )
        data = {"file": (io.BytesIO(b"new contents"), "linked.ctb")}
        response = self.client.post("/api/upload_file", data=data)
        expect(response.status_code).to_equal(200)
        expect(self._stored("sub/notes.txt")).to_equal(b"notes")
        expect(os.path.islink("/mnt/usb_share/linked.ctb")).to_equal(False)
        expect(self._stored("linked.ctb")).to_equal(b"new contents")

    def test_an_upload_can_override_a_silent_printer_too(self) -> None:
        self._printer_is_silent()
        data = {"file": (io.BytesIO(b"new contents"), "foobar.ctb")}
        response = self.client.post(
            "/api/upload_file?ignore_unreachable_printer=1", data=data
        )
        expect(response.status_code).to_equal(200)
        expect(self._stored("foobar.ctb")).to_equal(b"new contents")

    def test_an_override_does_not_go_through_if_the_printer_now_answers(
        self,
    ) -> None:
        # Refused because the printer was silent. Before the user confirms,
        # the printer comes back, printing that very file.
        self._printer_is_silent()
        expect(
            self.client.post("/api/delete_file?filename=foobar.ctb").status_code
        ).to_equal(409)
        self.printer_mock.get_print_status.return_value = PrintStatus(
            state=PrinterState.PRINTING,
            current_byte=5000,
            total_bytes=10000,
            counters_seen=True,
        )
        self.printer_mock.get_selected_file.return_value = "foobar.ctb"

        response = self.client.post(
            "/api/delete_file?filename=foobar.ctb&ignore_unreachable_printer=1"
        )
        expect(response.status_code).to_equal(409)
        expect(response.get_json()["code"]).to_equal("file_in_use")
        expect(os.path.exists("/mnt/usb_share/foobar.ctb")).to_equal(True)

    def test_a_print_in_progress_cannot_be_overridden(self) -> None:
        self._printer_is_printing("foobar.ctb")
        response = self.client.post(
            "/api/delete_file?filename=foobar.ctb&ignore_unreachable_printer=1"
        )
        expect(response.status_code).to_equal(409)
        expect(response.get_json()["can_be_overridden"]).to_equal(False)
        expect(os.path.exists("/mnt/usb_share/foobar.ctb")).to_equal(True)

        data = {"file": (io.BytesIO(b"new contents"), "foobar.ctb")}
        response = self.client.post(
            "/api/upload_file?ignore_unreachable_printer=1", data=data
        )
        expect(response.status_code).to_equal(409)
        expect(self._stored("foobar.ctb")).to_equal(self.ctb_file_contents)

    def test_a_file_is_in_use_from_the_moment_its_print_is_started(self) -> None:
        # For a moment after being told to print, the printer still says it
        # is idle. The file must be protected during that moment too.
        response = self.client.post(
            "/api/printer/command/start_print?filename=foobar.ctb"
        )
        expect(response.status_code).to_equal(200)

        response = self.client.post("/api/delete_file?filename=foobar.ctb")
        expect(response.status_code).to_equal(409)
        body = response.get_json()
        expect(body["code"]).to_equal("print_just_started")
        expect(body["title"]).to_equal("Print Just Started")
        expect(body["description"]).to_equal(
            "foobar.ctb is in use by a print that was started a moment ago. It "
            "stays protected for half a minute, even if that print was "
            "stopped. Try again then."
        )
        expect(body["can_be_overridden"]).to_equal(False)
        expect(os.path.exists("/mnt/usb_share/foobar.ctb")).to_equal(True)

        data = {"file": (io.BytesIO(b"new contents"), "foobar.ctb")}
        expect(self.client.post("/api/upload_file", data=data).status_code).to_equal(
            409
        )
        expect(self._stored("foobar.ctb")).to_equal(self.ctb_file_contents)

    def test_a_start_whose_answer_was_lost_still_protects_the_file(self) -> None:
        self.printer_mock.start_printing.side_effect = UnexpectedPrinterResponse("\r\n")
        response = self.client.post(
            "/api/printer/command/start_print?filename=foobar.ctb"
        )
        expect(response.status_code).to_equal(500)
        response = self.client.post("/api/delete_file?filename=foobar.ctb")
        expect(response.status_code).to_equal(409)
        expect(os.path.exists("/mnt/usb_share/foobar.ctb")).to_equal(True)

    def test_upload_file_onto_the_name_of_a_folder(self) -> None:
        self.fs.create_dir("/mnt/usb_share/batch.ctb")
        data = {"file": (io.BytesIO(b"abcdef"), "batch.ctb")}
        response = self.client.post("/api/upload_file", data=data)
        expect(response.status_code).to_equal(400)
        expect(os.path.isdir("/mnt/usb_share/batch.ctb")).to_equal(True)
        expect(self._leftovers()).to_equal([])

    def _printer_answers_only_ok(self) -> None:
        printer_access.forget_everything()
        self.printer_mock.get_print_status.return_value = PrintStatus(
            state=PrinterState.IDLE
        )

    def test_an_unclear_answer_from_the_printer_has_its_own_explanation(
        self,
    ) -> None:
        self._printer_answers_only_ok()
        response = self.client.post("/api/delete_file?filename=foobar.ctb")
        expect(response.status_code).to_equal(409)
        body = response.get_json()
        expect(body["code"]).to_equal("printer_answer_unclear")
        expect(body["title"]).to_equal("Printer Answer Unclear")
        expect(body["description"]).to_equal(
            "Meepearl could not get a clear answer from the printer, so there "
            "is no telling whether foobar.ctb is being printed, and it was "
            "left untouched. Try again in a moment."
        )
        expect(body["can_be_overridden"]).to_equal(False)

    def test_a_serial_port_that_could_not_be_used_cannot_be_overridden(self) -> None:
        # Meepearl's own trouble (no permission, too many open files): the
        # printer was never asked, so it cannot be taken to be off.
        printer_access.forget_everything()
        self.printer_mock.get_print_status.return_value = PrintStatus(
            state=PrinterState.CLOSED
        )
        response = self.client.post(
            "/api/delete_file?filename=foobar.ctb&ignore_unreachable_printer=1"
        )
        expect(response.status_code).to_equal(409)
        body = response.get_json()
        expect(body["code"]).to_equal("printer_answer_unclear")
        expect(body["can_be_overridden"]).to_equal(False)
        expect(os.path.exists("/mnt/usb_share/foobar.ctb")).to_equal(True)

    def test_an_unclear_answer_from_the_printer_cannot_be_overridden(self) -> None:
        self._printer_answers_only_ok()
        response = self.client.post(
            "/api/delete_file?filename=foobar.ctb&ignore_unreachable_printer=1"
        )
        expect(response.status_code).to_equal(409)
        expect(response.get_json()["code"]).to_equal("printer_answer_unclear")
        expect(os.path.exists("/mnt/usb_share/foobar.ctb")).to_equal(True)

        data = {"file": (io.BytesIO(b"new contents"), "foobar.ctb")}
        response = self.client.post(
            "/api/upload_file?ignore_unreachable_printer=1", data=data
        )
        expect(response.status_code).to_equal(409)
        expect(self._stored("foobar.ctb")).to_equal(self.ctb_file_contents)

    def test_delete_file_that_someone_else_just_removed(self) -> None:
        with patch(
            "mariner.server.api.os.remove", side_effect=FileNotFoundError("gone")
        ):
            response = self.client.post("/api/delete_file?filename=foobar.ctb")
        expect(response.status_code).to_equal(404)

    def test_upload_file_into_a_folder_that_was_just_removed(self) -> None:
        self.fs.create_dir("/mnt/usb_share/batch")
        data = {"file": (io.BytesIO(b"contents"), "new.ctb")}
        with patch.object(
            FileStorage, "save", side_effect=FileNotFoundError("folder gone")
        ):
            response = self.client.post("/api/upload_file?path=batch", data=data)
        expect(response.status_code).to_equal(404)
        expect(response.get_json()["code"]).to_equal("folder_gone")
        expect(self._leftovers()).to_equal([])

    def test_delete_file_is_refused_when_the_printer_is_silent(self) -> None:
        self._printer_is_silent()
        response = self.client.post("/api/delete_file?filename=foobar.ctb")
        expect(response.status_code).to_equal(409)
        body = response.get_json()
        expect(body["code"]).to_equal("printer_not_answering")
        expect(body["description"]).to_equal(
            "The printer did not answer, so there is no telling whether "
            "foobar.ctb is being printed, and it was left untouched. Check that "
            "the printer is on and connected, then try again."
        )
        expect(os.path.exists("/mnt/usb_share/foobar.ctb")).to_equal(True)

    def test_delete_file_refuses_the_file_being_printed(self) -> None:
        self._printer_is_printing("foobar.ctb")
        response = self.client.post("/api/delete_file?filename=foobar.ctb")
        expect(response.status_code).to_equal(409)
        body = response.get_json()
        expect(body["code"]).to_equal("file_in_use")
        # No advice about storing under another name: nothing is being stored.
        expect(body["description"]).to_equal(
            "foobar.ctb is in use by the print in progress. Wait for the print "
            "to finish or stop it first."
        )
        expect(os.path.exists("/mnt/usb_share/foobar.ctb")).to_equal(True)

    def test_print_status_forgets_its_layer_estimate_when_the_printer_goes_silent(
        self,
    ) -> None:
        self.printer_mock.get_print_status.return_value = PrintStatus(
            state=PrinterState.CLOSED, silent=True
        )
        with patch("mariner.server.api.reset_progress_tracking") as reset_mock:
            response = self.client.get("/api/print_status")
        expect(response.get_json()["state"]).to_equal("CLOSED")
        reset_mock.assert_called_once_with()

    def test_print_status_when_the_file_being_printed_is_not_here(self) -> None:
        # Started from the printer's own screen, from a file Meepearl cannot
        # see. The dashboard must keep working, without layer details.
        self._printer_is_printing("elsewhere.ctb")
        response = self.client.get("/api/print_status")
        expect(response.status_code).to_equal(200)
        expect(response.get_json()).to_equal(
            {
                "state": "PRINTING",
                "selected_file": "elsewhere.ctb",
                "progress": 50.0,
                "adhesion_check": None,
            }
        )

    def test_print_status_when_the_file_being_printed_cannot_be_parsed(self) -> None:
        self.fs.create_file("/mnt/usb_share/corrupt.ctb", contents=b"not a ctb")
        self._printer_is_printing("corrupt.ctb")
        response = self.client.get("/api/print_status")
        expect(response.status_code).to_equal(200)
        expect(response.get_json()["state"]).to_equal("PRINTING")
        expect(response.get_json()["progress"]).to_equal(50.0)

    def test_upload_file_to_subdirectory(self) -> None:
        self.fs.create_dir("/mnt/usb_share/uploads/")
        data = {"file": (io.BytesIO(b"abcdef"), "myfile.ctb")}
        response = self.client.post("/api/upload_file?path=uploads", data=data)
        expect(response.status_code).to_equal(200)
        expect(self._stored("uploads", "myfile.ctb")).to_equal(b"abcdef")

    def test_upload_file_with_invalid_parent_path(self) -> None:
        data = {"file": (io.BytesIO(b"abcdef"), "myfile.ctb")}
        response = self.client.post("/api/upload_file?path=../../etc", data=data)
        expect(response.status_code).to_equal(400)

    def test_upload_file_to_missing_directory(self) -> None:
        data = {"file": (io.BytesIO(b"abcdef"), "myfile.ctb")}
        response = self.client.post("/api/upload_file?path=no_such_dir", data=data)
        expect(response.status_code).to_equal(404)

    def test_delete_file(self) -> None:
        expect(os.path.exists(config.get_files_directory() / "mariner.ctb")).to_equal(
            False
        )
        self.fs.create_file(
            "/mnt/usb_share/mariner.ctb", contents=self.ctb_file_contents
        )
        expect(os.path.exists(config.get_files_directory() / "mariner.ctb")).to_equal(
            True
        )

        response = self.client.post("/api/delete_file?filename=mariner.ctb")
        expect(response.status_code).to_equal(200)
        expect(response.get_json()).to_equal({"success": True})
        expect(os.path.exists(config.get_files_directory() / "mariner.ctb")).to_equal(
            False
        )

    def test_delete_file_removes_a_link_and_leaves_its_target(self) -> None:
        self.fs.create_symlink("/mnt/usb_share/link.ctb", "/mnt/usb_share/foobar.ctb")
        response = self.client.post("/api/delete_file?filename=link.ctb")
        expect(response.status_code).to_equal(200)
        expect(os.path.lexists("/mnt/usb_share/link.ctb")).to_equal(False)
        expect(os.path.exists("/mnt/usb_share/foobar.ctb")).to_equal(True)

    def test_delete_file_removes_a_link_whose_target_is_gone(self) -> None:
        # The listing shows it, so it must be possible to get rid of it.
        self.fs.create_symlink("/mnt/usb_share/dangling.ctb", "/mnt/usb_share/gone")
        response = self.client.post("/api/delete_file?filename=dangling.ctb")
        expect(response.status_code).to_equal(200)
        expect(os.path.lexists("/mnt/usb_share/dangling.ctb")).to_equal(False)

    def test_transfers_in_progress_are_out_of_reach_of_every_route(self) -> None:
        self.fs.create_file("/mnt/usb_share/.sdcp_uploads/abcd.part", contents=b"x")
        self.fs.create_file("/mnt/usb_share/.upload-0123abcd.part", contents=b"x")

        expect(
            self.client.get("/api/list_files?path=.sdcp_uploads").status_code
        ).to_equal(400)
        for hidden in (".sdcp_uploads/abcd.part", ".upload-0123abcd.part"):
            response = self.client.post(f"/api/delete_file?filename={hidden}")
            expect(response.status_code).to_equal(400)
            expect(
                self.client.get(f"/api/file_details?filename={hidden}").status_code
            ).to_equal(400)
        data = {"file": (io.BytesIO(b"abcdef"), "myfile.ctb")}
        expect(
            self.client.post(
                "/api/upload_file?path=.sdcp_uploads", data=data
            ).status_code
        ).to_equal(400)
        expect(
            self.client.post(
                "/api/create_directory?path=.sdcp_uploads&name=d"
            ).status_code
        ).to_equal(400)

        expect(os.listdir("/mnt/usb_share/.sdcp_uploads")).to_equal(["abcd.part"])
        expect(os.path.exists("/mnt/usb_share/.upload-0123abcd.part")).to_equal(True)

    def test_delete_file_that_is_not_file(self) -> None:
        self.fs.create_dir("/mnt/usb_share/meepearl")
        with patch("os.remove") as remove_mock:
            response = self.client.post("/api/delete_file?filename=meepearl")
        remove_mock.assert_not_called()
        expect(response.status_code).to_equal(400)

    def test_delete_file_with_invalid_path(self) -> None:
        response = self.client.post("/api/delete_file?filename=../../etc/passwd")
        expect(response.status_code).to_equal(400)

    def test_create_directory(self) -> None:
        response = self.client.post("/api/create_directory?path=.&name=my_project")
        expect(response.status_code).to_equal(200)
        expect(response.get_json()).to_equal({"success": True})
        expect(os.path.isdir(config.get_files_directory() / "my_project")).to_equal(
            True
        )

    def test_refusals_of_a_file_say_why(self) -> None:
        # In words the page can show, with a code it can translate: a bare
        # refusal reads "error 400" to whoever sent the file.
        import io

        def upload(name: str) -> Any:
            return self.client.post(
                "/api/upload_file",
                data={"file": (io.BytesIO(b"x"), name)},
                content_type="multipart/form-data",
            )

        for name, code in (
            ("bob's model.ctb", "name_not_allowed"),
            ("what?.ctb", "name_not_allowed"),
            ("notes.txt", "type_not_supported"),
            ("model", "type_not_supported"),
        ):
            response = upload(name)
            expect(response.status_code).to_equal(400)
            body = response.get_json()
            expect(body["code"]).to_equal(code)
            expect(len(body["description"]) > 20).to_equal(True)
        # The kinds that are taken are named.
        expect(".ctb" in upload("notes.txt").get_json()["description"]).to_equal(True)
        # Read where a networked printer prints it, but not by one on the
        # serial line.
        refused = upload("model.goo").get_json()
        expect(refused["code"]).to_equal("type_not_supported")
        expect(".goo" in refused["description"]).to_equal(False)
        # The apostrophe, which is what most often gets a name refused.
        description = upload("bob's model.ctb").get_json()["description"]
        expect("apostrophe" in description).to_equal(True)
        # And nothing the server does not hold to: a name may start with
        # a dot.
        expect("start" in description).to_equal(False)
        expect(upload(".model.ctb").status_code).to_equal(200)

    def test_a_folder_that_is_gone_is_said_to_be(self) -> None:
        # Removed from another tab, or through the slicer, while the page
        # showed it: "error 404" tells the reader nothing to do.
        import io

        for response in (
            self.client.get("/api/list_files?path=gone"),
            self.client.post("/api/create_directory?path=gone&name=new"),
            self.client.post(
                "/api/upload_file?path=gone",
                data={"file": (io.BytesIO(b"x"), "model.ctb")},
                content_type="multipart/form-data",
            ),
        ):
            expect(response.status_code).to_equal(404)
            body = response.get_json()
            expect(body["code"]).to_equal("folder_gone")
            expect(len(body["description"]) > 20).to_equal(True)

    def test_a_file_is_not_put_in_the_place_of_a_folder(self) -> None:
        import io

        self.fs.create_dir("/mnt/usb_share/batch.ctb")
        response = self.client.post(
            "/api/upload_file",
            data={"file": (io.BytesIO(b"x"), "batch.ctb")},
            content_type="multipart/form-data",
        )
        expect(response.status_code).to_equal(400)
        # Not the code of a new folder whose name is taken: the words for
        # that one would be wrong here.
        expect(response.get_json()["code"]).to_equal("name_is_a_folder")

    def test_a_file_removed_as_it_is_deleted_is_said_to_be_gone(self) -> None:
        # By someone else, between the check and the removal.
        self.fs.create_file("/mnt/usb_share/model.ctb", contents="x")
        with patch(
            "mariner.server.api.remove_entry", side_effect=FileNotFoundError()
        ), patch("mariner.server.api._guard_for_this_request") as guard:
            guard.return_value = lambda path: contextlib.nullcontext()
            response = self.client.post("/api/delete_file?filename=model.ctb")
        expect(response.status_code).to_equal(404)
        expect(response.get_json()["code"]).to_equal("file_gone")

    def test_a_file_that_is_gone_is_said_to_be(self) -> None:
        # Removed from another tab, or through the slicer, since the list
        # was shown.
        response = self.client.post("/api/delete_file?filename=gone.ctb")
        expect(response.status_code).to_equal(404)
        expect(response.get_json()["code"]).to_equal("file_gone")
        response = self.client.post(
            "/api/printer/command/start_print?filename=gone.ctb"
        )
        expect(response.status_code).to_equal(404)
        expect(response.get_json()["code"]).to_equal("file_gone")
        self.printer_mock.start_printing.assert_not_called()

    def test_a_folder_that_looks_like_a_file_is_said_to_be_a_folder(self) -> None:
        # Not "file gone": the entry is there, and the upload route already
        # answers name_is_a_folder for the same case.
        self.fs.create_dir("/mnt/usb_share/a.ctb")
        response = self.client.post("/api/printer/command/start_print?filename=a.ctb")
        expect(response.status_code).to_equal(400)
        expect(response.get_json()["code"]).to_equal("name_is_a_folder")
        # Worded for an upload and for a print alike.
        expect(response.get_json()["description"]).to_equal(
            "This is the name of a folder, not of a file."
        )
        self.printer_mock.start_printing.assert_not_called()

    def test_a_file_that_cannot_be_printed_is_said_to_be(self) -> None:
        self.fs.create_file("/mnt/usb_share/notes.txt", contents="x")
        response = self.client.post(
            "/api/printer/command/start_print?filename=notes.txt"
        )
        expect(response.status_code).to_equal(400)
        expect(response.get_json()["code"]).to_equal("type_not_supported")
        self.printer_mock.start_printing.assert_not_called()

    def test_create_directory_says_why_it_could_not(self) -> None:
        # In words the page can show, with a code it can translate.
        self.fs.create_dir("/mnt/usb_share/there")
        self.fs.create_file("/mnt/usb_share/taken.ctb")
        for name, code in (
            ("there", "folder_exists"),
            ("taken.ctb", "folder_exists"),
            ("..", "name_not_allowed"),
            ("a/b", "name_not_allowed"),
            ("", "name_not_allowed"),
            ("x" * 300, "name_not_allowed"),
        ):
            response = self.client.post(f"/api/create_directory?path=.&name={name}")
            expect(response.status_code).to_equal(400)
            body = response.get_json()
            expect(body["code"]).to_equal(code)
            expect(len(body["description"]) > 10).to_equal(True)
            if code == "name_not_allowed":
                # Whichever of its faults the name has is among those said.
                expect("255" in body["description"]).to_equal(True)
        with patch("os.mkdir", side_effect=OSError(36, "File name too long")):
            response = self.client.post("/api/create_directory?path=.&name=new")
        expect(response.status_code).to_equal(400)
        expect(response.get_json()["code"]).to_equal("folder_not_created")

    def test_create_directory_keeps_the_name_it_was_given(self) -> None:
        response = self.client.post(
            "/api/create_directory?path=.&name=mes%20pi%C3%A8ces"
        )
        expect(response.status_code).to_equal(200)
        expect(os.path.isdir(config.get_files_directory() / "mes pièces")).to_equal(
            True
        )

    def test_create_directory_with_unsafe_name(self) -> None:
        for name in (
            "..",
            "a%2Fb",
            "it%27s",
            "a%0Ab",
            "a%3Ab",
            "a%3F",
            # Reserved for transfers in progress, which listings hide.
            ".upload-0123456789abcdef.part",
            ".sdcp_uploads",
        ):
            response = self.client.post(f"/api/create_directory?path=.&name={name}")
            expect(response.status_code).to_equal(400)

    def test_create_directory_under_subdirectory(self) -> None:
        self.fs.create_dir("/mnt/usb_share/nested/")
        response = self.client.post("/api/create_directory?path=nested&name=sub")
        expect(response.status_code).to_equal(200)
        expect(os.path.isdir(config.get_files_directory() / "nested" / "sub")).to_equal(
            True
        )

    def test_create_directory_no_deeper_than_any_use_calls_for(self) -> None:
        # A chain of a thousand folders, made a request at a time, used to
        # keep Meepearl from starting again.
        path = "."
        for level in range(1, 17):
            response = self.client.post(f"/api/create_directory?path={path}&name=d")
            expect(response.status_code).to_equal(200)
            path = "/".join(["d"] * level)
        response = self.client.post(f"/api/create_directory?path={path}&name=d")
        expect(response.status_code).to_equal(400)
        body = response.get_json()
        expect(body["code"]).to_equal("folder_too_deep")
        expect("16" in body["description"]).to_equal(True)
        expect(os.path.exists(f"/mnt/usb_share/{path}/d")).to_equal(False)

    def test_a_print_keeps_the_name_of_the_resin_in_the_vat(self) -> None:
        self._record("foobar.ctb", 400)
        with patch(
            "mariner.server.resins.in_vat",
            return_value={"name": "Aqua", "colour": "#00aaaa"},
        ):
            self._record("foobar.ctb", 400)
        prints = self.client.get("/api/history").get_json()["prints"]
        expect([ended["resin_name"] for ended in prints]).to_equal(["Aqua", None])
        [file] = self.client.get("/api/printed_files").get_json()["files"]
        expect(file["prints"]["last_resin"]).to_equal("Aqua")

    def _move(self, path: str, **to: str) -> Any:
        return self.client.post("/api/move", query_string={"path": path, **to})

    def _refused(self, code: str, path: str, status: int = 400, **to: str) -> None:
        response = self._move(path, **to)
        expect(response.status_code).to_equal(status)
        expect(response.get_json()["code"]).to_equal(code)

    def test_a_file_is_given_another_name(self) -> None:
        response = self._move("foobar.ctb", name="Épée 2.ctb")
        expect(response.status_code).to_equal(200)
        expect(response.get_json()).to_equal({"path": "Épée 2.ctb"})
        expect(self._stored("Épée 2.ctb")).to_equal(self.ctb_file_contents)
        expect(os.path.exists("/mnt/usb_share/foobar.ctb")).to_equal(False)

    def test_a_file_is_put_in_another_folder_and_back(self) -> None:
        self.fs.create_dir("/mnt/usb_share/a/b")
        response = self._move("foobar.ctb", folder="a/b")
        expect(response.get_json()).to_equal({"path": "a/b/foobar.ctb"})
        response = self._move("a/b/foobar.ctb", folder=".", name="back.ctb")
        expect(response.get_json()).to_equal({"path": "back.ctb"})
        expect(self._stored("back.ctb")).to_equal(self.ctb_file_contents)

    def test_what_is_renamed_without_a_folder_stays_in_its_own(self) -> None:
        self.fs.create_file("/mnt/usb_share/a/one.ctb", contents=b"1")
        response = self._move("a/one.ctb", name="two.ctb")
        expect(response.get_json()).to_equal({"path": "a/two.ctb"})

    def test_a_folder_moves_with_all_it_holds(self) -> None:
        self.fs.create_file("/mnt/usb_share/a/b/one.ctb", contents=b"1")
        self.fs.create_dir("/mnt/usb_share/c")
        response = self._move("a", folder="c", name="d")
        expect(response.get_json()).to_equal({"path": "c/d"})
        expect(self._stored("c/d/b/one.ctb")).to_equal(b"1")

    def test_a_move_never_replaces_anything(self) -> None:
        self.fs.create_file("/mnt/usb_share/taken.ctb", contents=b"other")
        self.fs.create_dir("/mnt/usb_share/a/foobar.ctb")
        self._refused("name_taken", "foobar.ctb", name="taken.ctb")
        self._refused("name_taken", "foobar.ctb", folder="a")
        self._refused("name_taken", "foobar.ctb", name="foobar.ctb")
        expect(self._stored("taken.ctb")).to_equal(b"other")
        expect(self._stored("foobar.ctb")).to_equal(self.ctb_file_contents)

    def _as_on_fat(self) -> Any:
        """Names that differ by their case alone are one entry, and giving it
        the other is said to be done without being so."""
        self.fs.is_case_sensitive = False
        rename: Callable[..., None] = os.rename

        def as_linux_does(old: Any, new: Any) -> None:
            if os.path.lexists(new) and os.path.samefile(old, new):
                return
            rename(old, new)

        return patch("os.rename", side_effect=as_linux_does)

    def test_the_case_of_a_name_alone_can_be_changed(self) -> None:
        self.fs.create_dir("/mnt/usb_share/Busts")
        with self._as_on_fat():
            expect(self._move("foobar.ctb", name="FooBar.ctb").status_code).to_equal(
                200
            )
            expect(self._move("Busts", name="busts").status_code).to_equal(200)
        names = os.listdir("/mnt/usb_share")
        expect("FooBar.ctb" in names and "busts" in names).to_equal(True)
        expect("foobar.ctb" in names or "Busts" in names).to_equal(False)

    def test_names_told_apart_by_their_case_are_two_names(self) -> None:
        self.fs.create_file("/mnt/usb_share/FOOBAR.ctb", contents=b"other")
        self._refused("name_taken", "foobar.ctb", name="FOOBAR.ctb")
        with open("/mnt/usb_share/FOOBAR.ctb", "rb") as kept:
            expect(kept.read()).to_equal(b"other")

    def test_a_change_of_case_that_fails_leaves_the_name(self) -> None:
        self.fs.is_case_sensitive = False
        with patch(
            "os.rename", side_effect=[None, OSError("away"), None]
        ) as asked, self.assertLogs("mariner.server.api", level="WARNING"):
            self._refused("not_moved", "foobar.ctb", name="FooBar.ctb")
        (old, between), (again, _), (back, name) = (
            call.args for call in asked.mock_calls
        )
        expect((again, back, name)).to_equal((between, between, old))
        # Kept should the power go meanwhile.
        expect(is_scratch_file(between.name)).to_equal(False)

    def test_two_names_of_one_file_are_two_names(self) -> None:
        os.link("/mnt/usb_share/foobar.ctb", "/mnt/usb_share/twin.ctb")
        self._refused("name_taken", "foobar.ctb", name="twin.ctb")

    def test_a_folder_that_cannot_be_read_stays(self) -> None:
        self.fs.create_dir("/mnt/usb_share/a")
        with patch(
            "mariner.server.files.os.scandir", side_effect=OSError(5, "damaged")
        ), self.assertLogs("mariner.server.api", level="WARNING"):
            self._refused("not_moved", "a", name="b")
        expect(os.path.isdir("/mnt/usb_share/a")).to_equal(True)

    def test_a_move_keeps_to_the_files_directory(self) -> None:
        self.fs.create_dir("/srv/elsewhere")
        for path, to in (
            ("", {"name": "a.ctb"}),
            (".", {"name": "a"}),
            ("../etc", {"name": "a"}),
            ("foobar.ctb", {"folder": "../../srv/elsewhere"}),
            ("foobar.ctb", {"folder": "/srv/elsewhere"}),
        ):
            expect(self._move(path, **to).status_code).to_equal(400)
        for name in ("../a.ctb", "a/b.ctb", "", "..", "a:b.ctb", "it's.ctb"):
            self._refused("name_not_allowed", "foobar.ctb", name=name)
        self._refused(
            "name_not_allowed", "foobar.ctb", name=".upload-0123456789abcdef.part"
        )
        expect(self._stored("foobar.ctb")).to_equal(self.ctb_file_contents)

    def test_a_move_keeps_the_end_of_the_name_of_a_file_alone(self) -> None:
        self._refused("kind_changed", "foobar.ctb", name="foobar.txt")
        self._refused("kind_changed", "foobar.ctb", name="foobar")
        self.fs.create_dir("/mnt/usb_share/v1.0")
        expect(self._move("v1.0", name="v2.1").status_code).to_equal(200)

    def test_a_move_of_what_is_gone_or_to_a_folder_that_is(self) -> None:
        self._refused("file_gone", "gone.ctb", 404, name="other.ctb")
        self._refused("folder_gone", "foobar.ctb", 404, folder="gone")
        self._refused("folder_gone", "foobar.ctb", 404, folder="foobar.ctb")

    def test_a_folder_does_not_go_into_itself(self) -> None:
        self.fs.create_dir("/mnt/usb_share/a/b")
        self._refused("folder_into_itself", "a", folder="a")
        self._refused("folder_into_itself", "a", folder="a/b")
        expect(os.path.isdir("/mnt/usb_share/a/b")).to_equal(True)

    def test_a_folder_does_not_go_deeper_than_one_can_be_made(self) -> None:
        self.fs.create_dir("/mnt/usb_share/" + "/".join(["d"] * 14))
        self.fs.create_dir("/mnt/usb_share/two/more")
        self.fs.create_dir("/mnt/usb_share/three/more/still")
        self._refused("folder_too_deep", "three", folder="/".join(["d"] * 14))
        response = self._move("two", folder="/".join(["d"] * 14))
        expect(response.status_code).to_equal(200)

    def test_a_folder_a_file_is_being_sent_into_stays(self) -> None:
        self.fs.create_file("/mnt/usb_share/a/.upload-0123456789abcdef.part")
        self._refused("transfer_in_progress", "a", name="b")
        expect(os.path.isdir("/mnt/usb_share/a")).to_equal(True)

    def test_a_link_stays_where_it_is(self) -> None:
        self.fs.create_symlink("/mnt/usb_share/link.ctb", "/mnt/usb_share/foobar.ctb")
        with self.assertLogs("mariner.server.api", level="WARNING") as logs:
            self._refused("not_moved", "link.ctb", name="other.ctb")
        expect([record.getMessage() for record in logs.records]).to_equal(
            ["Could not move 'link.ctb': a link stays where it is"]
        )
        expect(os.path.islink("/mnt/usb_share/link.ctb")).to_equal(True)

    def test_what_is_being_printed_keeps_its_name_and_place(self) -> None:
        self.fs.create_file("/mnt/usb_share/a/one.ctb", contents=b"1")
        self._printer_is_printing("a/one.ctb")
        self._refused("file_in_use", "a/one.ctb", 409, name="two.ctb")
        self._refused("file_in_use", "a", 409, name="b")
        # Another one can be moved meanwhile.
        expect(self._move("foobar.ctb", folder="a").status_code).to_equal(200)

    def test_a_move_is_refused_by_a_silent_printer_unless_it_is_off(self) -> None:
        self._printer_is_silent()
        self._refused("printer_not_answering", "foobar.ctb", 409, name="b.ctb")
        response = self._move(
            "foobar.ctb", name="b.ctb", ignore_unreachable_printer="1"
        )
        expect(response.status_code).to_equal(200)

    def test_a_drive_that_refuses_a_move_changes_nothing(self) -> None:
        with patch(
            "os.rename", side_effect=OSError(30, "Read-only file system")
        ), self.assertLogs("mariner.server.api", level="WARNING"):
            self._refused("not_moved", "foobar.ctb", name="b.ctb")
        expect(self._stored("foobar.ctb")).to_equal(self.ctb_file_contents)

    def test_the_prints_of_a_file_follow_it(self) -> None:
        self.fs.create_dir("/mnt/usb_share/a")
        self._record("foobar.ctb", 400)
        self._move("foobar.ctb", folder="a", name="new.ctb")
        self._move("a", name="b")
        [file] = self.client.get("/api/printed_files").get_json()["files"]
        expect(file["path"]).to_equal("b/new.ctb")
        [entry] = self.client.get("/api/history").get_json()["prints"]
        expect((entry["filename"], entry["file_gone"])).to_equal(("b/new.ctb", False))
        # Kept so, too, and read again.
        forget_recorder()
        [entry] = self.client.get("/api/history").get_json()["prints"]
        expect(entry["filename"]).to_equal("b/new.ctb")
        expect(none_throws(recorder()).store.printed("foobar.ctb")).to_equal(None)

    def test_the_folders_a_file_can_go_to(self) -> None:
        expect(self.client.get("/api/folders").get_json()).to_equal({"folders": []})
        for name in ("b", "a/deep", ".sdcp_uploads/x"):
            self.fs.create_dir(f"/mnt/usb_share/{name}")
        self.fs.create_symlink("/mnt/usb_share/link", "/mnt/usb_share/a")
        folders = self.client.get("/api/folders").get_json()["folders"]
        expect(folders).to_equal(["a", "a/deep", "b"])
        with patch("mariner.server.files.MOST_FOLDERS", 2):
            folders = self.client.get("/api/folders").get_json()["folders"]
        expect(len(folders)).to_equal(2)

    def test_the_list_says_how_much_room_is_left(self) -> None:
        self.fs.set_disk_usage(1_000_000, "/mnt/usb_share")
        free = self.client.get("/api/list_files").get_json()["free_bytes"]
        expect(0 < free < 1_000_000).to_equal(True)

    def test_create_directory_duplicate(self) -> None:
        self.fs.create_dir("/mnt/usb_share/exists/")
        response = self.client.post("/api/create_directory?path=.&name=exists")
        expect(response.status_code).to_equal(400)

    def test_create_directory_invalid_parent_path(self) -> None:
        response = self.client.post("/api/create_directory?path=../etc&name=bad")
        expect(response.status_code).to_equal(400)

    def test_create_directory_missing_name(self) -> None:
        response = self.client.post("/api/create_directory?path=.")
        expect(response.status_code).to_equal(400)

    def test_get_index(self) -> None:
        with patch(
            "mariner.server.render_template", return_value=""
        ) as render_template_mock:
            response = self.client.get("/")
            render_template_mock.assert_called_with(
                "index.html",
                supported_extensions=ANY,
            )
        expect(response.status_code).to_equal(200)

    def test_the_page_not_built_is_answered_plainly_and_said_once(self) -> None:
        refusals.said.clear()
        self.addCleanup(refusals.said.clear)
        with patch(
            "mariner.server.render_template", side_effect=TemplateNotFound("index.html")
        ), self.assertLogs("mariner.server", level="WARNING") as logged:
            responses = [self.client.get("/"), self.client.get("/files")]
            responses.append(self.client.get("/"))
        for response in responses:
            expect(response.status_code).to_equal(503)
            expect(response.mimetype).to_equal("text/plain")
            body = response.get_data(as_text=True)
            expect("not been built" in body).to_equal(True)
            expect("npm run build" in body).to_equal(True)
            expect("Traceback" in body or "index.html" in body).to_equal(False)
            # Not kept by a browser or a relay: built, the page is there
            # at the next request.
            expect(response.headers.get("Cache-Control")).to_equal("no-store")
        # One line, with no stack trace, however many ask.
        expect(len(logged.records)).to_equal(1)
        expect(logged.records[0].exc_info).to_equal(None)
        # It names the folder Meepearl really looks in, which depends on
        # how it was installed; visitors are not told it.
        from mariner.server.app import frontend_dist_directory

        expect(frontend_dist_directory in logged.records[0].getMessage()).to_equal(True)
        expect(frontend_dist_directory in responses[0].get_data(as_text=True)).to_equal(
            False
        )

    def test_get_spa_client_route_serves_index(self) -> None:
        with patch(
            "mariner.server.render_template", return_value=""
        ) as render_template_mock:
            response = self.client.get("/files")
            render_template_mock.assert_called_with(
                "index.html",
                supported_extensions=ANY,
            )
        expect(response.status_code).to_equal(200)

    def _record(self, filename: str, layers: int, total: int = 400) -> int:
        """A print of *filename* that took an hour; returns its end time."""
        store = none_throws(recorder()).store
        with freeze_time("2026-01-01 12:00:00") as clock:
            store.start_task(filename, total)
            store.update_progress(filename, layers, total)
            clock.tick(3600)
            store.finish_task(TaskStatus.STOPPED)
            return int(time.time())

    def _last_print(self) -> Any:
        response = self.client.get("/api/last_print")
        expect(response.status_code).to_equal(200)
        return response.get_json()["last_print"]

    def test_without_history_there_is_no_last_print(self) -> None:
        expect(self._last_print()).to_equal(None)

    def test_a_completed_print(self) -> None:
        ended = self._record("foobar.ctb", 400)
        expect(self._last_print()).to_equal(
            {
                "filename": "foobar.ctb",
                "resin_name": None,
                "outcome": "completed",
                "begin_time": ended - 3600,
                "end_time": ended,
                "duration_secs": 3600,
                "layers_printed": 400,
                "layer_count": 400,
                "resin_volume_ml": 7.77,
                "resin_weight_g": 8.54,
                "resin_cost": None,
                "resin_currency": None,
                "temperature": None,
                "file_gone": False,
                "timelapse": None,
            }
        )

    def test_a_stopped_print_used_the_share_of_resin_it_reached(self) -> None:
        self._record("foobar.ctb", 100)
        last = self._last_print()
        expect(last["outcome"]).to_equal("stopped")
        expect((last["resin_volume_ml"], last["resin_weight_g"])).to_equal((1.94, 2.14))

    def test_the_cost_comes_from_the_configured_price(self) -> None:
        self._record("foobar.ctb", 400)
        with patch("mariner.config.get_resin_price_per_litre", return_value=60.0):
            expect(self._last_print()["resin_cost"]).to_equal(0.47)

    def test_only_the_newest_print_is_given_and_once_it_has_ended(self) -> None:
        self._record("old.ctb", 400)
        self._record("foobar.ctb", 400)
        expect(self._last_print()["filename"]).to_equal("foobar.ctb")
        # Another one is not known to be over yet: the one before it is no
        # longer the last.
        none_throws(recorder()).store.start_task("running.ctb", 10)
        expect(self._last_print()).to_equal(None)

    def test_a_print_whose_end_was_not_seen_gives_no_figures(self) -> None:
        store = none_throws(recorder()).store
        store.start_task("foobar.ctb", 400)
        store.update_progress("foobar.ctb", 12, 400)
        store.finish_task(TaskStatus.OTHER)
        with patch("mariner.config.get_resin_price_per_litre", return_value=60.0):
            last = self._last_print()
        expect(last["outcome"]).to_equal("unknown")
        names = ("duration_secs", "resin_volume_ml", "resin_weight_g", "resin_cost")
        expect([last[name] for name in names]).to_equal([None] * 4)

    def test_a_print_of_unknown_layers_is_not_called_stopped(self) -> None:
        # A file Meepearl cannot read: it could not see the last layer.
        self._record("removed.ctb", 0, total=0)
        expect(self._last_print()["outcome"]).to_equal("unknown")

    def test_starting_a_print_closes_the_one_before(self) -> None:
        store = none_throws(recorder()).store
        store.start_task("foobar.ctb", 400)
        self.printer_mock.get_print_status.return_value = PrintStatus(
            state=PrinterState.IDLE, counters_seen=True
        )
        response = self.client.post(
            "/api/printer/command/start_print?filename=foobar.ctb"
        )
        expect(response.status_code).to_equal(200)
        expect(store.open_task_id()).to_equal(None)

    def test_a_file_that_is_gone_gives_no_resin_and_no_error(self) -> None:
        self._record("removed.ctb", 400)
        last = self._last_print()
        expect(last["filename"]).to_equal("removed.ctb")
        expect(
            (last["resin_volume_ml"], last["resin_weight_g"], last["resin_cost"])
        ).to_equal((None, None, None))

    def test_the_last_print_keeps_its_resin_once_its_file_is_gone(self) -> None:
        with freeze_time("2026-01-01 12:00:00") as clock:
            self._print_for(clock, range(391, 401))
            none_throws(recorder()).store.finish_task(TaskStatus.COMPLETED)
        os.unlink("/mnt/usb_share/foobar.ctb")
        last = self._last_print()
        expect((last["resin_volume_ml"], last["resin_weight_g"])).to_equal((7.77, 8.54))

    def _history(self) -> Any:
        response = self.client.get("/api/history")
        expect(response.status_code).to_equal(200)
        return response.get_json()

    def _kept(
        self, filename: str, layers: int, resin: Optional[Tuple[float, float]]
    ) -> None:
        """A print of 400 layers that took an hour, with the resin of its file."""
        store = none_throws(recorder()).store
        with freeze_time("2026-01-01 12:00:00") as clock:
            store.start_task(filename, 400)
            store.update_progress(filename, layers, 400, resin=resin)
            clock.tick(3600)
            store.finish_task(TaskStatus.STOPPED)

    def _printed(self) -> Any:
        response = self.client.get("/api/printed_files")
        expect(response.status_code).to_equal(200)
        return response.get_json()["files"]

    def _received(self) -> Any:
        response = self.client.get("/api/received_file")
        expect(response.status_code).to_equal(200)
        return response.get_json()["file"]

    def _comes(self, name: str, when: int, contents: Optional[bytes] = None) -> None:
        path = f"/mnt/usb_share/{name}"
        self.fs.create_file(path, contents=contents or self.ctb_file_contents)
        os.utime(path, (when, when))

    def test_the_file_received_last_is_offered_until_it_is_printed(self) -> None:
        os.unlink("/mnt/usb_share/foobar.ctb")
        os.unlink("/mnt/usb_share/._foobar.ctb")
        expect(self._received()).to_equal(None)
        now = 1767272400
        with freeze_time("2026-01-01 13:00:00") as clock:
            self._comes("one.ctb", now - 7200)
            self._comes("two.ctb", now - 3600)
            expect(self._received()).to_equal(
                {
                    "filename": "two.ctb",
                    "path": "two.ctb",
                    "last_modified": now - 3600,
                    "print_time_secs": 5621,
                    "can_be_printed": True,
                }
            )
            store = none_throws(recorder()).store
            store.start_task("two.ctb", 400)
            clock.tick(60)
            # Over, and not closed yet.
            expect(self._received()["path"]).to_equal("one.ctb")
            store.finish_task(TaskStatus.STOPPED)
            # The one before is still to be printed.
            expect(self._received()["path"]).to_equal("one.ctb")
            # Sliced again and sent under the same name.
            os.utime("/mnt/usb_share/two.ctb", (now + 120, now + 120))
            expect(self._received()["path"]).to_equal("two.ctb")

    def test_what_came_long_ago_is_offered_no_more(self) -> None:
        os.unlink("/mnt/usb_share/foobar.ctb")
        ended = self._record("other.ctb", 400)
        with freeze_time("2026-01-08 12:00:00"):
            # While the last print was under way, a week ago.
            self._comes("during.ctb", ended - 60)
            expect(self._received()["path"]).to_equal("during.ctb")
            os.utime("/mnt/usb_share/during.ctb", (ended - 3700, ended - 3700))
            expect(self._received()).to_equal(None)

    def test_nothing_is_offered_where_no_history_is_kept(self) -> None:
        expect(self._received()["path"]).to_equal("foobar.ctb")
        with patch("mariner.server.api.recorder", return_value=None):
            expect(self._received()).to_equal(None)

    def test_nothing_is_offered_of_a_folder_that_is_gone(self) -> None:
        shutil.rmtree("/mnt/usb_share")
        expect(self._received()).to_equal(None)

    def test_only_what_can_be_printed_is_offered(self) -> None:
        os.unlink("/mnt/usb_share/foobar.ctb")
        now = 1767272400
        with freeze_time("2026-01-01 13:00:00"):
            self._comes("notes.txt", now - 1, b"text")
            self._comes("spoilt.ctb", now - 2, b"not a print")
            self._comes("sub/deeper.ctb", now - 3)
            # Written by macOS beside a model.
            os.utime("/mnt/usb_share/._foobar.ctb", (now - 4, now - 4))
            self.fs.create_dir("/mnt/usb_share/folder.ctb")
            self.fs.create_file("/mnt/outside.ctb", contents=self.ctb_file_contents)
            self.fs.create_symlink("/mnt/usb_share/link.ctb", "/mnt/outside.ctb")
            expect(self._received()).to_equal(None)
            self._comes("good.ctb", now - 5)
            expect(self._received()["path"]).to_equal("good.ctb")
            for number in range(5):
                self._comes(f"spoilt{number}.ctb", now, b"not a print")
            # Not every file is opened to find one.
            expect(self._received()).to_equal(None)

    def test_the_files_printed_before_are_listed_while_they_are_there(self) -> None:
        expect(self._printed()).to_equal([])
        self.fs.create_file("/mnt/usb_share/sub/other.ctb", contents=b"not read")
        self._kept("foobar.ctb", 400, None)
        self._kept("sub/other.ctb", 100, None)
        self._kept("gone.ctb", 400, None)
        self.fs.create_file("/mnt/outside.ctb", contents=b"not ours")
        self._kept("../outside.ctb", 400, None)
        with patch("mariner.server.api.read_cached_sliced_model_file") as read:
            files = self._printed()
        read.assert_not_called()
        self.printer_mock.get_print_status.assert_not_called()
        expect([file["path"] for file in files]).to_equal(
            ["foobar.ctb", "sub/other.ctb"]
        )
        expect(files[1]["filename"]).to_equal("other.ctb")
        with patch("os.stat", wraps=os.stat) as looked:
            answer = self.client.get("/api/printed_files?limit=1").get_json()
        expect([file["path"] for file in answer["files"]]).to_equal(["foobar.ctb"])
        # No further once there are enough.
        expect("other.ctb" in str(looked.call_args_list)).to_equal(False)
        expect(files[1]["size_bytes"]).to_equal(8)
        expect(files[0]["prints"]).to_equal(
            {
                "completed": 1,
                "stopped": 0,
                "unknown": 0,
                "last_outcome": "completed",
                "last_resin": None,
                "last_end_time": 1767272400,
            }
        )
        # The history has them all, and says which are gone.
        expect(
            {
                ended["filename"]: ended["file_gone"]
                for ended in self._history()["prints"]
            }
        ).to_equal(
            {
                "foobar.ctb": False,
                "sub/other.ctb": False,
                "gone.ctb": True,
                "../outside.ctb": True,
            }
        )
        with patch("mariner.config.get_sdcp_history_enabled", return_value=False):
            expect(self._printed()).to_equal([])

    def test_a_file_says_how_its_prints_went(self) -> None:
        def prints(filename: str) -> Any:
            response = self.client.get(f"/api/file_details?filename={filename}")
            return response.get_json()["prints"]

        expect(prints("foobar.ctb")).to_equal(None)
        self._kept("foobar.ctb", 100, None)
        expect(prints("foobar.ctb")["stopped"]).to_equal(1)
        expect(prints("./foobar.ctb")).to_equal(prints("foobar.ctb"))

    def test_a_picture_for_a_list_is_not_made_during_a_print(self) -> None:
        url = "/api/file_preview?filename=foobar.ctb"
        # Said here for the type checker: the loop always gives it.
        known = (PrintStatus(state=PrinterState.PAUSED), 1.0)
        for doing in (
            PrinterState.STARTING_PRINT,
            PrinterState.PRINTING,
            PrinterState.PAUSED,
        ):
            known = (PrintStatus(state=doing), 1.0)
            with patch("mariner.server.api.last_known", return_value=known):
                answer = self.client.get(f"{url}&while_printing=0")
                expect(answer.status_code).to_equal(404)
        # At rest it is; then it is at hand.
        expect(self.client.get(f"{url}&while_printing=0").status_code).to_equal(200)
        with patch("mariner.server.api.last_known", return_value=known):
            expect(self.client.get(f"{url}&while_printing=0").status_code).to_equal(200)

    def test_the_picture_of_the_file_opened_is_made_even_then(self) -> None:
        known = (PrintStatus(state=PrinterState.PRINTING), 1.0)
        with patch("mariner.server.api.last_known", return_value=known):
            answer = self.client.get("/api/file_preview?filename=foobar.ctb")
        expect(answer.status_code).to_equal(200)

    def test_a_history_with_no_print_yet(self) -> None:
        expect(self._history()).to_equal(
            {
                "kept_at_most": 50,
                "prints": [],
                "totals": {
                    "completed": 0,
                    "stopped": 0,
                    "unknown": 0,
                    "duration_secs": None,
                    "resin_volume_ml": None,
                    "resin_weight_g": None,
                    "resin_cost": None,
                    "resin_currency": None,
                },
            }
        )

    def test_the_history_lists_the_prints_that_ended_newest_first(self) -> None:
        self._kept("first.ctb", 400, (10.0, 11.0))
        self._kept("second.ctb", 100, (20.0, 22.0))
        store = none_throws(recorder()).store
        store.start_task("lost.ctb", 400)
        store.update_progress("lost.ctb", 12, 400, resin=(30.0, 33.0))
        store.finish_task(TaskStatus.OTHER)
        store.start_task("running.ctb", 400)
        with patch(
            "mariner.config.get_resin_price_per_litre", return_value=60.0
        ), patch("mariner.config.get_resin_currency", return_value="EUR"):
            found = self._history()
        names = ("filename", "outcome", "duration_secs", "resin_volume_ml")
        expect([tuple(p[n] for n in names) for p in found["prints"]]).to_equal(
            [
                ("lost.ctb", "unknown", None, None),
                ("second.ctb", "stopped", 3600, 5.0),
                ("first.ctb", "completed", 3600, 10.0),
            ]
        )
        expect(found["prints"][2]["resin_cost"]).to_equal(0.6)
        expect(found["totals"]).to_equal(
            {
                "completed": 1,
                "stopped": 1,
                "unknown": 1,
                "duration_secs": 7200,
                "resin_volume_ml": 15.0,
                "resin_weight_g": 16.5,
                "resin_cost": 0.9,
                "resin_currency": "EUR",
            }
        )

    def test_nothing_is_an_amount_like_another(self) -> None:
        # A print over at once, of a resin that costs less than a cent.
        store = none_throws(recorder()).store
        with freeze_time("2026-01-01 12:00:00"):
            store.start_task("short.ctb", 1)
            store.update_progress("short.ctb", 1, 1, resin=(0.01, 0.0))
            store.finish_task(TaskStatus.COMPLETED)
        with patch("mariner.config.get_resin_price_per_litre", return_value=60.0):
            totals = self._history()["totals"]
        expect((totals["duration_secs"], totals["resin_cost"])).to_equal((0, 0.0))

    def test_the_history_reads_no_file_and_asks_the_printer_nothing(self) -> None:
        self._kept("foobar.ctb", 400, None)
        self.printer_mock.reset_mock()
        with patch("mariner.server.api.read_cached_sliced_model_file") as read:
            found = self._history()
        expect(read.called).to_equal(False)
        expect(self.printer_mock.mock_calls).to_equal([])
        # Recorded without it: not known, and not made up.
        expect(found["prints"][0]["resin_volume_ml"]).to_equal(None)
        expect(found["totals"]["resin_volume_ml"]).to_equal(None)

    def test_how_warm_it_was_is_given_where_it_was_noted(self) -> None:
        self._kept("before.ctb", 400, None)
        store = none_throws(recorder()).store
        store.start_task("foobar.ctb", 400)
        store.note_temperature(20.5, "°C")
        store.note_temperature(24.0, "°C")
        store.finish_task(TaskStatus.OTHER)
        noted = {"low": 20.5, "high": 24.0, "unit": "°C"}
        prints = self._history()["prints"]
        expect([ended["temperature"] for ended in prints]).to_equal([noted, None])
        expect(self._last_print()["temperature"]).to_equal(noted)

    def test_what_is_no_temperature_is_left_out(self) -> None:
        store = none_throws(recorder()).store
        for kept in (
            [1, 2],
            [1, "2", "°C"],
            [1, 2, "%"],
            [1, 1e400, "°C"],
            "abc",
            None,
        ):
            store.start_task("foobar.ctb", 400)
            none_throws(store.latest_task()).extra["Temperature"] = kept
            store.finish_task(TaskStatus.OTHER)
            expect(self._history()["prints"][0]["temperature"]).to_equal(None)

    def test_a_resin_that_is_no_amount_is_not_known(self) -> None:
        for resin in ([1], [1, "2"], [-1, 2], [True, 2], [1, 1e400], "ab", None):
            with self.subTest(resin=resin):
                entry = {
                    "task_id": "t",
                    "filename": "gone.ctb",
                    "begin_time": 1,
                    "end_time": 2,
                    "status": TaskStatus.COMPLETED,
                    "total_layer": 1,
                    "already_print_layer": 1,
                    "extra": {"Resin": resin},
                }
                self.history_path.parent.mkdir(parents=True, exist_ok=True)
                self.history_path.write_text(json.dumps([entry]))
                forget_recorder()
                expect(self._history()["prints"][0]["resin_volume_ml"]).to_equal(None)

    def test_the_history_says_how_many_prints_are_kept(self) -> None:
        with patch("mariner.config.get_sdcp_history_limit", return_value=2):
            for filename in ("one.ctb", "two.ctb", "three.ctb"):
                self._kept(filename, 400, None)
            found = self._history()
        expect(found["kept_at_most"]).to_equal(2)
        expect([ended["filename"] for ended in found["prints"]]).to_equal(
            ["three.ctb", "two.ctb"]
        )

    def test_a_history_that_is_not_kept_is_said_as_that(self) -> None:
        self._kept("foobar.ctb", 400, (10.0, 11.0))
        with patch("mariner.config.get_sdcp_history_enabled", return_value=False):
            found = self._history()
        expect((found["kept_at_most"], found["prints"])).to_equal((0, []))

    def test_a_pause_over_several_polls_is_one_print(self) -> None:
        with freeze_time("2026-01-01 12:00:00") as clock:
            self._print_for(clock, range(10, 14))
            for _ in range(4):
                clock.tick(5)
                self._poll(14, PrinterState.PAUSED)
            clock.tick(5)
            self._poll(14)
        store = none_throws(recorder()).store
        expect(len(store.task_ids())).to_equal(1)
        expect(none_throws(store.latest_task()).finished).to_equal(False)

    def test_the_page_and_an_sdcp_client_following_one_print_make_one_task(
        self,
    ) -> None:
        sdcp = none_throws(recorder())
        with freeze_time("2026-01-01 12:00:00") as clock:
            for layer in range(10, 16):
                self._poll(layer)
                clock.tick(3)
                # What SDCP's own status read says of the same print.
                sdcp.observe(
                    printing=True, filename="foobar.ctb", layer=layer, total=400
                )
                clock.tick(2)
        store = none_throws(recorder()).store
        expect(len(store.task_ids())).to_equal(1)
        expect(none_throws(store.latest_task()).already_print_layer).to_equal(15)

    def test_a_history_that_is_not_kept_gives_no_last_print(self) -> None:
        self._record("foobar.ctb", 400)
        with patch("mariner.config.get_sdcp_history_enabled", return_value=False):
            expect(self._last_print()).to_equal(None)

    def test_a_print_followed_only_through_the_page_is_the_last_print(self) -> None:
        # No SDCP service, no client: the page's own status reads record it.
        with patch("mariner.config.get_sdcp_enabled", return_value=False):
            with freeze_time("2026-01-01 12:00:00") as clock:
                begun = int(time.time())
                self._print_for(clock, range(10, 17))
                expect(self._last_print()).to_equal(None)
                clock.tick(10)
                self.printer_mock.get_print_status.return_value = PrintStatus(
                    state=PrinterState.IDLE, counters_seen=True
                )
                self.client.get("/api/print_status")
                # One idle read may be a blip of the line: not yet over.
                expect(self._last_print()).to_equal(None)
                clock.tick(10)
                self.client.get("/api/print_status")
                last = self._last_print()
        expect(last["filename"]).to_equal("foobar.ctb")
        expect(last["outcome"]).to_equal("stopped")
        expect(last["begin_time"]).to_equal(begun)
        expect(last["duration_secs"]).to_equal(70)
        expect((last["layers_printed"], last["layer_count"])).to_equal((16, 400))
        # 16 of 400 layers of a file of 7.77 ml.
        expect(last["resin_volume_ml"]).to_equal(0.31)

    def test_how_often_to_follow_is_a_number_within_bounds(self) -> None:
        getters = (
            ("printing_secs", config.get_follow_printing_secs, 5.0, 10),
            ("idle_secs", config.get_follow_idle_secs, 15.0, 60),
        )
        for name, getter, default, longest in getters:
            for given, used in (
                (3, 3.0),
                (4.5, 4.5),
                (longest, float(longest)),
                (2.9, default),
                (longest + 1, default),
                (float("nan"), default),
                ("5", default),
                (True, default),
            ):
                with self.subTest(name=name, given=given), patch(
                    "mariner.config._get_config",
                    return_value={"follow": {name: given}},
                ):
                    expect(getter()).to_equal(used)
                    said = f"[follow] {name}" in " ".join(config.ignored_settings())
                    expect(said).to_equal(given != used)

    def test_following_is_switched_off_by_false_alone(self) -> None:
        for section, enabled, said in (
            ({}, True, False),
            ({"enabled": False}, False, False),
            ({"enabled": "yes"}, False, True),
            ("text", True, False),
        ):
            with self.subTest(section=section), patch(
                "mariner.config._get_config", return_value={"follow": section}
            ):
                expect(config.get_follow_enabled()).to_equal(enabled)
                expect(
                    "[follow] enabled" in " ".join(config.ignored_settings())
                ).to_equal(said)

    def test_a_start_whose_answer_was_lost_leaves_the_print_recorded(self) -> None:
        # The state could not be read: a print may be going on, and the
        # printer have turned the new one down.
        store = none_throws(recorder()).store
        store.start_task("other.ctb", 400)
        self.printer_mock.get_print_status.return_value = PrintStatus(
            state=PrinterState.CLOSED
        )
        self.printer_mock.start_printing.side_effect = UnexpectedPrinterResponse("")
        self.client.post("/api/printer/command/start_print?filename=foobar.ctb")
        expect(store.open_task_id() is not None).to_equal(True)

    def test_a_bad_history_limit_does_not_break_the_page(self) -> None:
        for bad in ("abc", [1], float("inf"), 0, True):
            with self.subTest(bad=bad):
                forget_recorder()
                with patch(
                    "mariner.config._sdcp_config", return_value={"history_limit": bad}
                ):
                    expect(self._poll(10)["current_layer"]).to_equal(10)
                    expect(self.client.get("/api/last_print").status_code).to_equal(200)
                    expect(config.get_sdcp_history_limit()).to_equal(50)
                    expect(
                        "[sdcp] history_limit" in " ".join(config.ignored_settings())
                    ).to_equal(True)

    def test_an_entry_with_a_filename_that_is_no_string_gives_no_500(self) -> None:
        entry = {
            "task_id": "t",
            "filename": 7,
            "begin_time": 1,
            "end_time": 2,
            "status": 9,
            "total_layer": 1,
            "already_print_layer": 1,
        }
        self.fs.create_file(str(self.history_path), contents=json.dumps([entry]))
        expect(self._last_print()).to_equal(None)

    def test_an_unreadable_history_gives_no_last_print(self) -> None:
        taken = expect_warnings(self, "mariner.server.providers.sdcp.history")
        self.fs.create_file(str(self.history_path), contents="{not json")
        expect(self._last_print()).to_equal(None)
        expect(len(taken)).to_equal(1)
