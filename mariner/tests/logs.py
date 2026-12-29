"""Taking what a test is expected to make Meepearl say out of the output.

Meepearl says things at WARNING that a test is right to provoke: a wrong
password, a refused request, a file that cannot be read. Left alone they
print among the dots of a run, and hide what is not expected.

``expect_warnings`` takes the WARNING records of the loggers named, and
only those of that level: an error, or a warning from a logger not named,
still prints. What was taken is returned, to be looked at.
"""

import logging
from typing import List, Optional
from unittest import TestCase


def _is_assert_logs_handler(handler: logging.Handler) -> bool:
    """The handler ``assertLogs`` puts on a logger: the one that keeps what it
    sees in a ``watcher`` with the records. Known by what it holds, not by
    its class, which is private to ``unittest``."""
    return isinstance(getattr(getattr(handler, "watcher", None), "records", None), list)


class _Taking(logging.Filter):
    def __init__(self, taken: List[logging.LogRecord], level: int) -> None:
        super().__init__()
        self.taken = taken
        self.level = level

    def filter(self, record: logging.LogRecord) -> bool:
        if record.levelno != self.level:
            return True
        # ``assertLogs`` has its own look at the logger, or at one above
        # it: left to it.
        logger: Optional[logging.Logger] = logging.getLogger(record.name)
        while logger is not None:
            if any(_is_assert_logs_handler(handler) for handler in logger.handlers):
                return True
            logger = logger.parent if logger.propagate else None
        self.taken.append(record)
        return False


def expect_warnings(
    test: TestCase, *names: str, level: int = logging.WARNING
) -> List[logging.LogRecord]:
    """Take the records of *level* made by the loggers *names*, until the
    end of *test*. The root logger is named ``""``."""
    taken: List[logging.LogRecord] = []
    for name in names:
        logger = logging.getLogger(name)
        taking = _Taking(taken, level)
        logger.addFilter(taking)
        test.addCleanup(logger.removeFilter, taking)
    return taken


def messages(records: List[logging.LogRecord]) -> List[str]:
    return [record.getMessage() for record in records]
