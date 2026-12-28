import json
import tempfile
from pathlib import Path
from typing import Any, Callable, Dict, List, Tuple
from unittest import TestCase
from unittest.mock import Mock, patch

from pyexpect import expect

from mariner.server import app as application
from mariner.server import home_assistant, state, upkeep
from mariner.server.providers.sdcp.history import (
    HistoryStore,
    PrintRecorder,
    TaskStatus,
)
from mariner.server.tests.home_assistant import TOKEN, HomeAssistant
from mariner.server.wear import Worn, exposure_of

HOUR = 3600
NOW = 1_800_000_000.0
FAN = "switch.fan"
# Half a minute for each of the 4 first layers, 2 seconds for the others.
EXPOSURE = (2.0, 30.0, 4)


class UpkeepTest(TestCase):
    def setUp(self) -> None:
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        state.forget()
        self.addCleanup(state.forget)
        self.addCleanup(patch.stopall)
        patch(
            "mariner.config.get_state_directory", return_value=f"{self.folder}/s"
        ).start()
        patch.dict(application.app.config, {"WTF_CSRF_ENABLED": False}).start()
        patch("mariner.server.auth.let_in", return_value=True).start()
        self.now = NOW
        for where in ("upkeep", "providers.sdcp.history"):
            patch(
                f"mariner.server.{where}.time.time", side_effect=lambda: self.now
            ).start()
        self._start_again()
        self.there = HomeAssistant(self)
        self.there.entities |= {FAN, "timer.fan"}
        self.profile: Dict[str, Any] = {}
        patch(
            "mariner.config.get_printer_profile", side_effect=lambda: self.profile
        ).start()
        self.client = application.app.test_client()

    def _start_again(self) -> None:
        self.store = HistoryStore(self.folder / "history.json", 5)
        patch(
            "mariner.server.upkeep.recorder", return_value=PrintRecorder(self.store)
        ).start()

    def _set_up_fan(self, fan: str = FAN) -> None:
        home_assistant.change(
            {
                "enabled": True,
                "address": self.there.address,
                "token": TOKEN,
                "fan": fan,
                "fan_timer": "timer.fan",
            }
        )

    def _parts(self) -> Dict[str, Any]:
        said = self.client.get("/api/upkeep").get_json()
        return {one["id"]: one for one in said["parts"]}

    def _say(self, part: str, status: int = 200, **what: Any) -> Any:
        said = self.client.post(f"/api/upkeep/{part}", json=what)
        expect(said.status_code).to_equal(status)
        return said.get_json()

    def _print(
        self, layers: int, status: int = TaskStatus.STOPPED, **more: Any
    ) -> None:
        self.store.start_task("a.ctb", 100)
        self.store.update_progress(
            "a.ctb", layers, 100, exposure=more.get("exposure", EXPOSURE)
        )
        self.now += HOUR
        self.store.finish_task(status, int(self.now))

    # -- the film and the screen ----------------------------------------------

    def test_nothing_is_counted_to_begin_with(self) -> None:
        parts = self._parts()
        expect(list(parts)).to_equal(["film", "screen"])
        expect(parts["film"]).to_equal(
            {
                "id": "film",
                "used": 0,
                "secs": 0,
                "total": 0,
                "unknown": 0,
                "since": None,
                "changed": False,
                "can_undo": False,
                "limit": None,
                "remind_at": None,
                "due": False,
                "while_printing": False,
                "counted_to": None,
            }
        )

    def test_every_layer_counts_those_of_a_print_that_failed_too(self) -> None:
        self._print(10)
        self._print(3, TaskStatus.OTHER)
        self._print(60, TaskStatus.COMPLETED)
        parts = self._parts()
        # One that completed did all of its layers, seen or not.
        expect(parts["film"]["used"]).to_equal(10 + 3 + 100)
        expect(parts["film"]["since"]).to_equal(int(NOW))
        expect(parts["film"]["secs"]).to_equal(3 * HOUR)
        exposed = (4 * 30 + 6 * 2) + 3 * 30 + (4 * 30 + 96 * 2)
        expect(parts["screen"]["used"]).to_equal(exposed)

    def test_the_print_under_way_counts_as_it_goes_and_once(self) -> None:
        self.store.start_task("a.ctb", 100)
        for layer in (5, 9):
            self.store.update_progress("a.ctb", layer, 100, exposure=EXPOSURE)
            expect(self._parts()["film"]["used"]).to_equal(layer)
        self.store.finish_task(TaskStatus.STOPPED)
        expect(self._parts()["film"]["used"]).to_equal(9)

    def test_layers_of_unknown_exposure_are_said(self) -> None:
        self._print(10, exposure=None)
        self._print(10)
        screen = self._parts()["screen"]
        expect((screen["used"], screen["unknown"])).to_equal((132, 10))

    def test_an_exposure_that_is_none_is_not_taken(self) -> None:
        self._print(10, exposure=(1e9, 1e9, 4))
        self._print(10, exposure=(float("nan"), 2.0, 4))
        screen = self._parts()["screen"]
        expect((screen["used"], screen["unknown"])).to_equal((0, 20))

    def test_the_count_outlives_the_history_and_a_restart(self) -> None:
        for _ in range(8):
            self._print(10)
        self._start_again()
        expect(self._parts()["film"]["used"]).to_equal(80)
        expect(self._parts()["film"]["since"]).to_equal(int(NOW))

    def test_it_begins_with_what_the_history_knows(self) -> None:
        self._print(10)
        self._print(20)
        (self.folder / "wear.json").unlink()
        self._start_again()
        film = self._parts()["film"]
        expect((film["used"], film["since"])).to_equal((30, int(NOW)))

    def test_a_print_closed_again_after_a_power_cut_counts_once(self) -> None:
        self.store.start_task("a.ctb", 100)
        self.store.update_progress("a.ctb", 10, 100, exposure=EXPOSURE)
        before = (self.folder / "history.json").read_bytes()
        self.store.finish_task(TaskStatus.STOPPED)
        (self.folder / "history.json").write_bytes(before)
        self._start_again()
        # Nor twice until then.
        expect(self.store.worn()[0].layers).to_equal(10)
        self.store.finish_task(TaskStatus.STOPPED)
        expect(self.store.worn()[0].layers).to_equal(10)
        printed = self.store.printed("a.ctb")
        expect(printed and printed.stopped).to_equal(1)

    def test_a_count_that_cannot_be_read_starts_again_from_the_history(self) -> None:
        self._print(10)
        for damaged in ("{", '{"worn": {"layers": -1}, "since": 1, "last": ""}', "[]"):
            (self.folder / "wear.json").write_text(damaged)
            with patch("mariner.server.wear.logger.warning"):
                self._start_again()
            expect(self._parts()["film"]["used"]).to_equal(10)

    def test_a_count_that_was_lost_does_not_hide_what_is_done_since(self) -> None:
        for _ in range(8):
            self._print(10)
        self._say("film", changed=True)
        self._say("film", limit=30)
        (self.folder / "wear.json").write_text("{")
        with patch("mariner.server.wear.logger.warning"):
            self._start_again()
        # Of the 80 layers, the history has the last 50.
        expect(self._parts()["film"]["used"]).to_equal(0)
        self._print(30)
        film = self._parts()["film"]
        expect((film["used"], film["due"])).to_equal((30, True))

    def test_a_count_out_of_reach_for_now_is_not_lost(self) -> None:
        for _ in range(8):
            self._print(10)
        self._say("film", changed=True)
        read: Callable[[Path], bytes] = Path.read_bytes

        def not_now(path: Path) -> bytes:
            if path.name == "wear.json":
                raise OSError("not now")
            return read(path)

        with patch("pathlib.Path.read_bytes", not_now):
            with patch("mariner.server.wear.logger.warning"):
                self._start_again()
        expect(self._parts()["film"]["used"]).to_equal(0)
        self._start_again()
        self._print(10)
        film = self._parts()["film"]
        expect((film["used"], film["total"])).to_equal((10, 90))

    def test_the_count_is_kept_from_the_first_start_on(self) -> None:
        for _ in range(5):
            self._print(10)
        (self.folder / "wear.json").unlink()
        self._start_again()
        expect((self.folder / "wear.json").exists()).to_equal(True)

    def test_a_correction_that_cannot_be_written_is_tried_again(self) -> None:
        self._print(30)
        self._say("film", changed=True)
        (self.folder / "wear.json").unlink()
        (self.folder / "history.json").unlink()
        self._start_again()
        with patch("mariner.server.state.write", side_effect=OSError("full")):
            with self.assertLogs("mariner.server.upkeep", "WARNING"):
                expect(self._parts()["film"]["used"]).to_equal(0)
        self._parts()
        self._print(5)
        expect(self._parts()["film"]["used"]).to_equal(5)

    def test_changed_starts_from_nothing_and_can_be_taken_back(self) -> None:
        self._print(30)
        self._say("film", limit=40)
        self.now += HOUR
        changed = {one["id"]: one for one in self._say("film", changed=True)["parts"]}
        film = changed["film"]
        expect((film["used"], film["total"], film["secs"])).to_equal((0, 30, 0))
        expect((film["changed"], film["can_undo"])).to_equal((True, True))
        expect(film["since"]).to_equal(int(self.now))
        # Of the film alone.
        expect(changed["screen"]["used"]).to_equal(4 * 30 + 26 * 2)
        self._print(5)
        expect(self._parts()["film"]["used"]).to_equal(5)
        self._say("film", undo=True)
        film = self._parts()["film"]
        expect((film["used"], film["changed"], film["can_undo"])).to_equal(
            (35, False, False)
        )
        expect((film["since"], film["limit"])).to_equal((int(NOW), 40))
        # Nothing is left to take back.
        self._say("film", undo=True)
        expect(self._parts()["film"]["used"]).to_equal(35)

    def test_changed_in_the_middle_of_a_print(self) -> None:
        self.store.start_task("a.ctb", 100)
        self.store.update_progress("a.ctb", 10, 100, exposure=EXPOSURE)
        self._say("film", changed=True)
        self.store.update_progress("a.ctb", 12, 100, exposure=EXPOSURE)
        self.store.finish_task(TaskStatus.STOPPED)
        expect(self._parts()["film"]["used"]).to_equal(2)

    def test_due_from_the_limit_on(self) -> None:
        self._print(30)
        for limit, due in ((31, False), (30, True), (None, False)):
            self._say("film", limit=limit)
            expect(self._parts()["film"]["due"]).to_equal(due)
        # In hours for the screen.
        self._say("screen", limit=1)
        expect(self._parts()["screen"]["due"]).to_equal(False)
        self._print(30, exposure=(120.0, 120.0, 0))
        expect(self._parts()["screen"]["due"]).to_equal(True)

    def test_what_is_still_good_is_reminded_of_a_little_later(self) -> None:
        self._print(30)
        self._say("film", limit=30)
        film = self._parts()["film"]
        expect((film["due"], film["remind_at"])).to_equal((True, 30))
        self._say("film", good=True)
        film = self._parts()["film"]
        # A tenth more of what was asked for; nothing else changes.
        expect((film["due"], film["remind_at"])).to_equal((False, 33))
        expect((film["used"], film["limit"], film["changed"])).to_equal((30, 30, False))
        # Said again before it is due, it puts nothing off.
        self._say("film", good=True)
        expect(self._parts()["film"]["remind_at"]).to_equal(33)
        self._start_again()
        self._print(3)
        expect(self._parts()["film"]["due"]).to_equal(True)
        self._say("film", good=True)
        expect(self._parts()["film"]["remind_at"]).to_equal(36)

    def test_what_was_put_off_goes_with_the_part_and_with_the_number(self) -> None:
        self._print(30)
        for then in ({"changed": True}, {"limit": 20}):
            self._say("film", limit=20)
            if self._parts()["film"]["due"]:
                self._say("film", good=True)
            self._say("film", **then)
            expect(self._parts()["film"]["remind_at"]).to_equal(20)
            self._say("film", undo=True)

    def test_what_was_put_off_comes_back_with_the_part(self) -> None:
        self._print(30)
        self._say("film", limit=30)
        self._say("film", good=True)
        self._say("film", changed=True)
        self._say("film", undo=True)
        film = self._parts()["film"]
        expect((film["due"], film["remind_at"])).to_equal((False, 33))
        # Not after another number was set meanwhile.
        self._say("film", changed=True)
        self._say("film", limit=20)
        self._say("film", undo=True)
        expect(self._parts()["film"]["remind_at"]).to_equal(20)

    def test_it_is_put_off_in_hours_for_the_screen(self) -> None:
        self._say("screen", limit=1)
        self._print(30, exposure=(120.0, 120.0, 0))
        self._say("screen", good=True)
        screen = self._parts()["screen"]
        expect((screen["used"], screen["remind_at"])).to_equal((3600, 3960))

    def test_what_makes_no_sense_changes_nothing(self) -> None:
        self._say("film", limit=40)
        for wrong in (
            {},
            {"limit": 0},
            {"limit": True},
            {"limit": 1.5},
            {"limit": 10_000_001},
            {"changed": False},
            {"undo": 1},
            {"good": False},
            {"good": True, "changed": True},
            {"other": True},
            {"limit": 5, "changed": True},
        ):
            said = self.client.post("/api/upkeep/film", json=wrong)
            expect(said.status_code).to_equal(400)
            expect(said.get_json()["code"]).to_equal("upkeep_not_valid")
        expect(self.client.post("/api/upkeep/film", json=[1]).status_code).to_equal(400)
        expect(self._parts()["film"]["limit"]).to_equal(40)
        for part in ("filter", "lamp"):
            expect(self._say(part, 404, changed=True)["code"]).to_equal(
                "upkeep_not_found"
            )

    def test_without_a_history_nothing_is_followed(self) -> None:
        with patch("mariner.server.upkeep.recorder", return_value=None):
            expect(self._parts()).to_equal({})
            self._say("film", 404, changed=True)

    def test_what_is_kept_and_cannot_be_read(self) -> None:
        self._say("film", limit=40)
        kept = Path(state.directory()) / "upkeep.json"
        good = json.loads(kept.read_text())
        for damaged in (
            "[",
            "[]",
            json.dumps({**good, "fan_secs": -1}),
            json.dumps({**good, "fan_to": "x"}),
            json.dumps({**good, "parts": {}}),
            json.dumps({k: v for k, v in good.items() if k != "fan_to"}),
            json.dumps(
                {
                    **good,
                    "parts": {
                        **good["parts"],
                        "film": {**good["parts"]["film"], "good_until": "x"},
                    },
                }
            ),
        ):
            kept.write_text(damaged)
            with self.assertLogs("mariner.server.upkeep", "WARNING"):
                expect(self._parts()["film"]["limit"]).to_equal(None)

    def test_what_cannot_be_written_is_said(self) -> None:
        with patch("mariner.server.state.write", side_effect=OSError("full")):
            with self.assertLogs("mariner", "ERROR"):
                said = self._say("film", 500, changed=True)
        expect(said["code"]).to_equal("state_not_written")

    # -- the filter --------------------------------------------------------------

    def _count(self, hours: float = 0) -> Any:
        self.now += hours * HOUR
        upkeep.count_fan()
        return self._parts()["filter"]

    def test_the_fan_is_counted_as_home_assistant_saw_it(self) -> None:
        self._set_up_fan()
        begins = self.now - 60
        self.there.past[FAN] = [(begins - 9 * HOUR, "on"), (begins + HOUR, "off")]
        # What it did before is not known of this filter.
        expect(self._count()["used"]).to_equal(0)
        found = self._count(3)
        expect((found["used"], found["unknown"])).to_equal((HOUR, 0))
        expect(found["since"]).to_equal(int(begins))
        # Asked again: not counted twice.
        expect(self._count()["used"]).to_equal(HOUR)
        # Switched on by hand while Meepearl was off for three days.
        self.there.past[FAN] += [
            (begins + 10 * HOUR, "on"),
            (begins + 60 * HOUR, "off"),
        ]
        expect(self._count(72)["used"]).to_equal(51 * HOUR)

    def test_what_is_not_known_is_said_and_never_made_up(self) -> None:
        self._set_up_fan()
        self._count()
        begins = self.now - 60
        self.there.past[FAN] = [
            (begins + 30 * HOUR, "on"),
            (begins + 32 * HOUR, "unavailable"),
            (begins + 35 * HOUR, "off"),
        ]
        found = self._count(48)
        expect((found["used"], found["unknown"])).to_equal((2 * HOUR, 33 * HOUR))

    def test_a_long_absence_is_not_asked_for_day_by_day(self) -> None:
        self._set_up_fan()
        self._count()
        self.there.asked.clear()
        found = self._count(400 * 24)
        expect(found["unknown"]).to_equal(400 * 24 * HOUR)
        expect(len(self.there.asked)).to_equal(31)

    def test_a_home_assistant_that_fails_is_asked_again_for_the_same(self) -> None:
        self._set_up_fan()
        self._count()
        begins = self.now - 60
        self.there.past[FAN] = [(begins, "on")]
        self.there.instead = (500, {})
        with self.assertRaises(home_assistant.Problem):
            self._count(2)
        expect(self._parts()["filter"]["unknown"]).to_equal(0)
        self.there.instead = None
        expect(self._count(1)["used"]).to_equal(3 * HOUR)

    def test_a_clock_set_back_counts_nothing_twice(self) -> None:
        self._set_up_fan()
        self._count()
        self.there.past[FAN] = [(self.now - 60, "on")]
        expect(self._count(5)["used"]).to_equal(5 * HOUR)
        expect(self._count(-3)["used"]).to_equal(5 * HOUR)
        expect(self._count(4)["used"]).to_equal(6 * HOUR)

    def test_the_filter_changed_starts_from_then(self) -> None:
        self._set_up_fan()
        self._count()
        self.there.past[FAN] = [(self.now - 60, "on")]
        self.now += 2 * HOUR
        # What it did up to now was with the old one.
        self._say("filter", changed=True)
        found = self._count(1)
        expect((found["used"], found["total"])).to_equal((HOUR, 3 * HOUR))

    def test_the_filter_is_changed_though_home_assistant_is_silent(self) -> None:
        self._set_up_fan()
        self._count()
        self.now += HOUR
        self.there.instead = (500, {})
        found = {one["id"]: one for one in self._say("filter", changed=True)["parts"]}
        # What the old one did meanwhile is not known, and is not the new one's.
        expect(found["filter"]["changed"]).to_equal(True)
        self.there.instead = None
        self.there.past[FAN] = [(self.now - 3 * HOUR, "on")]
        found = self._count(1)
        expect((found["used"], found["unknown"])).to_equal((HOUR, 0))
        self._say("filter", undo=True)
        expect(self._parts()["filter"]["unknown"]).to_equal(HOUR)

    def test_who_waits_does_not_wait_for_every_day(self) -> None:
        self._set_up_fan()
        self._count()
        self.there.past[FAN] = [(self.now - 60, "on")]
        self.now += 20 * 24 * HOUR
        self.there.asked.clear()
        clock = iter(range(0, 1000, 2))
        with patch("mariner.server.upkeep.time.monotonic", side_effect=clock):
            self._say("filter", changed=True)
        expect(len(self.there.asked)).to_equal(2)
        self._say("filter", undo=True)
        found = self._parts()["filter"]
        expect((found["used"], found["unknown"])).to_equal(
            (2 * 24 * HOUR, 18 * 24 * HOUR)
        )

    def test_the_days_read_before_a_failure_are_not_asked_again(self) -> None:
        self._set_up_fan()
        self._count()
        real: Callable[..., List[Tuple[float, str]]]
        asked: List[float]
        real, asked = home_assistant.history_of, []

        def third_fails(*given: Any) -> Any:
            asked.append(given[2])
            if len(asked) == 3:
                raise home_assistant.Problem("no_answer")
            return real(*given)

        self.there.past[FAN] = [(self.now - 60, "on")]
        with patch.object(home_assistant, "history_of", third_fails):
            with self.assertRaises(home_assistant.Problem):
                self._count(5 * 24)
            expect(self._parts()["filter"]["used"]).to_equal(2 * 24 * HOUR)
            expect(self._count()["used"]).to_equal(5 * 24 * HOUR)
        expect(len(asked)).to_equal(6)

    def test_what_two_count_at_once_counts_once(self) -> None:
        self._set_up_fan()
        self._count()
        self.there.past[FAN] = [(self.now - 60, "on")]
        real: Callable[..., List[Tuple[float, str]]]
        others: List[Callable[..., None]]
        real, others = home_assistant.history_of, [upkeep.count_fan]

        def meanwhile(*given: Any) -> Any:
            if others:
                others.pop()()
            return real(*given)

        with patch.object(home_assistant, "history_of", meanwhile):
            expect(self._count(5)["used"]).to_equal(5 * HOUR)

    def test_a_count_that_is_late_says_up_to_when(self) -> None:
        self._set_up_fan()
        begins = self.now - 60
        expect(self._count()["counted_to"]).to_equal(None)
        self.now += 4 * HOUR
        expect(self._parts()["filter"]["counted_to"]).to_equal(int(begins))
        expect(self._count()["counted_to"]).to_equal(None)

    def test_a_problem_that_is_over_is_no_longer_said(self) -> None:
        self._set_up_fan()
        with patch.object(home_assistant, "clear_note") as clear:
            self._count(1)
        clear.assert_called_once_with("upkeep")

    def test_another_plug_goes_on_from_the_same_sum(self) -> None:
        self._set_up_fan()
        self._count()
        self.there.past = {
            FAN: [(self.now - 60, "on")],
            "switch.other": [(self.now - 60, "off")],
        }
        self._count(1)
        self._set_up_fan("switch.other")
        # Up to then it was the first one, over several days as well.
        expect(self._count(72)["used"]).to_equal(73 * HOUR)
        self.there.past["switch.other"].append((self.now - 60, "on"))
        expect(self._count(1)["used"]).to_equal(74 * HOUR)

    def test_a_plug_before_is_asked_again_unless_it_is_gone(self) -> None:
        self._set_up_fan()
        self._count()
        self.there.past[FAN] = [(self.now - 60, "on")]
        self._set_up_fan("switch.other")
        self.there.instead = (503, {})
        with self.assertRaises(home_assistant.Problem):
            self._count(2)
        self.there.instead = None
        expect(self._count()["used"]).to_equal(2 * HOUR)
        # One that Home Assistant does not have any more is not known.
        self._set_up_fan()
        self.there.instead = (404, {})
        found = self._count(3)
        expect((found["used"], found["unknown"])).to_equal((2 * HOUR, 3 * HOUR))

    def test_a_plug_taken_away_and_put_back_is_counted_all_the_same(self) -> None:
        self._set_up_fan()
        self._count()
        self.there.past[FAN] = [(self.now - 60, "on")]
        home_assistant.change({"enabled": False})
        self.now += HOUR
        upkeep.count_fan()
        expect(list(self._parts())).to_equal(["film", "screen"])
        home_assistant.change({"enabled": True})
        expect(self._count(5)["used"]).to_equal(6 * HOUR)

    def test_a_fan_of_the_printer_s_own_goes_by_the_prints(self) -> None:
        self.profile = {"built_in": ["fan"]}
        self._print(10)
        found = self._parts()["filter"]
        expect((found["used"], found["while_printing"])).to_equal((HOUR, True))
        self._say("filter", changed=True)
        expect(self._parts()["filter"]["used"]).to_equal(0)


class ExposureTest(TestCase):
    def test_what_a_file_says_of_it(self) -> None:
        for each, first, expected in (
            (2.0, 30.0, (2.0, 30.0, 4)),
            # Nothing apart of the first ones: as the others.
            (2.0, 0.0, (2.0, 2.0, 4)),
            (0.0, 30.0, None),
        ):
            sliced = Mock(
                exposure_secs=each, bottom_exposure_secs=first, bottom_layers=4
            )
            expect(exposure_of(sliced)).to_equal(expected)


class OnAndUnknownTest(TestCase):
    def test_what_is_outside_does_not_count(self) -> None:
        said = [(50.0, "off"), (0.0, "on"), (90.0, "on")]
        expect(upkeep.on_and_unknown(said, 10, 100)).to_equal((50.0, 0.0))
        expect(upkeep.on_and_unknown([], 10, 100)).to_equal((0.0, 90))

    def test_sums(self) -> None:
        expect(Worn(1, 2.0, 3, 4) + Worn(1, 1.0, 1, 1)).to_equal(Worn(2, 3.0, 4, 5))
