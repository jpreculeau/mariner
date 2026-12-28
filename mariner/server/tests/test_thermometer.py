import pathlib
import tempfile
from typing import Any, List
from unittest import TestCase
from unittest.mock import patch

from freezegun import freeze_time
from pyexpect import expect

from mariner.server import thermometer
from mariner.server.providers.sdcp.history import (
    HistoryStore,
    PrintRecorder,
    TaskStatus,
    kept_temperature,
)
from mariner.tests.logs import expect_warnings, messages


class ThermometerTest(TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = pathlib.Path(folder.name) / "history.json"
        self.store = HistoryStore(self.path, 10)
        self.enterContext(
            patch(
                "mariner.server.thermometer.recorder",
                return_value=PrintRecorder(self.store),
            )
        )
        self.read = self.enterContext(
            patch("mariner.server.home_assistant.temperature")
        )

    def _noted(self) -> Any:
        task = self.store.latest_task()
        return None if task is None else kept_temperature(task)

    def _look(self, *readings: Any) -> None:
        for reading in readings:
            self.read.return_value = reading
            thermometer.look()

    def test_the_lowest_and_the_highest_of_a_print_are_noted(self) -> None:
        self.store.start_task("part.ctb", 100)
        self._look((22.0, "°C"))
        expect(self._noted()).to_equal((22.0, 22.0, "°C"))
        self._look((20.5, "°C"), None, (24.0, "°C"), (23.0, "°C"))
        expect(self._noted()).to_equal((20.5, 24.0, "°C"))

    def test_it_is_kept_with_the_print_when_it_ends(self) -> None:
        self.store.start_task("part.ctb", 100)
        self._look((22.0, "°C"))
        self.store.finish_task(TaskStatus.STOPPED)
        self._look((5.0, "°C"))
        self.store = HistoryStore(self.path, 10)
        expect(self._noted()).to_equal((22.0, 22.0, "°C"))

    def test_nothing_is_asked_without_a_print_under_way(self) -> None:
        self._look((22.0, "°C"))
        self.store.start_task("part.ctb", 100)
        self.store.finish_task(TaskStatus.COMPLETED)
        self._look((22.0, "°C"))
        with patch("mariner.server.thermometer.recorder", return_value=None):
            self._look((22.0, "°C"))
        expect(self.read.called).to_equal(False)

    def test_nothing_is_noted_while_the_printer_is_off(self) -> None:
        # Its print stays open until it answers again, days later maybe.
        with freeze_time("2026-01-01 12:00:00") as clock:
            self.store.start_task("part.ctb", 100)
            self.store.update_progress("part.ctb", 5, 100)
            self._look((22.0, "°C"))
            clock.tick(100)
            self._look((21.0, "°C"))
            clock.tick(30)
            self._look((5.0, "°C"))
            expect(self._noted()).to_equal((21.0, 22.0, "°C"))
            # Nor once Meepearl was restarted meanwhile.
            self.store.finish_task(TaskStatus.OTHER)
            self.store.start_task("other.ctb", 100)
            self.store.update_progress("other.ctb", 5, 100)
            self.store = HistoryStore(self.path, 10)
            clock.tick(3600)
            with patch(
                "mariner.server.thermometer.recorder",
                return_value=PrintRecorder(self.store),
            ):
                self._look((5.0, "°C"))
            expect(self.store.open_task_id() is None).to_equal(False)
            expect(self._noted()).to_equal(None)

    def test_a_print_that_lasts_is_noted_to_its_end(self) -> None:
        # Paused, it is still seen, its layer unchanged.
        with freeze_time("2026-01-01 12:00:00") as clock:
            self.store.start_task("part.ctb", 100)
            for degrees in (22.0, 20.0, 19.0):
                clock.tick(3600)
                self.store.update_progress("part.ctb", 5, 100)
                self._look((degrees, "°C"))
            expect(self._noted()).to_equal((19.0, 22.0, "°C"))

    def test_a_change_of_unit_starts_over(self) -> None:
        self.store.start_task("part.ctb", 100)
        self._look((22.0, "°C"), (70.0, "°F"))
        expect(self._noted()).to_equal((70.0, 70.0, "°F"))

    def test_a_failure_does_not_end_it(self) -> None:
        warned = expect_warnings(self, "mariner.server.thermometer")
        looks: List[int] = []

        def look() -> None:
            looks.append(1)
            if len(looks) == 3:
                raise SystemExit
            raise ValueError("a token")

        with patch("mariner.server.thermometer.look", look), patch(
            "mariner.server.thermometer.sleep"
        ) as slept:
            with self.assertRaises(SystemExit):
                thermometer._look_for_ever()
        expect(len(looks)).to_equal(3)
        slept.assert_called_with(thermometer.EVERY_SECS)
        expect(any("a token" in said for said in messages(warned))).to_equal(False)

    def test_it_does_not_keep_mariner_from_stopping(self) -> None:
        with patch("threading.Thread") as thread:
            thermometer.start()
        expect(thread.call_args.kwargs["daemon"]).to_equal(True)
        thread.return_value.start.assert_called_once_with()
