import pathlib
import threading
from typing import Any, Optional
from unittest.mock import ANY, Mock, call, patch

from freezegun import freeze_time
from pyexpect import expect
from pyfakefs.fake_filesystem_unittest import TestCase

from mariner import config
from mariner.config import _get_config
from mariner.exceptions import CommandNotSent, UnexpectedPrinterResponse
from mariner.file_formats.layers import UnreadableLayers
from mariner.printer import ChiTuPrinter, PrinterState, PrintStatus
from mariner.server import adhesion, following, printer_access
from mariner.server.api import reset_progress_tracking
from mariner.server.app import app
from mariner.server.home_assistant import Event
from mariner.server.providers.sdcp import identity
from mariner.server.providers.sdcp.history import forget_recorder
from mariner.server.supports import Stretch
from mariner.server.utils import read_sliced_model_file

STAIRS: pathlib.Path = (
    pathlib.Path(__file__).parents[2] / "file_formats" / "tests" / "stairs.ctb"
)

START = "/api/printer/command/start_print?filename="


class AdhesionTest(TestCase):
    """A simulated printer, followed as the follower's thread does."""

    def setUp(self) -> None:
        contents = STAIRS.read_bytes()
        _get_config.cache_clear()
        self.addCleanup(_get_config.cache_clear)
        self.setUpPyfakefs()
        for name in ("foobar.ctb", "other.ctb"):
            self.fs.create_file(f"/mnt/usb_share/{name}", contents=contents)
        self.printer = Mock(spec=ChiTuPrinter)
        self.printer.__enter__ = Mock(return_value=self.printer)
        self.printer.__exit__ = Mock(return_value=None)
        self.find_stretch = Mock(return_value=Stretch(pause_at=11, no_later_than=19))
        for replaced in (
            patch(
                "mariner.server.printer_access.ChiTuPrinter", return_value=self.printer
            ),
            patch(
                "mariner.server.api.read_cached_sliced_model_file",
                side_effect=read_sliced_model_file,
            ),
            patch(
                "mariner.server.providers.sdcp.history.default_path",
                return_value=pathlib.Path("/srv/h.json"),
            ),
            patch("mariner.server.auth.let_in", return_value=True),
            patch.dict(app.config, WTF_CSRF_ENABLED=False),
            patch("mariner.server.adhesion.find_stretch", self.find_stretch),
            patch.dict(config.overrides, adhesion_check=True),
        ):
            self.enterContext(replaced)
        for forget in (
            printer_access.forget_everything,
            reset_progress_tracking,
            forget_recorder,
            identity._machine_seed.cache_clear,
            adhesion.forget,
        ):
            forget()
            self.addCleanup(forget)
        self.client = app.test_client()
        self.follower = following.Follower()
        self.clock = self.enterContext(freeze_time("2026-01-01 12:00:00"))
        self._idle()

    # ---- the printer ----

    def _says(
        self, state: PrinterState, layer: int, filename: str = "foobar.ctb"
    ) -> None:
        # foobar.ctb: 400 layers of 0.05 mm.
        self.printer.get_selected_file.return_value = filename
        self.printer.get_print_status.return_value = PrintStatus(
            state=state,
            current_byte=832745,
            total_bytes=832745,
            z_pos_mm=round(layer * 0.05, 2),
            counters_seen=True,
        )

    def _idle(self) -> None:
        self.printer.get_print_status.return_value = PrintStatus(
            state=PrinterState.IDLE, counters_seen=True
        )

    # ---- what happens ----

    def _start(self, query: str = "", filename: str = "foobar.ctb") -> None:
        answer = self.client.post(f"{START}{filename}{query}")
        expect(answer.status_code).to_equal(200)
        self._searched()

    def _searched(self) -> None:
        for thread in threading.enumerate():
            if thread.name == "adhesion-check":
                thread.join(5)

    def _look(self) -> None:
        self.clock.tick(5)
        self.follower.look_if_due()

    def _print_layers(
        self, first: int, last: int, filename: str = "foobar.ctb"
    ) -> None:
        """Ten seconds a layer."""
        for layer in range(first, last + 1):
            self._says(PrinterState.PRINTING, layer, filename)
            self._look()
            self._look()

    def _pauses(self) -> int:
        return int(self.printer.pause_printing.call_count)

    def _shown(self) -> Any:
        self.clock.tick(5)
        return self.client.get("/api/print_status").get_json()["adhesion_check"]

    # ---- the pause ----

    def test_paused_once_at_the_layer_found(self) -> None:
        self._start()
        self._print_layers(1, 10)
        expect(self._pauses()).to_equal(0)
        expect(self._shown()).to_equal({"progress": "planned", "pause_at": 11})
        self._print_layers(11, 11)
        expect(self._pauses()).to_equal(1)
        expect(self._shown()).to_equal({"progress": "asked", "pause_at": 11})
        self._says(PrinterState.PAUSED, 11)
        self._look()
        expect(self._shown()).to_equal({"progress": "paused", "pause_at": 11})
        # Nobody comes: it stays so.
        for _ in range(200):
            self._look()
        expect(adhesion.under_way()).to_equal(True)
        expect(self._shown()).to_equal({"progress": "paused", "pause_at": 11})
        # Resumed, still among the supports: not paused again.
        self._print_layers(11, 30)
        expect(self._shown()).to_equal(None)
        expect(self._pauses()).to_equal(1)
        self.printer.resume_printing.assert_not_called()
        self.printer.stop_printing.assert_not_called()

    def test_somebody_is_called_once_it_is_paused(self) -> None:
        told = self.enterContext(patch("mariner.server.home_assistant.tell"))
        for first_seen_by_the_page in (False, True):
            told.reset_mock()
            self._start()
            self._print_layers(1, 11)
            expect(Event.CHECK_PAUSE in [c.args[0] for c in told.mock_calls]).to_equal(
                False
            )
            self._says(PrinterState.PAUSED, 11)
            if first_seen_by_the_page:
                self._shown()
            self._look()
            self._look()
            self._shown()
            expect(
                [c for c in told.mock_calls if c.args[0] == Event.CHECK_PAUSE]
            ).to_equal([call(Event.CHECK_PAUSE, "foobar.ctb")])
            self._idle()
            for _ in range(30):
                self._look()

    def test_paused_with_the_page_open_too(self) -> None:
        self._start()
        for layer in range(1, 13):
            self._says(PrinterState.PRINTING, layer)
            for _ in range(2):
                # Read for the page too lately for the follower to look, but
                # for the print to check.
                self.clock.tick(3)
                self.client.get("/api/print_status")
                self.clock.tick(2)
                self.follower.look_if_due()
        expect(self._pauses()).to_equal(1)

    def test_the_first_and_last_layers_that_will_do(self) -> None:
        for layer, pauses in ((10, 0), (11, 1), (19, 1), (20, 0), (21, 0)):
            with self.subTest(layer=layer):
                self.printer.pause_printing.reset_mock()
                self._idle()
                adhesion.forget()
                printer_access.forget_everything()
                self._start()
                # Nobody looked until then.
                self._says(PrinterState.PRINTING, layer)
                self._look()
                expect(self._pauses()).to_equal(pauses)

    def test_somebody_is_told_once_that_there_was_no_pause(self) -> None:
        told = self.enterContext(patch("mariner.server.home_assistant.tell"))
        for name, layers in (("too late", [20]), ("not obeyed", [11])):
            with self.subTest(name):
                told.reset_mock()
                self._idle()
                adhesion.forget()
                printer_access.forget_everything()
                self._start()
                with self.assertLogs("mariner.server.adhesion", "WARNING"):
                    self._print_layers(layers[0], 30)
                expect(
                    [c for c in told.mock_calls if c.args[0] == Event.CHECK_MISSED]
                ).to_equal([call(Event.CHECK_MISSED, "foobar.ctb")])

    def test_too_late_is_said_and_stays_so(self) -> None:
        self._start()
        with self.assertLogs("mariner.server.adhesion", "WARNING"):
            self._print_layers(20, 20)
        expect(self._shown()).to_equal({"progress": "missed", "pause_at": 11})
        self._print_layers(12, 13)
        expect(self._pauses()).to_equal(0)

    def test_the_file_is_still_being_read(self) -> None:
        reading: threading.Event = threading.Event()
        read: threading.Event = threading.Event()

        def slow(path: pathlib.Path, wanted: Any) -> Optional[Stretch]:
            reading.set()
            read.wait(5)
            return Stretch(11, 19)

        self.find_stretch.side_effect = slow
        self.client.post(f"{START}foobar.ctb")
        reading.wait(5)
        self._print_layers(1, 12)
        expect(self._shown()).to_equal({"progress": "searching", "pause_at": None})
        expect(self._pauses()).to_equal(0)
        read.set()
        self._searched()
        self._print_layers(13, 13)
        expect(self._pauses()).to_equal(1)

    def test_nowhere_to_pause(self) -> None:
        for name, outcome in (
            ("no supports", [None]),
            ("unreadable", UnreadableLayers("")),
            ("gone", FileNotFoundError()),
        ):
            with self.subTest(name):
                self._idle()
                adhesion.forget()
                printer_access.forget_everything()
                self.find_stretch.side_effect = outcome
                with patch("mariner.server.adhesion.logger"):
                    self._start()
                self._print_layers(1, 25)
                expect(self._shown()).to_equal(
                    {"progress": "nowhere", "pause_at": None}
                )
                # Nothing is left to look at more often for.
                expect(adhesion.under_way()).to_equal(False)
        expect(self._pauses()).to_equal(0)

    # ---- the command ----

    def test_a_command_that_never_left_is_sent_again(self) -> None:
        self.printer.pause_printing.side_effect = [CommandNotSent(""), None]
        self._start()
        self._print_layers(11, 13)
        expect(self._pauses()).to_equal(2)

    def test_an_answer_that_is_lost_is_not_asked_for_again(self) -> None:
        self.printer.pause_printing.side_effect = UnexpectedPrinterResponse("")
        self._start()
        with self.assertLogs("mariner.server.adhesion", "WARNING"):
            self._print_layers(11, 13)
        expect(self._pauses()).to_equal(1)
        self._says(PrinterState.PAUSED, 13)
        self._look()
        expect(self._shown()).to_equal({"progress": "paused", "pause_at": 11})

    def test_a_print_that_goes_on_all_the_same(self) -> None:
        self._start()
        with self.assertLogs("mariner.server.adhesion", "WARNING"):
            self._print_layers(11, 22)
        expect(self._pauses()).to_equal(1)
        expect(self._shown()).to_equal({"progress": "failed", "pause_at": 11})

    def test_the_status_is_read_again_before_the_command(self) -> None:
        """What was read a moment ago is not enough to pause on."""
        now = {
            "over": lambda: self._idle(),
            "paused by somebody": lambda: self._says(PrinterState.PAUSED, 11),
            "past the supports": lambda: self._says(PrinterState.PRINTING, 20),
            "another print": lambda: self._says(PrinterState.PRINTING, 11, "other.ctb"),
            "forgotten": adhesion.forget,
        }
        for name, change in now.items():
            with self.subTest(name):
                self._idle()
                adhesion.forget()
                printer_access.forget_everything()
                self._start()
                self._says(PrinterState.PRINTING, 11)
                self.clock.tick(5)
                status = printer_access.shared_status()
                change()
                if name == "past the supports":
                    # So many layers are not believed in no time.
                    self.clock.tick(15)
                adhesion.look(*status, 11)
                expect(self._pauses()).to_equal(0)

    def test_cancelled_while_the_status_is_read_again(self) -> None:
        self._start()
        self._says(PrinterState.PRINTING, 11)
        self.clock.tick(5)
        seen = printer_access.shared_status()
        answer: PrintStatus = self.printer.get_print_status.return_value

        def forgotten_meanwhile() -> PrintStatus:
            adhesion.forget()
            return answer

        self.printer.get_print_status.side_effect = forgotten_meanwhile
        adhesion.look(*seen, 11)
        expect(self._pauses()).to_equal(0)

    # ---- which prints ----

    def test_paused_by_hand_there_it_is_not_paused_again(self) -> None:
        self._start()
        self._print_layers(9, 10)
        self._says(PrinterState.PAUSED, 12)
        self._look()
        self._print_layers(12, 19)
        expect(self._pauses()).to_equal(0)
        expect(self._shown()).to_equal(None)

    def test_paused_by_hand_before_it_is_paused_all_the_same(self) -> None:
        self._start()
        self._says(PrinterState.PAUSED, 5)
        self._look()
        self._print_layers(5, 11)
        expect(self._pauses()).to_equal(1)

    def test_a_plate_up_says_nothing_of_the_layer(self) -> None:
        for lifted_to in (12, 60, 380):
            with self.subTest(lifted_to):
                self.printer.pause_printing.reset_mock()
                self._idle()
                self._look()
                adhesion.forget()
                printer_access.forget_everything()
                self._start()
                self._print_layers(1, 8)
                self._says(PrinterState.PAUSED, lifted_to)
                for _ in range(20):
                    self._look()
                expect(self._shown()).to_equal({"progress": "planned", "pause_at": 11})
                self._print_layers(8, 11)
                expect(self._pauses()).to_equal(1)

    def test_paused_before_it_was_seen_printing(self) -> None:
        self._start()
        self._says(PrinterState.PAUSED, 60)
        self._look()
        expect(self._shown()).to_equal({"progress": "planned", "pause_at": 11})

    def test_resumed_from_the_page_before_it_is_looked_at_again(self) -> None:
        self._start()
        self._print_layers(11, 11)
        self._says(PrinterState.PAUSED, 11)
        expect(self._shown()).to_equal({"progress": "paused", "pause_at": 11})
        self._print_layers(12, 25)
        expect(self._shown()).to_equal(None)
        expect(self._pauses()).to_equal(1)

    def test_a_print_that_ended_is_not_carried_over(self) -> None:
        self._start()
        self._print_layers(1, 5)
        self._idle()
        self._look()
        # The same file, from the printer's own screen.
        self._print_layers(1, 25)
        expect(self._pauses()).to_equal(0)
        expect(self._shown()).to_equal(None)

    def test_cancelled_from_the_page_and_started_on_the_printer(self) -> None:
        self._start()
        self._print_layers(1, 5)
        self.client.post("/api/printer/command/cancel_print")
        self._print_layers(1, 25)
        expect(self._pauses()).to_equal(0)

    def test_another_file_is_another_print(self) -> None:
        self._start()
        self._print_layers(11, 12, "other.ctb")
        self._print_layers(11, 12)
        expect(self._pauses()).to_equal(0)

    def test_switched_off_then_started_again_on_the_printer(self) -> None:
        for silent_for in (30, 100, 150, 600, 40_000):
            for rests in (0, 1, 4):
                with self.subTest(silent_for=silent_for, rests=rests):
                    self.printer.pause_printing.reset_mock()
                    self._idle()
                    for _ in range(20):
                        self._look()
                    adhesion.forget()
                    printer_access.forget_everything()
                    self._start()
                    self._print_layers(1, 6)
                    self.printer.get_print_status.return_value = PrintStatus(
                        state=PrinterState.CLOSED, silent=True
                    )
                    for _ in range(silent_for // 5):
                        self._look()
                    self._idle()
                    for _ in range(rests):
                        self._look()
                    self._print_layers(1, 25)
                    expect(self._pauses()).to_equal(0)

    def test_the_file_is_no_longer_read_once_the_print_is_no_more(self) -> None:
        self._start()
        wanted = self.find_stretch.call_args.args[1]
        expect(wanted()).to_equal(True)
        adhesion.forget()
        expect(wanted()).to_equal(False)

    def test_a_print_that_mariner_did_not_start(self) -> None:
        self._print_layers(1, 25)
        expect(self._pauses()).to_equal(0)
        expect(self._shown()).to_equal(None)
        self.find_stretch.assert_not_called()

    def test_a_printer_that_still_rests_when_told_to_print(self) -> None:
        self._start()
        self.printer.get_selected_file.return_value = "foobar.ctb"
        for _ in range(2):
            self._look()
            expect(self._shown()).to_equal(None)
        self._print_layers(1, 11)
        expect(self._pauses()).to_equal(1)

    def test_a_printer_that_falls_silent(self) -> None:
        for looks, pauses in ((1, 1), (2, 1), (6, 0), (60, 0)):
            with self.subTest(looks=looks):
                self.printer.pause_printing.reset_mock()
                self._idle()
                for _ in range(20):
                    self._look()
                adhesion.forget()
                printer_access.forget_everything()
                self._start()
                self._print_layers(1, 9)
                self.printer.get_print_status.return_value = PrintStatus(
                    state=PrinterState.CLOSED, silent=True
                )
                for _ in range(looks):
                    self._look()
                expect(self._shown()).to_equal(None)
                self._print_layers(9, 14)
                expect(self._pauses()).to_equal(pauses)

    def test_no_pause_after_a_silence_is_told(self) -> None:
        told = self.enterContext(patch("mariner.server.home_assistant.tell"))
        half_answers = {
            "none": None,
            "no name": PrintStatus(state=PrinterState.PRINTING, counters_seen=True),
            "no counters": PrintStatus(state=PrinterState.IDLE),
        }
        # Begun again lower: switched off, and another print of the file.
        for half, goes_on_at, times in (
            ("none", 9, 1),
            ("none", 14, 1),
            ("none", 1, 0),
            ("no name", 9, 1),
            ("no counters", 9, 1),
        ):
            with self.subTest(half=half, goes_on_at=goes_on_at):
                told.reset_mock()
                self._idle()
                adhesion.forget()
                printer_access.forget_everything()
                self._start()
                self.printer.pause_printing.reset_mock()
                self._print_layers(1, 9)
                self.printer.get_print_status.return_value = PrintStatus(
                    state=PrinterState.CLOSED, silent=True
                )
                for _ in range(10):
                    self._look()
                answer = half_answers[half]
                if answer is not None:
                    adhesion.look(answer, "", None)
                    expect(adhesion.under_way()).to_equal(True)
                self._print_layers(goes_on_at, 30)
                expect(self._pauses()).to_equal(0)
                expect(
                    [c.args[0] for c in told.mock_calls].count(Event.CHECK_MISSED)
                ).to_equal(times)

    def test_layers_that_begin_again_are_another_print(self) -> None:
        for back_to, pauses in ((4, 1), (3, 0)):
            with self.subTest(back_to=back_to):
                self.printer.pause_printing.reset_mock()
                adhesion.forget()
                adhesion.print_started("foobar.ctb", True)
                self._searched()
                status = PrintStatus(state=PrinterState.PRINTING, counters_seen=True)
                adhesion.look(status, "foobar.ctb", 9)
                adhesion.look(status, "foobar.ctb", back_to)
                self._says(PrinterState.PRINTING, 11)
                self.clock.tick(5)
                adhesion.look(status, "foobar.ctb", 11)
                expect(self._pauses()).to_equal(pauses)

    def test_an_answer_cut_short_is_not_the_end(self) -> None:
        self._start()
        self._print_layers(1, 5)
        self.printer.get_print_status.return_value = PrintStatus(
            state=PrinterState.IDLE, counters_seen=False
        )
        self._look()
        self._print_layers(6, 11)
        expect(self._pauses()).to_equal(1)

    def test_a_silent_printer_is_asked_no_more_often_for_it(self) -> None:
        self._start()
        self._print_layers(1, 5)
        self.printer.get_print_status.return_value = PrintStatus(
            state=PrinterState.CLOSED, silent=True
        )
        before = self.printer.get_print_status.call_count
        for _ in range(120):
            self._look()
        expect(adhesion.under_way()).to_equal(True)
        asked = self.printer.get_print_status.call_count - before
        expect(asked < 20).to_equal(True)

    def test_a_print_that_is_no_more_is_not_looked_into(self) -> None:
        adhesion._search(adhesion._Check(pathlib.Path("/mnt/usb_share/foobar.ctb")))
        self.find_stretch.assert_not_called()

    def test_a_print_refused_leaves_the_one_under_way_as_it_was(self) -> None:
        self._start()
        self._print_layers(1, 5)
        answer = self.client.post(f"{START}other.ctb&adhesion_check=false")
        expect(answer.status_code).to_equal(409)
        self._print_layers(6, 11)
        expect(self._pauses()).to_equal(1)

    def test_a_start_that_was_not_confirmed(self) -> None:
        self._start()
        adhesion_before = adhesion.under_way()
        self._idle()
        printer_access.forget_everything()
        self.printer.start_printing.side_effect = UnexpectedPrinterResponse("")
        self.client.post(f"{START}other.ctb")
        expect((adhesion_before, adhesion.under_way())).to_equal((True, False))

    # ---- who asked ----

    def test_the_settings_and_the_request(self) -> None:
        for setting, query, wanted in (
            (True, "", True),
            (True, "&adhesion_check=false", False),
            (False, "", False),
            (False, "&adhesion_check=true", True),
        ):
            with self.subTest(setting=setting, query=query):
                printer_access.forget_everything()
                adhesion.forget()
                with patch.dict(config.overrides, adhesion_check=setting):
                    self._start(query)
                expect(adhesion.under_way()).to_equal(wanted)

    def test_a_request_that_says_neither(self) -> None:
        answer = self.client.post(f"{START}foobar.ctb&adhesion_check=yes")
        expect(answer.status_code).to_equal(400)
        self.printer.start_printing.assert_not_called()

    def test_nothing_where_prints_are_not_followed(self) -> None:
        details = "/api/file_details?filename=foobar.ctb"
        expect(self.client.get(details).get_json()["adhesion_check"]).to_equal(True)
        for switched_off in ("get_follow_enabled", "get_sdcp_history_enabled"):
            with self.subTest(switched_off):
                printer_access.forget_everything()
                adhesion.forget()
                with patch(f"mariner.config.{switched_off}", return_value=False):
                    self._start("&adhesion_check=true")
                    expect(adhesion.under_way()).to_equal(False)
                    told = self.client.get(details).get_json()["adhesion_check"]
                    expect(told).to_equal(None)

    def test_offered_only_where_the_layers_can_be_read(self) -> None:
        for name, wanted in (
            ("a.ctb", True),
            ("folder/A.CTB", True),
            ("a.goo", True),
            ("a.cbddlp", False),
            ("a.fdg", False),
            ("a.ctb/b.fdg", False),
        ):
            with self.subTest(name):
                expect(adhesion.can_be_done_for(name)).to_equal(wanted)

    def test_the_file_that_is_read_is_the_one_printed(self) -> None:
        self._start()
        expect(self.find_stretch.call_args_list).to_equal(
            [call(pathlib.Path("/mnt/usb_share/foobar.ctb"), ANY)]
        )


class DefaultTest(TestCase):
    def test_off_unless_switched_on(self) -> None:
        for section, expected in (
            (None, False),
            ({}, False),
            ({"enabled": True}, True),
            ({"enabled": "yes"}, False),
            (3, False),
        ):
            with self.subTest(section=section), patch(
                "mariner.config._get_config",
                return_value={} if section is None else {"adhesion_check": section},
            ), patch.dict(config.overrides, clear=True):
                expect(config.get_adhesion_check()).to_equal(expected)
                config.overrides["adhesion_check"] = not expected
                expect(config.get_adhesion_check()).to_equal(not expected)
