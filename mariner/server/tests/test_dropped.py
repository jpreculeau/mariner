import configparser
import errno
import fcntl
import inspect
import os
import pathlib
import shutil
import signal
import subprocess
import sys
import tempfile
from typing import Any, Callable, List, Tuple
from unittest import TestCase
from unittest.mock import patch

from pyexpect import expect

from mariner.printer import PrinterState, PrintStatus
from mariner.server import dropped, files
from mariner.server.home_assistant import Event
from mariner.tests.logs import expect_warnings, messages


class _Folder(TestCase):
    def setUp(self) -> None:
        self.warned = expect_warnings(self, "mariner.server.dropped")
        self.folder: pathlib.Path = pathlib.Path(
            self.enterContext(tempfile.TemporaryDirectory())
        ).resolve()
        self.enterContext(
            patch("mariner.config.get_files_directory", return_value=self.folder)
        )
        self.enterContext(patch.dict(files._stored, clear=True))
        self.enterContext(patch.object(files, "_arriving", frozenset()))
        self.order: List[Any] = []
        self.enterContext(
            patch("os.sync", side_effect=lambda: self.order.append("sync"))
        )
        self.enterContext(
            patch("mariner.server.home_assistant.tell", side_effect=self._heard)
        )
        self.watch = dropped.Watch()

    def _heard(self, event: Event, file: str) -> None:
        self.order.append((event, file))

    def _put(self, name: str = "a.ctb", content: bytes = b"content") -> pathlib.Path:
        path = self.folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        return path

    def _dated(self, name: str, when: int, content: bytes = b"content") -> pathlib.Path:
        path = self._put(name, content)
        os.utime(path, (when, when))
        return path

    def _looks(self, times: int = 3) -> List[Tuple[Event, str]]:
        """What is told in so many looks."""
        self.order.clear()
        for _ in range(times):
            self.watch.look()
        return [one for one in self.order if one != "sync"]


def _received(*names: str) -> List[Tuple[Event, str]]:
    return [(Event.FILE_RECEIVED, name) for name in names]


class DroppedTest(_Folder):
    def test_what_was_there_at_the_start_is_not_told(self) -> None:
        self._put()
        expect(self._looks()).to_equal([])
        expect(self.order).to_equal([])

    def test_what_still_arrives_is_known_as_such_where_the_system_cannot_tell(
        self,
    ) -> None:
        self._looks(1)
        path = str(self._put())
        with patch(
            "mariner.server.files.fcntl.fcntl", side_effect=OSError(errno.EACCES, "")
        ):
            expect(files.is_being_written(path)).to_equal(False)
            self._looks(dropped.UNCHANGED_LOOKS)
            expect(files.is_being_written(path)).to_equal(True)
            self._looks(1)
            expect(files.is_being_written(path)).to_equal(False)

    def test_a_file_that_arrives_is_told_once_after_the_drive_is_written(self) -> None:
        self._looks(1)
        self._put("sub/a.ctb")
        expect(self._looks(1)).to_equal([])
        expect(self._looks(1)).to_equal(_received("sub/a.ctb"))
        # As for a file sent from the page: the printer reads the same drive.
        expect(self.order).to_equal(["sync", *_received("sub/a.ctb")])
        expect(self._looks()).to_equal([])

    def test_several_are_written_to_the_drive_once(self) -> None:
        self._looks(1)
        self._put("a.ctb")
        self._put("b.ctb")
        expect(sorted(name for _, name in self._looks())).to_equal(["a.ctb", "b.ctb"])
        expect(self.order.count("sync")).to_equal(1)

    def test_one_that_still_changes_waits(self) -> None:
        self._looks(1)
        for size in range(1, 5):
            self._put(content=b"x" * size)
            expect(self._looks(1)).to_equal([])
        expect(self._looks()).to_equal(_received("a.ctb"))

    def test_one_that_is_open_to_be_written_waits_however_long_it_is_still(
        self,
    ) -> None:
        # Some give a file its whole size first, then a slow network says
        # nothing for a while.
        self._looks(1)
        with open(self._put(), "ab"):
            expect(self._looks(20)).to_equal([])
        expect(self._looks(1)).to_equal(_received("a.ctb"))

    def test_where_it_cannot_be_told_whether_it_is_open_it_is_given_longer(
        self,
    ) -> None:
        self._looks(1)
        self._put()
        for refused in (errno.EACCES, errno.EINVAL):
            with self.subTest(refused), patch(
                "mariner.server.files.fcntl.fcntl", side_effect=OSError(refused, "")
            ):
                self._put(content=b"x" * refused)
                expect(self._looks(dropped.UNCHANGED_LOOKS)).to_equal([])
                expect(self._looks(1)).to_equal(_received("a.ctb"))

    def test_one_put_in_the_place_of_another_is_told(self) -> None:
        self._put()
        self._looks(1)
        self._put(content=b"another one")
        expect(self._looks()).to_equal(_received("a.ctb"))

    def test_one_that_is_moved_or_whose_folder_is_did_not_arrive(self) -> None:
        self._dated("a.ctb", 1000)
        self._dated("folder/b.ctb", 2000)
        self._looks(1)
        os.rename(self.folder / "a.ctb", self.folder / "c.ctb")
        os.rename(self.folder / "folder", self.folder / "other")
        expect(self._looks()).to_equal([])
        # The printer reads the names on the drive: once for them all.
        expect(self.order).to_equal(["sync"])
        expect(self._looks()).to_equal([])
        expect(self.order).to_equal([])

    def test_one_that_is_deleted_is_written_to_the_drive(self) -> None:
        self._put("a.ctb")
        self._looks(1)
        (self.folder / "a.ctb").unlink()
        expect(self._looks()).to_equal([])
        expect(self.order).to_equal(["sync"])

    def test_one_deleted_as_another_arrives_makes_one_writing(self) -> None:
        self._put("a.ctb")
        self._looks(1)
        self._put("b.ctb")
        self._looks(1)
        (self.folder / "a.ctb").unlink()
        expect(self._looks()).to_equal(_received("b.ctb"))
        expect(self.order).to_equal(["sync", *_received("b.ctb")])

    def test_one_seen_in_both_places_or_in_none_while_it_moves_did_not_arrive(
        self,
    ) -> None:
        # The folders are gone through one after the other.
        path = self._dated("a.ctb", 1000)
        self._looks(1)
        path.unlink()
        self._looks(1)
        path = self._dated("b.ctb", 1000)
        expect(self._looks()).to_equal([])
        self._dated("c.ctb", 1000)
        self._looks(1)
        path.unlink()
        expect(self._looks()).to_equal([])

    def test_one_given_its_name_once_it_is_whole_is_told(self) -> None:
        # As some programs copy: under another name first.
        self._looks(1)
        for name in ("a.ctb.part", "b.ctb"):
            path = self._put(name)
            self._looks(1)
            os.rename(path, self.folder / "a.ctb")
            expect(self._looks()).to_equal(_received("a.ctb"))
            (self.folder / "a.ctb").unlink()
            self._looks(4)

    def test_what_meepearl_put_there_itself_is_not_told_twice(self) -> None:
        # Its own interfaces tell of it, once the drive is written: that can
        # take longer than two looks.
        self._looks(1)
        with files.replacing(self.folder / "a.ctb") as scratch:
            scratch.write_bytes(b"content")
            expect(self._looks()).to_equal([])
        expect(self._looks()).to_equal([])
        # Another one takes its place later, from elsewhere.
        self._put(content=b"another one")
        expect(self._looks()).to_equal(_received("a.ctb"))

    def test_hidden_files_and_other_kinds_are_left_alone(self) -> None:
        self._looks(1)
        for name in (
            "._a.ctb",
            ".DS_Store",
            ".hidden.ctb",
            ".Trashes/a.ctb",
            ".sdcp_uploads/a.ctb",
            ".upload-1.part/a.ctb",
            "a.stl",
            "a.sl1",
            "notes.txt",
        ):
            self._put(name)
        (self.folder / "link.ctb").symlink_to(self._put("notes.txt"))
        (self.folder / "folder.ctb").mkdir()
        expect(self._looks()).to_equal([])

    def test_a_name_that_cannot_be_printed_is_told_to_be_looked_at(self) -> None:
        # Sent from the page, it is refused. Nothing is to warm up for it.
        self._looks(1)
        self._put("l'anneau.ctb")
        expect(self._looks()).to_equal([(Event.FILE_TO_SEE, "l'anneau.ctb")])
        expect("l'anneau.ctb" in messages(self.warned)[0]).to_equal(True)

    def test_another_kind_of_printer_makes_nothing_arrive(self) -> None:
        self._put("a.sl1")
        self._looks(1)
        with patch("mariner.server.dropped.printed_extensions", return_value=(".sl1",)):
            expect(self._looks()).to_equal([])
            self._put("b.sl1")
            expect(self._looks()).to_equal(_received("b.sl1"))

    def test_a_drive_that_goes_and_comes_back_makes_nothing_arrive(self) -> None:
        self._put()
        self._looks(1)
        away = self.folder.with_name(self.folder.name + "-away")
        os.rename(self.folder, away)
        try:
            # Without its folder, then with the empty one it is mounted on.
            expect(self._looks()).to_equal([])
        finally:
            os.rename(away, self.folder)
        expect(self._looks()).to_equal([])
        real: Callable[..., Any] = os.stat

        def elsewhere(path: Any, **kwargs: Any) -> os.stat_result:
            said = list(real(path, **kwargs))
            said[2] += 1
            return os.stat_result(said)

        os.rename(self.folder / "a.ctb", self.folder / "a.txt")
        with patch("mariner.server.dropped.os.stat", side_effect=elsewhere):
            expect(self._looks()).to_equal([])
        os.rename(self.folder / "a.txt", self.folder / "a.ctb")
        expect(self._looks()).to_equal([])

    def test_a_folder_that_could_not_be_read_makes_nothing_arrive(self) -> None:
        self._put("folder/a.ctb")
        self._looks(1)
        real: Callable[..., Any] = os.scandir

        def failing(path: Any) -> Any:
            if str(path).endswith("folder"):
                raise OSError(errno.EIO, "drive", str(path))
            return real(path)

        with patch("mariner.server.files.os.scandir", side_effect=failing):
            expect(self._looks(5)).to_equal([])
            # What cannot be read is not gone.
            expect(self.order).to_equal([])
        expect(self._looks()).to_equal([])
        self._put("folder/b.ctb")
        expect(self._looks()).to_equal(_received("folder/b.ctb"))


class CopyUnderWayTest(_Folder):
    def test_one_given_its_whole_size_first_is_not_printed_until_it_is_closed(
        self,
    ) -> None:
        # As the File Explorer of Windows does, over the shared folder.
        path = self.folder / "a.ctb"
        with open(path, "wb") as copy:
            os.posix_fallocate(copy.fileno(), 0, 1_000_000)
            copy.write(b"the start")
            copy.flush()
            expect(files.is_being_written(path)).to_equal(True)
            with self.assertRaises(files.NotPrintable) as refused:
                files.printable_relative_path("a.ctb")
            expect(refused.exception.reason).to_equal(files.NotPrintable.INCOMPLETE)
        expect(files.is_being_written(path)).to_equal(False)
        expect(files.printable_relative_path("a.ctb")).to_equal("a.ctb")


class LoopTest(_Folder):
    def _goes_round(self, *results: Any) -> List[float]:
        waits: List[float] = []

        def sleep(seconds: float) -> None:
            waits.append(seconds)
            if len(waits) == len(results):
                raise KeyboardInterrupt

        with patch.object(dropped.Watch, "look", side_effect=results), patch(
            "mariner.server.dropped.time.sleep", side_effect=sleep
        ), self.assertRaises(KeyboardInterrupt):
            dropped._look_for_ever()
        return waits

    def test_what_goes_wrong_does_not_end_it_and_is_said_once(self) -> None:
        expect(
            self._goes_round(OSError(5, "drive"), OSError(5, "drive"), None)
        ).to_equal([dropped.EVERY_SECS] * 3)
        expect(len(messages(self.warned))).to_equal(1)

    def test_it_looks_less_often_during_a_print(self) -> None:
        for state, every in (
            (PrinterState.PRINTING, dropped.WHILE_PRINTING_SECS),
            (PrinterState.IDLE, dropped.EVERY_SECS),
        ):
            status = PrintStatus(state=state, current_byte=0, total_bytes=0)
            with patch(
                "mariner.server.printer_access.last_known", return_value=(status, 1.0)
            ):
                expect(self._goes_round(None)).to_equal([every])


class LeaseTest(TestCase):
    def test_somebody_who_opens_the_file_meanwhile_does_not_end_meepearl(self) -> None:
        # The kernel then sends whoever holds the lease a signal, SIGIO unless
        # told otherwise, which ends a program that expects none. In a program
        # of its own: that is what would be ended.
        program = """
import fcntl, os, subprocess, sys
from mariner.server import files
real = fcntl.fcntl
def held(fd, command, argument=0):
    done = real(fd, command, argument)
    if (command, argument) == (fcntl.F_SETLEASE, fcntl.F_RDLCK):
        try:
            os.open(sys.argv[1], os.O_WRONLY | os.O_NONBLOCK)
        except BlockingIOError:
            print("broken", flush=True)
    return done
fcntl.fcntl = held
files.is_closed(sys.argv[1])
print("alive")
"""
        with tempfile.NamedTemporaryFile(suffix=".ctb") as file:
            file.close()
            pathlib.Path(file.name).write_bytes(b"content")
            self.addCleanup(os.remove, file.name)
            done = subprocess.run(
                [sys.executable, "-c", program, file.name],
                capture_output=True,
                text=True,
                timeout=60,
                cwd=pathlib.Path(dropped.__file__).parent.parent.parent,
            )
        expect((done.stdout, done.returncode)).to_equal(("broken\nalive\n", 0))
        expect(signal.getsignal(signal.SIGIO)).to_equal(signal.SIG_DFL)

    def test_a_file_that_is_gone_or_held_is_not_taken_for_whole(self) -> None:
        expect(files.is_closed("/nonexistent/a.ctb")).to_equal(None)
        with patch(
            "mariner.server.files.os.open", side_effect=BlockingIOError(11, "held")
        ):
            expect(files.is_closed("a.ctb")).to_equal(False)

    def test_the_file_of_another_account_takes_the_right_of_the_service(self) -> None:
        # Those of a drive mounted without uid= belong to root.
        python: pathlib.Path = pathlib.Path("/usr/bin/python3")
        if os.geteuid() != 0 or not (shutil.which("setpriv") and python.exists()):
            self.skipTest("needs root, setpriv and the system's Python")
        package = pathlib.Path(dropped.__file__).parent.parent.parent
        # Another account may not come to where Python and Meepearl are: what
        # is run is the function alone, on the system's own Python.
        source: str = (
            "import errno, fcntl, os, signal, sys\nfrom typing import Optional\n"
        )
        source += inspect.getsource(files.is_closed)
        source += "print(is_closed(sys.argv[1]))"
        service = configparser.ConfigParser(strict=False, interpolation=None)
        service.read(package / "dist/debian/mariner3d.service")
        rights = service["Service"]["AmbientCapabilities"].split()
        given = ",".join("+" + right[4:].lower() for right in rights)
        folder = tempfile.mkdtemp(dir="/tmp")
        self.addCleanup(shutil.rmtree, folder)
        os.chmod(folder, 0o755)
        path: pathlib.Path = pathlib.Path(folder, "a.ctb")
        path.write_bytes(b"content")
        path.chmod(0o664)

        def told(*rights: str) -> str:
            done = subprocess.run(
                ["setpriv", "--reuid=65534", "--regid=65534", "--clear-groups"]
                + ["--no-new-privs", *rights]
                + [str(python), "-I", "-c", source, str(path)],
                capture_output=True,
                text=True,
                timeout=60,
                cwd="/",
            )
            return done.stdout.strip() or done.stderr

        drop = ["--bounding-set=-all", "--inh-caps=-all"]
        expect(told(*drop)).to_equal("None")
        with_it = [
            f"--bounding-set=-all,{given}",
            f"--inh-caps=-all,{given}",
            f"--ambient-caps=-all,{given}",
        ]
        expect(told(*with_it)).to_equal("True")
        with open(path, "ab"):
            expect(told(*with_it)).to_equal("False")

    def test_the_lease_is_given_back(self) -> None:
        with tempfile.NamedTemporaryFile() as file:
            os.chmod(file.name, 0o600)
            path = file.name + "-other"
            pathlib.Path(path).write_bytes(b"content")
            self.addCleanup(os.remove, path)
            expect(files.is_closed(path)).to_equal(True)
            with open(path, "ab") as writer:
                expect(fcntl.fcntl(writer, fcntl.F_GETLEASE)).to_equal(fcntl.F_UNLCK)
                expect(files.is_closed(path)).to_equal(False)
