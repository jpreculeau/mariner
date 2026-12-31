import pathlib
import tempfile
from typing import Any, Optional
from unittest import TestCase
from unittest.mock import patch

from freezegun import freeze_time
from pyexpect import expect

from mariner.server import standing, state
from mariner.server.providers.sdcp.history import (
    HistoryStore,
    PrintRecorder,
    TaskStatus,
)
from mariner.tests.logs import expect_warnings

HOUR = 3600


class StandingTest(TestCase):
    def setUp(self) -> None:
        self.warned = expect_warnings(self, "mariner.server.standing")
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = pathlib.Path(folder.name)
        state.forget()
        self.addCleanup(state.forget)
        self.recorder: Optional[PrintRecorder] = PrintRecorder(
            HistoryStore(self.root / "history.json", 10)
        )
        for name in ("timesync", "rtc0"):
            (self.root / name).mkdir()
        (self.root / "timesync" / "synchronized").touch()
        for replaced in (
            patch(
                "mariner.config.get_state_directory", return_value=str(self.root / "s")
            ),
            patch("mariner.server.standing.recorder", lambda: self.recorder),
            patch("mariner.server.standing._TIMESYNCD", str(self.root / "timesync")),
            patch("mariner.server.standing._BATTERY_CLOCK", str(self.root / "rtc0")),
        ):
            self.enterContext(replaced)
        self.clock: Any = self.enterContext(freeze_time("2026-01-01 12:00:00"))

    @property
    def store(self) -> HistoryStore:
        assert self.recorder is not None
        return self.recorder.store

    def _print(self, status: int = TaskStatus.COMPLETED) -> None:
        self.store.start_task("a.ctb", 10)
        self.store.update_progress("a.ctb", 5, 10)
        self.clock.tick(HOUR)
        self.store.finish_task(status)

    def test_nothing_is_known_at_first(self) -> None:
        expect(standing.rested_secs()).to_equal(None)

    def test_it_stands_since_the_last_print_however_it_went(self) -> None:
        for status in (TaskStatus.COMPLETED, TaskStatus.STOPPED):
            self._print(status)
            self.clock.tick(2 * HOUR)
            expect(standing.rested_secs()).to_equal(2 * HOUR)

    def test_it_does_not_stand_while_it_prints(self) -> None:
        self._print()
        self.clock.tick(9 * HOUR)
        self.store.start_task("a.ctb", 10)
        self.store.update_progress("a.ctb", 5, 10)
        expect(standing.rested_secs()).to_equal(0)
        # The power went off in the middle of it, for a day.
        self.clock.tick(24 * HOUR)
        expect(standing.rested_secs()).to_equal(24 * HOUR)

    def test_it_stands_since_it_was_stirred_even_after_a_restart(self) -> None:
        self._print()
        self.clock.tick(48 * HOUR)
        standing.was_stirred()
        self.clock.tick(HOUR)
        state.forget()
        expect(standing.rested_secs()).to_equal(HOUR)
        self._print()
        expect(standing.rested_secs()).to_equal(0)

    def test_a_clock_that_was_ahead_says_nothing(self) -> None:
        standing.was_stirred()
        self.clock.move_to("2026-01-01 11:59:45")
        expect(standing.rested_secs()).to_equal(0)
        self.clock.move_to("2025-12-31 12:00:00")
        expect(standing.rested_secs()).to_equal(None)

    def test_a_clock_that_nothing_has_set_is_not_gone_by(self) -> None:
        self._print()
        (self.root / "timesync" / "synchronized").unlink()
        expect(standing.rested_secs()).to_equal(None)
        # Kept by something else than systemd-timesyncd: by its battery then.
        (self.root / "timesync").rmdir()
        expect(standing.rested_secs()).to_equal(0)
        (self.root / "rtc0").rmdir()
        expect(standing.rested_secs()).to_equal(None)

    def test_without_a_history_nothing_is_known(self) -> None:
        standing.was_stirred()
        self.recorder = None
        expect(standing.rested_secs()).to_equal(None)

    def test_what_cannot_be_read_is_not_known(self) -> None:
        self._print()
        with patch("mariner.server.standing.state.read", side_effect=OSError("card")):
            expect(standing.rested_secs()).to_equal(None)
        with patch("mariner.server.standing.state.write", side_effect=OSError("card")):
            standing.was_stirred()
        expect(len(self.warned)).to_equal(2)
        state.write("stirred", b"yesterday")
        expect(standing.rested_secs()).to_equal(0)
