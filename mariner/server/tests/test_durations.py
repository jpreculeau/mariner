import pathlib
import shutil
import tempfile
import time
from typing import Any, Dict, Optional
from unittest import TestCase
from unittest.mock import Mock, patch

from freezegun import freeze_time
from pyexpect import expect

from mariner.printer import ChiTuPrinter, PrinterState, PrintStatus
from mariner.server import printer_access, state
from mariner.server.api import reset_progress_tracking
from mariner.server.app import app
from mariner.server.durations import PastPrints
from mariner.server.fit import screen_of
from mariner.server.providers.sdcp.history import (
    HistoryStore,
    PrintRecorder,
    Screen,
    TaskStatus,
)
from mariner.server.utils import read_sliced_model_file

FIXTURES: pathlib.Path = pathlib.Path(__file__).parents[2] / "file_formats" / "tests"
# 400 layers, the first 5 exposed for longer.
SAID = 5621


class DurationsTest(TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = pathlib.Path(folder.name)
        self.files = root / "files"
        self.files.mkdir()
        shutil.copy(FIXTURES / "stairs.ctb", self.files / "a.ctb")
        self.sliced = read_sliced_model_file(self.files / "a.ctb")
        self.store = HistoryStore(root / "history.json", 50)
        self.recorder: Optional[PrintRecorder] = PrintRecorder(self.store)
        self.printer = Mock(spec=ChiTuPrinter)
        self.printer.__enter__ = Mock(return_value=self.printer)
        self.printer.__exit__ = Mock(return_value=None)
        self.printer.get_selected_file.return_value = "a.ctb"
        for forget in (
            state.forget,
            printer_access.forget_everything,
            reset_progress_tracking,
        ):
            forget()
            self.addCleanup(forget)
        for replaced in (
            patch("mariner.config.get_state_directory", return_value=str(root / "s")),
            patch("mariner.config.get_files_directory", return_value=self.files),
            patch("mariner.server.auth.let_in", return_value=True),
            patch(
                "mariner.server.printer_access.ChiTuPrinter", return_value=self.printer
            ),
            patch(
                "mariner.server.durations.recorder", side_effect=lambda: self.recorder
            ),
            patch("mariner.server.api.recorder", side_effect=lambda: self.recorder),
        ):
            self.enterContext(replaced)
        self.clock = self.enterContext(freeze_time("2026-01-01 12:00:00"))
        self.client = app.test_client()

    def _print(
        self,
        took: int,
        name: str = "a.ctb",
        said: int = SAID,
        status: int = TaskStatus.COMPLETED,
        first_seen: int = 1,
        paused: bool = False,
        last: int = 400,
        screen: Optional[Screen] = None,
    ) -> None:
        screen = screen or screen_of(self.sliced)
        self.store.start_task(name, 400)
        for layer in (first_seen, last):
            self.store.update_progress(
                name, layer, 400, screen, sliced_for_secs=said, paused=paused
            )
        self.clock.tick(took)
        self.store.finish_task(status)

    def _expected(self, name: str = "a.ctb") -> Optional[int]:
        return PastPrints().expected_secs(name, self.sliced)

    def test_nothing_is_said_without_prints_to_go_by(self) -> None:
        expect(self._expected()).to_equal(None)
        self.recorder = None
        expect(self._expected()).to_equal(None)

    def test_a_file_printed_before_takes_as_long_again(self) -> None:
        self._print(7000)
        expect(self._expected()).to_equal(7000)
        # Not if another file came under its name since.
        self._print(7000, name="b.ctb", said=SAID - 100)
        expect(self._expected("b.ctb")).to_equal(None)

    def test_another_file_goes_by_several_prints(self) -> None:
        self._print(2000, "b.ctb", said=1000)
        self._print(1200, "c.ctb", said=1000)
        expect(self._expected()).to_equal(None)
        self._print(1300, "d.ctb", said=1000)
        # The one in the middle, not the mean of them.
        expect(self._expected()).to_equal(round(1.3 * SAID))

    def test_only_the_last_prints_count(self) -> None:
        for _ in range(8):
            self._print(2000, "b.ctb", said=1000)
        for _ in range(10):
            self._print(1100, "b.ctb", said=1000)
        expect(self._expected()).to_equal(round(1.1 * SAID))

    def test_a_print_that_says_nothing_of_the_others_is_left_out(self) -> None:
        self._print(7000, status=TaskStatus.STOPPED, last=300)
        self._print(7000, status=TaskStatus.OTHER, last=300)
        self._print(7000, paused=True)
        # Seen from its 200th layer on: when it began is not known.
        self._print(7000, first_seen=200)
        self._print(7000, screen=((1, 2), (3.0, 4.0)))
        self._print(SAID * 3)
        self._print(SAID // 3)
        expect(self._expected()).to_equal(None)
        for _ in range(3):
            self._print(250, "b.ctb", said=200)
        expect(self._expected()).to_equal(None)

    def test_what_was_kept_in_another_form_is_left_out(self) -> None:
        self._print(7000)
        for kept in ("5621", None, True, 5621.0, [5621]):
            self.store._tasks[0].extra["SlicedForSecs"] = kept
            expect(self._expected()).to_equal(None)
        del self.store._tasks[0].extra["SlicedForSecs"]
        expect(self._expected()).to_equal(None)

    def test_a_printer_may_say_its_first_layer_late(self) -> None:
        def seen(layer: int) -> Any:
            self.store.update_progress("a.ctb", layer, 400, sliced_for_secs=SAID)
            return self.store._tasks[0].extra.get("SlicedForSecs")

        self.store.start_task("a.ctb", 400)
        expect([seen(0), seen(1), seen(9)]).to_equal([None, SAID, SAID])

    def test_a_clock_put_right_between_two_prints_spoils_neither(self) -> None:
        self._poll(1)
        self._poll(0, PrinterState.IDLE)
        self.store.finish_task(TaskStatus.COMPLETED)
        with patch(
            "mariner.server.providers.sdcp.history.time.time",
            return_value=time.time() + 3600,
        ):
            self.store.start_task("b.ctb", 400)
            self.store.update_progress("b.ctb", 1, 400, sliced_for_secs=SAID)
        for task in self.store._tasks:
            expect(task.extra["SlicedForSecs"]).to_equal(SAID)

    def test_a_clock_put_right_meanwhile_spoils_the_count(self) -> None:
        self._poll(1)
        ahead = time.time() + 3600
        with patch(
            "mariner.server.providers.sdcp.history.time.time", return_value=ahead
        ):
            self._poll(2)
        expect(self.store._tasks[0].extra["SlicedForSecs"]).to_equal(0)
        self._poll(3)
        expect(self.store._tasks[0].extra["SlicedForSecs"]).to_equal(0)

    # -- what the page is told -------------------------------------------------

    def _poll(self, layer: int, how: PrinterState = PrinterState.PRINTING) -> Any:
        self.printer.get_print_status.return_value = PrintStatus(
            state=how,
            current_byte=1,
            total_bytes=832745,
            layer=layer,
        )
        printer_access.forget_everything()
        return self.client.get("/api/print_status").get_json()

    def _asked(self) -> Dict[str, Any]:
        get = self.client.get
        [listed] = get("/api/list_files?path=.").get_json()["files"]
        return {
            "listed": listed.get("expected_secs"),
            "details": get("/api/file_details?filename=a.ctb")
            .get_json()
            .get("expected_secs"),
        }

    def test_the_page_is_told_only_where_it_is_known(self) -> None:
        expect(self._asked()).to_equal({"listed": None, "details": None})
        received = self.client.get("/api/received_file").get_json()["file"]
        expect("expected_secs" in received).to_equal(False)
        self._print(7000)
        expect(self._asked()).to_equal({"listed": 7000, "details": 7000})

    def test_a_received_file_goes_by_the_others(self) -> None:
        for name in ("b.ctb", "c.ctb", "d.ctb"):
            self._print(1200, name, said=1000)
        received = self.client.get("/api/received_file").get_json()["file"]
        expect(received["expected_secs"]).to_equal(round(1.2 * SAID))
        expect(received["print_time_secs"]).to_equal(SAID)

    def test_a_print_under_way_ends_as_the_others_did(self) -> None:
        self._print(7000)
        said = self._poll(2)
        expect(said["time_left_source"]).to_equal("history")
        expect((said["expected_secs"], said["print_time_secs"])).to_equal((7000, SAID))
        expect(said["time_left_secs"]).to_equal(round(7000 * 399 / 400))

    def test_the_first_layers_say_nothing_of_the_pace(self) -> None:
        # Seen at 40 s each, the 400 layers would take over four hours.
        for layer in range(1, 11):
            said = self._poll(layer)
            expect(said["time_left_source"]).to_equal("file")
            self.clock.tick(40 if layer <= 5 else 10)
        said = self._poll(11)
        expect(said["time_left_source"]).to_equal("observed")
        expect(said["time_left_secs"]).to_equal(3900)

    def test_what_a_print_keeps_of_it(self) -> None:
        self._poll(1)
        kept = self.store._tasks[0].extra
        expect(kept["SlicedForSecs"]).to_equal(SAID)
        expect("Paused" in kept).to_equal(False)
        self.clock.tick(10)
        self._poll(2, PrinterState.PAUSED)
        self._poll(3)
        expect(self.store._tasks[0].extra["Paused"]).to_equal(True)
