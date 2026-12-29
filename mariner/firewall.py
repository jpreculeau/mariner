"""Meepearl's firewall: the text of the nftables table, from the settings.

Only this table is Meepearl's. From the addresses Meepearl takes for local
(see mariner.local_networks) everything is accepted, as before; from any
other address, Meepearl's HTTPS port alone.

What is written into the table is read by ``ipaddress`` or is an ``int``,
never a settings string as it stands: nothing the settings hold can add to
the syntax of nft. The firewall may be stricter than Meepearl, never looser:
the network this computer has an address in over IPv6, which Meepearl takes
for local, is left out.

    python -m mariner.firewall rules
    python -m mariner.firewall local ADDRESS [ADDRESS ...]
    python -m mariner.firewall check
    python -m mariner.firewall page

``page`` prints one line, the scheme and the port a browser on the local
network is given: ``https PORT`` when Meepearl serves its page over HTTPS,
``http PORT`` when it does not, from the getters the server itself uses.

``check`` exits 0 when every entry of ``[internet] local_networks`` and
``not_local`` is read as an address or a network, and otherwise 1, naming
each one that is not (the getters leave such entries out without a word).
"""

import ipaddress
import sys
from typing import Iterable, List, Optional, Sequence, Tuple, Union

from mariner import config, local_networks

_Network = Union[ipaddress.IPv4Network, ipaddress.IPv6Network]
_Address = Union[ipaddress.IPv4Address, ipaddress.IPv6Address]
_Sets = Tuple[List[_Network], List[_Network], List[_Network], List[_Network]]

_USAGE = (
    "usage: python -m mariner.firewall "
    "(rules | check | page | local ADDRESS [ADDRESS ...])"
)

_HEADER = (
    "# Meepearl's firewall, made from Meepearl's settings by",
    "# /usr/lib/mariner3d/firewall-load. Only this table is Meepearl's.",
    "# From addresses Meepearl takes for local: everything, as before.",
    "# From any other address: Meepearl's HTTPS port alone.",
    "table inet mariner3d",
    "delete table inet mariner3d",
    "table inet mariner3d {",
)
_ICMPV6 = (
    "\t\ticmpv6 type { nd-neighbor-solicit, nd-neighbor-advert, "
    "nd-router-advert } ip6 hoplimit 255 accept"
)
_CHAINS: Tuple[str, ...] = (
    "",
    "\tchain input {",
    "\t\ttype filter hook input priority filter; policy accept;",
    '\t\tiif "lo" accept',
    "\t\tct state established,related accept",
    "\t\t# IPv6 needs these from the router, even from a global address;",
    "\t\t# hop limit 255 means they come from this very link.",
    _ICMPV6,
    "\t\t# A computer asking for its address has none yet.",
    "\t\tip saddr 0.0.0.0 udp dport 67 accept",
    "\t\tip saddr @not_local_v4 goto from_outside",
    "\t\tip6 saddr @not_local_v6 goto from_outside",
    "\t\tip saddr @local_v4 accept",
    "\t\tip6 saddr @local_v6 accept",
    "\t\tgoto from_outside",
    "\t}",
    "\tchain from_outside {",
    "\t\t# [https] port",
)
_REFUSED = (
    "\t\t# Refused with an answer, so that a computer at home that came by",
    "\t\t# another address than its local one tries that one at once.",
    "\t\tmeta l4proto tcp counter reject with tcp reset",
    "\t\tcounter reject with icmpx admin-prohibited",
)


def _read(given: Iterable[str]) -> List[_Network]:
    found: List[_Network] = []
    for one in given:
        try:
            found.append(ipaddress.ip_network(one, strict=False))
        except ValueError:
            continue
    return found


def _collapsed(networks: Iterable[_Network], version: int) -> List[_Network]:
    these = [network for network in networks if network.version == version]
    return sorted(ipaddress.collapse_addresses(these))  # type: ignore


def _sets() -> _Sets:
    """local_v4, local_v6, not_local_v4, not_local_v6, as networks."""
    local = list(local_networks.LOCAL) + _read(config.get_local_networks())
    not_local = _read(config.get_not_local())
    return (
        _collapsed(local, 4),
        _collapsed(local, 6),
        _collapsed(not_local, 4),
        _collapsed(not_local, 6),
    )


def _set(name: str, kind: str, networks: Sequence[_Network]) -> List[str]:
    lines = [
        f"\tset {name} {{",
        f"\t\ttype {kind}; flags interval; auto-merge;",
    ]
    if networks:
        lines.append(f"\t\telements = {{ {', '.join(map(str, networks))} }}")
    return lines + ["\t}"]


def rules() -> str:
    """The table, as nft reads it. Raises what the settings raise."""
    port = int(config.get_https_port())
    local_v4, local_v6, not_local_v4, not_local_v6 = _sets()
    lines = list(_HEADER)
    lines.append("\t# Always local, plus [internet] local_networks.")
    lines += _set("local_v4", "ipv4_addr", local_v4)
    lines += _set("local_v6", "ipv6_addr", local_v6)
    lines.append("\t# [internet] not_local: never local, whatever they look like.")
    lines += _set("not_local_v4", "ipv4_addr", not_local_v4)
    lines += _set("not_local_v6", "ipv6_addr", not_local_v6)
    lines += _CHAINS
    lines += [f"\t\ttcp dport {port} accept", *_REFUSED, "\t}", "}"]
    return "\n".join(lines) + "\n"


def _address(given: str) -> Optional[_Address]:
    try:
        read = ipaddress.ip_address(given.split("%", 1)[0])
    except (ValueError, AttributeError):
        return None
    if isinstance(read, ipaddress.IPv6Address) and read.ipv4_mapped is not None:
        return read.ipv4_mapped
    return read


def opens(address: str) -> bool:
    """Whether the table accepts everything from *address*."""
    read = _address(address)
    if read is None:
        return False
    local_v4, local_v6, not_local_v4, not_local_v6 = _sets()
    not_local, local = (
        (not_local_v4, local_v4) if read.version == 4 else (not_local_v6, local_v6)
    )
    if any(read in network for network in not_local):  # type: ignore
        return False
    return any(read in network for network in local)  # type: ignore


def unreadable() -> List[str]:
    """The entries of the two lists as written that are not read, as text.

    One line each, from ``repr``: what the owner wrote cannot add a line,
    nor a control character, to what is printed.
    """
    found: List[str] = []
    internet = config._internet()
    for name in ("local_networks", "not_local"):
        if name not in internet:
            continue
        given = internet[name]
        if not isinstance(given, list):
            found.append(f"[internet] {name}: {given!r} (a list is needed)")
            continue
        found += [
            f"[internet] {name}: {one!r}"
            for one in given
            if not config._is_a_network(one)
        ]
    return found


def https_port_clashes() -> bool:
    """Whether HTTPS is on but its port is the [http] port: the page is then
    served in the clear on that port, and no HTTPS at all."""
    return (
        config.get_https_enabled() and config.get_https_port() == config.get_http_port()
    )


def page() -> str:
    """``https PORT`` or ``http PORT``: how a browser on the network is
    given the page. Raises what the settings raise.

    Known limit: with HTTPS on, but no certificate Meepearl can make and keep,
    the server serves the page without HTTPS while this gives the https
    address; the log of the service says so.
    """
    if config.get_https_enabled() and not https_port_clashes():
        return f"https {int(config.get_https_port())}"
    return f"http {int(config.get_http_port())}"


def main(argv: Sequence[str]) -> int:
    args = list(argv)
    if args == ["page"]:
        try:
            line = page()
        except Exception as problem:
            print(f"Meepearl's settings cannot be read: {problem}", file=sys.stderr)
            return 1
        print(line)
        return 0
    if args == ["rules"]:
        try:
            text = rules()
        except Exception as problem:
            print(f"Meepearl's settings cannot be read: {problem}", file=sys.stderr)
            return 1
        sys.stdout.write(text)
        return 0
    if args == ["check"]:
        try:
            found = unreadable()
        except Exception as problem:
            print(f"Meepearl's settings cannot be read: {problem}", file=sys.stderr)
            return 1
        for line in found:
            print(line, file=sys.stderr)
        return 1 if found else 0
    if args[:1] == ["local"]:
        try:
            return 0 if args[1:] and all(opens(one) for one in args[1:]) else 1
        except Exception as problem:
            print(f"Meepearl's settings cannot be read: {problem}", file=sys.stderr)
            return 1
    print(_USAGE, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
