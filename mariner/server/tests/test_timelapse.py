import json
import os
import pathlib
import shutil
import subprocess
import tempfile
import time
from contextlib import closing
from typing import Any, Callable, Iterator, List, Optional, Type
from unittest import TestCase, skipUnless
from unittest.mock import patch

from pyexpect import expect

from mariner.printer import PrinterState, PrintStatus
from mariner.server import cameras, film, state, timelapse
from mariner.server.app import app
from mariner.server.outgoing import Problem
from mariner.server.providers.sdcp.history import (
    HistoryStore,
    PrintRecorder,
    TaskStatus,
)
from mariner.server.tests.camera import PICTURE, NetworkCamera, camera_tool
from mariner.tests.logs import expect_warnings, messages

RIBBON = {"name": "Vat", "kind": "ribbon", "number": 0, "upside_down": False}
URL = "/api/cameras/settings/timelapse"


class Kept(TestCase):
    """What the tests here share: a folder, and Meepearl as just started."""

    def setUp(self) -> None:
        self.warned = expect_warnings(
            self,
            "mariner.server.cameras",
            "mariner.server.state",
            "mariner.server.timelapse",
        )
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = pathlib.Path(folder.name)
        for forget in (state.forget, cameras.forget, timelapse.forget):
            forget()
            self.addCleanup(forget)
        self.store = HistoryStore(self.root / "history.json")
        history = PrintRecorder(self.store)
        for replaced in (
            patch(
                "mariner.config.get_state_directory", return_value=str(self.root / "s")
            ),
            patch("mariner.config._get_config", return_value={}),
            patch("mariner.server.auth.let_in", return_value=True),
            patch("mariner.server.timelapse.recorder", return_value=history),
            patch("mariner.server.api.recorder", return_value=history),
            patch.dict(app.config, WTF_CSRF_ENABLED=False),
        ):
            self.enterContext(replaced)
        self.client = app.test_client()

    def folder(self) -> pathlib.Path:
        return state.directory() / "timelapse"


class Plate:
    """A printer whose plate goes up and down, a step at each question."""

    def __init__(self, heights: List[Optional[float]]) -> None:
        self.heights = heights
        self.asked = 0
        self.state: PrinterState = PrinterState.PRINTING

    def height(self) -> Optional[float]:
        return self.heights[min(self.asked, len(self.heights)) - 1]

    def read_status(self) -> Any:
        self.asked += 1
        return (PrintStatus(state=self.state, z_pos_mm=self.height()), "a.ctb")


class ShootingTest(Kept):
    def setUp(self) -> None:
        super().setUp()
        self.plate = Plate([5.0])
        self.closed = 0
        # How many pictures the camera gives at a time.
        self.most = 50
        self.camera_problem: Optional[str] = None
        for replaced in (
            patch("mariner.server.timelapse.read_status", self._read),
            patch(
                "mariner.server.timelapse.last_known",
                lambda: (PrintStatus(state=self.plate.state), 1.0),
            ),
            patch("mariner.server.cameras.burst", self._burst),
        ):
            self.enterContext(replaced)
        cameras.add(RIBBON)
        [camera] = cameras.cameras()
        self._choose(camera["id"])

    def _read(self) -> Any:
        return self.plate.read_status()

    def _burst(self, camera: cameras.Camera) -> Iterator[bytes]:
        """Each picture shows how many questions the printer was asked."""
        try:
            for _ in range(self.most):
                if self.camera_problem is not None:
                    raise Problem(self.camera_problem)
                yield PICTURE + str(self.plate.asked).encode()
        finally:
            self.closed += 1

    def _choose(self, camera: Optional[str], secs: int = 15) -> None:
        with state.keeping():
            state.write(
                "timelapse.json", json.dumps({"camera": camera, "secs": secs}).encode()
            )

    def _print(self, layer: int, total: int = 750) -> str:
        task_id = self.store.start_task("a.ctb", total)
        assert task_id is not None
        self.store.update_progress("a.ctb", layer, total)
        return task_id

    def _pictures(self) -> List[bytes]:
        paths = sorted(self.folder().glob("*/*")) if self.folder().exists() else []
        return [path.read_bytes().replace(PICTURE, b"") for path in paths]

    def test_the_picture_taken_the_highest_is_kept(self) -> None:
        # Coming down, then exposing, then up to 9.8 and down again.
        self.plate.heights = [8.0, 5.0, 5.0, 6.5, 8.0, 9.5, 9.8, 9.2, 8.0, 5.0]
        self._print(10)
        timelapse.look()
        # Taken between 9.5 and 9.8.
        expect(self._pictures()).to_equal([b"6"])
        expect(self.plate.asked).to_equal(9)
        expect(self.closed).to_equal(1)

    def test_a_plate_that_settles_is_not_going_up(self) -> None:
        # Down to 5.0, a little back, down again, then the lift, seen at 6.5.
        self.plate.heights = [9.0, 5.0, 5.4, 5.4, 4.3, 6.5, 8.0, 6.0, 4.0]
        self._print(10)
        timelapse.look()
        expect((self._pictures(), self.plate.asked)).to_equal(([b"6"], 9))

    def test_a_camera_that_starts_on_the_way_down_waits_for_the_next_lift(self) -> None:
        self.plate.heights = [9.0, 7.0, 5.0, 5.0, 7.0, 9.0, 9.0, 7.0, 5.0]
        self._print(10)
        timelapse.look()
        expect(self._pictures()).to_equal([b"6"])

    def test_the_best_so_far_is_kept_if_the_print_or_the_camera_stops(self) -> None:
        self.plate.heights = [5.0, 7.0, 9.0]
        read: Callable[[], object] = self.plate.read_status

        def ends() -> Any:
            if self.plate.asked == 3:
                self.plate.state = PrinterState.IDLE
            return read()

        self._print(10)
        with patch.object(self.plate, "read_status", ends):
            timelapse.look()
        expect(self._pictures()).to_equal([b"2"])
        self.plate.state = PrinterState.PRINTING
        self.plate.asked = 0

        def fails() -> Any:
            if self.plate.asked == 2:
                self.camera_problem = "no_answer"
            return read()

        self._print(20)
        with patch.object(self.plate, "read_status", fails):
            timelapse.look()
        expect(self._pictures()).to_equal([b"2", b"2"])

    def test_a_file_that_cannot_be_read_has_pictures_from_time_to_time(self) -> None:
        self.plate.heights = [None]
        self._print(0, total=0)
        timelapse.look()
        timelapse.look()
        expect(len(self._pictures())).to_equal(1)
        with patch("mariner.server.timelapse._BLIND_SECS", 0):
            timelapse.look()
        expect(len(self._pictures())).to_equal(2)

    def test_a_print_that_has_not_begun_its_layers_has_none(self) -> None:
        self._print(0)
        timelapse.look()
        expect(self.plate.asked).to_equal(0)

    def test_a_layer_has_one_picture_at_most(self) -> None:
        self.plate.heights = [None]
        self._print(10, total=100)
        timelapse.look()
        timelapse.look()
        expect(len(self._pictures())).to_equal(1)

    def test_nothing_is_kept_where_it_would_not_last(self) -> None:
        self._print(10)
        with patch("mariner.server.state.is_makeshift", return_value=True):
            timelapse.look()
        expect(self.plate.asked).to_equal(0)

    def test_one_is_taken_every_so_many_layers(self) -> None:
        self.plate.heights = [None]
        # 750 layers for 15 seconds of 25 pictures: every other layer.
        for layer in range(1, 8):
            self._print(layer)
            timelapse.look()
            timelapse.look()
        expect(len(self._pictures())).to_equal(4)

    def test_a_longer_video_takes_more_pictures(self) -> None:
        self.plate.heights = [None]
        self._choose(cameras.cameras()[0]["id"], secs=30)
        for layer in range(1, 8):
            self._print(layer)
            timelapse.look()
        expect(len(self._pictures())).to_equal(7)

    def test_a_plate_that_is_never_seen_to_move_is_pictured_as_it_is(self) -> None:
        self.most = 5
        self._print(10)
        timelapse.look()
        expect(self._pictures()).to_equal([b"4"])

    def test_nothing_is_taken_of_a_print_that_is_paused(self) -> None:
        self._print(10)
        self.plate.state = PrinterState.PAUSED
        timelapse.look()
        expect((self._pictures(), self.plate.asked)).to_equal(([], 0))
        # Nor of one that is paused meanwhile.
        self.plate.state = PrinterState.PRINTING
        read: Callable[[], object] = self.plate.read_status

        def paused_then() -> Any:
            if self.plate.asked == 3:
                self.plate.state = PrinterState.PAUSED
            return read()

        with patch.object(self.plate, "read_status", paused_then):
            timelapse.look()
        expect(self._pictures()).to_equal([])

    def test_nothing_is_asked_without_a_camera_chosen_and_there(self) -> None:
        self._print(10)
        [camera] = cameras.cameras()
        self._choose(None)
        timelapse.look()
        self._choose(camera["id"])
        cameras.remove(camera["id"])
        timelapse.look()
        expect((self._pictures(), self.plate.asked)).to_equal(([], 0))

    def test_nothing_is_taken_of_what_was_seen_long_ago(self) -> None:
        self._print(10)
        old = (PrintStatus(state=PrinterState.PRINTING), 31.0)
        for known in (old, None):
            with patch("mariner.server.timelapse.last_known", return_value=known):
                timelapse.look()
        expect(self.plate.asked).to_equal(0)

    def test_a_drive_almost_full_is_left_alone(self) -> None:
        self.plate.heights = [None]
        self._print(10)
        almost = shutil._ntuple_diskusage(10**10, 10**10, 400 * 1024 * 1024)
        with patch("shutil.disk_usage", return_value=almost):
            timelapse.look()
        expect(self._pictures()).to_equal([])
        expect(self.client.get(URL).get_json()["problem"]).to_equal("no_room")
        # Room again: it goes on.
        timelapse.look()
        expect(len(self._pictures())).to_equal(1)
        expect(self.client.get(URL).get_json()["problem"]).to_equal(None)

    def test_a_camera_that_fails_is_said_and_left_until_later_layers(self) -> None:
        self.plate.heights = [None]
        self.camera_problem = "no_camera"
        self._print(10)
        timelapse.look()
        expect(self.client.get(URL).get_json()["problem"]).to_equal("no_camera")
        expect(self.closed).to_equal(1)
        timelapse.look()
        expect(self.closed).to_equal(1)
        self._print(12)
        timelapse.look()
        expect(self.closed).to_equal(2)
        said = [line for line in messages(self.warned) if "problem" in line]
        expect(len(said)).to_equal(1)

    def test_the_pictures_go_on_after_a_restart(self) -> None:
        self.plate.heights = [None]
        task_id = self._print(10)
        timelapse.look()
        timelapse.forget()
        timelapse.look()
        names = sorted(path.name for path in (self.folder() / task_id).iterdir())
        expect(names).to_equal(["000000.jpg", "000001.jpg"])


class BurstTest(Kept):
    def test_the_camera_tool_is_run_once_for_all_and_ended(self) -> None:
        octal = "".join(f"\\{byte:03o}" for byte in PICTURE)
        # The last argument is where to write, with the number to fill in.
        does = f"""
for last; do :; done
echo $$ > "{self.root}/pid"
for n in 0 1 2 3; do printf '{octal}' > "$(printf "$last" $n)"; sleep 0.3; done
exec sleep 20"""
        self.enterContext(
            patch("mariner.server.cameras._STILL", camera_tool(self.root, does))
        )
        cameras.add(RIBBON)
        with closing(cameras.burst(cameras.cameras()[0])) as pictures:
            expect([next(pictures) for _ in range(3)]).to_equal([PICTURE] * 3)
        [asked] = (self.root / "asked").read_text().splitlines()
        expect("--timelapse 500 " in asked and "--nopreview" in asked).to_equal(True)
        pid = int((self.root / "pid").read_text())
        with self.assertRaises(ProcessLookupError):
            os.kill(pid, 0)
        expect(pathlib.Path(asked.split()[-1]).parent.exists()).to_equal(False)
        # And the ribbon is free again.
        expect(cameras._ribbon.locked()).to_equal(False)

    def test_a_picture_that_is_late_is_passed_over(self) -> None:
        octal = "".join(f"\\{byte:03o}" for byte in PICTURE)
        does = f"""
for last; do :; done
for n in 0 1 2; do printf '{octal}' > "$(printf "$last" $n)"; done
touch "{self.root}/ready"
exec sleep 20"""
        self.enterContext(
            patch("mariner.server.cameras._STILL", camera_tool(self.root, does))
        )
        cameras.add(RIBBON)
        folder: List[pathlib.Path] = []
        made: Type[tempfile.TemporaryDirectory[str]] = tempfile.TemporaryDirectory

        def once_ready(*args: Any, **more: Any) -> Any:
            folder.append(made(*args, **more))  # type: ignore[arg-type]
            return folder[0]

        real: Type[subprocess.Popen[bytes]] = subprocess.Popen

        def run(*args: Any, **more: Any) -> Any:
            process = real(*args, **more)
            while not (self.root / "ready").exists():
                time.sleep(0.01)
            return process

        with patch("tempfile.TemporaryDirectory", once_ready), patch(
            "subprocess.Popen", run
        ), closing(cameras.burst(cameras.cameras()[0])) as pictures:
            next(pictures)
            left = sorted(path.name for path in pathlib.Path(folder[0].name).iterdir())
        expect(left).to_equal(["said"])

    def test_the_page_sees_what_a_timelapse_takes(self) -> None:
        octal = "".join(f"\\{byte:03o}" for byte in PICTURE)
        does = f"""
for last; do :; done
printf '{octal}' > "$(printf "$last" 0)"
exec sleep 20"""
        self.enterContext(
            patch("mariner.server.cameras._STILL", camera_tool(self.root, does))
        )
        cameras.add(RIBBON)
        self.client.get("/api/cameras")
        [camera] = cameras.cameras()
        with closing(cameras.burst(camera)) as pictures:
            next(pictures)
            # The page's own is due, and does not ask for the ribbon.
            with patch("mariner.server.cameras.EVERY_SECS", 0), patch(
                "mariner.server.cameras.take", side_effect=AssertionError
            ):
                cameras.look()
            answer = self.client.get(f"/api/cameras/{camera['id']}/picture")
            expect((answer.status_code, answer.data)).to_equal((200, PICTURE))
        asked = (self.root / "asked").read_text().splitlines()
        expect(len(asked)).to_equal(1)

    def test_a_picture_is_read_once_it_is_whole_with_the_ribbon_held(self) -> None:
        octal = "".join(f"\\{byte:03o}" for byte in PICTURE)
        half = "".join(f"\\{byte:03o}" for byte in PICTURE[:8])
        does = f"""
for last; do :; done
to="$(printf "$last" 0)"
printf '{half}' > "$to"; sleep 0.4; printf '{octal}' > "$to"
exec sleep 20"""
        self.enterContext(
            patch("mariner.server.cameras._STILL", camera_tool(self.root, does))
        )
        cameras.add(RIBBON)
        with closing(cameras.burst(cameras.cameras()[0])) as pictures:
            expect(next(pictures)).to_equal(PICTURE)
            expect(cameras._ribbon.locked()).to_equal(True)

    def test_what_goes_wrong_with_the_tool_is_told(self) -> None:
        cameras.add(RIBBON)
        for does, problem in (
            ("echo 'no cameras available' >&2; exit 255", "no_camera"),
            ("exit 1", "failed"),
            ("exec sleep 20", "no_answer"),
        ):
            tool = camera_tool(self.root, does)
            with patch("mariner.server.cameras._STILL", tool), patch(
                "mariner.server.cameras._PICTURE_SECS", 0.3
            ), self.assertRaises(Problem) as raised:
                next(cameras.burst(cameras.cameras()[0]))
            expect(raised.exception.code).to_equal(problem)

    def test_a_camera_of_the_network_is_asked_again_and_again(self) -> None:
        there = NetworkCamera(self)
        cameras.add({"name": "a", "kind": "network", "address": there.address})
        with patch("mariner.server.cameras._NEXT_SECS", 0.05), patch(
            "mariner.server.cameras._BURST_SECS", 0.3
        ):
            taken = list(cameras.burst(cameras.cameras()[0]))
        expect(2 <= len(taken) <= 6).to_equal(True)
        expect(set(taken)).to_equal({PICTURE})


class VideoTest(Kept):
    def _ended(self, pictures: int = 12, content: bytes = PICTURE) -> str:
        task_id = self.store.start_task("a.ctb", 100)
        assert task_id is not None
        for _ in range(pictures):
            film.keep_picture(task_id, content)
        self.store.finish_task(TaskStatus.COMPLETED)
        return task_id

    def _tools(self, frames: str = "12", ffmpeg: str = "") -> None:
        """Stand-ins: one that writes something where it is told, and one that
        says how many pictures it found."""
        makes = f'for last; do :; done; echo video > "$last"; {ffmpeg}'
        for name, does in (("ffmpeg", makes), ("ffprobe", f"echo {frames}")):
            tool = self.root / name
            tool.write_text(f"#!/bin/sh\necho {name} >> {self.root}/ran\n{does}\n")
            tool.chmod(0o700)
            self.enterContext(patch(f"mariner.server.film._{name.upper()}", str(tool)))

    def _ran(self) -> int:
        ran = self.root / "ran"
        return len(ran.read_text().splitlines()) if ran.exists() else 0

    def _names(self) -> List[str]:
        return sorted(entry.name for entry in self.folder().iterdir())

    def test_the_video_takes_the_place_of_the_pictures(self) -> None:
        self._tools()
        task_id = self._ended()
        timelapse.look()
        expect(self._names()).to_equal([f"{task_id}.mp4"])
        [ended] = self.client.get("/api/history").get_json()["prints"]
        expect(ended["timelapse"]).to_equal(task_id)
        answer = self.client.get(f"/api/history/{task_id}/timelapse")
        expect((answer.data, answer.mimetype)).to_equal((b"video\n", "video/mp4"))
        answer.close()

    def test_a_print_without_pictures_has_no_video(self) -> None:
        self._ended(pictures=0)
        [ended] = self.client.get("/api/history").get_json()["prints"]
        expect(ended["timelapse"]).to_equal(None)
        expect(self.folder().exists()).to_equal(False)
        # Only what the history could have named is looked for.
        self.folder().mkdir(exist_ok=True)
        (self.folder() / "x.mp4").write_bytes(b"")
        for name in ("0" * 32, "x", "..%2f..%2fetc"):
            answer = self.client.get(f"/api/history/{name}/timelapse")
            expect(answer.status_code).to_equal(404)

    def test_too_few_pictures_make_no_video(self) -> None:
        self._tools()
        self._ended(pictures=film.FEWEST_PICTURES - 1)
        timelapse.look()
        expect((self._names(), self._ran())).to_equal(([], 0))

    def test_the_pictures_are_kept_if_the_video_is_not_whole(self) -> None:
        task_id = self._ended()
        for frames, ffmpeg in (("10", ""), ("N/A", ""), ("12", "exit 1")):
            self._tools(frames, ffmpeg)
            timelapse.forget()
            timelapse.look()
            expect(self._names()).to_equal([task_id])
            expect(len(list((self.folder() / task_id).iterdir()))).to_equal(12)
            expect(self.client.get(URL).get_json()["problem"]).to_equal("no_video")
        # Not tried again and again, but once more after a restart.
        ran = self._ran()
        timelapse.look()
        expect(self._ran()).to_equal(ran)
        self._tools()
        timelapse.forget()
        timelapse.look()
        expect(self._names()).to_equal([f"{task_id}.mp4"])

    def test_without_the_tool_the_pictures_wait_for_it(self) -> None:
        task_id = self._ended()
        with patch("mariner.server.film._FFMPEG", str(self.root / "none")):
            timelapse.look()
            shown = self.client.get(URL).get_json()
        expect((shown["problem"], shown["can_be_made"])).to_equal(
            ("no_video_tool", False)
        )
        self._tools()
        timelapse.look()
        expect(self._names()).to_equal([f"{task_id}.mp4"])

    def test_no_video_is_made_during_a_print(self) -> None:
        self._tools()
        self._ended()
        self.store.start_task("b.ctb", 100)
        timelapse.look()
        expect(self._ran()).to_equal(0)

    def test_a_print_that_begins_has_it_put_off(self) -> None:
        self._tools(ffmpeg=f"echo $$ > {self.root}/pid; exec sleep 20")
        task_id = self._ended()
        began = time.monotonic()
        # The print begins once the video is on its way.
        ids = iter([None, None, "b", "b", "b"])
        with patch.object(self.store, "open_task_id", lambda: next(ids)):
            timelapse.look()
        expect(time.monotonic() - began < 10).to_equal(True)
        with self.assertRaises(ProcessLookupError):
            os.kill(int((self.root / "pid").read_text()), 0)
        expect(self._names()).to_equal([task_id])
        self._tools()
        timelapse.look()
        expect(self._names()).to_equal([f"{task_id}.mp4"])

    def test_what_left_the_history_is_removed_and_nothing_else(self) -> None:
        self._tools()
        task_id = self._ended()
        timelapse.look()
        gone = "a" * 32
        film.keep_picture(gone, PICTURE)
        (self.folder() / f"{gone}.mp4").write_bytes(b"")
        (self.folder() / "notes.txt").write_bytes(b"")
        timelapse.look()
        expect(self._names()).to_equal(sorted([f"{task_id}.mp4", "notes.txt"]))
        # A history that says nothing at all may not have been read.
        with patch.object(self.store, "task_ids", return_value=[]):
            timelapse.look()
        expect(self._names()).to_equal(sorted([f"{task_id}.mp4", "notes.txt"]))

    def _real(self, size: str) -> bytes:
        made = self.root / "real.jpg"
        source = ["-f", "lavfi", "-i", f"testsrc=s={size}", "-frames:v", "1"]
        subprocess.run(["ffmpeg", "-v", "error", "-y", *source, str(made)], check=True)
        return made.read_bytes()

    def _size(self, task_id: str) -> str:
        asked = ["-show_entries", "stream=width,height", "-of", "csv=p=0"]
        video = str(self.folder() / f"{task_id}.mp4")
        done = subprocess.run(
            ["ffprobe", "-v", "error", *asked, video], capture_output=True, check=True
        )
        return done.stdout.decode().strip()

    @skipUnless(
        bool(shutil.which("ffmpeg") and shutil.which("ffprobe")), "needs ffmpeg"
    )
    def test_a_large_picture_is_made_smaller_whichever_way_it_stands(self) -> None:
        # The memory of a small computer is what the size costs.
        for size, made in (("1600x1200", "1280,960"), ("400x5120", "100,1280")):
            task_id = self._ended(content=self._real(size))
            timelapse.look()
            expect(self._size(task_id)).to_equal(made)

    @skipUnless(
        bool(shutil.which("ffmpeg") and shutil.which("ffprobe")), "needs ffmpeg"
    )
    def test_pictures_too_large_to_be_held_make_no_video(self) -> None:
        task_id = self._ended(content=self._real("4100x4000"))
        timelapse.look()
        expect(self._names()).to_equal([task_id])

    def test_what_is_there_is_not_shown_from_a_folder_that_does_not_last(self) -> None:
        self._tools()
        task_id = self._ended()
        timelapse.look()
        with patch("mariner.server.state.is_makeshift", return_value=True):
            expect(film.video_of(task_id)).to_equal(None)
            film.keep_picture(task_id, PICTURE)
            ran = self._ran()
            timelapse.look()
        expect((self._ran(), len(self._names()))).to_equal((ran, 2))

    def test_only_the_folders_of_prints_are_made_into_videos(self) -> None:
        self._tools()
        film.keep_picture("notes", PICTURE)
        timelapse.look()
        expect((self._names(), self._ran())).to_equal((["notes"], 0))

    def test_a_folder_that_is_a_link_is_left_alone(self) -> None:
        self._tools()
        task_id = self._ended(pictures=0)
        elsewhere = self.root / "elsewhere"
        elsewhere.mkdir()
        (elsewhere / "keep.txt").write_bytes(b"")
        self.folder().mkdir()
        (self.folder() / task_id).symlink_to(elsewhere)
        timelapse.look()
        expect((self.folder() / task_id).is_symlink()).to_equal(True)
        # The link alone goes, once its print left the history.
        with patch.object(self.store, "task_ids", return_value=["f" * 32]):
            timelapse.look()
        expect(self._names()).to_equal([])
        expect((elsewhere / "keep.txt").exists()).to_equal(True)

    def test_a_video_that_waits_is_told_of_though_another_is_made(self) -> None:
        # The first has fewer pictures than its video is found to need.
        first, second = self._ended(pictures=30), self._ended()
        self._tools()
        timelapse.look()
        expect(self._names()).to_equal(sorted([first, f"{second}.mp4"]))
        timelapse._note(None)
        expect(self.client.get(URL).get_json()["problem"]).to_equal("no_video")
        # Not any more, once its print left the history.
        with patch.object(self.store, "task_ids", return_value=[second]):
            timelapse.look()
            timelapse._note(None)
        expect(self.client.get(URL).get_json()["problem"]).to_equal(None)

    def test_a_removal_that_was_cut_short_is_finished(self) -> None:
        self._tools()
        task_id = self._ended()
        timelapse.look()
        for _ in range(film.FEWEST_PICTURES):
            film.keep_picture(task_id, PICTURE)
        ran = self._ran()
        timelapse.look()
        expect((self._names(), self._ran())).to_equal(([f"{task_id}.mp4"], ran))
        expect(self.client.get(URL).get_json()["problem"]).to_equal(None)

    def test_a_picture_is_on_the_drive_before_it_counts(self) -> None:
        with patch("mariner.server.film._written") as written:
            film.keep_picture("a" * 32, PICTURE)
        [asked] = written.call_args_list
        expect(asked.args[0].suffix).to_equal(".tmp")

    def test_the_video_is_made_with_little_memory_and_little_room(self) -> None:
        self._tools(ffmpeg=f'echo "$@" > {self.root}/told')
        self._ended()
        timelapse.look()
        told = (self.root / "told").read_text()
        for asked in (
            "-y -threads 1 ",
            "-preset superfast",
            "-rc-lookahead 0 -bf 0",
            "-maxrate 8M -bufsize 8M",
            "-threads 2 ",
        ):
            expect(asked in told).to_equal(True)

    def test_the_video_gives_way_and_is_not_made_for_ever(self) -> None:
        self._tools(ffmpeg=f"nice > {self.root}/nice; exec sleep 20")
        self._ended()
        with patch("mariner.server.film._LONGEST_SECS", 1.5):
            timelapse.look()
        expect((self.root / "nice").read_text().strip()).to_equal("19")
        expect(self.client.get(URL).get_json()["problem"]).to_equal("no_video")

    def test_the_video_is_on_the_drive_before_the_pictures_go(self) -> None:
        self._tools()
        task_id = self._ended()
        there: List[bool] = []
        with patch(
            "mariner.server.film._written",
            side_effect=lambda _: there.append((self.folder() / task_id).exists()),
        ):
            timelapse.look()
        expect(there).to_equal([True, True])

    def test_the_system_stops_the_video_rather_than_mariner(self) -> None:
        self._tools(ffmpeg=f"sleep 0.3; cat /proc/$$/oom_score_adj > {self.root}/oom")
        self._ended()
        timelapse.look()
        expect((self.root / "oom").read_text().strip()).to_equal("1000")

    @skipUnless(
        bool(shutil.which("ffmpeg") and shutil.which("ffprobe")), "needs ffmpeg"
    )
    def test_a_real_video_is_made_of_real_pictures(self) -> None:
        # Of an odd size, that the format does not take as it is.
        task_id = self._ended(content=self._real("321x241"))
        # One that is empty, or cannot be read, does not lose the others.
        (self.folder() / task_id / "000003.jpg").write_bytes(b"")
        (self.folder() / task_id / "000005.jpg").write_bytes(PICTURE)
        timelapse.look()
        expect(self._names()).to_equal([f"{task_id}.mp4"])
        video = (self.folder() / f"{task_id}.mp4").read_bytes()
        expect(self._size(task_id)).to_equal("320,240")
        # Its index comes first, so that it plays as it is received.
        expect(0 < video.find(b"moov") < video.find(b"mdat")).to_equal(True)


class SettingsTest(Kept):
    def test_it_is_off_to_begin_with(self) -> None:
        shown = self.client.get(URL).get_json()
        expect((shown["camera"], shown["secs"])).to_equal((None, 15))
        expect((shown["problem"], shown["prints_followed"])).to_equal((None, True))

    def test_a_camera_and_a_length_are_chosen(self) -> None:
        cameras.add(RIBBON)
        camera_id = cameras.cameras()[0]["id"]
        answer = self.client.post(URL, json={"camera": camera_id, "secs": 60})
        expect(answer.get_json()["camera"]).to_equal(camera_id)
        expect(self.client.get(URL).get_json()["secs"]).to_equal(60)
        # It goes with its camera.
        cameras.remove(camera_id)
        expect(self.client.get(URL).get_json()["camera"]).to_equal(None)

    def test_what_is_not_one_is_refused(self) -> None:
        for given in (
            None,
            {"camera": "nobody", "secs": 15},
            {"camera": 1, "secs": 15},
            {"camera": None, "secs": 4},
            {"camera": None, "secs": 61},
            {"camera": None, "secs": True},
            {"camera": None},
        ):
            answer = self.client.post(URL, json=given)
            expect((answer.status_code, answer.get_json()["code"])).to_equal(
                (400, "timelapse_not_valid")
            )

    def test_what_is_damaged_is_off(self) -> None:
        for kept in (b"{", b"[]", b'{"camera": 3, "secs": 15}'):
            with state.keeping():
                state.write("timelapse.json", kept)
            expect(self.client.get(URL).get_json()["camera"]).to_equal(None)

    def test_what_cannot_be_kept_is_said(self) -> None:
        with patch("mariner.server.state.write", side_effect=OSError(28, "full")):
            answer = self.client.post(URL, json={"camera": None, "secs": 15})
        expect(answer.status_code).to_equal(500)

    def test_it_is_set_up_from_the_local_network_alone(self) -> None:
        away = {"REMOTE_ADDR": "203.0.113.7"}
        answer = self.client.get(URL, environ_overrides=away)
        expect(answer.status_code).to_equal(403)

    def test_the_page_may_play_a_video_it_fetched(self) -> None:
        policy = self.client.get(URL).headers["Content-Security-Policy"]
        expect("media-src 'self' blob:;" in policy).to_equal(True)

    def test_the_thread_goes_on_whatever_happens(self) -> None:
        class Enough(BaseException):
            pass

        looks = iter([ValueError("hidden"), ValueError("hidden"), Enough()])
        with patch("mariner.server.timelapse.look", side_effect=looks), patch(
            "mariner.server.timelapse.EVERY_SECS", 0
        ), self.assertRaises(Enough):
            timelapse._look_for_ever()
        expect(messages(self.warned)).to_equal(
            ["The timelapse could not go on: ValueError"]
        )
