"""Noting how warm it was during each print, from a sensor of Home Assistant.

Resin prints badly in the cold: afterwards, that says why. Nothing is asked
while no print is under way, nor where no sensor was named.

In a thread of its own: a sensor slow to answer holds up neither the following
of the print nor what else Home Assistant is told.
"""

import logging
import threading
from time import sleep

from mariner.server import home_assistant
from mariner.server.providers.sdcp.history import recorder

logger: logging.Logger = logging.getLogger(__name__)

EVERY_SECS: float = 60.0
# Not seen printing for longer, the printer may well be off, and the room cold.
SEEN_WITHIN_SECS: float = 120.0


def look() -> None:
    """Note the temperature, if a print is under way."""
    history = recorder()
    if history is None or not history.store.seen_printing_within(SEEN_WITHIN_SECS):
        return
    reading = home_assistant.temperature()
    if reading is not None:
        history.store.note_temperature(*reading)


def _look_for_ever() -> None:
    while True:
        sleep(EVERY_SECS)
        try:
            look()
        except Exception as error:
            # Its kind alone, as wherever the token is at hand.
            logger.warning("Could not note how warm it is: %s", type(error).__name__)


def start() -> None:
    threading.Thread(target=_look_for_ever, name="thermometer", daemon=True).start()
