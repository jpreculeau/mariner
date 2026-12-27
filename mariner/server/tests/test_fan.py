import pathlib
import tempfile
from typing import Any, List, Optional
from unittest import TestCase
from unittest.mock import patch

from freezegun import freeze_time
from pyexpect import expect

from mariner.printer import PrinterState, PrintStatus
from mariner.server import fan, home_assistant, state
from mariner.server.fan import Fan
from mariner.server.heating import Heating
from mariner.server.home_assistant import Event, Problem
from mariner.server.providers.sdcp.history import (
    HistoryStore,
    PrintRecorder,
    TaskStatus,
)
from mariner.server.tests.home_assistant import TOKEN, HomeAssistant
from mariner.tests.logs import expect_warnings, messages

FAN, TIMER = "switch.air", "timer.air"
ON, START = "homeassistant/turn_on", "timer/start"


class FanTest(TestCase):
    def setUp(self) -> None:
        self.warned = expect_warnings(
            self, "mariner.server.fan", "mariner.server.heating"
        )
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = pathlib.Path(folder.name)
        self.store = HistoryStore(root / "history.json", 10)
        for forget in (state.forget, home_assistant.forget, fan.forget):
            forget()
            self.addCleanup(forget)
        self.follows = True
        # None: nothing is remembered, as after a command.
        self.printer: Optional[PrinterState] = PrinterState.IDLE
        recorded = PrintRecorder(self.store)
        for replaced in (
            patch("mariner.config.get_state_directory", return_value=str(root / "s")),
            patch(
                "mariner.config.get_follow_enabled", side_effect=lambda: self.follows
            ),
            patch("mariner.server.fan.recorder", return_value=recorded),
            patch("mariner.server.heating.recorder", return_value=recorded),
            patch("mariner.server.fan.last_known", side_effect=self._last_known),
        ):
            self.enterContext(replaced)
        self.clock = self.enterContext(freeze_time("2026-01-01 12:00:00"))
        self.there = HomeAssistant(self)
        self.there.states[FAN] = {"state": "off"}
        self.there.states[TIMER] = {"state": "idle"}
        self._set()
        self.fan = Fan()

    def _last_known(self) -> Any:
        return None if self.printer is None else (PrintStatus(self.printer), 1.0)

    def _set(self, **changes: Any) -> None:
        home_assistant.change(
            {
                "enabled": True,
                "address": self.there.address,
                "token": TOKEN,
                "fan": FAN,
                "fan_timer": TIMER,
                **changes,
            }
        )

    def _did(self) -> List[str]:
        did = [path.split("services/")[1] for path, _ in self.there.told()]
        self.there.asked.clear()
        return did

    def _look(self, times: int = 1) -> List[str]:
        for _ in range(times):
            self.fan.look()
            self.clock.tick(fan.EVERY_SECS)
        return self._did()

    def _is(self) -> Any:
        return self.there.states[FAN]["state"]

    def test_it_is_on_for_as_long_as_the_printer_answers(self) -> None:
        # The timer first: nothing else would switch the fan off.
        expect(self._look()).to_equal([START, ON])
        expect(self._is()).to_equal("on")
        # Every five minutes, and nothing else.
        expect(self._look(20)).to_equal([START] * 2)

    def test_the_timer_lasts_what_was_asked_and_until_it_is_renewed(self) -> None:
        for minutes, lasts in ((30, "00:35:00"), (5, "00:10:00"), (240, "04:05:00")):
            self._set(fan_minutes=minutes)
            self.fan = Fan()
            self.fan.look()
            expect(self.there.told()[0][1]).to_equal(
                {"entity_id": TIMER, "duration": lasts}
            )
            self.there.asked.clear()

    def test_the_timer_is_left_to_run_out_once_the_printer_is_off(self) -> None:
        self._look()
        self.printer = PrinterState.CLOSED
        # Never switched off from here, nor its timer touched.
        expect(self._look(100)).to_equal([])
        expect(self._is()).to_equal("on")

    def test_nothing_is_done_for_a_printer_that_is_off(self) -> None:
        for unknown in (PrinterState.CLOSED, None):
            self.printer = unknown
            expect(self._look(5)).to_equal([])

    def test_switched_off_by_hand_it_is_left_alone(self) -> None:
        self._look(2)
        self.there.states[FAN] = {"state": "off"}
        expect(ON in self._look(30)).to_equal(False)
        # Nor by a cable that was loose for a moment.
        self.printer = PrinterState.CLOSED
        self._look(3)
        self.printer = PrinterState.IDLE
        expect(ON in self._look(5)).to_equal(False)
        # The printer was off: that is another time.
        self.printer = PrinterState.CLOSED
        self._look(5)
        self.printer = PrinterState.IDLE
        expect(ON in self._look()).to_equal(True)

    def test_each_print_switches_it_on_and_its_end_changes_nothing(self) -> None:
        self._look(2)
        for _ in range(2):
            self.there.states[FAN] = {"state": "off"}
            self.printer = PrinterState.PRINTING
            self.store.start_task("part.ctb", 100)
            expect(ON in self._look()).to_equal(True)
            self._look()
            # Off by hand in the middle of it, it stays off, and a cable
            # loose for a moment does not make it another print.
            self.there.states[FAN] = {"state": "off"}
            self.printer = PrinterState.CLOSED
            self._look(2)
            self.printer = PrinterState.PRINTING
            expect(ON in self._look(5)).to_equal(False)
            self.store.finish_task(TaskStatus.COMPLETED)
            self.printer = PrinterState.IDLE
            expect(ON in self._look(5)).to_equal(False)

    def test_a_print_left_open_is_none_while_the_printer_is_off(self) -> None:
        self.store.start_task("part.ctb", 100)
        self.printer = PrinterState.CLOSED
        expect(self._look(5)).to_equal([])

    def test_the_heater_switches_it_on_whatever_the_printer_does(self) -> None:
        self._look(2)
        self.printer = PrinterState.CLOSED
        self._look(12)
        self.there.states[FAN] = {"state": "off"}
        self.there.states["switch.heater"] = {"state": "off"}
        self.there.states["timer.heater"] = {"state": "idle"}
        self._set(heater="switch.heater", heater_timer="timer.heater")
        self._set(heat_on_file=True)
        Heating().look(file_arrived=True)
        self._did()
        expect(self._look(2)).to_equal([START, ON])

    def test_it_is_asked_three_times_then_somebody_is_told_once(self) -> None:
        self.there.obeys["/api/services/homeassistant/turn_on"] = None
        self.printer = PrinterState.PRINTING
        self.store.start_task("part.ctb", 100)
        with patch("mariner.server.home_assistant.tell") as tell:
            expect(self._look(3).count(ON)).to_equal(3)
            expect(tell.called).to_equal(False)
            expect(self._look(10).count(ON)).to_equal(0)
            tell.assert_called_once_with(Event.FAN_NOT_ON, "")
        expect(messages(self.warned)).to_equal(["The fan does not say that it is on"])

    def test_nobody_is_disturbed_for_a_printer_that_does_nothing(self) -> None:
        self.there.obeys["/api/services/homeassistant/turn_on"] = None
        with patch("mariner.server.home_assistant.tell") as tell:
            self._look(10)
            expect(tell.called).to_equal(False)
            # A print that begins then is another matter.
            self.store.start_task("part.ctb", 100)
            self._look(4)
            told = [call.args for call in tell.call_args_list]
            expect(told.count((Event.FAN_NOT_ON, ""))).to_equal(1)
        messages(self.warned)

    def test_an_order_that_fails_counts_as_one(self) -> None:
        self.there.fails = {"/api/services/homeassistant/turn_on"}
        self.printer = PrinterState.PRINTING
        self.store.start_task("part.ctb", 100)
        with patch("mariner.server.home_assistant.tell") as tell:
            for _ in range(3):
                with self.assertRaises(Problem):
                    self._look()
            self._look(3)
            tell.assert_called_once_with(Event.FAN_NOT_ON, "")
        messages(self.warned)

    def test_without_its_timer_it_is_switched_on_all_the_same(self) -> None:
        # Fumes in the room are worse than a fan that is left on.
        self.there.obeys["/api/services/timer/start"] = None
        for _ in range(2):
            with self.assertRaises(Problem) as raised:
                self._look()
            expect(raised.exception.code).to_equal("no_timer")
        expect(self._is()).to_equal("on")
        # Tried again at each look, and not five minutes later.
        expect(self._did()).to_equal([START, ON, START])
        self.there.obeys["/api/services/timer/start"] = "active"
        expect(self._look(5)).to_equal([START])

    def test_a_timer_that_is_not_there_is_said_as_one(self) -> None:
        del self.there.states[TIMER]
        with self.assertRaises(Problem) as raised:
            self._look()
        expect(raised.exception.code).to_equal("no_timer")

    def test_a_trouble_that_is_over_is_no_longer_shown(self) -> None:
        def shown() -> Any:
            return home_assistant._last and home_assistant._last["problem"]

        home_assistant.note("heater", "no_timer")
        self._look()
        # Not its own to clear.
        expect(shown()).to_equal("no_timer")
        home_assistant.note("fan", "failed")
        self._look(12)
        expect(shown()).to_equal(None)

    def test_the_heater_of_a_print_is_no_reason_of_its_own(self) -> None:
        # Taken to be in use for the length of a print, whether on or not,
        # and noted as such a little after the print began.
        self.printer = PrinterState.PRINTING
        self.store.start_task("part.ctb", 100)
        self._look(2)
        self.fan.switch_off(home_assistant.set_up())
        with patch("mariner.server.heating.is_wanted", return_value=True):
            self._look(3)
        expect(self._is()).to_equal("off")

    def test_another_fan_named_meanwhile_is_switched_on(self) -> None:
        self._look(2)
        self.there.states["fan.other"] = {"state": "off"}
        self._set(fan="fan.other")
        expect(self._look()).to_equal([START, ON])
        expect(self.there.states["fan.other"]["state"]).to_equal("on")

    def test_nothing_is_done_unless_it_is_set_up_and_prints_are_followed(self) -> None:
        self._look(2)
        self.follows = False
        expect(self._look(20)).to_equal([])
        self.follows = True
        self._set(enabled=False)
        expect(self._look(20)).to_equal([])
        self._set(enabled=True, fan="")
        expect(self._look(20)).to_equal([])
        # Set up again, it begins anew.
        self._set()
        self.there.states[FAN] = {"state": "off"}
        expect(self._look()).to_equal([START, ON])

    def test_it_is_looked_after_again_and_again(self) -> None:
        looks: List[int] = []

        def look(_: Fan) -> None:
            looks.append(1)
            if len(looks) == 3:
                raise SystemExit
            raise Problem("no_timer")

        with patch.object(Fan, "look", look), patch(
            "mariner.server.fan.EVERY_SECS", 0.001
        ):
            with self.assertRaises(SystemExit):
                fan._look_for_ever()
        expect(messages(self.warned)).to_equal(["The fan was not seen to: no_timer"])

    def test_it_does_not_keep_mariner_from_stopping(self) -> None:
        with patch("threading.Thread") as thread:
            fan.start()
        expect(thread.call_args.kwargs["daemon"]).to_equal(True)
        thread.return_value.start.assert_called_once_with()
