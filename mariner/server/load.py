"""Holding when strangers lean on the door.

Reached from the Internet, Meepearl is spoken to by whoever finds it. It
cannot be kept from being leaned on; it can be kept from falling, and its
owner from being shut out at home:

- the Internet holds only part of the connections Meepearl takes at once,
  and one address of it a small share: the local network finds room
  whatever comes from there;
- one address, and the Internet as a whole, open only so many new
  connections in a while: each one over HTTPS costs the computer work;
- a connection from the Internet that asks nothing is not kept, and one
  that has been answered is not kept idle for long;
- a reader that reads nothing does not hold what serves it, and one from
  the Internet has only a few requests answered of those it sends at once.

Addresses of the local network (see ``mariner.server.provenance``) are
under one of these alone: one device holds only part of the connections,
so that a single one gone wrong does not keep the others out. This very
computer is under none. Nothing here knows of the web server: the
figures, and who comes in.
"""

import time
from typing import Dict, Iterable, List, Optional

from mariner.server import provenance

# Connections held at once: from the whole Internet, well under half of
# what Meepearl takes (``mariner.server.CONNECTION_LIMIT``), and from one
# address of it (a browser opens six).
FROM_INTERNET = 24
PER_ADDRESS = 8
# From one device of the local network: with all of the Internet's, it
# still leaves room for another. Several browsers may be on it, or a relay
# that speaks for all of the house.
PER_LOCAL_ADDRESS = 36
# New connections within this long.
KNOCKS_WITHIN_SECS = 10.0
KNOCKS_PER_ADDRESS = 30
KNOCKS_FROM_INTERNET = 150
# How long a connection from the Internet has to ask for something, and
# how long it is kept once answered with nothing more asked.
FIRST_REQUEST_SECS = 10.0
IDLE_SECS = 30.0
# How long what was asked for can go unread, not a byte of it, before
# its reader is taken for gone: on the local network, and from the
# Internet, where what waits on a reader is one of the few threads Meepearl
# answers with.
STALLED_SECS = 60.0
STALLED_FROM_INTERNET_SECS = 3.0
# How many requests one connection from the Internet has answered of those
# it sent in one go; it is closed after them. A browser sends one at a
# time. A packet can hold a hundred, each for the largest thing Meepearl
# serves, from a reader that then reads nothing.
ASKED_AT_ONCE = 4


class Door:
    """Who comes in. One for all the ports Meepearl listens on."""

    def __init__(self) -> None:
        # When each address of the Internet last knocked, and was let in.
        self._knocks: Dict[str, List[float]] = {}

    def remembered(self) -> int:
        return len(self._knocks)

    def _forget_the_old(self, now: float) -> None:
        since = now - KNOCKS_WITHIN_SECS
        for address in list(self._knocks):
            recent = [at for at in self._knocks[address] if at > since]
            if recent:
                self._knocks[address] = recent
            else:
                del self._knocks[address]

    def admits(
        self, address: object, held: Iterable[object], now: Optional[float] = None
    ) -> bool:
        """Whether a new connection from *address* comes in.

        *held*: where the connections open at this moment come from.
        """
        if provenance.is_local(address):
            return provenance.is_this_computer(address) or (
                sum(1 for one in held if one == address) < PER_LOCAL_ADDRESS
            )
        moment = time.monotonic() if now is None else now
        name = provenance.place_of(address)
        outside = [
            provenance.place_of(one) for one in held if not provenance.is_local(one)
        ]
        if len(outside) >= FROM_INTERNET or outside.count(name) >= PER_ADDRESS:
            return False
        self._forget_the_old(moment)
        if len(self._knocks.get(name, ())) >= KNOCKS_PER_ADDRESS:
            return False
        if sum(len(knocks) for knocks in self._knocks.values()) >= (
            KNOCKS_FROM_INTERNET
        ):
            return False
        self._knocks.setdefault(name, []).append(moment)
        return True


def stalled_after(address: object) -> float:
    """How long a reader at *address* may take nothing of what waits."""
    return STALLED_SECS if provenance.is_local(address) else STALLED_FROM_INTERNET_SECS


def outstayed(
    address: object, asked: bool, opened_at: float, last_at: float, now: float
) -> bool:
    """Whether a connection that is asking nothing has been kept long enough.

    *asked*: whether it ever asked for something whole. *opened_at*,
    *last_at*: when it was opened, and when something last went through.
    """
    if provenance.is_local(address):
        return False
    if not asked:
        return now - opened_at > FIRST_REQUEST_SECS
    return now - last_at > IDLE_SECS
