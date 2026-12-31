"""The printer in the Home application of an iPhone. Optional, off at first.

Meepearl is then an accessory of its own, with nothing in between: a sensor
says that a print is under way, another that somebody is needed. Home tells of
them on the phone and starts automations from them. As with MQTT (see
``mqtt``), nothing can be asked of the printer there.

The iPhone is paired with a code that the page shows. What proves the pairing
is kept with the password, and goes when this is switched off.
"""

import asyncio
import importlib.util
import ipaddress
import json
import logging
import re
import socket
import threading
import time
from typing import Any, Dict, NamedTuple, Optional, Tuple

from flask import Blueprint, Response, abort, jsonify, request

from mariner import config
from mariner.own_version import own_version
from mariner.server import home_assistant, how_it_goes, state
from mariner.server.home_assistant import Event

logger: logging.Logger = logging.getLogger(__name__)

_KEPT_AS = "homekit.json"
# Written by what speaks to the telephones: its key, and theirs.
_KEYS_KEPT_AS = "homekit.keys"
PORT = 51827
# What goes round the network takes no more, with the few signs added to it.
_NAME_AT_MOST_BYTES = 56

EVERY_SECS: float = 2.0
AGAIN_AFTER_SECS: float = 30.0
# How long the sensor stays on: Home tells of it when it comes on.
NEEDS_YOU_SECS: float = 60.0
_NEEDS_YOU: Tuple[Event, ...] = (
    Event.PRINT_NOT_LAUNCHED,
    Event.PRINT_FINISHED,
    Event.PRINT_STOPPED,
    Event.PRINT_ENDED,
    Event.CHECK_PAUSE,
    Event.CHECK_MISSED,
    Event.PRINT_NOT_GROWING,
    Event.PRINTER_SILENT,
    Event.HEATER_NOT_OFF,
    Event.FAN_NOT_ON,
    Event.ROBOT_NOT_DONE,
)
WORDS: Dict[str, Dict[str, str]] = {
    "en": {"printing": "Printing", "needs_you": "Printer needs you"},
    "fr": {"printing": "Impression en cours", "needs_you": "Imprimante à voir"},
}

_change_lock = threading.Lock()
_changed = threading.Event()
# It was switched off, even if it is on again since: the pairings are to go.
_to_forget = threading.Event()
_needed_at: Optional[float] = None
_driver: Any = None
_problem: Optional[str] = None
# The last problem the journal was told of, until it is there again.
_said: Optional[str] = None


def _can_be() -> bool:
    """Whether what speaks to the telephones is here: not on 32-bit systems."""
    return importlib.util.find_spec("chacha20poly1305_reuseable") is not None


def _held() -> Dict[str, Any]:
    """What is set up; OSError when it cannot be read just now."""
    nothing = {"enabled": False, "language": "en"}
    raw = None if state.is_makeshift() else state.read(_KEPT_AS)
    if raw is None:
        return nothing
    try:
        held = json.loads(raw)
        if type(held["enabled"]) is not bool or held["language"] not in WORDS:
            raise ValueError("not what is written here")
        return {name: held[name] for name in nothing}
    except (ValueError, KeyError, TypeError):
        logger.warning("What was set up for HomeKit cannot be read: it is off")
        return nothing


def note_event(event: Event, file: str) -> None:
    global _needed_at
    if event in _NEEDS_YOU:
        _needed_at = time.monotonic()


def _own_address() -> str:
    """The address telephones find this computer at. Nothing is sent."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as looking:
            # Any address outside: it is the way there that is asked.
            looking.connect(("192.0.2.1", 9))
            return str(looking.getsockname()[0])
    except OSError:
        own = _address_without_a_way_out()
        if own is None:
            raise
        return own


def _address_without_a_way_out() -> Optional[str]:
    """That of a network which leads nowhere else, as in some workshops."""
    import ifaddr

    for adapter in ifaddr.get_adapters():
        for one in adapter.ips:
            address = one.ip
            # A plain address for IPv4, more than that for IPv6.
            if isinstance(address, str):
                if not ipaddress.ip_address(address).is_loopback:
                    return address
    return None


def _shown_name() -> str:
    """The name of the printer, as the network can carry it."""
    cut = (config.get_printer_display_name() or "").encode()[:_NAME_AT_MOST_BYTES]
    name = cut.decode(errors="ignore").strip()
    # Told by its Latin letters and its digits alone: without any, by nothing.
    return name if re.search("[A-Za-z0-9]", name) else "Meepearl"


async def _be_there(language: str) -> None:
    """Answer the telephones, until something else is set up."""
    global _driver, _problem, _said
    from mariner.server import homekit_accessory

    profile = config.get_printer_profile() or {}
    address = _own_address()
    driver = homekit_accessory.driver_for(
        address,
        PORT,
        state.directory() / _KEYS_KEPT_AS,
        asyncio.get_running_loop(),
    )
    printer = homekit_accessory.Printer(
        driver,
        {
            "name": _shown_name(),
            "version": own_version(),
            "maker": profile.get("brand") or "Meepearl",
            "model": profile.get("model") or "Meepearl",
            "serial": "Meepearl",
            **WORDS[language],
        },
    )
    driver.add_accessory(printer)
    try:
        await driver.async_start()
        _driver, _problem, _said = driver, None, None
        paired = driver.state.paired
        while not _changed.is_set() and _own_address() == address:
            _tell(printer)
            await asyncio.sleep(EVERY_SECS)
            if paired and not driver.state.paired:
                # Removed from Home on the iPhone: another code for the next.
                return
            paired = driver.state.paired
    finally:
        _driver = None
        await _leave(driver)


async def _leave(driver: Any) -> None:
    """Stop answering, even if it was there by half only."""
    try:
        await driver.async_stop()
    except Exception:
        # It gives up at the first thing that is missing. What it leaves open
        # would keep the port from the next try.
        if driver.http_server.server is not None:
            driver.http_server.async_stop()
        if driver.advertiser is not None:
            await driver.advertiser.async_close()


class Shown(NamedTuple):
    """What a home is told of the printer, here and by ``mqtt``."""

    # None while nobody knows.
    printing: Optional[bool]
    needs_you: bool


def shown() -> Shown:
    now = how_it_goes.now()
    doing = None if now is None else now["state"]
    needed_at = _needed_at
    is_known = doing not in (None, "unreachable")
    return Shown(
        printing=doing in ("starting", "printing", "paused") if is_known else None,
        needs_you=needed_at is not None
        and time.monotonic() - needed_at < NEEDS_YOU_SECS,
    )


def _tell(printer: Any) -> None:
    printer.tell(**shown()._asdict())


def _once() -> None:
    _changed.clear()
    held = _held()
    off = _to_forget.is_set() or not held["enabled"]
    if off and not state.is_makeshift():
        # The iPhones it was paired with are nothing to it any more.
        if state.exists(_KEYS_KEPT_AS):
            state.remove(_KEYS_KEPT_AS)
        _to_forget.clear()
    if held["enabled"]:
        asyncio.run(_be_there(held["language"]))
        return
    _changed.wait()


def _go_on_for_ever() -> None:
    global _problem, _said
    while True:
        try:
            _once()
        except Exception as error:
            _problem = type(error).__name__
            # Again only once it was there in between, or for another reason.
            if _said != (now := f"{_problem}: {error}"):
                _said = now
                logger.warning("The printer is not in Home: %s", now)
            _changed.wait(AGAIN_AFTER_SECS)


def start() -> None:
    home_assistant.heard_by(note_event)
    threading.Thread(target=_go_on_for_ever, name="homekit", daemon=True).start()


def forget() -> None:
    """As if Meepearl had just been started. For tests."""
    global _driver, _problem, _said, _needed_at
    _driver = _problem = _said = _needed_at = None
    _changed.clear()
    _to_forget.clear()


# -- the page -----------------------------------------------------------------

homekit_api = Blueprint("homekit", __name__, url_prefix="/api/homekit")
homekit_api.register_error_handler(OSError, home_assistant.out_of_reach)


@homekit_api.route("", methods=["GET"])
def show() -> Response:
    enabled, driver = _held()["enabled"], _driver
    # What answers now may be of before the last change.
    there = enabled and driver is not None and not _changed.is_set()
    paired = there and driver.state.paired
    return jsonify(
        {
            "enabled": enabled,
            "possible": _can_be(),
            # Not known for the moment it takes to be there.
            "paired": paired if there else None,
            "code": driver.state.pincode.decode() if there and not paired else None,
            "problem": _problem if enabled else None,
            "prints_followed": config.get_follow_enabled()
            and config.get_sdcp_history_enabled(),
        }
    )


@homekit_api.route("", methods=["POST"])
def save() -> Response:
    global _problem
    given = request.get_json(silent=True)
    if (
        not isinstance(given, dict)
        or set(given) != {"enabled", "language"}
        or not isinstance(given["enabled"], bool)
        or given["language"] not in ("en", "fr")
    ):
        abort(400)
    with _change_lock, state.keeping():
        state.write(_KEPT_AS, json.dumps(given, sort_keys=True).encode("utf-8"))
    if not given["enabled"]:
        _to_forget.set()
    _problem = None
    _changed.set()
    logger.warning("The link to HomeKit was changed from %s", request.remote_addr)
    return show()
