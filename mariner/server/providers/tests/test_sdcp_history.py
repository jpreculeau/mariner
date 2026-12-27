import json
import pathlib
import tempfile
import time
from typing import Any, List

from freezegun import freeze_time
from pyexpect import expect
from unittest import TestCase as PlainTestCase
from unittest.mock import patch

from pyfakefs.fake_filesystem_unittest import TestCase
from pyre_extensions import none_throws

from mariner.server.providers.sdcp.history import (
    HistoryStore,
    PrintRecorder,
    TaskRecord,
    TaskStatus,
    kept_resin_name,
    printed_share,
)
from mariner.tests import REAL_DEFAULT_PATH
from mariner.tests.logs import expect_warnings


def _url(task_id: str, filename: str) -> str:
    return f"http://printer/thumbnail/{task_id}"


class HistoryStoreTest(TestCase):
    def setUp(self) -> None:
        self.warned = expect_warnings(self, "mariner.server.providers.sdcp.history")
        self.setUpPyfakefs(additional_skip_names=["importlib.metadata"])
        self.path = pathlib.Path(tempfile.gettempdir()) / "sdcp_history.json"
        self.store = HistoryStore(self.path)

    def _start(self, filename: str, total_layer: int = 0) -> str:
        """start_task is Optional[str]; these tests always expect an id."""
        return none_throws(self.store.start_task(filename, total_layer))

    # -- lifecycle ------------------------------------------------------

    def test_start_task_opens_a_record(self) -> None:
        task_id = self.store.start_task("model.ctb", total_layer=400)
        expect(task_id is not None).to_equal(True)
        expect(self.store.task_ids()).to_equal([task_id])
        expect(self.store.open_task_id()).to_equal(task_id)

    def test_start_task_ignores_empty_filename(self) -> None:
        expect(self.store.start_task("")).to_equal(None)
        expect(self.store.task_ids()).to_equal([])

    def test_restarting_same_file_reuses_the_open_task(self) -> None:
        first = self.store.start_task("model.ctb", 400)
        second = self.store.start_task("model.ctb", 400)
        expect(second).to_equal(first)
        expect(len(self.store.task_ids())).to_equal(1)

    def test_a_different_file_closes_the_previous_task(self) -> None:
        first = self.store.start_task("a.ctb", 100)
        second = self.store.start_task("b.ctb", 200)
        expect(first != second).to_equal(True)
        expect(self.store.open_task_id()).to_equal(second)
        expect(len(self.store.task_ids())).to_equal(2)

    def test_newest_task_is_first(self) -> None:
        self.store.start_task("a.ctb")
        self.store.finish_task(TaskStatus.STOPPED)
        newest = self.store.start_task("b.ctb")
        expect(self.store.task_ids()[0]).to_equal(newest)

    def test_progress_advances_but_never_regresses(self) -> None:
        self.store.start_task("model.ctb", 400)
        self.store.update_progress("model.ctb", 120, 400)
        self.store.update_progress("model.ctb", 50, 400)
        details = self.store.details([], _url)
        expect(details[0]["AlreadyPrintLayer"]).to_equal(120)

    def test_progress_for_a_different_file_is_ignored(self) -> None:
        self.store.start_task("model.ctb", 400)
        self.store.update_progress("other.ctb", 300, 400)
        expect(self.store.details([], _url)[0]["AlreadyPrintLayer"]).to_equal(0)

    # -- completion inference -------------------------------------------

    def test_reaching_the_last_layer_counts_as_completed(self) -> None:
        self.store.start_task("model.ctb", 400)
        self.store.update_progress("model.ctb", 400, 400)
        self.store.finish_task(TaskStatus.STOPPED)
        expect(self.store.details([], _url)[0]["TaskStatus"]).to_equal(
            TaskStatus.COMPLETED
        )

    def test_stopping_early_counts_as_stopped(self) -> None:
        self.store.start_task("model.ctb", 400)
        self.store.update_progress("model.ctb", 120, 400)
        self.store.finish_task(TaskStatus.STOPPED)
        expect(self.store.details([], _url)[0]["TaskStatus"]).to_equal(
            TaskStatus.STOPPED
        )

    def test_finish_without_an_open_task_is_a_noop(self) -> None:
        self.store.finish_task(TaskStatus.STOPPED)
        expect(self.store.task_ids()).to_equal([])

    def test_finished_task_sets_end_time(self) -> None:
        self.store.start_task("model.ctb", 10)
        self.store.finish_task(TaskStatus.STOPPED)
        expect(self.store.open_task_id()).to_equal(None)
        expect(self.store.details([], _url)[0]["EndTime"] > 0).to_equal(True)

    # -- detail rendering -----------------------------------------------

    def test_details_match_the_spec_shape(self) -> None:
        task_id = self._start("model.ctb", 400)
        entry = self.store.details([task_id], _url)[0]
        expect(sorted(entry.keys())).to_equal(
            sorted(
                [
                    "Thumbnail",
                    "TaskName",
                    "BeginTime",
                    "EndTime",
                    "TaskStatus",
                    "SliceInformation",
                    "AlreadyPrintLayer",
                    "TaskId",
                    "MD5",
                    "CurrentLayerTalVolume",
                    "TimeLapseVideoStatus",
                    "TimeLapseVideoUrl",
                    "ErrorStatusReason",
                ]
            )
        )
        expect(entry["TaskName"]).to_equal("model.ctb")
        expect(entry["TaskId"]).to_equal(task_id)
        expect(entry["Thumbnail"]).to_equal(_url(task_id, "model.ctb"))

    # -- slice information ----------------------------------------------

    def test_slice_information_from_the_resin_estimate(self) -> None:
        # ChituManager multiplies volume and the printed volume by
        # resin_density for its gram figures; a missing field shows NaN.
        task_id = self._start("model.ctb", 400)
        entry = self.store.details([task_id], _url, lambda _f: (10.0, 11.0))[0]
        expect(entry["SliceInformation"]).to_equal(
            {
                "volume": 10.0,
                "resin_density": 1.1,
                "resin_name": "",
                "total_layer_numbers": 400,
            }
        )

    def test_printed_volume_follows_the_layers_reached(self) -> None:
        task_id = self._start("model.ctb", 400)
        self.store.update_progress("model.ctb", 100, 400)
        self.store.finish_task(TaskStatus.STOPPED)
        entry = self.store.details([task_id], _url, lambda _f: (10.0, 11.0))[0]
        expect(entry["CurrentLayerTalVolume"]).to_equal(2.5)

    def test_a_completed_print_used_the_whole_volume(self) -> None:
        task_id = self._start("model.ctb", 400)
        self.store.update_progress("model.ctb", 400, 400)
        self.store.finish_task(TaskStatus.STOPPED)
        entry = self.store.details([task_id], _url, lambda _f: (10.0, 11.0))[0]
        expect(entry["CurrentLayerTalVolume"]).to_equal(10.0)

    def test_an_unreadable_file_reports_zeros_not_nan(self) -> None:
        task_id = self._start("model.ctb", 400)
        self.store.update_progress("model.ctb", 100, 400)
        entry = self.store.details([task_id], _url, lambda _f: None)[0]
        expect(entry["SliceInformation"]["volume"]).to_equal(0.0)
        expect(entry["SliceInformation"]["resin_density"]).to_equal(0.0)
        expect(entry["CurrentLayerTalVolume"]).to_equal(0.0)

    def test_figures_that_are_not_finite_are_sent_as_zero(self) -> None:
        # JSON has no NaN nor infinity, and a client reading one shows NaN.
        # A density that overflows is one: a weight over a volume near 0.
        task_id = self._start("model.ctb", 400)
        self.store.update_progress("model.ctb", 100, 400)
        self.store.finish_task(TaskStatus.STOPPED)
        nan, inf = float("nan"), float("inf")
        for estimate in ((1e-10, 1e308), (nan, nan), (inf, 1.0), (1.0, inf)):
            entry = self.store.details([task_id], _url, lambda _f: estimate)[0]
            json.dumps(entry, allow_nan=False)
        entry = self.store.details([task_id], _url, lambda _f: (1e-10, 1e308))[0]
        expect(entry["SliceInformation"]["resin_density"]).to_equal(0.0)

    def test_an_unknown_layer_count_reports_no_printed_volume(self) -> None:
        task_id = self._start("model.ctb")
        entry = self.store.details([task_id], _url, lambda _f: (10.0, 11.0))[0]
        expect(entry["CurrentLayerTalVolume"]).to_equal(0.0)

    def test_the_estimate_is_asked_for_by_filename(self) -> None:
        self._start("model.ctb")
        seen: List[str] = []
        self.store.details([], _url, lambda f: seen.append(f))
        expect(seen).to_equal(["model.ctb"])

    def test_details_with_no_ids_returns_everything(self) -> None:
        self.store.start_task("a.ctb")
        self.store.finish_task(TaskStatus.STOPPED)
        self.store.start_task("b.ctb")
        expect(len(self.store.details([], _url))).to_equal(2)

    def test_unknown_ids_are_skipped(self) -> None:
        self.store.start_task("a.ctb")
        expect(self.store.details(["does-not-exist"], _url)).to_equal([])

    def test_thumbnail_can_be_empty(self) -> None:
        task_id = self._start("gone.ctb")
        entry = self.store.details([task_id], lambda _t, _f: "")[0]
        expect(entry["Thumbnail"]).to_equal("")

    def test_callback_receives_the_filename(self) -> None:
        self.store.start_task("model.ctb")
        seen = []
        self.store.details([], lambda task_id, filename: seen.append(filename) or "")
        expect(seen).to_equal(["model.ctb"])

    def test_callback_may_reenter_the_store_without_deadlocking(self) -> None:
        # The real callback checks the file on disk and previously called
        # back into the store, which self-deadlocked on the non-reentrant
        # lock. details() must not hold the lock while calling out.
        task_id = self._start("model.ctb")

        def reentrant(inner_id: str, filename: str) -> str:
            return str(self.store.filename_for(inner_id))

        entry = self.store.details([task_id], reentrant)[0]
        expect(entry["Thumbnail"]).to_equal("model.ctb")

    def test_filename_lookup(self) -> None:
        task_id = self._start("model.ctb")
        expect(self.store.filename_for(task_id)).to_equal("model.ctb")
        expect(self.store.filename_for("nope")).to_equal(None)

    def test_finished_task_ids_leave_out_the_open_task(self) -> None:
        # ChituManager keeps a history entry as it first sees it. An open
        # task listed now would stay without an end time on the client.
        done = self._start("a.ctb")
        self.store.finish_task(TaskStatus.STOPPED)
        self._start("b.ctb")
        expect(self.store.finished_task_ids()).to_equal([done])

    def test_latest_task_is_the_newest(self) -> None:
        self._start("a.ctb")
        self.store.finish_task(TaskStatus.STOPPED)
        newest = self._start("b.ctb")
        latest = none_throws(self.store.latest_task())
        expect(latest.task_id).to_equal(newest)
        expect(latest.finished).to_equal(False)

    def test_latest_task_is_a_copy(self) -> None:
        self._start("a.ctb")
        none_throws(self.store.latest_task()).end_time = 123
        expect(none_throws(self.store.latest_task()).finished).to_equal(False)

    def test_latest_task_of_an_empty_history(self) -> None:
        expect(self.store.latest_task()).to_equal(None)

    # -- persistence ----------------------------------------------------

    def test_history_survives_a_reload(self) -> None:
        task_id = self._start("model.ctb", 400)
        self.store.update_progress("model.ctb", 42, 400)
        self.store.finish_task(TaskStatus.STOPPED)

        reloaded = HistoryStore(self.path)
        expect(reloaded.task_ids()).to_equal([task_id])
        entry = reloaded.details([task_id], _url)[0]
        expect(entry["AlreadyPrintLayer"]).to_equal(42)
        expect(entry["TaskName"]).to_equal("model.ctb")

    def test_bounded_by_limit(self) -> None:
        store = HistoryStore(self.path, limit=3)
        for i in range(6):
            store.start_task(f"file{i}.ctb")
            store.finish_task(TaskStatus.STOPPED)
        expect(len(store.task_ids())).to_equal(3)

    def test_limit_is_applied_on_reload(self) -> None:
        store = HistoryStore(self.path, limit=10)
        for i in range(5):
            store.start_task(f"file{i}.ctb")
            store.finish_task(TaskStatus.STOPPED)
        expect(len(HistoryStore(self.path, limit=2).task_ids())).to_equal(2)

    def test_corrupt_history_is_discarded_not_fatal(self) -> None:
        self.path.write_text("{not json at all", encoding="utf-8")
        store = HistoryStore(self.path)
        expect(store.task_ids()).to_equal([])
        expect(store.start_task("model.ctb") is not None).to_equal(True)

    def test_records_from_another_version_are_skipped(self) -> None:
        self.path.write_text(
            json.dumps([{"unexpected": "shape"}, "not-an-object"]),
            encoding="utf-8",
        )
        store = HistoryStore(self.path)
        expect(store.task_ids()).to_equal([])

    def test_missing_file_starts_empty(self) -> None:
        store = HistoryStore(pathlib.Path(tempfile.gettempdir()) / "absent.json")
        expect(store.task_ids()).to_equal([])

    def test_a_repeated_id_is_rendered_once(self) -> None:
        task_id = self._start("model.ctb")
        calls: List[str] = []

        def estimate(filename: str) -> None:
            calls.append(filename)

        def url(task_id: str, filename: str) -> str:
            calls.append(task_id)
            return ""

        entries = self.store.details([task_id] * 1000, url, estimate)
        expect(len(entries)).to_equal(1)
        expect(len(calls)).to_equal(2)

    def test_density_follows_the_rounded_volume(self) -> None:
        task_id = self._start("model.ctb")
        entries = self.store.details([task_id], _url, lambda f: (1e-45, 3.4e38))
        info = entries[0]["SliceInformation"]
        expect(info["volume"]).to_equal(0.0)
        expect(info["resin_density"]).to_equal(0.0)

    def test_records_with_non_integer_fields_are_skipped(self) -> None:
        good = {"task_id": "ok", "filename": "a.ctb", "begin_time": 5}
        open_task = {"task_id": "open", "filename": "b.ctb", "begin_time": 6}
        bad = [
            dict(good, task_id="t1", begin_time="soon"),
            dict(good, task_id="t2", end_time=None),
            dict(good, task_id="t3", total_layer="9"),
            dict(good, task_id="t4", already_print_layer=None),
            dict(good, task_id="t5", begin_time=True),
        ]
        self.path.write_text(json.dumps(bad + [good, open_task]), encoding="utf-8")
        store = HistoryStore(self.path)
        expect(store.task_ids()).to_equal(["ok", "open"])


class PrintedShareTest(TestCase):
    def test_a_completed_task_used_everything(self) -> None:
        task = TaskRecord("a", "a.ctb", 0, 1, TaskStatus.COMPLETED, 100, 100)
        expect(printed_share(task)).to_equal(1.0)

    def test_a_stopped_task_used_the_share_of_layers_it_reached(self) -> None:
        task = TaskRecord("a", "a.ctb", 0, 1, TaskStatus.STOPPED, 400, 100)
        expect(printed_share(task)).to_equal(0.25)

    def test_a_task_without_layer_count_used_nothing_known(self) -> None:
        task = TaskRecord("a", "a.ctb", 0, 1, TaskStatus.STOPPED, 0, 100)
        expect(printed_share(task)).to_equal(0.0)


class PrintRecorderTest(TestCase):
    def setUp(self) -> None:
        self.setUpPyfakefs(additional_skip_names=["importlib.metadata"])
        self.store = HistoryStore(pathlib.Path(tempfile.gettempdir()) / "r.json")
        self.recorder = PrintRecorder(self.store)

    def _print(self) -> None:
        self.recorder.observe(True, "a.ctb", 5, 100)

    def _idle(self) -> None:
        self.recorder.observe(False, "", 0, 0)

    def test_the_resin_is_the_one_in_the_vat_while_it_prints(self) -> None:
        def of(name: str) -> Any:
            resin = {"name": name, "colour": "#808080"}
            return patch("mariner.server.resins.in_vat", return_value=resin)

        with of("Clear"):
            self._print()
        with of("Grey"):
            self._print()
        # Filled with another one before anybody saw that it was over.
        with of("Aqua"):
            self.store.finish_task(TaskStatus.OTHER)
        [task] = self.store.finished_tasks()
        expect(kept_resin_name(task)).to_equal("Grey")
        task.extra["resin_name"] = ["Grey"]
        expect(kept_resin_name(task)).to_equal(None)

    def test_idle_samples_of_the_same_instant_do_not_close(self) -> None:
        # The page and SDCP both seeing one blip of the line.
        with freeze_time("2026-01-01 12:00:00"):
            self._print()
            self._idle()
            self._idle()
        expect(self.store.open_task_id() is not None).to_equal(True)

    def test_ten_seconds_of_idle_close(self) -> None:
        with freeze_time("2026-01-01 12:00:00") as clock:
            self._print()
            self._idle()
            clock.tick(9)
            self._idle()
            expect(self.store.open_task_id() is not None).to_equal(True)
            clock.tick(1)
            self._idle()
        expect(self.store.open_task_id()).to_equal(None)

    def test_a_print_seen_again_restarts_the_idle_count(self) -> None:
        with freeze_time("2026-01-01 12:00:00") as clock:
            self._print()
            self._idle()
            clock.tick(1)
            self._print()
            clock.tick(1)
            # Without the reset this would be the second idle in a row.
            self._idle()
            clock.tick(20)
            expect(self.store.open_task_id() is not None).to_equal(True)
            self._idle()
        expect(self.store.open_task_id()).to_equal(None)

    def test_a_print_seen_again_zeroes_the_idle_counter(self) -> None:
        with freeze_time("2026-01-01 12:00:00"):
            self._print()
            self._idle()
            expect(self.recorder._idle_observations).to_equal(1)
            self._print()
            expect(self.recorder._idle_observations).to_equal(0)

    def test_an_unnamed_print_keeps_the_printer_from_resting(self) -> None:
        with freeze_time("2026-01-01 12:00:00") as clock:
            self._print()
            self._idle()
            clock.tick(20)
            # The name read failed, but the printer is still working, so the
            # idle streak is broken rather than carried on to a close.
            self.recorder.observe(True, "", 0, 0)
            expect(self.recorder._idle_observations).to_equal(0)
            self._idle()
        expect(self.store.open_task_id() is not None).to_equal(True)

    def test_the_idle_clock_restarts_with_each_print(self) -> None:
        # A print between two idles restarts the idle clock, not just the
        # count: two idles long after it must not reach back to the first.
        with freeze_time("2026-01-01 12:00:00") as clock:
            self._print()
            self._idle()
            clock.tick(5)
            self._print()
            clock.tick(6)
            self._idle()
            clock.tick(0.5)
            self._idle()
        expect(self.store.open_task_id() is not None).to_equal(True)

    def test_a_transfer_during_a_print_does_not_close(self) -> None:
        with freeze_time("2026-01-01 12:00:00") as clock:
            self._print()
            for _ in range(10):
                clock.tick(5)
                self.recorder.observe(False, "a.ctb", 0, 0, busy=True)
        expect(self.store.open_task_id() is not None).to_equal(True)

    def _end_after(self, unwatched_secs: float, layer: int = 5) -> TaskRecord:
        """A print seen at *layer*, then no more until the printer is ready."""
        with freeze_time("2026-01-01 12:00:00") as clock:
            self.recorder.observe(True, "a.ctb", 1, 100)
            clock.tick(20)
            self.recorder.observe(True, "a.ctb", layer, 100)
            clock.tick(unwatched_secs)
            self._idle()
            clock.tick(10)
            self._idle()
        task = none_throws(self.store.latest_task())
        expect(task.finished).to_equal(True)
        return task

    def test_an_end_seen_early_is_a_stop(self) -> None:
        expect(self._end_after(60).status).to_equal(TaskStatus.STOPPED)

    def test_an_end_nobody_saw_is_not_called_a_stop(self) -> None:
        # The page closed for the night: the print may well have completed.
        task = self._end_after(36000)
        expect(task.status).to_equal(TaskStatus.OTHER)
        # Known to have lasted until it was last seen, and no more.
        expect(task.end_time - task.begin_time).to_equal(20)

    def test_the_last_layer_seen_is_a_print_completed_then(self) -> None:
        task = self._end_after(36000, layer=100)
        expect(task.status).to_equal(TaskStatus.COMPLETED)
        expect(task.end_time - task.begin_time).to_equal(20)

    def test_an_end_seen_a_little_too_late_is_not_called_a_stop(self) -> None:
        expect(self._end_after(61).status).to_equal(TaskStatus.OTHER)

    def test_a_printer_that_was_off_meanwhile_stopped_when_last_seen(self) -> None:
        # Asked all along, it gave no answer. 95 layers were left, and no
        # printer does more than one a second.
        for off, looked_away, status in (
            (90, False, TaskStatus.STOPPED),
            (90, True, TaskStatus.OTHER),
            (120, False, TaskStatus.OTHER),
        ):
            with self.subTest(off=off, looked_away=looked_away):
                with freeze_time("2026-01-01 12:00:00") as clock:
                    self.recorder.observe(True, "a.ctb", 5, 100)
                    for _ in range(0 if looked_away else off // 30):
                        clock.tick(30)
                        self.recorder.observe(False, "", 0, 0, answered=False)
                    if looked_away:
                        clock.tick(off)
                    for _ in range(3):
                        self._idle()
                        clock.tick(10)
                task = none_throws(self.store.latest_task())
                expect((task.finished, task.status)).to_equal((True, status))
                expect(task.end_time).to_equal(task.begin_time)

    def test_the_same_file_started_again_at_once_is_another_print(self) -> None:
        # Cancelled and started again on the printer's own screen.
        with freeze_time("2026-01-01 12:00:00") as clock:
            self.recorder.observe(True, "a.ctb", 50, 100)
            clock.tick(5)
            self._idle()
            clock.tick(5)
            self.recorder.observe(True, "a.ctb", 1, 100)
        expect(len(self.store.task_ids())).to_equal(2)
        first = self.store._tasks[1]
        expect((first.status, first.end_time - first.begin_time)).to_equal(
            (TaskStatus.STOPPED, 5)
        )

    def test_a_print_started_right_after_another_is_told_from_it(self) -> None:
        for stopped_at, rest_told, then_file, then_layer in (
            (50, False, "b.ctb", 1),
            (8, False, "b.ctb", 9),
            (8, True, "a.ctb", 1),
            (8, True, "a.ctb", 0),
        ):
            with self.subTest(at=stopped_at, file=then_file, layer=then_layer):
                recorder = PrintRecorder(
                    HistoryStore(pathlib.Path(tempfile.mkdtemp()) / "history.json")
                )
                with freeze_time("2026-01-01 12:00:00") as clock:
                    recorder.observe(True, "a.ctb", stopped_at, 100)
                    clock.tick(5)
                    recorder.observe(False, "", 0, 0, rest_told=rest_told)
                    clock.tick(5)
                    recorder.observe(True, then_file, then_layer, 100)
                expect(len(recorder.store.task_ids())).to_equal(2)
                first = recorder.store._tasks[1]
                expect((first.status, first.end_time - first.begin_time)).to_equal(
                    (TaskStatus.STOPPED, 5)
                )

    def test_silence_after_an_answer_cut_short_does_not_end_a_print(self) -> None:
        with freeze_time("2026-01-01 12:00:00") as clock:
            # What it said before this print says nothing of it.
            self.recorder.observe(False, "", 0, 0, rest_told=True)
            clock.tick(5)
            self.recorder.observe(True, "a.ctb", 50, 100)
            clock.tick(5)
            self._idle()
            for _ in range(4):
                clock.tick(10)
                self.recorder.observe(False, "", 0, 0, answered=False)
            self.recorder.observe(True, "a.ctb", 51, 100)
        expect(len(self.store.task_ids())).to_equal(1)
        expect(none_throws(self.store.latest_task()).finished).to_equal(False)

    def test_time_looked_away_from_a_print_seen_again_no_longer_counts(self) -> None:
        with freeze_time("2026-01-01 12:00:00") as clock:
            self.recorder.observe(True, "a.ctb", 5, 100)
            clock.tick(300)
            self.recorder.observe(True, "a.ctb", 6, 100)
            for _ in range(3):
                clock.tick(30)
                self.recorder.observe(False, "", 0, 0, answered=False)
            for _ in range(3):
                self._idle()
                clock.tick(10)
        expect(none_throws(self.store.latest_task()).status).to_equal(
            TaskStatus.STOPPED
        )

    def test_a_print_started_long_after_the_last_look_leaves_the_other_unknown(
        self,
    ) -> None:
        with freeze_time("2026-01-01 12:00:00") as clock:
            self.recorder.observe(True, "a.ctb", 5, 400)
            clock.tick(300)
            self.recorder.print_started()
        expect(none_throws(self.store.latest_task()).status).to_equal(TaskStatus.OTHER)

    def test_one_answer_cut_short_does_not_cut_a_print_in_two(self) -> None:
        with freeze_time("2026-01-01 12:00:00") as clock:
            for layer in (50, 45, 51):
                self.recorder.observe(True, "a.ctb", layer, 100)
                clock.tick(5)
                self._idle()
                clock.tick(5)
        expect(len(self.store.task_ids())).to_equal(1)

    def test_layers_that_may_have_gone_by_unseen_are_not_a_stop(self) -> None:
        # The page hidden for the last forty layers of a hundred.
        expect(self._end_after(55, layer=60).status).to_equal(TaskStatus.OTHER)

    def test_a_cancel_seen_at_once_is_a_stop(self) -> None:
        expect(self._end_after(5, layer=90).status).to_equal(TaskStatus.STOPPED)

    def test_a_print_ends_when_first_seen_at_rest_not_when_confirmed(self) -> None:
        # The phone is locked right after the end, and opened hours later.
        with freeze_time("2026-01-01 12:00:00") as clock:
            self._print()
            clock.tick(5)
            self._idle()
            clock.tick(36000)
            self._idle()
        task = none_throws(self.store.latest_task())
        expect(task.status).to_equal(TaskStatus.STOPPED)
        expect(task.end_time - task.begin_time).to_equal(5)

    def test_a_print_completed_before_mariner_was_off_ended_then(self) -> None:
        with freeze_time("2026-01-01 12:00:00") as clock:
            self._print()
            clock.tick(1000)
            self.recorder.observe(True, "a.ctb", 100, 100)
            clock.tick(36000)
            store = HistoryStore(pathlib.Path(tempfile.gettempdir()) / "r.json")
            self.recorder = PrintRecorder(store)
            self._idle()
            clock.tick(10)
            self._idle()
        task = none_throws(store.latest_task())
        expect(task.status).to_equal(TaskStatus.COMPLETED)
        expect(task.end_time - task.begin_time).to_equal(1000)

    def test_the_same_file_printed_again_is_another_print(self) -> None:
        with freeze_time("2026-01-01 12:00:00") as clock:
            self.recorder.observe(True, "a.ctb", 50, 100)
            clock.tick(36000)
            self._idle()
            clock.tick(300)
            self.recorder.observe(True, "a.ctb", 1, 100)
            begun = int(time.time())
        expect(len(self.store.task_ids())).to_equal(2)
        task = none_throws(self.store.latest_task())
        expect((task.begin_time, task.already_print_layer)).to_equal((begun, 1))

    def test_a_print_followed_again_is_the_same_one(self) -> None:
        # The layer may read a little lower than before: read from the bytes,
        # it runs ahead of the plate.
        for secs, layer in ((300, 45), (3600, 0), (3600, 50), (3600, 80)):
            with self.subTest(secs=secs, layer=layer):
                path = pathlib.Path(tempfile.gettempdir()) / f"{secs}-{layer}.json"
                store = HistoryStore(path)
                recorder = PrintRecorder(store)
                with freeze_time("2026-01-01 12:00:00") as clock:
                    recorder.observe(True, "a.ctb", 50, 100)
                    clock.tick(secs)
                    recorder.observe(True, "a.ctb", layer, 100)
                expect(len(store.task_ids())).to_equal(1)

    def test_a_print_followed_without_a_break_is_never_cut(self) -> None:
        # For longer than any time unwatched that counts.
        with freeze_time("2026-01-01 12:00:00") as clock:
            for layer in [50] * 150 + [1, 51]:
                self.recorder.observe(True, "a.ctb", layer, 100)
                clock.tick(5)
        expect(len(self.store.task_ids())).to_equal(1)

    def test_a_long_pause_does_not_cut_a_print_in_two(self) -> None:
        # Read from the bytes before the pause, from the plate after it.
        with freeze_time("2026-01-01 12:00:00") as clock:
            self.recorder.observe(True, "a.ctb", 53, 100)
            clock.tick(3600)
            self.recorder.observe(True, "a.ctb", 50, 100)
        expect(len(self.store.task_ids())).to_equal(1)

    def test_the_last_layers_may_read_late_with_two_pages_open(self) -> None:
        # Two pages read more often than the layer they show moves on.
        for left in (1, 3, 5):
            with self.subTest(left=left):
                task = self._end_after(1, layer=100 - left)
                expect(task.status).to_equal(TaskStatus.COMPLETED)
        expect(self._end_after(1, layer=94).status).to_equal(TaskStatus.STOPPED)

    def test_a_short_look_at_the_first_print_does_not_hide_the_second(self) -> None:
        with freeze_time("2026-01-01 12:00:00") as clock:
            self.recorder.observe(True, "a.ctb", 2, 100)
            clock.tick(43200)
            self.recorder.observe(True, "a.ctb", 1, 100)
        expect(len(self.store.task_ids())).to_equal(2)

    def test_a_new_print_is_told_apart_after_a_restart_or_a_missed_name(self) -> None:
        for restarted in (True, False):
            with self.subTest(restarted=restarted):
                path = pathlib.Path(tempfile.gettempdir()) / f"n{restarted}.json"
                recorder = PrintRecorder(HistoryStore(path))
                with freeze_time("2026-01-01 12:00:00") as clock:
                    recorder.observe(True, "a.ctb", 50, 100)
                    clock.tick(36000)
                    if restarted:
                        recorder = PrintRecorder(HistoryStore(path))
                    else:
                        recorder.observe(True, "", 0, 0)
                        clock.tick(5)
                    recorder.observe(True, "a.ctb", 1, 100)
                expect(len(recorder.store.task_ids())).to_equal(2)

    def test_a_print_watched_to_its_end_completed(self) -> None:
        # Its last layers went by between two readings five seconds apart.
        task = self._end_after(5, layer=98)
        expect(task.status).to_equal(TaskStatus.COMPLETED)
        expect(task.already_print_layer).to_equal(100)
        expect(task.end_time - task.begin_time).to_equal(25)

    def test_a_watched_print_of_unknown_layers_is_not_said_completed(self) -> None:
        with freeze_time("2026-01-01 12:00:00") as clock:
            self.recorder.observe(True, "a.ctb", 0, 0)
            for _ in range(3):
                clock.tick(5)
                self._idle()
        task = none_throws(self.store.latest_task())
        expect((task.finished, task.status)).to_equal((True, TaskStatus.OTHER))

    def test_layers_of_an_unknown_number_are_not_each_written(self) -> None:
        # One writing for each layer would wear the card.
        for total in (0, 300):
            with patch.object(
                self.store, "_save_locked", wraps=self.store._save_locked
            ) as save, patch(
                "mariner.server.providers.sdcp.history.time.monotonic",
                return_value=self.store._saved_at,
            ):
                for layer in range(1, 101):
                    self.recorder.observe(True, f"{total}.ctb", layer, total)
            expect(save.call_count < 6).to_equal(True)

    def test_a_print_started_from_here_closes_the_one_before(self) -> None:
        with freeze_time("2026-01-01 12:00:00") as clock:
            self.recorder.observe(True, "a.ctb", 1, 100)
            clock.tick(36000)
            self._idle()
            self.recorder.print_started()
            task = none_throws(self.store.latest_task())
            expect((task.finished, task.status)).to_equal((True, TaskStatus.OTHER))
            expect(task.end_time).to_equal(task.begin_time)
            clock.tick(5)
            self.recorder.observe(True, "a.ctb", 1, 100)
        expect(len(self.store.task_ids())).to_equal(2)

    def test_a_print_followed_by_another_before_it_was_seen_at_rest(self) -> None:
        # Starting one takes a printer at rest: the one before had ended.
        for layer, status in ((40, TaskStatus.STOPPED), (99, TaskStatus.COMPLETED)):
            with self.subTest(layer=layer), freeze_time("2026-01-01") as clock:
                self.recorder.observe(True, "a.ctb", layer, 100)
                clock.tick(4)
                self.recorder.print_started()
                task = none_throws(self.store.latest_task())
                expect((task.finished, task.status)).to_equal((True, status))

    def test_a_stop_asked_for_outlasts_a_restart(self) -> None:
        path = pathlib.Path(tempfile.gettempdir()) / "asked.json"
        recorder = PrintRecorder(HistoryStore(path))
        with freeze_time("2026-01-01 12:00:00") as clock:
            recorder.observe(True, "a.ctb", 100, 100)
            recorder.stop_asked()
            recorder = PrintRecorder(HistoryStore(path))
            for _ in range(3):
                clock.tick(10)
                recorder.observe(False, "", 0, 0)
        task = none_throws(recorder.store.latest_task())
        expect((task.finished, task.status)).to_equal((True, TaskStatus.STOPPED))

    def test_a_stop_asked_for_with_no_print_recorded_is_of_no_effect(self) -> None:
        self.recorder.stop_asked()
        expect(self.store.task_ids()).to_equal([])

    def test_a_cancel_followed_at_once_by_another_print_is_a_stop(self) -> None:
        with freeze_time("2026-01-01 12:00:00") as clock:
            self.recorder.observe(True, "a.ctb", 50, 1000)
            clock.tick(3)
            self._idle()
            clock.tick(2)
            self.recorder.print_started()
        task = none_throws(self.store.latest_task())
        expect(task.status).to_equal(TaskStatus.STOPPED)
        expect(task.end_time - task.begin_time).to_equal(3)

    def test_a_clock_set_back_gives_no_end_before_the_beginning(self) -> None:
        with freeze_time("2026-01-01 12:00:00"):
            self._print()
        with freeze_time("2026-01-01 11:00:00"):
            self.store.finish_task(TaskStatus.STOPPED)
        task = none_throws(self.store.latest_task())
        expect(task.end_time).to_equal(task.begin_time)

    def test_a_task_whose_extra_is_no_object_is_left_out(self) -> None:
        path = pathlib.Path(tempfile.gettempdir()) / "x.json"
        entry = {"task_id": "t", "filename": "a.ctb", "begin_time": 1, "extra": 7}
        path.write_text(json.dumps([entry]), encoding="utf-8")
        expect(HistoryStore(path).task_ids()).to_equal([])

    def test_a_slow_poll_is_not_taken_for_an_absence(self) -> None:
        with patch("mariner.config.get_sdcp_poll_interval_secs", return_value=100.0):
            with freeze_time("2026-01-01 12:00:00") as clock:
                self.recorder.observe(True, "a.ctb", 5, 1000)
                clock.tick(100)
                self._idle()
                clock.tick(200)
                self._idle()
        task = none_throws(self.store.latest_task())
        expect(task.status).to_equal(TaskStatus.STOPPED)

    def test_a_print_that_ended_while_mariner_was_off_is_not_called_a_stop(
        self,
    ) -> None:
        with freeze_time("2026-01-01 12:00:00") as clock:
            self._print()
            self.recorder = PrintRecorder(self.store)
            self._idle()
            clock.tick(10)
            self._idle()
        task = none_throws(self.store.latest_task())
        expect((task.finished, task.status)).to_equal((True, TaskStatus.OTHER))

    def test_a_print_without_a_name_does_not_close(self) -> None:
        with freeze_time("2026-01-01 12:00:00") as clock:
            self._print()
            for _ in range(10):
                clock.tick(5)
                self.recorder.observe(True, "", 0, 0)
        expect(self.store.open_task_id() is not None).to_equal(True)


class SuspectShareTest(PlainTestCase):
    def test_negative_counters_give_no_share(self) -> None:
        task = TaskRecord("a", "a.ctb", 0, 1, TaskStatus.STOPPED, -1, -100)
        expect(printed_share(task)).to_equal(0.0)
        task = TaskRecord("a", "a.ctb", 0, 1, TaskStatus.STOPPED, 10, -5)
        expect(printed_share(task)).to_equal(0.0)


class DefaultPathTest(PlainTestCase):
    def test_a_configured_path_wins(self) -> None:
        with patch(
            "mariner.config.get_sdcp_history_path",
            return_value=pathlib.Path("/srv/h.json"),
        ), patch("mariner.server.state.directory") as directory:
            expect(REAL_DEFAULT_PATH()).to_equal(pathlib.Path("/srv/h.json"))
        directory.assert_not_called()

    def test_otherwise_it_is_kept_in_the_state_folder(self) -> None:
        with patch("mariner.config.get_sdcp_history_path", return_value=None), patch(
            "mariner.server.state.directory", return_value=pathlib.Path("/st")
        ):
            expect(REAL_DEFAULT_PATH()).to_equal(pathlib.Path("/st/sdcp_history.json"))
