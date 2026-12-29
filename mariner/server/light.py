"""A light by the printer, through Home Assistant: switched from the page and,
where that is ticked, taking the colour of how the print goes.

It is borrowed. How it was is read before the first colour and given back
some time after the print. Whoever changes it meanwhile, by hand or from
elsewhere, has the last word: it is left alone until another print.

While a print goes on, the light can have the colour of the resin in the vat, as
near to it as the rest allows: red and green say something here already.

No colour here has any blue in it, nor is any of them white: resin made for
405 nm hardens in violet light, and in blue to some extent.
"""

import colorsys
import logging
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

from mariner import config
from mariner.printer import PrinterState
from mariner.server import home_assistant, resins
from mariner.server.home_assistant import Problem
from mariner.server.printer_access import last_known
from mariner.server.providers.sdcp.history import (
    PrintRecorder,
    TaskRecord,
    TaskStatus,
    recorder,
)

logger: logging.Logger = logging.getLogger(__name__)

EVERY_SECS: float = 10.0
# How long the end of a print is shown.
END_SHOWN_SECS: float = 30 * 60
# Silent for this long in the middle of a print, the printer is worth a visit.
SILENT_SECS: float = 120.0
# Looks after which a light that does not take its colour is given up.
LOOKS_TO_OBEY = 6

# Hues, in degrees, all of them asked as deep as can be.
PRINTING, GO_AND_SEE, FINISHED = 30, 0, 120
_COLOURS: Tuple[int, int, int] = (PRINTING, GO_AND_SEE, FINISHED)
# How far a light may be from what it was asked: few make a green or a red as
# deep as that, and some say the one they make. In degrees, then in percent.
_MADE_WITHIN = (60.0, 50.0)
# How far what it says may be from what it said, with nobody touching it.
_SAME_WITHIN = (12.0, 15.0)
# The kinds of light that take a hue, in Home Assistant's words.
_TAKES_A_HUE = {"hs", "rgb", "rgbw", "rgbww", "xy"}


def _attributes(said: Dict[str, Any]) -> Dict[str, Any]:
    held = said.get("attributes")
    return held if isinstance(held, dict) else {}


def _pair(said: Dict[str, Any]) -> Optional[List[float]]:
    """The hue and the depth it says it has, if it does."""
    pair = _attributes(said).get("hs_color")
    if isinstance(pair, list) and len(pair) == 2:
        if all(type(one) in (int, float) for one in pair):
            return pair
    return None


def _colour(said: Dict[str, Any]) -> Optional[List[float]]:
    """The colour it is lit with. A white has a hue in Home Assistant's words
    too, a warm one that of amber: it is none here."""
    if said["state"] != "on":
        return None
    if _attributes(said).get("color_mode") in ("color_temp", "white"):
        return None
    return _pair(said)


def _near(
    one: Optional[List[float]],
    other: Optional[List[float]],
    within: Tuple[float, float],
) -> bool:
    if one is None or other is None:
        return False
    apart = abs(one[0] - other[0]) % 360
    return min(apart, 360 - apart) <= within[0] and abs(one[1] - other[1]) <= within[1]


def _is_one_of_ours(said: Dict[str, Any], *others: int) -> bool:
    lit = _colour(said)
    return any(_near(lit, [hue, 100], _SAME_WITHIN) for hue in (*_COLOURS, *others))


# How near to red and to green the colour of a resin may come.
_FROM_RED, _TO_GREEN = 15, 90


def _hue_of(colour: str) -> int:
    """The hue for a resin of this *colour*, written #rrggbb. That of any print
    if it is blue, violet or hardly has a colour."""
    red, green, blue = (part / 255 for part in bytes.fromhex(colour[1:]))
    turn, depth, brightness = colorsys.rgb_to_hsv(red, green, blue)
    hue = round(turn * 360)
    if depth < 0.25 or brightness < 0.2 or 170 <= hue < 330:
        return PRINTING
    if hue >= 330:
        return _FROM_RED
    return min(max(hue, _FROM_RED), _TO_GREEN)


def _while_printing(held: home_assistant.Held) -> int:
    resin = resins.in_vat() if held["light_resin"] else None
    return _hue_of(resin["colour"]) if resin else PRINTING


def _as_it_was(said: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """What to ask for to have it so again; None if it was off."""
    if said["state"] != "on":
        return None
    kept = _attributes(said)
    asked: Dict[str, Any] = {}
    if type(kept.get("brightness")) is int:
        asked["brightness"] = kept["brightness"]
    pair = _pair(said)
    if kept.get("color_mode") == "color_temp":
        if type(kept.get("color_temp_kelvin")) is int:
            asked["color_temp_kelvin"] = kept["color_temp_kelvin"]
    elif kept.get("color_mode") == "white":
        # Asked for by how bright it is.
        asked = {"white": asked.get("brightness", 255)}
    elif pair is not None:
        asked["hs_color"] = pair
    return asked


class Light:
    def __init__(self) -> None:
        self._looked = False
        # The last print there was when Meepearl was started: if it goes on, the
        # light may have been lit for it before.
        self._found: Optional[str] = None
        self._begin_with("")

    def _begin_with(self, light: str) -> None:
        self._light = light
        # The colour it was asked to take, what it said just before, and what
        # it said once it had: that is what tells a change made by hand.
        self._shown: Optional[int] = None
        self._before: Optional[List[float]] = None
        self._taken: Optional[List[float]] = None
        # The looks left for it to say so, and whether to ask again: what
        # went wrong may have been done all the same.
        self._looks = 0
        self._again = False
        # How it was: read once, before the first colour.
        self._was_read = False
        self._was: Optional[Dict[str, Any]] = None
        # The print during which it is left alone.
        self._left_for: Optional[str] = None

    def look(self) -> None:
        """Do what is to be done now. Takes its time."""
        held = home_assistant.set_up()
        light = held["light"] if held["enabled"] else ""
        if light != self._light:
            if held["enabled"]:
                self._let_go(held)
            self._begin_with(light)
        history = recorder() if config.get_follow_enabled() else None
        task = history.store.latest_task() if history else None
        if not self._looked:
            self._looked = True
            if task:
                self._found = task.task_id
        if not light:
            return
        wanted = None
        if held["light_follows"] and history and task:
            if self._left_for == task.task_id:
                return
            wanted = self._wanted(held, history, task)
        if wanted is None and self._shown is None:
            return
        said = home_assistant.read(held, light)
        if said["state"] not in ("on", "off"):
            # Out of reach: nothing is concluded from that.
            return
        if self._shown is not None and not self._still_ours(said):
            self._begin_with(light)
            self._left_for = task.task_id if task else None
            return
        if self._taken is not None:
            # It says that it was done, whatever was said of asking for it.
            self._again = False
        if wanted == self._shown and not self._again:
            return
        if wanted is None:
            self._give_back(held)
            return
        if not _TAKES_A_HUE & set(_attributes(said).get("supported_color_modes") or ()):
            return
        if not self._was_read:
            resumed = task is not None and task.task_id == self._found
            while_printing = _while_printing(held)
            if not (resumed and _is_one_of_ours(said, wanted, while_printing)):
                self._was = _as_it_was(said)
            self._was_read = True
        self._shown, self._looks = wanted, LOOKS_TO_OBEY
        self._before, self._taken = _colour(said), None
        self._again = True
        home_assistant.act(held, "light.turn_on", light, hs_color=[wanted, 100])
        self._again = False

    def _wanted(
        self, held: home_assistant.Held, history: PrintRecorder, task: TaskRecord
    ) -> Optional[int]:
        """The colour there is reason for. What decides it is all here."""
        if task.finished:
            # Only after a print it was lit for: Meepearl started since, or a
            # light just named, is no reason to light it.
            if self._shown is None or time.time() - task.end_time > END_SHOWN_SECS:
                return None
            if task.status == TaskStatus.COMPLETED:
                return FINISHED
            return GO_AND_SEE if task.status == TaskStatus.STOPPED else None
        known = last_known()
        state = known[0].state if known else None
        if state in (PrinterState.PRINTING, PrinterState.STARTING_PRINT):
            return _while_printing(held)
        if state == PrinterState.PAUSED:
            return GO_AND_SEE
        if state == PrinterState.CLOSED and self._shown is not None:
            silent = history.unseen_for()
            if silent > END_SHOWN_SECS:
                return None
            if silent > SILENT_SECS:
                return GO_AND_SEE
        # Not known just now.
        return self._shown

    def _still_ours(self, said: Dict[str, Any]) -> bool:
        shown = self._shown
        assert shown is not None
        lit = _colour(said)
        if self._taken is not None:
            return _near(lit, self._taken, _SAME_WITHIN)
        # Some lights take a while to say what they were told, and say what
        # they were meanwhile.
        self._looks -= 1
        if _near(lit, [shown, 100], _MADE_WITHIN):
            if self._looks <= 0 or not _near(lit, self._before, _SAME_WITHIN):
                self._taken = lit
                return True
        return self._looks > 0

    def _let_go(self, held: home_assistant.Held) -> None:
        """Give back the light that is no longer the one named."""
        if self._shown is None:
            return
        try:
            if self._still_ours(home_assistant.read(held, self._light)):
                self._give_back(held)
        except Problem as problem:
            logger.warning("The light named before stays as it is: %s", problem.code)

    def _give_back(self, held: home_assistant.Held) -> None:
        if self._was is None:
            home_assistant.act(held, "light.turn_off", self._light)
        else:
            home_assistant.act(held, "light.turn_on", self._light, **self._was)
        self._begin_with(self._light)


def switch(held: home_assistant.Held, on: bool) -> None:
    """Switch it on or off, as somebody asks: seen by the next look as a change
    made by hand."""
    action = "homeassistant.turn_on" if on else "homeassistant.turn_off"
    home_assistant.act(held, action, held["light"])


def _wait() -> bool:
    time.sleep(EVERY_SECS)
    return False


def _look(light: Light) -> None:
    light.look()
    # What went wrong before no longer does.
    home_assistant.clear_note("light")


def _look_for_ever() -> None:
    light = Light()
    home_assistant.look_for_ever("light", lambda _: _look(light), _wait, logger)


def start() -> None:
    threading.Thread(target=_look_for_ever, name="light", daemon=True).start()
