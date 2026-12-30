import errno
import pathlib
import shutil
import tempfile
import threading
from typing import Any, Callable, Dict, List, Optional, Tuple
from unittest import TestCase
from unittest.mock import patch

from pyexpect import expect

from mariner.file_formats.soundness import DAMAGED, EMPTY_LAYER, Finding
from mariner.file_formats.tests.drawing import ctb_file, draw
from mariner.printer import PrinterState, PrintStatus
from mariner.server import app as application
from mariner.server import arrival, home_assistant
from mariner.server.home_assistant import Event
from mariner.tests.logs import expect_warnings, messages

SQUARE: bytes = draw([(10, 10, 60, 60)])
NOTHING: bytes = draw([])
SOUND: bytes = ctb_file([SQUARE] * 5)
HOLLOW: bytes = ctb_file([SQUARE, SQUARE, NOTHING, SQUARE])
NOT_YET: Dict[str, Any] = {"done": False, "found": None, "layer": None}
NOTHING_FOUND: Dict[str, Any] = {"done": True, "found": None, "layer": None}
FOUND: Dict[str, Any] = {"done": True, "found": EMPTY_LAYER, "layer": 3}


def _status(state: PrinterState) -> Tuple[PrintStatus, float]:
    return PrintStatus(state=state, current_byte=0, total_bytes=0), 0.0


# Before any test takes its place.
real_tell = arrival._tell


class _AtRest(TestCase):
    def setUp(self) -> None:
        self.warned = expect_warnings(self, "mariner.server.arrival")
        expect_warnings(self, "mariner.server.utils")
        self.folder = pathlib.Path(
            self.enterContext(tempfile.TemporaryDirectory())
        ).resolve()
        arrival.forget()
        self.addCleanup(arrival.forget)
        access = "mariner.server.printer_access."
        self.known = self.enterContext(
            patch(access + "last_known", return_value=_status(PrinterState.IDLE))
        )
        self.asked = self.enterContext(
            patch(
                access + "shared_status",
                return_value=(_status(PrinterState.CLOSED)[0], ""),
            )
        )
        self.may_print = self.enterContext(
            patch(access + "may_be_printing", return_value=False)
        )
        self.just_started = self.enterContext(
            patch(access + "file_just_started", return_value=None)
        )
        self.sent = self.enterContext(
            patch("mariner.server.sending.path_under_way", return_value=None)
        )
        self.told = self.enterContext(patch("mariner.server.arrival._tell"))
        self.enterContext(
            patch("mariner.config.get_files_directory", return_value=self.folder)
        )
        self.enterContext(patch("mariner.server.arrival.time.sleep"))

    def _put(self, content: bytes, name: str = "a.ctb") -> pathlib.Path:
        path = self.folder / name
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(content)
        return path

    def _arrives(self, content: bytes, name: str = "a.ctb") -> pathlib.Path:
        path = self._put(content, name)
        arrival.heard(Event.FILE_RECEIVED, name)
        return path


class ArrivalTest(_AtRest):
    def test_a_sound_file_is_gone_through_and_nothing_is_told(self) -> None:
        path = self._arrives(SOUND)
        expect(arrival.about(path)).to_equal(NOT_YET)
        expect(arrival.look_at_all()).to_equal(False)
        expect(arrival.about(path)).to_equal(NOTHING_FOUND)
        expect(self.told.called).to_equal(False)

    def test_what_is_found_in_a_file_that_arrives_is_told_once(self) -> None:
        path = self._arrives(HOLLOW, "folder/a.ctb")
        arrival.look_at_all()
        self.told.assert_called_once_with(path)
        expect(arrival.about(path)).to_equal(FOUND)
        arrival.look_at_all()
        expect(self.told.call_count).to_equal(1)

    def test_a_file_that_is_asked_about_is_told_of_by_the_page_only(self) -> None:
        path = self._put(HOLLOW)
        arrival.about(path)
        arrival.look_at_all()
        expect(arrival.about(path)).to_equal(FOUND)
        expect(self.told.called).to_equal(False)

    def test_asking_about_a_file_that_arrives_does_not_silence_it(self) -> None:
        arrival.about(self._arrives(HOLLOW))
        arrival.look_at_all()
        expect(self.told.call_count).to_equal(1)

    def test_a_file_that_cannot_be_read_is_told_of(self) -> None:
        path = self._arrives(SOUND[:-10])
        arrival.look_at_all()
        self.told.assert_called_once_with(path)

    def test_a_file_for_another_printer_is_told_of_once(self) -> None:
        for wrong in ("misfit", "too_tall", "vat_exceeded"):
            with self.subTest(wrong), patch(
                f"mariner.server.fit.{wrong}", return_value=1.0
            ):
                self.told.reset_mock()
                path = self._arrives(HOLLOW, f"{wrong}.ctb")
                arrival.look_at_all()
                self.told.assert_called_once_with(path)
                expect(arrival.about(path)).to_equal(FOUND)

    def test_one_that_takes_its_place_is_gone_through(self) -> None:
        path = self._arrives(HOLLOW)
        arrival.look_at_all()
        self._arrives(SOUND)
        expect(arrival.about(path)).to_equal(NOT_YET)
        arrival.look_at_all()
        expect(arrival.about(path)).to_equal(NOTHING_FOUND)

    def test_nothing_is_kept_of_one_replaced_meanwhile(self) -> None:
        path = self._arrives(HOLLOW)

        def replaced(*_: Any) -> Optional[Finding]:
            self._put(SOUND)
            return Finding(DAMAGED, 2)

        with patch("mariner.server.arrival.find", side_effect=replaced):
            arrival.look_at_all()
        expect(self.told.called).to_equal(False)
        expect(arrival.about(path)).to_equal(NOT_YET)

    def test_what_is_not_a_file_to_print_is_left_alone(self) -> None:
        self._arrives(b"solid", "a.stl")
        expect(arrival.look_at_all()).to_equal(False)
        expect(self.told.called).to_equal(False)

    def test_one_for_another_kind_of_printer_is_looked_at_if_asked_about(self) -> None:
        with patch("mariner.server.arrival.printed_extensions", return_value=(".sl1",)):
            path = self._arrives(HOLLOW)
            arrival.look_at_all()
            expect(self.told.called).to_equal(False)
            expect(arrival.about(path)).to_equal(NOT_YET)
            arrival.look_at_all()
            expect(arrival.about(path)).to_equal(FOUND)

    def test_one_that_is_gone_stops_nothing(self) -> None:
        self._arrives(SOUND, "gone.ctb").unlink()
        path = self._arrives(HOLLOW)
        expect(arrival.look_at_all()).to_equal(False)
        self.told.assert_called_once_with(path)

    def test_one_that_goes_while_it_is_asked_about_stops_nothing(self) -> None:
        path = self._arrives(SOUND)
        arrival.look_at_all()
        path.unlink()
        expect(arrival.about(path)).to_equal(NOT_YET)

    def test_whatever_goes_wrong_it_is_not_begun_again_and_again(self) -> None:
        for wrong, then in (
            (RuntimeError(), NOTHING_FOUND),
            (OSError(errno.EIO, "drive"), {**FOUND, "found": DAMAGED, "layer": None}),
            (OSError(errno.EMFILE, "files"), NOT_YET),
        ):
            with self.subTest(wrong), patch(
                "mariner.server.arrival.find", side_effect=wrong
            ):
                arrival.forget()
                path = self._put(SOUND)
                arrival.about(path)
                arrival.look_at_all()
                expect(arrival.about(path)).to_equal(then)

    def test_other_events_are_none_of_its_business(self) -> None:
        self._put(HOLLOW)
        arrival.heard(Event.PRINT_STARTED, "a.ctb")
        arrival.look_at_all()
        expect(self.told.called).to_equal(False)

    def test_no_more_than_so_many_wait_or_are_remembered(self) -> None:
        with patch("mariner.server.arrival.WAITING_AT_MOST", 2):
            paths = [self._arrives(SOUND, f"{n}.ctb") for n in range(3)]
            arrival.look_at_all()
        done = [arrival.about(path)["done"] for path in paths]
        expect(done).to_equal([True, True, False])
        with patch("mariner.server.arrival.AT_MOST", 1):
            arrival.look_at_all()
        done = [arrival.about(path)["done"] for path in paths]
        expect(done).to_equal([False, False, True])


class WhilePrintingTest(_AtRest):
    def test_it_waits_for_the_end_of_a_print(self) -> None:
        path = self._arrives(HOLLOW)
        self.known.return_value = _status(PrinterState.PRINTING)
        expect(arrival.look_at_all()).to_equal(True)
        expect(arrival.about(path)).to_equal(NOT_YET)
        expect(self.told.called).to_equal(False)
        self.known.return_value = _status(PrinterState.IDLE)
        expect(arrival.look_at_all()).to_equal(False)
        self.told.assert_called_once_with(path)

    def test_what_does_not_ask_to_read_the_file_is_told_at_once(self) -> None:
        self.known.return_value = _status(PrinterState.PRINTING)
        with patch("mariner.server.fit.too_tall", return_value=100.0):
            self._arrives(HOLLOW)
            for _ in range(2):
                expect(arrival.look_at_all()).to_equal(True)
        expect(self.told.call_count).to_equal(1)
        self.known.return_value = _status(PrinterState.IDLE)
        arrival.look_at_all()
        expect(self.told.call_count).to_equal(1)

    def test_what_the_printer_said_long_ago_is_asked_for_again(self) -> None:
        long_ago = arrival._LONG_AGO_SECS + 1
        self.asked.return_value = (_status(PrinterState.PRINTING)[0], "b.ctb")
        for known in (None, (_status(PrinterState.IDLE)[0], long_ago)):
            with self.subTest(known=known):
                self.asked.reset_mock()
                self.known.return_value = known
                self._arrives(SOUND)
                expect(arrival.look_at_all()).to_equal(True)
                expect(self.asked.call_count).to_equal(1)

    def test_what_the_printer_just_said_is_not_asked_for_again(self) -> None:
        self._arrives(SOUND)
        arrival.look_at_all()
        expect(self.asked.called).to_equal(False)

    def test_a_silent_printer_goes_by_what_it_was_last_known_to_do(self) -> None:
        for known in (None, _status(PrinterState.CLOSED)):
            for prints in (True, False):
                with self.subTest(known=known, prints=prints):
                    arrival.forget()
                    self.known.return_value = known
                    self.may_print.return_value = prints
                    self._arrives(SOUND)
                    expect(arrival.look_at_all()).to_equal(prints)

    def test_it_waits_while_a_file_is_started_or_sent(self) -> None:
        self._arrives(SOUND)
        self.just_started.return_value = "b.ctb"
        expect(arrival.look_at_all()).to_equal(True)
        self.just_started.return_value = None
        self.sent.return_value = "b.ctb"
        expect(arrival.look_at_all()).to_equal(True)
        self.sent.return_value = None
        expect(arrival.look_at_all()).to_equal(False)

    def test_a_print_that_begins_stops_it_in_the_middle(self) -> None:
        self._arrives(SOUND)
        looks: List[Tuple[PrintStatus, float]] = [
            _status(PrinterState.IDLE),
            _status(PrinterState.IDLE),
        ]
        self.known.side_effect = lambda: (
            looks.pop() if looks else _status(PrinterState.PRINTING)
        )
        expect(arrival.look_at_all()).to_equal(True)
        expect(looks).to_equal([])


class ToldTest(_AtRest):
    def test_home_assistant_is_told_the_name_of_the_file(self) -> None:
        path = self.folder / "folder" / "a.ctb"
        with patch("mariner.server.home_assistant.tell") as tell:
            real_tell(path)
        tell.assert_called_once_with(Event.FILE_TO_SEE, "a.ctb")
        expect(messages(self.warned)).to_equal(
            ["A file that arrived is to be looked at: 'a.ctb'"]
        )

    def test_it_can_be_said_in_each_language(self) -> None:
        for words in home_assistant._MESSAGES.values():
            expect(Event.FILE_TO_SEE in words).to_equal(True)

    def test_started_it_goes_through_what_arrives(self) -> None:
        self.enterContext(patch("mariner.server.home_assistant._listeners", []))
        look_at_all: Callable[[], bool] = arrival.look_at_all

        def look_once() -> None:
            look_at_all()
            # Ends the thread: left running, it would ask the printer as soon
            # as a later test has a file looked over.
            raise SystemExit

        self.enterContext(patch.object(arrival, "look_at_all", look_once))
        before = set(threading.enumerate())
        arrival.start()
        (started,) = set(threading.enumerate()) - before
        self._put(HOLLOW)
        home_assistant.tell(Event.FILE_RECEIVED, "a.ctb")
        started.join(10)
        expect(started.is_alive()).to_equal(False)
        self.told.assert_called_once()


class FileDetailsTest(_AtRest):
    def test_the_page_is_told(self) -> None:
        self.enterContext(patch("mariner.server.auth.let_in", return_value=True))
        client = application.app.test_client()
        shutil.copy(self._put(HOLLOW), self.folder / "b.ctb")
        with patch("mariner.config.get_sdcp_xyz_size", return_value="100x100x0.05"):
            told = client.get("/api/file_details?filename=b.ctb").get_json()
            expect(told["inside"]).to_equal(NOT_YET)
            expect(told["too_tall_mm"]).to_equal(0.05)
            arrival.look_at_all()
            told = client.get("/api/file_details?filename=b.ctb").get_json()
            expect(told["inside"]).to_equal(FOUND)
        told = client.get("/api/file_details?filename=b.ctb").get_json()
        expect(told["too_tall_mm"]).to_equal(None)
