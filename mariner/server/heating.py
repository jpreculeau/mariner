"""Switching off, through Home Assistant, what heats the printer.

Off when a print is over, however it ended, and when the printer goes silent.
On when a file arrives, only if that was asked for, and for a while only: off
again if no print begins. Never on during a print.

Kept on, or switched on again, while a print drips, if whoever asks for that asks
for it as well: warm resin runs better.

Somebody can switch it on or off from the page, at any time: on, it is limited
and goes off as when a file arrives; off, it stays off.

Meepearl is no safety device: it can stop at any time, and so can the network.
So a timer of Home Assistant's own runs while the heater is wanted. Meepearl
starts it again and again; once Meepearl no longer does, it runs out, and an
automation there switches the heater off. Nothing is switched on unless that
timer was seen running.

What is wanted is worked out anew at each look, from the print and not from
what was told of it: nothing depends on an event that could be missed.
"""

import logging
import threading
import time
from typing import Callable, Optional, Tuple

from mariner import config
from mariner.server import home_assistant, sending, state
from mariner.server.home_assistant import Problem
from mariner.server.providers.sdcp.history import PrintRecorder, recorder

logger: logging.Logger = logging.getLogger(__name__)

EVERY_SECS: float = 30.0
# Not seen printing for longer, the printer may well be off.
SEEN_WITHIN_SECS: float = 120.0
# How long Home Assistant's timer runs, and how often it is started again.
TIMER_MINUTES = 20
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
        self._started_at: float = time.monotonic()
        self._in_use: Optional[str] = home_assistant.a_heater(state.read(_KEPT_AS))
        self._kept: Optional[str] = self._in_use
        # Until when a print is waited for, and what is left of the tries.
        self._waiting_until: Optional[float] = None
        self._tries = 0
        # That, put off while the resin is stirred, and what it was before.
        self._put_off: Optional[Tuple[float, float]] = None
        # Until when it is wanted for a print that drips.
        self._drips_until: Optional[float] = None
        # Whether it was for that alone, which is over: a look has it off soon.
        self._has_dripped = False
        # Whether it is waited for because somebody switched it on.
        self._by_hand = False
        # Whether somebody switched it off, and it is yet to say that it is.
        self._off_by_hand = False
        self._renewed_at: Optional[float] = None
        self._asked_off = 0
        # How often somebody switched it off.
        self.times_off = 0

    def look(self, file_arrived: bool = False) -> None:
        """Do what is to be done now. Takes its time."""
        held = home_assistant.set_up()
        history = recorder() if config.get_follow_enabled() else None
        if history is None or not (held["enabled"] and held["heater"]):
            # Without the prints, one under way could be left in the cold.
            self._waiting_until = self._drips_until = None
            self._note(None)
            return
        now = time.monotonic()
        # Read once: a plate that is done does not wait for this look.
        drips_until = self._drips_until
        if drips_until is not None and now >= drips_until:
            self._drips_until = drips_until = None
        if self._in_use not in (None, held["heater"]):
            # Another one was named meanwhile: this one is not to stay on.
            self._switch_off(held)
            return
        if self._waiting_until is not None and sending.path_under_way() is not None:
            # On its way to the printer: its print is about to begin.
            self._waiting_until = max(self._waiting_until, now + SEEN_WITHIN_SECS)
        if history.store.seen_printing_within(SEEN_WITHIN_SECS):
            self._waiting_until = None
        elif file_arrived and held["heat_on_file"]:
            self._waiting_until = now + 60 * held["heat_wait_minutes"]
            self._tries = TRIES_TO_SWITCH_ON
            self._by_hand = False
        elif (
            self._waiting_until is None
            or now >= self._waiting_until
            or not (held["heat_on_file"] or self._by_hand)
        ):
            self._waiting_until = None
            if drips_until is None:
                if self._in_use and now - self._started_at >= SETTLING_SECS:
                    self._switch_off(held)
                return
        if self._off_by_hand and self._waiting_until is None:
            # Off all the same, during a print as well.
            self._switch_off(held)
            return
        self._off_by_hand = self._has_dripped = False
        self._asked_off = 0
        self._note(held["heater"])
        if self._waiting_until is not None and self._tries:
            self._switch_on(held, now)
            logger.info("The heater was switched on: a file arrived")
        elif self._renewed_at is None or now - self._renewed_at >= RENEWED_EVERY_SECS:
            self._start_timer(held, now)

    def switch_on(
        self, held: home_assistant.Held, times_off: Optional[int] = None
    ) -> None:
        """As somebody asks: until a print is over, or none has begun in time.

        Not if somebody switched it off since it was so *times_off* times.
        """
        if times_off not in (None, self.times_off):
            raise Problem("switched_off")
        history = self._check(held)
        now = time.monotonic()
        self._waiting_until = None
        if not history.store.seen_printing_within(SEEN_WITHIN_SECS):
            self._waiting_until = now + 60 * held["heat_wait_minutes"]
        self._by_hand = True
        self._ask_on(held, now)

    def stays_on(self, minutes: int) -> None:
        """If it waits for a print, for so many minutes from now at least."""
        until = self._waiting_until
        if until is None:
            return
        # Unless it was set anew since, it is still what it was at first.
        is_put_off = self._put_off is not None and self._put_off[0] == until
        before = self._put_off[1] if self._put_off and is_put_off else until
        self._waiting_until = max(until, time.monotonic() + 60 * minutes)
        self._put_off = self._waiting_until, before

    def stays_on_no_more(self) -> None:
        """It waits for as long as it did before, unless that was set anew."""
        put_off, self._put_off = self._put_off, None
        if put_off is not None and self._waiting_until == put_off[0]:
            self._waiting_until = put_off[1]

    def drips(self, held: home_assistant.Held, minutes: int) -> None:
        """Have it on for a print that drips, for so long at most: whatever else
        it is wanted for goes on as before."""
        if not (held["enabled"] and held["heater"]):
            # The looks to come would leave it on.
            raise Problem("failed")
        self._check(held)
        now = time.monotonic()
        before = self._waiting_until, self._tries
        self._drips_until = now + 60 * minutes
        try:
            self._ask_on(held, now)
        except BaseException:
            self._waiting_until, self._tries = before
            self.drips_no_more()
            raise
        # From when it is on, whatever Home Assistant took to say so.
        self._drips_until = time.monotonic() + 60 * minutes

    def drips_no_more(self) -> None:
        """The looks to come have it switched off, unless it is wanted still."""
        if self._drips_until is not None:
            self._has_dripped = self._waiting_until is None
        self._drips_until = None

    def _check(self, held: home_assistant.Held) -> PrintRecorder:
        history = recorder()
        if history is None or not can_be_seen_to():
            # Nothing would tell when it is to go off.
            raise Problem("not_followed")
        if self._in_use not in (None, held["heater"]):
            # The one it replaces is still being switched off.
            raise Problem("failed")
        return history

    def _ask_on(self, held: home_assistant.Held, now: float) -> None:
        self._off_by_hand = self._has_dripped = False
        self._tries, self._asked_off = 1, 0
        self._note(held["heater"])
        self._switch_on(held, now)

    def switch_off(self, held: home_assistant.Held) -> None:
        """As somebody asks. The looks to come see to it that it is off."""
        self._waiting_until = self._drips_until = None
        self._tries = 0
        self.times_off += 1
        if self._in_use in (None, held["heater"]):
            self._note(held["heater"])
            self._asked_off = 1
            self._off_by_hand = True
        home_assistant.act(held, "switch.turn_off", held["heater"])

    def is_wanted(self) -> bool:
        """Whether it is in use, and nobody has asked that it goes off."""
        return self._in_use is not None and not (
            self._asked_off or self._off_by_hand or self._has_dripped
        )

    def goes_off(self) -> Tuple[Optional[str], Optional[float]]:
        """When Meepearl will have it switched off, if it will: with what is
        going on ("print"), or in so many seconds."""
        until = [at for at in (self._waiting_until, self._drips_until) if at]
        if not self.is_wanted():
            # Asked to go off already: only its timer is left to say when.
            return (None, None)
        if until:
            return (None, max(0.0, max(until) - time.monotonic()))
        history = recorder() if config.get_follow_enabled() else None
        if history and history.store.seen_printing_within(SEEN_WITHIN_SECS):
            return ("print", None)
        return (None, None)

    def _note(self, in_use: Optional[str]) -> None:
        """Remember which heater is to be switched off in the end, if any."""
        self._in_use = in_use
        if in_use is None:
            self._renewed_at = None
            self._asked_off = 0
            self._off_by_hand = self._has_dripped = False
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
        home_assistant.start_timer(held, held["heater_timer"], TIMER_MINUTES)
        self._renewed_at = now
        home_assistant.clear_note("heater")

    def _switch_on(self, held: home_assistant.Held, now: float) -> None:
        self._tries -= 1
        try:
            if self._kept != held["heater"]:
                raise Problem("failed")
            self._start_timer(held, now)
        except Problem:
            if not self._tries:
                self._waiting_until = None
            raise
        # From here on it has its limit. Should this fail, it may be on all the
        # same: as was asked, and until the wait is over like any other.
        home_assistant.act(held, "switch.turn_on", held["heater"])
        self._tries = 0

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
                home_assistant.note("heater", problem.code)
                said = None
            if said == "off":
                logger.info("The heater is off")
                # That one did not switch on stays said.
                home_assistant.clear_note("heater", but="no_timer")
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


def in_use() -> bool:
    """Whether there is a heater to be switched off in the end."""
    return home_assistant.a_heater(state.read(_KEPT_AS)) is not None


def is_wanted() -> bool:
    """Whether the heater is in use, and not being switched off."""
    known = _the.known()
    return in_use() if known is None else known.is_wanted()


def can_be_seen_to() -> bool:
    """Whether the prints are followed, which tells when it is to go off."""
    return config.get_follow_enabled() and recorder() is not None


def times_switched_off() -> int:
    """How often somebody switched it off since Meepearl was started."""
    known = _the.known()
    return 0 if known is None else known.times_off


def _wait() -> bool:
    """Until the next look. Whether a file arrived."""
    arrived = home_assistant.file_arrived.wait(EVERY_SECS)
    home_assistant.file_arrived.clear()
    return arrived


# The one there is, for the looks and for the page: one at a time.
_the: "home_assistant.OneAtATime[Heating]" = home_assistant.OneAtATime(Heating)


def _look(file_arrived: bool) -> None:
    with _the.held() as heating:
        heating.look(file_arrived)


def switch(
    held: home_assistant.Held, on: bool, times_off: Optional[int] = None
) -> None:
    """Switch the heater on or off, as somebody asks. *times_off*: see
    ``Heating.switch_on``."""
    with _the.held() as heating:
        if on:
            heating.switch_on(held, times_off)
        else:
            heating.switch_off(held)


def stays_on(minutes: int) -> None:
    """Have it wait for a print for so many minutes from now at least, if it is
    on for one, whoever asked for that: the resin is stirred first."""
    if _the.known() is not None:
        with _the.held() as heating:
            heating.stays_on(minutes)


def stays_on_no_more() -> None:
    """The print that the resin was stirred for is given up."""
    # Without waiting for a look under way: a page does for the answer.
    if (known := _the.known()) is not None:
        known.stays_on_no_more()


def drips(minutes: int, is_stopped: Callable[[], bool]) -> bool:
    """Have the heater on for a print that drips, unless that was stopped by the
    time that the heater can be seen to. Whether it was switched on."""
    try:
        with _the.held() as heating:
            if is_stopped():
                return False
            heating.drips(home_assistant.set_up(), minutes)
        return True
    except (Problem, OSError) as error:
        logger.warning("The heater is not on for a print that drips: %s", error)
        return False


def drips_no_more() -> None:
    # Without waiting for a look under way: the plate is free again at once.
    if (known := _the.known()) is not None:
        known.drips_no_more()


def goes_off() -> Tuple[Optional[str], Optional[float]]:
    known = _the.known()
    return (None, None) if known is None else known.goes_off()


def forget() -> None:
    """As if Meepearl had just started. For tests."""
    _the.forget()


def _look_for_ever() -> None:
    home_assistant.look_for_ever("heater", _look, _wait, logger)


def start() -> None:
    threading.Thread(target=_look_for_ever, name="heating", daemon=True).start()
