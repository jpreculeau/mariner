"""Telling that the supply of this computer went under voltage in a print.

The computer can be powered by the printer, with little to spare. One that goes
off for want of it takes the drive the printer reads from with it, and the
print. Somebody is told, once for each print, and the page says so until it was
read or until the next print. Nothing is paused nor stopped for it.

The kernel asks the firmware every two seconds whether there was an
under-voltage since it last asked, and shows the answer until it asks again
(``drivers/hwmon/raspberrypi-hwmon.c``). Looked at a little more often than
that, none is missed. Whether something prints comes from the history: the
printer is asked nothing.
"""

import json
import logging
import threading
import time
from typing import Any, Dict, NamedTuple, Optional

from flask import Blueprint, Response, jsonify, request

from mariner.server import heating, home_assistant, state
from mariner.server.diagnostics import under_voltage
from mariner.server.providers.sdcp.history import TaskRecord, recorder

logger: logging.Logger = logging.getLogger(__name__)

WHILE_PRINTING_SECS = 1.5
OTHERWISE_SECS = 10.0

_KEPT_AS = "supply.json"


class Weakened(NamedTuple):
    """What was seen in a print: the one under way, or the last one."""

    print_id: str
    file: str
    times: int
    first_at: int
    last_at: int
    # Somebody has read it: the page no longer says it.
    is_read: bool = False
    # Read back after a restart: only the first time is written down.
    at_least: bool = False


# Never held while anybody is told. Changed under it, and replaced whole.
_lock = threading.Lock()
_weakened: Optional[Weakened] = None


def _keep(weakened: Weakened) -> None:
    kept = weakened._asdict()
    del kept["at_least"]
    with state.keeping():
        state.write(_KEPT_AS, json.dumps(kept).encode("utf-8"))


def _load() -> None:
    """Take up what was written down before Meepearl started."""
    global _weakened
    try:
        raw = None if state.is_makeshift() else state.read(_KEPT_AS)
        if raw is None:
            return
        kept = Weakened(**json.loads(raw))
        if [type(one) for one in kept[:6]] != [str, str, int, int, int, bool]:
            raise ValueError("not what is written here")
    except (OSError, ValueError, TypeError, RecursionError) as error:
        logger.warning(
            "What was noted of the supply cannot be read: %s", type(error).__name__
        )
        return
    with _lock:
        _weakened = kept._replace(at_least=True)


def _forget_another_than(print_id: str) -> None:
    """A print is under way: what was seen in the one before is old news."""
    global _weakened
    with _lock:
        if _weakened is None or _weakened.print_id == print_id:
            return
        _weakened = None
        try:
            state.remove(_KEPT_AS)
        except OSError as error:
            logger.warning("What was noted of the supply stays: %s", error)


def _note(task: TaskRecord, is_new: bool) -> None:
    """It is under voltage in this print; *is_new*: it was not just before."""
    global _weakened
    now = int(time.time())
    with _lock:
        known = _weakened
        if known is not None:
            _weakened = known._replace(times=known.times + is_new, last_at=now)
            return
        first = Weakened(task.task_id, task.filename, 1, now, now)
        _weakened = first
    logger.warning("The supply went under voltage during a print")
    home_assistant.tell(home_assistant.Event.UNDER_VOLTAGE, first.file)
    # Once for a print, to spare the card. Now: this computer may go off next.
    try:
        with _lock:
            _keep(_weakened or first)
    except OSError as error:
        logger.warning("Could not keep that the supply went low: %s", error)


class Watch:
    def __init__(self) -> None:
        self._was_low = False

    def look(self) -> float:
        """Look, and say in how many seconds to look again."""
        history = recorder()
        task = history.store.open_task() if history else None
        if (
            history is None
            or task is None
            or not history.store.seen_printing_within(heating.SEEN_WITHIN_SECS)
        ):
            self._was_low = False
            return OTHERWISE_SECS
        _forget_another_than(task.task_id)
        is_low = bool(under_voltage())
        if is_low:
            _note(task, is_new=not self._was_low)
        self._was_low = is_low
        return WHILE_PRINTING_SECS


def _look_for_ever() -> None:
    watch = Watch()
    failed = False
    while True:
        wait = OTHERWISE_SECS
        try:
            wait = watch.look()
            failed = False
        except Exception as error:
            if not failed:
                logger.warning("The supply is not looked at: %r", error)
            failed = True
        time.sleep(wait)


def start() -> None:
    """Look for as long as Meepearl runs, where this computer can tell."""
    if under_voltage() is None:
        return
    _load()
    threading.Thread(target=_look_for_ever, name="supply", daemon=True).start()


def forget() -> None:
    """As if Meepearl had just been started. For tests."""
    global _weakened
    _weakened = None


# -- the page -----------------------------------------------------------------


def shown() -> Optional[Dict[str, Any]]:
    """What the page says of it; None if there is nothing to say."""
    weakened = _weakened
    if weakened is None or weakened.is_read:
        return None
    return {
        "id": weakened.print_id,
        "file": weakened.file.rsplit("/", 1)[-1],
        "times": weakened.times,
        "at_least": weakened.at_least,
        "first_at": weakened.first_at,
        "last_at": weakened.last_at,
    }


supply_api = Blueprint("supply", __name__, url_prefix="/api/supply")
supply_api.register_error_handler(OSError, home_assistant.out_of_reach)


@supply_api.route("/seen", methods=["POST"])
def say_seen() -> Response:
    """Somebody has read it. For another print than *id*, nothing changes."""
    global _weakened
    asked = request.get_json(silent=True)
    wanted = asked.get("id") if isinstance(asked, dict) else None
    with _lock:
        known = _weakened
        if known is not None and known.print_id == wanted and not known.is_read:
            read = known._replace(is_read=True)
            _keep(read)
            _weakened = read
    return jsonify({"supply": shown()})
