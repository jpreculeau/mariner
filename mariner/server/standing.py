"""For how long the resin of the vat has stood, as far as is known.

Since the last print of the history, however it went, or since the plate last
stirred it to the end, whichever came last. What was done by hand, with another
resin or another vat, is not known here.

Whether to stir is gone by it, so what is not sure counts as not known, and the
resin is then taken to have stood for long: stirred for nothing it is no worse,
and printed with its pigments at the bottom it is.
"""

import logging
import os
import time
from typing import Optional

from mariner.server import state
from mariner.server.providers.sdcp.history import CLOCK_PUT_RIGHT, recorder

logger: logging.Logger = logging.getLogger(__name__)

# When it was last stirred to the end, in seconds since 1970.
_KEPT_AS = "stirred"

# What systemd-timesyncd has while it runs, the file in it once the clock was
# set from the network since the computer started; and a clock with a battery.
_TIMESYNCD = "/run/systemd/timesync"
_BATTERY_CLOCK = "/sys/class/rtc/rtc0"


def _is_clock_right() -> bool:
    """Whether the clock can be gone by. That of a small board stops with its
    power and goes on from there until the network sets it: resin that stood for
    three days would seem to have stood for a minute."""
    if os.path.isdir(_TIMESYNCD):
        return os.path.exists(f"{_TIMESYNCD}/synchronized")
    return os.path.exists(_BATTERY_CLOCK)


def was_stirred() -> None:
    """It was just stirred to the end. Not kept, it seems to have stood for
    longer than it did, which does no harm."""
    try:
        state.write(_KEPT_AS, str(int(time.time())).encode("ascii"))
    except OSError as error:
        logger.warning("When the resin was stirred could not be kept: %s", error)


def _stirred_at() -> Optional[int]:
    raw = state.read(_KEPT_AS)
    try:
        return None if raw is None else int(raw)
    except ValueError:
        return None


def rested_secs() -> Optional[int]:
    """For how many seconds it has stood; None if that is not known."""
    history = recorder()
    # Without a history, a print since it was stirred would go unseen.
    if history is None or not _is_clock_right():
        return None
    try:
        known = (history.store.last_seen_at(), _stirred_at())
    except OSError as error:
        logger.warning("When the resin was stirred cannot be read: %s", error)
        return None
    moments = [at for at in known if at is not None]
    if not moments:
        return None
    rested = int(time.time()) - max(moments)
    # Noted while the clock was ahead, it says nothing.
    return max(0, rested) if rested >= -CLOCK_PUT_RIGHT else None
