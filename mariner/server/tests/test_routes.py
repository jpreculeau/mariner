"""Who may ask each address of Meepearl for something, written down.

An address that is added, here or by the original project, is not in the table:
the test says so, and somebody decides."""

from typing import FrozenSet, Set
from unittest import TestCase
from unittest.mock import patch

from pyexpect import expect

from mariner.server import auth, provenance
from mariner.server.app import app

INTERNET = "8.8.8.8"
AT_HOME = "192.168.1.9"

# Answered to anyone: the page itself, and what signs in.
OPEN: FrozenSet[str] = frozenset("""
    /
    /<path:spa_path>
    /dist/<path:filename>
    /api/csrf_token
    /api/auth/login
    /api/auth/logout
    /api/auth/passkeys/signin/finish
    /api/auth/passkeys/signin/start
    /api/auth/setup
    /api/auth/state
    """.split())

# Slicers have no password: on the local network, and to anyone there.
FOR_SLICERS: FrozenSet[str] = frozenset("""
    /uvtools/delete/<filename>
    /uvtools/files
    /uvtools/info
    /uvtools/pause
    /uvtools/pause/<filename>
    /uvtools/print/<filename>
    /uvtools/resume
    /uvtools/resume/<filename>
    /uvtools/status
    /uvtools/stop
    /uvtools/stop/<filename>
    /uvtools/upload/<filename>
    """.split())

# Signed in, and on the local network.
SIGNED_IN_AT_HOME: FrozenSet[str] = frozenset("""
    /api/apps
    /api/apps/answer
    /api/apps/keys
    /api/apps/keys/remove
    /api/backup
    /api/cameras/settings
    /api/cameras/settings/remove
    /api/cameras/settings/growth
    /api/cameras/settings/timelapse
    /api/diagnostics
    /api/home_assistant
    /api/home_assistant/test
    /api/homekit
    /api/mqtt
    /api/mqtt/test
    /api/plate
    /api/plate/stop
    /api/robots
    /api/robots/seen
    /api/robots/settings
    /api/host/reboot
    /api/host/shutdown
    """.split())

# Signed in, from anywhere. Some refuse more by themselves (the heater, the
# settings of the printer, an update): their own tests say so.
SIGNED_IN: FrozenSet[str] = frozenset("""
    /api/auth/code/confirm
    /api/auth/code/remove
    /api/auth/code/start
    /api/auth/journal
    /api/auth/passkeys
    /api/auth/passkeys/finish
    /api/auth/passkeys/name
    /api/auth/passkeys/only
    /api/auth/passkeys/remove
    /api/auth/passkeys/start
    /api/auth/password
    /api/cameras
    /api/cameras/<camera_id>/picture
    /api/create_directory
    /api/delete_file
    /api/equipment
    /api/equipment/<kind>
    /api/file_details
    /api/file_preview
    /api/folders
    /api/growth/seen
    /api/history
    /api/history/<name>/timelapse
    /api/last_print
    /api/layer_picture
    /api/list_files
    /api/move
    /api/print_status
    /api/printed_files
    /api/printer/command/<command>
    /api/profiles
    /api/profiles/added
    /api/profiles/added/remove
    /api/profiles/chosen.toml
    /api/profiles/read
    /api/received_file
    /api/resins
    /api/resins/in_vat
    /api/resins/remove
    /api/restart
    /api/settings
    /api/supply/seen
    /api/tidying
    /api/update
    /api/update/check
    /api/update/install
    /api/upkeep
    /api/upkeep/<part>
    /api/upload_file
    /api/waiting
    /api/waiting/cancel
    /api/waiting/question
    """.split())


class WhoMayAskTest(TestCase):
    def setUp(self) -> None:
        self.enterContext(patch.object(auth, "out_of_reach", return_value=False))
        self.enterContext(patch.object(auth, "has_password", return_value=True))

    def test_every_address_is_answered_to_whom_the_table_says(self) -> None:
        found: Set[str] = set()
        for rule in app.url_map.iter_rules():
            address = str(rule.rule)
            found.add(address)
            at_home = provenance.refusal(address, INTERNET) is not None
            signed_in = auth.refusal(address, {}, address=AT_HOME) is not None
            table = {
                (False, False): OPEN,
                (True, False): FOR_SLICERS,
                (True, True): SIGNED_IN_AT_HOME,
                (False, True): SIGNED_IN,
            }[at_home, signed_in]
            expect((address, address in table)).to_equal((address, True))
        written = OPEN | FOR_SLICERS | SIGNED_IN_AT_HOME | SIGNED_IN
        expect(sorted(written - found)).to_equal([])

    def test_an_address_nobody_thought_of_is_shut(self) -> None:
        for address in ("/api/auth/new_thing", "/api/auth/", "/api/new_thing"):
            for asker in (AT_HOME, INTERNET):
                refused = auth.refusal(address, {}, address=asker)
                expect((refused or {}).get("code")).to_equal("login_required")
