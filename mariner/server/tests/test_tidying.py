import json
import os
import tempfile
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, List
from unittest import TestCase
from unittest.mock import patch

from pyexpect import expect

from mariner.printer import PrinterState, PrintStatus
from mariner.server import app as application
from mariner.server import printer_access, tidying
from mariner.server.providers.sdcp.history import HistoryStore, TaskStatus

GB: int = 1024**3
PRINTED_AT = 1_700_000_000


class TidyingTest(TestCase):
    def setUp(self) -> None:
        folder = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.folder: Path = folder / "files"
        self.folder.mkdir()
        self.kept_in: Path = folder / "kept"
        self.store = HistoryStore(self.kept_in / "history.json")
        self.room: Any = SimpleNamespace(free=GB, total=2 * GB)
        self.last_seen: Dict[str, Any] = {}
        access = "mariner.server.printer_access."
        for name, value in (
            ("mariner.config.get_files_directory", self.folder),
            ("mariner.server.tidying.recorder", self),
            ("mariner.server.tidying.shutil.disk_usage", self.room),
        ):
            self.enterContext(patch(name, return_value=value))
        self.selected = self.enterContext(
            patch(access + "last_selected", return_value="")
        )
        self.seen = self.enterContext(
            patch(access + "last_seen_printing", return_value=None)
        )
        self.started = self.enterContext(
            patch(access + "file_just_started", return_value=None)
        )
        self.sent = self.enterContext(
            patch("mariner.server.sending.path_under_way", return_value=None)
        )
        self.waits = self.enterContext(
            patch("mariner.server.waiting.shown", return_value={"waiting": None})
        )
        application.app.config["WTF_CSRF_ENABLED"] = False
        self.client = application.app.test_client()

    def _start_again(self, limit: int = 50) -> None:
        self.store = HistoryStore(self.kept_in / "history.json", limit)

    def _put(self, name: str, changed_at: int = PRINTED_AT - 100) -> Path:
        path = self.folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"sliced")
        os.utime(path, (changed_at, changed_at))
        return path

    def _print(
        self, name: str, at: int = 0, status: int = TaskStatus.COMPLETED
    ) -> None:
        with patch("time.time", return_value=PRINTED_AT + at - 60):
            self.store.start_task(name, 10)
            self.store.update_progress(name, 1, 10)
            layer = 10 if status == TaskStatus.COMPLETED else 5
            self.store.update_progress(name, layer, 10)
        self.store.finish_task(status, PRINTED_AT + at)

    def _said(self) -> Dict[str, Any]:
        with patch("mariner.server.auth.refusal", return_value=None):
            answer = self.client.get("/api/tidying")
        expect(answer.status_code).to_equal(200)
        return answer.get_json()

    def _paths(self) -> List[str]:
        return [file["path"] for file in self._said()["files"]]

    # -- the room --------------------------------------------------------------

    def test_room_is_short_below_a_tenth_of_the_drive_or_a_gigabyte(self) -> None:
        for free, total, short_by in (
            (GB, 2 * GB, 0),
            (100, 1000, 0),
            (99, 1000, 1),
            (0, 1000, 100),
            (GB, 100 * GB, 0),
            (GB - 5, 100 * GB, 5),
        ):
            self.room.free, self.room.total = free, total
            said = self._said()
            expect((said["free_bytes"], said["total_bytes"])).to_equal((free, total))
            expect((said["is_short"], said["short_by_bytes"])).to_equal(
                (short_by > 0, short_by)
            )

    # -- the files -------------------------------------------------------------

    def test_those_printed_come_the_one_printed_longest_ago_first(self) -> None:
        for name in ("a.ctb", "sub/deeper/b.ctb", "never.ctb"):
            self._put(name)
        self._print("sub/deeper/b.ctb", 5)
        self._print("a.ctb", 10)
        self._print("a.ctb", 20)
        self._print("gone.ctb", 30)
        expect(self._said()["files"]).to_equal(
            [
                {
                    "path": "sub/deeper/b.ctb",
                    "version": f"6-{PRINTED_AT - 100}",
                    "size_bytes": 6,
                    "last_end_time": PRINTED_AT + 5,
                    "prints": 1,
                },
                {
                    "path": "a.ctb",
                    "version": f"6-{PRINTED_AT - 100}",
                    "size_bytes": 6,
                    "last_end_time": PRINTED_AT + 20,
                    "prints": 2,
                },
            ]
        )

    def test_one_that_never_came_to_its_end_is_not_offered(self) -> None:
        for name in ("stopped.ctb", "unknown.ctb"):
            self._put(name)
        self._print("stopped.ctb", status=TaskStatus.STOPPED)
        self._print("unknown.ctb", status=TaskStatus.OTHER)
        expect(self._paths()).to_equal([])

    def test_one_sliced_again_since_is_not_offered(self) -> None:
        self._put("a.ctb")
        self._print("a.ctb")
        self._put("a.ctb", PRINTED_AT + 1)
        expect(self._paths()).to_equal([])
        # Nor once that one was printed, but not to its end.
        self._print("a.ctb", 100, TaskStatus.STOPPED)
        expect(self._paths()).to_equal([])
        self._print("a.ctb", 200)
        expect(self._paths()).to_equal(["a.ctb"])

    def test_one_completed_then_stopped_is_offered(self) -> None:
        self._put("a.ctb")
        self._print("a.ctb")
        self._print("a.ctb", 100, TaskStatus.STOPPED)
        expect(self._paths()).to_equal(["a.ctb"])

    def test_links_folders_hidden_entries_and_what_is_elsewhere_are_not(self) -> None:
        self._put("real/a.ctb")
        self._put("../outside.ctb")
        self._put(".upload-1.part/b.ctb")
        self._put(".sdcp_uploads/c.ctb")
        self._put("folder.ctb/inside.txt")
        (self.folder / "link.ctb").symlink_to(self.folder / "real/a.ctb")
        (self.folder / "linked").symlink_to(self.folder / "real")
        (self.folder / "loop").symlink_to(self.folder / "loop")
        for name in (
            "../outside.ctb",
            str(self.folder.parent / "outside.ctb"),
            ".upload-1.part/b.ctb",
            ".sdcp_uploads/c.ctb",
            "folder.ctb",
            "link.ctb",
            "linked/a.ctb",
            "loop/a.ctb",
            "real/../real/a.ctb",
            "a\x00.ctb",
            "n" * 300,
        ):
            self._print(name)
        expect(self._paths()).to_equal([])
        self._print("real/a.ctb")
        expect(self._paths()).to_equal(["real/a.ctb"])

    def test_one_the_printer_has_to_do_with_is_not_offered(self) -> None:
        path = self._put("sub/a.ctb")
        self._put("b.ctb")
        self._print("sub/a.ctb")
        self._print("b.ctb", 1)
        for told, about in (
            (self.selected, "sub/a.ctb"),
            (self.seen, {"selected_file": "sub/a.ctb"}),
            (self.started, path),
            (self.sent, path),
            (self.waits, {"waiting": {"file": "sub/a.ctb"}}),
        ):
            with self.subTest(about=about):
                before, told.return_value = told.return_value, about
                expect(self._paths()).to_equal(["b.ctb"])
                told.return_value = before
        expect(self._paths()).to_equal(["sub/a.ctb", "b.ctb"])
        # Its print goes on, or its end is not settled yet.
        self.store.start_task("sub/a.ctb", 10)
        expect(self._paths()).to_equal(["b.ctb"])

    def test_one_being_written_is_not_offered(self) -> None:
        path = self._put("a.ctb")
        self._print("a.ctb")
        with patch.object(tidying, "is_being_written", return_value=True) as asked:
            expect(self._paths()).to_equal([])
        asked.assert_called_once_with(path)

    def test_a_file_known_by_two_names_is_there_once(self) -> None:
        # As on a drive that does not tell capitals.
        path = self._put("a.ctb")
        os.link(path, self.folder / "A.ctb")
        self._put("b.ctb")
        self._print("a.ctb")
        self._print("b.ctb", 1)
        self._print("A.ctb", 2)
        self._print("A.ctb", 3, TaskStatus.STOPPED)
        files = self._said()["files"]
        expect([(f["path"], f["last_end_time"], f["prints"]) for f in files]).to_equal(
            [("b.ctb", PRINTED_AT + 1, 1), ("A.ctb", PRINTED_AT + 3, 3)]
        )

    # -- which file it was -----------------------------------------------------

    def test_another_file_is_not_offered_whatever_its_date_says(self) -> None:
        self._put("a.ctb")
        self._print("a.ctb")
        # Sliced while the other was printed, copied after, with its date.
        path = self._put("a.ctb", PRINTED_AT - 30)
        path.write_bytes(b"sliced again")
        os.utime(path, (PRINTED_AT - 30, PRINTED_AT - 30))
        expect(self._paths()).to_equal([])
        # Of the same size, or of the same date.
        self._put("a.ctb", PRINTED_AT - 30)
        expect(self._paths()).to_equal([])
        path.write_bytes(b"sliced again")
        os.utime(path, (PRINTED_AT - 100, PRINTED_AT - 100))
        expect(self._paths()).to_equal([])

    def test_one_replaced_while_it_printed_is_not_offered(self) -> None:
        self._put("a.ctb")
        self.store.start_task("a.ctb", 10)
        self.store.update_progress("a.ctb", 1, 10)
        self._put("a.ctb", PRINTED_AT - 30)
        # Meepearl starts again meanwhile, and sees it go on.
        self._start_again()
        self.store.start_task("a.ctb", 10)
        self.store.update_progress("a.ctb", 10, 10)
        self.store.finish_task(TaskStatus.COMPLETED, PRINTED_AT)
        expect(self._paths()).to_equal([])

    def test_one_first_seen_under_way_is_not_offered(self) -> None:
        self._put("a.ctb")
        self.store.start_task("a.ctb", 10)
        self.store.update_progress("a.ctb", 0, 10)
        self.store.update_progress("a.ctb", 4, 10)
        self.store.update_progress("a.ctb", 10, 10)
        self.store.finish_task(TaskStatus.COMPLETED, PRINTED_AT)
        expect(self._paths()).to_equal([])

    def test_one_that_could_not_be_read_when_it_began_is_not_offered(self) -> None:
        self._print("a.ctb")
        self._put("a.ctb")
        expect(self._paths()).to_equal([])

    def test_which_file_it_was_outlasts_a_restart_a_move_and_the_history(self) -> None:
        self._put("a.ctb")
        self._put("b.ctb")
        self._print("a.ctb")
        for at in range(1, 4):
            self._print("b.ctb", at)
        self._start_again(limit=1)
        (self.folder / "sub").mkdir()
        (self.folder / "a.ctb").rename(self.folder / "sub" / "new.ctb")
        self.store.file_moved("a.ctb", "sub/new.ctb")
        self._start_again(limit=1)
        expect(self._paths()).to_equal(["sub/new.ctb", "b.ctb"])

    def test_a_date_told_to_two_seconds_after_a_restart_is_the_same(self) -> None:
        path = self._put("a.ctb")
        at = (PRINTED_AT - 100) * 10**9
        os.utime(path, ns=(at + 1_900_000_000, at + 1_900_000_000))
        self._print("a.ctb")
        os.utime(path, ns=(at, at))
        expect(self._paths()).to_equal(["a.ctb"])

    def test_counts_kept_before_that_was_noted_are_not_enough(self) -> None:
        self._put("a.ctb")
        self._print("a.ctb")
        kept = self.kept_in / "printed_files.json"
        counts = json.loads(kept.read_text())
        # What an older Meepearl reads is as it was: it passes over the rest.
        del counts[""]
        expect({*counts["a.ctb"]}).to_equal(
            {
                "completed",
                "stopped",
                "unknown",
                "last_outcome",
                "last_end_time",
                "last_resin",
            }
        )
        kept.write_text(json.dumps(counts))
        self._start_again()
        expect(self._paths()).to_equal([])
        self._print("a.ctb")
        expect(self._paths()).to_equal(["a.ctb"])

    def test_what_is_not_a_version_is_passed_over(self) -> None:
        self._put("a.ctb")
        self._print("a.ctb")
        kept = self.kept_in / "printed_files.json"
        counts = json.loads(kept.read_text())
        for bad in (
            None,
            [],
            {"versions": 1},
            {"versions": {"a.ctb": [6]}},
            {"versions": {"a.ctb": [True, "x"]}},
            {"versions": {"a.ctb": 1}},
        ):
            kept.write_text(json.dumps({**counts, "": bad}))
            self._start_again()
            expect(self._paths()).to_equal([])
            expect(len(self.store.printed_files())).to_equal(1)

    def test_the_slicers_are_not_told_which_file_it_was(self) -> None:
        self._put("a.ctb")
        self._print("a.ctb")
        [told] = self.store.details([], lambda *_: "")
        expect(str(PRINTED_AT - 100) in json.dumps(told)).to_equal(False)

    def test_no_file_is_offered_where_no_history_is_kept(self) -> None:
        self._put("a.ctb")
        with patch.object(tidying, "recorder", return_value=None):
            expect(self._said()["files"]).to_equal([])

    def test_the_printer_is_not_asked(self) -> None:
        self._put("a.ctb")
        self._print("a.ctb")
        with patch("mariner.server.printer_access._open_printer") as opened:
            expect(self._paths()).to_equal(["a.ctb"])
        opened.assert_not_called()


class LastSelectedTest(TestCase):
    def test_it_is_what_the_printer_last_said(self) -> None:
        self.addCleanup(printer_access.forget_everything)
        printer_access.forget_everything()
        expect(printer_access.last_selected()).to_equal("")
        said = (PrintStatus(state=PrinterState.IDLE), "a.ctb")
        with patch.object(printer_access, "_query_printer", return_value=said):
            printer_access.read_status()
        expect(printer_access.last_selected()).to_equal("a.ctb")
