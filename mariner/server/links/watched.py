"""Printers that are watched, and not told anything.

What is known of how they are spoken to is enough to say what they do, and not
to be sure of what a command leads to: none is sent.
"""

from pathlib import Path
from typing import Callable, NoReturn

from mariner.exceptions import CommandNotSent, UnexpectedPrinterResponse
from mariner.printer import PrintStatus, has_control_character
from mariner.server.links import NotSent

LONGEST_NAME = 255
MOST_LAYERS = 1_000_000


def as_name(value: object) -> str:
    """The name of a file, without its folder; "" for what is none."""
    if not isinstance(value, str):
        return ""
    name = value.replace("\\", "/").rsplit("/", 1)[-1]
    if len(name) > LONGEST_NAME or has_control_character(name):
        return ""
    return name


class WatchedPrinter:
    def __init__(self, address: str) -> None:
        self._address = address
        self._selected = ""

    def __enter__(self) -> "WatchedPrinter":
        return self

    def __exit__(self, *_: object) -> None:
        pass

    def get_print_status(self) -> PrintStatus:
        raise NotImplementedError()

    def get_firmware_version(self) -> str:
        raise UnexpectedPrinterResponse("version")

    def get_selected_file(self) -> str:
        return self._selected

    def _not_told(self, *_: object) -> NoReturn:
        raise CommandNotSent("")

    start_printing: Callable[..., NoReturn] = _not_told
    pause_printing: Callable[..., NoReturn] = _not_told
    resume_printing: Callable[..., NoReturn] = _not_told
    stop_printing: Callable[..., NoReturn] = _not_told
    reboot: Callable[..., NoReturn] = _not_told

    def send(self, path: Path, told: Callable[[int, int], bool]) -> None:
        raise NotSent()
