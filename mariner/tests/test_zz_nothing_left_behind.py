"""Checks made once the others are done.

The name puts this module last when the tests are found by discovery, so
that what it looks at is what all the others left. Run alone, or in a
smaller run, it checks that run.
"""

import os
import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

import mariner.tests
from mariner import config
from mariner.server.app import app as flask_app
from mariner.tests import leftovers


class NothingLeftBehindTest(TestCase):
    def test_no_folder_of_state_is_left_in_the_temporary_folder(self) -> None:
        # Made by ``mariner.server.state`` when it has nowhere else to keep
        # what it must: the test that causes it removes it.
        left = [
            path
            for path in leftovers.state_folders()
            if path not in leftovers.STATE_FOLDERS_AT_START
        ]
        self.assertEqual(left, [], "folders made by the tests and not removed")

    def test_what_the_application_parses_is_kept_in_a_folder_of_the_tests(
        self,
    ) -> None:
        # Not under /var/cache/meepearl, whichever test module was imported
        # first: looked at where the application keeps it, not by watching
        # the folder of the service, which a Meepearl that runs may write to.
        kept_in = str(flask_app.config["CACHE_DIR"])
        self.assertTrue(
            kept_in.startswith(mariner.tests.APART + os.sep),
            f"the application keeps what it parses in {kept_in}",
        )

    def test_the_folders_of_the_service_and_of_the_account_are_not_made(self) -> None:
        for path, existed in leftovers.EXISTED_AT_START.items():
            if not existed:
                self.assertFalse(os.path.lexists(path), f"{path} was made by the tests")

    def test_temporary_files_are_not_left_going_to_the_spool_directory(self) -> None:
        # Starting Meepearl sends them there for the whole process: a test
        # that starts it puts that back. Looked at this way, and not against
        # where they went at the start, because some runners give each of
        # their processes a temporary folder of its own.
        if leftovers.TEMPDIR_AT_START == config.get_spool_directory():
            self.skipTest("temporary files went to the spool directory from the start")
        self.assertNotEqual(tempfile.gettempdir(), config.get_spool_directory())


class StateFoldersTest(TestCase):
    def test_the_folders_of_state_in_the_temporary_folder_are_found(self) -> None:
        # So that the check above cannot look in the wrong place and find
        # nothing for ever.
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        (root / "meepearl-state-x").mkdir()
        (root / "meepearl-other").mkdir()
        with patch.object(leftovers, "TEMPDIR_AT_START", str(root)):
            with patch("tempfile.gettempdir", return_value=str(root)):
                found = leftovers.state_folders()
        self.assertEqual(found, [str(root / "meepearl-state-x")])
