import json
import pathlib
from typing import Any, List
from unittest.mock import Mock, call, patch

from freezegun import freeze_time
from pyexpect import expect
from pyfakefs.fake_filesystem_unittest import TestCase
from pyre_extensions import none_throws

from mariner.config import _get_config
from mariner.exceptions import UnexpectedPrinterResponse
from mariner.printer import ChiTuPrinter, PrinterState, PrintStatus
from mariner.server import following, printer_access
from mariner.server.api import reset_progress_tracking
from mariner.server.app import app
from mariner.server.home_assistant import Event
from mariner.server.providers.sdcp import identity
from mariner.server.providers.sdcp.bridge import PrinterBridge
from mariner.server.providers.sdcp.history import (
    TaskRecord,
    TaskStatus,
    forget_recorder,
    recorder,
)
from mariner.server.providers.uvtools import UVToolsProvider
from mariner.server.utils import read_sliced_model_file
from mariner.tests.logs import expect_warnings

STAIRS: pathlib.Path = (
    pathlib.Path(__file__).parents[2] / "file_formats" / "tests" / "stairs.ctb"
)


class FollowerTest(TestCase):
    """The follower alone: no page open, no slicer connected."""

    def setUp(self) -> None:
        contents = STAIRS.read_bytes()
        _get_config.cache_clear()
        self.addCleanup(_get_config.cache_clear)
        self.setUpPyfakefs(additional_skip_names=["importlib.metadata"])
        self.fs.create_file("/mnt/usb_share/foobar.ctb", contents=contents)
        self.printer_mock = Mock(spec=ChiTuPrinter)
        self.printer_mock.__enter__ = Mock(return_value=self.printer_mock)
        self.printer_mock.__exit__ = Mock(return_value=None)
        for replaced in (
            patch(
                "mariner.server.printer_access.ChiTuPrinter",
                return_value=self.printer_mock,
            ),
            *(
                patch(
                    f"mariner.server.{module}.read_cached_sliced_model_file",
                    side_effect=read_sliced_model_file,
                )
                for module in ("api", "providers.sdcp.bridge", "providers.uvtools")
            ),
            patch(
                "mariner.server.providers.sdcp.history.default_path",
                return_value=pathlib.Path("/srv/h.json"),
            ),
            patch("mariner.server.auth.let_in", return_value=True),
            patch.dict(app.config, WTF_CSRF_ENABLED=False),
        ):
            self.enterContext(replaced)
        for forget in (
            printer_access.forget_everything,
            reset_progress_tracking,
            forget_recorder,
            identity._machine_seed.cache_clear,
        ):
            forget()
            self.addCleanup(forget)
        self.follower = following.Follower()
        self.clock = self.enterContext(freeze_time("2026-01-01 12:00:00"))
        self._idle()

    def _printing(self, layer: int) -> None:
        # foobar.ctb: 400 layers of 0.05 mm.
        self.printer_mock.get_selected_file.return_value = "foobar.ctb"
        self.printer_mock.get_print_status.return_value = PrintStatus(
            state=PrinterState.PRINTING,
            current_byte=832745,
            total_bytes=832745,
            z_pos_mm=round(layer * 0.05, 2),
            counters_seen=True,
        )

    def _idle(self) -> None:
        self.printer_mock.get_print_status.return_value = PrintStatus(
            state=PrinterState.IDLE, counters_seen=True
        )

    def _silent(self) -> None:
        self.printer_mock.get_print_status.return_value = PrintStatus(
            state=PrinterState.CLOSED, silent=True
        )

    def _pass(self, seconds: int) -> None:
        """Time goes by as the follower's thread lives it."""
        for _ in range(seconds // 5):
            self.clock.tick(5)
            self.follower.look_if_due()

    def _reads(self) -> int:
        return int(self.printer_mock.get_print_status.call_count)

    def _task(self) -> TaskRecord:
        return none_throws(none_throws(recorder()).store.latest_task())

    def _print_layers(self, first: int, last: int) -> None:
        """Ten seconds a layer."""
        for layer in range(first, last + 1):
            self._printing(layer)
            self._pass(10)

    # ---- how a print ends ----

    def test_a_print_nobody_watches_is_recorded_to_its_end(self) -> None:
        self._print_layers(1, 400)
        self._idle()
        self._pass(30)
        task = self._task()
        expect((task.finished, task.status)).to_equal((True, TaskStatus.COMPLETED))
        expect((task.filename, task.already_print_layer)).to_equal(("foobar.ctb", 400))
        # Seen five seconds after it began, and at rest five after it ended.
        expect(task.end_time - task.begin_time).to_equal(4000)
        # Five layers of a minute, the others of eight seconds.
        worn, since = none_throws(recorder()).store.worn()
        expect((worn.layers, worn.exposed_secs)).to_equal((400, 5 * 60 + 395 * 8))
        expect((worn.unexposed_layers, since)).to_equal((0, task.begin_time))

    def test_the_end_is_settled_without_waiting_as_for_a_printer_at_rest(self) -> None:
        self._print_layers(1, 3)
        self._idle()
        self._pass(15)
        expect(self._task().finished).to_equal(True)

    def test_the_end_is_told_at_the_slowest_pace_allowed(self) -> None:
        self.enterContext(
            patch("mariner.config.get_follow_printing_secs", return_value=10.0)
        )
        for phase in range(5):
            with self.subTest(phase=phase):
                # Four seconds a layer; a look, and the second it takes,
                # every eleven.
                for second in range(130):
                    if second < 84:
                        self._printing(380 + second // 4)
                    else:
                        self._idle()
                    self.clock.tick(1)
                    if second % 11 == 2 * phase:
                        self.follower.look_if_due()
                task = self._task()
                expect((task.finished, task.status)).to_equal(
                    (True, TaskStatus.COMPLETED)
                )

    def test_a_print_stopped_then_started_again_on_the_printer_is_two(self) -> None:
        self._print_layers(1, 8)
        self._idle()
        self._pass(5)
        self._print_layers(1, 3)
        store = none_throws(recorder()).store
        expect(len(store.task_ids())).to_equal(2)
        # Newest first.
        expect(store._tasks[1].status).to_equal(TaskStatus.STOPPED)

    def test_an_answer_cut_short_then_silence_is_no_end(self) -> None:
        self._print_layers(1, 50)
        self.printer_mock.get_print_status.return_value = PrintStatus(
            state=PrinterState.IDLE, counters_seen=False
        )
        self._pass(5)
        self._silent()
        self._pass(60)
        self._print_layers(51, 52)
        store = none_throws(recorder()).store
        expect((len(store.task_ids()), self._task().finished)).to_equal((1, False))

    def test_the_screen_is_learnt_from_the_prints_that_completed(self) -> None:
        store = none_throws(recorder()).store
        self._print_layers(1, 400)
        expect(store.screens_printed_on()).to_equal([])
        self._idle()
        self._pass(30)
        learnt = [((1440, 2560), (68.04, 120.96))]
        expect(store.screens_printed_on()).to_equal(learnt)
        # Kept: Meepearl starts again, and the file may be gone by then.
        forget_recorder()
        expect(none_throws(recorder()).store.screens_printed_on()).to_equal(learnt)

    def test_nothing_is_learnt_from_a_print_that_was_stopped(self) -> None:
        self._print_layers(1, 5)
        self._idle()
        self._pass(30)
        expect(none_throws(recorder()).store.screens_printed_on()).to_equal([])

    def test_a_print_stopped_early_nobody_watches_is_a_stop(self) -> None:
        self._print_layers(1, 50)
        self._idle()
        self._pass(30)
        task = self._task()
        expect((task.finished, task.status)).to_equal((True, TaskStatus.STOPPED))
        expect(task.already_print_layer).to_equal(50)
        expect(task.end_time - task.begin_time).to_equal(500)

    def _stop_from(self, where: str) -> None:
        if where == "page":
            answer = app.test_client().post("/api/printer/command/cancel_print")
            expect(answer.status_code).to_equal(200)
        elif where == "sdcp":
            expect(PrinterBridge().stop_print()).to_equal(0)
        else:
            with app.test_request_context():
                UVToolsProvider()._stop_print()

    def test_a_print_cancelled_from_here_is_a_stop_to_its_last_layer(self) -> None:
        for where in ("page", "sdcp", "uvtools"):
            with self.subTest(where=where):
                self._print_layers(390, 400)
                self._stop_from(where)
                # The plate goes up before the printer says it is at rest.
                self._pass(10)
                self._idle()
                self._pass(30)
                task = self._task()
                expect((task.finished, task.status)).to_equal(
                    (True, TaskStatus.STOPPED)
                )

    def test_a_cancel_the_printer_did_not_take_changes_nothing(self) -> None:
        self._print_layers(398, 399)
        self.printer_mock.stop_printing.side_effect = UnexpectedPrinterResponse("")
        with self.assertRaises(UnexpectedPrinterResponse):
            printer_access.stop_print()
        self._print_layers(400, 400)
        self._idle()
        self._pass(30)
        expect(self._task().status).to_equal(TaskStatus.COMPLETED)

    def test_a_cancel_the_print_went_on_after_is_forgotten(self) -> None:
        self._print_layers(380, 381)
        printer_access.stop_print()
        self._print_layers(382, 400)
        self._idle()
        self._pass(30)
        expect(self._task().status).to_equal(TaskStatus.COMPLETED)

    def test_a_cancel_sent_once_the_print_is_over_changes_nothing(self) -> None:
        self._print_layers(398, 400)
        self._idle()
        self._pass(5)
        printer_access.stop_print()
        self._pass(30)
        expect(self._task().status).to_equal(TaskStatus.COMPLETED)

    # ---- what Home Assistant is told ----

    def _told(self) -> Mock:
        return self.enterContext(patch("mariner.server.home_assistant.tell"))

    def test_the_start_and_the_end_are_told_once_each(self) -> None:
        told = self._told()
        self._print_layers(1, 400)
        self._idle()
        self._pass(120)
        expect(told.call_args_list).to_equal(
            [
                call(Event.PRINT_STARTED, "foobar.ctb"),
                call(Event.PRINT_FINISHED, "foobar.ctb", expected=False),
            ]
        )

    def test_a_stop_is_told_with_whether_it_was_asked_for_here(self) -> None:
        for asked in (False, True):
            told = self._told()
            self._print_layers(1, 50)
            if asked:
                self._stop_from("page")
            self._idle()
            self._pass(30)
            expect(told.call_args).to_equal(
                call(Event.PRINT_STOPPED, "foobar.ctb", expected=asked)
            )

    def test_an_end_nobody_saw_is_told_as_such(self) -> None:
        told = self._told()
        self._print_layers(1, 50)
        self._silent()
        self._pass(36000)
        self._idle()
        self._pass(120)
        expect(told.call_args.args[0]).to_equal(Event.PRINT_ENDED)

    def test_a_silence_in_the_middle_of_a_print_is_told_once(self) -> None:
        self._print_layers(1, 50)
        told = self._told()
        self._silent()
        self._pass(100)
        expect(told.call_args_list).to_equal([])
        self._pass(3600)
        silent = call(Event.PRINTER_SILENT, "foobar.ctb")
        expect(told.call_args_list).to_equal([silent])
        # An answer that says nothing of the print does not have it told again.
        self.printer_mock.get_print_status.return_value = PrintStatus(
            state=PrinterState.IDLE
        )
        self._pass(5)
        self._silent()
        self._pass(600)
        expect(told.call_args_list).to_equal([silent])
        # Seen going on, then silent again: told again.
        self._print_layers(60, 61)
        self._silent()
        self._pass(300)
        expect(told.call_args_list).to_equal([silent, silent])

    def test_not_having_looked_is_not_a_silence_of_the_printer(self) -> None:
        self._print_layers(1, 50)
        told = self._told()
        with patch("mariner.server.following.PrintRecorder.unseen_for") as unseen:
            unseen.return_value = 600.0
            self._pass(30)
        expect(told.call_args_list).to_equal([])

    def test_a_silence_once_the_print_is_over_is_not_told(self) -> None:
        told = self._told()
        self._silent()
        self._pass(600)
        self._print_layers(398, 400)
        self._idle()
        self._pass(5)
        self._silent()
        self._pass(600)
        expect(Event.PRINTER_SILENT in [c.args[0] for c in told.mock_calls]).to_equal(
            False
        )

    def test_a_printer_switched_off_at_rest_is_no_silence(self) -> None:
        # Whether it said so with its counters at zero, or in fewer words.
        cut_short = PrintStatus(state=PrinterState.IDLE)
        for rest, secs in ((None, 5), (cut_short, 60)):
            self._print_layers(1, 50)
            told = self._told()
            self._idle()
            if rest is not None:
                self.printer_mock.get_print_status.return_value = rest
            self._pass(secs)
            self._silent()
            self._pass(600)
            expect(
                Event.PRINTER_SILENT in [c.args[0] for c in told.mock_calls]
            ).to_equal(False)

    # ---- a printer that does not answer ----

    def test_a_line_that_fails_for_a_while_does_not_end_the_print(self) -> None:
        self._print_layers(1, 50)
        self._silent()
        self._pass(300)
        expect(self._task().finished).to_equal(False)
        self._print_layers(80, 90)
        store = none_throws(recorder()).store
        expect(len(store.task_ids())).to_equal(1)
        expect(self._task().finished).to_equal(False)

    def test_a_printer_switched_off_mid_print_is_a_stop_once_it_is_back(self) -> None:
        self._print_layers(1, 50)
        self._silent()
        self._pass(120)
        self._idle()
        self._pass(120)
        task = self._task()
        expect((task.finished, task.status)).to_equal((True, TaskStatus.STOPPED))
        # It lasted until it was last seen, not until the printer was back.
        expect(task.end_time - task.begin_time).to_equal(495)

    def test_a_printer_off_for_a_night_leaves_the_outcome_unknown(self) -> None:
        # The line may have failed, and the print completed.
        self._print_layers(1, 50)
        self._silent()
        self._pass(36000)
        self._idle()
        self._pass(120)
        task = self._task()
        expect((task.finished, task.status)).to_equal((True, TaskStatus.OTHER))

    def test_a_printer_switched_off_right_after_the_end_completed(self) -> None:
        self._print_layers(390, 400)
        self._idle()
        self._pass(5)
        self._silent()
        self._pass(60)
        task = self._task()
        expect((task.finished, task.status)).to_equal((True, TaskStatus.COMPLETED))

    def test_a_printer_that_stays_silent_is_asked_less_and_less(self) -> None:
        self._silent()
        self._pass(600)
        # Each time holds the line for seconds: 15, 30, then 40 apart.
        expect(self._reads() < 18).to_equal(True)
        # Asked again as usual as soon as it answers.
        self._idle()
        self._pass(60)
        before = self._reads()
        self._pass(60)
        expect(self._reads() - before).to_equal(4)

    # ---- one reading for everybody ----

    def test_how_often_the_printer_is_asked(self) -> None:
        self._pass(5)
        before = self._reads()
        self._pass(60)
        expect(self._reads() - before).to_equal(4)
        self._printing(1)
        self._pass(15)
        before = self._reads()
        self._pass(60)
        expect(self._reads() - before).to_equal(12)

    def test_an_open_page_is_enough(self) -> None:
        self._printing(10)
        client = app.test_client()
        for _ in range(20):
            self.clock.tick(3)
            client.get("/api/print_status")
            self.clock.tick(2)
            self.follower.look_if_due()
        expect(self._reads()).to_equal(20)

    def test_one_reading_serves_all_who_look_at_about_the_same_time(self) -> None:
        self._printing(10)
        looks = {
            "following": lambda: self.follower.look_if_due(),
            "page": lambda: app.test_client().get("/api/print_status"),
            "sdcp": lambda: PrinterBridge().snapshot_status(),
            "uvtools": lambda: UVToolsProvider()._print_status(),
        }
        for name, look in looks.items():
            with self.subTest(name=name), app.test_request_context():
                printer_access.forget_everything()
                printer_access.shared_status()
                before = self._reads()
                self.clock.tick(2)
                look()
                expect(self._reads() - before).to_equal(0)
                self.clock.tick(1)
                printer_access.shared_status()
                expect(self._reads() - before).to_equal(1)

    def test_a_reading_that_was_not_recorded_does_not_stand_for_one(self) -> None:
        # UVtools asks for the state all the time and records nothing.
        self._printing(10)
        for _ in range(4):
            self.clock.tick(5)
            printer_access.shared_status()
            self.follower.look_if_due()
        expect(self._task().filename).to_equal("foobar.ctb")
        expect(self._reads()).to_equal(4)

    def test_a_print_started_from_here_is_followed_at_once(self) -> None:
        self._pass(30)
        printer_access.start_print("foobar.ctb")
        self._printing(1)
        # Not at the next look at a printer at rest, fifteen seconds later.
        self._pass(5)
        expect(self._task().finished).to_equal(False)

    def test_only_the_state_is_ever_asked_for(self) -> None:
        self._print_layers(1, 3)
        self._idle()
        self._pass(60)
        asked = {name for name, _, _ in self.printer_mock.method_calls}
        expect(asked).to_equal({"get_print_status", "get_selected_file"})

    # ---- what is written ----

    def test_progress_is_not_written_at_every_layer(self) -> None:
        with patch("mariner.server.providers.sdcp.history.os.replace") as replaced:
            self._print_layers(1, 60)
        # Ten minutes of layers: about one writing a minute.
        expect(5 < replaced.call_count < 14).to_equal(True)

    def test_the_last_layer_is_written_at_once(self) -> None:
        self._print_layers(398, 400)
        kept: Any = json.loads(pathlib.Path("/srv/h.json").read_text())
        expect(kept[0]["already_print_layer"]).to_equal(400)

    # ---- its thread, its settings ----

    def test_a_failure_does_not_end_the_following(self) -> None:
        warned = expect_warnings(self, "mariner.server.following")
        with patch.object(
            following, "shared_status", side_effect=RuntimeError("x")
        ) as read:
            self._pass(60)
        # Not at every look either.
        expect(read.call_count).to_equal(2)
        # Said once, not at every look.
        expect(len(warned)).to_equal(1)
        self._printing(3)
        self._pass(60)
        expect(self._task().filename).to_equal("foobar.ctb")

    def test_it_is_started_unless_switched_off_or_of_no_use(self) -> None:
        for enabled, history, started in (
            (True, True, 1),
            (False, True, 0),
            (True, False, 0),
        ):
            with self.subTest(enabled=enabled, history=history), patch(
                "mariner.config.get_follow_enabled", return_value=enabled
            ), patch(
                "mariner.config.get_sdcp_history_enabled", return_value=history
            ), patch.object(
                following.Follower, "start"
            ) as start:
                following.start()
                expect(start.call_count).to_equal(started)

    def test_it_never_keeps_mariner_from_stopping(self) -> None:
        expect(self.follower.daemon).to_equal(True)

    def test_the_thread_looks_after_each_wait(self) -> None:
        waits: List[float] = []

        def wait(seconds: float) -> None:
            waits.append(seconds)
            if len(waits) == 3:
                raise SystemExit

        with patch.object(following, "sleep", wait), patch.object(
            self.follower, "look_if_due"
        ) as look:
            with self.assertRaises(SystemExit):
                self.follower.run()
        expect(waits).to_equal([5.0, 5.0, 5.0])
        expect(look.call_count).to_equal(2)
