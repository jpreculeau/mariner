"""What Meepearl remembers of who signed in, and who tried.

For its owner to see, in the page's settings, that somebody has been at
the door: the last sign-ins, the wrong passwords and the access keys
refused, the changes made to the password, the one-time code and the
access keys, with when and where from. Never what was typed.

Kept with the rest of what Meepearl keeps, the latest only. Where it
cannot be written, it is remembered until the next start.
"""

import json
import logging
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

from mariner.server import provenance, state

logger: logging.Logger = logging.getLogger(__name__)

KEPT_AS = "sign-ins"
KEPT = 50
_WRONG = "wrong_password"
# How many wrong passwords, sent from where the owner then signs in and
# within this long before, are taken for the owner's own.
OWN_SLIPS = 3
_SLIPS_WITHIN_SECS = 300
# What a stranger can have noted as often as wished: kept apart from what
# the owner looks for, so that it pushes none of it out.
_NOISE: Tuple[str, str, str] = (_WRONG, "sign_in_closed", "passkey_refused")
# What can be noted. The page words each of them.
WHATS = (
    "signed_in",
    "wrong_password",
    "wrong_code",
    "code_locked",
    "sign_in_closed",
    "password_chosen",
    "password_changed",
    "code_set",
    "code_removed",
    "passkey_added",
    "passkey_removed",
    "passkey_signed_in",
    "passkey_refused",
    "passkey_copied",
    "app_key_given",
    "app_key_removed",
    "passkeys_only_on",
    "passkeys_only_off",
    # Noted by the commands of a terminal (``meepearl reset-password``...).
    "password_reset_cli",
    "code_reset_cli",
    "passkeys_reset_cli",
)

_lock = threading.Lock()
# What is remembered, the oldest first; None until read. What a stranger can
# have noted at will apart from the rest: sent by the hundred, they
# must not push out the sign-in or the change an owner looks for.
_events: Optional[List[Dict[str, Any]]] = None
_wrong: List[Dict[str, Any]] = []
_said_unkept = False
# Set while the file could not be read at the first look: what is noted
# meanwhile stays in memory, and nothing is written over what the file
# holds, until it can be read and what was noted is put after it.
_unread = False
# What was noted while the file, read before, could not be looked at: held
# in memory and not written, then put after what the file holds at the
# next look that works, in case it was changed beside Meepearl meanwhile.
_waiting: List[Dict[str, Any]] = []
# Which file that was, as this process last read or wrote it (see
# ``state.version``): another that changes it is read again.
_known: Optional[Tuple[int, int]] = None


def forget() -> None:
    global _events, _wrong, _said_unkept, _known, _unread
    with _lock:
        _unread = False
        del _waiting[:]
        _events = None
        _known = None
        _wrong = []
        _said_unkept = False


def _is_one(entry: object) -> bool:
    return (
        isinstance(entry, dict)
        and isinstance(entry.get("at"), int)
        and entry.get("what") in WHATS
        and isinstance(entry.get("from"), str)
        and isinstance(entry.get("internet"), bool)
        and isinstance(entry.get("count", 1), int)
        and isinstance(entry.get("n", 0), int)
    )


def _read() -> bool:
    """Read what is kept, and again when the file was changed beside
    Meepearl (by a command in a terminal, say). Called with the lock held.

    A file gone, or garbage, is an empty journal, as at the start: nothing
    is written back of what was remembered. An error when looking at the
    file or reading it (not absence) is no change: what is remembered stays,
    and the file is looked at again next time. Where that is so at the very
    first look, nothing is known of what the file holds: what is noted
    stays in memory, nothing is written, and at the first reading that
    works what was noted comes after what the file holds.

    Tells whether the file could be looked at: where it could not, what
    is remembered may be behind it, and must not be written over it.
    """
    global _events, _wrong, _known, _unread
    try:
        seen = state.version(KEPT_AS)
    except OSError:
        # Not told which file this is: what is remembered stays as it is,
        # and what was noted while the file was unread is not put after
        # what a look that told nothing found.
        if _events is not None:
            return False
        seen = None
    if _events is not None and not _unread and not _waiting and seen == _known:
        return True
    try:
        kept = json.loads(state.read(KEPT_AS) or b"[]")
    except ValueError:
        kept = []
    except OSError as error:
        if _events is None:
            logger.warning(
                "The journal of sign-ins cannot be read just now (%s): what "
                "is noted is remembered, and written once it can be read",
                error,
            )
            _events = []
            _wrong = []
            _known = None
            _unread = True
        return False
    # Looked at before reading: a change made meanwhile is read next time.
    _known = seen
    found = (
        [entry for entry in kept if _is_one(entry)] if isinstance(kept, list) else []
    )
    noted = sorted(((_events or []) + _wrong), key=lambda entry: entry.get("n", 0))
    if _unread:
        # What the file holds first, then what was noted meanwhile, in
        # the places that follow.
        latest = max([entry.get("n", 0) for entry in found] or [0])
        for place, entry in enumerate(noted, start=latest + 1):
            entry["n"] = place
        found = found + noted
        _unread = False
    elif _waiting:
        # The same for what was noted while a file read before could not
        # be looked at; it waits until it is written (see ``note``).
        latest = max([entry.get("n", 0) for entry in found] or [0])
        for place, entry in enumerate(_waiting, start=latest + 1):
            entry["n"] = place
        found = found + _waiting
    _wrong = [entry for entry in found if entry["what"] in _NOISE][-KEPT:]
    _events = [entry for entry in found if entry["what"] not in _NOISE][-KEPT:]
    if _waiting:
        # Written now that the file was looked at, whoever asked: a
        # restart before the next note would lose it otherwise.
        try:
            held = sorted(_events + _wrong, key=lambda one: one.get("n", 0))
            state.write(KEPT_AS, json.dumps(held).encode("ascii"))
            del _waiting[:]
            try:
                _known = state.version(KEPT_AS)
            except OSError:
                _known = None
        except OSError:
            # It goes on waiting.
            pass
    return True


def _all() -> List[Dict[str, Any]]:
    """Both, in the order they came. Called with the lock held."""
    _read()
    return sorted((_events or []) + _wrong, key=lambda entry: entry.get("n", 0))


def note(what: str, address: object, now: Optional[float] = None) -> None:
    """Remember that *what* happened, from *address*."""
    global _said_unkept, _known
    entry: Dict[str, Any] = {
        "at": int(time.time() if now is None else now),
        "what": what,
        "from": provenance.shown(address),
        "internet": not provenance.is_local(address),
    }
    with _lock:
        looked = _read()
        events = _events
        assert events is not None
        # Where the file could not be looked at, or something waits to be
        # written, the entry is a line of its own: it may be renumbered.
        apart = _unread or not looked or bool(_waiting)
        # Its place among the others: two can come within one second.
        latest = max([one.get("n", 0) for one in events + _wrong] or [0])
        entry["n"] = latest + 1
        if what not in _NOISE:
            events.append(entry)
            del events[:-KEPT]
        elif (
            not apart
            and _wrong
            and _wrong[-1]["what"] == what
            and _wrong[-1]["from"] == entry["from"]
            and _wrong[-1].get("n", 0) == latest
        ):
            # One after the other from one place, with nothing between:
            # one line, with how many.
            _wrong[-1]["count"] = _wrong[-1].get("count", 1) + 1
            _wrong[-1]["at"] = entry["at"]
            _wrong[-1]["n"] = entry["n"]
        else:
            _wrong.append(entry)
            del _wrong[:-KEPT]
        if _unread:
            # The file has not been read: what it holds is not written over.
            return
        if not looked:
            # Nor where it was read before and cannot be looked at now.
            _waiting.append(entry)
            del _waiting[: -2 * KEPT]
            return
        try:
            # As remembered here, with the entry just put in: read at the
            # top, and not again before it is written.
            held = sorted(events + _wrong, key=lambda one: one.get("n", 0))
            state.write(KEPT_AS, json.dumps(held).encode("ascii"))
            del _waiting[:]
            # Another process may replace the file between the check and
            # the write above: its line is then lost. Accepted.
            try:
                _known = state.version(KEPT_AS)
            except OSError:
                # Read again next time, which finds what was just written.
                _known = None
        except OSError as error:
            if _waiting:
                # Read again next time: this one waits with the others.
                _waiting.append(entry)
                del _waiting[: -2 * KEPT]
            if not _said_unkept:
                _said_unkept = True
                logger.warning(
                    "The journal of sign-ins could not be kept (%s): it is "
                    "remembered until Meepearl next starts",
                    error,
                )


def entries_with_their_place() -> List[Dict[str, Any]]:
    """What is remembered, the latest first, each with its place (``n``)."""
    with _lock:
        return [dict(entry) for entry in reversed(_all())]


def entries() -> List[Dict[str, Any]]:
    """What is remembered, the latest first."""
    return [
        {name: value for name, value in entry.items() if name != "n"}
        for entry in entries_with_their_place()
    ]


def since_the_visit_before() -> Dict[str, Any]:
    """What was tried between the last sign-in and the one before it,
    while the owner was away: wrong passwords, and wrong one-time codes
    sent with the right password, which say that the password is known.

    Not the owner's own slips of the finger: a few wrong passwords from
    the same place in the minutes before that last sign-in. A few, and
    minutes: behind a router that shows one address for everybody,
    strangers come from the same place as the owner. And never a wrong
    code, which is no slip to pass over. ``or_more`` says that the wrong
    passwords counted are all that is remembered, of more that were sent.
    """
    with _lock:
        _read()
        full = len(_wrong) >= KEPT
        oldest = _wrong[0].get("n", 0) if _wrong else None
    reached_the_oldest = False
    listed = entries_with_their_place()
    passwords = codes = 0
    within = False
    where: Optional[str] = None
    signed_at = 0
    slips_left = OWN_SLIPS
    for entry in listed:
        what = entry["what"]
        if what in ("signed_in", "password_chosen", "passkey_signed_in"):
            if within:
                break
            within = True
            where = entry["from"]
            signed_at = entry["at"]
            continue
        if within and what in _NOISE and entry.get("n") == oldest:
            reached_the_oldest = True
        if not within:
            continue
        if what not in (_WRONG, "wrong_code"):
            continue
        many = entry.get("count", 1)
        if what != _WRONG:
            slips_left = 0
            codes += many
            continue
        if (
            slips_left
            and entry["from"] == where
            and signed_at - entry["at"] <= _SLIPS_WITHIN_SECS
        ):
            passed_over = min(slips_left, many)
            slips_left -= passed_over
            many -= passed_over
        else:
            slips_left = 0
        passwords += many
    return {
        "wrong_passwords": passwords,
        "wrong_codes": codes,
        "or_more": full and reached_the_oldest,
    }
