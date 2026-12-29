import dataclasses
import json
import pathlib
import tempfile
from typing import Any, List, Tuple
from unittest import TestCase
from unittest.mock import patch

from pyexpect import expect

from mariner.file_formats.ctb import CTBFile
from mariner.server.fit import fits, misfit, too_tall
from mariner.server.providers.sdcp.history import (
    SCREEN,
    HistoryStore,
    PrintRecorder,
    TaskStatus,
)

_STAIRS: pathlib.Path = (
    pathlib.Path(__file__).parents[2] / "file_formats" / "tests" / "stairs.ctb"
)


class MisfitTest(TestCase):
    """The file was sliced for 1440 by 2560 pixels, 68.04 by 120.96 mm."""

    def setUp(self) -> None:
        self.sliced = CTBFile.read(_STAIRS)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = pathlib.Path(folder.name) / "history.json"
        self.recorder = PrintRecorder(HistoryStore(self.path))
        self.enterContext(patch("mariner.server.fit.recorder", lambda: self.recorder))
        self.resolution = self.enterContext(
            patch("mariner.config.get_sdcp_resolution", return_value="")
        )
        self.xyz_size = self.enterContext(
            patch("mariner.config.get_sdcp_xyz_size", return_value="")
        )

    def _printed(
        self,
        pixels: Tuple[int, int],
        size: Tuple[float, float],
        status: int = TaskStatus.COMPLETED,
    ) -> None:
        self.recorder.store.start_task("a.ctb", 10)
        self.recorder.store.update_progress("a.ctb", 5, 10, (pixels, size))
        self.recorder.store.finish_task(status)

    def test_nothing_is_said_while_the_printer_is_not_known(self) -> None:
        expect(misfit(self.sliced)).to_equal(None)
        self._printed((3840, 2400), (192.0, 120.0), TaskStatus.STOPPED)
        self._printed((3840, 2400), (192.0, 120.0), TaskStatus.OTHER)
        expect(misfit(self.sliced)).to_equal(None)

    def test_a_print_taller_than_the_printer_goes_is_told(self) -> None:
        for goes, told in (
            ("", None),
            ("68x120", None),
            ("68x120x0", None),
            ("68x120x160", None),
            # As high as it goes, or a hair more.
            (f"68x120x{self.sliced.height_mm - 0.05}", None),
            (f"68x120x{self.sliced.height_mm - 1}", self.sliced.height_mm - 1),
        ):
            with self.subTest(goes):
                self.xyz_size.return_value = goes
                expect(too_tall(self.sliced)).to_equal(told)

    def test_nothing_is_said_without_a_history_or_settings(self) -> None:
        with patch("mariner.server.fit.recorder", return_value=None):
            expect(misfit(self.sliced)).to_equal(None)

    def test_another_number_of_pixels_is_another_printer(self) -> None:
        self._printed((3840, 2400), (192.0, 120.0))
        expect(misfit(self.sliced)).to_equal(
            {
                "differs": "resolution",
                "file": [1440, 2560],
                "printer": [3840, 2400],
                "sliced_for": "ELEGOO MARS Pro",
            }
        )

    def test_the_same_pixels_on_another_size_is_another_printer(self) -> None:
        self._printed((1440, 2560), (74.0, 131.0))
        found = misfit(self.sliced)
        assert found is not None
        expect((found["differs"], found["file"], found["printer"])).to_equal(
            ("size", [68.04, 120.96], [74.0, 131.0])
        )

    def test_screens_that_are_nearly_alike_are_told_apart(self) -> None:
        self._printed((1440, 2564), (68.04, 120.96))
        expect(misfit(self.sliced) is None).to_equal(False)

    def test_slicers_that_say_it_otherwise_are_not_other_printers(self) -> None:
        for pixels, size in (
            ((1440, 2560), (68.04, 120.96)),
            ((1440, 2560), (68.0, 121.0)),
            ((2560, 1440), (120.96, 68.04)),
            ((1440, 2560), (0.0, 0.0)),
            ((1440, 2562), (68.04, 120.96)),
        ):
            with self.subTest(pixels=pixels, size=size):
                self.recorder = PrintRecorder(
                    HistoryStore(self.path.with_name(f"{pixels}{size}.json"))
                )
                self._printed(pixels, size)
                expect(misfit(self.sliced)).to_equal(None)

    def test_one_print_that_completed_like_it_is_enough(self) -> None:
        self._printed((1440, 2560), (68.04, 120.96))
        self._printed((3840, 2400), (192.0, 120.0))
        expect(misfit(self.sliced)).to_equal(None)

    def test_it_is_said_to_fit_only_what_the_settings_give(self) -> None:
        self._printed((1440, 2560), (68.04, 120.96))
        for pixels, size, fit in (
            ("", "", False),
            ("2560x1440", "", False),
            ("", "120.96x68.04x150", False),
            ("2560x1440", "120.96x68.04x150", True),
            ("3840x2400", "192x120x150", False),
            ("3840x2400", "120.96x68.04x150", False),
            ("2560x1440", "192x120x150", False),
        ):
            with self.subTest(pixels=pixels, size=size):
                self.resolution.return_value = pixels
                self.xyz_size.return_value = size
                expect(misfit(self.sliced)).to_equal(None)
                expect(fits(self.sliced)).to_equal(fit)
        self.resolution.return_value = "2560x1440"
        self.xyz_size.return_value = "120.96x68.04x150"
        silent = dataclasses.replace(self.sliced, resolution=(0, 0))
        expect(fits(silent)).to_equal(False)

    def test_it_is_compared_to_the_screen_it_comes_closest_to(self) -> None:
        self._printed((1440, 2560), (74.0, 131.0))
        self._printed((3840, 2400), (192.0, 120.0))
        found = misfit(self.sliced)
        assert found is not None
        expect((found["differs"], found["printer"])).to_equal(("size", [74.0, 131.0]))

    def test_a_size_is_let_through_up_to_two_hundredths_off(self) -> None:
        for width, differs in ((69.3, None), (69.6, "size")):
            with self.subTest(width=width):
                self.xyz_size.return_value = f"{width}x120.96x150"
                found = misfit(self.sliced)
                expect(found and found["differs"]).to_equal(differs)

    def test_a_history_that_is_not_text_is_no_history(self) -> None:
        self.path.write_bytes(b"\xff\xfe\x00")
        with self.assertLogs("mariner", "WARNING"):
            self.recorder = PrintRecorder(HistoryStore(self.path))
        expect(misfit(self.sliced)).to_equal(None)

    def test_the_settings_tell_the_printer_before_any_print(self) -> None:
        for resolution, xyz_size, differs in (
            ("3840x2400", "", "resolution"),
            ("1440 x 2560", "192x120x200", "size"),
            ("", "192x120x200", "size"),
            ("1440x2560", "68.04x120.96x150", None),
            ("1440X2560", "", None),
            ("0x0", "0x0x0", None),
            ("wide", "infxnanx1", None),
            ("infx2560", "", None),
        ):
            with self.subTest(resolution=resolution, xyz_size=xyz_size):
                self.resolution.return_value = resolution
                self.xyz_size.return_value = xyz_size
                found = misfit(self.sliced)
                expect(found and found["differs"]).to_equal(differs)

    def test_a_file_that_names_no_printer(self) -> None:
        self._printed((3840, 2400), (192.0, 120.0))
        found = misfit(dataclasses.replace(self.sliced, printer_name=""))
        assert found is not None
        expect(found["sliced_for"]).to_equal(None)

    def test_a_history_that_was_tampered_with_teaches_nothing(self) -> None:
        self._printed((3840, 2400), (192.0, 120.0))
        entries = json.loads(self.path.read_text())
        spoilt: List[Any] = [None, "wide", [1, 2], [1, 2, "3", 4], [1, 2, True, 4]]
        spoilt += [[1, 2, float("nan"), 4], [float("inf"), 2, 3, 4]]
        spoilt += [[10**400, 2, 3, 4], [-1, 2, 3, 4]]
        for screen in spoilt:
            with self.subTest(screen=screen):
                entries[0]["extra"][SCREEN] = screen
                self.path.write_text(json.dumps(entries))
                self.recorder = PrintRecorder(HistoryStore(self.path))
                expect(misfit(self.sliced)).to_equal(None)
