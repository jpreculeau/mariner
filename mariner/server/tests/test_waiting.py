import os
import pathlib
import shutil
import tempfile
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Tuple
from unittest import TestCase
from unittest.mock import Mock, patch

from freezegun import freeze_time
from pyexpect import expect

from mariner.exceptions import CommandNotSent, UnexpectedPrinterResponse
from mariner.printer import ChiTuPrinter, PrinterState, PrintStatus
from mariner.server import (
    heating,
    home_assistant,
    outgoing,
    printer_access,
    sending,
    state,
    waiting,
)
from mariner.server.app import app
from mariner.server.home_assistant import Event
from mariner.server.links import NotSent
from mariner.server.providers.sdcp.history import HistoryStore, PrintRecorder
from mariner.server.tests.home_assistant import TOKEN, HomeAssistant
from mariner.tests.logs import expect_warnings

HEATER, TIMER, SENSOR = "switch.heater", "timer.heater", "sensor.shed"
START = "/api/printer/command/start_print"
IDLE = PrintStatus(state=PrinterState.IDLE, counters_seen=True)
TERSE = PrintStatus(state=PrinterState.IDLE)
SILENT = PrintStatus(state=PrinterState.CLOSED, silent=True)
PRINTING = PrintStatus(state=PrinterState.PRINTING, counters_seen=True)
STAIRS: pathlib.Path = (
    pathlib.Path(__file__).parents[2] / "file_formats/tests/stairs.ctb"
)
# How long the print of that one takes, in seconds.
LASTS = 5621


class WaitingTest(TestCase):

    def setUp(self) -> None:
        # What a file on its way to the printer is told, once it is there.
        self.refused = False
        self.warned = expect_warnings(
            self,
            "mariner.server.waiting",
            "mariner.server.heating",
            "mariner.server.state",
        )
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = pathlib.Path(folder.name)
        self.files = root / "files"
        self.files.mkdir()
        (self.files / "a.ctb").write_bytes(b"first")
        (self.files / "b.ctb").write_bytes(b"other")
        for forget in (
            state.forget,
            home_assistant.forget,
            heating.forget,
            waiting.forget,
            printer_access.forget_everything,
        ):
            forget()
            self.addCleanup(forget)
        self.store = HistoryStore(root / "history.json", 10)
        recorder = PrintRecorder(self.store)
        self.printer = Mock(spec=ChiTuPrinter)
        self.printer.__enter__ = Mock(return_value=self.printer)
        self.printer.__exit__ = Mock(return_value=None)
        self.printer.get_print_status.return_value = IDLE
        self.printer.get_selected_file.return_value = ""
        self.told: List[Any] = []
        for replaced in (
            patch("mariner.config.get_state_directory", return_value=str(root / "s")),
            patch("mariner.config.get_files_directory", return_value=self.files),
            patch("mariner.config.get_follow_enabled", return_value=True),
            patch("mariner.server.auth.let_in", return_value=True),
            patch.dict(app.config, WTF_CSRF_ENABLED=False),
            patch("mariner.server.heating.recorder", return_value=recorder),
            patch("mariner.server.waiting.recorder", return_value=recorder),
            patch(
                "mariner.server.printer_access.ChiTuPrinter", return_value=self.printer
            ),
            patch(
                "mariner.server.waiting.home_assistant.tell",
                side_effect=lambda event, file, **_: self.told.append((event, file)),
            ),
        ):
            self.enterContext(replaced)
        self.clock = self.enterContext(freeze_time("2026-01-01 12:00:00"))
        self.there = HomeAssistant(self)
        self.there.states[HEATER] = {"state": "off"}
        self.there.states[TIMER] = {"state": "idle"}
        self.there.warm("17.8")
        self._set()
        self.client = app.test_client()

    def _set(self, **changes: Any) -> None:
        home_assistant.change(
            {
                "enabled": True,
                "address": self.there.address,
                "token": TOKEN,
                "sensor": SENSOR,
                "heater": HEATER,
                "heater_timer": TIMER,
                "wait_warm": True,
                **changes,
            }
        )

    def _post(self, address: str = "127.0.0.1", **asked: str) -> Any:
        return self.client.post(
            START,
            query_string={"filename": "a.ctb", **asked},
            environ_overrides={"REMOTE_ADDR": address},
        )

    def _refused(self, said: Any, code: str, status: int = 409) -> Dict[str, Any]:
        expect((said.status_code, said.get_json()["code"])).to_equal((status, code))
        return said.get_json()

    def _wait(self) -> str:
        said = self._post(warmth="wait")
        expect(said.status_code).to_equal(200)
        return str(said.get_json()["waiting"]["id"])

    def _shown(self) -> Dict[str, Any]:
        said: Dict[str, Any] = self.client.get("/api/waiting").get_json()
        return said

    def _look(self, times: int = 1) -> None:
        for _ in range(times):
            self.clock.tick(waiting.EVERY_SECS)
            waiting.look()

    def _warm_enough(self) -> None:
        """Warm for so long that the next look starts the print."""
        self.there.warm("22")
        self._look(20)

    def _started(self) -> List[str]:
        return [call.args[0] for call in self.printer.start_printing.mock_calls]

    def _heater(self) -> Any:
        return self.there.states[HEATER]["state"]

    def _given_up(self, why: str, heater: str = "off") -> None:
        """It is over, for good, whatever comes next."""
        shown = self._shown()
        expect(shown["waiting"]).to_equal(None)
        expect((shown["ended"]["why"], shown["ended"]["file"])).to_equal((why, "a.ctb"))
        expect(self._heater()).to_equal(heater)
        expect(self.told).to_equal([(Event.PRINT_NOT_LAUNCHED, "a.ctb")])
        expect(state.exists("waiting")).to_equal(False)
        started = self._started()
        self.printer.get_print_status.return_value = IDLE
        self._warm_enough()
        self._look(5)
        expect(self._started()).to_equal(started)

    # -- asking ---------------------------------------------------------------

    def test_what_would_be_asked_is_told_beforehand(self) -> None:
        def said() -> Any:
            return self.client.get("/api/waiting/question").get_json()["question"]

        asked = said()
        refused = self._refused(self._post(), "too_cold")
        expect(asked).to_equal({name: refused[name] for name in asked})
        expect(asked["code"]).to_equal("too_cold")
        expect(self._heater()).to_equal("off")
        self.there.warm("22")
        expect(said()).to_equal(None)
        self._set(wait_warm=False)
        self.there.asked.clear()
        expect((said(), self.there.asked)).to_equal((None, []))
        expect(self._started()).to_equal([])

    def test_nothing_is_asked_unless_that_was_set_up(self) -> None:
        for changes in ({"wait_warm": False}, {"sensor": ""}, {"enabled": False}):
            self._set(**{**changes})
            self.there.asked.clear()
            expect(self._post().status_code).to_equal(200)
            expect(self.there.asked).to_equal([])
            self._refused(self._post(warmth="wait"), "wait_not_set_up")
            printer_access.forget_everything()
        expect(self._started()).to_equal(["a.ctb"] * 3)

    def test_warm_enough_it_is_printed_at_once(self) -> None:
        for degrees, unit in (("22", "°C"), ("35", "°C"), ("71.6", "°F")):
            self.there.warm(degrees, unit)
            expect(self._post().get_json()).to_equal({"success": True})
            printer_access.forget_everything()
        expect(len(self._started())).to_equal(3)

    def test_it_is_asked_first_otherwise(self) -> None:
        said = self._refused(self._post(), "too_cold")
        expect(said["temperature"]).to_equal({"degrees": 17.8, "unit": "°C"})
        expect((said["from"], said["to"], said["heats"])).to_equal((22, 35, True))
        self.there.warm("35.1")
        self._refused(self._post(), "too_hot")
        self.there.warm("unavailable")
        said = self._refused(self._post(), "temperature_unknown")
        expect(said["temperature"]).to_equal(None)
        expect(self._started()).to_equal([])
        expect(self._post(warmth="ignore").status_code).to_equal(200)
        expect(self._started()).to_equal(["a.ctb"])
        expect(self._post(warmth="maybe").status_code).to_equal(400)

    def test_a_print_can_be_made_to_wait_from_the_local_network_alone(self) -> None:
        said = self._post("203.0.113.9", warmth="wait")
        self._refused(said, "wait_local_only", 403)
        expect((self._heater(), self._shown()["waiting"])).to_equal(("off", None))

    def test_no_print_waits_when_something_is_amiss(self) -> None:
        for status in (TERSE, SILENT, PRINTING):
            self.printer.get_print_status.return_value = status
            self._refused(self._post(warmth="wait"), "printer_not_ready")
        self.printer.get_print_status.return_value = IDLE
        self._refused(self._post(warmth="wait", filename="gone.ctb"), "file_gone", 404)
        self.there.warm("35.1")
        self._refused(self._post(warmth="wait"), "too_hot")
        self.there.warm("unavailable")
        self._refused(self._post(warmth="wait"), "temperature_unknown")
        expect(self._heater()).to_equal("off")
        self.there.warm("17.8")
        self.there.fails.add("/api/services/timer/start")
        self._refused(self._post(warmth="wait"), "wait_no_heater")
        expect(self._heater()).to_equal("off")
        self._warm_enough()
        self._look(5)
        expect(self._started()).to_equal([])

    def test_no_print_waits_while_mariner_is_updated(self) -> None:
        printer_access.hold_back(True)
        self._refused(self._post(warmth="wait"), "update_under_way")
        expect((self._heater(), self._shown()["waiting"])).to_equal(("off", None))

    # -- waiting --------------------------------------------------------------

    def test_it_is_heated_and_printed_once_warm_for_long_enough(self) -> None:
        said = self._post(warmth="wait", adhesion_check="true").get_json()["waiting"]
        expect((said["file"], said["heats"], said["steady_in"])).to_equal(
            ("a.ctb", True, None)
        )
        expect(self._heater()).to_equal("on")
        self._look(4)
        self.there.warm("22")
        self._look()
        expect(self._shown()["waiting"]["steady_in"]).to_equal(300)
        self._look(19)
        expect(self._started()).to_equal([])
        expect(self._shown()["waiting"]["steady_in"]).to_equal(15)
        with patch("mariner.server.adhesion.print_started") as adhesion:
            self._look()
        adhesion.assert_called_once_with("a.ctb", True)
        expect(self._started()).to_equal(["a.ctb"])
        expect(self._heater()).to_equal("on")
        expect(self.told).to_equal([(Event.PRINT_LAUNCHED, "a.ctb")])
        expect(self._shown()).to_equal({"waiting": None, "ended": None})
        printer_access.forget_everything()
        self._look(30)
        expect(self._started()).to_equal(["a.ctb"])

    def test_it_is_to_be_warm_without_a_break(self) -> None:
        self._wait()
        for broken_by in ("21.9", "unavailable"):
            self._warm_enough()
            self.there.warm(broken_by)
            self._look()
            expect(self._shown()["waiting"]["steady_in"]).to_equal(None)
        self._warm_enough()
        expect(self._started()).to_equal([])
        # Nothing is known of what it was meanwhile.
        self.clock.tick(waiting.LONGEST_GAP_SECS)
        self._look()
        expect(self._started()).to_equal([])
        self._look(20)
        expect(self._started()).to_equal(["a.ctb"])

    def test_a_printer_that_misses_one_answer_is_asked_again(self) -> None:
        self._wait()
        self._warm_enough()
        self.printer.get_print_status.return_value = TERSE
        self._look()
        expect(self._shown()["ended"]).to_equal(None)
        self.printer.get_print_status.return_value = IDLE
        self._look()
        expect(self._started()).to_equal(["a.ctb"])

    def test_without_a_heater_it_waits_all_the_same(self) -> None:
        self._set(heater="", heater_timer="")
        self._wait()
        self._warm_enough()
        self._look()
        expect(self._started()).to_equal(["a.ctb"])

    # -- to be over at a given time -------------------------------------------

    def _finish(self, secs: int = LASTS + 7200, **asked: str) -> Any:
        """Ask that the print, of a file of its own, is over in *secs*."""
        shutil.copy(STAIRS, self.files / "a.ctb")
        return self._post(finish_in=str(secs), **asked)

    def test_a_print_starts_for_it_to_end_when_wanted(self) -> None:
        self._set(enabled=False)
        self.there.asked.clear()
        said = self._finish(adhesion_check="true").get_json()["waiting"]
        now = int(time.time())
        expect((said["starts_at"], said["ends_at"])).to_equal((now + 7200, now + 7800))
        expect((said["warms"], said["heats"])).to_equal((False, False))
        expect(said["temperature"]).to_equal(None)
        self._look(479)
        expect(self._started()).to_equal([])
        with patch("mariner.server.adhesion.print_started") as adhesion:
            self._look()
        adhesion.assert_called_once_with("a.ctb", True)
        expect(self._started()).to_equal(["a.ctb"])
        expect(self.told).to_equal([(Event.PRINT_LAUNCHED, "a.ctb")])
        # Home Assistant has nothing to do with it.
        expect(self.there.asked).to_equal([])

    def test_it_goes_by_how_long_past_prints_took(self) -> None:
        self._set(enabled=False)
        with patch(
            "mariner.server.api.PastPrints.expected_secs", return_value=LASTS + 600
        ):
            said = self._finish().get_json()["waiting"]
        expect(said["starts_at"]).to_equal(int(time.time()) + 6600)

    def test_it_is_heated_a_little_before_its_time_alone(self) -> None:
        said = self._finish().get_json()["waiting"]
        expect((said["warms"], said["heats"])).to_equal((True, False))
        expect(said["will_heat"]).to_equal(True)
        self._look(361)
        expect(self._heater()).to_equal("off")
        self._look()
        expect(self._heater()).to_equal("on")
        said = self._shown()["waiting"]
        expect((said["heats"], said["will_heat"])).to_equal((True, False))
        # Warm long before its time, it is held back until then.
        self.there.warm("22")
        self._look()
        expect(self._shown()["waiting"]["steady_in"]).to_equal(1755)
        self._look(116)
        expect(self._started()).to_equal([])
        self._look()
        expect(self._started()).to_equal(["a.ctb"])
        expect(self._heater()).to_equal("on")

    def test_the_warmth_nobody_looked_at_does_not_count(self) -> None:
        self._finish()
        self.there.warm("28")
        self._look(462)
        self.printer.get_print_status.return_value = SILENT
        self._look(16)
        expect(self._shown()["waiting"]["steady_in"]).to_equal(None)
        self.printer.get_print_status.return_value = IDLE
        # Its time has come, but not that of five minutes in the warm.
        self._look(5)
        expect(self._started()).to_equal([])
        self._look(16)
        expect(self._started()).to_equal(["a.ctb"])

    def test_not_warm_by_then_it_starts_later_or_not_at_all(self) -> None:
        self._finish()
        self._look(490)
        expect(self._started()).to_equal([])
        expect(self._shown()["ended"]).to_equal(None)
        # As long as any print that waits, from when the heater came on.
        self._look(120)
        self._given_up("too_long")

    def test_a_heater_that_does_not_come_on_ends_it(self) -> None:
        self._finish()
        self.there.fails.add("/api/services/timer/start")
        self._look(363)
        expect(self._shown()["ended"]).to_equal(None)
        self._look()
        self._given_up("heater_silent")

    def test_a_heater_that_comes_on_at_the_second_try_will_do(self) -> None:
        self._finish()
        self.there.fails.add("/api/services/timer/start")
        self._look(362)
        self.there.fails.clear()
        self._look()
        expect(self._heater()).to_equal("on")
        expect(self._shown()["waiting"]["heats"]).to_equal(True)
        self.there.warm("35.1")
        self._look()
        self._given_up("too_hot")

    def test_a_heater_that_was_on_already_is_left_on(self) -> None:
        self._finish()
        self._look(361)
        heating.switch(home_assistant.set_up(), True)
        self._look()
        wanted = self._shown()["waiting"]["id"]
        self.client.post("/api/waiting/cancel", json={"id": wanted})
        expect(self._heater()).to_equal("on")

    def test_one_that_was_on_for_a_print_that_dripped_goes_off(self) -> None:
        expect(heating.drips(5, lambda: False)).to_equal(True)
        heating.drips_no_more()
        wait = self._wait()
        expect(self._heater()).to_equal("on")
        self.client.post("/api/waiting/cancel", json={"id": wait})
        expect(self._heater()).to_equal("off")

    def test_started_by_hand_while_the_heater_comes_on_it_stays_on(self) -> None:
        self._finish()
        self._look(361)
        wanted: str = self._shown()["waiting"]["id"]
        switch: Callable[[Any, bool], None] = heating.switch

        def started_meanwhile(held: Any, on: bool, *_: Any) -> None:
            switch(held, on)
            waiting.start_by_hand("a.ctb", None, wanted)

        with patch(
            "mariner.server.waiting.heating.switch", side_effect=started_meanwhile
        ):
            self._look()
        expect(self._started()).to_equal(["a.ctb"])
        expect(self._heater()).to_equal("on")

    def _not_heated(self, says: str, looks: int, why: str) -> None:
        self._finish()
        self.there.warm(says)
        self._look(361 + looks)
        asked = [path for path, _ in self.there.told()]
        expect([path for path in asked if path.endswith("turn_on")]).to_equal([])
        self._given_up(why)

    def test_nothing_heats_what_is_too_hot(self) -> None:
        self._not_heated("40", 1, "too_hot")

    def test_nothing_heats_what_is_not_known(self) -> None:
        self._not_heated("unavailable", 3, "temperature_unknown")

    def test_warm_already_it_heats_only_once_it_is_cold(self) -> None:
        self._finish()
        self.there.warm("28")
        self._look(400)
        expect(self._heater()).to_equal("off")
        self.there.warm("21.9")
        self._look()
        expect(self._heater()).to_equal("on")

    def test_warm_all_along_it_starts_with_no_heater(self) -> None:
        self._finish()
        self.there.warm("28")
        self._look(480)
        expect(self._started()).to_equal(["a.ctb"])
        expect(self._heater()).to_equal("off")

    def test_with_prints_not_followed_it_is_refused_at_once(self) -> None:
        with patch("mariner.config.get_follow_enabled", return_value=False):
            self._refused(self._finish(), "wait_no_heater")
            self._set(heater="", heater_timer="")
            expect(self._finish().status_code).to_equal(200)

    def test_switched_off_between_two_tries_it_stays_off(self) -> None:
        self._finish()
        self.there.fails.add("/api/services/switch/turn_on")
        self._look(362)
        self.there.fails.clear()
        heating.switch(home_assistant.set_up(), False)
        self._look()
        self._given_up("heater_off")

    def _by_hand_as_it_comes_on(self) -> None:
        """Somebody starts the print, in vain, as the heater is to come on."""
        self._finish()
        self._look(361)
        wanted: str = self._shown()["waiting"]["id"]
        switch: Callable[..., None] = heating.switch

        def started_meanwhile(held: Any, on: bool, *more: Any) -> None:
            if on:
                try:
                    waiting.start_by_hand("a.ctb", None, wanted)
                except (CommandNotSent, UnexpectedPrinterResponse):
                    pass
                self._arrived()
            switch(held, on, *more)

        with patch(
            "mariner.server.waiting.heating.switch", side_effect=started_meanwhile
        ):
            self._look()
        expect(self._shown()["waiting"]).to_equal(None)

    def test_started_by_hand_in_vain_it_goes_off_again(self) -> None:
        self._start_fails(CommandNotSent(""))()
        self._by_hand_as_it_comes_on()
        expect(self._heater()).to_equal("off")

    def test_maybe_started_by_hand_it_stays_on(self) -> None:
        self._start_fails(UnexpectedPrinterResponse(""))()
        self._by_hand_as_it_comes_on()
        expect(self._heater()).to_equal("on")

    def test_switched_off_in_vain_it_goes_off_once_it_came_on(self) -> None:
        self._start_fails(CommandNotSent(""))()
        switch: Callable[..., None] = heating.switch
        busy: List[outgoing.Problem] = [outgoing.Problem("no_answer")]

        def slow(held: Any, on: bool, *more: Any) -> None:
            if not on and busy:
                raise busy.pop()
            switch(held, on, *more)

        with patch("mariner.server.tests.test_waiting.heating.switch", slow):
            self._by_hand_as_it_comes_on()
        expect((busy, self._heater())).to_equal(([], "off"))

    def test_switched_off_after_a_failed_try_nothing_starts(self) -> None:
        self._finish()
        self.there.fails.add("/api/services/switch/turn_on")
        self._look(362)
        self.there.fails.clear()
        heating.switch(home_assistant.set_up(), False)
        # Warm all the same, there is no second try.
        self.there.warm("22.5")
        self._look()
        self._given_up("heater_off")

    def test_once_it_may_heat_a_silent_printer_ends_it_soon(self) -> None:
        self._finish()
        self.there.fails.add("/api/services/switch/turn_on")
        self._look(362)
        self.printer.get_print_status.return_value = SILENT
        self._look(2)
        expect(self._shown()["ended"]).to_equal(None)
        self._look()
        self._given_up("printer_silent")

    def test_not_taken_by_the_printer_it_goes_off_again(self) -> None:
        self._over_the_network()[1].set()
        self.refused = True
        self._by_hand_as_it_comes_on()
        expect(self._shown()["ended"]["why"]).to_equal("not_sent")
        expect(self._heater()).to_equal("off")

    def test_given_up_on_its_way_by_hand_it_goes_off_again(self) -> None:
        wait = Mock(is_by_hand=True, heats=True, may_switch_off=False)
        waiting._sent(wait, sending.GIVEN_UP)
        expect(wait.is_by_hand).to_equal(False)

    def test_switched_off_as_it_is_to_come_on_it_stays_off(self) -> None:
        self._finish()
        self.there.fails.add("/api/services/switch/turn_on")
        self._look(362)
        self.there.fails.clear()
        read: Callable[[Any], Any] = home_assistant.read_sensor

        def switched_off_meanwhile(held: Any) -> Any:
            heating.switch(held, False)
            return read(held)

        with patch(
            "mariner.server.waiting.home_assistant.read_sensor",
            side_effect=switched_off_meanwhile,
        ):
            self._look()
        self._given_up("heater_off")

    def test_it_starts_if_it_gets_warm_without_the_heater(self) -> None:
        self._finish()
        self.there.fails.add("/api/services/timer/start")
        self._look(362)
        self.there.warm("28")
        self._look(120)
        expect(self._started()).to_equal(["a.ctb"])

    def test_silent_as_it_is_to_heat_the_printer_may_come_back(self) -> None:
        self._finish()
        self._look(359)
        self.printer.get_print_status.return_value = SILENT
        self._look(5)
        expect(self._shown()["ended"]).to_equal(None)
        self.printer.get_print_status.return_value = IDLE
        self._look()
        expect(self._heater()).to_equal("on")

    def test_a_time_that_is_past_is_told_no_more(self) -> None:
        self._finish()
        self._look(485)
        said = self._shown()["waiting"]
        expect((said["starts_at"], said["will_heat"])).to_equal((None, False))

    def test_with_a_sensor_alone_it_is_only_to_be_warm(self) -> None:
        self._set(heater="", heater_timer="")
        said = self._finish().get_json()["waiting"]
        expect((said["warms"], said["will_heat"])).to_equal((True, False))
        self.there.warm("22")
        self._look(480)
        expect(self._started()).to_equal(["a.ctb"])

    def test_a_clock_put_right_changes_no_start(self) -> None:
        self._set(enabled=False)
        said = self._finish().get_json()["waiting"]["starts_at"]
        with patch("mariner.server.waiting.time.time", return_value=said + 0.4):
            # By the clock as it now is, still two hours from now.
            expect(self._shown()["waiting"]["starts_at"]).to_equal(said + 7200)

    def test_given_up_while_the_heater_comes_on_it_goes_off_again(self) -> None:
        self._finish()
        self._look(361)
        wanted: str = self._shown()["waiting"]["id"]
        switch: Callable[[Any, bool], None] = heating.switch

        def given_up_meanwhile(held: Any, on: bool, *_: Any) -> None:
            switch(held, on)
            if on:
                waiting.cancel(wanted)

        with patch(
            "mariner.server.waiting.heating.switch", side_effect=given_up_meanwhile
        ):
            self._look()
        expect(self._heater()).to_equal("off")
        self._look(200)
        expect(self._started()).to_equal([])

    def test_the_plate_moves_by_then_and_the_heater_goes_off_again(self) -> None:
        switch: Callable[[Any, bool], None] = heating.switch
        self.addCleanup(printer_access.plate_moves, None)

        def moves_meanwhile(held: Any, on: bool, *_: Any) -> None:
            switch(held, on)
            printer_access.plate_moves(lambda: None)

        with patch(
            "mariner.server.waiting.heating.switch", side_effect=moves_meanwhile
        ):
            self._refused(self._post(warmth="wait"), "plate_moving")
        expect(self._heater()).to_equal("off")
        expect(self._shown()["waiting"]).to_equal(None)

    def test_given_up_before_it_heats_nothing_is_switched(self) -> None:
        self._finish()
        self.there.asked.clear()
        wanted = self._shown()["waiting"]["id"]
        self.client.post("/api/waiting/cancel", json={"id": wanted})
        expect(self._shown()).to_equal({"waiting": None, "ended": None})
        expect(self.there.asked).to_equal([])

    def test_a_printer_may_be_silent_for_a_while_long_before(self) -> None:
        self._set(enabled=False)
        self._finish()
        self.printer.get_print_status.return_value = SILENT
        self._look(19)
        expect(self._shown()["ended"]).to_equal(None)
        self.printer.get_print_status.return_value = IDLE
        self._look()
        self.printer.get_print_status.return_value = SILENT
        self._look(20)
        self._given_up("printer_silent")

    def test_what_happens_meanwhile_ends_it(self) -> None:
        def printed() -> None:
            self.printer.get_print_status.return_value = PRINTING

        def replaced() -> None:
            (self.files / "a.ctb").write_bytes(b"another")

        for happens, why in (
            (printed, "printing"),
            (replaced, "file_changed"),
            (lambda: self._set(warm_from=20), "settings_changed"),
        ):
            self._finish()
            happens()
            self._look()
            expect(self._shown()["ended"]["why"]).to_equal(why)
            self.printer.get_print_status.return_value = IDLE
        self._look(600)
        expect(self._started()).to_equal([])

    def test_not_ready_at_its_time_it_is_given_up_a_little_after(self) -> None:
        self._set(enabled=False)
        self._finish()
        self._look(478)
        self.printer.get_print_status.return_value = TERSE
        self._look(2)
        expect(self._started()).to_equal([])
        self.printer.get_print_status.return_value = IDLE
        self.clock.tick(waiting._LATE_SECS)
        self._look()
        self._given_up("printer_silent")

    def test_it_can_be_started_before_its_time(self) -> None:
        self._finish()
        wanted = self._shown()["waiting"]["id"]
        expect(self._post(waiting=wanted, warmth="ignore").status_code).to_equal(200)
        expect(self._started()).to_equal(["a.ctb"])
        expect(self._shown()).to_equal({"waiting": None, "ended": None})

    def test_an_end_that_cannot_be_is_refused(self) -> None:
        self._refused(self._finish(LASTS - 1), "finish_too_soon")
        self._refused(self._finish(LASTS + 25 * 3600 + 1), "finish_too_late")
        for wrong in ("", "-5", "1.5", "soon", "\u0661", "1" * 8):
            expect(self._post(finish_in=wrong).status_code).to_equal(400)
        expect(self._finish(warmth="wait").status_code).to_equal(400)
        with patch("mariner.server.api.PastPrints.expected_secs", return_value=None):
            with patch(
                "mariner.server.api.read_cached_sliced_model_file",
                return_value=Mock(print_time_secs=0),
            ):
                self._refused(self._finish(), "finish_unknown")
        self._refused(
            self._post("203.0.113.9", finish_in="9000"), "wait_local_only", 403
        )
        self._refused(self._post(finish_in="9000", filename="no.ctb"), "file_gone", 404)
        self.printer.get_print_status.return_value = TERSE
        self._refused(self._finish(), "printer_not_ready")
        expect(self._shown()).to_equal({"waiting": None, "ended": None})

    def test_what_it_would_wait_for_is_told_beforehand(self) -> None:
        def said() -> Any:
            return self.client.get("/api/waiting/question").get_json()["later"]

        self.there.warm("22")
        expect(said()).to_equal({"from": 22, "to": 35, "heats": True})
        self._set(wait_warm=False)
        expect(said()).to_equal(None)

    # -- giving up ------------------------------------------------------------

    def test_too_hot(self) -> None:
        self._wait()
        self.there.warm("35.1")
        self._look()
        self._given_up("too_hot")

    def test_a_sensor_that_says_nothing(self) -> None:
        self._wait()
        self.there.warm("unavailable")
        self._look(2)
        expect(self._shown()["ended"]).to_equal(None)
        self._look()
        self._given_up("temperature_unknown")

    def test_a_printer_that_says_nothing(self) -> None:
        self._wait()
        self.there.warm("25")
        self.printer.get_print_status.return_value = TERSE
        self._look(2)
        expect(self._shown()["ended"]).to_equal(None)
        self._look()
        self._given_up("printer_silent")

    def test_never_warm_enough(self) -> None:
        self._set(heat_wait_minutes=30)
        self._wait()
        self._look(116)
        expect(self._shown()["ended"]).to_equal(None)
        self._look()
        self._given_up("too_long")

    def test_the_wait_is_never_longer_than_an_hour(self) -> None:
        self._set(heat_wait_minutes=240)
        self._wait()
        self._look(240)
        self._given_up("too_long")

    def test_a_print_started_elsewhere(self) -> None:
        self._wait()
        self.printer.get_print_status.return_value = PRINTING
        self._look()
        # The heater is for that print.
        self._given_up("printing", heater="on")

    def test_another_file_under_that_name(self) -> None:
        for change in (
            lambda: (self.files / "a.ctb").write_bytes(b"replaced"),
            lambda: os.utime(self.files / "a.ctb", (1, 1)),
            lambda: (self.files / "a.ctb").unlink(),
        ):
            with self.subTest():
                self.told.clear()
                self._wait()
                change()
                self._look()
                self._given_up("file_changed")
                self.there.warm("17.8")

    def test_other_settings(self) -> None:
        for changes in (
            {"wait_warm": False},
            {"warm_from": 15},
            {"warm_minutes": 1},
            {"sensor": "sensor.other"},
            {"token": "another"},
            {"enabled": False},
        ):
            with self.subTest(changes):
                self.told.clear()
                self._set(warm_from=22, warm_minutes=5)
                self._wait()
                self._set(**{**changes})
                self._look()
                self._given_up("settings_changed")
                self.there.warm("17.8")

    def test_a_heater_switched_off_by_hand(self) -> None:
        self._wait()
        heating.switch(home_assistant.set_up(), False)
        self._look()
        self._given_up("heater_off")

    def test_a_heater_switched_off_elsewhere(self) -> None:
        self._wait()
        self._warm_enough()
        self.there.states[HEATER] = {"state": "off"}
        # Some take a moment to say what they are.
        self._look()
        expect((self._started(), self._shown()["ended"])).to_equal(([], None))
        self._look()
        self._given_up("heater_off")

    def test_a_heater_that_says_nothing(self) -> None:
        self._wait()
        self._warm_enough()
        self.there.states[HEATER] = {"state": "unavailable"}
        self._look(2)
        self.there.states[HEATER] = {"state": "on"}
        self._look()
        expect(self._started()).to_equal(["a.ctb"])
        printer_access.forget_everything()
        self.printer.start_printing.reset_mock()
        self.told.clear()
        self.there.warm("17.8")
        self._wait()
        self.there.states[HEATER] = {"state": "unavailable"}
        self._look(3)
        expect(self._started()).to_equal([])
        expect(self._shown()["ended"]["why"]).to_equal("heater_silent")

    def test_answers_missed_now_and_then_are_not_three_in_a_row(self) -> None:
        self._wait()
        for _ in range(3):
            self.there.warm("unavailable")
            self.printer.get_print_status.return_value = TERSE
            self._look(2)
            self.there.warm("17.8")
            self.printer.get_print_status.return_value = IDLE
            self._look()
        expect(self._shown()["ended"]).to_equal(None)

    def test_whatever_goes_wrong(self) -> None:
        self._wait()
        with patch(
            "mariner.server.waiting._consider", side_effect=RuntimeError("secret")
        ):
            self._look()
        self._given_up("failed")

    def test_a_heater_that_does_not_go_off_is_said(self) -> None:
        self._wait()
        self.there.fails.add("/api/services/switch/turn_off")
        self.there.warm("40")
        self._look()
        expect(self._shown()["ended"]["heater_left_on"]).to_equal(True)

    def test_a_heater_that_was_on_already_is_left_so(self) -> None:
        heating.switch(home_assistant.set_up(), True)
        self.clock.tick(600)
        self.there.asked.clear()
        wait = self._wait()
        # For as long as it may be needed from now on.
        expect("/api/services/timer/start" in dict(self.there.told())).to_equal(True)
        said = self.client.post("/api/waiting/cancel", json={"id": wait})
        expect((said.status_code, self._heater())).to_equal((200, "on"))
        self._wait()
        self.there.warm("unavailable")
        self._look(3)
        expect(self._heater()).to_equal("on")
        self.told.clear()
        self.there.warm("17.8")
        # Unless it is too hot.
        self._wait()
        self.there.warm("36")
        self._look()
        self._given_up("too_hot")

    # -- at the last moment ---------------------------------------------------

    def _at_the_last_moment(self, happens: Any, why: str, heater: str = "off") -> None:
        self._wait()
        self._warm_enough()
        launch: Callable[..., None] = waiting._launch

        def and_then(wait: Any) -> None:
            happens()
            launch(wait)

        with patch("mariner.server.waiting._launch", side_effect=and_then):
            self._look()
        self._given_up(why, heater)

    def _reports(self, status: PrintStatus) -> Any:
        return lambda: setattr(self.printer.get_print_status, "return_value", status)

    def test_a_printer_that_is_not_known_to_be_idle(self) -> None:
        self._at_the_last_moment(self._reports(TERSE), "printer_silent")
        expect(self._started()).to_equal([])

    def test_a_printer_that_prints(self) -> None:
        self._at_the_last_moment(self._reports(PRINTING), "printing", "on")
        expect(self._started()).to_equal([])

    def test_a_file_that_was_replaced(self) -> None:
        self._at_the_last_moment(
            lambda: (self.files / "a.ctb").write_bytes(b"replaced"), "file_changed"
        )
        expect(self._started()).to_equal([])

    def test_a_file_that_is_gone(self) -> None:
        self._at_the_last_moment((self.files / "a.ctb").unlink, "file_changed")
        expect(self._started()).to_equal([])

    def _start_fails(self, error: Exception) -> Any:
        return lambda: setattr(self.printer.start_printing, "side_effect", error)

    def test_a_command_that_is_not_sent(self) -> None:
        self._at_the_last_moment(self._start_fails(CommandNotSent("")), "failed")

    def test_a_command_whose_answer_is_lost(self) -> None:
        self._at_the_last_moment(
            self._start_fails(UnexpectedPrinterResponse("")), "unsure", "on"
        )

    def test_what_was_kept_and_cannot_be_removed(self) -> None:
        self._wait()
        self._warm_enough()
        with patch(
            "mariner.server.waiting.state.remove", side_effect=state.WriteFailed("full")
        ):
            self._look()
        expect(self._started()).to_equal([])
        expect(self._shown()["ended"]["why"]).to_equal("failed")

    # -- by hand --------------------------------------------------------------

    def _cancel(self, wait: Optional[str]) -> Any:
        return self.client.post("/api/waiting/cancel", json={"id": wait})

    # -- where the file goes to the printer first ----------------------------

    def _over_the_network(self) -> Tuple[threading.Event, threading.Event]:
        """When the file is on its way, and what lets it arrive."""
        going: threading.Event
        arrives: threading.Event
        going, arrives = threading.Event(), threading.Event()

        def send(path: Any, told: Any) -> None:
            going.set()
            arrives.wait(10)
            if not told(1, 2) or self.refused:
                raise NotSent()

        self.refused = False
        self.printer.send = send
        for replaced in (
            patch("mariner.config.get_printer_link", return_value=("sdcp", "p")),
            patch("mariner.server.links.open_link", return_value=self.printer),
        ):
            self.enterContext(replaced)
        return going, arrives

    def _arrived(self) -> None:
        for thread in threading.enumerate():
            if thread.name == "file-sender":
                thread.join(10)

    def test_it_is_said_to_print_once_it_does(self) -> None:
        going, arrives = self._over_the_network()
        self._wait()
        self._warm_enough()
        self._look()
        going.wait(10)
        expect(self.told).to_equal([])
        expect(self._shown()["sending"]["file"]).to_equal("a.ctb")
        # Another one cannot be made to wait meanwhile.
        self.there.warm("17.8")
        self._refused(self._post(filename="b.ctb", warmth="wait"), "printer_not_ready")
        arrives.set()
        self._arrived()
        expect(self._started()).to_equal(["a.ctb"])
        expect(self.told).to_equal([(Event.PRINT_LAUNCHED, "a.ctb")])
        expect(self._heater()).to_equal("on")

    def test_the_heater_goes_off_if_the_printer_does_not_take_it(self) -> None:
        for by_hand in (False, True):
            printer_access.forget_everything()
            self.told.clear()
            self.there.warm("17.8")
            _, arrives = self._over_the_network()
            self.refused = True
            wait = self._wait()
            with self.subTest(by_hand=by_hand):
                if by_hand:
                    self._post(waiting=wait, warmth="ignore")
                else:
                    self._warm_enough()
                    self._look()
                arrives.set()
                self._arrived()
                expect(self._shown()["ended"]["why"]).to_equal("not_sent")
                expect(self._heater()).to_equal("off")
                expect(self.told).to_equal([(Event.PRINT_NOT_LAUNCHED, "a.ctb")])
                expect(self._started()).to_equal([])
                self._cancel(self._shown()["ended"]["id"])

    def test_a_file_a_slicer_sends_keeps_the_heater(self) -> None:
        going, arrives = self._over_the_network()
        self._wait()
        printer_access.start_print("b.ctb")
        going.wait(10)
        self.printer.get_print_status.return_value = PrintStatus(
            state=PrinterState.IDLE, receiving=True
        )
        self._look(4)
        expect(self._shown()["ended"]["why"]).to_equal("printing")
        expect(self._heater()).to_equal("on")
        self.printer.get_print_status.return_value = IDLE
        arrives.set()
        self._arrived()
        expect(self._started()).to_equal(["b.ctb"])

    def test_given_up_by_the_name_it_waited_under(self) -> None:
        # The page may not know yet that the file is on its way.
        going, arrives = self._over_the_network()
        wait = self._wait()
        self._warm_enough()
        self._look()
        going.wait(10)
        expect(self._cancel(wait).status_code).to_equal(200)
        arrives.set()
        self._arrived()
        expect(self._started()).to_equal([])
        expect(self._heater()).to_equal("off")

    def test_another_file_in_its_place_goes_by_its_own_name(self) -> None:
        going, arrives = self._over_the_network()
        self.refused = True
        wait = self._wait()
        self._post(filename="b.ctb", warmth="ignore")
        going.wait(10)
        # What waited is no more: the other one is not given up for it.
        self._refused(self._cancel(wait), "wait_over")
        expect(self._shown()["sending"]["file"]).to_equal("b.ctb")
        arrives.set()
        self._arrived()
        ended = self._shown()["ended"]
        expect((ended["file"], ended["why"])).to_equal(("b.ctb", "not_sent"))
        expect(self.told).to_equal([(Event.PRINT_NOT_LAUNCHED, "b.ctb")])

    def test_a_wait_takes_the_place_of_a_file_that_was_not_sent(self) -> None:
        _, arrives = self._over_the_network()
        arrives.set()
        self.refused = True
        self.there.warm("22")
        self._post(warmth="ignore")
        self._arrived()
        expect(self._shown()["ended"]["why"]).to_equal("not_sent")
        self.there.warm("17.8")
        self._wait()
        expect(self._shown()["ended"]).to_equal(None)

    def test_given_up_as_it_is_launched(self) -> None:
        going, arrives = self._over_the_network()
        wait: str = self._wait()
        said: List[Any] = []
        cancels: threading.Thread = threading.Thread(
            target=lambda: said.append(self._cancel(wait))
        )
        launch: Callable[..., Tuple[str, bool]] = printer_access.launch

        def slowly(*args: Any) -> Any:
            cancels.start()
            # Long enough for it to wait for its turn.
            time.sleep(0.3)
            return launch(*args)

        with patch.object(printer_access, "launch", side_effect=slowly):
            self._warm_enough()
            self._look()
        going.wait(10)
        cancels.join(10)
        arrives.set()
        self._arrived()
        expect(said[0].status_code).to_equal(200)
        expect(self._started()).to_equal([])

    def test_printed_now_then_given_up_by_the_name_it_waited_under(self) -> None:
        going, arrives = self._over_the_network()
        wait = self._wait()
        self._post(waiting=wait, warmth="ignore")
        going.wait(10)
        expect(self._cancel(wait).status_code).to_equal(200)
        arrives.set()
        self._arrived()
        expect(self._started()).to_equal([])

    def test_given_up_on_its_way_when_it_is_too_late(self) -> None:
        self._over_the_network()[1].set()
        wait: str = self._wait()
        commit: Callable[[], None] = sending.commit

        def too_late() -> None:
            commit()
            self._refused(self._cancel(wait), "wait_started")

        with patch.object(sending, "commit", side_effect=too_late):
            self._warm_enough()
            self._look()
            self._arrived()
        expect(self._started()).to_equal(["a.ctb"])

    def test_given_up_on_its_way_the_heater_goes_off(self) -> None:
        going, arrives = self._over_the_network()
        self._wait()
        self._warm_enough()
        self._look()
        going.wait(10)
        self._cancel(self._shown()["sending"]["id"])
        arrives.set()
        self._arrived()
        expect(self._heater()).to_equal("off")
        expect(self._shown()).to_equal({"waiting": None, "ended": None})
        expect(self.told).to_equal([])

    def test_giving_it_up(self) -> None:
        wait = self._wait()
        for wrong in ("other", None):
            self._refused(self._cancel(wrong), "wait_over")
        expect(self._cancel(wait).get_json()).to_equal({"waiting": None, "ended": None})
        expect(self._heater()).to_equal("off")
        self._warm_enough()
        self._look(5)
        expect((self._started(), self.told)).to_equal(([], []))
        self._refused(self._cancel(wait), "wait_over")

    def test_giving_it_up_while_it_is_looked_at(self) -> None:
        wait: str = self._wait()
        self._warm_enough()
        launch: Callable[..., None] = waiting._launch

        def and_then(which: Any) -> None:
            self._cancel(wait)
            launch(which)

        with patch("mariner.server.waiting._launch", side_effect=and_then):
            self._look()
        expect((self._started(), self.told)).to_equal(([], []))

    def test_giving_it_up_too_late(self) -> None:
        wait = self._wait()
        self._warm_enough()
        self._look()
        self._refused(self._cancel(wait), "wait_started")
        expect(self._heater()).to_equal("on")

    def test_giving_it_up_with_a_heater_that_stays_on(self) -> None:
        wait = self._wait()
        self.there.fails.add("/api/services/switch/turn_off")
        self._refused(self._cancel(wait), "wait_heater_left")
        expect(self._shown()["waiting"]).to_equal(None)

    def test_how_it_ended_is_said_until_it_was_read(self) -> None:
        self._wait()
        self.there.warm("40")
        self._look()
        ended = self._shown()["ended"]
        expect(self._cancel(ended["id"]).status_code).to_equal(200)
        expect(self._shown()["ended"]).to_equal(None)

    def test_not_waiting_any_longer(self) -> None:
        wait = self._wait()
        self._refused(self._post(waiting="other", warmth="ignore"), "wait_over")
        expect(self._started()).to_equal([])
        said = self._post(waiting=wait, warmth="ignore")
        expect(said.status_code).to_equal(200)
        expect((self._started(), self._heater())).to_equal((["a.ctb"], "on"))
        self._refused(self._post(waiting=wait, warmth="ignore"), "wait_over")
        printer_access.forget_everything()
        self._warm_enough()
        self._look(5)
        expect(self._started()).to_equal(["a.ctb"])

    def test_not_waiting_any_longer_for_another_file(self) -> None:
        wait = self._wait()
        (self.files / "a.ctb").write_bytes(b"replaced")
        self._refused(self._post(waiting=wait), "wait_file_changed")
        expect(self._started()).to_equal([])

    def test_one_at_a_time(self) -> None:
        self._wait()
        self._refused(self._post(warmth="wait", filename="b.ctb"), "already_waiting")
        expect(self._shown()["waiting"]["file"]).to_equal("a.ctb")

    def test_a_print_that_does_not_start_by_hand_ends_the_wait(self) -> None:
        self.printer.start_printing.side_effect = CommandNotSent("")
        expect(self._post(waiting=self._wait()).status_code).to_equal(500)
        self.printer.start_printing.side_effect = None
        self._given_up("failed")

    def test_a_start_by_hand_ends_what_is_said_of_the_last_wait(self) -> None:
        self._wait()
        self.there.warm("36")
        self._look()
        expect(self._shown()["ended"]["why"]).to_equal("too_hot")
        self._post(filename="b.ctb", warmth="ignore")
        expect(self._shown()["ended"]).to_equal(None)

    def test_a_print_that_may_have_started_by_hand_keeps_the_heater(self) -> None:
        self.printer.start_printing.side_effect = UnexpectedPrinterResponse("")
        self._post(waiting=self._wait())
        self.printer.start_printing.side_effect = None
        self._given_up("unsure", heater="on")

    def test_a_file_that_cannot_be_printed_takes_the_place_of_none(self) -> None:
        self._wait()
        said = self._post(filename="gone.ctb", warmth="ignore")
        self._refused(said, "file_gone", 404)
        expect(self._shown()["waiting"]["file"]).to_equal("a.ctb")

    def test_the_check_of_adhesion_is_kept_for_a_start_by_hand(self) -> None:
        said = self._post(warmth="wait", adhesion_check="true").get_json()
        with patch("mariner.server.adhesion.print_started") as adhesion:
            self._post(waiting=said["waiting"]["id"])
        adhesion.assert_called_once_with("a.ctb", True)

    def test_none_waits_while_another_print_begins(self) -> None:
        self._post(filename="b.ctb", warmth="ignore")
        self._refused(self._post(warmth="wait"), "printer_not_ready")

    def test_none_waits_right_after_another_print(self) -> None:
        self.store.start_task("b.ctb", 100)
        self.store.update_progress("b.ctb", 5, 100)
        self._refused(self._post(warmth="wait"), "printer_not_ready")
        self.store.finish_task(2)
        self._wait()

    def test_no_start_is_promised_past_the_end_of_the_wait(self) -> None:
        self._wait()
        self._look(224)
        self.there.warm("25")
        self._look()
        expect(self._shown()["waiting"]["steady_in"]).to_equal(None)

    def test_another_print_started_by_hand_takes_its_place(self) -> None:
        self._wait()
        # Asked first, and not started: the first one still waits.
        self._refused(self._post(filename="b.ctb"), "too_cold")
        expect(self._shown()["waiting"]["file"]).to_equal("a.ctb")
        self._post(filename="b.ctb", warmth="ignore")
        expect(self._shown()).to_equal({"waiting": None, "ended": None})
        expect(self._heater()).to_equal("on")
        printer_access.forget_everything()
        self._warm_enough()
        self._look(5)
        expect(self._started()).to_equal(["b.ctb"])

    # -- starting again -------------------------------------------------------

    def _starts_again(self) -> None:
        waiting.forget()
        with patch("mariner.server.waiting.threading.Thread"):
            waiting.start()

    def test_a_mariner_that_starts_again_starts_no_print(self) -> None:
        self._wait()
        self._starts_again()
        self._given_up("restarted", heater="on")
        self._starts_again()
        expect(self._shown()["ended"]).to_equal(None)

    def test_nothing_is_said_of_a_print_that_did_not_wait(self) -> None:
        self._starts_again()
        expect((self._shown()["ended"], self.told)).to_equal((None, []))

    # -- what is set up -------------------------------------------------------

    def test_without_a_heater_its_minutes_do_not_count(self) -> None:
        self._set(heater="", heater_timer="", heat_wait_minutes=5)
        self._wait()
        self._look(200)
        expect(self._shown()["ended"]).to_equal(None)

    def test_whoever_is_to_be_told_is_told(self) -> None:
        for words in home_assistant._MESSAGES.values():
            for event in (Event.PRINT_LAUNCHED, Event.PRINT_NOT_LAUNCHED):
                expect("{}" in words[event]).to_equal(True)

    def test_settings_that_make_no_sense(self) -> None:
        for changes in (
            {"warm_from": 35},
            {"warm_from": 9},
            {"warm_to": 51},
            {"warm_minutes": 0},
            {"warm_minutes": 5, "heat_wait_minutes": 5},
            {"warm_from": 22.5},
            {"wait_warm": 1},
        ):
            with self.subTest(changes):
                with self.assertRaises(home_assistant.NotValid):
                    self._set(**{**changes})
