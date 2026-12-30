import errno
import os
import stat
import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from typing import Callable, ContextManager

from pyexpect import expect

from mariner.server import state
from mariner.tests.faults import failing_once
from mariner.tests.folders import remove_tree
from mariner.tests.logs import expect_warnings, messages


class StateDirectoryTest(TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        state.forget()
        self.addCleanup(state.forget)

    def _configured(self, wanted: Path) -> None:
        patcher = patch("mariner.config.get_state_directory", return_value=str(wanted))
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_the_folder_asked_for_is_made_for_this_account_alone(self) -> None:
        wanted = self.root / "state"
        self._configured(wanted)
        expect(state.directory()).to_equal(wanted)
        expect(stat.S_IMODE(os.stat(wanted).st_mode)).to_equal(0o700)

    def test_a_folder_open_to_others_is_closed_to_them(self) -> None:
        # What is kept there says who may drive the printer.
        wanted = self.root / "state"
        wanted.mkdir(mode=0o755)
        os.chmod(wanted, 0o755)
        self._configured(wanted)
        expect(state.directory()).to_equal(wanted)
        expect(stat.S_IMODE(os.stat(wanted).st_mode)).to_equal(0o700)

    def test_a_folder_that_cannot_be_used_does_not_stop_the_start(self) -> None:
        blocked = self.root / "a-file"
        blocked.write_bytes(b"x")
        self._configured(blocked / "state")
        with patch("mariner.server.state._FALLBACKS", [str(self.root / "own")]):
            with self.assertLogs("mariner.server.state", level="WARNING"):
                used = state.directory()
        expect(used).to_equal(self.root / "own")
        expect(stat.S_IMODE(os.stat(used).st_mode)).to_equal(0o700)

    def test_a_folder_reached_through_a_link_is_not_used(self) -> None:
        # It could lead to where another account reads or writes.
        real = self.root / "real"
        real.mkdir()
        link = self.root / "link"
        link.symlink_to(real)
        self._configured(link)
        with patch("mariner.server.state._FALLBACKS", [str(self.root / "own")]):
            with self.assertLogs("mariner.server.state", level="WARNING"):
                used = state.directory()
        expect(used).to_equal(self.root / "own")

    def test_it_is_looked_for_once(self) -> None:
        wanted = self.root / "state"
        self._configured(wanted)
        state.directory()
        with patch("mariner.server.state._usable", side_effect=AssertionError):
            expect(state.directory()).to_equal(wanted)


class KeptSecretTest(TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        state.forget()
        self.addCleanup(state.forget)
        patcher = patch(
            "mariner.config.get_state_directory", return_value=str(self.root / "s")
        )
        patcher.start()
        self.addCleanup(patcher.stop)

    def _kept_file(self, name: str = "thing", mode: int = 0o600) -> Path:
        folder = self.root / "s"
        folder.mkdir(mode=0o700, exist_ok=True)
        kept = folder / name
        kept.write_bytes(b"content")
        os.chmod(kept, mode)
        return kept

    def test_read_raises_on_a_passing_failure(self) -> None:
        self._kept_file()
        with patch("os.open", side_effect=failing_once(os.open, "thing")):
            with self.assertRaises(OSError) as raised:
                state.read("thing")
        expect(raised.exception.errno).to_equal(errno.EMFILE)
        expect(state.read("thing")).to_equal(b"content")

    def test_read_raises_on_eio(self) -> None:
        self._kept_file()
        with patch("os.open", side_effect=failing_once(os.open, "thing", errno.EIO)):
            with self.assertRaises(OSError) as raised:
                state.read("thing")
        expect(raised.exception.errno).to_equal(errno.EIO)

    def test_read_absent_is_none(self) -> None:
        self._kept_file("other")
        expect(state.read("thing")).to_be_none()

    def test_read_of_a_link_is_none(self) -> None:
        kept = self._kept_file("target")
        os.symlink(kept, kept.parent / "thing")
        expect_warnings(self, "mariner.server.state")
        expect(state.read("thing")).to_be_none()

    def test_read_of_a_fifo_is_none(self) -> None:
        folder = self.root / "s"
        folder.mkdir(mode=0o700)
        os.mkfifo(folder / "thing", 0o600)
        expect(state.read("thing")).to_be_none()

    def test_read_of_an_open_file_is_none(self) -> None:
        self._kept_file(mode=0o644)
        expect_warnings(self, "mariner.server.state")
        expect(state.read("thing")).to_be_none()

    def test_exists_raises_on_eio(self) -> None:
        self._kept_file()
        with patch("os.lstat", side_effect=failing_once(os.lstat, "thing", errno.EIO)):
            with self.assertRaises(OSError) as raised:
                state.exists("thing")
        expect(raised.exception.errno).to_equal(errno.EIO)
        expect(state.exists("thing")).to_equal(True)

    def test_exists_absent_is_false(self) -> None:
        self._kept_file("other")
        expect(state.exists("thing")).to_equal(False)

    def test_the_session_key_is_the_same_from_one_start_to_the_next(self) -> None:
        # A page left open goes on working after Meepearl restarts.
        first = state.session_key()
        expect(len(first)).to_equal(32)
        state.forget()
        expect(state.session_key()).to_equal(first)

    def test_session_key_is_not_replaced_on_a_passing_failure(self) -> None:
        kept_key = state.session_key()
        kept = self.root / "s" / "session.key"
        with patch("os.open", side_effect=failing_once(os.open, "session.key")):
            answered = state.session_key()
        expect(kept.read_bytes()).to_equal(kept_key)
        expect(len(answered)).to_equal(32)
        expect(answered == kept_key).to_equal(False)
        # Once the folder is looked at again, the one that was kept is back.
        state.forget()
        expect(state.session_key()).to_equal(kept_key)

    def test_the_kept_session_key_is_used_again_once_it_can_be_read(self) -> None:
        kept_key = state.session_key()
        kept = self.root / "s" / "session.key"
        with patch("os.open", side_effect=failing_once(os.open, "session.key")):
            makeshift = state.session_key()
        expect(makeshift == kept_key).to_equal(False)
        # No looking at the folder again in between.
        expect(state.session_key()).to_equal(kept_key)
        expect(state.session_key()).to_equal(kept_key)
        expect(kept.read_bytes()).to_equal(kept_key)

    def test_the_session_key_can_be_read_by_this_account_alone(self) -> None:
        state.session_key()
        kept = self.root / "s" / "session.key"
        expect(stat.S_IMODE(os.stat(kept).st_mode)).to_equal(0o600)

    def test_a_key_cut_short_is_made_again(self) -> None:
        # By a card pulled as it was written: a short key signs nothing
        # safely.
        state.session_key()
        kept = self.root / "s" / "session.key"
        kept.write_bytes(b"short")
        state.forget()
        with self.assertLogs("mariner.server.state", level="WARNING"):
            again = state.session_key()
        expect(len(again)).to_equal(32)
        expect(kept.read_bytes()).to_equal(again)

    def test_a_key_left_readable_by_others_is_made_again(self) -> None:
        first = state.session_key()
        kept = self.root / "s" / "session.key"
        os.chmod(kept, 0o644)
        state.forget()
        with self.assertLogs("mariner.server.state", level="WARNING"):
            again = state.session_key()
        expect(again == first).to_equal(False)
        expect(stat.S_IMODE(os.stat(kept).st_mode)).to_equal(0o600)

    def test_a_key_that_is_a_link_is_not_followed(self) -> None:
        elsewhere = self.root / "elsewhere"
        elsewhere.write_bytes(b"k" * 32)
        os.chmod(elsewhere, 0o600)
        (self.root / "s").mkdir(mode=0o700)
        (self.root / "s" / "session.key").symlink_to(elsewhere)
        with self.assertLogs("mariner.server.state", level="WARNING"):
            key = state.session_key()
        expect(key == b"k" * 32).to_equal(False)
        expect((self.root / "s" / "session.key").is_symlink()).to_equal(False)
        expect(elsewhere.read_bytes()).to_equal(b"k" * 32)

    def test_writing_replaces_whole_or_not_at_all(self) -> None:
        state.write("note", b"first")
        expect(state.read("note")).to_equal(b"first")
        with patch("os.replace", side_effect=OSError("card pulled")):
            with self.assertRaises(OSError):
                state.write("note", b"second")
        expect(state.read("note")).to_equal(b"first")
        expect(sorted(os.listdir(self.root / "s"))).to_equal(["note"])

    def test_what_is_not_there_reads_as_nothing(self) -> None:
        expect(state.read("absent")).to_equal(None)

    def test_names_stay_inside_the_folder(self) -> None:
        for name in ("../out", "a/b", "", ".", ".."):
            with self.assertRaises(ValueError):
                state.write(name, b"x")
            with self.assertRaises(ValueError):
                state.read(name)

    def test_removing_what_is_not_there_is_fine(self) -> None:
        state.write("note", b"x")
        state.remove("note")
        state.remove("note")
        expect(state.read("note")).to_equal(None)


class DegradedTest(TestCase):
    """What is kept says who may drive the printer: when it cannot be
    reached, that must not read as "nothing was ever set"."""

    def setUp(self) -> None:
        self.warned = expect_warnings(self, "mariner.server.state")
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        state.forget()
        self.addCleanup(state.forget)

    def _configured(self, wanted: Path) -> None:
        patcher = patch("mariner.config.get_state_directory", return_value=str(wanted))
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_the_folder_asked_for_is_not_a_makeshift(self) -> None:
        self._configured(self.root / "state")
        state.directory()
        expect(state.is_makeshift()).to_equal(False)

    def test_a_folder_of_the_account_s_home_is_not_one_when_none_was_there(
        self,
    ) -> None:
        # Meepearl run by hand, outside its service: nothing was kept
        # where the service would keep it.
        blocked = self.root / "a-file"
        blocked.write_bytes(b"x")
        self._configured(blocked / "state")
        with patch("mariner.server.state._FALLBACKS", [str(self.root / "own")]):
            with self.assertLogs("mariner.server.state", level="WARNING"):
                state.directory()
        expect(state.is_makeshift()).to_equal(False)

    def test_another_folder_is_one_when_the_one_asked_for_is_there(self) -> None:
        # There, but not usable: of another account after a restore, or
        # on a drive gone read-only. What it holds was not read.
        wanted = self.root / "state"
        wanted.mkdir()
        self._configured(wanted)
        with patch("mariner.server.state._usable", side_effect=[False, True]):
            with patch("mariner.server.state._FALLBACKS", [str(self.root / "own")]):
                with self.assertLogs("mariner.server.state", level="WARNING"):
                    state.directory()
        expect(state.is_makeshift()).to_equal(True)

    def test_a_folder_that_does_not_outlast_a_restart_is_one(self) -> None:
        blocked = self.root / "a-file"
        blocked.write_bytes(b"x")
        self._configured(blocked / "state")
        with patch("mariner.server.state._FALLBACKS", [str(blocked / "own")]):
            with self.assertLogs("mariner.server.state", level="WARNING"):
                made = state.directory()
        # With nowhere else, a folder of the temporary directory is made:
        # it is not left there.
        self.addCleanup(remove_tree, made, ignore_errors=True)
        expect(made.name.startswith("meepearl-state-")).to_equal(True)
        expect(state.is_makeshift()).to_equal(True)

    def test_a_folder_that_changes_hands_while_mariner_runs_is_one(self) -> None:
        # Given to another account by a restore made as an administrator,
        # after Meepearl wrote into it: what it holds is out of reach.
        self._configured(self.root / "state")
        state.write("anything", b"x")
        expect(state.is_makeshift()).to_equal(False)
        with patch("os.geteuid", return_value=os.geteuid() + 1):
            expect(state.is_makeshift()).to_equal(True)

    def test_a_folder_that_can_no_longer_be_written_is_not_one(self) -> None:
        # The card gone read-only during a print: the password is still
        # read, and the page must go on showing and stopping the print.
        # What cannot be kept then is said when it is asked for.
        self._configured(self.root / "state")
        state.write("anything", b"x")
        real: Callable[..., bool] = os.access

        def access(path: object, mode: int) -> bool:
            return not (mode & os.W_OK) and real(path, mode)  # type: ignore

        with patch("os.access", side_effect=access):
            expect(state.is_makeshift()).to_equal(False)

    def test_what_another_folder_holds_is_not_read_when_the_one_asked_for_is_unusable(
        self,
    ) -> None:
        # There, and of another account: what it holds is out of reach,
        # and no other folder stands in for it.
        wanted = self.root / "state"
        wanted.mkdir()
        own = self.root / "own"
        own.mkdir(mode=0o700)
        (own / "password").write_bytes(b"x")
        os.chmod(own / "password", 0o600)
        self._configured(wanted)
        with patch("os.geteuid", return_value=os.geteuid() + 1):
            with patch("mariner.server.state._FALLBACKS", [str(own)]):
                expect(state.read("password")).to_equal(None)
                expect(state.exists("password")).to_equal(False)

    def _started_anew_having_only_read(self) -> Path:
        # As at a start where everything is already kept: nothing is
        # written, the folder is only read.
        wanted = self.root / "state"
        self._configured(wanted)
        state.write("password", b"x")
        state.forget()
        expect(state.read("password")).to_equal(b"x")
        return wanted

    def test_a_folder_only_read_that_can_no_longer_be_written_is_not_one(
        self,
    ) -> None:
        self._started_anew_having_only_read()
        real: Callable[..., bool] = os.access

        def access(path: object, mode: int) -> bool:
            return not (mode & os.W_OK) and real(path, mode)  # type: ignore

        with patch("os.access", side_effect=access):
            expect(state.is_makeshift()).to_equal(False)
            expect(state.read("password")).to_equal(b"x")

    def test_a_folder_only_read_that_goes_is_not_made_again(self) -> None:
        import shutil

        wanted = self._started_anew_having_only_read()
        shutil.rmtree(wanted)
        expect(state.is_makeshift()).to_equal(True)
        expect(state.exists("password")).to_equal(False)
        with self.assertRaises(OSError):
            state.write("password", b"y")
        expect(wanted.exists()).to_equal(False)

    def test_none_that_can_be_made_is_known_before_one_is_looked_for(self) -> None:
        # The slicers' switches are read before the folder is made.
        blocked = self.root / "a-file"
        blocked.write_bytes(b"x")
        self._configured(blocked / "state")
        with patch("mariner.server.state._FALLBACKS", [str(blocked / "own")]):
            expect(state.is_makeshift()).to_equal(True)
        with patch("mariner.server.state._FALLBACKS", [str(self.root / "own")]):
            expect(state.is_makeshift()).to_equal(False)
        expect((self.root / "own").exists()).to_equal(False)

    def test_looking_makes_no_folder(self) -> None:
        wanted = self.root / "state"
        wanted.mkdir()
        self._configured(wanted)
        made = []
        with patch("mariner.server.state._usable", return_value=False), patch(
            "mariner.server.state._FALLBACKS", [str(self.root / "own")]
        ), patch(
            "tempfile.mkdtemp", side_effect=lambda **k: made.append(1) or "/nowhere"
        ):
            expect(state.read("anything")).to_equal(None)
        expect(made).to_equal([])
        expect((self.root / "own").exists()).to_equal(False)

    def test_looking_makes_no_folder_when_another_is_there(self) -> None:
        # The one the account's home holds, say, from a run by hand.
        wanted = self.root / "state"
        own = self.root / "own"
        own.mkdir(mode=0o700)
        self._configured(wanted)
        with patch("mariner.server.state._FALLBACKS", [str(own)]):
            expect(state.read("anything")).to_equal(None)
            expect(state.exists("anything")).to_equal(False)
        expect(wanted.exists()).to_equal(False)

    def test_what_another_folder_holds_is_not_read_when_the_one_asked_for_can_be_made(
        self,
    ) -> None:
        # The first thing kept makes the folder asked for, and from then
        # on that one is read: a password read in the other until then
        # would stop being asked for at the first write.
        wanted = self.root / "state"
        own = self.root / "own"
        own.mkdir(mode=0o700)
        (own / "password").write_bytes(b"x")
        os.chmod(own / "password", 0o600)
        self._configured(wanted)
        with patch("mariner.server.state._FALLBACKS", [str(own)]):
            expect(state.exists("password")).to_equal(False)
            state.write("other", b"y")
            expect(state.exists("password")).to_equal(False)

    def test_what_another_folder_holds_is_read_when_the_one_asked_for_cannot_be(
        self,
    ) -> None:
        blocked = self.root / "a-file"
        blocked.write_bytes(b"x")
        own = self.root / "own"
        own.mkdir(mode=0o700)
        (own / "password").write_bytes(b"x")
        os.chmod(own / "password", 0o600)
        self._configured(blocked / "state")
        with patch("mariner.server.state._FALLBACKS", [str(own)]):
            expect(state.read("password")).to_equal(b"x")

    def test_reading_and_keeping_agree_when_the_folder_is_reached_by_a_link(
        self,
    ) -> None:
        # Not used, for where a link could lead: what is read before
        # anything is kept is then what the other folder holds, the one
        # things will be kept in.
        (self.root / "real").mkdir()
        os.symlink(self.root / "real", self.root / "link")
        own = self.root / "own"
        own.mkdir(mode=0o700)
        (own / "settings.json").write_bytes(b"{}")
        os.chmod(own / "settings.json", 0o600)
        self._configured(self.root / "link" / "state")
        with patch("mariner.server.state._FALLBACKS", [str(own)]):
            # Said once, when it is first looked in.
            with self.assertLogs("mariner.server.state", level="WARNING"):
                expect(state.read("settings.json")).to_equal(b"{}")
            expect(state.directory()).to_equal(own)
            expect(state.read("settings.json")).to_equal(b"{}")
        expect((self.root / "real" / "state").exists()).to_equal(False)

    def test_a_folder_that_goes_while_mariner_runs_is_not_made_again(self) -> None:
        # Moved aside for a copy to be put back: made again, empty, it
        # would say that no password was ever chosen.
        import shutil

        wanted = self.root / "state"
        self._configured(wanted)
        state.write("password", b"x")
        shutil.rmtree(wanted)
        expect(state.is_makeshift()).to_equal(True)
        expect(state.read("password")).to_equal(None)
        expect(wanted.exists()).to_equal(False)
        with self.assertRaises(OSError):
            state.write("password", b"y")
        expect(wanted.exists()).to_equal(False)

    def test_a_new_key_that_could_not_be_kept_is_not_replaced_by_the_old_one(
        self,
    ) -> None:
        self._configured(self.root / "state")
        old_key = state.session_key()
        with patch.object(state, "write", side_effect=OSError(28, "No space")):
            with self.assertLogs("mariner.server.state", level="WARNING"):
                new = state.new_session_key()
        expect(new == old_key).to_equal(False)
        expect(state.session_key()).to_equal(new)

    def test_a_new_key_replaces_the_one_in_place(self) -> None:
        self._configured(self.root / "state")
        first = state.session_key()
        second = state.new_session_key()
        expect(second == first).to_equal(False)
        expect(state.session_key()).to_equal(second)


class SetAsideTest(TestCase):
    def setUp(self) -> None:
        self.warned = expect_warnings(self, "mariner.server.state")
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        state.forget()
        self.addCleanup(state.forget)
        patcher = patch(
            "mariner.config.get_state_directory", return_value=str(self.root / "s")
        )
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_what_is_kept_is_set_aside_and_said_where_open_to_others(self) -> None:
        state.write("thing", b"old")
        (self.root / "s" / "thing").chmod(0o644)
        state.set_aside("thing", "thing.aside")
        aside = self.root / "s" / "thing.aside"
        expect(aside.read_bytes()).to_equal(b"old")
        # A copy of its own, closed to others; the record is left as it was.
        expect(stat.S_IMODE(aside.stat().st_mode)).to_equal(0o600)
        source = self.root / "s" / "thing"
        expect(os.path.samefile(source, aside)).to_equal(False)
        expect(stat.S_IMODE(source.stat().st_mode)).to_equal(0o644)
        expect(self.warned).to_equal([])
        expect(self._leftovers()).to_equal([])

    def test_when_something_was_last_put_or_moved_is_told(self) -> None:
        import time

        state.write("thing", b"old")
        state.set_aside("thing", "thing.aside")
        since = state.since("thing.aside")
        assert since is not None
        expect(abs(time.time() - since) < 60).to_equal(True)

    def _within_three_seconds(self, call) -> None:  # type: ignore[no-untyped-def]
        import threading

        thread = threading.Thread(target=call, daemon=True)
        thread.start()
        thread.join(3)
        expect(thread.is_alive()).to_equal(False)

    def test_a_pipe_in_the_place_of_a_file_does_not_hold_reading_up(self) -> None:
        state.directory()
        os.mkfifo(self.root / "s" / "thing")
        found = []
        self._within_three_seconds(lambda: found.append(state.read("thing")))
        expect(found).to_equal([None])

    def test_a_pipe_does_not_hold_setting_aside_up(self) -> None:
        state.directory()
        os.mkfifo(self.root / "s" / "thing")
        self._within_three_seconds(lambda: state.set_aside("thing", "thing.aside"))
        expect(state.exists("thing.aside")).to_equal(True)

    def _seen_as(self, name: str, **changed: int) -> ContextManager[object]:
        """``os.lstat`` that tells of the file called *name* as it is, but
        with what is in *changed* (``st_mode``, ``st_uid``) put otherwise."""
        real = os.lstat

        def looking(path, *more, **yet):  # type: ignore[no-untyped-def]
            found = real(path, *more, **yet)
            if name not in os.path.basename(str(path)):
                return found
            kept = {
                one: getattr(found, one) for one in ("st_mode", "st_uid", "st_ctime")
            }
            kept.update(changed)
            return type("Seen", (), kept)()

        return patch("os.lstat", side_effect=looking)

    def test_what_is_opened_to_close_it_is_opened_without_waiting_for_a_writer(
        self,
    ) -> None:
        # A pipe put in the place of the file between the look and the
        # opening (the look is made to say "a file" here) must not hold
        # Meepearl up: opening a pipe to read waits for a writer, but not
        # with O_NONBLOCK.
        state.directory()
        os.mkfifo(self.root / "s" / "thing")
        pipe: Path = self.root / "s" / "thing.aside"

        def release() -> None:
            # Lets a reader that is waiting go, if the test has failed.
            try:
                os.close(os.open(pipe, os.O_WRONLY | os.O_NONBLOCK))
            except OSError:
                pass

        self.addCleanup(release)
        with self._seen_as("thing.aside", st_mode=stat.S_IFREG | 0o644):
            self._within_two_seconds(lambda: state.set_aside("thing", "thing.aside"))
        expect(state.exists("thing.aside")).to_equal(True)
        expect(stat.S_ISFIFO(os.lstat(pipe).st_mode)).to_equal(True)

    def _within_two_seconds(self, call) -> None:  # type: ignore[no-untyped-def]
        import threading

        thread = threading.Thread(target=call, daemon=True)
        thread.start()
        thread.join(2)
        expect(thread.is_alive()).to_equal(False)

    def test_a_file_that_looks_to_be_another_accounts_is_not_even_opened(
        self,
    ) -> None:
        state.write("thing", b"old")
        path = self.root / "s" / "thing"
        path.chmod(0o644)
        opened = []
        real = os.open

        def watching(target, flags, *more, **yet):  # type: ignore[no-untyped-def]
            opened.append(str(target))
            return real(target, flags, *more, **yet)

        # The look is at the second name the record is given first.
        with self._seen_as(".aside-", st_uid=os.geteuid() + 1):
            with patch("os.open", side_effect=watching):
                state.set_aside("thing", "thing.aside")
        moved = self.root / "s" / "thing.aside"
        expect([one for one in opened if "aside" in one]).to_equal([])
        expect(stat.S_IMODE(moved.stat().st_mode)).to_equal(0o644)

    def test_a_file_that_proves_to_be_another_accounts_once_opened_is_left_alone(
        self,
    ) -> None:
        state.write("thing", b"old")
        (self.root / "s" / "thing").chmod(0o644)
        real = os.fstat

        def another(descriptor):  # type: ignore[no-untyped-def]
            found = real(descriptor)
            return type(
                "Seen", (), {"st_mode": found.st_mode, "st_uid": os.geteuid() + 1}
            )()

        with patch("os.fstat", side_effect=another):
            state.set_aside("thing", "thing.aside")
        moved = self.root / "s" / "thing.aside"
        expect(stat.S_IMODE(moved.stat().st_mode)).to_equal(0o644)

    def test_a_folder_is_not_set_aside_and_is_left_as_it_is(self) -> None:
        state.directory()
        (self.root / "s" / "thing").mkdir(mode=0o755)
        with self.assertRaises(OSError):
            state.set_aside("thing", "thing.aside")
        expect(stat.S_IMODE((self.root / "s" / "thing").stat().st_mode)).to_equal(0o755)
        expect(state.exists("thing.aside")).to_equal(False)
        expect(self._leftovers()).to_equal([])

    def test_a_file_of_another_account_is_left_as_it_is(self) -> None:
        if os.geteuid() != 0:
            self.skipTest("only root can give a file away")
        state.write("thing", b"old")
        path = self.root / "s" / "thing"
        path.chmod(0o644)
        os.chown(path, 1000, 1000)
        state.set_aside("thing", "thing.aside")
        moved = self.root / "s" / "thing.aside"
        expect(stat.S_IMODE(moved.stat().st_mode)).to_equal(0o644)

    def test_a_file_of_ours_that_we_cannot_open_is_set_aside_all_the_same(
        self,
    ) -> None:
        state.write("thing", b"old")
        (self.root / "s" / "thing").chmod(0o044)
        refused = PermissionError(errno.EACCES, "closed")
        with patch("mariner.server.state._copied", side_effect=refused):
            state.set_aside("thing", "thing.aside")
        moved = self.root / "s" / "thing.aside"
        # The second name is kept as it is, and said to be open to others.
        expect(stat.S_IMODE(moved.stat().st_mode)).to_equal(0o044)
        expect(os.path.samefile(self.root / "s" / "thing", moved)).to_equal(True)
        expect(any("44" in line for line in messages(self.warned))).to_equal(True)
        expect(self._leftovers()).to_equal([])

    def test_nothing_kept_is_no_trouble(self) -> None:
        state.directory()
        state.set_aside("thing", "thing.aside")
        expect(state.exists("thing.aside")).to_equal(False)

    def test_a_link_is_moved_and_what_it_leads_to_is_left_as_it_is(self) -> None:
        state.directory()
        elsewhere = self.root / "elsewhere"
        elsewhere.write_bytes(b"not ours to touch")
        elsewhere.chmod(0o644)
        os.symlink(elsewhere, self.root / "s" / "thing")
        state.set_aside("thing", "thing.aside")
        expect(os.path.islink(self.root / "s" / "thing.aside")).to_equal(True)
        expect(elsewhere.read_bytes()).to_equal(b"not ours to touch")
        expect(stat.S_IMODE(elsewhere.stat().st_mode)).to_equal(0o644)

    def test_a_folder_in_the_way_is_said(self) -> None:
        state.write("thing", b"old")
        (self.root / "s" / "thing.aside").mkdir()
        with self.assertRaises(OSError):
            state.set_aside("thing", "thing.aside")
        expect(state.read("thing")).to_equal(b"old")

    def test_names_that_lead_out_of_the_folder_are_refused(self) -> None:
        state.write("thing", b"old")
        for name in ("../out", "a/b", ""):
            with self.assertRaises(ValueError):
                state.set_aside("thing", name)
            with self.assertRaises(ValueError):
                state.set_aside(name, "thing.aside")

    def _leftovers(self) -> list:  # type: ignore[type-arg]
        return sorted(
            one.name for one in (self.root / "s").iterdir() if one.name.startswith(".")
        )

    def test_set_aside_leaves_the_record_until_replaced(self) -> None:
        state.write("thing", b"old")
        state.set_aside("thing", "thing.aside")
        # Still under its own name, and a second name holds the same record.
        expect(state.read("thing")).to_equal(b"old")
        expect(state.read("thing.aside")).to_equal(b"old")
        expect(self._leftovers()).to_equal([])
        state.write("thing", b"new")
        expect(state.read("thing")).to_equal(b"new")
        expect(state.read("thing.aside")).to_equal(b"old")

    def test_set_aside_falls_back_to_a_copy_when_linking_is_refused(self) -> None:
        for refusal in (errno.EPERM, errno.EXDEV, errno.ENOTSUP):
            with self.subTest(refusal=refusal):
                state.write("thing", b"old")
                (self.root / "s" / "thing").chmod(0o644)
                with patch("os.link", side_effect=OSError(refusal, "refused")):
                    state.set_aside("thing", "thing.aside")
                source = self.root / "s" / "thing"
                aside = self.root / "s" / "thing.aside"
                expect(source.read_bytes()).to_equal(b"old")
                expect(aside.read_bytes()).to_equal(b"old")
                expect(os.path.samefile(source, aside)).to_equal(False)
                expect(stat.S_IMODE(aside.stat().st_mode)).to_equal(0o600)
                expect(self._leftovers()).to_equal([])

    def test_set_aside_does_not_chmod_by_name(self) -> None:
        state.write("thing", b"old")
        (self.root / "s" / "thing").chmod(0o644)
        with patch("os.chmod") as changed:
            state.set_aside("thing", "thing.aside")
        expect(changed.call_count).to_equal(0)
        # Neither name had its rights changed: what is set aside is a copy.
        expect(stat.S_IMODE((self.root / "s" / "thing").stat().st_mode)).to_equal(0o644)
        expect(stat.S_IMODE((self.root / "s" / "thing.aside").stat().st_mode)).to_equal(
            0o600
        )

    def test_a_file_of_another_account_is_not_copied_when_linking_is_refused(
        self,
    ) -> None:
        if os.geteuid() != 0:
            self.skipTest("only root can give a file away")
        state.write("thing", b"old")
        path = self.root / "s" / "thing"
        path.chmod(0o644)
        os.chown(path, 1000, 1000)
        with patch("os.link", side_effect=OSError(errno.EXDEV, "refused")):
            with self.assertRaises(OSError):
                state.set_aside("thing", "thing.aside")
        expect(state.exists("thing.aside")).to_equal(False)
        expect(path.read_bytes()).to_equal(b"old")
        expect(self._leftovers()).to_equal([])

    def test_a_set_aside_that_fails_leaves_no_name_behind(self) -> None:
        state.write("thing", b"old")
        (self.root / "s" / "thing").chmod(0o644)
        with patch("os.replace", side_effect=OSError(errno.EIO, "failed")):
            with self.assertRaises(OSError):
                state.set_aside("thing", "thing.aside")
        expect(state.exists("thing.aside")).to_equal(False)
        expect(self._leftovers()).to_equal([])
        expect(
            [one.name for one in (self.root / "s").iterdir() if ".aside-" in one.name]
        ).to_equal([])
