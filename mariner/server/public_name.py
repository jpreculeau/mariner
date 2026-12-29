"""Whether Meepearl's public name is ready for access keys.

An access key needs the page to be open at the public name, with a
certificate the browser accepts. What is looked at here is what the owner
cannot easily see: where the name leads, and how long the certificate lasts.
"""

import ipaddress
import socket
import threading
from typing import Any, Dict, List, Optional

from mariner import config, internet_check
from mariner.server import certificate, passkeys

_WAITS_SECS = 3.0
_looking = threading.Lock()


def _found_at(name: str) -> Optional[List[str]]:
    """The addresses *name* leads to, as this computer is told. None when
    there is no answer; a slow one is not waited for, nor asked twice."""
    if not _looking.acquire(blocking=False):
        return None
    answer: List[List[str]] = []

    def look() -> None:
        try:
            answer.append(internet_check.real_resolve(name))
        except socket.gaierror as error:
            if error.errno in (socket.EAI_NONAME, socket.EAI_NODATA):
                answer.append([])
        except (OSError, UnicodeError):
            pass
        finally:
            _looking.release()

    asked = threading.Thread(target=look, daemon=True)
    asked.start()
    asked.join(_WAITS_SECS)
    return answer[0] if answer else None


def _leads(name: str, here: List[str]) -> Optional[str]:
    """``here``, ``elsewhere`` or ``nowhere``; None when it is not known."""
    found = _found_at(name)
    if found is None:
        return None
    # Its own name for itself says nothing of what a phone is told.
    told = [one for one in found if not ipaddress.ip_address(one).is_loopback]
    if not told:
        return None if found else "nowhere"
    return "here" if set(told) & set(here) else "elsewhere"


def overview() -> Dict[str, Any]:
    """What the page says of the name, for who sets access keys up."""
    name = config.get_public_name()
    if name is None:
        return {"name": None}
    addresses = certificate.addresses()
    # As a browser would, at Meepearl's own door: nothing leaves.
    shown = internet_check.real_handshake("127.0.0.1", config.get_https_port(), name)
    return {
        "name": name,
        # The port Meepearl serves on: at home, no router changes it.
        "at_home": passkeys.origins()[-1],
        "leads": _leads(name, addresses),
        "this_computer": addresses[0] if addresses else None,
        "certificate": shown.state,
        "certificate_ends": shown.not_after,
    }
