import json
import pathlib
import tempfile
from typing import List

from pyexpect import expect
from pyfakefs.fake_filesystem_unittest import TestCase
from pyre_extensions import none_throws

from mariner.server.providers.sdcp.history import HistoryStore, TaskStatus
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
