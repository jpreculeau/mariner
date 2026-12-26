"""Switching off, through Home Assistant, what heats the printer.

Off when a print is over, however it ended, and when the printer goes silent.
On when a file arrives, only if that was asked for, and for a while only: off
again if no print begins. Never on during a print.

Mariner is no safety device: it can stop at any time, and so can the network.
So a timer of Home Assistant's own runs while the heater is wanted. Mariner
starts it again and again; once Mariner no longer does, it runs out, and an
automation there switches the heater off. Nothing is switched on unless that
timer was seen running.

What is wanted is worked out anew at each look, from the print and not from
what was told of it: nothing depends on an event that could be missed.
"""

import logging
import threading
import time
from typing import Optional

from mariner import config
from mariner.server import home_assistant, state
from mariner.server.home_assistant import Problem
from mariner.server.providers.sdcp.history import recorder

logger: logging.Logger = logging.getLogger(__name__)

EVERY_SECS: float = 30.0
# Not seen printing for longer, the printer may well be off.
SEEN_WITHIN_SECS: float = 120.0
# How long Home Assistant's timer runs, and how often it is started again.
TIMER_LASTS = "00:20:00"
RENEWED_EVERY_SECS: float = 300.0
# After a start, the time it takes to see a print that went on meanwhile.
SETTLING_SECS: float = 180.0
TRIES_TO_SWITCH_ON = 3
# Asked so many times and still not off, somebody is told.
ASKED_BEFORE_TELLING = 3

# The heater to be switched off in the end, kept for the next start.
_KEPT_AS = "heating"


class Heating:
    def __init__(self) -> None:
        self._started_at = time.monotonic()
        self._in_use = home_assistant.a_heater(state.read(_KEPT_AS))
        self._kept = self._in_use
        # Until when a print is waited for, and what is left of the tries.
        self._waiting_until: Optional[float] = None
        self._tries = 0
        self._renewed_at: Optional[float] = None
        self._asked_off = 0

    def look(self, file_arrived: bool = False) -> None:
        """Do what is to be done now. Takes its time."""
        held = home_assistant.set_up()
        history = recorder() if config.get_follow_enabled() else None
        if history is None or not (held["enabled"] and held["heater"]):
            # Without the prints, one under way could be left in the cold.
            self._waiting_until = None
            self._note(None)
            return
        now = time.monotonic()
        if self._in_use not in (None, held["heater"]):
            # Another one was named meanwhile: this one is not to stay on.
            self._switch_off(held)
            return
        if history.store.seen_printing_within(SEEN_WITHIN_SECS):
            self._waiting_until = None
        elif file_arrived and held["heat_on_file"]:
            self._waiting_until = now + 60 * held["heat_wait_minutes"]
            self._tries = TRIES_TO_SWITCH_ON
        elif (
            self._waiting_until is None
            or now >= self._waiting_until
            or not held["heat_on_file"]
        ):
            self._waiting_until = None
            if self._in_use and now - self._started_at >= SETTLING_SECS:
                self._switch_off(held)
            return
        self._asked_off = 0
        self._note(held["heater"])
        if self._waiting_until is not None and self._tries:
            self._switch_on(held, now)
        elif self._renewed_at is None or now - self._renewed_at >= RENEWED_EVERY_SECS:
            self._start_timer(held, now)

    def _note(self, in_use: Optional[str]) -> None:
        """Remember which heater is to be switched off in the end, if any."""
        self._in_use = in_use
        if in_use is None:
            self._renewed_at = None
            self._asked_off = 0
        if self._kept == in_use:
            return
        try:
            with state.keeping():
                if in_use is None:
                    state.remove(_KEPT_AS)
                else:
                    state.write(_KEPT_AS, in_use.encode("ascii"))
        except state.WriteFailed as error:
            # Said each time it is tried: at each look, while it is wanted.
            logger.warning("Could not keep that the heater is in use: %s", error)
            return
        self._kept = in_use

    def _go_on_with(self, heater: str) -> None:
        self._asked_off = 0
        # Its timer may be another one as well.
        self._renewed_at = None
        self._note(heater)

    def _start_timer(self, held: home_assistant.Held, now: float) -> None:
        timer = held["heater_timer"]
        home_assistant.act(held, "timer.start", timer, duration=TIMER_LASTS)
        # Told of a timer it does not have, Home Assistant says all is well.
        if home_assistant.state_of(held, timer) != "active":
            raise Problem("no_timer")
        self._renewed_at = now
        home_assistant.clear_note()

    def _switch_on(self, held: home_assistant.Held, now: float) -> None:
        self._tries -= 1
        try:
            if self._kept != held["heater"]:
                raise Problem("failed")
            self._start_timer(held, now)
            home_assistant.act(held, "switch.turn_on", held["heater"])
        except Problem:
            if not self._tries:
                # It may be on all the same: the next look switches it off.
                self._waiting_until = None
            raise
        self._tries = 0
        logger.info("The heater was switched on: a file arrived")

    def _switch_off(self, held: home_assistant.Held) -> None:
        """Ask for it, look after it, and so on until it says it is off."""
        heater = self._in_use or held["heater"]
        if self._asked_off:
            try:
                said = home_assistant.state_of(held, heater)
            except Problem as problem:
                if problem.code != "unknown_target":
                    raise
                if heater != held["heater"]:
                    # The same one under a new name, most likely.
                    self._go_on_with(held["heater"])
                    return
                # Gone from there, and maybe still on: somebody is told below.
                home_assistant.note(problem.code)
                said = None
            if said == "off":
                logger.info("The heater is off")
                # That one did not switch on stays said.
                home_assistant.clear_note(but="no_timer")
                if heater != held["heater"]:
                    # The print may be over since: the other one is seen to.
                    self._go_on_with(held["heater"])
                    return
                self._note(None)
                # Or it would switch off what somebody switches on by hand.
                home_assistant.act(held, "timer.cancel", held["heater_timer"])
                return
            if self._asked_off == ASKED_BEFORE_TELLING:
                logger.warning("The heater does not say that it is off")
                home_assistant.tell(home_assistant.Event.HEATER_NOT_OFF, "")
            if self._asked_off >= ASKED_BEFORE_TELLING and heater != held["heater"]:
                # Out of order, and replaced maybe: the one in its place is not
                # to be left without a limit for its sake.
                self._go_on_with(held["heater"])
                return
        # Counted first: a plug out of reach can make it fail every time.
        self._asked_off += 1
        home_assistant.act(held, "switch.turn_off", heater)


def _look_for_ever() -> None:
    heating: Optional[Heating] = None
    failed: Optional[str] = None
    while True:
        file_arrived = home_assistant.file_arrived.wait(EVERY_SECS)
        home_assistant.file_arrived.clear()
        try:
            heating = heating or Heating()
            heating.look(file_arrived)
            failed = None
        except Exception as error:
            # Its kind alone, as wherever the token is at hand; and once.
            why = error.code if isinstance(error, Problem) else type(error).__name__
            if why != failed:
                logger.warning("The heater was not seen to: %s", why)
                failed = why
            if isinstance(error, Problem):
                home_assistant.note(why)


def start() -> None:
    threading.Thread(target=_look_for_ever, name="heating", daemon=True).start()
