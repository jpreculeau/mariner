"""Tests never read or write the home of whoever runs them.

Meepearl run by hand keeps its password and the key of its sessions in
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
from pathlib import Path
from unittest.mock import patch

from flask import Flask
from flask.testing import _get_werkzeug_version

from mariner import config

_apart: str = tempfile.mkdtemp(prefix="meepearl-tests-")
# The folder of the tests' own, for the checks made at the end of a run.
APART: str = _apart
atexit.register(lambda: shutil.rmtree(_apart, ignore_errors=True))
# In place: the list is shared with ``mariner.server.state``.
config.STATE_FALLBACKS[:] = [_apart + "/state"]

# What the application parses is kept in a folder chosen when it is
# imported: here, one of the tests' own, not /var/cache/meepearl.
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

_application: Flask = mariner.server.app.app
if not str(_application.config["CACHE_DIR"]).startswith(_apart + os.sep):
    _application.config["CACHE_DIR"] = os.path.join(_apart, "cache", "parsed")
    os.makedirs(_application.config["CACHE_DIR"], mode=0o700, exist_ok=True)
    _utils.cache.init_app(_application)

# The history of prints is kept in the folder Meepearl keeps its state in,
# and finding it fixes it for the rest of the process: a test that reads the
# printer's status must not do that, nor write there. The tests' own folder
# takes its place.
from mariner.server.providers.sdcp import history as _history  # noqa: E402

# Kept for the tests of the real one (test_sdcp_history).
REAL_DEFAULT_PATH = _history.default_path
setattr(_history, "default_path", lambda: Path(_apart) / "sdcp_history.json")

# Flask looks for it once, with the first test client: among files that are
# pretended, it would not be found.
_get_werkzeug_version()
