"""What the diagnostics page is told: GET /api/diagnostics."""

import errno
import json
import logging
import tempfile
from pathlib import Path
from typing import Any, Dict, Optional
from unittest import TestCase
from unittest.mock import patch

import serial
from pyexpect import expect

from mariner import config, exchanges, printer
from mariner.server import auth, diagnostics, printer_access
from mariner.tests.logs import expect_warnings
from mariner.tests.test_auth import PASSWORD, _WithClient
from mariner.tests.wire import ScriptedBoard

INTERNET = "203.0.113.5"

IDLE = "ok B:0/0 X:0.000 Y:0.000 Z:0.000 F:0/0 D:0/0/0"
PRINTING = "ok B:0/0 X:0.000 Y:0.000 Z:5.000 F:0/0 D:10/100/0"
PAUSED = "ok B:0/0 X:0.000 Y:0.000 Z:5.000 F:0/0 D:10/100/1"
STARTING = "ok B:0/0 X:0.000 Y:0.000 Z:5.000 F:0/0 D:0/100/0"


class PortStateTest(TestCase):
    def setUp(self) -> None:
        self.warned = expect_warnings(self, "mariner.printer")
        self.board = ScriptedBoard()
        self.connection = self.board.connection()
        patcher = patch("mariner.printer._shared_connection", self.connection)
        patcher.start()
        self.addCleanup(patcher.stop)

    def _open(self) -> None:
        self.connection.acquire()
        try:
            self.connection.connect()
        finally:
            self.connection.release()

    def test_a_port_not_yet_tried_is_not_opened_yet(self) -> None:
        expect(printer.port_state()).to_equal(("not_opened", None))

    def test_an_open_port(self) -> None:
        self._open()
        expect(printer.port_state()).to_equal(("open", None))

    def test_no_device_is_missing(self) -> None:
        self.board.open_fails = OSError(errno.ENOENT, "No such file")
        self._open()
        expect(printer.port_state()).to_equal(("missing", "FileNotFoundError, errno 2"))

    def test_a_refusal_is_failed(self) -> None:
        self.board.open_fails = serial.SerialException(
            errno.EACCES, "could not open port /dev/ttyX: Permission denied"
        )
        self._open()
        expect(printer.port_state()).to_equal(("failed", "SerialException, errno 13"))


class NoCommandTest(TestCase):
    """Reading the page asks the printer nothing that might disturb a print."""

    def setUp(self) -> None:
        self.warned = expect_warnings(self, "mariner.printer")
        self.says: Dict[str, Optional[str]] = {
            "M4000": IDLE,
            "M4006": "ok '/model.ctb'",
            "M4002": "ok V4.5.0_1.0",
        }
        self.board = ScriptedBoard(lambda command: self.says.get(command, "ok"))
        patcher = patch("mariner.printer._shared_connection", self.board.connection())
        patcher.start()
        self.addCleanup(patcher.stop)
        sleeping = patch("mariner.server.utils.time.sleep")
        sleeping.start()
        self.addCleanup(sleeping.stop)
        printer_access.forget_everything()
        self.addCleanup(printer_access.forget_everything)

    def test_nothing_goes_over_the_wire_while_a_print_may_be_on(self) -> None:
        for state in (PRINTING, PAUSED, STARTING):
            with self.subTest(state=state):
                self.says["M4000"] = state
                printer_access.read_status()
                before = list(self.board.calls)

                found = diagnostics.report()

                expect(self.board.calls).to_equal(before)
                expect(found["printer"]["firmware"]).to_equal(None)

    def test_it_says_what_the_printer_was_last_seen_doing(self) -> None:
        self.says["M4000"] = PRINTING
        printer_access.read_status()

        found = diagnostics.report()["printer"]

        expect(found["state"]).to_equal("PRINTING")
        expect(0 <= found["state_age_secs"] < 5).to_equal(True)
        expect(found["port_state"]).to_equal("open")

    def test_idle_is_confirmed_only_by_an_answer_with_the_counters(self) -> None:
        for says, confirmed in ((IDLE, True), ("ok", False), (PRINTING, False)):
            with self.subTest(says=says):
                printer_access.forget_everything()
                self.says["M4000"] = says
                printer_access.read_status()

                found = diagnostics.report()["printer"]

                expect(found["idle_confirmed"]).to_equal(confirmed)
        printer_access.forget_everything()
        expect(diagnostics.report()["printer"]["idle_confirmed"]).to_equal(False)

    def test_a_printer_never_read_is_not_asked_either(self) -> None:
        found = diagnostics.report()["printer"]

        expect(self.board.calls).to_equal([])
        expect((found["state"], found["state_age_secs"])).to_equal((None, None))

    def test_a_firmware_that_is_not_a_version_is_not_given(self) -> None:
        for said in (
            "ok secret.ctb",
            "ok Vsecret",
            "ok 4.5.0",
            "ok V1.2_DRAGON.CTB",
            "ok V1.2_dragon",
        ):
            with self.subTest(said=said):
                printer_access.forget_everything()
                self.says["M4002"] = said
                printer_access.read_status()

                expect(diagnostics.report()["printer"]["firmware"]).to_equal(None)

    def test_an_idle_printer_gives_its_firmware(self) -> None:
        printer_access.read_status()

        found = diagnostics.report()["printer"]

        expect(found["firmware"]).to_equal("V4.5.0_1.0")
        # What the board said after the question is its state before.
        expect(found["state"]).to_equal("IDLE")

    def test_the_firmware_of_a_printer_on_the_network(self) -> None:
        for link, said, given in (
            ("odyssey", "0.4.1", True),
            ("odyssey", "1.9.0-rc.1", True),
            ("sdcp", "V1.4.8b", True),
            ("odyssey", "192.0.2.4", False),
            ("odyssey", "printer.lan", False),
            ("serial", "0.4.1", False),
        ):
            with self.subTest(said, link=link), patch.object(
                diagnostics.printer_access, "firmware_version", return_value=said
            ), patch(
                "mariner.config.get_printer_link", return_value=(link, "192.0.2.4")
            ):
                found = diagnostics.report()["printer"]["firmware"]
            expect(found).to_equal(said if given else None)

    def test_a_firmware_with_parts_in_lower_case_is_given(self) -> None:
        # As a Saturn's board says it.
        printer_access.forget_everything()
        self.says["M4002"] = "ok V4.5.1_1.1_e25_LCDE1"
        printer_access.read_status()

        expect(diagnostics.report()["printer"]["firmware"]).to_equal(
            "V4.5.1_1.1_e25_LCDE1"
        )


class _WithReport(_WithClient):
    def setUp(self) -> None:
        super().setUp()
        auth.set_password(PASSWORD)
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        (self.root / "files").mkdir()
        (self.root / "spool").mkdir()
        self.model = self.root / "model"
        self.model.write_bytes(b"Raspberry Pi 5 Model B Rev 1.0\x00")
        self.os_release = self.root / "os-release"
        self.os_release.write_text(
            'NAME="Debian GNU/Linux"\nPRETTY_NAME="Debian GNU/Linux 13 (trixie)"\n'
        )
        self.hwmon = self.root / "hwmon"
        self._sensor("hwmon0", "cpu_thermal", None)
        self._sensor("hwmon1", "rpi_volt", "0")
        for name, value in (
            ("_MODEL", self.model),
            ("_OS_RELEASE", self.os_release),
            ("_HWMON", self.hwmon),
        ):
            patcher = patch.object(diagnostics, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        for name, value in (
            ("get_files_directory", self.root / "files"),
            ("get_spool_directory", str(self.root / "spool")),
        ):
            patcher = patch.object(config, name, return_value=value)
            patcher.start()
            self.addCleanup(patcher.stop)
        # A connection of its own, never opened.
        connection = patch(
            "mariner.printer._shared_connection", ScriptedBoard().connection()
        )
        connection.start()
        self.addCleanup(connection.stop)
        exchanges.clear()
        self.addCleanup(exchanges.clear)
        self.notes = diagnostics.ProblemNotes()
        notes = patch.object(diagnostics, "problems", self.notes)
        notes.start()
        self.addCleanup(notes.stop)
        self.post("/api/auth/login", password=PASSWORD)

    def _sensor(self, folder: str, name: str, alarm: Optional[str]) -> None:
        (self.hwmon / folder).mkdir(parents=True, exist_ok=True)
        (self.hwmon / folder / "name").write_text(name + "\n")
        if alarm is not None:
            (self.hwmon / folder / "in0_lcrit_alarm").write_text(alarm + "\n")

    def read(self) -> Dict[str, Any]:
        response = self.client.get("/api/diagnostics")
        expect(response.status_code).to_equal(200)
        body = response.get_json()
        assert isinstance(body, dict)
        return body


class ReportTest(_WithReport):
    def test_it_has_the_agreed_shape_and_nothing_else(self) -> None:
        body = self.read()

        expect(sorted(body)).to_equal(
            [
                "computer",
                "exchanges",
                "mariner",
                "printer",
                "problems",
                "problems_since_start",
                "room",
            ]
        )
        expect(sorted(body["mariner"])).to_equal(["version"])
        expect(sorted(body["computer"])).to_equal(
            ["kernel", "model", "python", "system", "under_voltage"]
        )
        expect(sorted(body["printer"])).to_equal(
            [
                "baudrate",
                "firmware",
                "idle_confirmed",
                "port",
                "port_error",
                "port_state",
                "state",
                "state_age_secs",
            ]
        )
        expect(sorted(body["room"])).to_equal(["files", "spool"])
        expect(sorted(body["room"]["files"])).to_equal(["free_bytes", "total_bytes"])

    def test_what_is_read_of_the_computer(self) -> None:
        computer = self.read()["computer"]

        expect(computer["model"]).to_equal("Raspberry Pi 5 Model B Rev 1.0")
        expect(computer["system"]).to_equal("Debian GNU/Linux 13 (trixie)")
        expect(computer["under_voltage"]).to_equal(False)
        expect(isinstance(computer["kernel"], str)).to_equal(True)
        expect(isinstance(computer["python"], str)).to_equal(True)

    def test_a_supply_that_gave_way_is_said(self) -> None:
        self._sensor("hwmon1", "rpi_volt", "1")

        expect(self.read()["computer"]["under_voltage"]).to_equal(True)

    def test_the_port_and_the_room(self) -> None:
        body = self.read()

        expect(body["printer"]["port"]).to_equal("/dev/serial0")
        expect(body["printer"]["baudrate"]).to_equal(115200)
        expect(body["printer"]["port_state"]).to_equal("not_opened")
        expect(body["printer"]["port_error"]).to_equal(None)
        expect(body["printer"]["state"]).to_equal(None)
        files = body["room"]["files"]
        expect(0 < files["free_bytes"] <= files["total_bytes"]).to_equal(True)
        expect(body["room"]["spool"]).not_to_equal(None)

    def test_what_cannot_be_read_is_null_and_never_an_error(self) -> None:
        missing = self.root / "nowhere"
        with (
            patch.object(diagnostics, "_MODEL", missing),
            patch.object(diagnostics, "_OS_RELEASE", missing),
            patch.object(diagnostics, "_HWMON", missing),
            patch.object(config, "get_files_directory", return_value=missing),
            patch.object(config, "get_spool_directory", return_value=str(missing)),
        ):
            body = self.read()

        computer = body["computer"]
        expect(computer["model"]).to_equal(None)
        expect(computer["system"]).to_equal(None)
        expect(computer["under_voltage"]).to_equal(None)
        expect(body["room"]).to_equal({"files": None, "spool": None})

    def test_a_sensor_of_another_kind_says_nothing_of_the_supply(self) -> None:
        self._sensor("hwmon1", "something_else", "1")

        expect(self.read()["computer"]["under_voltage"]).to_equal(None)

    def test_a_part_that_fails_is_null_and_the_others_stay(self) -> None:
        with (
            patch.object(
                diagnostics, "_computer", side_effect=PermissionError(errno.EACCES, "x")
            ),
            patch.object(
                diagnostics, "_printer", side_effect=ValueError("not a number")
            ),
        ):
            body = self.read()

        expect(body["computer"]).to_equal(None)
        expect(body["printer"]).to_equal(None)
        expect(body["room"]["files"]).not_to_equal(None)

    def test_a_name_that_is_not_plain_words_is_not_shown(self) -> None:
        for text in (b"host.example:8080", b"x" * 81, b"two\nlines", b""):
            with self.subTest(text=text):
                self.model.write_bytes(text)
                expect(self.read()["computer"]["model"]).to_equal(None)

    def test_a_port_that_is_no_short_device_name_is_not_named(self) -> None:
        for port in (
            "/home/someone/tty",
            "/dev/serial/by-id/usb-FTDI_FT232R_USB_UART_A50285BI-if00-port0",
            "/dev/ttyUSB0/../../etc",
        ):
            with self.subTest(port=port), patch.object(
                config, "get_printer_serial_port", return_value=port
            ):
                expect(self.read()["printer"]["port"]).to_equal("(other)")

    def test_the_usual_device_names_are_shown(self) -> None:
        for port in ("/dev/serial0", "/dev/ttyAMA0", "/dev/ttyS0", "/dev/ttyUSB1"):
            with self.subTest(port=port), patch.object(
                config, "get_printer_serial_port", return_value=port
            ):
                expect(self.read()["printer"]["port"]).to_equal(port)

    def test_what_was_noted_is_given_newest_first(self) -> None:
        exchanges.record(b"M4000", IDLE, 0.0)
        exchanges.record(b"M33", "", 0.0)
        probe = logging.getLogger("mariner.tests.diagnostics_probe")
        probe.propagate = False
        probe.addHandler(self.notes)
        self.addCleanup(probe.removeHandler, self.notes)
        probe.warning("Something went wrong")

        body = self.read()

        expect([each["command"] for each in body["exchanges"]]).to_equal(
            ["M33", "M4000"]
        )
        expect(body["problems"][0]["what"]).to_equal("Something went wrong")
        expect(body["problems_since_start"]).to_equal(1)


class WhoMayReadTest(_WithReport):
    def test_only_who_is_signed_in(self) -> None:
        self.post("/api/auth/logout")

        response = self.client.get("/api/diagnostics")

        expect(response.status_code).to_equal(401)
        expect(response.get_json()["code"]).to_equal("login_required")

    def test_not_from_the_internet(self) -> None:
        self.client.environ_base["REMOTE_ADDR"] = INTERNET

        response = self.client.get("/api/diagnostics")

        expect(response.status_code).to_equal(403)
        expect(response.get_json()["code"]).to_equal("local_network_only")


class NothingSecretTest(_WithReport):
    def test_none_of_what_is_private_is_in_the_report(self) -> None:
        secret_code = auth.start_code()
        sentinels = {
            "password": PASSWORD,
            "code": secret_code,
            "page key": self.client.environ_base["HTTP_X_MARINER_KEY"],
            "public name": "sentinel-public.example.org",
            "shown name": "Sentinel Printer",
            "allowed host": "sentinel-allowed.example",
            "files folder": "sentinel-files",
            "spool folder": "sentinel-spool",
            "host name": "sentinel-host",
            "address": "198.51.100.77",
            "adapter serial": "A50285BI",
            "file name": "sentineldish",
            "folder in a name": "sentinelfolder",
        }
        for cookie in self.client._cookies.values():
            sentinels["cookie " + cookie.key] = cookie.value
        (self.root / sentinels["files folder"]).mkdir()
        (self.root / sentinels["spool folder"]).mkdir()
        probe = logging.getLogger("mariner.tests.diagnostics_probe")
        probe.propagate = False
        probe.addHandler(self.notes)
        self.addCleanup(probe.removeHandler, self.notes)
        probe.warning("Refused %s", sentinels["address"])
        try:
            raise OSError(sentinels["file name"])
        except OSError:
            probe.exception("Failed on %s", sentinels["file name"])
        dish = sentinels["file name"] + ".ctb"
        folder = sentinels["folder in a name"]
        exchanges.record(f"M23 /{folder}/{dish}".encode(), f"File opened {dish}", 0.0)
        exchanges.record(
            b"M6030 '" + sentinels["file name"].encode() + b".ctb'", "ok", 0.0
        )
        exchanges.record(b"M4006", f"ok '{sentinels['file name']}.ctb'", 0.0)

        with (
            patch.object(
                config, "get_public_name", return_value=sentinels["public name"]
            ),
            patch.object(
                config, "get_printer_display_name", return_value=sentinels["shown name"]
            ),
            patch.object(
                config,
                "get_http_allowed_hosts",
                return_value=[sentinels["allowed host"]],
            ),
            patch.object(
                config,
                "get_files_directory",
                return_value=self.root / sentinels["files folder"],
            ),
            patch.object(
                config,
                "get_spool_directory",
                return_value=str(self.root / sentinels["spool folder"]),
            ),
            patch.object(
                config,
                "get_printer_serial_port",
                return_value="/dev/serial/by-id/usb-FTDI_"
                + sentinels["adapter serial"],
            ),
            patch("socket.gethostname", return_value=sentinels["host name"]),
            patch("platform.node", return_value=sentinels["host name"]),
        ):
            text = json.dumps(self.read())

        for kind, value in sentinels.items():
            expect((kind, value in text)).to_equal((kind, False))
        # The shapes are there all the same.
        expect("M23 <file .ctb" in text).to_equal(True)
