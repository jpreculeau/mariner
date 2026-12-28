"""No test opens a real serial port.

``serial.Serial.open`` is replaced, for the whole run, by one that
refuses a port with a path: a test that gets there reaches the hardware of
whoever runs it (``/dev/serial0``), and leaves it open at exit. A test
of the printer gives it a stand-in port instead.
"""

from typing import Any, Callable, List, Optional
from unittest import TestCase, TestResult

import serial

_real_open: Callable[..., None] = serial.Serial.open

# Each refusal, looked at when the test that caused it is over: an
# application that swallows ``RealPortOpened`` (``except Exception``, a 500
# handler) still fails that test, in the process that ran it (a runner that
# uses several processes does not share this list).
REFUSED: List[str] = []


class RealPortOpened(AssertionError):
    """A test tried to open a real serial port."""


def _refuse(self: serial.Serial, *args: Any, **kwargs: Any) -> None:
    if self.port:
        REFUSED.append(str(self.port))
        raise RealPortOpened(
            f"a test opened the real serial port {self.port!r}: "
            "give it a stand-in port"
        )
    return _real_open(self, *args, **kwargs)


def _no_refusal_since(before: int) -> None:
    if len(REFUSED) > before:
        raise RealPortOpened(
            f"a test opened the real serial port {REFUSED[before]!r}, "
            "and the code swallowed the refusal"
        )


_run: Callable[..., Optional[TestResult]] = TestCase.run


def _run_checked(self: TestCase, result: Optional[TestResult] = None) -> Any:
    # Registered first, so run last: after the set-up, the test, the
    # tear-down and the other clean-ups, and reported as part of this test.
    self.addCleanup(_no_refusal_since, len(REFUSED))
    return _run(self, result)


# Installed by the import: ``mariner.tests`` imports this first.
serial.Serial.open = _refuse  # type: ignore[method-assign]
TestCase.run = _run_checked  # type: ignore[method-assign]
