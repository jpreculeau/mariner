import json
import os
import tempfile
from pathlib import Path
from typing import List
from unittest import TestCase
from unittest.mock import patch

from pyexpect import expect
from pyre_extensions import none_throws

from mariner.server import printed_files
from mariner.server.printed_files import Ended, PrintedFiles
from mariner.server.providers.sdcp.history import HistoryStore, TaskStatus
from mariner.tests.logs import expect_warnings


class PrintedFilesTest(TestCase):
    def setUp(self) -> None:
        self.warned = expect_warnings(self, "mariner.server.printed_files")
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "printed_files.json"

    def _book(self, *history: Ended) -> PrintedFiles:
        return PrintedFiles(self.path, history)

    def _names(self, book: PrintedFiles) -> List[str]:
        return [name for name, _ in book.newest_first()]

    def test_prints_are_counted_by_how_they_went(self) -> None:
        book = self._book()
        for at, outcome in enumerate(("completed", "completed", "stopped", "unknown")):
            book.note(Ended("a.ctb", outcome, 100 + at))
        book.note(Ended("b.ctb", "completed", 50))
        # Read again, as at the next start.
        book = self._book(Ended("not counted twice.ctb", "completed", 1))
        printed = none_throws(book.of("a.ctb"))
        expect((printed.completed, printed.stopped, printed.unknown)).to_equal(
            (2, 1, 1)
        )
        expect((printed.prints, printed.last_outcome)).to_equal((4, "unknown"))
        expect(printed.last_end_time).to_equal(103)
        expect(self._names(book)).to_equal(["a.ctb", "b.ctb"])
        expect(book.of("c.ctb")).to_equal(None)

    def test_the_last_print_is_the_one_that_ended_last(self) -> None:
        # The history gives them the newest first.
        book = self._book(
            Ended("a.ctb", "stopped", 200), Ended("a.ctb", "completed", 100)
        )
        printed = none_throws(book.of("a.ctb"))
        expect((printed.last_outcome, printed.last_end_time)).to_equal(("stopped", 200))

    def test_what_is_given_is_a_copy(self) -> None:
        book = self._book(Ended("a.ctb", "completed", 1))
        none_throws(book.of("a.ctb")).completed = 9
        book.newest_first()[0][1].completed = 9
        expect(none_throws(book.of("a.ctb")).completed).to_equal(1)

    def test_those_printed_longest_ago_are_forgotten(self) -> None:
        book = self._book()
        with patch.object(printed_files, "MOST_FILES", 2):
            for at, name in ((3, "new"), (1, "old"), (2, "middle"), (4, "newest")):
                book.note(Ended(name, "completed", at))
        expect(self._names(book)).to_equal(["newest", "new"])
        with patch.object(printed_files, "MOST_FILES", 1):
            expect(self._names(self._book())).to_equal(["newest"])

    def test_what_cannot_be_read_starts_again_from_the_history(self) -> None:
        for kept in (b"", b"{", b"\xff", b"[" * 100_000):
            with self.subTest(kept=kept[:5]):
                self.path.write_bytes(kept)
                expect(
                    self._names(self._book(Ended("a.ctb", "completed", 1)))
                ).to_equal(["a.ctb"])
                self.warned.clear()
        self.path.write_bytes(b"[]")
        expect(self._names(self._book(Ended("a.ctb", "completed", 1)))).to_equal(
            ["a.ctb"]
        )

    def test_an_entry_that_is_not_one_is_left_out(self) -> None:
        good = {
            "completed": 1,
            "stopped": 0,
            "unknown": 0,
            "last_outcome": "completed",
            "last_end_time": 5,
        }
        self.path.write_text(
            json.dumps(
                {
                    "good.ctb": good,
                    "1": None,
                    "2": {**good, "completed": -1},
                    "3": {**good, "stopped": "1"},
                    "4": {**good, "unknown": True},
                    "5": {**good, "last_outcome": "prints"},
                    "6": {**good, "more": 1},
                    "7": {**good, "last_end_time": 1.5},
                    "8": {**good, "last_outcome": []},
                }
            )
        )
        expect(self._names(self._book())).to_equal(["good.ctb"])

    def test_a_drive_that_is_full_does_not_stop_the_counting(self) -> None:
        book = self._book()
        with patch("os.replace", side_effect=OSError("full")):
            book.note(Ended("a.ctb", "completed", 1))
        expect(len(self.warned)).to_equal(1)
        self.warned.clear()
        expect(self._names(book)).to_equal(["a.ctb"])
        expect(os.path.exists(self.path)).to_equal(False)

    def test_they_outlast_the_history(self) -> None:
        store = HistoryStore(self.path.with_name("history.json"), limit=1)
        for name in ("a.ctb", "b.ctb", "a.ctb"):
            store.start_task(name, 10)
            store.update_progress(name, 10, 10)
            store.finish_task(TaskStatus.COMPLETED)
        expect(len(store.finished_tasks())).to_equal(1)
        again = HistoryStore(self.path.with_name("history.json"), limit=1)
        for one in (store, again):
            expect(none_throws(one.printed("a.ctb")).completed).to_equal(2)
            expect(none_throws(one.printed("b.ctb")).completed).to_equal(1)

    def test_the_history_there_was_is_counted_once(self) -> None:
        store = HistoryStore(self.path.with_name("history.json"))
        store.start_task("a.ctb", 10)
        store.finish_task(TaskStatus.STOPPED)
        self.path.unlink()
        for _ in range(2):
            store = HistoryStore(self.path.with_name("history.json"))
            expect(none_throws(store.printed("a.ctb")).stopped).to_equal(1)
        store.start_task("a.ctb", 10)
        store.finish_task(TaskStatus.OTHER)
        store = HistoryStore(self.path.with_name("history.json"))
        printed = none_throws(store.printed("a.ctb"))
        expect((printed.stopped, printed.unknown)).to_equal((1, 1))

    def test_what_a_name_becomes_when_something_is_moved(self) -> None:
        for name, new in (
            ("bust", "new"),
            ("bust/a.ctb", "new/a.ctb"),
            ("busts/a.ctb", None),
            ("a/bust", None),
        ):
            expect(printed_files.moved_name(name, "bust", "new")).to_equal(new)

    def test_a_print_under_way_is_counted_once_it_has_ended(self) -> None:
        path = self.path.with_name("history.json")
        HistoryStore(path).start_task("a.ctb", 10)
        # Meepearl is upgraded meanwhile.
        store = HistoryStore(path)
        expect(store.printed("a.ctb")).to_equal(None)
        store.finish_task(TaskStatus.COMPLETED)
        expect(none_throws(store.printed("a.ctb")).prints).to_equal(1)

    def test_a_count_kept_before_resins_were_named_is_read(self) -> None:
        self.path.write_text(
            '{"old.ctb": {"completed": 2, "last_outcome": "completed"},'
            ' "bad.ctb": {"completed": 2, "last_resin": 7}}'
        )
        expect(self._names(self._book())).to_equal(["old.ctb"])
