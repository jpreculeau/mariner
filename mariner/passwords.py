"""Hashing Meepearl's password, and nothing else.

Apart from the server so that the commands which set or clear the
password can be run without loading it: run by an administrator, the
server would make its folders as that account, where the service would
then refuse them.
"""

import hashlib
import hmac
import os
import re
import secrets
import threading
from typing import (
    Any,
    Dict,
    FrozenSet,
    Mapping,
    Optional,
    Pattern,
    Tuple,
)

# Long enough to stand being guessed at from the Internet, and nothing
# asked of what it is made of: a few words do. One chosen before, when
# eight were asked for, still opens.
MIN_LENGTH = 14
# Hashing is paid for by Meepearl, for whoever sends one.
MAX_LENGTH = 1024

# One of the costs OWASP advises for a password: 1.3 seconds and 32 MB on a
# Pi Zero 2 W, the smallest board looked at. Kept with each hash, so that it
# can be raised without locking out whoever set a password before.
SCRYPT_N: int = 2**15
SCRYPT_R = 8
SCRYPT_P = 3
# So many at once, the others wait: a small board has not the memory for more.
_hashing: threading.Semaphore = threading.BoundedSemaphore(2)
HASH_BYTES = 32

# The name of the file the hash is kept in, in the state directory.
KEPT_AS = "password"

# What everybody tries first, in the languages of the page. Not a judge of
# passwords: only the handful that are no password at all, and what is made
# of them in the way that comes to mind first (see _is_easy).
_TOO_COMMON: FrozenSet[str] = frozenset(
    """
    password password1 password123 passw0rd 12345678 123456789 1234567890
    11111111 00000000 87654321 qwertyui qwertyuiop qwerty123 azertyui
    azertyuiop azerty123 iloveyou letmein123 admin123 administrator
    motdepasse motdepasse1 mariner mariner1 mariner123 mariner2 printer123
    meepearl meepearl1 meepearl123 meepearl2
    imprimante changeme welcome1 raspberry raspberrypi
    passwordpassword password123456 12345678901234 123456789012345
    1234567890123456 01234567890123 qwertyuiopasdfgh azertyuiopqsdfgh
    motdepassemotdepasse raspberryraspberry marinermariner meepearlmeepearl
    """.split()
    + [
        "mariner mariner",
        "meepearl meepearl",
        "correct horse battery staple",
        "correcthorsebatterystaple",
    ]
)


# The words such passwords are made of.
_EASY_WORDS: Tuple[str, ...] = tuple("""
    password passw0rd passwort motdepasse contrasena qwerty azerty qwertz
    iloveyou jetaime letmein changeme welcome bienvenue bonjour administrator
    administrateur admin mariner meepearl printer imprimante imprimante3d
    raspberrypi raspberry elegoo saturn sunshine soleil princess princesse
    football dragon monkey superman batman pokemon starwars chocolat
    doudou loulou chouchou
    """.split())
_WORDS: Pattern[str] = re.compile("|".join(sorted(_EASY_WORDS, key=len, reverse=True)))
_MADE_OF_WORDS: Pattern[str] = re.compile(rf"\d*(?:(?:{_WORDS.pattern})\d*)+")
# Rows of keys and of letters, followed one way or the other, and over again.
_ROWS: Tuple[str, ...] = (
    "1234567890",
    "abcdefghijklmnopqrstuvwxyz",
    "qwertyuiopasdfghjklzxcvbnm",
    "azertyuiopqsdfghjklmwxcvbn",
    "qwertzuiopasdfghjklyxcvbnm",
    "1qaz2wsx3edc4rfv5tgb6yhn7ujm",
)
# A word and this many digits is a word and a date, or 123456.
_FEW_DIGITS = 8


def _follows_a_row(text: str) -> bool:
    times = len(text) // 10 + 2
    return any(text in one * times or text in one[::-1] * times for one in _ROWS)


def _is_easy(password: str) -> bool:
    """Whether *password* is made of what is tried first.

    A few keys over and over; a row of keys; one or two of the usual words,
    however often, with a few digits around. Signs and spaces between change
    nothing to it.
    """
    if len(set(password.lower())) < 5:
        return True
    bare = "".join(one for one in password.lower() if one.isalnum())
    if any(
        len(bare) >= 2 * size and bare == (bare[:size] * len(bare))[: len(bare)]
        for size in (1, 2, 3, 4)
    ):
        return True
    # Fewer letters than this follow one another by chance.
    if len(bare) > 4 and _follows_a_row(bare):
        return True
    # 123456 and the like count for nothing.
    digits = sum(
        len(run) for run in re.findall("[0-9]+", bare) if not _follows_a_row(run)
    )
    if digits > _FEW_DIGITS:
        return False
    letters = bare.strip("0123456789")
    return (len(bare) > 6 and len(letters) > 2 and _follows_a_row(letters)) or (
        _MADE_OF_WORDS.fullmatch(bare) is not None
        and len(set(_WORDS.findall(bare))) <= 2
    )


class PasswordNotAllowed(ValueError):
    def __init__(self, code: str, description: str) -> None:
        super().__init__(description)
        self.code = code
        self.description = description


def scrypt(password: str, salt: bytes, n: int, r: int, p: int) -> bytes:
    with _hashing:
        return hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=n,
            r=r,
            p=p,
            dklen=HASH_BYTES,
            maxmem=256 * n * r,
        )


def record_for(password: str) -> Dict[str, Any]:
    """What is kept of *password*; PasswordNotAllowed if it is not one."""
    try:
        password.encode("utf-8")
    except UnicodeError:
        # Half of a pair of characters: nothing a keyboard types.
        raise PasswordNotAllowed(
            "password_not_text", "This password contains something that is not text."
        )
    if len(password) < MIN_LENGTH:
        raise PasswordNotAllowed(
            "password_too_short",
            f"A password must have at least {MIN_LENGTH} characters.",
        )
    if len(password) > MAX_LENGTH:
        raise PasswordNotAllowed(
            "password_too_long",
            f"A password can have at most {MAX_LENGTH} characters.",
        )
    if password.lower() in _TOO_COMMON or _is_easy(password):
        raise PasswordNotAllowed(
            "password_too_common",
            "This password is among the first anyone would try. Choose another.",
        )
    # What tells this password from every other: sessions hold it, and end
    # when it changes.
    return _hashed(password, secrets.token_hex(8))


def _hashed(password: str, generation: str) -> Dict[str, Any]:
    salt = secrets.token_bytes(16)
    return {
        "scheme": "scrypt",
        "n": SCRYPT_N,
        "r": SCRYPT_R,
        "p": SCRYPT_P,
        "salt": salt.hex(),
        "hash": scrypt(password, salt, SCRYPT_N, SCRYPT_R, SCRYPT_P).hex(),
        "generation": generation,
    }


def raised(record: Mapping[str, Any], password: str) -> Optional[Dict[str, Any]]:
    """*record* made again at today's cost; None if it costs that already.

    For *password*, just found to be the one it was made from. It stays the
    same password: nobody is signed out.
    """
    cost, generation = _cost(record), record.get("generation")
    if cost is None or not isinstance(generation, str):
        return None
    n, r, p = cost
    if n * r * p >= SCRYPT_N * SCRYPT_R * SCRYPT_P:
        return None
    return _hashed(password, generation)


def _cost(record: Mapping[str, Any]) -> Optional[Tuple[int, int, int]]:
    n, r, p = record.get("n"), record.get("r"), record.get("p")
    for value in (n, r, p):
        if not isinstance(value, int) or isinstance(value, bool) or value < 1:
            return None
    # Within what Meepearl would ever have written: a record is not
    # trusted to say how much memory to take.
    if n & (n - 1) or n > 2**17 or r > 16 or p > 4:  # type: ignore[operator]
        return None
    return n, r, p  # type: ignore[return-value]


def matches(record: Optional[Mapping[str, Any]], candidate: str) -> bool:
    """Whether *candidate* is the password *record* was made from."""
    if record is None or record.get("scheme") != "scrypt":
        return False
    if not candidate or len(candidate) > MAX_LENGTH:
        return False
    cost = _cost(record)
    try:
        salt = bytes.fromhex(str(record.get("salt", "")))
        expected = bytes.fromhex(str(record.get("hash", "")))
    except ValueError:
        return False
    if cost is None or not salt or len(expected) != HASH_BYTES:
        return False
    return hmac.compare_digest(scrypt(candidate, salt, *cost), expected)


def kept_path(state_directory: str) -> str:
    return os.path.join(os.path.expanduser(state_directory), KEPT_AS)
