"""What HAP-python takes from orjson, done by Python itself.

What orjson is given can have it write past its memory, take one key for
another, or read memory given back (CVE-2026-111182, 111186, 111189 and
120506), and up to 3.13.0, its last version so far, nothing puts that right.

This file is Meepearl's own: it is not in HAP-python.
"""

import json
from typing import Any

OPT_SORT_KEYS = 1


def dumps(what: Any, option: int = 0) -> bytes:
    return json.dumps(
        what,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
        sort_keys=bool(option & OPT_SORT_KEYS),
    ).encode()


def loads(said: Any) -> Any:
    read = json.loads(said)
    # What could not be written back is refused, as orjson does: half of a
    # character, or no number. Kept, no telephone would be told of anything
    # after it.
    dumps(read)
    return read
