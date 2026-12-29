"""What Meepearl always takes for local: this computer itself, the private
ranges of a home or an office, and over IPv6 the link-local and unique-local
ranges. Not 100.64.0.0/10: a VPN of the Tailscale kind gives such addresses,
and so does a provider that shares one address among its customers, whose
neighbours would then be at home here. Whoever uses such a VPN adds it.

Standard library only: the firewall is made from this at boot, as root, and
must not depend on the web application loading.
"""

import ipaddress
from typing import Tuple, Union

_Network = Union[ipaddress.IPv4Network, ipaddress.IPv6Network]

LOCAL: Tuple[_Network, ...] = tuple(
    ipaddress.ip_network(network)
    for network in (
        "127.0.0.0/8",
        "10.0.0.0/8",
        "172.16.0.0/12",
        "192.168.0.0/16",
        "169.254.0.0/16",
        "::1/128",
        "fe80::/10",
        "fc00::/7",
    )
)
