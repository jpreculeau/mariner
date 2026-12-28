import pathlib
import tempfile
from typing import Any, Dict, List, Optional, cast
from unittest import TestCase
from unittest.mock import patch

from freezegun import freeze_time
from pyexpect import expect

from mariner.printer import PrinterState, PrintStatus
from mariner.server import home_assistant, light, state
from mariner.server.home_assistant import Problem
from mariner.server.light import FINISHED, GO_AND_SEE, PRINTING, Light
from mariner.server.providers.sdcp.history import (
    HistoryStore,
    PrintRecorder,
    TaskStatus,
)
from mariner.server.tests.home_assistant import TOKEN, HomeAssistant

STRIP = "light.strip"


class LightTest(TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = pathlib.Path(folder.name)
        self.store = HistoryStore(root / "history.json", 10)
        for forget in (state.forget, home_assistant.forget):
            forget()
            self.addCleanup(forget)
        self.follows = True
        self.printer: Optional[PrinterState] = PrinterState.IDLE
        self.unseen = 0.0
        recorded = PrintRecorder(self.store)
        for replaced in (
            patch("mariner.config.get_state_directory", return_value=str(root / "s")),
            patch(
                "mariner.config.get_follow_enabled", side_effect=lambda: self.follows
            ),
            patch("mariner.server.light.recorder", return_value=recorded),
            patch("mariner.server.light.last_known", side_effect=self._last_known),
            patch.object(recorded, "unseen_for", side_effect=lambda: self.unseen),
        ):
            self.enterContext(replaced)
        self.clock = self.enterContext(freeze_time("2026-01-01 12:00:00"))
        self.there = HomeAssistant(self)
        self._strip("off")
        self._set()
        self.light = Light()

    def _last_known(self) -> Any:
        return None if self.printer is None else (PrintStatus(self.printer), 1.0)

    def _strip(self, state: Optional[str], **attributes: Any) -> None:
        self.there.states[STRIP] = {
            "state": state,
            "attributes": {"supported_color_modes": ["hs", "white"], **attributes},
        }

    def _set(self, **changes: Any) -> None:
        home_assistant.change(
            {
                "enabled": True,
                "address": self.there.address,
                "token": TOKEN,
                "light": STRIP,
                "light_follows": True,
                **changes,
            }
        )

    def _look(self, times: int = 1) -> List[Any]:
        """What it was told to do meanwhile, without its name."""
        self.there.asked.clear()
        for _ in range(times):
            self.light.look()
            self.clock.tick(light.EVERY_SECS)
        return [
            (
                path.rsplit("/", 1)[1],
                {name: value for name, value in body.items() if name != "entity_id"},
            )
            for path, body in self.there.told()
        ]

    def _colour(self, hue: int) -> Any:
        return ("turn_on", {"hs_color": [hue, 100]})

    def _print(self) -> None:
        self.printer = PrinterState.PRINTING
        self.store.start_task("part.ctb", 100)

    def _end(self, status: int = TaskStatus.COMPLETED) -> None:
        self.printer = PrinterState.IDLE
        self.store.finish_task(status)

    def test_a_whole_print_then_as_it_was(self) -> None:
        expect(self._look(3)).to_equal([])
        # Nothing is asked of Home Assistant while there is nothing to show.
        expect(self.there.asked).to_equal([])
        self._print()
        self.printer = PrinterState.STARTING_PRINT
        expect(self._look(2)).to_equal([self._colour(PRINTING)])
        self.printer = PrinterState.PRINTING
        expect(self._look(5)).to_equal([])
        self.printer = PrinterState.PAUSED
        expect(self._look(5)).to_equal([self._colour(GO_AND_SEE)])
        self.printer = PrinterState.PRINTING
        expect(self._look(5)).to_equal([self._colour(PRINTING)])
        # What it does is not known for a moment: nothing changes.
        for unknown in (None, PrinterState.CLOSED, PrinterState.IDLE):
            self.printer = unknown
            expect(self._look(2)).to_equal([])
        self._end()
        expect(self._look(180)).to_equal([self._colour(FINISHED)])
        expect(self._look(3)).to_equal([("turn_off", {})])
        expect(self._look(3)).to_equal([])

    def test_one_that_was_on_is_given_back_its_light(self) -> None:
        for was, back in (
            (
                {"color_mode": "white", "brightness": 90, "hs_color": [30, 5]},
                {"white": 90},
            ),
            (
                {"color_mode": "hs", "brightness": 40, "hs_color": [240, 60]},
                {"brightness": 40, "hs_color": [240, 60]},
            ),
            (
                {
                    "color_mode": "color_temp",
                    "brightness": 200,
                    "color_temp_kelvin": 2700,
                    "hs_color": [28, 65],
                },
                {"brightness": 200, "color_temp_kelvin": 2700},
            ),
            # A white this warm has the hue of amber.
            (
                {
                    "color_mode": "color_temp",
                    "brightness": 120,
                    "color_temp_kelvin": 2000,
                    "hs_color": [30.6, 94.5],
                },
                {"brightness": 120, "color_temp_kelvin": 2000},
            ),
            ({"color_mode": "hs", "brightness": "x", "hs_color": ["a", 1]}, {}),
        ):
            with self.subTest(was=was):
                self._strip("on", **was)
                self._print()
                self._look(2)
                # Another colour meanwhile: how it was is not read again.
                self.printer = PrinterState.PAUSED
                self._look(2)
                self._end(TaskStatus.OTHER)
                expect(self._look(2)).to_equal([("turn_on", back)])

    def test_changed_by_hand_it_is_left_alone_until_another_print(self) -> None:
        warm = {"color_mode": "color_temp", "hs_color": [30.6, 94.5]}
        for change in (
            {"state": "off"},
            {"state": "on", "hs_color": [240, 100]},
            {"state": "on", **warm},
            {"state": "on", "color_mode": "white", "hs_color": [30, 95]},
            {"state": "on", "hs_color": [50, 100]},
        ):
            with self.subTest(change=change):
                self._print()
                expect(self._look(2)).to_equal([self._colour(PRINTING)])
                self._strip(**cast(Dict[str, Any], change))
                # Seen at once, even as the print changes too.
                self.printer = PrinterState.PAUSED
                expect(self._look(20)).to_equal([])
                self._end()
                expect(self._look(200)).to_equal([])

    def test_a_light_slow_to_say_so_is_waited_for_then_given_up(self) -> None:
        self.there.obeys["/api/services/light/turn_on"] = None
        self._print()
        expect(self._look(light.LOOKS_TO_OBEY)).to_equal([self._colour(PRINTING)])
        self._strip("on", hs_color=[34.5, 92])
        expect(self._look(20)).to_equal([])
        self._end()
        expect(self._look()).to_equal([self._colour(FINISHED)])
        # This one is never taken: left alone, and nothing is given back.
        expect(self._look(300)).to_equal([])

    def test_a_silent_printer_is_to_be_seen_to_for_a_while(self) -> None:
        self._print()
        self._look(2)
        self.printer = PrinterState.CLOSED
        self.unseen = light.SILENT_SECS + 1
        expect(self._look(2)).to_equal([self._colour(GO_AND_SEE)])
        self.unseen = light.END_SHOWN_SECS + 1
        expect(self._look(2)).to_equal([("turn_off", {})])

    def test_a_light_that_makes_its_own_green_is_given_back(self) -> None:
        for made in ([66.4, 74.0], [100.7, 100.0], [135.5, 100.0], [118.0, 75.0]):
            with self.subTest(made=made):
                self._strip("off")
                self._print()
                self._look(2)
                self._end()
                self._look()
                self._strip("on", hs_color=made)
                expect(self._look(200)).to_equal([("turn_off", {})])

    def test_one_that_says_the_same_for_two_colours_is_given_back(self) -> None:
        self._print()
        self._look(2)
        self.printer = PrinterState.PAUSED
        self._look()
        self._strip("on", hs_color=[25.0, 95.0])
        expect(self._look(30)).to_equal([])
        self._end(TaskStatus.OTHER)
        expect(self._look(2)).to_equal([("turn_off", {})])

    def test_a_colour_like_ours_from_before_the_print_is_given_back(self) -> None:
        self._look()
        for hue in (GO_AND_SEE, PRINTING, FINISHED):
            with self.subTest(hue=hue):
                self._strip("on", color_mode="hs", hs_color=[hue, 100], brightness=80)
                self._print()
                self._look(8)
                self._end()
                expect(self._look(200)[-1]).to_equal(
                    ("turn_on", {"brightness": 80, "hs_color": [hue, 100]})
                )

    def test_what_it_says_may_vary_a_little(self) -> None:
        self._print()
        self._look(2)
        self._strip("on", hs_color=[33, 95])
        self._look(2)
        self.printer = PrinterState.PAUSED
        expect(self._look(2)).to_equal([self._colour(GO_AND_SEE)])
        # Paler, of the same hue: somebody did that.
        self._strip("on", hs_color=[0, 60])
        self.printer = PrinterState.PRINTING
        expect(self._look(2)).to_equal([])

    def test_asked_again_for_as_long_as_it_does_not_say_so(self) -> None:
        self.there.fails.add("/api/services/light/turn_on")
        self._print()
        for _ in range(3):
            with self.assertRaises(Problem):
                self._look()
        self.there.fails.clear()
        expect(self._look(5)).to_equal([self._colour(PRINTING)])
        # Known at once, it is seen at once when somebody changes it.
        self._strip("off")
        self.printer = PrinterState.PAUSED
        expect(self._look(5)).to_equal([])

    def test_done_though_it_was_said_to_fail(self) -> None:
        self.there.fails.add("/api/services/light/turn_on")
        for by_hand in (True, False):
            with self.subTest(by_hand=by_hand):
                self._strip("off")
                self._print()
                with self.assertRaises(Problem):
                    self._look()
                self._strip("on", hs_color=[30, 100])
                expect(self._look(3)).to_equal([])
                if by_hand:
                    self._strip("off")
                    expect(self._look(3)).to_equal([])
                self._end(TaskStatus.OTHER)
                expect(self._look(3)).to_equal([] if by_hand else [("turn_off", {})])

    def test_slow_to_leave_a_colour_it_is_not_taken_for_a_change(self) -> None:
        self._print()
        self._look(2)
        self.printer = PrinterState.PAUSED
        self.there.obeys["/api/services/light/turn_on"] = None
        expect(self._look(3)).to_equal([self._colour(GO_AND_SEE)])
        self._strip("on", hs_color=[0, 100])
        self._look(2)
        self.printer = PrinterState.PRINTING
        expect(self._look()).to_equal([self._colour(PRINTING)])

    def test_the_light_named_before_is_given_back(self) -> None:
        other = "light.other"
        self.there.states[other] = {
            "state": "off",
            "attributes": {"supported_color_modes": ["hs"]},
        }
        self._print()
        self._look(2)
        self._set(light=other)
        self._look(2)
        expect(self.there.states[STRIP]["state"]).to_equal("off")
        expect(self.there.states[other]["state"]).to_equal("on")
        self._set(light="", light_follows=False)
        self._look()
        expect(self.there.states[other]["state"]).to_equal("off")
        # One that is no longer there does not stand in the way.
        self._set()
        self._look(2)
        del self.there.states[STRIP]
        self._set(light=other)
        with self.assertLogs("mariner.server.light", "WARNING"):
            self._look()
        expect(self.there.states[other]["state"]).to_equal("on")
        # Nothing is asked once the link is off.
        self._set(enabled=False)
        self._look()
        expect(self.there.asked).to_equal([])

    def test_what_went_wrong_is_no_longer_said_once_it_works(self) -> None:
        self._print()
        light._look(self.light)
        home_assistant.note("light", "failed")
        light._look(self.light)
        expect(home_assistant._last).to_equal(None)

    def test_a_short_silence_changes_nothing(self) -> None:
        self._print()
        self._look(2)
        self.printer = PrinterState.CLOSED
        self.unseen = light.SILENT_SECS - 1
        expect(self._look(2)).to_equal([])

    def test_a_printer_silent_from_the_start_lights_nothing(self) -> None:
        self._print()
        self.printer = PrinterState.CLOSED
        self.unseen = light.SILENT_SECS + 1
        expect(self._look(3)).to_equal([])

    def test_a_red_said_a_little_otherwise_is_still_that_red(self) -> None:
        self._print()
        self.printer = PrinterState.PAUSED
        self._look()
        self._strip("on", hs_color=[355.0, 97.0])
        self._look(2 * light.LOOKS_TO_OBEY)
        self.printer = PrinterState.PRINTING
        expect(self._look()).to_equal([self._colour(PRINTING)])

    def test_a_print_stopped_is_to_be_seen_to(self) -> None:
        self._print()
        self._look(2)
        self._end(TaskStatus.STOPPED)
        expect(self._look(2)).to_equal([self._colour(GO_AND_SEE)])

    def test_mariner_started_again(self) -> None:
        self._print()
        self._look(2)
        self.light = Light()
        # Its own colour is not taken for how the light was.
        expect(self._look(2)).to_equal([self._colour(PRINTING)])
        self._end()
        expect(self._look(200)[-1]).to_equal(("turn_off", {}))
        self._print()
        self._look(2)
        self._end()
        self._look(2)
        self.light = Light()
        # The end of a print it knows nothing of is not shown.
        expect(self._look(2)).to_equal([])

    def test_unticked_or_not_following_it_is_given_back(self) -> None:
        self._print()
        self._look(2)
        self._set(light_follows=False)
        expect(self._look(5)).to_equal([("turn_off", {})])
        self._set(light_follows=True)
        self._look(2)
        self.follows = False
        expect(self._look(5)).to_equal([("turn_off", {})])

    def test_nothing_is_done_without_one_that_takes_colours(self) -> None:
        self._print()
        for state_said, modes in (("off", ["brightness"]), ("unavailable", ["hs"])):
            self._strip(state_said, supported_color_modes=modes)
            expect(self._look(3)).to_equal([])
        self._set(light="", light_follows=False)
        expect(self._look(3)).to_equal([])
        expect(self.there.asked).to_equal([])

    def test_out_of_reach_for_a_while_changes_nothing(self) -> None:
        self._print()
        self._look(2)
        held = self.there.states[STRIP]
        self._strip("unavailable")
        expect(self._look(20)).to_equal([])
        self.there.instead = (502, {})
        with self.assertRaises(Problem):
            self._look()
        self.there.instead = None
        self.there.states[STRIP] = held
        self._end()
        expect(self._look(2)).to_equal([self._colour(FINISHED)])

    def test_how_it_was_is_kept_when_the_first_colour_fails(self) -> None:
        self._strip("on", color_mode="white", brightness=90)
        self._print()
        self.there.fails.add("/api/services/light/turn_on")
        with self.assertRaises(Problem):
            self._look()
        self.there.fails.clear()
        self._look(2)
        self._end(TaskStatus.OTHER)
        expect(self._look(2)).to_equal([("turn_on", {"white": 90})])

    def test_no_colour_has_blue_in_it(self) -> None:
        for hue in (PRINTING, GO_AND_SEE, FINISHED):
            expect(0 <= hue <= 120).to_equal(True)

    def _in_vat(self, colour: str) -> None:
        self.enterContext(
            patch(
                "mariner.server.resins.in_vat",
                return_value={"name": "Any", "colour": colour},
            )
        )

    def test_the_colour_of_the_resin_while_it_prints_alone(self) -> None:
        self._set(light_resin=True)
        self._in_vat("#ffee00")
        self._print()
        expect(self._look(2)).to_equal([self._colour(56)])
        self.printer = PrinterState.PAUSED
        expect(self._look(2)).to_equal([self._colour(GO_AND_SEE)])
        self.printer = PrinterState.PRINTING
        expect(self._look(2)).to_equal([self._colour(56)])
        self._end()
        expect(self._look(2)).to_equal([self._colour(FINISHED)])

    def test_the_colour_of_the_resin_is_known_after_a_restart(self) -> None:
        self._set(light_resin=True)
        self._in_vat("#ffee00")
        self._print()
        self._look(2)
        # Started again, with the print paused meanwhile.
        self.light = Light()
        self.printer = PrinterState.PAUSED
        expect(self._look(2)).to_equal([self._colour(GO_AND_SEE)])
        self._end()
        self._look(183)
        expect(self.there.states[STRIP]["state"]).to_equal("off")

    def test_the_colour_of_the_resin_only_if_ticked(self) -> None:
        self._in_vat("#ffee00")
        self._print()
        expect(self._look(2)).to_equal([self._colour(PRINTING)])

    def test_a_print_that_goes_on_after_a_restart_with_that_colour(self) -> None:
        # Lit by Meepearl before: that is not how it was.
        self._set(light_resin=True)
        self._in_vat("#ffee00")
        self._print()
        self._strip("on", color_mode="hs", hs_color=[56, 100])
        self._look(2)
        self._end()
        self._look(2)
        self.clock.tick(light.END_SHOWN_SECS)
        expect(self._look(2)).to_equal([("turn_off", {})])

    def test_no_colour_hardens_resin_or_says_something_else(self) -> None:
        for colour, hue in (
            ("#ffee00", 56),
            ("#ff8000", 30),
            # Red and green have a meaning here: near them, not them.
            ("#ff0000", 15),
            ("#ff0044", 15),
            ("#00ff00", 90),
            ("#00c8a0", 90),
            # Blue, violet, pink; then white, grey and black.
            ("#0000ff", PRINTING),
            ("#00ffff", PRINTING),
            ("#8000ff", PRINTING),
            ("#ff00ff", PRINTING),
            ("#ffffff", PRINTING),
            ("#808080", PRINTING),
            ("#000000", PRINTING),
            ("#200000", PRINTING),
        ):
            expect((colour, light._hue_of(colour))).to_equal((colour, hue))
