import json
import pathlib
import tempfile
from typing import Any, Dict, List, Tuple
from unittest import TestCase
from unittest.mock import patch

from freezegun import freeze_time
from pyexpect import expect

from mariner.printer import PrinterState, PrintStatus
from mariner.server import diagnostics, home_assistant, homekit, state, supply
from mariner.server.app import app
from mariner.server.home_assistant import Event
from mariner.server.providers.sdcp.history import HistoryStore, PrintRecorder
from mariner.tests.logs import expect_warnings, messages

NOON = 1767268800


class _WithSensor(TestCase):
    def setUp(self) -> None:
        self.warned = expect_warnings(self, "mariner.server.supply")
        root = pathlib.Path(self.enterContext(tempfile.TemporaryDirectory()))
        sensor = root / "hwmon" / "hwmon1"
        sensor.mkdir(parents=True)
        (sensor / "name").write_text("rpi_volt\n")
        self.alarm: pathlib.Path = sensor / "in0_lcrit_alarm"
        self._is_low(False)
        for forget in (state.forget, supply.forget):
            forget()
            self.addCleanup(forget)
        self.recorder = PrintRecorder(HistoryStore(root / "history.json", 10))
        self.told: List[Tuple[Event, str]] = []
        self.kept: pathlib.Path = root / "state" / "supply.json"
        for replaced in (
            patch.object(diagnostics, "_HWMON", root / "hwmon"),
            patch(
                "mariner.config.get_state_directory", return_value=str(root / "state")
            ),
            patch.object(supply, "recorder", side_effect=lambda: self.recorder),
            patch.object(
                home_assistant,
                "tell",
                side_effect=self._heard,
            ),
        ):
            self.enterContext(replaced)
        self.clock = self.enterContext(freeze_time("2026-01-01 12:00:00"))
        self.watch = supply.Watch()

    def _heard(self, event: Event, file: str, expected: bool = False) -> None:
        # The history tells how the prints go.
        if event is Event.UNDER_VOLTAGE:
            self.told.append((event, file))

    def _is_low(self, low: bool) -> None:
        self.alarm.write_text("1\n" if low else "0\n")

    def _prints(self, file: str = "busts/a.ctb", layer: int = 5) -> None:
        self.recorder.observe(True, file, layer, 100)

    def _next_print(self) -> None:
        self.recorder.print_started()
        self._prints("b.ctb", 1)

    def _looks(self, *lows: bool) -> None:
        """One look for each, the supply being low or not."""
        for low in lows:
            self._is_low(low)
            self.clock.tick(supply.WHILE_PRINTING_SECS)
            self.watch.look()

    def _restarts(self) -> None:
        supply.forget()
        supply._load()
        self.watch = supply.Watch()

    def _shown(self) -> Dict[str, Any]:
        shown = supply.shown()
        assert shown is not None
        return shown


class WatchTest(_WithSensor):
    def test_it_is_told_once_for_a_print_and_each_time_counted(self) -> None:
        self._prints()
        self._looks(False, True, True, False, True, False)

        expect(self.told).to_equal([(Event.UNDER_VOLTAGE, "busts/a.ctb")])
        shown = self._shown()
        expect(shown["file"]).to_equal("a.ctb")
        expect((shown["times"], shown["at_least"])).to_equal((2, False))
        expect(shown["first_at"]).to_equal(NOON + 3)
        expect(shown["last_at"]).to_equal(NOON + 7)
        expect(messages(self.warned)).to_equal(
            ["The supply went under voltage during a print"]
        )

    def test_the_card_is_written_to_once(self) -> None:
        self._prints()
        with patch.object(state, "write", wraps=state.write) as write:
            self._looks(True, False, True, False, True)
        expect(write.call_count).to_equal(1)

    def test_nothing_is_read_nor_said_while_nothing_prints(self) -> None:
        self._is_low(True)
        with patch.object(supply, "under_voltage") as read:
            expect(self.watch.look()).to_equal(supply.OTHERWISE_SECS)
            read.assert_not_called()
        expect(supply.shown()).to_equal(None)

        self._prints()
        self._is_low(False)
        expect(self.watch.look()).to_equal(supply.WHILE_PRINTING_SECS)
        # The printer has been off for long: what it printed is not going on.
        self.clock.tick(600)
        self._is_low(True)
        expect(self.watch.look()).to_equal(supply.OTHERWISE_SECS)
        expect(self.told).to_equal([])

    def test_a_printer_that_goes_silent_for_a_moment_is_still_printing(self) -> None:
        self._prints()
        self.clock.tick(60)
        self._looks(True)
        expect(len(self.told)).to_equal(1)

    def test_none_is_missed_between_two_looks(self) -> None:
        # What the kernel shows, it shows for two seconds.
        expect(supply.WHILE_PRINTING_SECS < 2).to_equal(True)

    def test_without_history_nothing_is_looked_at(self) -> None:
        with patch.object(supply, "recorder", return_value=None):
            expect(self.watch.look()).to_equal(supply.OTHERWISE_SECS)

    def test_the_next_print_begins_anew(self) -> None:
        self._prints()
        self._looks(True, False)
        self._next_print()
        self._looks(False)
        expect(supply.shown()).to_equal(None)
        expect(self.kept.exists()).to_equal(False)

        self._looks(True)
        expect(self._shown()["file"]).to_equal("b.ctb")
        expect(len(self.told)).to_equal(2)

    def test_low_from_one_print_to_the_next_is_told_of_both(self) -> None:
        self._prints()
        self._looks(True)
        self._next_print()
        self._looks(True)
        expect([file for _, file in self.told]).to_equal(["busts/a.ctb", "b.ctb"])
        expect(self._shown()["times"]).to_equal(1)

    def test_a_restart_in_the_print_does_not_tell_again(self) -> None:
        self._prints()
        self._looks(True, False, True, False)
        self._restarts()
        shown = self._shown()
        # Only the first was written down.
        expect((shown["times"], shown["at_least"])).to_equal((1, True))

        self._looks(False, True)
        expect((self._shown()["times"], len(self.told))).to_equal((2, 1))

    def test_what_is_kept_damaged_is_passed_over(self) -> None:
        self.kept.parent.mkdir(mode=0o700)
        good = supply.Weakened("x", "a.ctb", 1, 1, 1)._asdict()
        for held in ("{", "[]", "{}", json.dumps({**good, "times": "1"})):
            self.kept.write_text(held)
            self.kept.chmod(0o600)
            self._restarts()
            expect(supply.shown()).to_equal(None)
        expect(len(messages(self.warned))).to_equal(4)

    def test_a_card_that_cannot_be_written_to_keeps_nothing_from_being_told(
        self,
    ) -> None:
        self._prints()
        with patch.object(state, "write", side_effect=OSError(28, "Full")):
            self._looks(True)
        expect(len(self.told)).to_equal(1)
        expect(self._shown()["times"]).to_equal(1)
        expect(len(messages(self.warned))).to_equal(2)

    def test_there_is_no_thread_where_the_computer_cannot_tell(self) -> None:
        self.alarm.unlink()
        with patch.object(supply.threading, "Thread") as thread:
            supply.start()
            thread.assert_not_called()
            self._is_low(False)
            supply.start()
            thread.assert_called_once()

    def test_nobody_is_called_by_home_for_it(self) -> None:
        # There is nothing to do at the printer before the print is over.
        expect(Event.UNDER_VOLTAGE in homekit._NEEDS_YOU).to_equal(False)


class PageTest(_WithSensor):
    def setUp(self) -> None:
        super().setUp()
        self.enterContext(patch.dict(app.config, WTF_CSRF_ENABLED=False))
        self.enterContext(patch("mariner.server.auth.let_in", return_value=True))
        self.client = app.test_client()
        self._prints()
        self._looks(True, False)

    def _read(self, print_id: Any) -> Any:
        return self.client.post("/api/supply/seen", json={"id": print_id})

    def test_the_status_of_the_print_carries_it_where_there_is_one(self) -> None:
        idle = (PrintStatus(state=PrinterState.IDLE), "")
        with patch("mariner.server.api.shared_status", return_value=idle), patch(
            "mariner.server.api.note_status", return_value=(0.0, {})
        ):
            said = self.client.get("/api/print_status").get_json()
            expect(said["supply"]).to_equal(self._shown())
            supply.forget()
            said = self.client.get("/api/print_status").get_json()
            expect("supply" in said).to_equal(False)

    def test_once_read_it_is_not_said_again_for_this_print(self) -> None:
        print_id = self._shown()["id"]
        expect(self._read(print_id).get_json()).to_equal({"supply": None})
        self._looks(True)
        expect(supply.shown()).to_equal(None)
        self._restarts()
        self._looks(False, True)
        expect(supply.shown()).to_equal(None)
        expect(len(self.told)).to_equal(1)

        self._next_print()
        self._looks(True)
        expect(self._shown()["file"]).to_equal("b.ctb")

    def test_what_was_read_of_another_print_changes_nothing(self) -> None:
        for other in ("another", None, 3):
            expect(self._read(other).status_code).to_equal(200)
        self.client.post("/api/supply/seen", json=[])
        expect(self._shown()["times"]).to_equal(1)

    def test_it_stays_where_that_it_was_read_cannot_be_kept(self) -> None:
        with patch.object(state, "write", side_effect=OSError(28, "Full")):
            with self.assertLogs("mariner.server.home_assistant", "ERROR"):
                answer = self._read(self._shown()["id"])
        expect(answer.status_code).to_equal(500)
        expect(answer.get_json()["code"]).to_equal("state_not_written")
        expect(self._shown()["times"]).to_equal(1)
