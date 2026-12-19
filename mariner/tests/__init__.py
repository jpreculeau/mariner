"""Tests never read or write the home of whoever runs them.

Mariner run by hand keeps its password and the key of its sessions in
a folder of the account's home: the tests would read them, and those of
the commands would clear them.
"""

# First: what is there before the tests run is what they are compared with.
from mariner.tests import leftovers  # noqa: F401
from mariner.tests import serial_guard  # noqa: F401

import atexit
import os
import shutil
import tempfile
import warnings
from unittest.mock import patch

from mariner import config

_apart = tempfile.mkdtemp(prefix="mariner-tests-")
# The folder of the tests' own, for the checks made at the end of a run.
APART = _apart
atexit.register(shutil.rmtree, _apart, ignore_errors=True)
# In place: the list is shared with ``mariner.server.state``.
config.STATE_FALLBACKS[:] = [_apart + "/state"]

# What the application parses is kept in a folder chosen when it is
# imported: here, one of the tests' own, not /var/cache/mariner.
with patch.object(
    config, "get_cache_directory", return_value=_apart + "/cache"
), warnings.catch_warnings():
    # Said once, at the import, where the page's files are not built (the
    # frontend is built apart): the tests do not need them.
    warnings.filterwarnings("ignore", message="No directory at: ", module="whitenoise")
    warnings.filterwarnings("ignore", message="No directory at: ")
    import mariner.server.app  # noqa: F401

# A test module of ``mariner.server`` imported first has the application
# imported before this package, with the folder of the service: what it
# parses is sent to the tests' folder all the same.
from mariner.server import utils as _utils  # noqa: E402

_application = mariner.server.app.app
if not str(_application.config["CACHE_DIR"]).startswith(_apart + os.sep):
    _application.config["CACHE_DIR"] = os.path.join(_apart, "cache", "parsed")
    os.makedirs(_application.config["CACHE_DIR"], mode=0o700, exist_ok=True)
    _utils.cache.init_app(_application)
