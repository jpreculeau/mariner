"""Answers in the manner of OctoPrint, for the applications made for it.

This is not OctoPrint, and holds none of its code: it is written from what its
documentation says of its API (https://docs.octoprint.org/en/master/api/).
OctoApp and OctoPod follow a print through it, on a port of its own, from the
local network alone and with a key given on Meepearl's page (see
``mariner.server.app_keys``). Off until somebody switches it on.
"""

import logging
import threading
from typing import Any, List, Optional

from mariner import config
from mariner.server.providers.base import NetworkPrintProvider

logger: logging.Logger = logging.getLogger(__name__)

_lock = threading.Lock()
_service: Optional[Any] = None
_problem: Optional[str] = None


def _other_ports() -> List[int]:
    """The ports that Meepearl listens on for something else."""
    from mariner.server import homekit

    return [
        config.get_http_port(),
        config.get_https_port(),
        config.get_sdcp_server_port(),
        homekit.PORT,
    ]


def _started() -> Optional[str]:
    """Serve; what keeps it from that, if something does."""
    global _service
    # Here, not at the top: these import much, or import this.
    from mariner.server import certificate
    from mariner.server.app import app

    port = config.get_octoprint_port()
    if port in _other_ports():
        logger.error(
            "Configuration: [octoprint] port is %d, which Meepearl uses for something "
            "else: applications are not answered until it is another",
            port,
        )
        return "port_clash"
    # As the page is served: the key would else go in the clear beside it.
    pair = None
    if app.config.get("HTTPS_PORT") is not None:
        pair = certificate.in_use()
        if pair is None:
            return "certificate"
    from mariner.server.providers.octoprint.service import Service

    # For who opens this port in a browser: see ``welcome``.
    page_port = config.get_http_port() if pair is None else app.config["HTTPS_PORT"]
    service = Service(config.get_http_host(), port, pair, page_port)
    problem = service.start()
    if problem is None:
        _service = service
    return problem


def start() -> None:
    """Answer the applications from now on, if that is not so already."""
    global _problem
    with _lock:
        if not is_running():
            try:
                _problem = _started()
            except Exception as error:
                logger.exception("Applications are not answered")
                _problem = type(error).__name__


def stop() -> None:
    global _service, _problem
    with _lock:
        if _service is not None:
            _service.stop()
        _service = _problem = None


def is_running() -> bool:
    # It can also have ended by itself.
    return _service is not None and _service.is_alive()


def problem() -> Optional[str]:
    service = _service
    return _problem if service is None else service.problem


def key_removed(key_id: str) -> None:
    """Cut off at once who came with a key that is no longer good."""
    service = _service
    if service is not None:
        service.key_removed(key_id)


class OctoPrintProvider(NetworkPrintProvider):
    @property
    def name(self) -> str:
        return "octoprint"

    @property
    def enabled(self) -> bool:
        return config.get_octoprint_enabled()

    @property
    def provides_http_routes(self) -> bool:
        return False

    def start(self) -> None:
        start()
