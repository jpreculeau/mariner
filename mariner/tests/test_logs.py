import logging
from unittest import TestCase

from mariner.tests.logs import expect_warnings, messages


class ExpectWarningsTest(TestCase):
    def test_the_warnings_of_the_logger_named_are_taken(self) -> None:
        taken = expect_warnings(self, "mariner.tests.logs.sample")
        logging.getLogger("mariner.tests.logs.sample").warning("one %s", "thing")
        self.assertEqual(messages(taken), ["one thing"])

    def test_what_assert_logs_looks_at_is_left_to_it(self) -> None:
        taken = expect_warnings(self, "mariner.tests.logs.sample")
        with self.assertLogs("mariner.tests.logs.sample", level="WARNING") as seen:
            logging.getLogger("mariner.tests.logs.sample").warning("seen")
        self.assertEqual(seen.output, ["WARNING:mariner.tests.logs.sample:seen"])
        self.assertEqual(taken, [])
