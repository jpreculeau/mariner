"""What aiohttp writes to the log of a request it cannot read, or fails to serve.

It quotes the header it stumbled on, with the key that may be in it, and writes
a traceback for each: anybody of the network could have it fill the drive. Both
services built on it (SDCP, the applications) share its logger, and this.
"""

import logging

from aiohttp import web
from aiohttp.http_exceptions import HttpProcessingError

from mariner.server import refusals

said: refusals.Sparingly = refusals.Sparingly()


class _Quiet(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        error = record.exc_info[1] if record.exc_info else None
        if error is None:
            return True
        kind = type(error).__name__
        unwritten = said.unwritten(kind)
        if unwritten is None:
            return False
        if isinstance(error, (HttpProcessingError, web.RequestPayloadError)):
            # Which kind, and not the words of the client.
            args = record.args
            peer = args[0] if isinstance(args, tuple) and args else "unknown"
            record.exc_info = record.exc_text = None
            record.msg = (
                "A request that cannot be read came from %s: %s (%d more like it "
                "not written here since the last)"
            )
            record.args = (peer, kind, unwritten)
            if record.levelno > logging.WARNING:
                record.levelno, record.levelname = logging.WARNING, "WARNING"
        return True


_quiet = _Quiet()


def keep_quiet() -> None:
    """Have it so from now on. As often as one likes."""
    logging.getLogger("aiohttp.server").addFilter(_quiet)
