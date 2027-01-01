import threading
import time
from itertools import product
from typing import Any, Callable, Dict, List, Optional
from unittest import TestCase
from unittest.mock import Mock, patch

from pyexpect import expect
from pyre_extensions import none_throws

from mariner import exchanges
from mariner.exceptions import PlateMoves
from mariner.server import plate, printer_access, updating, waiting
from mariner.server.app import app
from mariner.server.tests.broker import until
from mariner.tests.logs import expect_warnings
from mariner.tests.wire import ScriptedBoard


class Board:
    """The board of a printer whose plate goes where it is told, at once."""

    def __init__(self) -> None:
        # As one that was used says it, up from its last print.
        self.at: Optional[float] = 180.0
        self.told: List[str] = []
        self.follows = True
        # What it reads of a file, and how much there is.
        self.reads = "0/0"
        self.homes: Optional[str] = "ok"
        # Where it goes, once it was asked so many times where it is.
        self.arrives_in = 0
        self.way: List[float] = []
        # For how many questions it says nothing, once told to find the bottom.
        self.off_for = 0
        self.when_off: Callable[[], None] = lambda: None
        # Done just after so many moves.
        self.after: Dict[int, Callable[[], None]] = {}

    def reply(self, command: str) -> Optional[str]:
        if command == "M4000":
            if "bottom" in self.told and self.off_for > 0:
                self.off_for -= 1
                self.when_off()
                return None
            if self.way:
                self.at = self.way.pop(0)
                self.on_the_way()
            where = "" if self.at is None else f"X:0.000 Y:0.000 Z:{self.at:.3f} "
            return f"ok B:0/0 {where}F:0/0 D:{self.reads}/0"
        if command.startswith("M33"):
            return "Error:It's not printing now!"
        if command.startswith("G28"):
            self.told.append("bottom")
            if self.homes is not None:
                self.goes_to(0.0)
            return self.homes
        if command.startswith("G0"):
            _, height, speed = command.split()
            self.told.append(f"{float(height[1:]):g}@{speed[1:]}")
            if self.follows:
                self.goes_to(float(height[1:]))
            self.after.pop(len(self.told), lambda: None)()
        return "ok"

    def goes_to(self, height: float) -> None:
        at = self.way[-1] if self.way else self.at or 0.0
        if self.arrives_in == 0:
            self.way.clear()
            self.at = height
        for step in range(1, self.arrives_in + 1):
            self.way.append(at + (height - at) * step / self.arrives_in)

    def on_the_way(self) -> None:
        """Replaced by what happens then."""

    def prints(self) -> None:
        self.reads = "5/1000"

    def restarts(self) -> None:
        self.at = 0.0

    def is_lost(self) -> None:
        self.restarts()
        self.follows = False


# As they are, and not as the tests have them.
ASKED_AFTER_SECS: float = plate._ASKED_AFTER_SECS
TAKES_SECS: float = plate._TAKES_SECS

# Off the film, once the bottom of the vat was found.
RISES = ["0.5@6", "0.7@6", "1@16", "1.4@48", "2@132", "3@300", "15@300"]


class PlateTest(TestCase):
    answer: Any = None
    # What the printer goes by while it is tried.
    clock: Any = None

    def setUp(self) -> None:
        self.warned = expect_warnings(self, "mariner.server.plate")
        for forget in (
            printer_access.forget_everything,
            waiting.forget,
            plate.forget,
        ):
            forget()
            self.addCleanup(forget)
        self.stirred = Mock()
        self.printer = Board()
        self.board = ScriptedBoard(self.printer.reply)
        for replaced in (
            patch("mariner.config._get_config", return_value={}),
            patch("mariner.server.auth.let_in", return_value=True),
            patch("mariner.server.plate.standing.was_stirred", self.stirred),
            patch("mariner.printer._shared_connection", self.board.connection()),
            patch("mariner.server.plate._LOOK_EVERY_SECS", 0.001),
            patch("mariner.server.plate._SHAKE_LOOK_SECS", 0.001),
            patch("mariner.server.plate._STANDS_SECS", 0.001),
            patch("mariner.server.plate._LATE_SECS", -10),
            patch("mariner.server.plate._STIR_SECS", -10),
            # One vibration at a time.
            patch("mariner.server.plate._VIBRATES_SECS", 0.001),
            patch("mariner.server.plate._RESTS_SECS", 0.001),
            patch("mariner.server.plate._HOME_SECS", 0.05),
            patch("mariner.server.plate._STAYS_NEAR_SECS", 0.001),
            # It goes at once, whatever it is told.
            patch("mariner.server.plate._TAKES_SECS", 0),
            patch("mariner.server.plate._ASKED_AFTER_SECS", 0.0),
            patch.dict(app.config, WTF_CSRF_ENABLED=False),
        ):
            self.enterContext(replaced)
        self.client = app.test_client()
        self.addCleanup(self._stop)

    def _ask(
        self,
        what: str = "stir",
        minutes: int = 5,
        empty: bool = True,
        heat: bool = False,
    ) -> int:
        answer = self.client.post(
            "/api/plate",
            json={
                "what": what,
                "minutes": minutes,
                "plate_empty": empty,
                "heat": heat,
            },
        )
        self.answer = answer.get_json()
        return int(answer.status_code)

    def _down_to(self, height: float) -> Any:
        return patch(
            "mariner.config._get_config",
            return_value={"plate": {"stir_down_to_mm": height}},
        )

    def _press_stop(self) -> None:
        none_throws(plate._current).stopped.set()

    def _stop(self) -> None:
        moving = plate.shown()["moving"]
        if moving is not None:
            self.client.post("/api/plate/stop", json={"id": moving["id"]})
            until(lambda: plate.shown()["moving"] is None)

    def test_the_resin_is_stirred_between_two_heights(self) -> None:
        with self._down_to(3):
            expect(self._ask()).to_equal(200)
            expect(self.answer["moving"]["what"]).to_equal("stir")
            until(lambda: self.printer.told.count("15@300") > 1)
            self._stop()
        # Not to the end.
        expect(self.stirred.called).to_equal(False)
        # Low in the vat it vibrates, upwards, and little.
        expect(self.printer.told[:18]).to_equal(
            ["bottom", *RISES, "3@300"]
            + [f"{height}@300" for height in (3.5, 3, 3.4, 3, 3.3, 3, 3.25, 3)]
            + ["15@300"]
        )
        # High, where the next move begins, and nothing to say.
        expect(self.printer.told[-1]).to_equal("15@300")
        expect(self.client.get("/api/plate").get_json()["ended"]).to_equal(None)

    def _nearer(self, stops: Callable[[], bool]) -> List[str]:
        """What it is told below 3 mm, until *stops*."""
        until(stops)
        self._stop()
        told = self.printer.told[1 + len(RISES) :]  # noqa: E203
        return [one for one in told if float(one.split("@")[0]) < 3]

    def test_it_goes_the_slower_the_nearer_it_is_to_the_film(self) -> None:
        expect(self._ask()).to_equal(200)
        said = self._nearer(lambda: self.printer.told.count("15@300") > 1)
        expect(said[:10]).to_equal(
            # Whether it is as slow as told is seen first, high enough.
            ["2.6@6", "2@300", "1.4@132", "1@48", "0.7@16", "0.5@6"]
            # And back up by the same steps, each at the speed of its lowest point.
            + ["0.7@6", "1@16", "1.4@48", "2@132"]
        )
        at = self.printer.told.index("2@132", 9) + 1
        expect(self.printer.told[at:][:2]).to_equal(["3@300", "15@300"])
        expect(plate.shown()["ended"]).to_equal(None)

    def test_it_goes_down_to_the_film_a_few_times_if_that_is_asked(self) -> None:
        asked = {"what": "stir", "minutes": 5, "plate_empty": True, "heat": False}
        touches = {**asked, "touch_film": True}
        said = self.client.post("/api/plate", json={**touches, "vat_checked": False})
        expect((said.status_code, said.get_json()["code"])).to_equal(
            (409, "vat_not_checked")
        )
        for wrong in ({"what": "drip"}, {"vat_checked": 1}, {"touch_film": 1}):
            said = self.client.post(
                "/api/plate", json={**touches, "vat_checked": True, **wrong}
            )
            expect(said.status_code).to_equal(400)
        expect(self.printer.told).to_equal([])
        said = self.client.post("/api/plate", json={**touches, "vat_checked": True})
        expect(said.status_code).to_equal(200)
        said = self._nearer(lambda: self.printer.told.count("0.5@6") > 9)
        lowest = [one for one in said if one in ("0@6", "0.5@6")]
        # Down by 0.5 mm, and up by it as slowly.
        expect(lowest[:11]).to_equal(["0.5@6", "0@6", "0.5@6"] * 3 + ["0.5@6"] * 2)

    def test_how_near_it_goes_can_be_set(self) -> None:
        with self._down_to(1.2):
            self._ask()
            said = self._nearer(lambda: self.printer.told.count("15@300") > 1)
        expect(said[:6]).to_equal(
            ["2.6@6", "2@300", "1.4@132", "1.2@83", "1.4@83", "2@132"]
        )

    def test_it_goes_no_lower_where_it_was_to_stop_before_it_is_tried(self) -> None:
        with self._down_to(2.8):
            self._ask()
            expect(self.answer["stirs_down_to"]).to_equal(3)
            expect(
                self._nearer(lambda: self.printer.told.count("15@300") > 2)
            ).to_equal([])

    def test_the_film_is_out_of_reach_where_it_is_kept_higher_up(self) -> None:
        with self._down_to(1):
            said = self.client.post(
                "/api/plate",
                json={
                    "what": "stir",
                    "minutes": 5,
                    "plate_empty": True,
                    "heat": False,
                    "touch_film": True,
                    "vat_checked": True,
                },
            )
        expect((said.status_code, said.get_json()["code"])).to_equal(
            (409, "film_out_of_reach")
        )
        expect(self.printer.told).to_equal([])

    def _tried(
        self, goes: Callable[[], None], takes: Callable[[bytes], float]
    ) -> List[str]:
        """What a printer is told from its trial on. By its own clock, on which
        it *goes* somewhere when told to go slowly, and each command *takes* a
        while."""
        clock: Mock = Mock(wraps=time)
        clock.now = time.monotonic()
        clock.monotonic.side_effect = lambda: clock.now

        def sleeps(secs: float) -> None:
            clock.now += secs

        clock.sleep.side_effect = sleeps
        self.clock = clock
        reply: Callable[[str], Optional[str]] = self.board.reply

        def replies(command: str) -> Optional[str]:
            said = reply(command)
            if self.printer.told and self.printer.told[-1] == "2.6@6":
                if command.startswith("G0"):
                    goes()
                clock.now += takes(command.encode())
            return said

        with patch("mariner.server.plate._TAKES_SECS", TAKES_SECS), patch(
            "mariner.server.plate._ASKED_AFTER_SECS", ASKED_AFTER_SECS
        ), patch("mariner.server.plate._STIR_SECS", 10), patch(
            "mariner.server.plate.time", clock
        ), patch.object(
            self.board, "reply", replies
        ):
            self._ask()
            until(
                lambda: self.printer.told.count("0.5@6") > 1 or plate.shown()["ended"]
            )
            self._stop()
        told = self.printer.told
        return told[told.index("2.6@6") :]  # noqa: E203

    def test_one_that_does_not_go_slowly_is_kept_away_from_the_film(self) -> None:
        told = self._tried(lambda: None, lambda command: 0.01)
        expect(plate.shown()["ended"]["why"]).to_equal("too_quick")
        expect(told).to_equal(["2.6@6", "3@300", "2.6@6", "15@300"])

    def test_nobody_else_asks_it_anything_while_it_is_tried(self) -> None:
        others: List[bool] = []

        def another() -> None:
            others.append(printer_access._serial_lock.acquire(blocking=False))

        def is_tried() -> bool:
            expect(self.printer.told[-1]).to_equal("2.6@6")
            thread = threading.Thread(target=another)
            thread.start()
            thread.join()
            return True

        with patch("mariner.server.plate._takes_its_time", side_effect=is_tried):
            self._ask()
            until(lambda: self.printer.told.count("0.5@6") > 1)
        expect(others).to_equal([False])

    def test_an_answer_that_is_lost_does_not_make_it_slow(self) -> None:
        # The printer is there at once, and its first answer never comes: that
        # is waited for as long as a slow one.
        lost: List[bool] = []
        waited: List[bool] = []
        reply: Callable[[str], Optional[str]] = self.board.reply

        def replies(command: str) -> Optional[str]:
            if command == "M4000" and lost:
                waited.append(lost.pop())
                return None
            return reply(command)

        with patch.object(self.board, "reply", replies):
            told = self._tried(
                lambda: lost.append(True),
                lambda command: 3.0 if waited and waited.pop() else 0.01,
            )
        expect(plate.shown()["ended"]["why"]).to_equal("too_quick")
        expect(told).to_equal(["2.6@6", "3@300", "2.6@6", "15@300"])

    def test_it_is_told_from_a_quicker_one_whatever_it_answers(self) -> None:
        speed: int
        says_yes_late: bool
        is_silent: bool
        for speed, says_yes_late, is_silent in product(
            (6, 20, 300), (False, True), (False, True)
        ):
            over_at: List[float] = [0.0]

            def goes() -> None:
                over_at[0] = self.clock.now + 0.4 * 60 / speed

            def takes(command: bytes) -> float:
                left = max(0.0, over_at[0] - self.clock.now)
                if command.startswith(b"G0"):
                    # No longer than it is waited for.
                    return min(left, 1.6) if says_yes_late else 0.0
                return min(left, 3.0) if is_silent and left else 0.05

            def replies(command: str) -> Optional[str]:
                left = max(0.0, over_at[0] - self.clock.now)
                if command == "M4000" and left > 0:
                    if is_silent and left > 3:
                        return None
                    where = 2.6 if is_silent else 2.6 + left * speed / 60
                    return f"ok B:0/0 X:0.000 Y:0.000 Z:{where:.3f} F:0/0 D:0/0/0"
                return reply(command)

            reply: Callable[[str], Optional[str]] = self.board.reply
            with self.subTest(speed=speed, late=says_yes_late, silent=is_silent):
                self.printer.told, self.printer.at = [], 180.0
                with patch.object(self.board, "reply", replies):
                    self._tried(goes, takes)
                ended = plate.shown()["ended"]
                expect(ended and ended["why"]).to_equal(
                    None if speed == 6 else "too_quick"
                )

    def test_stopped_near_the_film_it_comes_up_as_slowly(self) -> None:
        self.printer.after = {21: self._press_stop}
        self._ask()
        until(lambda: plate.shown()["moving"] is None)
        expect(self.printer.told[20:]).to_equal(
            ["1@48", "1.4@48", "2@132"] + ["3@300", "15@300"]
        )
        expect(plate.shown()["ended"]).to_equal(None)

    def test_it_is_over_after_the_time_that_was_asked(self) -> None:
        clock: Mock = Mock(wraps=time)
        now: float = time.monotonic()
        clock.monotonic.return_value = now
        with patch("mariner.server.plate.time", clock):
            expect(self._ask(minutes=1)).to_equal(200)
            until(lambda: len(self.printer.told) > 8)
            clock.monotonic.return_value = now + 61
            until(lambda: plate.shown()["moving"] is None)
        expect(self.printer.told[-1]).to_equal("15@300")
        expect(plate.shown()["ended"]).to_equal(None)
        expect(printer_access.plate_is_moving()).to_equal(False)
        until(lambda: self.stirred.called)
        # Too late to stop it: what comes after it is not given up.
        said = self.client.post(
            "/api/plate/stop", json={"id": self.answer["moving"]["id"]}
        )
        expect((said.status_code, said.get_json()["code"])).to_equal(
            (409, "plate_over")
        )

    def test_the_resin_is_stirred_with_nothing_on_the_plate(self) -> None:
        expect(self._ask(empty=False)).to_equal(409)
        expect(self.answer["code"]).to_equal("plate_not_empty")
        expect(self.printer.told).to_equal([])

    def test_it_drips_from_where_it_is_and_never_looks_for_the_bottom(self) -> None:
        expect(self._ask("drip", empty=False)).to_equal(200)
        until(lambda: self.printer.told.count("178@300") > 1)
        self._stop()
        # From wide and slow to small and quick, and back.
        lows = [float(one[:-4]) for one in self.printer.told[::2]]
        widths = [round(180 - low, 2) for low in lows[: lows.index(178.0, 1)]]
        down = [0.5, 0.4, 0.3, 0.25, 0.2, 0.17]
        expect(widths).to_equal([2.0, *down, 0.2, 0.25, 0.3, 0.4])
        expect(set(self.printer.told[1::2])).to_equal({"180@300"})
        expect(self.printer.told[-1]).to_equal("180@300")

    def test_it_does_not_rest_past_the_time_that_was_asked(self) -> None:
        clock: Mock = Mock(wraps=time)
        now: float = time.monotonic()
        clock.monotonic.return_value = now

        def almost_over() -> None:
            clock.monotonic.return_value = now + 59.9

        self.printer.after = {21: almost_over}
        with patch("mariner.server.plate.time", clock), patch(
            "mariner.server.plate._RESTS_SECS", 60
        ):
            self._ask("drip", minutes=1)
            until(lambda: len(self.printer.told) == 22)
            clock.monotonic.return_value = now + 61
            until(lambda: plate.shown()["moving"] is None, secs=2)
        for thread in threading.enumerate():
            if thread.name == "plate":
                thread.join(2)
        expect(self.stirred.called).to_equal(False)

    def test_the_heater_is_on_meanwhile_if_that_is_asked_for(self) -> None:
        for came_on in (True, False):
            with patch(
                "mariner.server.heating.drips", return_value=came_on
            ) as on, patch("mariner.server.heating.is_wanted", return_value=True):
                with patch("mariner.server.heating.drips_no_more") as over:
                    expect(self._ask("drip", 7, heat=True)).to_equal(200)
                    until(lambda: self.printer.told)
                    expect(plate.shown()["moving"]["heated"]).to_equal(came_on)
                    expect(over.called).to_equal(False)
                    self._stop()
                expect((on.call_count, on.call_args.args[0])).to_equal((1, 7))
                over.assert_called_once_with()

    def test_it_is_not_said_to_be_on_once_somebody_switched_it_off(self) -> None:
        with patch("mariner.server.heating.drips", return_value=True), patch(
            "mariner.server.heating.is_wanted", return_value=False
        ):
            self._ask("drip", heat=True)
            until(lambda: self.printer.told)
            expect(plate.shown()["moving"]["heated"]).to_equal(None)

    def test_what_the_heater_takes_to_come_on_is_not_taken_off(self) -> None:
        clock: Mock = Mock(wraps=time)
        now: float = time.monotonic()
        clock.monotonic.return_value = now

        def takes_long(minutes: int, is_stopped: Callable[[], bool]) -> bool:
            clock.monotonic.return_value = now + 50
            return not is_stopped()

        with patch("mariner.server.plate.time", clock), patch(
            "mariner.server.heating.drips", side_effect=takes_long
        ):
            self._ask("drip", minutes=1, heat=True)
            until(lambda: self.printer.told)
            expect(none_throws(plate._current).over_at).to_equal(now + 110)
            self._stop()

    def test_one_slower_than_it_is_told_is_waited_for(self) -> None:
        told: List[int] = []

        def still_moves() -> None:
            # Near enough each time, and not standing; twice the same by chance.
            self.printer.way = [179.7, 179.9, 179.9, 179.9, 179.7] + [180.0] * 4

        self.printer.after = {4: still_moves}
        with patch.object(
            self.printer, "on_the_way", lambda: told.append(len(self.printer.told))
        ), patch("mariner.server.plate._LATE_SECS", 10):
            self._ask("drip")
            until(lambda: len(self.printer.told) > 6)
        expect(told[:9]).to_equal([4] * 9)

    def test_one_that_never_stands_is_told_nothing_more(self) -> None:
        def never_stands() -> None:
            self.printer.way = [179.7, 179.9] * 1000

        self.printer.after = {4: never_stands}
        with patch("mariner.server.plate._LATE_SECS", 0.05):
            self._ask("drip")
            until(lambda: plate.shown()["moving"] is None)
        expect(plate.shown()["ended"]["why"]).to_equal("not_followed")
        expect(len(self.printer.told)).to_equal(4)

    def test_the_heater_is_left_alone_otherwise(self) -> None:
        with patch("mariner.server.heating.drips") as on, patch(
            "mariner.server.heating.drips_no_more"
        ) as over:
            self._ask("drip")
            until(lambda: self.printer.told)
            expect(plate.shown()["moving"]["heated"]).to_equal(None)
            self._stop()
        expect((on.called, over.called)).to_equal((False, False))
        # Nor for the resin to be stirred.
        expect(self._ask("stir", heat=True)).to_equal(400)

    def test_whether_there_is_a_heater_is_told(self) -> None:
        for follows, held, can in (
            (True, {"enabled": True, "heater": "switch.a"}, True),
            (False, {"enabled": True, "heater": "switch.a"}, False),
            (True, {"enabled": False, "heater": "switch.a"}, False),
            (True, {"enabled": True, "heater": ""}, False),
        ):
            with patch(
                "mariner.server.home_assistant.set_up", return_value=held
            ), patch("mariner.server.heating.can_be_seen_to", return_value=follows):
                expect(plate.shown()["can_heat"]).to_equal(can)

    def test_it_rests_after_each_sweep_and_can_be_stopped_then(self) -> None:
        with patch("mariner.server.plate._RESTS_SECS", 60):
            self._ask("drip")
            until(lambda: len(self.printer.told) == 22)
            until(lambda: plate.shown()["moving"]["per_second"] is None)
            time.sleep(0.05)
            expect(len(self.printer.told)).to_equal(22)
            self._stop()
        expect(len(self.printer.told)).to_equal(22)

    def test_how_quickly_it_vibrates_is_told(self) -> None:
        self._ask("drip")
        told: List[float] = []

        def is_told() -> bool:
            rate = plate.shown()["moving"]["per_second"]
            told.extend([] if rate is None else [rate])
            return rate is not None

        until(is_told)
        # Never more than its speed allows, for the smallest of them.
        expect(1 < told[0] < 15).to_equal(True)

    def test_a_board_that_says_yes_at_once_is_not_sent_more_than_it_can_do(
        self,
    ) -> None:
        with printer_access.printer_session() as printer:
            rate = printer.vibrate_plate(180, 179.5, 300, 50, 0.5)
        # 0.5 mm there and back at 5 mm a second, for half a second.
        expect(len(self.printer.told)).to_equal(6)
        expect(rate is not None and 4 < rate <= 5).to_equal(True)

    def test_one_that_takes_long_is_looked_at_as_often(self) -> None:
        clock: Mock = Mock(wraps=time)
        clock.now = 0.0

        def goes() -> float:
            clock.now += 0.1
            return float(clock.now)

        clock.monotonic.side_effect = goes
        clock.sleep = Mock()
        with patch("mariner.printer.time", clock):
            with printer_access.printer_session() as printer:
                rate = printer.vibrate_plate(180, 179.8, 300, 50, 0.5)
        expect(len(self.printer.told)).to_equal(6)
        expect(rate is not None and 3 < rate < 5).to_equal(True)

    def test_one_that_says_nothing_comes_back_once_it_is_seen(self) -> None:
        answers: Callable[[str], Optional[str]] = self.printer.reply

        def mute(command: str) -> Optional[str]:
            said = answers(command)
            return None if command.startswith("G0") else said

        self.board.reply = mute
        self._ask("drip")
        until(lambda: len(self.printer.told) > 6)
        self._stop()
        expect(self.printer.told[:6]).to_equal(
            ["178@300", "180@300", "179.5@300", "180@300", "179.6@300", "180@300"]
        )
        expect(plate.shown()["ended"]).to_equal(None)

    def test_one_whose_answer_is_lost_later_comes_back_as_well(self) -> None:
        answers: Callable[[str], Optional[str]] = self.printer.reply

        def loses(command: str) -> Optional[str]:
            said = answers(command)
            return None if len(self.printer.told) == 3 else said

        self.board.reply = loses
        with printer_access.printer_session() as printer:
            expect(printer.vibrate_plate(180, 179.5, 300, 5, 5)).to_equal(None)
        expect(self.printer.told).to_equal(["179.5@300", "180@300", "179.5@300"])

    def test_one_switched_on_as_it_comes_back_is_told_nothing_more(self) -> None:
        answers: Callable[[str], Optional[str]] = self.printer.reply

        def starts_again(command: str) -> Optional[str]:
            said = answers(command)
            return "start" if len(self.printer.told) == 2 else said

        self.board.reply = starts_again
        with printer_access.printer_session() as printer:
            printer.vibrate_plate(180, 179.5, 300, 5, 5)
        expect(self.printer.told).to_equal(["179.5@300", "180@300"])

    def test_one_just_switched_on_is_not_told_to_come_back(self) -> None:
        answers: Callable[[str], Optional[str]] = self.printer.reply

        def starts_again(command: str) -> Optional[str]:
            if not command.startswith("G0 Z179.5"):
                return answers(command)
            self.printer.restarts()
            return "start"

        self.board.reply = starts_again
        self._ask("drip")
        until(lambda: plate.shown()["ended"])
        expect(plate.shown()["ended"]["why"]).to_equal("not_followed")
        expect(self.printer.told).to_equal(["178@300", "180@300"])

    def test_one_switched_off_as_it_vibrates_is_not_told_to_come_back(self) -> None:
        answers: Callable[[str], Optional[str]] = self.printer.reply

        def goes_off(command: str) -> Optional[str]:
            if command.startswith("G0 Z179.5"):
                self.board.reply = lambda command: None
                return None
            return answers(command)

        self.board.reply = goes_off
        self._ask("drip")
        until(lambda: plate.shown()["ended"])
        expect(plate.shown()["ended"]["why"]).to_equal("printer_silent")
        expect(self.board.written[-1]).to_equal("M4000")
        expect(self.printer.told).to_equal(["178@300", "180@300"])

    def test_a_vibration_that_is_refused_ends_it(self) -> None:
        answers: Callable[[str], Optional[str]] = self.printer.reply
        self.board.reply = lambda command: (
            "Error: busy" if command.startswith("G0 Z179.5") else answers(command)
        )
        self._ask("drip")
        until(lambda: plate.shown()["ended"])
        expect(plate.shown()["ended"]["why"]).to_equal("refused")
        expect(self.printer.told).to_equal(["178@300", "180@300"])
        # The page of the diagnosis shows it.
        expect(exchanges.recent()[0]["answer"]).to_equal("Error ... (11 chars)")

    def test_nothing_drips_near_the_vat_or_from_no_one_knows_where(self) -> None:
        for at, why in ((20.0, "too_low"), (None, "printer_silent")):
            self.printer.at = at
            expect(self._ask("drip")).to_equal(200)
            until(lambda: plate.shown()["ended"])
            expect(plate.shown()["ended"]["why"]).to_equal(why)
        expect(self.printer.told).to_equal([])

    def test_a_plate_that_does_not_follow_is_told_nothing_more(self) -> None:
        self.printer.follows = False
        self._ask()
        until(lambda: plate.shown()["ended"])
        ended = plate.shown()["ended"]
        expect(ended["why"]).to_equal("not_followed")
        expect(self.printer.told).to_equal(["bottom", "0.5@6"])
        # Read, it is said no more.
        self.client.post("/api/plate/stop", json={"id": ended["id"]})
        expect(plate.shown()["ended"]).to_equal(None)

    def test_nothing_is_sent_into_a_print_nor_to_one_that_restarted(self) -> None:
        # Begun on the screen of the printer, or switched off and on.
        # That vibration is all that may still be sent.
        for what, sent in (("stir", 11), ("drip", 4)):
            for happens, why in (
                (self.printer.prints, "printing"),
                (self.printer.is_lost, "not_followed"),
            ):
                self.printer.told, self.printer.at = [], 180.0
                self.printer.follows = True
                self.printer.after = {10 if what == "stir" else 4: happens}
                expect(self._ask(what)).to_equal(200)
                until(lambda: plate.shown()["ended"])
                self.printer.reads = "0/0"
                expect(plate.shown()["ended"]["why"]).to_equal(why)
                expect((what, len(self.printer.told))).to_equal((what, sent))

    def test_one_switched_on_again_on_its_way_down_is_not_at_the_bottom(self) -> None:
        for says, is_stopped, off_for in (
            ("ok", False, 1),
            ("ok", False, 9),
            ("ok", True, 9),
            (None, True, 1),
            (None, True, 9),
        ):
            with self.subTest(says=says, is_stopped=is_stopped, off_for=off_for):
                self.printer.told.clear()
                self.printer.at = 180.0
                self.printer.homes = says
                self.printer.arrives_in = 0
                self.printer.off_for = off_for
                if is_stopped:
                    self.printer.when_off = self._press_stop
                with patch("mariner.server.plate._HOME_SECS", 5):
                    expect(self._ask()).to_equal(200)
                    until(lambda: plate.shown()["moving"] is None)
                expect(self.printer.told).to_equal(["bottom"])
                expect(plate.shown()["ended"]["why"]).to_equal("printer_silent")

    def test_one_that_never_answers_while_it_goes_down_is_waited_for(self) -> None:
        self.printer.homes = None
        self.printer.off_for = 4
        self.printer.when_off = self.printer.restarts
        with patch("mariner.server.plate._HOME_SECS", 5):
            expect(self._ask()).to_equal(200)
            until(lambda: len(self.printer.told) > 8)
        expect(self.printer.told[:9]).to_equal(["bottom", *RISES, "3@300"])

    def test_nor_if_the_page_was_who_asked_meanwhile(self) -> None:
        looked: Callable[[Any], Optional[float]] = plate._look
        asked: List[str] = []

        def after_the_page(printer: Any) -> Optional[float]:
            if self.printer.told == ["bottom"] and not asked:
                # All of the silence goes to somebody else.
                asked.append("page")
                self.printer.off_for = 1
                printer_access.read_status()
            return looked(printer)

        with patch("mariner.server.plate._look", side_effect=after_the_page):
            with patch("mariner.server.plate._HOME_SECS", 5):
                expect(self._ask()).to_equal(200)
                until(lambda: plate.shown()["moving"] is None)
        expect(asked).to_equal(["page"])
        expect(self.printer.told).to_equal(["bottom"])
        expect(plate.shown()["ended"]["why"]).to_equal("printer_silent")

    def test_a_move_that_is_refused_ends_it(self) -> None:
        self.printer.homes = "Error: busy"
        self._ask()
        until(lambda: plate.shown()["ended"])
        expect(plate.shown()["ended"]["why"]).to_equal("refused")
        expect(self.printer.told).to_equal(["bottom"])

    def test_stopped_on_its_way_up_it_does_not_go_down_again(self) -> None:
        moves: int
        for what, moves in (("stir", 10), ("drip", 4)):
            self.printer.told, self.printer.at = [], 180.0
            self.printer.arrives_in = 4

            def stops() -> None:
                if len(self.printer.told) == moves and len(self.printer.way) == 2:
                    none_throws(plate._current).stopped.set()

            with patch.object(self.printer, "on_the_way", stops), patch(
                "mariner.server.plate._STIR_SECS", 8
            ), patch("mariner.server.plate._LATE_SECS", 5), patch(
                "mariner.server.plate._SWEEP", ()
            ), patch(
                "mariner.server.plate._VIBRATES_LOW", 0
            ), self._down_to(
                3
            ):
                expect(self._ask(what)).to_equal(200)
                until(lambda: plate.shown()["moving"] is None)
            expect((what, len(self.printer.told))).to_equal((what, moves))
            expect(plate.shown()["ended"]).to_equal(None)
            expect(self.printer.way).to_equal([])

    def test_stopped_before_it_moved_it_does_not_move(self) -> None:
        def looked_at(printer: Any) -> float:
            self._press_stop()
            return 180.0

        with patch("mariner.server.plate._height", side_effect=looked_at):
            expect(self._ask()).to_equal(200)
            until(lambda: plate.shown()["moving"] is None)
        expect(self.printer.told).to_equal([])

    def test_no_end_is_told_before_the_bottom_is_found(self) -> None:
        self.printer.follows = False
        self.printer.homes = None
        with patch("mariner.server.plate._HOME_SECS", 5):
            self._ask()
            until(lambda: "bottom" in self.printer.told)
            expect(plate.shown()["moving"]["ends_at"]).to_equal(None)
            self.printer.follows = True
            self.printer.at = 0.0
            until(lambda: len(self.printer.told) > 8)
        expect(plate.shown()["moving"]["ends_at"] > time.time()).to_equal(True)

    def test_the_time_is_counted_from_the_bottom(self) -> None:
        clock: Mock = Mock(wraps=time)
        now: float = time.monotonic()
        clock.monotonic.return_value = now

        def much_later() -> None:
            clock.monotonic.return_value = now + 90

        self.printer.after = {8: much_later}
        with patch("mariner.server.plate.time", clock):
            expect(self._ask(minutes=1)).to_equal(200)
            until(lambda: len(self.printer.told) > 8)
            self._stop()

    def test_what_comes_before_the_bottom_does_not_count_at_all(self) -> None:
        # It would be done without having stirred, and a print would begin.
        clock: Mock = Mock(wraps=time)
        now: float = time.monotonic()
        clock.monotonic.return_value = now
        height: Callable[[Any], float] = plate._height

        def says_late(printer: Any) -> float:
            clock.monotonic.return_value = now + 90
            return height(printer)

        with patch("mariner.server.plate.time", clock), patch(
            "mariner.server.plate._height", side_effect=says_late
        ):
            self._ask(minutes=1)
            until(lambda: len(self.printer.told) > 8 or plate.shown()["moving"] is None)
            self._stop()
        expect(self.printer.told[:9]).to_equal(["bottom", *RISES, "3@300"])

    def test_one_that_says_yes_before_it_is_down_is_waited_for(self) -> None:
        # 0 since it was switched on, and all of the way down still to go.
        self.printer.at, self.printer.arrives_in = 0.0, 200
        # What a move takes, 3 seconds at most, is not enough: a tenth is left.
        self.printer.after = {2: lambda: setattr(self.printer, "arrives_in", 0)}
        with patch("mariner.server.plate._HOME_SECS", 5), patch(
            "mariner.server.plate._STIR_SECS", 0.1
        ):
            expect(self._ask()).to_equal(200)
            until(lambda: len(self.printer.told) >= 3)
            self._stop()
        expect(plate.shown()["ended"]).to_equal(None)

    def test_a_plate_that_moves_already_is_not_shaken(self) -> None:
        self.printer.at, self.printer.way = 100.0, [100.1, 100.2, 100.3, 100.4]
        self._ask("drip")
        until(lambda: plate.shown()["ended"])
        expect(plate.shown()["ended"]["why"]).to_equal("moves_already")
        expect(self.printer.told).to_equal([])

    def test_it_is_told_to_go_down_in_the_breath_that_it_rests(self) -> None:
        # Not in another conversation: a print could begin between the two.
        opens: Callable[[], Any] = printer_access.printer_session

        def opened() -> Any:
            self.board.calls.append("another")
            return opens()

        with patch("mariner.server.plate.printer_access.printer_session", opened):
            self._ask()
            until(lambda: len(self.printer.told) > 3)
            self._stop()
        said = [
            one for one in self.board.calls if one == "another" or one[:5] == "write"
        ]
        moves = [at for at, one in enumerate(said) if one[6:8] == "G2"]
        moves += [at for at, one in enumerate(said) if one == "write G90"]
        expect(len(moves) > 3).to_equal(True)
        for at in moves:
            expect((said[at - 2], said[at - 1])).to_equal(("another", "write M4000"))

    def test_zero_is_not_the_bottom_until_it_was_looked_for(self) -> None:
        # Switched on with its plate up, a printer may say 0.
        self.printer.at, self.printer.homes = 0.0, None
        self._ask()
        until(lambda: plate.shown()["ended"])
        expect(plate.shown()["ended"]["why"]).to_equal("refused")
        expect(self.printer.told).to_equal(["bottom"])

    def test_the_bottom_is_not_looked_for_by_one_that_says_no_height(self) -> None:
        self.printer.at = None
        self._ask()
        until(lambda: plate.shown()["ended"])
        expect(plate.shown()["ended"]["why"]).to_equal("printer_silent")
        expect(self.printer.told).to_equal([])

    def test_what_cannot_begin_leaves_nothing_behind(self) -> None:
        with patch(
            "mariner.server.plate.threading.Thread.start",
            side_effect=RuntimeError("can't start new thread"),
        ), self.assertRaises(RuntimeError):
            plate.begin("stir", 1)
        expect(plate.shown()["moving"]).to_equal(None)
        expect(printer_access.plate_is_moving()).to_equal(False)

    def test_who_has_it_stirred_for_a_print_is_told_how_that_ended(self) -> None:
        told: List[Any] = []

        def then(why: Optional[str], is_stopped: bool) -> None:
            told.append((why, is_stopped, printer_access.plate_is_moving()))

        def stirs(minutes: int) -> Callable[[], None]:
            self.printer.told.clear()
            told.clear()
            stops: Callable[[], None] = plate.begin("stir", minutes, then=then)
            return stops

        # That print waits: only another move than its own is refused.
        waits = {"waiting": {"file": "a.ctb"}}
        with patch("mariner.server.waiting.shown", return_value=waits):
            with self.assertRaises(plate.Refused) as refused:
                plate.begin("stir", 5)
            expect(refused.exception.code).to_equal("already_waiting")
            stirs(0)
            until(lambda: told)
        expect(told).to_equal([(None, False, False)])

        stops = stirs(5)
        until(lambda: "bottom" in self.printer.told)
        stops()
        until(lambda: told)
        expect(told).to_equal([(None, True, False)])

        self.printer.follows = False
        stirs(5)
        until(lambda: told)
        expect(told).to_equal([("not_followed", False, False)])

    def test_meepearl_is_not_updated_meanwhile(self) -> None:
        self._ask()
        expect(updating.why_not_now()).to_equal("update_plate_moving")
        self._stop()
        expect(updating.why_not_now()).to_equal(None)

    def test_a_print_does_not_wait_if_it_began_while_that_was_asked(self) -> None:
        asked: List[int] = []

        def slow() -> Dict[str, Any]:
            if not asked:
                asked.append(0)
                asked[0] = self._ask()
            return {"enabled": False, "heater": ""}

        with patch("mariner.server.waiting.home_assistant.set_up", side_effect=slow):
            with patch("mariner.server.waiting.printable_relative_path"), patch(
                "mariner.server.waiting._version_of", return_value=("a", 1, 1)
            ), patch("mariner.server.waiting.is_on", return_value=False):
                with self.assertRaises(PlateMoves):
                    waiting.ask("a.ctb", None, 3600)
        expect(asked).to_equal([200])
        expect(waiting.shown()["waiting"]).to_equal(None)

    def test_a_print_whose_time_comes_as_it_begins_leaves_no_heater_on(self) -> None:
        with self.assertLogs("mariner.server.waiting", "WARNING"):
            why = waiting._why_not(PlateMoves())
        expect(why).to_equal("failed")
        expect(why in waiting._MAYBE_PRINTING).to_equal(False)

    def test_no_print_begins_while_it_moves(self) -> None:
        self._ask()
        with self.assertRaises(PlateMoves):
            printer_access.launch("a.ctb")
        with self.assertRaises(PlateMoves):
            waiting.ask("a.ctb", None, 3600)
        expect(self._ask()).to_equal(409)
        expect(self.answer["code"]).to_equal("plate_moving")
        self._stop()
        expect(printer_access.plate_is_moving()).to_equal(False)

    def test_a_print_told_to_stop_by_anybody_stops_the_plate_too(self) -> None:
        self._ask()
        until(lambda: len(self.printer.told) > 2)
        answer = self.client.post("/api/printer/command/cancel_print")
        expect(answer.status_code).to_equal(200)
        until(lambda: plate.shown()["moving"] is None)
        expect(self.printer.told[-1]).to_equal("15@300")
        expect(plate.shown()["ended"]).to_equal(None)

    def test_it_does_not_move_while_a_print_is_about_to_begin(self) -> None:
        access = "mariner.server.plate.printer_access"
        for replaced, code in (
            (patch(f"{access}.held_back", return_value=True), "plate_not_ready"),
            (
                patch(f"{access}.file_just_started", return_value="a.ctb"),
                "plate_not_ready",
            ),
            (
                patch(
                    "mariner.server.plate.sending.path_under_way", return_value="a.ctb"
                ),
                "plate_not_ready",
            ),
            (
                patch(
                    "mariner.server.plate.waiting.shown",
                    return_value={"waiting": {"file": "a.ctb"}},
                ),
                "already_waiting",
            ),
        ):
            with self.subTest(replaced=replaced), replaced:
                expect(self._ask()).to_equal(409)
                expect(self.answer["code"]).to_equal(code)
                expect(self.printer.told).to_equal([])
                expect(printer_access.plate_is_moving()).to_equal(False)

    def test_what_has_no_answer_is_counted_whoever_asks(self) -> None:
        with printer_access.printer_session() as printer:
            before = printer.unanswered
            self.printer.homes = None
            printer.find_bottom()
            expect(printer.unanswered).to_equal(before + 1)
            # The line was lost: it may have been switched off meanwhile.
            printer._connection.disconnect()
            expect(printer.unanswered).to_equal(before + 2)

    def test_it_does_not_move_during_a_print(self) -> None:
        self.printer.prints()
        expect(self._ask()).to_equal(409)
        expect(self.answer["code"]).to_equal("plate_not_ready")
        expect(printer_access.plate_is_moving()).to_equal(False)

    def test_nor_on_a_printer_reached_by_the_network(self) -> None:
        with patch(
            "mariner.config.get_printer_link", return_value=("sdcp", "192.0.2.7")
        ):
            expect(self._ask()).to_equal(409)
        expect(self.answer["code"]).to_equal("plate_by_cable_only")

    def test_what_is_not_understood_is_refused(self) -> None:
        for minutes in (0, 31):
            expect(self._ask(minutes=minutes)).to_equal(400)
        expect(self._ask("dance")).to_equal(400)
        expect(
            self.client.post("/api/plate/stop", json={"id": "x"}).status_code
        ).to_equal(409)
        far = self.client.get("/api/plate", environ_base={"REMOTE_ADDR": "203.0.113.5"})
        expect(far.status_code).to_equal(403)
        expect(self.printer.told).to_equal([])
