"""What is answered in the clear once the page is served over HTTPS.

Meepearl goes on listening in the clear: slicers speak nothing else, and
an address typed without ``https://`` must lead somewhere. But nothing
of the page's own is answered there: the page is sent on to HTTPS, and
its addresses (the password, the session, commands to the printer) are
refused, so that none of it goes where whoever shares the network can
read it.
"""

from typing import Dict, Optional, Tuple

from mariner import config
from mariner.server import origin

# Where slicers send and fetch: see mariner.server.providers.
_IN_THE_CLEAR: Tuple[str, ...] = origin.SLICER_PREFIXES
_USUAL_PORT = 443


def address(host: str, port: int) -> Optional[str]:
    """Where Meepearl's page is over HTTPS, for who reached it at *host*.

    None when *host*, the ``Host`` header of a request, is not one.
    """
    parts = origin.name_and_port(host)
    if parts is None or not parts[0]:
        return None
    name = parts[0]
    if name.lower().rstrip(".") == config.get_public_name():
        # Reached from the Internet: at the port the router listens on,
        # which is not always the one it passes connections on to.
        port = config.get_public_port()
    if ":" in name:
        name = f"[{name}]"
    return f"https://{name}" + ("" if port == _USUAL_PORT else f":{port}")


# Said to a browser at the public name, for the year that follows.
STRICT: Tuple[str, str] = ("Strict-Transport-Security", "max-age=31536000")


def is_strict_for(scheme: str, host: str) -> bool:
    """Whether a browser that asked for *host* is told to keep to HTTPS.

    Where the owner wants it, and at the public name alone: an address, or
    the name of the computer, has the certificate Meepearl made, which a
    browser that was told would no longer let its owner go past.
    """
    parts = origin.name_and_port(host)
    return (
        scheme == "https"
        and config.get_https_strict()
        and parts is not None
        and parts[0].lower().rstrip(".") == config.get_public_name()
    )


def is_for_the_page(path: str) -> bool:
    """Whether *path* is one of the page's own, not a slicer's."""
    return not path.startswith(_IN_THE_CLEAR)


def refusal(host: str, port: int) -> Dict[str, str]:
    """What is answered to a request for the page's own in the clear."""
    where = address(host, port)
    body = {
        "code": "https_required",
        "title": "HTTPS Required",
        "description": "Meepearl's page is served over HTTPS, and answers "
        "nothing of its own in the clear"
        + (f": use {where} instead." if where else "."),
    }
    if where:
        # For a page left open in the clear, to go there by itself.
        body["address"] = where
    return body
