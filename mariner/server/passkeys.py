"""The access keys (passkeys) Meepearl knows, and where they can be made.

What a phone or a computer made for this Meepearl is kept here: its
identifier and its public key, never anything that could sign. Checking
what a browser sends is ``mariner.webauthn``; the routes are in
``mariner.server.auth``.

A browser makes an access key for a NAME that it holds a trusted
certificate for, never for an IP address: so none is made unless
Meepearl has a public name (``[internet] public_name``) and the page is
opened at it.
"""

import hashlib
import hmac
import json
import logging
import secrets
import threading
import time
import unicodedata
from typing import (
    Any,
    Callable,
    Dict,
    FrozenSet,
    List,
    Mapping,
    Optional,
    Tuple,
)

from mariner import config, webauthn
from mariner.printer import has_control_character
from mariner.server import refusals, state

logger: logging.Logger = logging.getLogger(__name__)

# Enough for the phones, computers and security keys of one household.
MAX_KEYS = 10
# How long what a browser is asked to sign stays good: the browser is given
# 120 s (said in the options it sends), and the rest is a margin.
CHALLENGE_SECS = 180
DEFAULT_NAME = "Access key"
NAME_AT_MOST = 40
_USER_BYTES = 16
# How long, in bytes, the random value kept with each key is.
_SALT_BYTES = 8
# How many keys are being made at once at most: the oldest gives way.
PENDING_AT_MOST = 4
# How long what a browser is asked to sign to sign in stays good: the time
# the server gives the browser (120 s, said in the options it sends) and
# some to spare.
SIGN_IN_SECS = 180
# How many are asked for at once, for the local network and for the
# Internet each: the oldest gives way. 32 = 8 addresses at 4 each.
SIGN_IN_AT_MOST = 32
# How many one address (or one IPv6 network) holds of them.
SIGN_IN_PER_PLACE = 4
# Where a record that could not be read goes before a new one takes its
# place, for whoever wants to know what it held.
SET_ASIDE_AS: str = webauthn.KEPT_AS + ".unreadable"
# How long it stays there: time enough to notice and bring it back by
# hand, and not for ever, for what nobody looks at any more.
SET_ASIDE_FOR_SECS: int = 30 * 24 * 3600
# Where the choice "access keys only from the Internet" is kept: a file of
# its own, there or not. Not with the settings the page changes without
# asking for the password.
ONLY_AS = "access-keys-only"
# In a name: what turns the writing round or cannot be seen (Cf), halves
# of characters (Cs), characters of private use (Co) or of no use (Cn).
_NOT_IN_A_NAME: FrozenSet[str] = frozenset({"Cf", "Cs", "Co", "Cn"})

# What is said of these, at most a line a minute for each kind.
_said = refusals.Sparingly()

# One at a time: of two keys added together, neither takes the other's
# place in the file.
_lock = threading.Lock()

# The keys being made: what each browser was asked to sign, with the name
# to keep, the user and when. Kept here and not in the session, which is a
# cookie the browser holds: what is taken out of a cookie is still in any
# copy of it.
# Timed by a clock that only goes forward. Lost at a restart, which only
# means starting again.
_pending: Dict[str, Tuple[str, str, float]] = {}

# What browsers were asked to sign to sign in: the place it was asked from,
# whether that was the Internet, and when. Held here for the same reason as
# above, and tied to neither a cookie nor an address: a phone moves from the
# Wi-Fi to mobile data between asking and answering.
_signing_in: Dict[str, Tuple[str, bool, float]] = {}


class Refused(Exception):
    """A key that cannot be kept or removed; *code* and *status* say why."""

    def __init__(self, code: str, description: str, status: int) -> None:
        super().__init__(description)
        self.code = code
        self.description = description
        self.status = status


# -- where ---------------------------------------------------------------


def possible() -> bool:
    """Whether access keys can be made at all: Meepearl has a public name."""
    return config.get_public_name() is not None


def rp_id() -> Optional[str]:
    """The name keys are made for."""
    return config.get_public_name()


def origins() -> List[str]:
    """The addresses the page may be at when a key is made.

    The public port is the one the router listens on, the other the one
    Meepearl serves on: the page is opened at either. 443 is the browser's
    own and is not written.
    """
    name = rp_id()
    if name is None:
        return []
    found: List[str] = []
    for port in (config.get_public_port(), config.get_https_port()):
        origin = f"https://{name}" + ("" if port == 443 else f":{port}")
        if origin not in found:
            found.append(origin)
    return found


def _name_of(host: str) -> str:
    """The name in a ``Host`` header: no port, lower case, no final dot."""
    if host.startswith("["):
        # An IPv6 address, which holds colons of its own.
        return host[1:].split("]", 1)[0].lower()
    return host.split(":", 1)[0].lower().rstrip(".")


def usable_here(host: Optional[str]) -> bool:
    """Whether the page is opened at the public name.

    By the name alone. The port that comes with it is what the router or
    the relay in front of Meepearl passes on, which need not be the one the
    browser used: held to ``origins()`` here, keys would no longer be
    offered behind some of them. This decides only what is offered: what a
    browser signs is held to ``origins()`` when a key is made or used.
    """
    name = rp_id()
    return name is not None and isinstance(host, str) and _name_of(host) == name


def creation_options(challenge: str, user: str, name: str) -> Dict[str, Any]:
    """What the page gives ``navigator.credentials.create``.

    Keys already kept are named, so that a device that holds one is not
    made to hold a second. The user is shown to be checked (a finger, a
    face, the code of the device): a key that a stranger holding the phone
    could use is no better than the password. The device must also keep it
    so that it can be found again: signing in never lists the keys kept, so
    a key that cannot be found by the browser could be made and never used.
    """
    return {
        "challenge": challenge,
        "rp": {"id": rp_id(), "name": name},
        "user": {"id": user, "name": "meepearl", "displayName": name},
        "pubKeyCredParams": [
            {"type": "public-key", "alg": algorithm}
            for algorithm in webauthn.ALGORITHMS
        ],
        "excludeCredentials": [
            {"type": "public-key", "id": one["id"]} for one in listed()
        ],
        "authenticatorSelection": {
            "residentKey": "required",
            "userVerification": "required",
        },
        "attestation": "none",
        "timeout": 120000,
    }


# -- what is kept ----------------------------------------------------------


def _is_a_key(one: object) -> bool:
    if not isinstance(one, dict):
        return False
    numbers = ("alg", "count", "created")
    return (
        all(isinstance(one.get(name), str) for name in ("id", "key", "name"))
        and all(
            isinstance(one.get(name), int) and not isinstance(one.get(name), bool)
            for name in numbers
        )
        and one["alg"] in webauthn.ALGORITHMS
        and (
            "salt" not in one
            or (isinstance(one["salt"], str) and 0 < len(one["salt"]) <= 64)
        )
        and (
            one.get("last_used") is None
            or (
                isinstance(one["last_used"], int)
                and not isinstance(one["last_used"], bool)
            )
        )
    )


def _read() -> Optional[Dict[str, Any]]:
    """What is kept, or None when nothing is kept or what is there is not a
    record of keys (cut short, written by hand, open to other accounts).

    OSError when the file cannot be read just now: that says nothing of
    what is in it. Called with the lock held, or for looking only.
    """
    kept = state.read(webauthn.KEPT_AS)
    if kept is None:
        # Not there, or open to other accounts, which ``state`` says.
        return None
    try:
        record = json.loads(kept)
    except (ValueError, RecursionError):
        record = None
    if (
        not isinstance(record, dict)
        or not isinstance(record.get("user"), str)
        or not isinstance(record.get("keys"), list)
        or not all(_is_a_key(one) for one in record["keys"])
    ):
        _say_it_cannot_be_used()
        return None
    return record


def _say_it_cannot_be_used() -> None:
    unwritten = _said.unwritten("record")
    if unwritten is None:
        return
    logger.warning(
        "The access keys kept are there and are not a record that can be "
        "used; none is held (%d more like it not written here since the "
        "last)",
        unwritten,
    )


def _keys() -> List[Dict[str, Any]]:
    with _lock:
        record = _read()
    return [] if record is None else list(record["keys"])


def count() -> int:
    return len(_keys())


def is_full() -> bool:
    return count() >= MAX_KEYS


def _forget_what_was_set_aside_long_ago() -> None:
    """Do away with the record set aside, thirty days after it was.

    Done when the keys are listed: no clock of its own. A clock that is
    behind when this is done, as a Pi's is before it is told the time,
    does away with nothing; one that was behind when the record was set
    aside may do away with it sooner. Failing here stops nothing.
    """
    try:
        # With the lock: not what ``add`` sets aside at this very moment.
        with _lock:
            since = state.since(SET_ASIDE_AS)
            if since is None or time.time() - since < SET_ASIDE_FOR_SECS:
                return
            state.remove(SET_ASIDE_AS)
    except (OSError, ValueError):
        return
    logger.info(
        "The access keys set aside as %s more than thirty days ago are "
        "done away with",
        SET_ASIDE_AS,
    )


def _as_seen(keys: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return [
        {name: one[name] for name in ("id", "name", "created", "last_used")}
        for one in keys
    ]


def listed() -> List[Dict[str, Any]]:
    """The keys, as the page may see them: nothing that checks a signature."""
    _forget_what_was_set_aside_long_ago()
    return _as_seen(_keys())


def decode(text: str) -> bytes:
    """What a browser sent as base64url text; ValueError if it is not."""
    # The reader of what browsers send is the one that knows its forms.
    return webauthn._from_b64(text)


def user_id() -> str:
    """The user the keys are made for: the one kept, else a new one, kept
    at once where nothing is, so that two devices started before any key
    is kept are told the same. OSError if it cannot be kept.

    Where what is kept cannot be read, a new one is given and nothing is
    written: ``add`` sets the old record aside first. The same where it
    is open to other accounts, which reads as nothing.
    """
    with _lock:
        record = _read()
        if record is not None:
            return str(record["user"])
        user = webauthn._b64(secrets.token_bytes(_USER_BYTES))
        if not state.exists(webauthn.KEPT_AS):
            _keep(user, [])
        return user


def begin(
    name: str, replaces: Optional[str] = None, now: Optional[float] = None
) -> Tuple[str, str]:
    """Start making a key: the challenge to sign, and the user it is for.

    *replaces* is the challenge this session was given before, if any:
    it serves no more. OSError if the user cannot be kept.
    """
    user = user_id()
    moment = time.monotonic() if now is None else now
    challenge = webauthn.new_challenge()
    with _lock:
        if replaces is not None:
            _pending.pop(replaces, None)
        for old in [
            one
            for one, (_, _, at) in _pending.items()
            if not 0 <= moment - at <= CHALLENGE_SECS
        ]:
            del _pending[old]
        while len(_pending) >= PENDING_AT_MOST:
            # The oldest: dictionaries keep the order things were put in.
            del _pending[next(iter(_pending))]
        _pending[challenge] = (name, user, moment)
    return challenge, user


def take(challenge: object, now: Optional[float] = None) -> Optional[Tuple[str, str]]:
    """The name and the user of the key being made for *challenge*, once:
    None when none is, when it was taken already, or when it is too old."""
    if not isinstance(challenge, str):
        return None
    moment = time.monotonic() if now is None else now
    with _lock:
        started = _pending.pop(challenge, None)
    if started is None:
        return None
    name, user, at = started
    return (name, user) if 0 <= moment - at <= CHALLENGE_SECS else None


def challenge_to_sign_in(
    place: str, internet: bool, now: Optional[float] = None
) -> str:
    """What a browser is asked to sign to sign in, from *place*.

    Those asked for are few. When there are too many, the oldest gives way
    and nobody is turned away: else a few requests would shut signing in
    to everyone. An address pushes out only its own, and the Internet
    never pushes out the local network.
    """
    moment = time.monotonic() if now is None else now
    challenge = webauthn.new_challenge()
    with _lock:
        for old in [
            one
            for one, (_, _, at) in _signing_in.items()
            if not 0 <= moment - at <= SIGN_IN_SECS
        ]:
            del _signing_in[old]
        while True:
            theirs = [
                one for one, (where, _, _) in _signing_in.items() if where == place
            ]
            if len(theirs) < SIGN_IN_PER_PLACE:
                break
            # The oldest: dictionaries keep the order things were put in.
            del _signing_in[theirs[0]]
        while True:
            pool = [
                one for one, (_, apart, _) in _signing_in.items() if apart == internet
            ]
            if len(pool) < SIGN_IN_AT_MOST:
                break
            del _signing_in[pool[0]]
            unwritten = _said.unwritten(("sign-ins", internet))
            if unwritten is not None:
                logger.warning(
                    "%d sign-ins with an access key are waiting for %s: the "
                    "oldest was dropped (%d more like it not written here "
                    "since the last)",
                    SIGN_IN_AT_MOST,
                    "the Internet" if internet else "the local network",
                    unwritten,
                )
        _signing_in[challenge] = (place, internet, moment)
    return challenge


def take_sign_in(challenge: object, now: Optional[float] = None) -> bool:
    """Whether *challenge* was asked for to sign in and is still good: once.

    It is used up even when it is too old, as it is when it is not.
    """
    if not isinstance(challenge, str):
        return False
    moment = time.monotonic() if now is None else now
    with _lock:
        asked = _signing_in.pop(challenge, None)
    return asked is not None and 0 <= moment - asked[2] <= SIGN_IN_SECS


def forget_pending() -> None:
    """Forget the keys being made and the sign-ins asked for (between
    tests)."""
    with _lock:
        _pending.clear()
        _signing_in.clear()


def clean_name(given: str) -> str:
    """The name to keep for what the reader typed, or Refused."""
    name = unicodedata.normalize("NFC", given.strip())
    if not name:
        return DEFAULT_NAME
    if (
        len(name) > NAME_AT_MOST
        or has_control_character(name)
        or any(unicodedata.category(one) in _NOT_IN_A_NAME for one in name)
    ):
        raise Refused(
            "passkey_name_invalid",
            f"Give a name of at most {NAME_AT_MOST} characters, on one line, "
            "with no invisible character and none that this Meepearl does not know.",
            400,
        )
    return name


def _keep(
    user: str, keys: List[Dict[str, Any]], record: Optional[Mapping[str, Any]] = None
) -> None:
    """Write the keys. What else the *record* held stays as it was: a
    newer Meepearl may keep more in it than this one knows of."""
    with state.keeping():
        state.write(
            webauthn.KEPT_AS,
            json.dumps({**(record or {}), "user": user, "keys": keys}).encode("ascii"),
        )


def _set_aside_what_cannot_be_read() -> None:
    """Before a new record takes the place of one that could not be used,
    for what is in it or for whom it is open to: the keys it held are not
    done away with without a word. Called with the lock held."""
    if not state.exists(webauthn.KEPT_AS):
        return
    try:
        with state.keeping():
            state.set_aside(webauthn.KEPT_AS, SET_ASIDE_AS)
    except OSError:
        logger.warning(
            "The access keys kept could not be used, and could not be set "
            "aside as %s either; nothing changed",
            SET_ASIDE_AS,
        )
        raise
    logger.warning(
        "The access keys kept could not be used; what was there is set "
        "aside as %s and a new record is started",
        SET_ASIDE_AS,
    )


def add(
    found: Dict[str, Any],
    name: str,
    user: str,
    now: Optional[float] = None,
    started: bool = False,
) -> List[Dict[str, Any]]:
    """Keep a key ``webauthn.registered`` gave, and return the keys as
    ``listed`` gives them, as they were just kept; OSError if it cannot be.

    *started* says the key was started by ``begin``, which leaves a record
    in place: with none there now, the keys were removed since, and the key
    is not kept.
    """
    with _lock:
        record = _read()
        if record is None and started and not state.exists(webauthn.KEPT_AS):
            raise Refused(
                "passkey_not_started",
                "The access keys were removed or replaced since this one was started. "
                "Start again.",
                409,
            )
        if record is None:
            _set_aside_what_cannot_be_read()
        kept = [] if record is None else list(record["keys"])
        if record is not None and record["user"] != user:
            # Made for a user that is not the one kept: started over a
            # record that could not be read, which another key has
            # replaced since. A browser would not find it again.
            raise Refused(
                "passkey_not_started",
                "The access keys were removed or replaced since this one was started. "
                "Start again.",
                409,
            )
        if len(kept) >= MAX_KEYS:
            raise Refused(
                "passkeys_full",
                f"{MAX_KEYS} access keys are registered, which is the most. Remove "
                "one first.",
                409,
            )
        if any(one["id"] == found["id"] for one in kept):
            raise Refused(
                "passkey_already_there",
                "This access key is already registered.",
                409,
            )
        kept.append(
            {
                "id": found["id"],
                "key": found["key"],
                "alg": found["alg"],
                "count": found["count"],
                "name": name,
                "created": int(time.time() if now is None else now),
                "last_used": None,
                "salt": secrets.token_hex(_SALT_BYTES),
            }
        )
        # The user the keys were made for stays: a browser tells them
        # apart by it.
        _keep(user if record is None else record["user"], kept, record)
        return _as_seen(kept)


def remove(identifier: str) -> List[Dict[str, Any]]:
    """Forget a key, and return the keys left as ``listed`` gives them, as
    they were just kept; Refused if none has this identifier."""
    with _lock:
        record = _read()
        kept = [] if record is None else list(record["keys"])
        left = [one for one in kept if one["id"] != identifier]
        if record is None or len(left) == len(kept):
            raise Refused("passkey_not_found", "No access key has this name.", 404)
        if not left and only_from_internet():
            raise Refused(
                "passkeys_only_last_key",
                "This is the last access key, and only access keys can sign in from "
                "the Internet. Turn that off first, or add another key.",
                409,
            )
        _keep(record["user"], left, record)
        return _as_seen(left)


# -- only from the Internet ----------------------------------------------------


def only_from_internet_if_told() -> Optional[bool]:
    """Whether from the Internet only an access key signs in: True when it
    does, False when it does not, None when that cannot be told just now."""
    try:
        return state.exists(ONLY_AS)
    except OSError as error:
        logger.warning(
            "Whether only access keys sign in from the Internet cannot be "
            "told just now (%s)",
            error,
        )
        return None


def only_from_internet() -> bool:
    """Whether from the Internet only an access key signs in.

    Whether the file is there, whatever the keys are: where they cannot be
    read, nobody signs in from the Internet, and the password still works
    at home. Where it cannot be told, it is taken as on, as it is where it
    was set.
    """
    return only_from_internet_if_told() is not False


def set_only(on: bool) -> None:
    """Choose whether from the Internet only an access key signs in; OSError
    if it cannot be kept. Refused when turned on with no key to sign in with."""
    with _lock:
        if not on:
            state.remove(ONLY_AS)
            return
        record = _read()
        if record is None or not record["keys"]:
            raise Refused(
                "passkeys_none",
                "Add an access key first: with none, nobody could sign in from "
                "the Internet.",
                409,
            )
        state.write(ONLY_AS, b"on\n")


# -- signing in ------------------------------------------------------------


def mark_of(identifier: str) -> str:
    """A short stand-in for a key, for a session to carry: it tells which
    key signed in without giving the identifier away."""
    return hashlib.sha256(b"mariner access key " + identifier.encode()).hexdigest()[:16]


def _mark_of_key(one: Mapping[str, Any]) -> str:
    """The mark of a key kept. One kept with a random value of its own is
    marked by that too, so that the same key added again is marked anew;
    one kept without it keeps the mark it had."""
    salt = one.get("salt")
    if not isinstance(salt, str):
        return mark_of(one["id"])
    return mark_of(one["id"] + "\0" + salt)


def holds(mark: object, strict: bool = False) -> bool:
    """Whether a key kept now has this *mark*: a key removed since ends what
    it signed in. With *strict*, a record that cannot be read just now
    raises its OSError instead of answering False."""
    if not isinstance(mark, str):
        return False
    try:
        with _lock:
            record = _read()
    except OSError as error:
        if strict:
            raise
        logger.warning("The access keys kept cannot be read just now (%s)", error)
        return False
    return record is not None and any(
        _mark_of_key(one) == mark for one in record["keys"]
    )


def signed_with(
    identifier: str,
    user_handle: Optional[bytes],
    check: Callable[[Mapping[str, Any]], int],
    now: Optional[float] = None,
) -> str:
    """The mark of the key that signed in, or Refused.

    *check* is given the key kept and says what its count is now, or
    raises ``webauthn.Refused``, which goes on as it is, but for a key that
    counts backwards: that one is told apart, for it may have been copied.
    It is not turned off for it: whoever has the copy cannot sign in
    without the device, and the owner decides. The count and the time are
    kept when it signed; where they cannot be, it signs in all the same,
    for what stops a replay is the challenge that serves once.
    """
    with _lock:
        record = _read()
        try:
            wanted = webauthn._b64(decode(identifier))
        except ValueError:
            wanted = None
        found = None
        if record is not None:
            found = next((one for one in record["keys"] if one["id"] == wanted), None)
        if record is None or found is None:
            raise Refused("passkey_unknown", "No access key has this name.", 401)
        if user_handle:
            try:
                same = hmac.compare_digest(user_handle, decode(record["user"]))
            except ValueError:
                same = False
            if not same:
                raise Refused(
                    "passkey_wrong_user",
                    "This access key is not for this Meepearl.",
                    401,
                )
        try:
            new = check(found)
        except webauthn.Refused as refused:
            if refused.code != "key_copied":
                raise
            raise Refused(
                "passkey_copied",
                "The counter of this access key went backwards: there may be a copy "
                "of it.",
                401,
            )
        kept = [
            (
                {
                    **one,
                    "count": max(one["count"], new),
                    "last_used": int(time.time() if now is None else now),
                }
                if one is found
                else one
            )
            for one in record["keys"]
        ]
        try:
            _keep(record["user"], kept, record)
        except OSError as error:
            logger.warning(
                "The count of the access key that signed in could not be "
                "kept (%s); it signs in all the same",
                error,
            )
    return _mark_of_key(found)
