import os
import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from pyexpect import expect

from mariner import config
from mariner.server.app import app
from mariner.server.files import is_kept_by_macos, is_macos_companion
from mariner.server.providers.sdcp.bridge import PrinterBridge


class MacosCompanionTest(TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def _file(self, name: str, contents: bytes) -> Path:
        path = self.root / name
        path.write_bytes(contents)
        return path

    def test_what_macos_writes_beside_a_file_is_one(self) -> None:
        marked = b"\x00\x05\x16\x07\x00\x02\x00\x00Mac OS X        rest"
        expect(is_macos_companion(self._file("._model.ctb", marked))).to_equal(True)
        expect(is_macos_companion(str(self.root / "._model.ctb"))).to_equal(True)

    def test_with_what_it_keeps_of_a_folder_it_is_told_to_nobody(self) -> None:
        marked = b"\x00\x05\x16\x07\x00\x02\x00\x00Mac OS X        rest"
        for name, contents, kept in (
            ("._model.ctb", marked, True),
            (".DS_Store", b"\x00\x00\x00\x01Bud1", True),
            ("._other.ctb", b"a model", False),
            (".hidden.ctb", b"a model", False),
            ("model.ctb", b"a model", False),
        ):
            expect((name, is_kept_by_macos(self._file(name, contents)))).to_equal(
                (name, kept)
            )
        with (
            patch("mariner.config.get_files_directory", return_value=self.root),
            patch("mariner.server.auth.let_in", return_value=True),
        ):
            client = app.test_client()
            listed = client.get("/api/list_files").get_json()["files"]
            sent = client.get("/uvtools/files").get_json()["files"]
            asked = PrinterBridge()._printable_files_newest_first(9)
        names = ["._other.ctb", ".hidden.ctb", "model.ctb"]
        expect(sorted(one["filename"] for one in listed)).to_equal(names)
        expect(sorted(sent)).to_equal(names)
        expect(sorted(asked)).to_equal(names)

    def test_the_name_alone_does_not_make_one(self) -> None:
        expect(is_macos_companion(self._file("._model.ctb", b"a model"))).to_equal(
            False
        )

    def test_the_contents_alone_do_not_make_one(self) -> None:
        marked = b"\x00\x05\x16\x07\x00\x02\x00\x00Mac OS X        rest"
        expect(is_macos_companion(self._file("model.ctb", marked))).to_equal(False)

    def test_what_is_not_a_file_is_not_opened(self) -> None:
        # Opening a pipe would wait for a writer that never comes.
        os.mkfifo(self.root / "._pipe.ctb")
        expect(is_macos_companion(self.root / "._pipe.ctb")).to_equal(False)

    def test_what_cannot_be_opened_is_not_one(self) -> None:
        os.mkdir(self.root / "._folder.ctb")
        expect(is_macos_companion(self.root / "._folder.ctb")).to_equal(False)
        expect(is_macos_companion(self.root / "._gone.ctb")).to_equal(False)


class CacheDirectoryTest(TestCase):
    def setUp(self) -> None:
        # The folder used instead is made in the temporary folder: a
        # folder of the test's own, so that nothing is left in /tmp.
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.temporary = temporary.name
        patched = patch("tempfile.gettempdir", return_value=self.temporary)
        patched.start()
        self.addCleanup(patched.stop)

    def test_parsed_files_are_kept_apart_from_what_else_is_stored_there(self) -> None:
        # Emptying what is remembered of files, at each start, must leave
        # the rest alone: the history of prints shown to slicers, for one.
        kept = Path(app.config["CACHE_DIR"])
        expect(os.path.isdir(kept)).to_equal(True)
        expect(config.get_sdcp_history_path()).to_equal(None)

    def test_a_cache_directory_that_cannot_be_used_does_not_stop_the_start(
        self,
    ) -> None:
        # Left by a run under another account, say.
        from mariner.server.app import usable_cache_directory

        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        blocked = Path(directory.name) / "a-file"
        blocked.write_bytes(b"x")
        with self.assertLogs("mariner.server.app", level="WARNING"):
            fallback = usable_cache_directory(str(blocked / "parsed"))
        expect(os.path.isdir(fallback)).to_equal(True)
        expect(os.access(fallback, os.W_OK)).to_equal(True)
        wanted = str(Path(directory.name) / "fine" / "parsed")
        expect(usable_cache_directory(wanted)).to_equal(wanted)
        expect(os.path.isdir(wanted)).to_equal(True)

    def _refused(self, wanted: Path) -> str:
        from mariner.server.app import usable_cache_directory

        with self.assertLogs("mariner.server.app", level="WARNING"):
            used = usable_cache_directory(str(wanted))
        expect(Path(used).resolve() == wanted.resolve()).to_equal(False)
        return used

    def test_a_cache_directory_reached_through_a_link_is_not_used(self) -> None:
        # What it holds is removed at each start and as room is needed.
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        (root / "elsewhere").mkdir()
        os.symlink(root / "elsewhere", root / "link")
        self._refused(root / "link")
        self._refused(root / "link" / "parsed")

    def test_a_cache_directory_among_the_models_is_not_used(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        models = Path(directory.name)
        with patch("mariner.config.get_files_directory", return_value=models):
            self._refused(models)
            self._refused(models / "parsed")
        expect(os.listdir(models)).to_equal([])

    def test_the_folder_used_instead_is_this_account_s_and_the_same_each_time(
        self,
    ) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        blocked = Path(directory.name) / "a-file"
        blocked.write_bytes(b"x")
        first = self._refused(blocked / "parsed")
        second = self._refused(blocked / "parsed")
        expect(first).to_equal(second)
        expect(first.startswith(self.temporary + os.sep)).to_equal(True)
        status = os.stat(first)
        expect(status.st_uid).to_equal(os.geteuid())
        expect(status.st_mode & 0o077).to_equal(0)

    def test_any_number_of_files_can_be_remembered(self) -> None:
        expect(app.config["CACHE_THRESHOLD"]).to_equal(0)
