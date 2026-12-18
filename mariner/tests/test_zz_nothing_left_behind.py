"""Checks made once the others are done.

The name puts this module last when the tests are found by discovery, so
that what it looks at is what all the others left. Run alone, or in a
smaller run, it checks that run.
"""

import os
import tempfile
from unittest import TestCase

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

    def test_nothing_is_written_under_the_cache_directory_of_the_service(
        self,
    ) -> None:
        # The tests keep what they parse in a temporary folder of their own.
        before = leftovers.CACHE_AT_START
        after = leftovers.snapshot(leftovers.CACHE_DIRECTORY)
        made = sorted(set(after) - set(before))
        removed = sorted(set(before) - set(after))
        changed = sorted(
            path for path in set(before) & set(after) if before[path] != after[path]
        )
        self.assertEqual(
            (made[:5], removed[:5], changed[:5]),
            ([], [], []),
            f"{leftovers.CACHE_DIRECTORY} was written by the tests",
        )

    def test_the_folders_of_the_service_and_of_the_account_are_not_made(self) -> None:
        for path, existed in leftovers.EXISTED_AT_START.items():
            if not existed:
                self.assertFalse(os.path.lexists(path), f"{path} was made by the tests")

    def test_temporary_files_still_go_where_they_went_at_the_start(self) -> None:
        # ``tempfile.tempdir`` is set for the whole process by what starts
        # Mariner (the spool directory): a test that starts it puts it back.
        self.assertEqual(tempfile.gettempdir(), leftovers.TEMPDIR_AT_START)
