import time
from typing import Any, Callable, Dict, List, Optional
from unittest import TestCase
from unittest.mock import Mock, patch

from pyexpect import expect
from pyre_extensions import none_throws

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


class PlateTest(TestCase):
    answer: Any = None

    def setUp(self) -> None:
        self.warned = expect_warnings(self, "mariner.server.plate")
        for forget in (
            printer_access.forget_everything,
            waiting.forget,
            plate.forget,
        ):
            forget()
            self.addCleanup(forget)
        self.printer = Board()
        self.board = ScriptedBoard(self.printer.reply)
        for replaced in (
            patch("mariner.config._get_config", return_value={}),
            patch("mariner.server.auth.let_in", return_value=True),
            patch("mariner.printer._shared_connection", self.board.connection()),
            patch("mariner.server.plate._LOOK_EVERY_SECS", 0.001),
            patch("mariner.server.plate._SHAKE_LOOK_SECS", 0.001),
            patch("mariner.server.plate._STANDS_SECS", 0.001),
            patch("mariner.server.plate._LATE_SECS", -10),
            patch("mariner.server.plate._HOME_SECS", 0.05),
            patch.dict(app.config, WTF_CSRF_ENABLED=False),
        ):
            self.enterContext(replaced)
        self.client = app.test_client()
        self.addCleanup(self._stop)

    def _ask(self, what: str = "stir", minutes: int = 5, empty: bool = True) -> int:
        answer = self.client.post(
            "/api/plate",
            json={"what": what, "minutes": minutes, "plate_empty": empty},
        )
        self.answer = answer.get_json()
        return int(answer.status_code)

    def _press_stop(self) -> None:
        none_throws(plate._current).stopped.set()

    def _stop(self) -> None:
        moving = plate.shown()["moving"]
        if moving is not None:
            self.client.post("/api/plate/stop", json={"id": moving["id"]})
            until(lambda: plate.shown()["moving"] is None)

    def test_the_resin_is_stirred_between_two_heights(self) -> None:
        expect(self._ask()).to_equal(200)
        expect(self.answer["moving"]["what"]).to_equal("stir")
        until(lambda: len(self.printer.told) > 6)
        self._stop()
        expect(self.printer.told[:5]).to_equal(
            ["bottom", "15@300", "3@300", "15@300", "3@300"]
        )
        # High, where the next move begins, and nothing to say.
        expect(self.printer.told[-1]).to_equal("15@300")
        expect(self.client.get("/api/plate").get_json()["ended"]).to_equal(None)

    def test_it_is_over_after_the_time_that_was_asked(self) -> None:
        clock: Mock = Mock(wraps=time)
        now: float = time.monotonic()
        clock.monotonic.return_value = now
        with patch("mariner.server.plate.time", clock):
            expect(self._ask(minutes=1)).to_equal(200)
            until(lambda: len(self.printer.told) > 2)
            clock.monotonic.return_value = now + 61
            until(lambda: plate.shown()["moving"] is None)
        expect(self.printer.told[-1]).to_equal("15@300")
        expect(plate.shown()["ended"]).to_equal(None)
        expect(printer_access.plate_is_moving()).to_equal(False)

    def test_the_resin_is_stirred_with_nothing_on_the_plate(self) -> None:
        expect(self._ask(empty=False)).to_equal(409)
        expect(self.answer["code"]).to_equal("plate_not_empty")
        expect(self.printer.told).to_equal([])

    def test_it_drips_from_where_it_is_and_never_looks_for_the_bottom(self) -> None:
        expect(self._ask("drip", empty=False)).to_equal(200)
        until(lambda: len(self.printer.told) > 10)
        self._stop()
        expect(set(self.printer.told)).to_equal({"178@600", "180@600"})
        expect(self.printer.told[-1]).to_equal("180@600")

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
        expect(self.printer.told).to_equal(["bottom", "15@300"])
        # Read, it is said no more.
        self.client.post("/api/plate/stop", json={"id": ended["id"]})
        expect(plate.shown()["ended"]).to_equal(None)

    def test_nothing_is_sent_into_a_print_nor_to_one_that_restarted(self) -> None:
        # Begun on the screen of the printer, or switched off and on.
        for what in ("stir", "drip"):
            for happens, why in (
                (self.printer.prints, "printing"),
                (self.printer.restarts, "not_followed"),
            ):
                self.printer.told, self.printer.at = [], 180.0
                self.printer.after = {4: happens}
                expect(self._ask(what)).to_equal(200)
                until(lambda: plate.shown()["ended"])
                self.printer.reads = "0/0"
                expect(plate.shown()["ended"]["why"]).to_equal(why)
                expect((what, len(self.printer.told))).to_equal((what, 4))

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
            until(lambda: len(self.printer.told) > 2)
        expect(self.printer.told[:3]).to_equal(["bottom", "15@300", "3@300"])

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
        for what in ("stir", "drip"):
            self.printer.told, self.printer.at = [], 180.0
            self.printer.arrives_in = 4

            def stops() -> None:
                if len(self.printer.told) == 4 and len(self.printer.way) == 2:
                    none_throws(plate._current).stopped.set()

            with patch.object(self.printer, "on_the_way", stops), patch(
                "mariner.server.plate._LATE_SECS", 5
            ):
                expect(self._ask(what)).to_equal(200)
                until(lambda: plate.shown()["moving"] is None)
            expect((what, len(self.printer.told))).to_equal((what, 4))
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
            until(lambda: len(self.printer.told) > 2)
        expect(plate.shown()["moving"]["ends_at"] > time.time()).to_equal(True)

    def test_the_time_is_counted_from_the_bottom(self) -> None:
        clock: Mock = Mock(wraps=time)
        now: float = time.monotonic()
        clock.monotonic.return_value = now

        def much_later() -> None:
            clock.monotonic.return_value = now + 90

        self.printer.after = {2: much_later}
        with patch("mariner.server.plate.time", clock):
            expect(self._ask(minutes=1)).to_equal(200)
            until(lambda: len(self.printer.told) > 6)
            self._stop()

    def test_one_that_says_yes_before_it_is_down_is_waited_for(self) -> None:
        # 0 since it was switched on, and all of the way down still to go.
        self.printer.at, self.printer.arrives_in = 0.0, 200
        # What a move takes, 3 seconds at most, is not enough: a tenth is left.
        self.printer.after = {2: lambda: setattr(self.printer, "arrives_in", 0)}
        with patch("mariner.server.plate._HOME_SECS", 5), patch(
            "mariner.server.plate._LATE_SECS", -2.9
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

    def test_meepearl_is_not_updated_meanwhile(self) -> None:
        self._ask()
        expect(updating._why_not_now()).to_equal("update_plate_moving")
        self._stop()
        expect(updating._why_not_now()).to_equal(None)

    def test_a_print_does_not_wait_if_it_began_while_that_was_asked(self) -> None:
        def slow() -> Dict[str, Any]:
            self._ask()
            return {}

        with patch("mariner.server.waiting.home_assistant.set_up", side_effect=slow):
            with patch("mariner.server.waiting.printable_relative_path"), patch(
                "mariner.server.waiting._version_of", return_value=("a", 1, 1)
            ), patch("mariner.server.waiting.is_on", return_value=False):
                with self.assertRaises(PlateMoves):
                    waiting.ask("a.ctb", None, 3600)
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
        for minutes in (0, 16):
            expect(self._ask(minutes=minutes)).to_equal(400)
        expect(self._ask("dance")).to_equal(400)
        expect(
            self.client.post("/api/plate/stop", json={"id": "x"}).status_code
        ).to_equal(409)
        far = self.client.get("/api/plate", environ_base={"REMOTE_ADDR": "203.0.113.5"})
        expect(far.status_code).to_equal(403)
        expect(self.printer.told).to_equal([])
