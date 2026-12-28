"""Having the air drawn away while the printer is on, through Home Assistant.

The computer Meepearl runs on may well be powered by the printer, and go off
with it. So Meepearl never switches the fan off: it starts a timer of Home
Assistant's own again and again for as long as the printer answers. Once
Meepearl no longer does, whatever the reason, the timer runs out and an
automation there switches the fan off. A cable that is loose for a moment
changes nothing.

The fan is switched on when something begins: the printer answers, the heater
is in use, a print is under way. Switched off by hand after that, it is left
alone until something else begins, from the page as well.
"""

import logging
import threading
import time
from typing import Optional, Set

from mariner import config
from mariner.printer import PrinterState
from mariner.server import heating, home_assistant
from mariner.server.home_assistant import Problem
from mariner.server.printer_access import last_known
from mariner.server.providers.sdcp.history import PrintRecorder, recorder

logger: logging.Logger = logging.getLogger(__name__)

EVERY_SECS: float = 30.0
RENEWED_EVERY_MINUTES = 5
# Silent for no longer than this, the printer was not off: when it answers
# again, nothing begins.
AWAY_SECS: float = 120.0
TRIES_TO_SWITCH_ON = 3

_PRINTER, _HEATER = "printer", "heater"


class Fan:
    def __init__(self) -> None:
        self._begin_with(None)

    def _begin_with(self, fan: Optional[str]) -> None:
        self._fan = fan
        # What it is on for, and what is left of the tries to switch it on.
        self._reasons: Set[str] = set()
        self._tries: Optional[int] = None
        self._answered_at: Optional[float] = None
        self._renewed_at: Optional[float] = None

    def look(self) -> None:
        """Do what is to be done now. Takes its time."""
        held = home_assistant.set_up()
        history = recorder() if config.get_follow_enabled() else None
        if history is None or not (held["enabled"] and held["fan"]):
            # Nothing is known of the printer, or there is no fan.
            self._begin_with(None)
            return
        if held["fan"] != self._fan:
            self._begin_with(held["fan"])
        now = time.monotonic()
        answers = self._note_answer(now)
        reasons = self._reasons_now(history, now)
        begun = reasons - self._reasons
        if self._reasons - {_PRINTER, _HEATER}:
            # For a print, the heater is taken to be in use, on or not. One
            # switched on meanwhile has the fan switched on with it.
            begun.discard(_HEATER)
        if begun:
            self._tries = TRIES_TO_SWITCH_ON
        self._reasons = reasons
        wrong: Optional[Problem] = None
        # One that fails does not keep the other from being done.
        if answers or _HEATER in reasons:
            try:
                self._renew(held, now)
            except Problem as problem:
                wrong = problem
        if reasons and self._tries is not None:
            try:
                self._switch_on(held, urgent=reasons != {_PRINTER})
            except Problem as problem:
                wrong = wrong or problem
        if wrong is not None:
            raise wrong

    def _note_answer(self, now: float) -> bool:
        """Whether the printer answers."""
        known = last_known()
        if known is None or known[0].state == PrinterState.CLOSED:
            return False
        self._answered_at = now
        return True

    def _reasons_now(self, history: PrintRecorder, now: float) -> Set[str]:
        """What there is to have it on for."""
        reasons: Set[str] = set()
        if self._answered_at is not None and now - self._answered_at < AWAY_SECS:
            reasons.add(_PRINTER)
        if heating.is_wanted():
            reasons.add(_HEATER)
        task = history.store.open_task_id()
        if task is not None and _PRINTER in reasons:
            reasons.add(task)
        return reasons

    def switch_on(self, held: home_assistant.Held) -> None:
        """As somebody asks. Problem if it failed, or if nothing limits it."""
        self._tries = None
        self._renewed_at = None
        wrong: Optional[Problem] = None
        try:
            self._renew(held, time.monotonic())
        except Problem as problem:
            wrong = problem
        home_assistant.act(held, "homeassistant.turn_on", held["fan"])
        if wrong is not None:
            # Whatever the reason, it is on and nothing limits it.
            raise Problem("no_timer")

    def switch_off(self, held: home_assistant.Held) -> None:
        """As somebody asks: off until something else begins."""
        self._tries = None
        history = recorder() if config.get_follow_enabled() else None
        if history is not None:
            # What is going on already is no reason to switch it on again.
            self._fan = held["fan"]
            now = time.monotonic()
            self._note_answer(now)
            self._reasons = self._reasons_now(history, now)
        home_assistant.act(held, "homeassistant.turn_off", held["fan"])

    def stays_for(self) -> Optional[str]:
        """What keeps its timer from running out: "printer", "heater"."""
        for reason in (_PRINTER, _HEATER):
            if reason in self._reasons:
                return reason
        return None

    def _renew(self, held: home_assistant.Held, now: float) -> None:
        every = 60 * RENEWED_EVERY_MINUTES
        if self._renewed_at is not None and now - self._renewed_at < every:
            return
        self._renewed_at = None
        # The printer may go off just before the timer is started again: the
        # time asked for is then still given whole.
        minutes = held["fan_minutes"] + RENEWED_EVERY_MINUTES
        home_assistant.start_timer(held, held["fan_timer"], minutes)
        self._renewed_at = now
        home_assistant.clear_note("fan")

    def _switch_on(self, held: home_assistant.Held, urgent: bool) -> None:
        if home_assistant.state_of(held, held["fan"]) == "on":
            self._tries = None
            return
        if not self._tries:
            self._tries = None
            logger.warning("The fan does not say that it is on")
            if urgent:
                home_assistant.tell(home_assistant.Event.FAN_NOT_ON, "")
            return
        self._tries -= 1
        home_assistant.act(held, "homeassistant.turn_on", held["fan"])


# The one there is, for the looks and for the page: one at a time.
_the: "home_assistant.OneAtATime[Fan]" = home_assistant.OneAtATime(Fan)


def _look(_: bool) -> None:
    with _the.held() as fan:
        fan.look()


def switch(held: home_assistant.Held, on: bool) -> None:
    """Switch the fan on or off, as somebody asks."""
    with _the.held() as fan:
        if on:
            fan.switch_on(held)
        else:
            fan.switch_off(held)


def stays_for() -> Optional[str]:
    known = _the.known()
    return None if known is None else known.stays_for()


def forget() -> None:
    """As if Meepearl had just started. For tests."""
    _the.forget()


def _wait() -> bool:
    time.sleep(EVERY_SECS)
    return False


def _look_for_ever() -> None:
    home_assistant.look_for_ever("fan", _look, _wait, logger)


def start() -> None:
    threading.Thread(target=_look_for_ever, name="fan", daemon=True).start()
