"""The keys of the applications made for OctoPrint, and who asks for one.

A key is made at random, shown or handed over once, and only its hash is kept:
what is read here opens nothing. An application that has none asks for one, and
somebody signed in to Meepearl's page says yes or no. Until then the request is
in memory alone, and goes by itself after a few minutes.

As the access keys (see ``passkeys``), they stay when the password changes, and
open nothing while Meepearl has no password.
"""

import hashlib
import hmac
import json
import logging
import re
import secrets
import threading
import time
import unicodedata
from typing import Any, Dict, List, NamedTuple, Optional, Pattern, Tuple

from mariner.printer import has_control_character
from mariner.server import auth, provenance, state

logger: logging.Logger = logging.getLogger(__name__)

_KEPT_AS = "app-keys.json"
MOST_KEYS = 20
NAME_AT_MOST = 40
_NO_NAME = "Application"
# When a key last served is written so seldom: a card wears out.
_USE_KEPT_EVERY_SECS: int = 24 * 3600

# Requests that wait for an answer: how many, and how long.
MOST_REQUESTS = 5
REQUEST_SECS: float = 5 * 60.0
# How many are taken within that time, of one place and of all.
_ASKED_BY_ONE = 5
_ASKED_BY_ALL = 20
# How long a place that was told no is not heard, and how many are remembered.
REFUSED_SECS: float = 3600.0
_REFUSED_AT_MOST = 256

# Shown as nothing at all, or as a blank, though Unicode has them for letters
# or signs: the fillers of Hangul and of Khmer, the empty cell of Braille, and
# what only chooses the shape of the one before.
_BLANK: Pattern[str] = re.compile(
    "[\u034f\u115f\u1160\u17b4\u17b5\u180b-\u180f\u2800\u3164\ufe00-\ufe0f\uffa0"
    "\U000e0100-\U000e01ef]"
)
_MARKS_IN_A_ROW = 2


class TooMany(Exception):
    """No more keys, or no more requests for now."""


class WasRefused(TooMany):
    """Somebody said no to this place a short while ago."""


class Request(NamedTuple):
    # What the page names it by. The token is the application's alone.
    id: str
    name: str
    address: str
    asked_at: float
    allowed: bool = False


_lock = threading.RLock()
# What was read of the file, and which file that was.
_read: Tuple[object, List[Dict[str, Any]]] = (None, [])
_used: Dict[str, int] = {}
# When it was last tried to write that down, whatever came of it.
_tried: Dict[str, int] = {}
# By their token.
_requests: Dict[str, Request] = {}
_asked: List[Tuple[float, str]] = []
# Who was told no, and when, the oldest first.
_refused: Dict[str, float] = {}


def forget() -> None:
    """As if Meepearl had just been started. For tests."""
    global _read
    with _lock:
        _read = (None, [])
        _used.clear()
        _tried.clear()
        forget_requests()


def clean_name(given: object) -> str:
    """What an application calls itself, as it can be shown."""
    text = unicodedata.normalize("NFC", given[:500]) if isinstance(given, str) else ""
    # Neither what cannot be seen nor what turns the writing round, nor what
    # the applications put in JSON as it is when they say who they are.
    shown = "".join(
        " " if has_control_character(one) or one.isspace() else one
        for one in _BLANK.sub("", text)
        if one not in '"\\'
        and unicodedata.category(one) not in ("Cf", "Cs", "Co", "Cn")
    )
    kept, marks = "", 0
    for one in shown:
        # Heaped up, they run over the lines above and below.
        marks = marks + 1 if unicodedata.category(one).startswith("M") else 0
        if marks <= _MARKS_IN_A_ROW and (kept or not marks):
            kept += one
    return " ".join(kept.split())[:NAME_AT_MOST].strip() or _NO_NAME


def _hash_of(key: str) -> str:
    # Enough for a key made at random: there is nothing to guess it by.
    return hashlib.sha256(key.encode("utf-8", "surrogatepass")).hexdigest()


def _is_a_key(one: object) -> bool:
    return (
        isinstance(one, dict)
        and all(isinstance(one.get(name), str) for name in ("id", "name", "hash"))
        and type(one.get("given_at")) is int
        and (one.get("last_used") is None or type(one["last_used"]) is int)
    )


def _keys() -> List[Dict[str, Any]]:
    """The keys kept. OSError when they cannot be read just now. Called with
    the lock held."""
    global _read
    if state.is_makeshift():
        return []
    version = state.version(_KEPT_AS)
    if version is None:
        return []
    if version != _read[0]:
        try:
            keys = json.loads(state.read(_KEPT_AS) or b"")["keys"]
            if not isinstance(keys, list) or not all(map(_is_a_key, keys)):
                raise ValueError("not what is written here")
        except (ValueError, KeyError, TypeError):
            logger.warning("The keys of the applications cannot be read: none is good")
            state.set_aside(_KEPT_AS, _KEPT_AS + ".unreadable")
            keys = []
            # A second name for a file changes when it last changed.
            version = state.version(_KEPT_AS)
        _read = (version, keys)
    return _read[1]


def _keep(keys: List[Dict[str, Any]]) -> None:
    global _read
    with_uses = [
        {**one, "last_used": _used.get(one["id"], one["last_used"])} for one in keys
    ]
    with state.keeping():
        state.write(_KEPT_AS, json.dumps({"keys": with_uses}).encode("ascii"))
    _read = (None, [])


def _serve() -> bool:
    """Whether keys open anything: not while nobody has to sign in."""
    return not auth.out_of_reach() and auth.has_password()


def listed() -> List[Dict[str, Any]]:
    """The keys, the last given first, with nothing that opens."""
    with _lock:
        return [
            {
                "id": one["id"],
                "name": one["name"],
                "given_at": one["given_at"],
                "last_used": _used.get(one["id"], one["last_used"]),
            }
            for one in reversed(_keys())
        ]


def make(name: str) -> str:
    """A new key, which is not to be had again."""
    key = secrets.token_hex(16)
    with _lock:
        keys = _keys()
        if len(keys) >= MOST_KEYS:
            raise TooMany()
        one = {
            "id": secrets.token_hex(4),
            "name": clean_name(name),
            "hash": _hash_of(key),
            "given_at": int(time.time()),
            "last_used": None,
        }
        _keep([*keys, one])
    return key


def remove(key_id: object) -> bool:
    with _lock:
        keys = _keys()
        left = [one for one in keys if one["id"] != key_id]
        if len(left) == len(keys):
            return False
        _keep(left)
        _used.pop(str(key_id), None)
        _tried.pop(str(key_id), None)
        return True


def holder(key: str) -> Optional[Dict[str, Any]]:
    """Whose key this is; None if it is nobody's, or cannot be told."""
    if not key:
        return None
    asked = _hash_of(key)
    try:
        with _lock:
            if not _serve():
                return None
            found = None
            for one in _keys():
                if hmac.compare_digest(one["hash"], asked):
                    found = one
            if found is not None:
                _note_use(found)
            return found
    except OSError as error:
        logger.warning("The keys of the applications cannot be read (%s)", error)
        return None


def _note_use(one: Dict[str, Any]) -> None:
    now = int(time.time())
    _used[one["id"]] = now
    if abs(now - _tried.get(one["id"], one["last_used"] or 0)) >= _USE_KEPT_EVERY_SECS:
        # Not again at the next request where the drive is full.
        _tried[one["id"]] = now
        try:
            _keep(_keys())
        except OSError as error:
            # It serves all the same.
            logger.info("When a key last served was not kept: %s", error)


def good_ids() -> List[str]:
    """The keys that open something now, by their id."""
    try:
        with _lock:
            return [one["id"] for one in _keys()] if _serve() else []
    except OSError:
        return []


# -- the camera ---------------------------------------------------------------
# An application gives no key with the address of a picture: that address is one
# nobody else can tell, goes with the key, and is the same after a restart.


def camera_secret(one: Dict[str, Any]) -> str:
    return hmac.new(one["hash"].encode("ascii"), b"camera", "sha256").hexdigest()


def camera_holder(secret: str) -> Optional[str]:
    try:
        with _lock:
            for one in _keys() if _serve() else []:
                if hmac.compare_digest(
                    camera_secret(one).encode("ascii"), secret.encode("utf-8")
                ):
                    return str(one["id"])
    except OSError:
        pass
    return None


# -- asking for one -----------------------------------------------------------


def _drop_the_old() -> None:
    since = time.monotonic() - REQUEST_SECS
    for token in [t for t, one in _requests.items() if one.asked_at <= since]:
        del _requests[token]
    _asked[:] = [one for one in _asked if one[0] > since]
    since = time.monotonic() - REFUSED_SECS
    for place in [one for one, at in _refused.items() if at <= since]:
        del _refused[place]


def forget_requests() -> None:
    """Also who was refused: switching this off then on is how one that was
    refused by mistake is heard again."""
    with _lock:
        _requests.clear()
        _asked.clear()
        _refused.clear()


def ask(name: object, address: Optional[str]) -> str:
    """Note that an application asks for a key, and give it what to come back
    with. One that asks again takes the place of what it asked before."""
    # By device, and not by network: over IPv6 that would be the whole home.
    # What all may ask together holds one that changes addresses.
    place = provenance.shown(address)
    with _lock:
        _drop_the_old()
        if place in _refused:
            raise WasRefused()
        others = {
            token: one for token, one in _requests.items() if one.address != place
        }
        if (
            len(others) >= MOST_REQUESTS
            or len(_asked) >= _ASKED_BY_ALL
            or [where for _, where in _asked].count(place) >= _ASKED_BY_ONE
        ):
            raise TooMany()
        now, token = time.monotonic(), secrets.token_hex(16)
        _asked.append((now, place))
        _requests.clear()
        _requests.update(others)
        _requests[token] = Request(secrets.token_hex(4), clean_name(name), place, now)
    return token


def waiting() -> List[Request]:
    """Those nobody answered, and those let in that are yet to fetch their key."""
    with _lock:
        _drop_the_old()
        return list(_requests.values())


def answer(request_id: object, allowed: bool) -> Optional[Request]:
    """Somebody said yes or no. None if the request is gone, TooMany if no key
    could be given. A yes can be taken back until the key is fetched."""
    with _lock:
        _drop_the_old()
        for token, one in _requests.items():
            if one.id == request_id and not (one.allowed and allowed):
                if not allowed:
                    del _requests[token]
                    if not one.allowed:
                        _note_refused(one.address)
                elif len(_keys()) >= MOST_KEYS:
                    raise TooMany()
                else:
                    _requests[token] = one._replace(allowed=True)
                return one
    return None


def _note_refused(place: str) -> None:
    _refused.pop(place, None)
    while len(_refused) >= _REFUSED_AT_MOST:
        del _refused[next(iter(_refused))]
    _refused[place] = time.monotonic()
    # What it asked takes no room from the others.
    _asked[:] = [one for one in _asked if one[1] != place]


def collect(token: str) -> Tuple[bool, Optional[str]]:
    """Whether the request is still there, and the key once it is allowed. It is
    made then and given once: one that nobody comes for never is."""
    with _lock:
        _drop_the_old()
        one = _requests.get(token)
        if one is None:
            return False, None
        if not one.allowed:
            return True, None
        try:
            key = make(one.name)
        except TooMany:
            del _requests[token]
            return False, None
        del _requests[token]
        return True, key
