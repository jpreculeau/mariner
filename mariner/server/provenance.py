"""Where a request comes from: the local network, or the Internet.

Once a port of the router is forwarded to it, Meepearl is spoken to by
anyone. Some of what it does is then kept for the local network:

- slicers (UVtools, SDCP) give no password and never will: what serves
  them is answered on the local network alone;
- stopping or restarting the computer, unless the owner allows it;
- the diagnostic report, which says what the printer and the computer are;
- the backup of the settings, and putting them back;
- letting applications made for OctoPrint in, which serve at home alone;
- the link to Home Assistant and the setting up of cameras, which have
  Meepearl speak to another device.

What is local: this computer itself, the private ranges of a home or an
office, and over IPv6 the network this computer has an address in. Not
100.64.0.0/10: a VPN of the Tailscale kind gives such addresses, and so
does a provider that shares one address among its customers, whose
neighbours would then be at home here. Whoever uses such a VPN adds it.
The configuration can add networks, and take addresses out: a router
that passes connections on under its own address, or a tunnel that ends
on this very computer, makes everything look local.
An address that cannot be read is not local: in doubt, the stricter rule.
"""

import ipaddress
import socket
import time
from typing import Dict, List, Optional, Tuple, Union

from mariner import config, local_networks
from mariner.server import origin

_Network = Union[ipaddress.IPv4Network, ipaddress.IPv6Network]
_Address = Union[ipaddress.IPv4Address, ipaddress.IPv6Address]

LOCAL: Tuple[_Network, ...] = local_networks.LOCAL

# What serves slicers: see mariner.server.providers.
_FOR_SLICERS: str = origin.SLICER_PREFIX.rstrip("/")
_HOST_COMMANDS = "/api/host/"
_DIAGNOSTICS = "/api/diagnostics"
_BACKUP = "/api/backup"
_HOME_ASSISTANT = "/api/home_assistant"
_CAMERAS = "/api/cameras/settings"
_MQTT = "/api/mqtt"
_HOMEKIT = "/api/homekit"
_APPS = "/api/apps"
_PLATE = "/api/plate"
_ROBOTS = "/api/robots"

# A home's prefix changes now and then: asked again after this long.
_OWN_KEPT_SECS = 60.0
_own: Tuple[float, List[str]] = (0.0, [])


def _own_ipv6() -> List[str]:
    """The address of this computer over IPv6, when it has one."""
    global _own
    asked, found = _own
    now = time.monotonic()
    if asked and now - asked < _OWN_KEPT_SECS:
        return found
    found = []
    try:
        # Nothing is sent: asking where it would go from tells the
        # address the network knows this computer by.
        with socket.socket(socket.AF_INET6, socket.SOCK_DGRAM) as probe:
            probe.connect(("2001:db8::1", 9))
            found.append(str(probe.getsockname()[0]))
    except OSError:
        pass
    _own = (now, found)
    return found


def _read(address: object) -> Optional[_Address]:
    if not isinstance(address, str):
        return None
    try:
        # "fe80::1%eth0": the part after "%" names the interface.
        read = ipaddress.ip_address(address.split("%", 1)[0])
    except ValueError:
        return None
    if isinstance(read, ipaddress.IPv6Address) and read.ipv4_mapped is not None:
        return read.ipv4_mapped
    return read


def shown(address: object) -> str:
    """*address* as it can be shown: itself if it is one, and nothing a
    peer or a header could have put in its place."""
    read = _read(address)
    return "unknown" if read is None else str(read)


def place_of(address: object) -> str:
    """What stands for *address* where addresses are counted: itself, or
    over IPv6 its network, of which whoever has one has billions."""
    read = _read(address)
    if read is None:
        return "unknown"
    if read.version == 6:
        return str(ipaddress.ip_network(f"{read}/64", strict=False))
    return str(read)


def no_room_for(address: str, held: List[str], at_most: int, of_one: int) -> bool:
    """Whether one more connection, from *address*, is too many beside those
    *held*: *at_most* in all, *of_one* from one place."""
    place = place_of(address)
    return len(held) >= at_most or [place_of(one) for one in held].count(place) >= (
        of_one
    )


def _networks(given: List[str]) -> List[_Network]:
    found = []
    for one in given:
        try:
            found.append(ipaddress.ip_network(one, strict=False))
        except ValueError:
            continue
    return found


def _within(address: _Address, networks: List[_Network]) -> bool:
    return any(
        address.version == network.version and address in network
        for network in networks
    )


def is_local(address: object) -> bool:
    """Whether *address*, where a request came from, is on the local network."""
    read = _read(address)
    if read is None:
        return False
    if _within(read, _networks(config.get_not_local())):
        return False
    if _within(read, list(LOCAL) + _networks(config.get_local_networks())):
        return True
    if read.version == 6:
        own = _networks([f"{mine.split('%', 1)[0]}/64" for mine in _own_ipv6()])
        return _within(read, own)
    return False


def is_this_computer(address: object) -> bool:
    """Whether *address* is that of a program on this very computer."""
    read = _read(address)
    return read is not None and read.is_loopback


def local_only(what: str) -> Dict[str, str]:
    return {
        "code": "local_network_only",
        "title": "Local Network Only",
        "description": f"{what} is available only from the local network, not from the "
        "Internet.",
    }


def refusal(path: str, address: object) -> Optional[Dict[str, str]]:
    """What is answered to a request for *path* from *address*, if refused."""
    if path == _DIAGNOSTICS:
        return None if is_local(address) else local_only("The diagnostic report")
    if path == _BACKUP:
        return None if is_local(address) else local_only("The backup of the settings")
    if path == _HOME_ASSISTANT or path.startswith(_HOME_ASSISTANT + "/"):
        return None if is_local(address) else local_only("The link to Home Assistant")
    if path == _MQTT or path.startswith(_MQTT + "/"):
        return None if is_local(address) else local_only("The link to MQTT")
    if path == _HOMEKIT:
        return None if is_local(address) else local_only("The link to HomeKit")
    if path == _APPS or path.startswith(_APPS + "/"):
        return None if is_local(address) else local_only("Letting applications in")
    if path == _PLATE or path.startswith(_PLATE + "/"):
        return None if is_local(address) else local_only("Moving the plate")
    if path == _ROBOTS or path.startswith(_ROBOTS + "/"):
        return None if is_local(address) else local_only("Asking a robot for something")
    if path == _CAMERAS or path.startswith(_CAMERAS + "/"):
        return None if is_local(address) else local_only("Setting up cameras")
    for_slicers = path == _FOR_SLICERS or path.startswith(_FOR_SLICERS + "/")
    host_command = path.startswith(_HOST_COMMANDS)
    if not (for_slicers or host_command) or is_local(address):
        return None
    if for_slicers:
        return local_only("The service for slicers")
    if config.get_host_commands_from_internet():
        return None
    return local_only("Stopping or restarting the computer")


def slicer_refusal(address: object) -> Optional[Dict[str, str]]:
    """The same for a service that serves slicers and nothing else."""
    return refusal(_FOR_SLICERS, address)
