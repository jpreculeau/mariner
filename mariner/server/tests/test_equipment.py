import pathlib
import tempfile
import threading
from typing import Any, Dict, List, Optional
from unittest import TestCase
from unittest.mock import patch

from freezegun import freeze_time
from pyexpect import expect

from mariner.printer import PrinterState, PrintStatus
from mariner.server import equipment, fan, heating, home_assistant, state
from mariner.server.app import app
from mariner.server.providers.sdcp.history import (
    HistoryStore,
    PrintRecorder,
    TaskStatus,
)
from mariner.server.tests.home_assistant import TOKEN, HomeAssistant
from mariner.tests.logs import expect_warnings, messages

HEATER, HEATER_TIMER = "switch.heater", "timer.heater"
FAN, FAN_TIMER = "fan.air", "timer.air"
AWAY = {"REMOTE_ADDR": "203.0.113.7"}


class EquipmentTest(TestCase):
    def setUp(self) -> None:
        self.warned = expect_warnings(
            self,
            "mariner.server.equipment",
            "mariner.server.fan",
            "mariner.server.heating",
        )
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = pathlib.Path(folder.name)
        self.store = HistoryStore(root / "history.json", 10)
        recorded = PrintRecorder(self.store)
        for forget in (
            state.forget,
            home_assistant.forget,
            heating.forget,
            fan.forget,
            equipment.forget,
        ):
            forget()
            self.addCleanup(forget)
        self.follows = True
        self.printer = PrinterState.CLOSED
        for replaced in (
            patch("mariner.config.get_state_directory", return_value=str(root / "s")),
            patch(
                "mariner.config.get_follow_enabled", side_effect=lambda: self.follows
            ),
            patch("mariner.server.fan.recorder", return_value=recorded),
            patch("mariner.server.heating.recorder", return_value=recorded),
            patch("mariner.server.equipment.recorder", return_value=recorded),
            patch(
                "mariner.server.fan.last_known",
                side_effect=lambda: (PrintStatus(self.printer), 1.0),
            ),
            patch("mariner.server.auth.let_in", return_value=True),
            patch.dict(app.config, WTF_CSRF_ENABLED=False),
        ):
            self.enterContext(replaced)
        self.clock = self.enterContext(freeze_time("2026-01-01 12:00:00"))
        self.there = HomeAssistant(self)
        for plug in (HEATER, FAN):
            self.there.states[plug] = {"state": "off"}
        for timer in (HEATER_TIMER, FAN_TIMER):
            self.there.states[timer] = {"state": "idle"}
        self._set()
        self.client = app.test_client()

    def _set(self, **changes: Any) -> None:
        home_assistant.change(
            {
                "enabled": True,
                "address": self.there.address,
                "token": TOKEN,
                "heater": HEATER,
                "heater_timer": HEATER_TIMER,
                "fan": FAN,
                "fan_timer": FAN_TIMER,
                **changes,
            }
        )

    def _show(self) -> Dict[str, Any]:
        answer = self.client.get("/api/equipment")
        expect(answer.status_code).to_equal(200)
        said: Dict[str, Any] = answer.get_json()
        return said

    def _switch(
        self, kind: str, on: bool, away: bool = False, **more: Any
    ) -> Dict[str, Any]:
        answer = self.client.post(
            f"/api/equipment/{kind}",
            json={"on": on, **more},
            environ_overrides=AWAY if away else {},
        )
        expect(answer.status_code).to_equal(200)
        said: Dict[str, Any] = answer.get_json()
        return said

    def _did(self) -> List[str]:
        did = [
            f"{path.split('services/')[1]} {body['entity_id']}"
            for path, body in self.there.told()
        ]
        self.there.asked.clear()
        return did

    def _state(self, plug: str) -> Optional[str]:
        said: Optional[str] = self.there.states[plug]["state"]
        return said

    def _look(self, times: int = 1) -> None:
        for _ in range(times):
            heating._look(False)
            fan._look(False)
            self.clock.tick(heating.EVERY_SECS)

    def _printing(self) -> None:
        self.store.start_task("part.ctb", 100)
        self.store.update_progress("part.ctb", 5, 100)
        self.printer = PrinterState.PRINTING

    # -- what is shown

    def test_nothing_is_shown_nor_asked_where_nothing_is_set_up(self) -> None:
        for changes in ({"heater": "", "fan": ""}, {"enabled": False}):
            self._set(**changes)
            expect(self._show()).to_equal(
                {"equipment": [], "temperature": None, "problem": None}
            )
        expect(self.there.asked).to_equal([])

    def test_what_home_assistant_says_is_shown(self) -> None:
        self.there.states[HEATER] = {"state": "on"}
        self.there.states[HEATER_TIMER] = {
            "state": "active",
            "attributes": {"finishes_at": "2026-01-01T12:20:00+00:00"},
        }
        self.there.states[FAN] = {"state": "unavailable"}
        self.there.warm("21.44")
        self._set(sensor="sensor.shed")
        expect(self._show()).to_equal(
            {
                "equipment": [
                    {
                        "id": "heater",
                        "state": "on",
                        "until": None,
                        "off_at": 1767270000,
                    },
                    {"id": "fan", "state": None, "until": None, "off_at": None},
                ],
                "temperature": {"degrees": 21.4, "unit": "°C"},
                "problem": None,
            }
        )

    def test_what_a_timer_says_is_not_taken_on_trust(self) -> None:
        self.there.states[HEATER] = {"state": "on"}
        for said in (
            {"state": "idle"},
            {"state": "active"},
            {"state": "active", "attributes": {"finishes_at": 5}},
            {"state": "active", "attributes": {"finishes_at": "soon"}},
            {"state": "active", "attributes": []},
        ):
            equipment.forget()
            self.there.states[HEATER_TIMER] = said
            expect(self._show()["equipment"][0]["off_at"]).to_equal(None)

    def test_one_answer_serves_every_page_for_a_moment(self) -> None:
        self._show()
        asked = len(self.there.asked)
        self._show()
        expect(len(self.there.asked)).to_equal(asked)
        self.clock.tick(equipment.KEPT_SECS + 0.1)
        self._show()
        expect(len(self.there.asked)).to_equal(2 * asked)

    def test_one_that_is_silent_is_asked_once_and_left_in_peace(self) -> None:
        self.there.instead = (401, {})
        for _ in range(3):
            shown = self._show()
            expect(shown["problem"]).to_equal("token_refused")
            expect([one["state"] for one in shown["equipment"]]).to_equal([None] * 2)
            self.clock.tick(equipment.KEPT_SECS + 0.1)
        expect(len(self.there.asked)).to_equal(1)
        self.clock.tick(equipment.SILENCE_KEPT_SECS)
        self.there.instead = None
        expect(self._show()["problem"]).to_equal(None)

    def test_a_name_that_is_wrong_does_not_hide_the_rest(self) -> None:
        del self.there.states[HEATER]
        self.there.states[FAN] = {"state": "on"}
        shown = self._show()
        expect(shown["problem"]).to_equal("unknown_target")
        expect([one["state"] for one in shown["equipment"]]).to_equal([None, "on"])

    def test_a_timer_out_of_order_does_not_hide_that_it_is_on(self) -> None:
        self.there.states[HEATER] = {"state": "on"}
        del self.there.states[HEATER_TIMER]
        shown = self._show()
        expect(shown["equipment"][0]["state"]).to_equal("on")
        expect(shown["problem"]).to_equal("unknown_target")

    def test_what_is_answered_to_an_order_is_read_after_it(self) -> None:
        # The page has always asked a moment before.
        self._show()
        answer = self._switch("heater", True)
        expect(answer["now"]["equipment"][0]["state"]).to_equal("on")

    def test_nobody_waits_for_what_somebody_else_is_asking(self) -> None:
        before = self._show()
        self.clock.tick(60)
        with equipment._reading:
            shown: List[Any] = []
            asking = threading.Thread(target=lambda: shown.append(equipment._now()))
            asking.start()
            asking.join(5)
            expect(shown).to_equal([before])

    def test_what_was_set_up_since_is_what_is_shown(self) -> None:
        self._show()
        self._set(fan="")
        expect([one["id"] for one in self._show()["equipment"]]).to_equal(["heater"])

    # -- the heater

    def test_the_heater_goes_on_once_its_timer_runs_and_the_fan_with_it(self) -> None:
        answer = self._switch("heater", True)
        expect(answer["confirm"]).to_equal(None)
        expect(answer["problem"]).to_equal(None)
        # As read since, and not as asked for.
        expect([one["state"] for one in answer["now"]["equipment"]]).to_equal(
            ["on", "on"]
        )
        # An hour for a print to begin.
        expect(answer["now"]["equipment"][0]["off_at"]).to_equal(1767268800 + 3600)
        expect(self._did()).to_equal(
            [
                f"timer/start {HEATER_TIMER}",
                f"switch/turn_on {HEATER}",
                f"timer/start {FAN_TIMER}",
                f"homeassistant/turn_on {FAN}",
            ]
        )

    def test_with_no_print_it_goes_off_after_the_wait(self) -> None:
        # Whether files switch it on or not.
        self._set(heat_wait_minutes=10)
        self._switch("heater", True)
        self._look(19)
        expect(self._state(HEATER)).to_equal("on")
        self._look(3)
        expect(self._state(HEATER)).to_equal("off")

    def test_a_slow_plug_that_goes_on_late_is_left_on_for_the_wait(self) -> None:
        self._set(heat_wait_minutes=5)
        self.there.fails = {"/api/services/switch/turn_on"}
        expect(self._switch("heater", True)["problem"]).to_equal("failed")
        self.there.states[HEATER] = {"state": "on"}
        self._look(8)
        shown = self._show()["equipment"][0]
        expect((shown["state"], shown["off_at"] is None)).to_equal(("on", False))
        self._look(4)
        expect(self._state(HEATER)).to_equal("off")
        # With no timer, it is neither switched on nor waited for.
        self.there.fails = {"/api/services/timer/start"}
        expect(self._switch("heater", True)["problem"]).to_equal("failed")
        expect(self._state(HEATER)).to_equal("off")
        self.there.states[HEATER] = {"state": "on"}
        self._look(2)
        expect(self._state(HEATER)).to_equal("off")

    def test_a_print_keeps_it_on_until_its_end(self) -> None:
        self._set(heat_wait_minutes=5)
        self._switch("heater", True)
        for _ in range(30):
            self._printing()
            self._look()
        expect(self._state(HEATER)).to_equal("on")
        expect(self._show()["equipment"][0]["until"]).to_equal("print")
        self.store.finish_task(TaskStatus.COMPLETED)
        self._look(2)
        expect(self._state(HEATER)).to_equal("off")

    def test_without_its_timer_it_is_not_switched_on(self) -> None:
        self.there.obeys["/api/services/timer/start"] = None
        answer = self._switch("heater", True)
        expect(answer["problem"]).to_equal("no_timer")
        expect(answer["now"]["equipment"][0]["state"]).to_equal("off")
        expect(self._did()).to_equal([f"timer/start {HEATER_TIMER}"])

    def test_it_is_not_switched_on_where_prints_are_not_followed(self) -> None:
        self.follows = False
        expect(self._switch("heater", True)["problem"]).to_equal("not_followed")
        expect(self._did()).to_equal([])
        # Off is always possible.
        self.there.states[HEATER] = {"state": "on"}
        expect(self._switch("heater", False)["problem"]).to_equal(None)
        expect(self._state(HEATER)).to_equal("off")

    def test_it_goes_off_whatever_its_timer_does(self) -> None:
        self._switch("heater", True)
        self.there.fails = {
            "/api/services/timer/start",
            "/api/services/timer/cancel",
        }
        self._did()
        expect(self._switch("heater", False)["problem"]).to_equal(None)
        expect(self._state(HEATER)).to_equal("off")
        expect(self._did()).to_equal([f"switch/turn_off {HEATER}"])

    def test_switched_off_during_a_print_it_stays_off(self) -> None:
        self._printing()
        self._switch("heater", True)
        self._switch("heater", False)
        for _ in range(20):
            self._printing()
            self._look()
        expect(self._state(HEATER)).to_equal("off")
        # And on again if asked.
        self._switch("heater", True)
        self._printing()
        self._look()
        expect(self._state(HEATER)).to_equal("on")

    def test_an_order_that_fails_during_a_print_is_given_again(self) -> None:
        self._printing()
        self._switch("heater", True)
        self.there.fails = {"/api/services/switch/turn_off"}
        expect(self._switch("heater", False)["problem"]).to_equal("failed")
        expect(self._state(HEATER)).to_equal("on")
        # It is not said to stay on until the print is over.
        expect(self._show()["equipment"][0]["until"]).to_equal(None)
        self.there.fails = set()
        for _ in range(3):
            self._printing()
            self._look()
        expect(self._state(HEATER)).to_equal("off")
        # Then no more: somebody may switch it on elsewhere.
        self.there.states[HEATER] = {"state": "on"}
        for _ in range(5):
            self._printing()
            self._look()
        expect(self._state(HEATER)).to_equal("on")

    def test_a_file_that_arrives_before_it_is_off_has_it_warm_again(self) -> None:
        self._set(heat_on_file=True)
        self._switch("heater", True)
        self.there.obeys["/api/services/switch/turn_off"] = None
        self._switch("heater", False)
        self.there.obeys["/api/services/switch/turn_off"] = "off"
        heating._look(True)
        for _ in range(5):
            self._printing()
            self._look()
        expect(self._state(HEATER)).to_equal("on")

    def test_one_switched_on_elsewhere_is_seen_off_from_the_page(self) -> None:
        self.clock.tick(heating.SETTLING_SECS)
        heating._look(False)
        self.clock.tick(heating.SETTLING_SECS)
        self.there.states[HEATER] = {"state": "on"}
        self.there.obeys["/api/services/switch/turn_off"] = None
        self._switch("heater", False)
        self.there.obeys["/api/services/switch/turn_off"] = "off"
        self._look(2)
        expect(self._state(HEATER)).to_equal("off")

    def test_the_heater_it_replaced_is_seen_off_first(self) -> None:
        self._switch("heater", True)
        self.there.states["switch.other"] = {"state": "off"}
        self._set(heater="switch.other")
        expect(self._switch("heater", True)["problem"]).to_equal("failed")
        self._look(3)
        expect(self._state(HEATER)).to_equal("off")
        expect(self._switch("heater", True)["problem"]).to_equal(None)
        expect(self._state("switch.other")).to_equal("on")

    def test_switched_off_while_a_print_is_waited_for_it_stays_off(self) -> None:
        self._set(heat_on_file=True)
        heating._look(True)
        self._switch("heater", False)
        self._look(10)
        expect(self._state(HEATER)).to_equal("off")
        expect(f"timer/cancel {HEATER_TIMER}" in self._did()).to_equal(True)

    def test_switched_off_elsewhere_it_is_not_switched_on_again(self) -> None:
        self._switch("heater", True)
        self.there.states[HEATER] = {"state": "off"}
        self._look(10)
        expect(self._state(HEATER)).to_equal("off")
        self.clock.tick(5)
        expect(self._show()["equipment"][0]["state"]).to_equal("off")

    def test_what_does_not_obey_is_asked_again_and_told_of(self) -> None:
        self._switch("heater", True)
        # Longer than what is waited for after a start.
        self.clock.tick(heating.SETTLING_SECS)
        self.there.obeys["/api/services/switch/turn_off"] = None
        answer = self._switch("heater", False)
        expect(answer["now"]["equipment"][0]["state"]).to_equal("on")
        with patch("mariner.server.home_assistant.tell") as tell:
            self._look(5)
        tell.assert_called_once_with(home_assistant.Event.HEATER_NOT_OFF, "")
        expect(messages(self.warned)).to_equal(
            ["The heater does not say that it is off"]
        )

    # -- the fan

    def test_the_fan_goes_on_and_is_limited(self) -> None:
        answer = self._switch("fan", True)
        expect(answer["problem"]).to_equal(None)
        expect(self._did()).to_equal(
            [f"timer/start {FAN_TIMER}", f"homeassistant/turn_on {FAN}"]
        )

    def test_the_fan_goes_on_without_its_timer_and_that_is_said(self) -> None:
        self.there.obeys["/api/services/timer/start"] = None
        answer = self._switch("fan", True)
        expect(answer["problem"]).to_equal("no_timer")
        expect(answer["now"]["equipment"][1]["state"]).to_equal("on")
        # Not there at all, or Home Assistant in trouble: it comes to the same.
        del self.there.states[FAN_TIMER]
        expect(self._switch("fan", True)["problem"]).to_equal("no_timer")
        self.there.fails = {"/api/services/timer/start"}
        answer = self._switch("fan", True)
        expect(answer["problem"]).to_equal("no_timer")
        expect(answer["now"]["equipment"][1]["state"]).to_equal("on")

    def test_the_fan_switched_off_stays_off(self) -> None:
        self.printer = PrinterState.IDLE
        # Before the first look, and after it.
        for _ in range(2):
            self._switch("fan", True)
            expect(self._switch("fan", False)["confirm"]).to_equal(None)
            self._look(5)
            expect(self._state(FAN)).to_equal("off")

    def test_switching_the_heater_off_does_not_switch_the_fan_on(self) -> None:
        self.clock.tick(heating.SETTLING_SECS)
        self._look()
        # On by hand in Home Assistant: not in use as far as Meepearl goes.
        self.there.states[HEATER] = {"state": "on"}
        self.there.states[FAN] = {"state": "on"}
        self._switch("fan", False, confirmed=True)
        for obeys in (None, "off"):
            self.there.obeys["/api/services/switch/turn_off"] = obeys
            self._switch("heater", False)
            # The fan looks first, or the heater does.
            fan._look(False)
            self._look(2)
            expect(self._state(FAN)).to_equal("off")
        expect(self._state(HEATER)).to_equal("off")

    def test_neither_waits_for_ever_for_the_other(self) -> None:
        with patch("mariner.server.home_assistant._TIMEOUT_SECS", 0.01):
            with heating._the.held():
                expect(self._switch("heater", True)["problem"]).to_equal("no_answer")
        expect(self._did()).to_equal([])
        expect(self._switch("heater", True)["problem"]).to_equal(None)

    def test_a_fan_out_of_order_does_not_keep_the_heater_off(self) -> None:
        self.there.fails = {"/api/services/homeassistant/turn_on"}
        expect(self._switch("heater", True)["problem"]).to_equal(None)
        expect(self._state(HEATER)).to_equal("on")
        expect(messages(self.warned)).to_equal(["The fan was not switched on: failed"])
        self.there.fails = set()
        self._look()
        expect(self._state(FAN)).to_equal("on")

    # -- what is confirmed first

    def test_the_fan_is_not_stopped_by_mistake(self) -> None:
        self.there.states[FAN] = {"state": "on"}
        self.there.states[HEATER] = {"state": "on"}
        expect(self._switch("fan", False)["confirm"]).to_equal("heating")
        self._printing()
        expect(self._switch("fan", False)["confirm"]).to_equal("printing")
        expect(self._did()).to_equal([])
        expect(self._switch("fan", False, confirmed=True)["confirm"]).to_equal(None)
        expect(self._state(FAN)).to_equal("off")

    def test_a_heater_that_says_nothing_may_well_be_on(self) -> None:
        self._switch("heater", True)
        self.there.states[HEATER] = {"state": "unavailable"}
        expect(self._switch("fan", False)["confirm"]).to_equal("heating")
        del self.there.states[HEATER]
        expect(self._switch("fan", False)["confirm"]).to_equal("heating")

    def test_the_heater_is_not_switched_on_from_away_by_mistake(self) -> None:
        for more in ({}, {"confirmed": False}, {"confirmed": "yes"}):
            answer = self._switch("heater", True, away=True, **more)
            expect(answer["confirm"]).to_equal("away")
        expect(self._did()).to_equal([])
        self._switch("heater", True, away=True, confirmed=True)
        expect(self._state(HEATER)).to_equal("on")
        # Off is never a question.
        answer = self._switch("heater", False, away=True)
        expect(answer["confirm"]).to_equal(None)
        expect(self._state(HEATER)).to_equal("off")

    # -- the light

    def test_the_light_is_switched_and_shown_without_a_question(self) -> None:
        self.there.states["light.strip"] = {"state": "off"}
        self._set(light="light.strip")
        self._printing()
        for on, said in ((True, "on"), (False, "off")):
            answer = self._switch("light", on, away=True)
            expect((answer["confirm"], answer["problem"])).to_equal((None, None))
            expect(answer["now"]["equipment"][-1]).to_equal(
                {"id": "light", "state": said, "until": None, "off_at": None}
            )

    # -- what is refused

    def test_only_what_is_set_up_can_be_switched(self) -> None:
        self._set(fan="")
        for kind in ("fan", "light", "switch.heater", "light.kitchen", "lamp"):
            answer = self.client.post(f"/api/equipment/{kind}", json={"on": True})
            expect(answer.status_code).to_equal(404)
        self._set(enabled=False)
        answer = self.client.post("/api/equipment/heater", json={"on": True})
        expect(answer.get_json()["code"]).to_equal("equipment_not_set_up")
        expect(self.there.asked).to_equal([])

    def test_on_or_off_is_to_be_said(self) -> None:
        for body in ({}, {"on": "yes"}, {"on": 1}, {"on": None}, [], "on"):
            answer = self.client.post("/api/equipment/heater", json=body)
            expect(answer.status_code).to_equal(400)
            expect(answer.get_json()["code"]).to_equal("equipment_not_valid")
        expect(self.there.asked).to_equal([])

    def test_neither_is_for_whoever_has_not_signed_in(self) -> None:
        with patch("mariner.server.auth.let_in", return_value=False):
            for answer in (
                self.client.get("/api/equipment"),
                self.client.post("/api/equipment/heater", json={"on": True}),
            ):
                expect(answer.status_code).to_equal(401)
        expect(self.there.asked).to_equal([])

    def test_what_is_kept_out_of_reach_is_said(self) -> None:
        with patch("mariner.server.state.read", side_effect=OSError(5, "card")):
            with self.assertLogs("mariner.server.home_assistant"):
                expect(self.client.get("/api/equipment").status_code).to_equal(503)

    def test_neither_the_token_nor_a_name_is_told(self) -> None:
        with self.assertLogs("mariner.server.equipment", "INFO") as logged:
            answer = self.client.post("/api/equipment/heater", json={"on": True})
        for told in (answer.get_data(as_text=True), "\n".join(logged.output)):
            for hidden in (TOKEN, HEATER, HEATER_TIMER, FAN):
                expect(hidden in told).to_equal(False)
