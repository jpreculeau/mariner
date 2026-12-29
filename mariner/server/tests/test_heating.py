import pathlib
import tempfile
from typing import Any, List
from unittest import TestCase
from unittest.mock import patch

from freezegun import freeze_time
from pyexpect import expect

from mariner.server import heating, home_assistant, state
from mariner.server.heating import Heating
from mariner.server.home_assistant import Event, Problem
from mariner.server.providers.sdcp.history import (
    HistoryStore,
    PrintRecorder,
    TaskStatus,
)
from mariner.server.tests.home_assistant import TOKEN, HomeAssistant
from mariner.tests.logs import expect_warnings, messages

HEATER, TIMER = "switch.heater", "timer.heater"


class HeatingTest(TestCase):
    def setUp(self) -> None:
        self.warned = expect_warnings(
            self, "mariner.server.heating", "mariner.server.state"
        )
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = pathlib.Path(folder.name)
        self.store = HistoryStore(root / "history.json", 10)
        for forget in (state.forget, home_assistant.forget, heating.forget):
            forget()
            self.addCleanup(forget)
        self.follows = {"value": True}
        for replaced in (
            patch("mariner.config.get_state_directory", return_value=str(root / "s")),
            patch(
                "mariner.config.get_follow_enabled",
                side_effect=lambda: self.follows["value"],
            ),
            patch(
                "mariner.server.heating.recorder",
                return_value=PrintRecorder(self.store),
            ),
        ):
            self.enterContext(replaced)
        self.clock = self.enterContext(freeze_time("2026-01-01 12:00:00"))
        self.there = HomeAssistant(self)
        self.there.states[HEATER] = {"state": "on"}
        self.there.states[TIMER] = {"state": "idle"}
        self._set()
        self.heating = Heating()
        # Long enough after the start.
        self.clock.tick(heating.SETTLING_SECS)

    def _set(self, **changes: Any) -> None:
        home_assistant.change(
            {
                "enabled": True,
                "address": self.there.address,
                "token": TOKEN,
                "heater": HEATER,
                "heater_timer": TIMER,
                **changes,
            }
        )

    def _did(self) -> List[str]:
        """What Home Assistant was told to do since this was last asked."""
        did = [path.split("services/")[1] for path, _ in self.there.told()]
        self.there.asked.clear()
        return did

    def _look(self, times: int = 1, file_arrived: bool = False) -> List[str]:
        for _ in range(times):
            self.heating.look(file_arrived)
            self.clock.tick(heating.EVERY_SECS)
        return self._did()

    def _print(self, times: int = 1) -> List[str]:
        """A print under way, seen before each look."""
        did = []
        for _ in range(times):
            self.store.start_task("part.ctb", 100)
            self.store.update_progress("part.ctb", 5, 100)
            did += self._look()
        return did

    def _heater(self) -> Any:
        return self.there.states[HEATER]["state"]

    def test_the_heater_is_switched_off_when_a_print_ends(self) -> None:
        for ended in (TaskStatus.COMPLETED, TaskStatus.STOPPED, TaskStatus.OTHER):
            self.there.states[HEATER] = {"state": "on"}
            expect(self._print()).to_equal(["timer/start"])
            self.store.finish_task(ended)
            # The timer goes once the heater says it is off, not before.
            expect(self._look()).to_equal(["switch/turn_off"])
            expect(self._heater()).to_equal("off")
            expect(self._look()).to_equal(["timer/cancel"])
            expect(self._look(5)).to_equal([])

    def test_what_is_switched_on_by_hand_with_no_print_is_left_alone(self) -> None:
        expect(self._look(5)).to_equal([])
        expect(self.there.asked).to_equal([])

    def test_the_timer_is_started_again_during_the_print(self) -> None:
        self._print()
        self.there.asked.clear()
        expect(self._print(21)).to_equal(["timer/start"] * 2)
        self.clock.tick(heating.RENEWED_EVERY_SECS)
        self.store.update_progress("part.ctb", 5, 100)
        self.heating.look()
        path, body = self.there.told()[0]
        expect(body).to_equal({"entity_id": TIMER, "duration": "00:20:00"})

    def test_the_timer_outlasts_several_failures_to_start_it_again(self) -> None:
        lasts = 60 * heating.TIMER_MINUTES
        expect(lasts >= 3 * heating.RENEWED_EVERY_SECS).to_equal(True)

    def test_a_printer_that_goes_silent_has_it_switched_off(self) -> None:
        self._print()
        expect("switch/turn_off" in self._look(3)).to_equal(False)
        expect("switch/turn_off" in self._look(3)).to_equal(True)
        # Answering again, it is not switched back on.
        expect(self._print(3)).to_equal(["timer/start"])
        expect(self._heater()).to_equal("off")

    def test_it_is_asked_until_it_says_it_is_off_and_somebody_is_told(self) -> None:
        self.there.obeys["/api/services/switch/turn_off"] = None
        self._print()
        self.store.finish_task(TaskStatus.COMPLETED)
        with patch("mariner.server.home_assistant.tell") as tell:
            expect(self._look(3)).to_equal(["switch/turn_off"] * 3)
            expect(tell.called).to_equal(False)
            expect(self._look(7)).to_equal(["switch/turn_off"] * 7)
            tell.assert_called_once_with(Event.HEATER_NOT_OFF, "")
        self.there.states[HEATER] = {"state": "unavailable"}
        expect(self._look()).to_equal(["switch/turn_off"])
        self.there.states[HEATER] = {"state": "off"}
        expect(self._look()).to_equal(["timer/cancel"])

    def test_somebody_is_told_once_when_the_order_itself_fails(self) -> None:
        # As with a plug that Home Assistant cannot reach.
        order = "/api/services/switch/turn_off"
        for fails_from in (0, 3):
            self.there.states[HEATER] = {"state": "on"}
            self._print()
            self.store.finish_task(TaskStatus.COMPLETED)
            self.there.obeys[order] = None
            with patch("mariner.server.home_assistant.tell") as tell:
                for look in range(12):
                    self.there.fails = {order} if look >= fails_from else set()
                    try:
                        self._look()
                    except Problem as problem:
                        expect(problem.code).to_equal("failed")
                tell.assert_called_once_with(Event.HEATER_NOT_OFF, "")
            self.there.states[HEATER] = {"state": "off"}
            self._did()
            expect(self._look()).to_equal(["timer/cancel"])

    def test_another_heater_named_meanwhile_does_not_leave_the_first_on(self) -> None:
        self.there.states["switch.other"] = {"state": "on"}
        self._print()
        self._set(heater="switch.other")
        # Kept with its name: a restart changes nothing to it.
        self.heating = Heating()
        self._did()
        self._print(2)
        expect(self._heater()).to_equal("off")
        expect(self.there.states["switch.other"]["state"]).to_equal("on")
        self._print(8)
        self.store.finish_task(TaskStatus.COMPLETED)
        self._look(2)
        expect(self.there.states["switch.other"]["state"]).to_equal("off")

    def test_another_heater_named_as_the_print_ends_is_switched_off_too(self) -> None:
        self.there.states["switch.other"] = {"state": "on"}
        self._print()
        self._set(heater="switch.other")
        self.store.finish_task(TaskStatus.COMPLETED)
        self._did()
        expect(self._look(4)).to_equal(
            ["switch/turn_off", "switch/turn_off", "timer/cancel"]
        )
        expect(self._heater()).to_equal("off")
        expect(self.there.states["switch.other"]["state"]).to_equal("off")

    def test_a_heater_out_of_order_does_not_hold_up_the_one_in_its_place(self) -> None:
        order = "/api/services/switch/turn_off"
        for fails in (set(), {order}):
            self.there.states[HEATER] = {"state": "unavailable"}
            self.there.states["switch.other"] = {"state": "on"}
            self.there.obeys[order], self.there.fails = None, fails
            self._set(heater=HEATER)
            self._print()
            self.store.finish_task(TaskStatus.COMPLETED)
            self._set(heater="switch.other")
            with patch("mariner.server.home_assistant.tell") as tell:
                for _ in range(4):
                    try:
                        self._look()
                    except Problem as problem:
                        expect(problem.code).to_equal("failed")
                tell.assert_called_once_with(Event.HEATER_NOT_OFF, "")
                self._did()
                # Its own print has its timer, and its own end is seen to.
                expect(self._print(2)).to_equal(["timer/start"])
                self.store.finish_task(TaskStatus.COMPLETED)
                for _ in range(4):
                    try:
                        self._look()
                    except Problem as problem:
                        expect(problem.code).to_equal("failed")
                told = [call.args for call in tell.call_args_list]
                expect(told.count((Event.HEATER_NOT_OFF, ""))).to_equal(2)
            self.there.obeys[order], self.there.fails = "off", set()
            self._look(2)
            expect(self.there.states["switch.other"]["state"]).to_equal("off")

    def test_a_heater_replaced_after_somebody_was_told_is_let_go(self) -> None:
        self.there.obeys["/api/services/switch/turn_off"] = None
        self.there.states["switch.other"] = {"state": "on"}
        self._print()
        self.store.finish_task(TaskStatus.COMPLETED)
        self._look(20)
        self._set(heater="switch.other")
        self._look()
        self.there.obeys["/api/services/switch/turn_off"] = "off"
        expect(self._print(2)).to_equal(["timer/start"])
        self.store.finish_task(TaskStatus.COMPLETED)
        self._look()
        expect(self.there.states["switch.other"]["state"]).to_equal("off")

    def test_a_heater_renamed_that_does_not_obey_is_told_of(self) -> None:
        self.there.obeys["/api/services/switch/turn_off"] = None
        self._print()
        self.store.finish_task(TaskStatus.COMPLETED)
        with patch("mariner.server.home_assistant.tell") as tell:
            self._look(5)
            expect(tell.call_count).to_equal(1)
            self.there.states["switch.renamed"] = self.there.states.pop(HEATER)
            self._set(heater="switch.renamed")
            self._look(6)
            expect(tell.call_count).to_equal(2)

    def test_a_heater_that_changed_name_is_switched_off_under_the_new(self) -> None:
        self._print()
        self.store.finish_task(TaskStatus.COMPLETED)
        self.there.states["switch.renamed"] = self.there.states.pop(HEATER)
        self._set(heater="switch.renamed")
        self._look(4)
        expect(self.there.states["switch.renamed"]["state"]).to_equal("off")
        expect(self._look(5)).to_equal([])

    def test_somebody_is_told_of_a_heater_that_is_no_longer_known(self) -> None:
        self._print()
        self.store.finish_task(TaskStatus.COMPLETED)
        del self.there.states[HEATER]
        with patch("mariner.server.home_assistant.tell") as tell:
            self._look(8)
        tell.assert_called_once_with(Event.HEATER_NOT_OFF, "")
        expect(home_assistant._last and home_assistant._last["problem"]).to_equal(
            "unknown_target"
        )

    def test_a_trouble_that_is_over_is_no_longer_shown(self) -> None:
        def shown() -> Any:
            return home_assistant._last and home_assistant._last["problem"]

        home_assistant.note("heater", "unreachable")
        self._print()
        expect(shown()).to_equal(None)
        self.store.finish_task(TaskStatus.COMPLETED)
        for problem, stays in (("unreachable", None), ("no_timer", "no_timer")):
            self._look()
            home_assistant.note("heater", problem)
            self._look()
            expect(shown()).to_equal(stays)
            self._print()
            expect(shown()).to_equal(None)
            self.store.finish_task(TaskStatus.COMPLETED)
        # What went wrong with a message is not its to clear.
        home_assistant._last = {"at": 1, "problem": "failed"}
        home_assistant.clear_note("heater")
        expect(shown()).to_equal("failed")

    def test_a_wait_does_not_outlive_the_link(self) -> None:
        self._set(heat_on_file=True)
        self._look(file_arrived=True)
        self._set(enabled=False)
        self._look()
        self._set()
        self._did()
        expect(self._look(3)).to_equal([])

    def test_home_assistant_out_of_reach_is_asked_again(self) -> None:
        self._print()
        self.store.finish_task(TaskStatus.COMPLETED)
        self.there.instead = (503, {})
        for _ in range(3):
            with self.assertRaises(Problem):
                self._look()
        self._did()
        self.there.instead = None
        expect(self._look(2)).to_equal(["switch/turn_off", "timer/cancel"])

    def test_another_print_begun_meanwhile_keeps_it(self) -> None:
        self.there.obeys["/api/services/switch/turn_off"] = None
        self._print()
        self.store.finish_task(TaskStatus.COMPLETED)
        self._look(2)
        expect("switch/turn_off" in self._print(3)).to_equal(False)
        # Its own end is asked for anew, whatever was asked before.
        self.there.states[HEATER] = {"state": "off"}
        self.store.finish_task(TaskStatus.COMPLETED)
        expect(self._look()).to_equal(["switch/turn_off"])

    def test_a_file_switches_nothing_on_unless_asked_for(self) -> None:
        expect(self._look(file_arrived=True)).to_equal([])

    def test_a_file_switches_it_on_until_the_wait_is_over(self) -> None:
        self.there.states[HEATER] = {"state": "off"}
        self._set(heat_on_file=True, heat_wait_minutes=10)
        # The timer first: nothing is on without it.
        expect(self._look(file_arrived=True)).to_equal(
            ["timer/start", "switch/turn_on"]
        )
        expect(self._heater()).to_equal("on")
        expect(self._look(19)).to_equal(["timer/start"])
        expect(self._look(2)).to_equal(["switch/turn_off", "timer/cancel"])
        expect(self._heater()).to_equal("off")

    def test_the_wait_ends_with_the_choice_that_began_it(self) -> None:
        self._set(heat_on_file=True)
        self._look(file_arrived=True)
        self._set(heat_on_file=False)
        expect(self._look(2)).to_equal(["switch/turn_off", "timer/cancel"])
        # Nor is it switched on by what is left of the tries.
        self._set(heat_on_file=True)
        self.there.fails = {"/api/services/switch/turn_on"}
        with self.assertRaises(Problem):
            self._look(file_arrived=True)
        self.there.fails = set()
        self._set(heat_on_file=False)
        self._did()
        expect(self._look(2)).to_equal(["switch/turn_off", "timer/cancel"])

    def test_a_print_ends_the_wait_and_its_end_switches_it_off(self) -> None:
        self._set(heat_on_file=True)
        self._look(file_arrived=True)
        self._print(2)
        self.store.finish_task(TaskStatus.STOPPED)
        expect(self._look()).to_equal(["switch/turn_off"])

    def test_a_file_that_arrives_during_a_print_changes_nothing(self) -> None:
        self._set(heat_on_file=True)
        self._print()
        self.store.update_progress("part.ctb", 6, 100)
        expect(self._look(file_arrived=True)).to_equal([])
        self.store.finish_task(TaskStatus.COMPLETED)
        expect(self._look()).to_equal(["switch/turn_off"])

    def test_it_stays_on_while_the_file_goes_to_the_printer(self) -> None:
        self._set(heat_on_file=True, heat_wait_minutes=5)
        self._look(file_arrived=True)
        with patch(
            "mariner.server.sending.path_under_way", return_value=pathlib.Path("a")
        ):
            expect("switch/turn_off" in self._look(20)).to_equal(False)
        # It never began: no longer than that.
        expect("switch/turn_off" in self._look(5)).to_equal(True)

    def test_one_that_is_on_although_the_order_failed_has_its_limit(self) -> None:
        self._set(heat_on_file=True, heat_wait_minutes=10)
        self.there.fails = {"/api/services/switch/turn_on"}
        for arrived in (True, False, False):
            with self.assertRaises(Problem):
                self._look(file_arrived=arrived)
        expect(self._did()).to_equal(["timer/start", "switch/turn_on"] * 3)
        self.there.states[HEATER] = {"state": "on"}
        # Wanted, and on: left alone until the wait is over.
        expect(self._look(19)).to_equal(["timer/start"])
        expect(self._look(3)).to_equal(["switch/turn_off", "timer/cancel"])
        expect(self._heater()).to_equal("off")

    def test_nothing_is_switched_on_without_the_timer_running(self) -> None:
        self.there.states[HEATER] = {"state": "off"}
        self._set(heat_on_file=True)
        self.there.obeys["/api/services/timer/start"] = None
        with self.assertRaises(Problem) as raised:
            self._look(file_arrived=True)
        expect(raised.exception.code).to_equal("no_timer")
        for _ in range(2):
            with self.assertRaises(Problem):
                self._look()
        expect(self._did()).to_equal(["timer/start"] * 3)
        # Given up, and switched off in case it was on all the same.
        expect(self._look(2)).to_equal(["switch/turn_off", "timer/cancel"])

    def test_nothing_is_switched_on_that_the_next_start_would_not_know_of(self) -> None:
        self._set(heat_on_file=True)
        with patch("mariner.server.state.write", side_effect=OSError(28, "full")):
            with self.assertRaises(Problem):
                self._look(file_arrived=True)
        expect(self._did()).to_equal([])

    def test_after_a_restart_it_is_switched_off_once_no_print_is_seen(self) -> None:
        self._set(heat_on_file=True)
        self._look(file_arrived=True)
        self.heating = Heating()
        expect(self._look(6)).to_equal([])
        expect(self._look(2)).to_equal(["switch/turn_off", "timer/cancel"])
        self.heating = Heating()
        expect(self._look(10)).to_equal([])

    def test_after_a_restart_a_print_under_way_keeps_it(self) -> None:
        self._print()
        self.clock.tick(600)
        self.heating = Heating()
        self._look(2)
        expect("switch/turn_off" in self._print(8)).to_equal(False)

    def test_nothing_is_done_without_a_heater_or_the_following_of_prints(self) -> None:
        self._set(heat_on_file=True)
        self._print()
        self._did()
        self.follows["value"] = False
        expect(self._look(2, file_arrived=True)).to_equal([])
        self.follows["value"] = True
        self._set(enabled=False)
        expect(self._look(2, file_arrived=True)).to_equal([])
        self._set(heater="")
        expect(self._look(2, file_arrived=True)).to_equal([])

    def test_a_print_nobody_follows_is_not_looked_after(self) -> None:
        self.follows["value"] = False
        expect(self._print(2)).to_equal([])

    def test_what_was_in_use_is_forgotten_with_the_heater(self) -> None:
        self._print()
        self._set(heater="")
        self._look()
        self.store.finish_task(TaskStatus.COMPLETED)
        # Named again later, it is not switched off for that old print.
        self._set()
        self._did()
        expect(self._look(5)).to_equal([])

    def _drips(self, minutes: int = 5) -> List[str]:
        self.heating.drips(home_assistant.set_up(), minutes)
        return self._did()

    def test_it_is_on_while_a_print_drips_and_off_after(self) -> None:
        self.there.states[HEATER] = {"state": "off"}
        # Its timer first.
        expect(self._drips()).to_equal(["timer/start", "switch/turn_on"])
        expect(self.heating.goes_off()).to_equal((None, 300.0))
        expect("switch/turn_off" in self._look(10)).to_equal(False)
        self.heating.drips_no_more()
        expect(self._look()).to_equal(["switch/turn_off"])

    def test_put_off_for_a_print_that_is_given_up(self) -> None:
        def goes_off_in() -> float:
            return round((self.heating.goes_off()[1] or 0) / 60)

        held = home_assistant.set_up()
        self.heating.stays_on(90)
        self.heating.stays_on_no_more()
        expect(self.heating.goes_off()).to_equal((None, None))
        self.heating.switch_on(held)
        for minutes in (90, 100, 95):
            self.heating.stays_on(minutes)
        expect(goes_off_in()).to_equal(100)
        self.heating.stays_on_no_more()
        expect(goes_off_in()).to_equal(60)
        # Asked for again meanwhile, it is on for as long as that says.
        self.heating.stays_on(90)
        self.heating.switch_on(held)
        self.heating.stays_on_no_more()
        expect(goes_off_in()).to_equal(60)

    def test_it_goes_off_by_itself_if_nobody_says_that_it_is_over(self) -> None:
        self._drips(minutes=2)
        expect("switch/turn_off" in self._look(4)).to_equal(False)
        expect(self._look()).to_equal(["switch/turn_off"])

    def test_it_stays_on_from_the_print_to_what_drips(self) -> None:
        self._print()
        self.store.finish_task(TaskStatus.COMPLETED)
        self._drips(minutes=10)
        expect("switch/turn_off" in self._look(19)).to_equal(False)
        expect("switch/turn_off" in self._look(2)).to_equal(True)

    def test_what_else_it_is_wanted_for_goes_on(self) -> None:
        self.heating.switch_on(home_assistant.set_up())
        self._drips(minutes=1)
        self.heating.drips_no_more()
        expect("switch/turn_off" in self._look(20)).to_equal(False)
        # A print begun meanwhile, on the printer's own screen.
        self._drips(minutes=1)
        self._print(4)
        expect(self._heater()).to_equal("on")
        expect(self.heating.goes_off()).to_equal(("print", None))

    def test_somebody_who_switches_it_off_has_the_last_word(self) -> None:
        self._drips()
        self.heating.switch_off(home_assistant.set_up())
        self._did()
        expect(self._look(5)).to_equal(["timer/cancel"])
        expect(self._heater()).to_equal("off")

    def test_it_is_not_on_for_what_drips_without_its_timer(self) -> None:
        self.there.states[HEATER] = {"state": "off"}
        self.there.obeys["/api/services/timer/start"] = None
        with patch("mariner.server.heating._the") as the:
            the.held.return_value.__enter__.return_value = self.heating
            expect(heating.drips(5, lambda: False)).to_equal(False)
        expect(self._did()).to_equal(["timer/start"])
        expect(self.heating.goes_off()).to_equal((None, None))
        self.warned.clear()

    def test_what_it_was_wanted_for_before_goes_on_if_that_fails(self) -> None:
        self.heating.switch_on(home_assistant.set_up())
        self.there.states[TIMER] = {"state": "idle"}
        self.there.obeys["/api/services/timer/start"] = None
        with self.assertRaises(home_assistant.Problem):
            self._drips(minutes=1)
        self.there.obeys["/api/services/timer/start"] = "active"
        self._did()
        expect(self.heating.is_wanted()).to_equal(True)
        expect("switch/turn_off" in self._look(20)).to_equal(False)

    def test_it_is_left_alone_with_the_link_switched_off(self) -> None:
        # Nothing would have it switched off after.
        self._set(enabled=False)
        with self.assertRaises(home_assistant.Problem):
            self._drips()
        expect(self._did()).to_equal([])

    def test_it_is_left_alone_if_the_plate_was_stopped_meanwhile(self) -> None:
        with patch("mariner.server.heating._the") as the:
            the.held.return_value.__enter__.return_value = self.heating
            expect(heating.drips(5, lambda: True)).to_equal(False)
        expect(self._did()).to_equal([])

    def test_it_is_wanted_no_more_once_that_is_over(self) -> None:
        self._drips()
        expect(self.heating.is_wanted()).to_equal(True)
        self.heating.drips_no_more()
        # Before any look: or it would be left on for whoever comes next.
        expect(self.heating.is_wanted()).to_equal(False)
        self.heating.switch_on(home_assistant.set_up())
        expect(self.heating.is_wanted()).to_equal(True)
        self._drips()
        self.heating.drips_no_more()
        expect(self.heating.is_wanted()).to_equal(True)

    def test_a_file_received_wakes_it(self) -> None:
        home_assistant.tell(Event.FILE_RECEIVED, "part.ctb")
        expect(home_assistant.file_arrived.is_set()).to_equal(False)
        with patch("threading.Thread"):
            home_assistant.start()
        home_assistant.tell(Event.PRINT_STARTED, "part.ctb")
        expect(home_assistant.file_arrived.is_set()).to_equal(False)
        home_assistant.tell(Event.FILE_RECEIVED, "part.ctb")
        expect(home_assistant.file_arrived.is_set()).to_equal(True)

    def test_a_failure_does_not_end_it_and_is_said_once(self) -> None:
        looks: List[bool] = []

        def look(_: Heating, file_arrived: bool) -> None:
            looks.append(file_arrived)
            if len(looks) == 6:
                raise SystemExit
            if len(looks) == 3:
                return
            raise Problem("no_timer") if len(looks) < 5 else ValueError("a token")

        home_assistant.file_arrived.set()
        with patch.object(Heating, "look", look), patch(
            "mariner.server.heating.EVERY_SECS", 0.001
        ):
            with self.assertRaises(SystemExit):
                heating._look_for_ever()
        expect(looks).to_equal([True] + [False] * 5)
        said = messages(self.warned)
        # Once for as long as it lasts, and again when it comes back.
        kinds = [words.rsplit(" ", 1)[-1] for words in said]
        expect(kinds).to_equal(["no_timer", "no_timer", "ValueError"])
        expect(home_assistant._last and home_assistant._last["problem"]).to_equal(
            "no_timer"
        )

    def test_it_does_not_keep_mariner_from_stopping(self) -> None:
        with patch("threading.Thread") as thread:
            heating.start()
        expect(thread.call_args.kwargs["daemon"]).to_equal(True)
        thread.return_value.start.assert_called_once_with()
