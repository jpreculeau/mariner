"""No test opens a real serial port.

``serial.Serial.open`` is replaced, for the whole run, by one that
refuses a port with a path: a test that gets there reaches the hardware of
whoever runs it (``/dev/serial0``), and leaves it open at exit. A test
of the printer gives it a stand-in port instead.
"""

from typing import Any

import serial

_real_open = serial.Serial.open


class RealPortOpened(AssertionError):
    """A test tried to open a real serial port."""


def _refuse(self: serial.Serial, *args: Any, **kwargs: Any) -> None:
    if self.port:
        raise RealPortOpened(
            f"a test opened the real serial port {self.port!r}: "
            "give it a stand-in port"
        )
    return _real_open(self, *args, **kwargs)


# Installed by the import: ``mariner.tests`` imports this first.
serial.Serial.open = _refuse  # type: ignore[method-assign]
