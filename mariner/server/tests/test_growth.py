import json
import shutil
import subprocess
from pathlib import Path
from typing import Any, Callable, List, Optional, Tuple
from unittest import skipUnless
from unittest.mock import patch

from freezegun import freeze_time
from pyexpect import expect

from mariner.file_formats.tests.drawing import HEIGHT as SCREEN_HEIGHT
from mariner.file_formats.tests.drawing import WIDTH as SCREEN_WIDTH
from mariner.file_formats.tests.drawing import ctb_file, draw
from mariner.printer import PrinterState, PrintStatus
from mariner.server import cameras, film, growth, home_assistant, homekit, state
from mariner.server import timelapse
from mariner.server.home_assistant import Event
from mariner.server.outgoing import Problem
from mariner.server.tests.scene import (
    BEFORE_MM,
    Look,
    Model,
    Piece,
    column,
    picture,
    seen_from,
)
from mariner.server.tests.test_timelapse import RIBBON, Kept
from mariner.server.under_the_plate import HEIGHT, WIDTH
from mariner.tests.logs import expect_warnings, messages

URL = "/api/cameras/settings/growth"
# Of a file that is drawn: a tenth of a millimetre is a point.
WIDE: bytes = draw([(100, 100, 200, 200)])
THIN: bytes = draw([(100, 100, 120, 200)])
# Each of its layers stands for more than a real one, for the file to be small.
LAYER_MM = 1.0
LAYERS = 100
_Step = Callable[[int], Look]
# Up to where a lost print is told: a loss is not looked for from the first layer.
_LONG = range(2, 90, 5)


class _Printing(Kept):
    """A print of layers of 1 mm, and a camera that sees it as it is drawn."""

    def setUp(self) -> None:
        super().setUp()
        self.said = expect_warnings(self, "mariner.server.growth")
        growth.forget()
        self.addCleanup(growth.forget)
        self.told: List[str] = []
        self.state: PrinterState = PrinterState.PRINTING
        self.height: Optional[float] = BEFORE_MM
        self.seen: bytes = b""
        self.problem: Optional[str] = None
        self.at_the_top = True
        self.taken = 0
        self.draw: Callable[[Look, int], bytes] = picture
        files = self.root / "files"
        files.mkdir()
        self.file: Path = files / "a.ctb"
        self._sliced([WIDE] * LAYERS)
        history = timelapse.recorder()
        for replaced in (
            patch("mariner.config.get_files_directory", return_value=files),
            patch.object(growth, "recorder", return_value=history),
            patch.object(growth, "last_known", self._known),
            patch.object(growth, "_REST_SECS", 0),
            patch.object(timelapse, "read_status", self._status),
            patch.object(cameras, "take", self._take),
            patch.object(timelapse, "_picture_at_the_top", self._at_the_top),
            # The camera gives them small and grey already.
            patch.object(film, "small_grey", lambda given, *_: given or None),
            patch.object(film, "can_be_made", return_value=True),
            patch.object(home_assistant, "tell", self._heard),
        ):
            self.enterContext(replaced)
        self.clock = self.enterContext(freeze_time("2026-01-01 12:00:00"))
        cameras.add(RIBBON)
        self.camera: str = cameras.cameras()[0]["id"]
        self._choose(self.camera)

    def _heard(self, event: Event, file: str, expected: bool = False) -> None:
        if event is Event.PRINT_NOT_GROWING:
            self.told.append(file)

    def _sliced(self, layers: List[bytes], **header: Any) -> None:
        self.file.write_bytes(ctb_file(layers, layer_height_mm=LAYER_MM, **header))

    def _made_of(self, *pieces: Piece, layers: int = LAYERS) -> None:
        """The file of what ``seen_from`` draws of these."""

        def drawn(layer: int) -> bytes:
            boxes = []
            for since, until, (x, y, width, deep) in pieces:
                if since < layer <= until:
                    left = SCREEN_WIDTH / 2 + (x - width / 2) / _POINT_MM
                    top = SCREEN_HEIGHT / 2 - (y + deep / 2) / _POINT_MM
                    right, bottom = left + width / _POINT_MM, top + deep / _POINT_MM
                    boxes.append((round(left), round(top), round(right), round(bottom)))
            return draw(boxes)

        self._sliced(
            [drawn(layer) for layer in range(1, layers + 1)],
            bed_size_x_mm=SCREEN_WIDTH * _POINT_MM,
            bed_size_y_mm=SCREEN_HEIGHT * _POINT_MM,
        )

    def _known(self) -> Tuple[PrintStatus, float]:
        return PrintStatus(state=self.state), 1.0

    def _status(self) -> Tuple[PrintStatus, str]:
        return PrintStatus(state=self.state, z_pos_mm=self.height), "a.ctb"

    def _take(self, camera: cameras.Camera) -> bytes:
        self.taken += 1
        if self.problem is not None:
            raise Problem(self.problem)
        return self.seen

    def _at_the_top(self, camera: cameras.Camera) -> Optional[timelapse.Taken]:
        return timelapse.Taken(self._take(camera), self.at_the_top)

    def _finished(self, camera: cameras.Camera) -> Optional[timelapse.Taken]:
        """A picture, and the print over by the time it is there."""
        self.store.finish_task(3)
        return self._at_the_top(camera)

    def _paused(self, camera: cameras.Camera) -> Optional[timelapse.Taken]:
        self.state = PrinterState.PAUSED
        return self._at_the_top(camera)

    def _choose(self, camera: Optional[str]) -> None:
        answer = self.client.post(URL, json={"camera": camera})
        expect(answer.status_code).to_equal(200)

    def _begins(self, file: str = "a.ctb") -> str:
        """The print begins, the plate still high."""
        task_id = self.store.start_task(file, LAYERS)
        assert task_id is not None
        self.store.update_progress(file, 1, LAYERS)
        self.height, self.seen = BEFORE_MM, self.draw(Look(BEFORE_MM), 99)
        growth.look()
        return task_id

    def _again(self) -> None:
        """The next print begins."""
        self.state = PrinterState.PRINTING
        self.store.finish_task(1)
        growth.look()
        self._begins()

    def _has_a_timelapse(self) -> None:
        with state.keeping():
            kept = {"camera": self.camera, "secs": 15}
            state.write("timelapse.json", json.dumps(kept).encode())

    def _at(self, layer: int, look: Look, file: str = "a.ctb") -> None:
        self.clock.tick(growth.LEAST_SECS + 1)
        self.store.update_progress(file, layer, LAYERS)
        self.height, self.seen = float(layer), self.draw(look, layer)
        growth.look()

    def _goes_on(self, at: _Step, layers: Any = _LONG) -> None:
        for layer in layers:
            self._at(layer, at(layer))

    def _status_of_it(self) -> Tuple[bool, Optional[str]]:
        said = self.client.get(URL).get_json()
        return said["watching"], said["why_not"]


_COLUMN: Model = column(60)
# Of a file as large as a plate.
_POINT_MM = 0.6
_TALL = 1000.0


def _as_drawn(layer: int) -> Look:
    """A sound print of what ``seen_from`` draws."""
    return Look(layer, _COLUMN, resin=90)


def _sound(layer: int) -> Look:
    return Look(layer, _COLUMN)


class WatchTest(_Printing):
    def test_a_print_that_came_off_is_told_once(self) -> None:
        self._begins()
        expect(self._status_of_it()).to_equal((True, None))
        self._goes_on(Look)
        expect(self.told).to_equal(["a.ctb"])
        shown = growth.shown()
        assert shown is not None
        expect(shown["file"]).to_equal("a.ctb")
        # Nor is the camera asked again.
        taken = self.taken
        self._goes_on(Look, (91, 96))
        expect((self.taken, len(self.told))).to_equal((taken, 1))

    def test_nothing_is_ever_sent_to_the_printer(self) -> None:
        self._begins()
        with patch("mariner.server.printer_access.printer_session") as session, patch(
            "mariner.server.printer_access.stop_print"
        ) as stop, patch("mariner.server.printer_access.pause_print_if") as pause:
            self._goes_on(Look)
        expect(len(self.told)).to_equal(1)
        for command in (session, stop, pause):
            command.assert_not_called()

    def test_a_sound_print_is_only_said_to_be_watched(self) -> None:
        self._begins()
        self._goes_on(_sound)
        expect((self.told, growth.shown())).to_equal(([], None))
        expect(self._status_of_it()).to_equal((True, None))

    def test_thin_layers_lead_to_nothing(self) -> None:
        self._sliced([WIDE] * 5 + [THIN] * (LAYERS - 5))
        self._begins()
        self._goes_on(Look)
        expect((self.told, self._status_of_it())).to_equal(([], (True, None)))

    def test_many_small_pieces_are_not_a_large_one(self) -> None:
        small = draw([(x, 100, x + 20, 120) for x in range(10, 300, 25)])
        self._sliced([small] * LAYERS)
        self._begins()
        self._goes_on(Look)
        expect(self.told).to_equal([])

    def test_a_file_whose_layers_cannot_be_read_is_not_watched(self) -> None:
        self.file.write_bytes(b"not a file to print")
        self._begins()
        self._goes_on(Look)
        expect((self.told, self._status_of_it())).to_equal(([], (False, "layers")))

    def test_layers_that_do_not_hold_together_lead_to_nothing(self) -> None:
        self._sliced([WIDE, WIDE, WIDE[:-4]] + [WIDE[:-4]] * (LAYERS - 3))
        self._begins()
        self._goes_on(Look)
        expect((self.told, self._status_of_it())).to_equal(([], (True, "layers")))

    def test_a_print_begun_with_the_plate_low_is_not_watched(self) -> None:
        for height, why in ((30.0, "low"), (None, "no_height")):
            self.store.finish_task(1)
            growth.look()
            self.store.start_task("a.ctb", LAYERS)
            self.height = height
            growth.look()
            expect(self._status_of_it()).to_equal((False, why))
        self._goes_on(Look)
        expect((self.told, self.taken)).to_equal(([], 0))

    def test_a_plate_that_went_down_while_the_picture_was_taken(self) -> None:
        def slow(camera: cameras.Camera) -> bytes:
            self.height = 20.0
            return self.seen

        with patch.object(cameras, "take", slow):
            self._begins()
        expect(self._status_of_it()).to_equal((False, "low"))

    def test_a_print_under_way_before_is_left_alone(self) -> None:
        self._begins()
        self._goes_on(_sound, (2, 7))
        # Meepearl starts again.
        growth.forget()
        self._goes_on(Look, range(12, 90, 5))
        expect((self.told, self._status_of_it())).to_equal(([], (False, "late")))

    def test_the_next_print_begins_anew(self) -> None:
        self._begins()
        self._goes_on(Look)
        self.store.finish_task(1)
        growth.look()
        expect(growth.shown() is not None).to_equal(True)
        self._begins()
        expect(growth.shown()).to_equal(None)
        self._goes_on(Look)
        expect(self.told).to_equal(["a.ctb"] * 2)

    def test_a_print_that_is_paused_is_not_looked_at(self) -> None:
        self._begins()
        self._goes_on(_sound, (2, 7))
        taken = self.taken
        self.state = PrinterState.PAUSED
        self._goes_on(Look, (12, 12, 12, 12))
        expect((self.taken, self.told)).to_equal((taken, []))
        self.state = PrinterState.PRINTING
        self._goes_on(_sound, range(12, 40, 5))
        expect((self.taken > taken, self.told)).to_equal((True, []))

    def test_the_camera_is_asked_only_after_enough_height_and_time(self) -> None:
        self._begins()
        self._at(2, _sound(2))
        taken = self.taken
        # Two millimetres more, then five in no time.
        self._at(4, _sound(4))
        expect(self.taken).to_equal(taken)
        self._at(7, _sound(7))
        self.store.update_progress("a.ctb", 12, LAYERS)
        growth.look()
        expect(self.taken).to_equal(taken + 1)

    def test_a_camera_that_fails_for_a_while(self) -> None:
        self._begins()
        self._goes_on(_sound, range(2, 53, 5))
        self.problem = "no_answer"
        self._goes_on(Look, (57, 62))
        expect(self._status_of_it()).to_equal((True, "no_answer"))
        self.problem = None
        self._goes_on(Look, (67, 72, 77))
        expect((self.told, self._status_of_it()[1])).to_equal((["a.ctb"], None))

    def test_a_camera_that_fails_at_first_is_asked_again_while_there_is_time(
        self,
    ) -> None:
        self.problem = "no_answer"
        self._begins()
        expect(self._status_of_it()).to_equal((False, "no_answer"))
        self.problem = None
        growth.look()
        expect(self._status_of_it()).to_equal((True, None))

    def test_in_the_dark_the_print_is_not_watched(self) -> None:
        self._begins()
        self._goes_on(lambda layer: Look(layer, light=0.05))
        expect((self.told, self._status_of_it())).to_equal(([], (True, "dark")))
        self.store.finish_task(1)
        growth.look()
        self.store.start_task("a.ctb", LAYERS)
        self.height, self.seen = BEFORE_MM, picture(Look(BEFORE_MM, light=0.05))
        growth.look()
        expect(self._status_of_it()).to_equal((False, "dark"))

    def test_a_picture_that_is_not_of_a_lift_is_not_compared(self) -> None:
        self._begins()
        self.at_the_top = False
        self._goes_on(Look)
        expect((self.told, self._status_of_it())).to_equal(([], (True, "no_lift")))

    def test_the_pictures_of_the_timelapse_are_used(self) -> None:
        self._has_a_timelapse()
        task_id = self._begins()
        taken = self.taken
        path = self.root / "one.jpg"
        for layer in _LONG:
            path.write_bytes(picture(Look(layer), layer))
            timelapse._last_kept = timelapse.Kept(
                self.camera, task_id, layer, True, path
            )
            self.store.update_progress("a.ctb", layer, LAYERS)
            self.clock.tick(growth.LEAST_SECS + 1)
            growth.look()
        expect((self.told, self.taken)).to_equal((["a.ctb"], taken))

    def test_a_sound_print_seen_from_above_is_not_taken_for_a_lost_one(self) -> None:
        """The edge of the plate that is nearest hides the model at first, and
        climbs as if nothing were there."""
        for distance, up in ((200, 80), (250, 160), (300, 200)):
            for where in ((0.0, 0.0, 40.0, 30.0), (0.0, 40.0, 20.0, 20.0)):
                with self.subTest(distance=distance, up=up, where=where):
                    self.draw = seen_from(distance, up, (0, _TALL, where))
                    self._again()
                    self._goes_on(_as_drawn)
                    expect(self.told).to_equal([])

    def test_a_lost_print_seen_from_above_is_told_once_it_can_be(self) -> None:
        self.draw = seen_from(250, 120, (0, _TALL, (0, 0, 40, 30)))
        self._begins()
        self._goes_on(Look, range(2, 50, 5))
        expect(self.told).to_equal([])
        self._goes_on(Look, range(52, 90, 5))
        expect(self.told).to_equal(["a.ctb"])

    def test_a_part_that_ends_before_one_behind_it_is_not_a_loss(self) -> None:
        """Its end climbs with the plate, and nothing is seen beneath until
        what is behind comes into sight."""
        behind = (0.0, _TALL, (0.0, 40.0, 40.0, 20.0))
        for front in (
            (0.0, 50.0, (0.0, -40.0, 40.0, 20.0)),
            # Of the same model: it joins the one behind.
            (0.0, 50.0, (0.0, -10.0, 40.0, 100.0)),
            # Too thin to be watched itself, and hides nothing less.
            (0.0, 50.0, (0.0, -40.0, 60.0, 4.0)),
        ):
            self._made_of(front, behind)
            for distance, up in ((200, 80), (250, 80), (300, 160)):
                with self.subTest(front=front, distance=distance, up=up):
                    self.draw = seen_from(distance, up, front, behind)
                    self._again()
                    self._goes_on(_as_drawn, range(2, 98, 4))
                    expect(self.told).to_equal([])

    def test_a_part_that_ends_at_a_corner_is_not_a_loss(self) -> None:
        """Those beside it still go as far to the front and to the left."""
        pieces = (
            (0.0, 50.0, (-45.0, -35.0, 30.0, 25.0)),
            (0.0, _TALL, (-45.0, 35.0, 30.0, 25.0)),
            (0.0, _TALL, (45.0, -35.0, 30.0, 25.0)),
        )
        self._made_of(*pieces)
        for turned, distance, up in ((45, 250, 80), (30, 250, 120), (60, 250, 120)):
            with self.subTest(turned=turned, distance=distance, up=up):
                self.draw = seen_from(distance, up, *pieces, turned=turned)
                self._again()
                self._goes_on(_as_drawn, range(2, 98, 4))
                expect(self.told).to_equal([])

    def test_a_rod_that_goes_on_in_front_does_not_hide_that_the_rest_ended(
        self,
    ) -> None:
        pieces = (
            (0.0, 50.0, (0.0, -40.0, 40.0, 20.0)),
            (0.0, _TALL, (0.0, -49.0, 1.0, 1.0)),
            (0.0, _TALL, (0.0, 40.0, 40.0, 20.0)),
        )
        self._made_of(*pieces)
        for up in (120, 160):
            with self.subTest(up=up):
                self.draw = seen_from(300, up, *pieces)
                self._again()
                self._goes_on(_as_drawn, range(2, 98, 4))
                expect(self.told).to_equal([])

    def test_a_loss_is_still_told_after_a_part_has_ended(self) -> None:
        self._made_of(
            (0, 20, (0, -40, 40, 20)), (0, _TALL, (0, 40, 40, 20)), layers=LAYERS
        )
        self._begins()
        self._goes_on(Look, range(2, 64, 5))
        expect(self.told).to_equal([])
        self._goes_on(Look, range(67, 98, 5))
        expect(self.told).to_equal(["a.ctb"])

    def test_a_small_part_less_beside_a_large_one_changes_nothing(self) -> None:
        """Nor does one that is drawn back by a few millimetres."""
        self._made_of(
            (0, 40, (0, 0, 80, 60)),
            (40, _TALL, (0, 0, 68, 48)),
            *((0.0, until, (0.0, -28.0, 6.0, 10.0)) for until in (20.0, 40.0)),
        )
        self._begins()
        self._goes_on(Look, range(2, 74, 5))
        expect(self.told).to_equal(["a.ctb"])

    def test_supports_that_come_out_of_the_vat_are_not_an_empty_place(self) -> None:
        """Wide layers are printed out of sight while thin ones appear."""
        self._sliced([WIDE] * 3 + [THIN] * 27 + [WIDE] * (LAYERS - 30))

        def unseen(height: float) -> List[Tuple[float, float]]:
            return [] if height < 30 else [(60.0, 0.0)]

        self._begins()
        self._goes_on(lambda layer: Look(layer, unseen, rim=25))
        expect((self.told, self._status_of_it())).to_equal(([], (True, None)))

    def test_a_print_too_low_to_be_told_of_is_said_not_to_be_watched(self) -> None:
        self._sliced([WIDE] * 44)
        self._begins()
        self._at(2, _sound(2))
        expect(self._status_of_it()).to_equal((False, "short"))

    def test_nothing_is_told_of_a_print_stopped_meanwhile(self) -> None:
        for ended in (True, False):
            self._again()
            self._goes_on(Look, range(2, 50, 5))
            meanwhile = self._finished if ended else self._paused
            for layer in range(52, 90, 5):
                self.state = PrinterState.PRINTING
                with patch.object(timelapse, "_picture_at_the_top", meanwhile):
                    self._at(layer, Look(layer))
            expect((ended, self.told, growth.shown())).to_equal((ended, [], None))
        # Once it goes on, it is.
        self.state = PrinterState.PRINTING
        self._at(92, Look(92))
        expect(self.told).to_equal(["a.ctb"])

    def test_a_program_that_cannot_start_is_said(self) -> None:
        full = OSError(12, "Cannot allocate memory")
        with patch.object(film, "small_grey", side_effect=full):
            self._begins()
            expect(self._status_of_it()).to_equal((False, "not_read"))
        growth.look()
        expect(self._status_of_it()).to_equal((True, None))
        with patch.object(film, "small_grey", side_effect=full):
            self._at(2, _sound(2))
        expect(self._status_of_it()).to_equal((True, "not_read"))

    def test_without_a_picture_of_the_timelapse_one_is_taken(self) -> None:
        self._has_a_timelapse()
        self._begins()
        taken = self.taken
        self._at(2, Look(2))
        # The timelapse is given the time to.
        expect(self.taken).to_equal(taken)
        self._goes_on(Look)
        expect((self.told, self.taken > taken)).to_equal((["a.ctb"], True))

    def test_a_video_that_failed_does_not_stop_the_sharing(self) -> None:
        self._has_a_timelapse()
        timelapse._given_up.add("f" * 32)
        timelapse._note(None)
        expect(timelapse.takes_from(self.camera)).to_equal(True)
        timelapse._note("no_room")
        expect(timelapse.takes_from(self.camera)).to_equal(False)

    def test_without_the_program_that_reads_pictures(self) -> None:
        with patch.object(film, "can_be_made", return_value=False):
            self._begins()
            expect(self._status_of_it()).to_equal((False, "no_video_tool"))
        expect(self.taken).to_equal(0)

    def test_nothing_is_looked_at_without_a_camera(self) -> None:
        for removes in (False, True):
            self._choose(self.camera)
            if removes:
                cameras.remove(self.camera)
            else:
                self._choose(None)
            self._begins()
            self._goes_on(Look, (2, 7))
        expect((self.taken, self._status_of_it())).to_equal((0, (False, None)))

    def test_a_clock_put_right_changes_nothing(self) -> None:
        self._begins()
        self._goes_on(Look, (2, 7))
        with patch("time.time", return_value=0.0):
            self._goes_on(Look, range(12, 90, 5))
        expect(self.told).to_equal(["a.ctb"])

    def test_home_calls_somebody_for_it(self) -> None:
        expect(Event.PRINT_NOT_GROWING in homekit._NEEDS_YOU).to_equal(True)


class PageTest(_Printing):
    def setUp(self) -> None:
        super().setUp()
        self.print_id: str = self._begins()
        self._goes_on(Look)

    def _seen(self, print_id: Any) -> Any:
        return self.client.post("/api/growth/seen", json={"id": print_id})

    def _restarts(self) -> None:
        growth.forget()
        growth._load()

    def test_the_status_of_the_print_carries_it(self) -> None:
        idle = (PrintStatus(state=PrinterState.IDLE), "")
        with patch("mariner.server.api.shared_status", return_value=idle), patch(
            "mariner.server.api.note_status", return_value=(0.0, {})
        ):
            said = self.client.get("/api/print_status").get_json()
            expect(said["not_growing"]).to_equal(growth.shown())
            growth.forget()
            said = self.client.get("/api/print_status").get_json()
            expect("not_growing" in said).to_equal(False)

    def test_it_is_put_away_for_this_print(self) -> None:
        for other in ("another", None, 3):
            self._seen(other)
        self.client.post("/api/growth/seen", json=[])
        expect(growth.shown() is not None).to_equal(True)
        expect(self._seen(self.print_id).get_json()).to_equal({"not_growing": None})
        self._restarts()
        self._goes_on(Look, (91, 96))
        expect((growth.shown(), len(self.told))).to_equal((None, 1))

    def test_it_is_still_said_after_a_restart_and_not_told_again(self) -> None:
        before = growth.shown()
        self._restarts()
        self._goes_on(Look, (91, 96))
        expect((growth.shown(), len(self.told))).to_equal((before, 1))

    def test_what_is_kept_damaged_is_passed_over(self) -> None:
        for held in (b"{", b"[]", b"{}", b'{"print_id":1,"file":"a","since":1}'):
            with state.keeping():
                state.write("not_growing.json", held)
            self._restarts()
            expect(growth.shown()).to_equal(None)
        expect(len(messages(self.said))).to_equal(5)

    def test_a_card_that_cannot_be_written_to_keeps_nothing_from_being_told(
        self,
    ) -> None:
        self.store.finish_task(1)
        growth.look()
        self._begins()
        with patch.object(state, "write", side_effect=OSError(28, "Full")):
            self._goes_on(Look)
        expect((len(self.told), growth.shown() is not None)).to_equal((2, True))


class SettingsTest(_Printing):
    def test_it_is_off_to_begin_with(self) -> None:
        (state.directory() / "growth.json").unlink()
        said = self.client.get(URL).get_json()
        expect(said).to_equal(
            {
                "camera": None,
                "can_be_made": True,
                "prints_followed": True,
                "watching": False,
                "why_not": None,
            }
        )

    def test_it_goes_with_its_camera(self) -> None:
        expect(self.client.get(URL).get_json()["camera"]).to_equal(self.camera)
        cameras.remove(self.camera)
        expect(self.client.get(URL).get_json()["camera"]).to_equal(None)

    def test_what_is_not_one_is_refused(self) -> None:
        for given in (None, [], {}, {"camera": "nobody"}, {"camera": 1}):
            answer = self.client.post(URL, json=given)
            expect((answer.status_code, answer.get_json()["code"])).to_equal(
                (400, "growth_not_valid")
            )
        expect(growth.saved()).to_equal({"camera": self.camera})

    def test_what_is_damaged_is_off(self) -> None:
        for kept in (b"{", b"[]", b'{"camera": 3}'):
            with state.keeping():
                state.write("growth.json", kept)
            expect(self.client.get(URL).get_json()["camera"]).to_equal(None)

    def test_it_is_set_up_from_the_local_network_alone(self) -> None:
        away = {"REMOTE_ADDR": "203.0.113.7"}
        for answer in (
            self.client.get(URL, environ_overrides=away),
            self.client.post(URL, json={"camera": None}, environ_overrides=away),
        ):
            expect(answer.status_code).to_equal(403)
        expect(growth.saved()).to_equal({"camera": self.camera})


@skipUnless(bool(shutil.which("ffmpeg")), "needs ffmpeg")
class SmallGreyTest(Kept):
    def _jpeg(self, grey: bytes) -> bytes:
        """*grey* as a camera would give it: larger, and in a JPEG file."""
        command = ["ffmpeg", "-v", "error", "-f", "rawvideo", "-pix_fmt", "gray"]
        command += ["-s", f"{WIDTH}x{HEIGHT}", "-i", "pipe:0", "-vf"]
        command += ["scale=1280:960:out_range=pc,format=yuvj420p", "-q:v", "4"]
        command += ["-frames:v", "1", "-f", "mjpeg", "pipe:1"]
        return subprocess.run(
            command, input=grey, capture_output=True, check=True
        ).stdout

    def test_a_lost_print_is_told_from_real_jpeg_files(self) -> None:
        for model, lost in ((None, True), (_COLUMN, False)):
            small = [
                film.small_grey(self._jpeg(picture(look, seed)), WIDTH, HEIGHT)
                for seed, look in enumerate(
                    [Look(BEFORE_MM)] + [Look(h, model) for h in range(1, 32, 6)]
                )
            ]
            before, *after = [one or b"" for one in small]
            rows = [growth.empty_rows(before, one) for one in after]
            expect(growth.is_left_behind(rows)).to_equal(lost)

    def test_the_greys_are_those_of_the_picture(self) -> None:
        drawn = picture(Look(BEFORE_MM, noise=0))
        found = film.small_grey(self._jpeg(drawn), WIDTH, HEIGHT)
        assert found is not None
        off = sum(abs(a - b) for a, b in zip(drawn, found)) / len(drawn)
        expect(off < 3).to_equal(True)

    def test_what_is_not_a_picture_gives_none(self) -> None:
        for given in (b"", b"\xff\xd8\xff nothing", b"file:///etc/hostname"):
            expect(film.small_grey(given, WIDTH, HEIGHT)).to_equal(None)
