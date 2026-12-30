"""The password that opens Meepearl's page, and who is signed in.

One password, for whoever is to drive the printer. It is kept as a hash
that does not give it away, in the folder Meepearl keeps for itself
(``mariner.server.state``): it cannot be read back, only replaced.

The interfaces slicers speak (UVtools, SDCP) know nothing of passwords
and are not behind this one; each has a switch.
"""

import errno
import functools
import hashlib
import hmac
import ipaddress
import json
import logging
import math
import os
import stat
import secrets
import threading
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Tuple

from flask import (
    Blueprint,
    Response,
    current_app,
    jsonify,
    make_response,
    request,
    session,
)
from flask_wtf.csrf import generate_csrf

from mariner import config, passwords, totp, webauthn
from mariner.passwords import PasswordNotAllowed  # noqa: F401
from mariner.server import (
    journal,
    passkeys,
    provenance,
    public_name,
    refusals,
    sessions,
    state,
)

logger: logging.Logger = logging.getLogger(__name__)


class PasswordAlreadySet(Exception):
    pass


def _record() -> Optional[Dict[str, Any]]:
    """What is kept of the password; None if nothing usable is."""
    kept = state.read(passwords.KEPT_AS)
    if kept is None:
        return None
    try:
        record = json.loads(kept)
    except ValueError:
        return None
    return record if isinstance(record, dict) else None


def has_password() -> bool:
    """Whether one was set, readable or not.

    A record that cannot be read still counts: whoever comes first must
    not be offered to choose a new one because a file was damaged.
    """
    return state.exists(passwords.KEPT_AS)


def generation() -> Optional[str]:
    """What tells the password in place from those before it.

    Sessions hold it, and end when it changes.
    """
    record = _record()
    value = record.get("generation") if record else None
    return value if isinstance(value, str) and value else None


def out_of_reach() -> bool:
    """Whether the password cannot be told: the page then stays shut.

    The folder cannot be used, or a password is kept that cannot be
    read (put back from a copy under another account, or damaged): the
    right one would be called wrong for ever.
    """
    if state.is_makeshift():
        return True
    try:
        return has_password() and generation() is None
    except OSError as error:
        # Cannot be looked at just now: neither "none is set" nor "one
        # is", so nothing is let in and nobody is offered to choose one.
        logger.warning("The password kept cannot be looked at just now: %s", error)
        return True


# One at a time: of several set at once, one is kept, and each is told
# whether it was its own.
_password_lock = threading.Lock()


def set_password(password: str, only_if_none: bool = False) -> str:
    """Keep *password*, and return what tells it from every other.

    With *only_if_none*, PasswordAlreadySet when there is one already:
    looked at and written in one go, so that of several chosen at once
    only one is.
    """
    record = passwords.record_for(password)
    with _password_lock:
        if only_if_none and has_password():
            raise PasswordAlreadySet()
        with state.keeping():
            state.write(passwords.KEPT_AS, json.dumps(record).encode("ascii"))
    return str(record["generation"])


def clear_password() -> None:
    """Leave no password: the next visit is asked to choose one."""
    state.remove(passwords.KEPT_AS)


def check_password(candidate: str) -> bool:
    return _record_of(candidate) is not None


def _record_of(candidate: str) -> Optional[Dict[str, Any]]:
    """What is kept of the password, if *candidate* is that one."""
    record = _record()
    try:
        return record if passwords.matches(record, candidate) else None
    except UnicodeError:
        # Half of a pair of characters: nothing that was ever chosen.
        return None


def _raise_the_cost(record: Dict[str, Any], password: str) -> None:
    """Keep the hash of an earlier version at the cost of this one: only
    when the password is typed can it be made again."""
    raised = passwords.raised(record, password)
    if raised is None:
        return
    try:
        with _password_lock:
            # Unless it was changed or cleared meanwhile.
            if _record() == record:
                with state.keeping():
                    state.write(passwords.KEPT_AS, json.dumps(raised).encode("ascii"))
    except OSError as error:
        # It still opens as it is; the next time will do.
        logger.warning("Could not keep the password at today's cost: %s", error)


# -- a password that is lost ------------------------------------------------

# Where the card's first drive is found once the computer is running: the
# one any computer can read and write when the card is put in it.
_BOOT_DIRECTORIES = ["/boot/firmware", "/boot"]
_ASKS_TO_CLEAR = ("reset-password", "reset-password.txt")
_SEEN_AS = "reset-seen"


def _remove_the_request(asked: str) -> None:
    os.unlink(asked)


def clear_if_asked_on_the_boot_drive() -> bool:
    """Clear the password if a file on the boot drive asks for it.

    A password that is lost cannot be read back, only cleared, and only
    by someone who has the computer in hand: a file named
    ``reset-password`` on the card's first drive. It is removed once
    obeyed. Where the service may not write there, what the file looked
    like is remembered instead, so that it is obeyed once.
    """
    for directory in _BOOT_DIRECTORIES:
        try:
            names = os.listdir(directory)
        except OSError:
            continue
        for name in names:
            if name.lower() not in _ASKS_TO_CLEAR:
                continue
            asked = os.path.join(directory, name)
            try:
                found = os.lstat(asked)
            except OSError:
                continue
            if not stat.S_ISREG(found.st_mode):
                continue
            looks = f"{asked}:{found.st_mtime_ns}:{found.st_size}".encode()
            try:
                seen = state.read(_SEEN_AS)
            except OSError as error:
                # What was obeyed already cannot be told just now: nothing
                # is cleared on a guess.
                logger.warning("Could not look at what was obeyed: %s", error)
                continue
            if seen == looks:
                continue
            clear_password()
            try:
                _remove_the_request(asked)
                state.remove(_SEEN_AS)
                logger.warning(
                    "The password was cleared, as %r asked; the file was removed",
                    asked,
                )
            except OSError:
                try:
                    state.write(_SEEN_AS, looks)
                except OSError as error:
                    # It will be obeyed again at the next start; that
                    # must not keep Meepearl from starting now.
                    logger.warning("Could not note %r as obeyed: %s", asked, error)
                logger.warning(
                    "The password was cleared, as %r asked. The file could "
                    "not be removed: it is passed over from now on, until "
                    "it is written again",
                    asked,
                )
            return True
    return False


# -- attempts --------------------------------------------------------------

# Counted by address: counted for all comers together, anyone on the
# network would keep the owner out for as long as they liked, one wrong
# password every half minute. Only a few addresses have a count of their
# own, the rest share one: else trying passwords would only take changing
# address. Changing the password has a count of its own: wrong ones sent
# to sign in do not keep the owner from changing it.
_FREE_ATTEMPTS = 3
_LONGEST_WAIT_SECS = 30
_MOST_ADDRESSES = 8
# An address that sent nothing wrong for this long leaves its place.
_FORGOTTEN_AFTER_SECS = 600
_SHARED = "others"
_OWN = "from "
_OUTSIDE = "internet: "
_attempts_lock = threading.Lock()
# For each count: wrong ones so far, and when the last was looked at.
_attempts: Dict[str, Tuple[int, float]] = {}


def _place_of(address: Optional[str]) -> Optional[str]:
    """What stands for the computer at *address*, if it is one."""
    try:
        parsed = ipaddress.ip_address(address or "")
    except ValueError:
        return None
    if isinstance(parsed, ipaddress.IPv6Address):
        if parsed.ipv4_mapped is not None:
            return str(parsed.ipv4_mapped)
        # A computer gives itself as many of these as it likes, all in
        # the one network it is on.
        whole = ipaddress.ip_network((int(parsed), 64), strict=False)
        return str(whole.network_address)
    return str(parsed)


def count_of(address: Optional[str], now: Optional[float] = None) -> str:
    """The count the passwords sent from *address* go to."""
    place = _place_of(address)
    # The Internet apart from the local network: wrong passwords sent from
    # all over must not make a computer of the house wait its turn.
    apart = "" if provenance.is_local(address) else _OUTSIDE
    if place is None:
        return apart + _SHARED
    own = apart + _OWN + place
    moment = time.monotonic() if now is None else now
    with _attempts_lock:
        for name, (_, last) in list(_attempts.items()):
            if _OWN in name and last + _FORGOTTEN_AFTER_SECS < moment:
                del _attempts[name]
        if own in _attempts:
            return own
        taken = sum(1 for name in _attempts if name.startswith(apart + _OWN))
        return own if taken < _MOST_ADDRESSES else apart + _SHARED


def forget_attempts() -> None:
    global _closed_said_at, _unavailable_said
    with _attempts_lock:
        _attempts.clear()
        _internet_attempts.clear()
    _closed_said_at = 0.0
    _unavailable_said = refusals.Sparingly(_UNAVAILABLE_SAID_EVERY)
    journal.forget()
    forget_code_seen()


# From the Internet, addresses are had by the thousand: a count for each
# holds nobody. So the wrong passwords sent from all of it are counted
# together, and past this many within the hour signing in from the
# Internet is closed until they grow old. The local network is left as it
# is: the owner signs in at home whatever goes on outside.
INTERNET_FAILURES_AN_HOUR = 20
_HOUR_SECS = 3600
# When each was looked at.
_internet_attempts: List[float] = []


def _internet_closed_for(moment: float) -> int:
    """How long the Internet is closed, counting nothing. Called with the
    lock held."""
    recent = [sent for sent in _internet_attempts if sent + _HOUR_SECS > moment]
    if len(recent) >= INTERNET_FAILURES_AN_HOUR:
        return max(1, math.ceil(min(recent) + _HOUR_SECS - moment))
    return 0


def internet_closed_for(now: Optional[float] = None) -> int:
    """Seconds until a password from the Internet would be looked at; 0 if
    it would be now. Only looks: nothing is counted, unlike the claim, for
    those who must know before they spend an attempt."""
    moment = time.monotonic() if now is None else now
    with _attempts_lock:
        return _internet_closed_for(moment)


def claim_internet_attempt(now: Optional[float] = None) -> int:
    """Seconds until a password from the Internet is looked at; 0 for now.

    As above: one that is let through is counted as wrong at once, until
    ``note_internet_success`` says otherwise; one turned away is not.
    """
    moment = time.monotonic() if now is None else now
    with _attempts_lock:
        _internet_attempts[:] = [
            sent for sent in _internet_attempts if sent + _HOUR_SECS > moment
        ]
        wait = _internet_closed_for(moment)
        if wait:
            return wait
        _internet_attempts.append(moment)
        return 0


def note_internet_success(claimed_at: float) -> None:
    """Take back the attempt claimed at *claimed_at*: it was not a wrong one."""
    with _attempts_lock:
        if claimed_at in _internet_attempts:
            _internet_attempts.remove(claimed_at)


def _wait_for(count: str, moment: float) -> int:
    """How long to wait on *count*, counting nothing. Called with the lock
    held."""
    failures, last = _attempts.get(count, (0, 0.0))
    if failures >= _FREE_ATTEMPTS:
        wait = min(_LONGEST_WAIT_SECS, 2 ** (failures - _FREE_ATTEMPTS))
        return max(0, math.ceil(last + wait - moment))
    return 0


def wait_for(count: str, now: Optional[float] = None) -> int:
    """Seconds to wait before a password would be looked at; 0 if it would
    be now. Only looks: nothing is counted, as ``claim_attempt`` does."""
    moment = time.monotonic() if now is None else now
    with _attempts_lock:
        return _wait_for(count, moment)


def claim_attempt(count: str, now: Optional[float] = None) -> int:
    """Seconds to wait before a password is looked at; 0 to look at it now.

    Nothing for a few, then twice as long after each wrong one, up to
    half a minute. An attempt that is let through is counted as wrong at
    once, until ``note_success`` says otherwise: of several sent together,
    one is looked at. One that is turned away is not counted.
    """
    moment = time.monotonic() if now is None else now
    with _attempts_lock:
        left = _wait_for(count, moment)
        if left > 0:
            return left
        failures, _ = _attempts.get(count, (0, 0.0))
        _attempts[count] = (failures + 1, moment)
        return 0


def note_success(count: str) -> None:
    with _attempts_lock:
        _attempts.pop(count, None)


# -- who is signed in ------------------------------------------------------

_SIGNED_IN_AS = "auth"


# Each session that signs in has a number of its own. Signing out keeps
# it, so that the cookie of that session is of no use from then on:
# copied beforehand, or put back by an answer that was on its way.
_SESSION_AS = "id"
_SIGNED_OUT_AS = "signed-out.json"
# More than anyone signs out of in the month a session lasts.
_MOST_SIGNED_OUT = 200
_signed_out_lock = threading.Lock()
_signed_out: Optional[Dict[str, float]] = None
# Set where the list on the disk is left as it is: what is signed out of is
# then held in memory only.
_signed_out_in_memory_only = False


def signed_out_list_is_usable() -> bool:
    """Whether what was signed out of can be read, or there is none.

    When it is there and damaged, the sessions signed out of would all
    work again: whoever starts Meepearl then ends every session. A list
    that cannot be read just now is another matter, and is not told as
    damaged: it is looked at once more, and if it still cannot be read the
    OSError is raised.
    """
    for last in (False, True):
        try:
            if not state.exists(_SIGNED_OUT_AS):
                return True
            kept = json.loads(state.read(_SIGNED_OUT_AS) or b"")
        except ValueError:
            return False
        except OSError as error:
            logger.warning("What was signed out of cannot be read just now: %s", error)
            if last:
                raise
        else:
            return isinstance(kept, dict)
    return False  # pragma: no cover


def start_signed_out_list_again() -> None:
    """Leave an empty list, once every session has been ended."""
    global _signed_out
    with _signed_out_lock:
        _signed_out = {}
        try:
            state.write(_SIGNED_OUT_AS, b"{}")
        except OSError as error:
            logger.warning("Could not keep what was signed out of: %s", error)


def hold_signed_out_in_memory() -> None:
    """Start with an empty list that is not written to the disk."""
    global _signed_out, _signed_out_in_memory_only
    with _signed_out_lock:
        _signed_out = {}
        _signed_out_in_memory_only = True


def forget_signed_out() -> None:
    """Read again what was kept. For tests."""
    global _signed_out, _signed_out_in_memory_only
    with _signed_out_lock:
        _signed_out = None
        _signed_out_in_memory_only = False


def _signed_out_sessions() -> Dict[str, float]:
    """The sessions signed out of, each with when it would have ended."""
    global _signed_out
    if _signed_out is None:
        found: Dict[str, float] = {}
        try:
            kept = json.loads(state.read(_SIGNED_OUT_AS) or b"{}")
            if isinstance(kept, dict):
                found = {
                    str(number): float(until)
                    for number, until in kept.items()
                    if isinstance(until, (int, float))
                }
        except ValueError:
            pass
        _signed_out = found
    return _signed_out


# What ``_note_signed_out`` tells: noted and kept, not noted because what
# was signed out of cannot be read just now, or noted in memory only.
_NOTED = "noted"
_NOT_READ = "not read"
_IN_MEMORY_ONLY = "in memory only"


def _note_signed_out(number: str) -> str:
    """Note that the session of that number was signed out of; says which
    of ``_NOTED``, ``_NOT_READ`` (nothing is noted) or ``_IN_MEMORY_ONLY``
    (until Meepearl restarts) it came to."""
    now = time.time()
    with _signed_out_lock:
        try:
            sessions_out = _signed_out_sessions()
        except OSError as error:
            # What was signed out of cannot be read just now: writing it
            # as it is known would lose the rest.
            logger.warning("Could not look at what was signed out of: %s", error)
            return _NOT_READ
        # Twice as long as a session lasts: the clock of a small board
        # can be behind when this is noted.
        sessions_out[number] = now + 2 * _SESSION_DAYS * 86400
        # Those that would have ended by now need no keeping, nor the
        # oldest beyond what anyone signs out of.
        lasting = sorted(
            ((until, one) for one, until in sessions_out.items() if until > now),
            reverse=True,
        )[:_MOST_SIGNED_OUT]
        sessions_out.clear()
        sessions_out.update({one: until for until, one in lasting})
        if _signed_out_in_memory_only:
            return _IN_MEMORY_ONLY
        try:
            state.write(_SIGNED_OUT_AS, json.dumps(sessions_out).encode("ascii"))
        except OSError as error:
            # Kept in memory all the same, until Meepearl restarts.
            logger.warning("Could not keep what was signed out of: %s", error)
            return _IN_MEMORY_ONLY
    return _NOTED


_SESSION_DAYS = 30


def signed_in_with(held: Mapping[str, Any], strict: bool = False) -> bool:
    """Whether a session holding *held* is signed in under the password
    in place, and was not signed out of.

    With *strict*, a file that cannot be read just now raises its
    OSError instead of answering False.
    """
    try:
        current = generation()
    except OSError as error:
        if strict:
            raise
        # Not told just now: not signed in, for this request.
        logger.warning("Could not look at the password kept: %s", error)
        return False
    if current is None or held.get(_SIGNED_IN_AS) != current:
        return False
    number = held.get(_SESSION_AS)
    if not isinstance(number, str):
        return False
    with _signed_out_lock:
        try:
            return number not in _signed_out_sessions()
        except OSError as error:
            if strict:
                raise
            # Not told just now: not signed in, for this request.
            logger.warning("Could not look at what was signed out of: %s", error)
            return False


# The session's cookie is not enough. Cookies go by the name of the host
# and not by its port: the browser sends Meepearl's to the page of any
# other program on the same computer, which could send it back as its
# own. So signing in also gives the page a key, which it keeps where only
# pages of this very address can read, and sends with each request; the
# session holds its hash.
KEY_HEADER: str = sessions.KEY_HEADER
_KEY_AS = "key"
# Asked for by the browser itself, for a picture in the page: it sends no
# key. Looking only.
_WITHOUT_KEY = (("GET", "/api/file_preview"),)


def _hash_of(key: str) -> str:
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def _came_in_with_the_code(held: Mapping[str, Any], strict: bool = False) -> bool:
    """Whether a session is one the Internet is answered: it signed in
    with the one-time code that is in force. Done away with or replaced,
    a code ends what it opened from outside: the browser of a phone that
    was lost does not come back with the next one."""
    try:
        which = _code_mark(_code_record())
    except OSError as error:
        if strict:
            raise
        logger.warning("The record of the code cannot be read just now (%s)", error)
        return False
    return which is not None and held.get(_WITH_CODE_AS) == which


def _came_in_with_a_key(held: Mapping[str, Any], strict: bool = False) -> bool:
    """Whether a session is one the Internet is answered because it signed
    in with an access key that is still kept: a key put out ends what it
    opened from outside, as a code done away with does."""
    mark = held.get(_WITH_KEY_AS)
    return isinstance(mark, str) and passkeys.holds(mark, strict)


def _answered_from_internet(held: Mapping[str, Any], strict: bool = False) -> bool:
    """Whether a session is one the Internet is answered: it came in with
    a key, or with the code (unless only keys are taken from there)."""
    if _came_in_with_a_key(held):
        return True
    return not passkeys.only_from_internet() and _came_in_with_the_code(held, strict)


def let_in(
    held: Mapping[str, Any],
    key: str,
    from_internet: bool = False,
    strict: bool = False,
) -> bool:
    """Whether a session holding *held*, sent with *key*, is signed in.

    *from_internet*: only one that signed in with an access key or the
    one-time code. A phone signed in at home with the password alone is
    asked again once it has left the house, and so is whoever copied its
    cookie.

    *strict*: a file that cannot be read just now raises its OSError
    instead of answering False.
    """
    if not signed_in_with(held, strict):
        return False
    if from_internet and not _answered_from_internet(held, strict):
        return False
    expected = held.get(_KEY_AS)
    return isinstance(expected, str) and hmac.compare_digest(_hash_of(key), expected)


def _from_internet() -> bool:
    return not provenance.is_local(request.remote_addr)


def is_signed_in() -> bool:
    return let_in(session, request.headers.get(KEY_HEADER, ""), _from_internet())


def _sign_in(
    under: str,
    with_code: Optional[str] = None,
    tried: Optional[Mapping[str, Any]] = None,
    with_key: Optional[str] = None,
    replaced_must_be_noted: bool = True,
) -> Response:
    """Sign this browser in *under* the password of that number.

    The answer carries the key of the page, and a token for the new
    session: the one the page holds went with the session it had.

    The session that is replaced is noted as signed out; where that is not
    kept, nobody is signed in and the answer says so (unless
    *replaced_must_be_noted* is False: its cookie is of no use already).
    """
    # The session that was there ends: its cookie, copied or set again
    # by another program, must not go on working beside the new one.
    before = session.get(_SESSION_AS)
    noted = _NOTED
    if isinstance(before, str):
        try:
            if signed_in_with(session, strict=True):
                noted = _note_signed_out(before)
        except OSError as error:
            if error.errno == errno.ENOSPC:
                raise
            logger.warning(
                "Could not tell if the session replaced is in force: %s", error
            )
            noted = _NOT_READ
    if replaced_must_be_noted and noted != _NOTED:
        session.clear()
        if noted == _NOT_READ:
            return make_response(jsonify(_unavailable()), 503)
        return _not_kept(OSError("What was signed out of could not be written"))
    # A new session: nothing a page held before signing in comes along.
    session.clear()
    key = secrets.token_urlsafe(32)
    session[_SIGNED_IN_AS] = under
    session[_SESSION_AS] = secrets.token_hex(8)
    session[_KEY_AS] = _hash_of(key)
    if with_code:
        # Which code it came in with: see ``_came_in_with_the_code``.
        session[_WITH_CODE_AS] = with_code
    if with_key:
        # Which access key it came in with, wherever that was: see
        # ``_came_in_with_a_key``.
        session[_WITH_KEY_AS] = with_key
    session.permanent = True
    answer: Dict[str, Any] = {
        "success": True,
        "csrf_token": generate_csrf(),
        "page_key": key,
    }
    if tried is not None:
        # What was tried since the visit before.
        answer["wrong_since_last_visit"] = tried["wrong_passwords"]
        answer["wrong_codes_since_last_visit"] = tried["wrong_codes"]
        answer["wrong_since_last_visit_or_more"] = tried["or_more"]
    return jsonify(answer)


# The folder that cannot be used is named in the log, which the answer
# points to: now and then while it lasts, not at every request.
_UNAVAILABLE_SAID_EVERY: float = 15 * 60.0
_unavailable_said = refusals.Sparingly(_UNAVAILABLE_SAID_EVERY)


def _unavailable() -> Dict[str, str]:
    # The one asked for and the one in use, which is not always the same:
    # either may be the one that cannot be used.
    # Written the same way, so that a slash at the end or a "./" does not
    # make one folder look like two.
    asked = str(Path(os.path.expanduser(config.get_state_directory())))
    in_use = str(state.in_use() or asked)
    folder = asked if in_use == asked else f"asked for: {asked}; in use: {in_use}"
    if _unavailable_said.unwritten(folder) is not None:
        logger.warning(
            "Meepearl cannot use the folder it keeps its password in (%s), "
            "or the password kept there: its page stays shut.",
            folder,
        )
    return {
        "code": "state_unavailable",
        "title": "Password Out Of Reach",
        "description": "Meepearl cannot use the folder it keeps its password "
        "in, or the password kept there, so its page stays shut. On the "
        "computer it runs on, Meepearl's log says which folder: give it and "
        "what it holds to the account Meepearl runs under and make sure it "
        "can be written, then restart Meepearl.",
    }


# Reached without being signed in: they are what signs in. One by one, so
# that an address added beside them is shut until it is written here.
_OPEN_PATHS = (
    "/api/csrf_token",
    "/api/auth/state",
    "/api/auth/setup",
    "/api/auth/login",
    "/api/auth/logout",
    "/api/auth/passkeys/signin/start",
    "/api/auth/passkeys/signin/finish",
)


def refusal(
    path: str,
    held: Mapping[str, Any],
    key: str = "",
    method: str = "GET",
    address: Optional[str] = None,
) -> Optional[Dict[str, str]]:
    """Why a request for *path* is not answered to who holds *held* and
    sent *key* from *address*.

    None when it is: not one of the page's own addresses, one that signs
    in, or a session that is signed in.
    """
    if not path.startswith("/api/"):
        return None
    if path in _OPEN_PATHS:
        return None
    if out_of_reach():
        return _unavailable()
    try:
        return _refusal_of(held, key, method, path, address)
    except OSError as error:
        # What is kept cannot be read just now: nothing is let in, and
        # nobody is told there is no password.
        logger.warning("What is kept cannot be read just now (%s)", error)
        return _unavailable()


def _refusal_of(
    held: Mapping[str, Any],
    key: str,
    method: str,
    path: str,
    address: Optional[str],
) -> Optional[Dict[str, str]]:
    from_internet = address is not None and not provenance.is_local(address)
    if let_in(held, key, from_internet):
        return None
    if (method, path) in _WITHOUT_KEY and signed_in_with(held):
        if not from_internet or _answered_from_internet(held):
            return None
    if not has_password():
        return {
            "code": "password_not_set",
            "title": "No Password Yet",
            "description": "No password has been chosen for Meepearl yet. "
            "Open its page in a browser and choose one.",
        }
    return {
        "code": "login_required",
        "title": "Sign In First",
        "description": "Sign in with Meepearl's password first.",
    }


def status_of(refused: Mapping[str, str]) -> int:
    """The status a refusal is answered with."""
    return 503 if refused.get("code") == "state_unavailable" else 401


# -- the one-time code -------------------------------------------------------

# Asked, besides the password, of who signs in from the Internet (see
# mariner.totp). Kept with the last half minute a code served for: none
# opens anything twice.
_WITH_CODE_AS = "code"
# Which access key a session signed in with (see ``passkeys.mark_of``).
_WITH_KEY_AS = "with_key"
_code_lock = threading.Lock()
# How many times the sessions of the code were ended, in its record.
_ENDED = "ended"
# The same, should it not be possible to keep it.
_last_step_seen: Optional[int] = None
# Which code that was: what served for one is nothing to the next.
_last_step_seen_of: Optional[str] = None


def forget_code_seen() -> None:
    global _last_step_seen, _last_step_seen_of, _wrong_codes_seen
    global _wrong_codes_pending, _closing_not_told
    _last_step_seen = None
    _last_step_seen_of = None
    _wrong_codes_seen = None
    _wrong_codes_pending = 0
    _closing_not_told = False


def _code_record() -> Dict[str, Any]:
    """What is kept of the code; empty when none is kept or it is not
    a record. OSError when it cannot be read just now: that is not "none"."""
    try:
        record = json.loads(state.read(totp.KEPT_AS) or b"")
    except ValueError:
        return {}
    return record if isinstance(record, dict) else {}


def _secret_in_force(record: Mapping[str, Any]) -> Optional[str]:
    secret = record.get("secret")
    return secret if isinstance(secret, str) and secret else None


def code_is_set() -> bool:
    return _secret_in_force(_code_record()) is not None


def code_identity() -> Optional[str]:
    """What tells the code in force from the one before, or the one
    after; None when there is none. Says nothing of the secret."""
    secret = _secret_in_force(_code_record())
    return None if secret is None else _identity_of(secret)


def _code_mark(record: Mapping[str, Any]) -> Optional[str]:
    """What a session that signed in from the Internet with the code
    carries: the code in force, and how many times the sessions of the
    code were ended. None when there is no code, or when the count cannot
    be read: then none is answered, as none is when the code is gone."""
    secret = _secret_in_force(record)
    ended = record.get(_ENDED, 0)
    if secret is None or not isinstance(ended, int) or isinstance(ended, bool):
        return None
    mark = b"mariner code sessions " + secret.encode() + b" " + str(ended).encode()
    return hashlib.sha256(mark).hexdigest()[:16]


def end_code_sessions() -> None:
    """End, for good, every session that signed in from the Internet with
    the code: the count in the record of the code goes up by one, and is
    kept with the code, where setting the other things aside does not
    reach it. Nothing to end when no code is in force."""
    with _code_lock:
        record = _code_record()
        if _secret_in_force(record) is None:
            return
        ended = record.get(_ENDED, 0)
        # Not a count: start from one no session can carry (a clock reading
        # in nanoseconds is far above any count reached by turning it on).
        record[_ENDED] = (
            ended + 1
            if isinstance(ended, int) and not isinstance(ended, bool)
            else time.time_ns()
        )
        state.write(totp.KEPT_AS, json.dumps(record).encode("ascii"))


def _identity_of(secret: str) -> str:
    return hashlib.sha256(b"mariner one-time code " + secret.encode()).hexdigest()[:16]


def _last_step(
    record: Mapping[str, Any], moment: Optional[float] = None
) -> Optional[int]:
    """The last half minute a code served for.

    One later than any code can now be for is passed over: it served
    while the clock was ahead, and would else shut the Internet out until
    the clock caught up, a day or a year later. (That one code could then
    serve once more when its time comes: it would take a clock that was
    wrong and somebody who kept the code.)
    """
    kept = record.get("last")
    now = time.time() if moment is None else moment
    to_come = int(now) // totp.PERIOD_SECS + 1
    secret = _secret_in_force(record)
    seen = (
        _last_step_seen
        if secret is not None and _identity_of(secret) == _last_step_seen_of
        else None
    )
    steps = [step for step in (kept, seen) if isinstance(step, int) and step <= to_come]
    return max(steps) if steps else None


# With the password known, the code is all that is left to guess: three
# chances in a million at each try, which over months is no longer
# nothing. So wrong codes sent with the right password are counted, kept
# through restarts, and past this many signing in from the Internet with
# the password is closed until somebody signs in from the local network.
# An access key does not take a code, and is not stopped by this.
WRONG_CODES_BEFORE_CLOSING = 10


# The same as it stands since Meepearl started, should it not be possible
# to keep it; None until it changes.
_wrong_codes_seen: Optional[int] = None


# Which code and which password that count is of: nothing to the next
# code, set up from the page or from a terminal, and nothing to the next
# password, which whoever was guessing does not have. (A password changed
# from the Internet takes the count along: see ``change_password``.)
_wrong_codes_seen_of: Optional[Tuple[str, Optional[str]]] = None
# Those counted while the record could not be read: added to what is
# kept, and written with it at the next count that can read it.
_wrong_codes_pending = 0
# Set by a count made while the record could not be read: whether that
# one closed signing in could not be told, and is noted at the first
# sign-in turned away for it.
_closing_not_told = False

# Said where access keys cannot be made or used for want of a public name:
# the one that config.get_public_name accepts (a name with a dot and a
# letters-only ending), which neither an address with https:// or a port
# nor a number such as 192.168.1.20 is.
_PASSKEYS_NEED_A_NAME = (
    "Access keys need a public name for Meepearl, written like "
    "printer.example.org: no https://, no port, and not a number such as "
    "192.168.1.20. Set public_name under [internet] in its configuration, "
    "then restart Meepearl."
)

# Where the record says which password its count is of.
_WRONG_UNDER = "wrong_under"


def _wrong_codes_of(record: Mapping[str, Any]) -> int:
    """How many wrong codes came with the right password: what is
    remembered or kept, and those counted while it could not be read."""
    secret = _secret_in_force(record)
    if secret is None:
        return 0
    if (
        _wrong_codes_seen is not None
        and (_identity_of(secret), generation()) == _wrong_codes_seen_of
    ):
        return _wrong_codes_seen + _wrong_codes_pending
    kept = record.get("wrong")
    if not isinstance(kept, int):
        return _wrong_codes_pending
    under = record.get(_WRONG_UNDER)
    if under is not None and under != generation():
        return _wrong_codes_pending
    return kept + _wrong_codes_pending


def wrong_codes() -> int:
    return _wrong_codes_of(_code_record())


def _note_a_closing_not_told() -> None:
    """Note that signing in from the Internet with the password is closed,
    where the wrong code that closed it was counted without the record
    being read, and so without this being noted then."""
    global _closing_not_told
    with _code_lock:
        if not _closing_not_told:
            return
        _closing_not_told = False
    journal.note("code_locked", request.remote_addr)
    logger.warning(
        "Signing in from the Internet with the password is closed until "
        "somebody signs in from the local network: %d wrong one-time codes "
        "were sent with the right password",
        WRONG_CODES_BEFORE_CLOSING,
    )


def _count_wrong_codes(
    to: Optional[int] = None,
    known: Optional[Tuple[Optional[str], str]] = None,
) -> int:
    """One more wrong code with the right password; or *to* that many.

    *known*: the secret of the code and the password the count is of, as
    the caller has them, for where the record cannot be read just now.
    """
    global _wrong_codes_seen, _wrong_codes_seen_of, _wrong_codes_pending
    global _closing_not_told
    with _code_lock:
        try:
            record = _code_record()
            secret = _secret_in_force(record)
            if secret is None:
                _wrong_codes_seen = None
                _wrong_codes_pending = 0
                return 0
            under = generation()
            kept = record.get("wrong")
            kept_count = kept if isinstance(kept, int) else 0
            was = _wrong_codes_of(record)
        except OSError as error:
            # What is kept cannot be read just now: the count is held in
            # memory, on what was counted so far, and the caller goes on.
            logger.warning("The count of wrong codes could not be read (%s)", error)
            if to is None:
                # One more, on top of whatever is kept: it is added in at
                # the next count that can read the record.
                _wrong_codes_pending += 1
                told = (_wrong_codes_seen or 0) + _wrong_codes_pending
                # At the limit as far as is known, the caller notes the
                # closing now; else it may have closed without being told.
                _closing_not_told = told != WRONG_CODES_BEFORE_CLOSING
                return told
            _wrong_codes_pending = 0
            _wrong_codes_seen = to
            known_secret = known[0] if known is not None else None
            if known is not None and known_secret is not None:
                # The count and what it applies to are set together.
                _wrong_codes_seen_of = (_identity_of(known_secret), known[1])
            return to
        now = was + 1 if to is None else to
        _wrong_codes_pending = 0
        if now <= WRONG_CODES_BEFORE_CLOSING:
            # Below it nothing closed; at it, the caller notes it.
            _closing_not_told = False
        _wrong_codes_seen = now
        _wrong_codes_seen_of = (_identity_of(secret), under)
        if now != kept_count or (now and record.get(_WRONG_UNDER) != under):
            record["wrong"] = now
            record[_WRONG_UNDER] = under
            try:
                state.write(totp.KEPT_AS, json.dumps(record).encode("ascii"))
            except OSError as error:
                logger.warning("The count of wrong codes could not be kept (%s)", error)
        return now


def start_code() -> str:
    """Make a secret for a phone to take in; in force once confirmed."""
    secret = totp.new_secret()
    with _code_lock:
        record = _code_record()
        record["pending"] = secret
        with state.keeping():
            state.write(totp.KEPT_AS, json.dumps(record).encode("ascii"))
    return secret


def confirm_code(candidate: str, now: Optional[float] = None) -> bool:
    """Put the secret that was started in force, given a code of it."""
    global _last_step_seen, _last_step_seen_of, _wrong_codes_seen
    global _wrong_codes_pending
    moment = time.time() if now is None else now
    with _code_lock:
        record = _code_record()
        pending = record.get("pending")
        if not isinstance(pending, str):
            return False
        step = totp.step_of(pending, candidate, moment)
        if step is None:
            return False
        with state.keeping():
            state.write(
                totp.KEPT_AS,
                json.dumps({"secret": pending, "last": step}).encode("ascii"),
            )
        _last_step_seen = step
        _last_step_seen_of = _identity_of(pending)
        # Another code: what was guessed at the one before is nothing to it.
        _wrong_codes_seen = None
        _wrong_codes_pending = 0
    return True


def remove_code() -> None:
    with _code_lock:
        with state.keeping():
            state.remove(totp.KEPT_AS)
    forget_code_seen()


def code_step(candidate: str, now: Optional[float] = None) -> Optional[int]:
    """Which half minute *candidate* is the code of, if it can still serve."""
    moment = time.time() if now is None else now
    record = _code_record()
    secret = _secret_in_force(record)
    if secret is None:
        return None
    return totp.step_of(secret, candidate, moment, after=_last_step(record, moment))


def use_code_step(step: int, now: Optional[float] = None) -> bool:
    """Have the code of *step* serve; False if it, or a later one, has."""
    global _last_step_seen, _last_step_seen_of
    with _code_lock:
        record = _code_record()
        last = _last_step(record, now)
        if _secret_in_force(record) is None or (last is not None and step <= last):
            return False
        _last_step_seen = step
        _last_step_seen_of = _identity_of(str(_secret_in_force(record)))
        record["last"] = step
        try:
            state.write(totp.KEPT_AS, json.dumps(record).encode("ascii"))
        except OSError as error:
            # Held in memory until the next start.
            logger.warning("The code that served could not be kept (%s)", error)
    return True


def check_code(candidate: str, now: Optional[float] = None) -> bool:
    step = code_step(candidate, now)
    return step is not None and use_code_step(step, now)


# -- addresses -------------------------------------------------------------

auth_api = Blueprint("auth", __name__, url_prefix="/api/auth")


def _refuse(code: str, title: str, description: str, status: int) -> Response:
    body = {"code": code, "title": title, "description": description}
    return make_response(jsonify(body), status)


def _not_kept(error: OSError) -> Response:
    logger.error("Could not write to the state directory: %s", error)
    return make_response(jsonify(state.NOT_WRITTEN), 500)


def _signed_out_not_kept() -> Response:
    return _refuse(
        "signed_out_not_kept",
        "Signed Out, Not Kept",
        "This browser is signed out, but Meepearl could not save that: the folder "
        "where it keeps its password and settings cannot be written to. "
        "The drive may be full or read-only.",
        500,
    )


_key_lock = threading.Lock()


def _use_the_key_that_is_kept() -> None:
    """Sign what follows with the key the next start will read.

    The commands about the password remove the key that is kept, and
    cannot reach the one a running Meepearl holds: signed with that one,
    who signs in now would be signed out at the next start.
    """
    # One at a time: of two signing in together, neither makes a key
    # that the other replaces.
    with _key_lock:
        held = current_app.config.get("SECRET_KEY")
        try:
            if state.read("session.key") == held:
                return
            kept = state.session_key()
            # Not one that could not be written: each sign-in would end
            # the sessions of the others.
            if state.read("session.key") == kept:
                current_app.config["SECRET_KEY"] = kept
        except OSError as error:
            # The key kept cannot be read just now: the one held stays.
            logger.warning("Could not look at the key of sessions: %s", error)


def _given(*names: str) -> Optional[Tuple[str, ...]]:
    """The texts sent under *names*, or None if any is not one."""
    try:
        body = request.get_json(silent=True)
    except RecursionError:
        # Nested beyond reason: nothing of what is asked for.
        return None
    if not isinstance(body, dict):
        return None
    values = tuple(body.get(name) for name in names)
    if not all(isinstance(value, str) for value in values):
        return None
    return values  # type: ignore[return-value]


def _not_a_password() -> Response:
    return _refuse(
        "password_missing",
        "No Password Given",
        "Send the password as text, in a JSON object.",
        400,
    )


@auth_api.route("/state", methods=["GET"])
def auth_state() -> Response:
    try:
        return _state_answer()
    except OSError as error:
        if error.errno == errno.ENOSPC:
            raise
        logger.warning("What is kept cannot be read just now (%s)", error)
        return _state_unavailable()


def _state_unavailable() -> Response:
    return jsonify({"password_set": True, "signed_in": False, "unavailable": True})


def _state_answer() -> Response:
    if out_of_reach():
        # Shut, and not for want of a password.
        return _state_unavailable()
    # Looked at here, where a failure is told, and not as "not signed in".
    generation()
    from_internet = _from_internet()
    # Strict: what says whether the session is in force, if it cannot be
    # read just now, is told as unavailable and not as signed out.
    signed_in = let_in(
        session, request.headers.get(KEY_HEADER, ""), from_internet, strict=True
    )
    if signed_in:
        # The month starts again here: when the page is opened, not with
        # every answer (see SESSION_REFRESH_EACH_REQUEST).
        session.modified = True
    code_set = code_is_set()
    keys_set = passkeys.count() > 0
    only_keys = passkeys.only_from_internet_if_told()
    if only_keys is None:
        return _state_unavailable()
    return jsonify(
        {
            "password_set": has_password(),
            "signed_in": signed_in,
            # For the page to ask for the code, or say that there is none.
            "from_internet": from_internet,
            "code_set": code_set,
            "passkeys_set": keys_set,
            "passkeys_here": passkeys.usable_here(request.host),
            # For the page not to offer a password that would be refused.
            "password_here": not (from_internet and only_keys),
            # For the page not to offer what would be refused.
            "host_commands": provenance.refusal("/api/host/reboot", request.remote_addr)
            is None,
        }
    )


def _when_it_cannot_be_read(route: Callable[[], Response]) -> Callable[[], Response]:
    """Answer 503, as when the password is out of reach, where what a
    route reads of the code or the keys cannot be read just now."""

    @functools.wraps(route)
    def answered() -> Response:
        try:
            return route()
        except OSError as error:
            if error.errno == errno.ENOSPC:
                raise
            logger.warning("What is kept cannot be read just now (%s)", error)
            return make_response(jsonify(_unavailable()), 503)

    return answered


def _shut() -> Optional[Response]:
    """The answer when what is kept is out of reach; None when it is not."""
    if out_of_reach():
        return make_response(jsonify(_unavailable()), 503)
    return None


def _only_keys_answer() -> Response:
    return _refuse(
        "passkeys_only",
        "Access Keys Only From The Internet",
        "From the Internet, you can sign in to Meepearl only with an "
        "access key. Use one, or sign in from the local network.",
        403,
    )


def _closed_answer(wait: int) -> Response:
    minutes = math.ceil(wait / 60)
    answer = _refuse(
        "sign_in_closed",
        "Sign-In Closed From The Internet",
        "Too many sign-in attempts failed from the Internet. Signing in "
        f"from there is closed for {minutes} minute{'' if minutes == 1 else 's'}"
        "; it works from the local network.",
        429,
    )
    answer.headers["Retry-After"] = str(wait)
    return answer


def _wait_answer(wait: int) -> Response:
    answer = _refuse(
        "too_many_attempts",
        "Too Many Attempts",
        "Too many failed attempts. Try again in "
        f"{wait} second{'' if wait == 1 else 's'}.",
        429,
    )
    answer.headers["Retry-After"] = str(wait)
    return answer


# Said once in a while, not at each attempt turned away.
_closed_said_at = 0.0


def _say_closed(wait: int) -> None:
    global _closed_said_at
    now = time.monotonic()
    if _closed_said_at and now - _closed_said_at < 600:
        return
    _closed_said_at = now
    journal.note("sign_in_closed", request.remote_addr)
    logger.warning(
        "Signing in from the Internet is closed for %d s: %d failed sign-ins "
        "(wrong passwords or refused access keys) were sent from there within "
        "the hour",
        wait,
        INTERNET_FAILURES_AN_HOUR,
    )


@auth_api.route("/setup", methods=["POST"])
@_when_it_cannot_be_read
def setup() -> Response:
    """Choose the password, when there is none."""
    shut = _shut()
    if shut is not None:
        return shut
    already = lambda: _refuse(  # noqa: E731
        "password_already_set",
        "Password Already Chosen",
        "A password has already been chosen. Sign in with it; if it is "
        "lost, Meepearl's documentation says how to start over.",
        409,
    )
    if has_password():
        return already()
    if not provenance.is_local(request.remote_addr):
        # Else whoever finds the page first, anywhere, chooses it.
        return _refuse(
            "local_network_only",
            "Local Network Only",
            "The password is chosen from the local network, or with "
            "the command mariner set-password, not from the Internet.",
            403,
        )
    given = _given("password")
    if given is None:
        return _not_a_password()
    try:
        chosen = set_password(given[0], only_if_none=True)
    except PasswordNotAllowed as error:
        return _refuse(error.code, "Password Not Taken", error.description, 400)
    except PasswordAlreadySet:
        # Chosen by someone else in the meantime.
        return already()
    except state.WriteFailed as error:
        return _not_kept(error)
    logger.warning("A password was chosen from %s", request.remote_addr)
    journal.note("password_chosen", request.remote_addr)
    _use_the_key_that_is_kept()
    return _sign_in(chosen)


@auth_api.route("/login", methods=["POST"])
@_when_it_cannot_be_read
def login() -> Response:
    shut = _shut()
    if shut is not None:
        return shut
    given = _given("password")
    if given is None:
        return _not_a_password()
    if not has_password():
        # Cleared since the page showed its form: said as it is, so that
        # the page offers to choose one.
        body = refusal("/api/auth-login", session) or {}
        return make_response(jsonify(body), status_of(body))
    from_internet = _from_internet()
    claimed_at = time.monotonic()
    only_keys: Optional[bool] = False
    if from_internet:
        only_keys = passkeys.only_from_internet_if_told()
        if only_keys is None:
            # Said before the password or the code is looked at: nothing
            # is used up.
            return make_response(jsonify(_unavailable()), 503)
    if from_internet and only_keys:
        # Before the password is looked at, and not counted: nothing is
        # told of it, and a flood of these closes nothing.
        return _only_keys_answer()
    if from_internet and not code_is_set():
        # Before the password is looked at: nothing is told of it.
        return _refuse(
            "code_not_set",
            "No One-Time Code Set Up",
            "Signing in from the Internet takes a one-time code besides the "
            "password, and none is set up. Set it up from the local network, "
            "in Meepearl's settings.",
            403,
        )
    if from_internet and wrong_codes() >= WRONG_CODES_BEFORE_CLOSING:
        _note_a_closing_not_told()
        # Somebody has the password and is guessing at the code. That the
        # password is the right one is for the log and the journal, not
        # for them.
        return _refuse(
            "code_locked",
            "Sign-In Closed From The Internet",
            "Signing in from the Internet with the password is closed, after "
            "too many failed attempts, until somebody signs in from the local "
            "network. You can still sign in with an access key; the other ways to "
            "open it again are in the documentation, under Troubleshooting.",
            403,
        )
    if from_internet:
        closed_for = claim_internet_attempt(claimed_at)
        if closed_for:
            _say_closed(closed_for)
            return _closed_answer(closed_for)
    count = count_of(request.remote_addr)
    wait = claim_attempt(count)
    if wait:
        # Turned away without being looked at: not one more wrong one.
        note_internet_success(claimed_at)
        return _wait_answer(wait)
    current = generation()
    record = _record_of(given[0]) if current is not None else None
    right = record is not None
    knows_the_password = right
    if from_internet:
        # Both are looked at whichever is wrong, and which one was is not
        # told. The code serves only once the password was right.
        body = request.get_json(silent=True)
        code = body.get("code") if isinstance(body, dict) else None
        step = code_step(code if isinstance(code, str) else "")
        right = right and step is not None
        if right:
            # Looked at again before the code serves: it is not used up
            # for a sign-in that is then refused.
            only_keys = passkeys.only_from_internet_if_told()
            if only_keys is None:
                return make_response(jsonify(_unavailable()), 503)
            if only_keys:
                return _only_keys_answer()
        right = right and step is not None and use_code_step(step)
    if knows_the_password and not right:
        # Told as a wrong password is, and noted for what it is: its
        # owner must learn that the password is known.
        logger.warning(
            "Right password and wrong one-time code from %s", request.remote_addr
        )
        journal.note("wrong_code", request.remote_addr)
        if _count_wrong_codes() == WRONG_CODES_BEFORE_CLOSING:
            journal.note("code_locked", request.remote_addr)
            logger.warning(
                "Signing in from the Internet with the password is closed until "
                "somebody signs in from the local network: %d wrong one-time "
                "codes were sent "
                "with the right password",
                WRONG_CODES_BEFORE_CLOSING,
            )
    elif not right:
        logger.warning("Wrong password from %s", request.remote_addr)
        journal.note("wrong_password", request.remote_addr)
    if not right or current is None or record is None:
        return _refuse(
            "wrong_password",
            "Wrong Password",
            "This is not the password"
            + (", or not the current one-time code." if from_internet else "."),
            401,
        )
    note_success(count)
    note_internet_success(claimed_at)
    # Not before the code was looked at too: the time it takes would tell
    # that the password was the right one.
    _raise_the_cost(record, given[0])
    _use_the_key_that_is_kept()
    # The owner's own slips, or a guesser sent away by the owner's return.
    _count_wrong_codes(to=0)
    with_code = _code_mark(_code_record()) if from_internet else None
    if from_internet:
        only_keys = passkeys.only_from_internet_if_told()
        if only_keys is None:
            session.clear()
            return make_response(jsonify(_unavailable()), 503)
        if only_keys:
            # Turned on since the check at the top: no session of the code
            # is left behind it, or it would be one the setting ends only
            # by the count that may have been put up already.
            session.clear()
            return _only_keys_answer()
    journal.note("signed_in", request.remote_addr)
    return _sign_in(
        current,
        with_code=with_code,
        tried=journal.since_the_visit_before(),
    )


@auth_api.route("/logout", methods=["POST"])
def logout() -> Response:
    number = session.get(_SESSION_AS)
    noted = _NOTED
    try:
        # Only with the key of the page: the cookie alone, which other
        # programs on the same computer are sent, signs nobody out.
        if isinstance(number, str):
            # Looked at here: where it cannot be, the sign-out is not noted.
            generation()
            # Not asked where it comes from: the sign-out is noted wherever
            # it is asked, and the Internet check reads more than it needs.
            if let_in(
                session,
                request.headers.get(KEY_HEADER, ""),
                from_internet=False,
                strict=True,
            ):
                noted = _note_signed_out(number)
    except OSError as error:
        if error.errno == errno.ENOSPC:
            raise
        logger.warning("Could not sign the session out for the record: %s", error)
        noted = _NOT_READ
    # The cookie goes in any case.
    session.clear()
    if noted == _NOT_READ:
        return make_response(jsonify(_unavailable()), 503)
    if noted == _IN_MEMORY_ONLY:
        # Held until a restart, which is not what was asked.
        logger.error("Could not write to the state directory: sign-out held in memory")
        return _signed_out_not_kept()
    # With a token for what comes next, which is signing in again.
    return jsonify({"success": True, "csrf_token": generate_csrf()})


@auth_api.route("/password", methods=["POST"])
@_when_it_cannot_be_read
def change_password() -> Response:
    """Replace the password; every other session ends."""
    shut = _shut()
    if shut is not None:
        return shut
    if not is_signed_in():
        body = refusal("/api/auth-change", session) or {}
        return make_response(jsonify(body), status_of(body))
    given = _given("current", "new")
    if given is None:
        return _not_a_password()
    current, new = given
    wait = claim_attempt("change")
    if wait:
        return _wait_answer(wait)
    if not check_password(current):
        return _refuse(
            "wrong_password",
            "Wrong Password",
            "This is not the current password.",
            401,
        )
    # The current one was right: whatever follows is not a wrong attempt.
    note_success("change")
    # What is needed of the record of the code is read once, before the
    # password is written: where it cannot be read, nothing is changed.
    from_internet = _from_internet()
    # Likewise what it came in with: read here, and kept as read.
    with_key = (
        session.get(_WITH_KEY_AS) if _came_in_with_a_key(session, strict=True) else None
    )
    record = _code_record()
    wrong_before = _wrong_codes_of(record)
    code_secret = _secret_in_force(record)
    with_code = (
        session.get(_WITH_CODE_AS)
        if _code_mark(record) == session.get(_WITH_CODE_AS)
        else None
    )
    try:
        changed = set_password(new)
    except PasswordNotAllowed as error:
        return _refuse(error.code, "Password Not Taken", error.description, 400)
    except OSError as error:
        return _not_kept(error)
    # A new key for sessions too: what was signed with the old one, or
    # could be forged from a copy of it, is of no use.
    current_app.config["SECRET_KEY"] = state.new_session_key()
    logger.warning("The password was changed from %s", request.remote_addr)
    journal.note("password_changed", request.remote_addr)
    if not from_internet:
        # Changed at home: whoever was guessing at the code no longer has
        # the password, and its owner, away, must not find the Internet
        # still closed. Not from the Internet, where the one who changes
        # it may be the one who guessed: the count goes on under the new
        # password, as it does not under one set any other way.
        _count_wrong_codes(to=0)
    else:
        _count_wrong_codes(to=wrong_before, known=(code_secret, changed))
    # What the session came in with, it keeps: changed from outside, the
    # password does not sign its owner out.
    return _sign_in(
        changed,
        with_code=with_code,
        with_key=with_key,
        # The password in place now is the new one: the generation of the
        # session it replaces is already of no use.
        replaced_must_be_noted=False,
    )


def _rank(held: Mapping[str, Any], key: str) -> int:
    """How far a session is let in: with the key the page sent, signed
    in, or neither."""
    if let_in(held, key):
        return 2
    return 1 if signed_in_with(held) else 0


# Among the cookies a request carries, the session that goes with the
# key comes first, then one that is signed in.
sessions.rank = _rank


def _for_the_code() -> Optional[Response]:
    """Why the one-time code is not set up by this request; None if it is."""
    shut = _shut()
    if shut is not None:
        return shut
    if not is_signed_in():
        body = refusal("/api/auth-code", session) or {}
        return make_response(jsonify(body), status_of(body))
    if _from_internet():
        # Else whoever got in from outside could put a phone of theirs in
        # the place of the owner's.
        return _refuse(
            "local_network_only",
            "Local Network Only",
            "The one-time code is set up from the local network, not from "
            "the Internet.",
            403,
        )
    return None


def _unless_the_password_is_given() -> Optional[Response]:
    """What is answered when the request does not carry, as ``current``,
    the password in place; None when it does."""
    given = _given("current")
    if given is None:
        return _not_a_password()
    wait = claim_attempt("change")
    if wait:
        return _wait_answer(wait)
    if not check_password(given[0]):
        return _refuse(
            "wrong_password",
            "Wrong Password",
            "This is not the current password.",
            401,
        )
    note_success("change")
    return None


@auth_api.route("/code/start", methods=["POST"])
@_when_it_cannot_be_read
def code_start() -> Response:
    refused = _for_the_code()
    if refused is not None:
        return refused
    if code_is_set():
        # Another in the place of the one in force: as for doing away
        # with it, a page left open is not enough.
        not_the_owner = _unless_the_password_is_given()
        if not_the_owner is not None:
            return not_the_owner
    try:
        secret = start_code()
    except state.WriteFailed as error:
        return _not_kept(error)
    name = config.get_printer_display_name() or "Meepearl"
    return jsonify({"secret": secret, "uri": totp.uri(secret, name)})


@auth_api.route("/code/confirm", methods=["POST"])
@_when_it_cannot_be_read
def code_confirm() -> Response:
    refused = _for_the_code()
    if refused is not None:
        return refused
    given = _given("code")
    try:
        confirmed = given is not None and confirm_code(given[0])
    except state.WriteFailed as error:
        return _not_kept(error)
    if not confirmed:
        return _refuse(
            "wrong_code",
            "Wrong Code",
            "This is not the current one-time code. Check that the phone has saved "
            "the key, and that its clock is right.",
            400,
        )
    logger.warning("A one-time code was set up from %s", request.remote_addr)
    journal.note("code_set", request.remote_addr)
    return jsonify({"success": True})


@auth_api.route("/code/remove", methods=["POST"])
@_when_it_cannot_be_read
def code_remove() -> Response:
    refused = _for_the_code()
    if refused is not None:
        return refused
    not_the_owner = _unless_the_password_is_given()
    if not_the_owner is not None:
        return not_the_owner
    try:
        remove_code()
    except state.WriteFailed as error:
        return _not_kept(error)
    logger.warning("The one-time code was removed from %s", request.remote_addr)
    journal.note("code_removed", request.remote_addr)
    return jsonify({"success": True})


# -- access keys (passkeys) ---------------------------------------------------

# What the page sends back of a key, as text: far more than a browser makes.
_PASSKEY_TEXT_AT_MOST = 100_000
_PASSKEY_AT = "passkey"


def _for_passkeys(
    where_it_is_made: bool, needs_a_name: bool = True
) -> Optional[Response]:
    """Why a request about access keys is not answered; None if it is.

    *where_it_is_made*: the page must be opened at the public name.
    *needs_a_name*: there must be a public name.
    """
    shut = _shut()
    if shut is not None:
        return shut
    if not is_signed_in():
        body = refusal("/api/auth-passkeys", session) or {}
        return make_response(jsonify(body), status_of(body))
    if needs_a_name and not passkeys.possible():
        return _refuse(
            "passkeys_unavailable",
            "No Access Keys Here",
            _PASSKEYS_NEED_A_NAME,
            409,
        )
    if where_it_is_made and not passkeys.usable_here(request.host):
        return _refuse(
            "passkeys_not_here",
            "Open The Public Name",
            "Access keys only work with the page opened at its public name "
            f"over HTTPS, {next(iter(passkeys.origins()), '')}, and not at an "
            "IP address or another name.",
            409,
        )
    return None


def _passkey_malformed() -> Response:
    return _refuse(
        "malformed",
        "Not What A Browser Sends",
        "Send what the browser gave as text, in a JSON object.",
        400,
    )


def _passkeys_listed(keys: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    """The answer with the keys: those just kept, where the route has them
    (there is nothing to read again after a write), else as kept now."""
    return {"success": True, "keys": passkeys.listed() if keys is None else keys}


@auth_api.route("/passkeys/start", methods=["POST"])
@_when_it_cannot_be_read
def passkey_start() -> Response:
    """The options for making an access key. The session keeps the challenge
    alone; what goes with it is kept on this side (see ``passkeys.begin``)."""
    refused = _for_passkeys(where_it_is_made=True)
    if refused is not None:
        return refused
    # Asked again: an open page is not enough to add a way in.
    not_the_owner = _unless_the_password_is_given()
    if not_the_owner is not None:
        return not_the_owner
    given = request.get_json(silent=True) or {}
    wanted = given.get("name", "")
    if wanted is None:
        wanted = ""
    if not isinstance(wanted, str):
        return _passkey_malformed()
    if passkeys.is_full():
        return _refuse(
            "passkeys_full",
            "Access Keys Full",
            f"{passkeys.MAX_KEYS} access keys are registered, which is the most. "
            "Remove one first.",
            409,
        )
    try:
        name = passkeys.clean_name(wanted)
    except passkeys.Refused as error:
        return _refuse(error.code, "Name Not Taken", error.description, error.status)
    # One at a time in a session: what an earlier start asked serves no
    # more. The session holds the challenge alone; what goes with it is
    # kept on this side, and given once (see ``passkeys.begin``).
    try:
        before = session.get(_PASSKEY_AT)
        challenge, user = passkeys.begin(
            name, replaces=before if isinstance(before, str) else None
        )
    except OSError as error:
        return _not_kept(error)
    session[_PASSKEY_AT] = challenge
    shown = config.get_printer_display_name() or "Meepearl"
    return jsonify(passkeys.creation_options(challenge, user, shown))


def _passkey_started() -> Optional[Tuple[str, str, str]]:
    """The challenge of the key this session is making, with the name and
    the user ``start`` kept for it, if it is good yet. Once: neither the
    session nor a copy of its cookie gets it a second time."""
    challenge = session.pop(_PASSKEY_AT, None)
    started = passkeys.take(challenge)
    if started is None or not isinstance(challenge, str):
        return None
    return (challenge, started[0], started[1])


@auth_api.route("/passkeys/finish", methods=["POST"])
@_when_it_cannot_be_read
def passkey_finish() -> Response:
    """Keep the access key the browser made, if what it sends holds."""
    refused = _for_passkeys(where_it_is_made=True)
    if refused is not None:
        return refused
    started = _passkey_started()
    if started is None:
        return _refuse(
            "passkey_not_started",
            "Not Started",
            "This access key can no longer be added: it took more than "
            f"{passkeys.CHALLENGE_SECS // 60} minutes, or something changed "
            "meanwhile. Start again.",
            409,
        )
    challenge, name, user = started
    given = _given("client", "attestation")
    if given is None or any(len(text) > _PASSKEY_TEXT_AT_MOST for text in given):
        return _passkey_malformed()
    try:
        client, attestation = (passkeys.decode(text) for text in given)
    except ValueError:
        return _passkey_malformed()
    try:
        found = webauthn.registered(
            client,
            attestation,
            challenge,
            passkeys.origins(),
            passkeys.rp_id() or "",
        )
    except webauthn.Refused as error:
        return _refuse(
            f"passkey_{error.code}", "Access Key Refused", error.description, 400
        )
    try:
        kept = passkeys.add(found, name, user, started=True)
    except passkeys.Refused as error:
        return _refuse(
            error.code, "Access Key Not Kept", error.description, error.status
        )
    except state.WriteFailed as error:
        return _not_kept(error)
    logger.warning("An access key was added from %s", request.remote_addr)
    journal.note("passkey_added", request.remote_addr)
    return jsonify(_passkeys_listed(kept))


def _passkeys_overview(
    keys: Optional[List[Dict[str, Any]]] = None, only: Optional[bool] = None
) -> Dict[str, Any]:
    """What the page shows of the keys; *keys* and *only*, where given, are
    what is known already and are not read again."""
    return {
        "possible": passkeys.possible(),
        "usable_here": passkeys.usable_here(request.host),
        "public_name": passkeys.rp_id(),
        # Where to open the page to make one, with the port the
        # router listens on where it is not the browser's own.
        "address": next(iter(passkeys.origins()), None),
        "keys": passkeys.listed() if keys is None else keys,
        "only_from_internet": (passkeys.only_from_internet() if only is None else only),
        # What the page says of its limits and shows its field by.
        "most": passkeys.MAX_KEYS,
        "name_at_most": passkeys.NAME_AT_MOST,
    }


@auth_api.route("/passkeys", methods=["GET"])
@_when_it_cannot_be_read
def passkey_list() -> Response:
    """The access keys kept, and whether they can be made from here."""
    # From anywhere signed in, at an address as well: they can be seen
    # there, though not made.
    refused = _for_passkeys(where_it_is_made=False, needs_a_name=False)
    if refused is not None:
        return refused
    return jsonify(_passkeys_overview())


@auth_api.route("/passkeys/name", methods=["GET"])
def passkey_name() -> Response:
    """Whether the public name is ready for them: where it leads, and how
    long its certificate lasts."""
    refused = _for_passkeys(where_it_is_made=False, needs_a_name=False)
    if refused is not None:
        return refused
    return jsonify(public_name.overview())


@auth_api.route("/passkeys/only", methods=["POST"])
@_when_it_cannot_be_read
def passkey_only() -> Response:
    """Choose whether from the Internet only an access key signs in."""
    refused = _for_passkeys(where_it_is_made=False, needs_a_name=False)
    if refused is not None:
        return refused
    try:
        body = request.get_json(silent=True)
    except RecursionError:
        body = None
    wanted = body.get("on") if isinstance(body, dict) else None
    if not isinstance(wanted, bool):
        return _passkey_malformed()
    if wanted:
        if not passkeys.possible():
            return _refuse(
                "passkeys_unavailable",
                "No Access Keys Here",
                _PASSKEYS_NEED_A_NAME,
                409,
            )
        if passkeys.count() == 0:
            return _refuse(
                "passkeys_none",
                "No Access Key Yet",
                "Add an access key first: with none, nobody could sign in "
                "from the Internet.",
                409,
            )
        if _from_internet() and not _came_in_with_a_key(session):
            # Else this page would be signed out the moment it is done.
            return _refuse(
                "passkey_session_needed",
                "Sign In With A Key First",
                "From the Internet, this would sign this page out: sign in "
                "with an access key first, or turn it on from the local "
                "network.",
                409,
            )
    not_the_owner = _unless_the_password_is_given()
    if not_the_owner is not None:
        return not_the_owner
    before = passkeys.only_from_internet()
    # Read before anything is written: once it is set, it is answered as
    # done, with the keys as they were read here if they cannot be again.
    known = passkeys.listed()
    try:
        # Before and after the setting, so that whatever fails, the
        # sessions of the code are ended.
        if wanted:
            end_code_sessions()
        passkeys.set_only(wanted)
    except passkeys.Refused as error:
        # Its last key went in the meantime.
        return _refuse(error.code, "No Access Key Yet", error.description, error.status)
    except OSError as error:
        return _not_kept(error)
    if wanted != before:
        logger.warning(
            "Only access keys from the Internet was turned %s from %s",
            "on" if wanted else "off",
            request.remote_addr,
        )
        journal.note(
            "passkeys_only_on" if wanted else "passkeys_only_off", request.remote_addr
        )
    if wanted:
        try:
            end_code_sessions()
        except OSError as error:
            # It is on, which is what was asked: the first count ended the
            # sessions of the code already, and asked again, it all runs again.
            logger.warning("Could not end the sessions of the code again: %s", error)
    # What was just set is known, and is not read again.
    try:
        return jsonify(_passkeys_overview(only=wanted))
    except OSError as error:
        logger.warning("What is kept cannot be read just now (%s)", error)
        return jsonify(_passkeys_overview(keys=known, only=wanted))


@auth_api.route("/passkeys/remove", methods=["POST"])
@_when_it_cannot_be_read
def passkey_remove() -> Response:
    """Forget an access key."""
    # Not asked where it is made, nor whether a name is still set: a phone
    # that was lost is put out from wherever its owner can sign in.
    refused = _for_passkeys(where_it_is_made=False, needs_a_name=False)
    if refused is not None:
        return refused
    not_the_owner = _unless_the_password_is_given()
    if not_the_owner is not None:
        return not_the_owner
    given = _given("id")
    if given is None:
        return _passkey_malformed()
    try:
        left = passkeys.remove(given[0])
    except passkeys.Refused as error:
        return _refuse(
            error.code,
            (
                "Last Access Key"
                if error.code == "passkeys_only_last_key"
                else "Access Key Not Found"
            ),
            error.description,
            error.status,
        )
    except state.WriteFailed as error:
        return _not_kept(error)
    logger.warning("An access key was removed from %s", request.remote_addr)
    journal.note("passkey_removed", request.remote_addr)
    return jsonify(_passkeys_listed(left))


def _for_signing_in_with_a_key() -> Optional[Response]:
    """Why nobody can sign in with an access key now; None if one can.

    Asked of whoever is not signed in: what is said of the keys is the same
    whether any is kept or not.
    """
    shut = _shut()
    if shut is not None:
        return shut
    if not has_password() or generation() is None:
        body = refusal("/api/auth-passkey", session) or {}
        return make_response(jsonify(body), status_of(body))
    if not passkeys.possible():
        return _refuse(
            "passkeys_unavailable",
            "No Access Keys Here",
            _PASSKEYS_NEED_A_NAME,
            409,
        )
    if not passkeys.usable_here(request.host):
        return _refuse(
            "passkeys_not_here",
            "Open The Public Name",
            "Access keys only work with the page opened at its public name "
            f"over HTTPS, {next(iter(passkeys.origins()), '')}, and not at an "
            "IP address or another name.",
            409,
        )
    return None


@auth_api.route("/passkeys/signin/start", methods=["POST"])
@_when_it_cannot_be_read
def passkey_sign_in_start() -> Response:
    """What the browser is asked to sign to sign in with an access key.

    The same whether keys are kept or not, and none is listed: a stranger
    would learn from it whether and which are there. What is asked is kept
    on this side (see ``passkeys.challenge_to_sign_in``), not in the
    session, which is the browser's.
    """
    refused = _for_signing_in_with_a_key()
    if refused is not None:
        return refused
    from_internet = _from_internet()
    # Looking only: nothing is counted, nor said, by being asked.
    if from_internet:
        closed_for = internet_closed_for()
        if closed_for:
            return _closed_answer(closed_for)
    wait = wait_for(count_of(request.remote_addr))
    if wait:
        return _wait_answer(wait)
    challenge = passkeys.challenge_to_sign_in(
        _place_of(request.remote_addr) or _SHARED, from_internet
    )
    return jsonify(
        {
            "challenge": challenge,
            "rpId": passkeys.rp_id(),
            "timeout": 120000,
            "userVerification": "required",
            "allowCredentials": [],
        }
    )


def _refuse_the_key(why: str) -> Response:
    """The one answer to a key that was not accepted: whatever the reason,
    it is the same, so that nobody learns which keys are kept or which
    check failed. The reason goes to the log."""
    logger.warning("Access key refused from %s: %s", request.remote_addr, why)
    journal.note("passkey_refused", request.remote_addr)
    return _refuse(
        "passkey_refused",
        "Access Key Not Accepted",
        "This access key was not accepted.",
        401,
    )


@auth_api.route("/passkeys/signin/finish", methods=["POST"])
@_when_it_cannot_be_read
def passkey_sign_in_finish() -> Response:
    """Sign in with the access key the browser signed with."""
    refused = _for_signing_in_with_a_key()
    if refused is not None:
        return refused
    current = generation()
    if current is None:
        return make_response(jsonify(_unavailable()), 503)
    # What is not what a browser sends is turned away first: not counted,
    # and what was asked for stays good.
    given = _given("challenge", "id", "client", "data", "signature")
    if given is None:
        return _passkey_malformed()
    # Read already, and an object: ``_given`` saw to it.
    body = request.get_json(silent=True)
    handle = body.get("userHandle")
    if not (handle is None or isinstance(handle, str)) or any(
        len(text) > _PASSKEY_TEXT_AT_MOST for text in (*given, handle or "")
    ):
        return _passkey_malformed()
    challenge: str = given[0]
    identifier = given[1]
    client: bytes
    data: bytes
    signature: bytes
    try:
        client, data, signature = (passkeys.decode(text) for text in given[2:])
        user_handle = passkeys.decode(handle) if handle else None
        passkeys.decode(identifier)
    except ValueError:
        return _passkey_malformed()
    from_internet = _from_internet()
    claimed_at = time.monotonic()
    if from_internet:
        closed_for = claim_internet_attempt(claimed_at)
        if closed_for:
            _say_closed(closed_for)
            return _closed_answer(closed_for)
    count = count_of(request.remote_addr)
    wait = claim_attempt(count)
    if wait:
        # Turned away without being looked at: not one more wrong one.
        note_internet_success(claimed_at)
        return _wait_answer(wait)
    if not passkeys.take_sign_in(challenge):
        logger.warning(
            "Access key refused from %s: what it answered was not asked for, "
            "or is too old",
            request.remote_addr,
        )
        journal.note("passkey_refused", request.remote_addr)
        return _refuse(
            "passkey_sign_in_expired",
            "Sign-In Expired",
            "This sign-in took too long, or was already used. Start again.",
            409,
        )

    def check(key: Mapping[str, Any]) -> int:
        return webauthn.asserted(
            key,
            client,
            data,
            signature,
            challenge,
            passkeys.origins(),
            passkeys.rp_id() or "",
        )

    try:
        mark = passkeys.signed_with(identifier, user_handle, check)
    except passkeys.Refused as error:
        if error.code != "passkey_copied":
            return _refuse_the_key(error.code)
        logger.warning(
            "The counter of an access key went backwards: a copy may exist (from %s)",
            request.remote_addr,
        )
        journal.note("passkey_copied", request.remote_addr)
        return _refuse(
            "passkey_copied",
            "Access Key Copied",
            "The counter of this access key went backwards: there may be a copy of it. "
            "Sign in another way, remove it in Settings and register it "
            "again.",
            401,
        )
    except webauthn.Refused as error:
        # A user that was not checked too: that is seen before the
        # signature is, and told apart it would say the key is kept.
        return _refuse_the_key(error.code)
    note_success(count)
    note_internet_success(claimed_at)
    _use_the_key_that_is_kept()
    if not from_internet:
        # The owner's own slips, or a guesser sent away by the owner's
        # return. Not from the Internet: a key says nothing of who guessed.
        _count_wrong_codes(to=0)
    logger.warning("Signed in with an access key from %s", request.remote_addr)
    journal.note("passkey_signed_in", request.remote_addr)
    return _sign_in(current, with_key=mark, tried=journal.since_the_visit_before())


@auth_api.route("/journal", methods=["GET"])
def sign_ins() -> Response:
    """The last sign-ins and attempts, for who is signed in."""
    shut = _shut()
    if shut is not None:
        return shut
    if not is_signed_in():
        body = refusal("/api/auth-journal", session) or {}
        return make_response(jsonify(body), status_of(body))
    tried = journal.since_the_visit_before()
    return jsonify(
        {
            "entries": journal.entries(),
            "wrong_since_last_visit": tried["wrong_passwords"],
            "wrong_codes_since_last_visit": tried["wrong_codes"],
            "wrong_since_last_visit_or_more": tried["or_more"],
        }
    )
