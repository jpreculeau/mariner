import asyncio
import hashlib
import io
import json
import os
import pathlib
import re
import shutil
import struct
import tempfile
import time
from contextlib import contextmanager
from typing import Any, Callable, Dict, Iterator, List, Tuple, cast
from unittest import IsolatedAsyncioTestCase
from unittest.mock import Mock, call, patch

import png
from freezegun import freeze_time
from aiohttp import web
from aiohttp.client_exceptions import ClientConnectionResetError
from aiohttp.test_utils import make_mocked_request
from pyexpect import expect
from pyre_extensions import none_throws
from pyfakefs.fake_filesystem import FakeFilesystem
from pyfakefs.fake_filesystem_unittest import TestCase

from mariner import config
from mariner.config import _get_config
from mariner.exceptions import PrinterBusy, UnexpectedPrinterResponse
from mariner.printer import ChiTuPrinter, PrinterState, PrintStatus
from mariner.server.providers.sdcp import constants, identity, messages
from mariner.server.providers.sdcp.bridge import PrinterBridge, strip_storage_prefix
from mariner.server.providers.sdcp.history import (
    SCREEN,
    HistoryStore,
    PrintRecorder,
    TaskStatus,
    kept_resin,
)
from mariner.tests.logs import expect_warnings
from mariner.server.providers.sdcp.service import (
    FINISHED_TASK_SECONDS,
    SDCPService,
)
from mariner.server import printer_access
from mariner.server.dropped import Watch
from mariner.server.home_assistant import Event
from mariner.server.printer_access import FileInUse
from mariner.server.providers.sdcp import uploads
from mariner.server.providers.sdcp.thumbnails import png_to_bmp
from mariner.server.providers.sdcp.uploads import (
    TRANSFERS,
    TRANSFERS_PER_CLIENT,
    UploadManager,
)


def _refusing_when(condition: Any, usage: Any = None) -> Any:
    """A stand-in for unless_in_use that refuses when *condition(path)* holds."""

    @contextmanager
    def guard(path: pathlib.Path) -> Iterator[None]:
        if condition(path):
            raise FileInUse(path, usage or printer_access.Usage.PRINTING)
        yield

    return guard


@contextmanager
def _no_guard(path: pathlib.Path) -> Iterator[None]:
    yield


class StripStoragePrefixTest(TestCase):
    def test_strips_local_prefix(self) -> None:
        expect(strip_storage_prefix("/local/foo.ctb")).to_equal("foo.ctb")

    def test_strips_usb_prefix(self) -> None:
        expect(strip_storage_prefix("/usb/nested/foo.ctb")).to_equal("nested/foo.ctb")

    def test_leaves_bare_name_alone(self) -> None:
        expect(strip_storage_prefix("foo.ctb")).to_equal("foo.ctb")

    def test_strips_leading_slash(self) -> None:
        expect(strip_storage_prefix("/foo.ctb")).to_equal("foo.ctb")

    def test_handles_empty(self) -> None:
        expect(strip_storage_prefix("")).to_equal("")

    def test_storage_names_resolve_to_the_files_root(self) -> None:
        # The client opens a storage by the name it was listed under.
        expect(strip_storage_prefix("/local")).to_equal("")
        expect(strip_storage_prefix("/usb")).to_equal("")


class MessageEnvelopeTest(TestCase):
    def setUp(self) -> None:
        self.warned = expect_warnings(
            self,
            "mariner.server.providers.sdcp.bridge",
            "mariner.server.providers.sdcp.uploads",
            "mariner.server.refusals",
            "mariner.server.utils",
            "mariner.server.api",
            "",
        )
        _get_config.cache_clear()
        self.addCleanup(_get_config.cache_clear)
        identity._machine_seed.cache_clear()
        self.addCleanup(identity._machine_seed.cache_clear)

    def test_response_envelope_shape(self) -> None:
        message = messages.response(constants.Cmd.START_PRINT, {"Ack": 0}, "req-1")
        expect(message["Topic"]).to_equal(
            f"sdcp/response/{identity.get_mainboard_id()}"
        )
        expect(message["Data"]["Cmd"]).to_equal(128)
        expect(message["Data"]["Data"]).to_equal({"Ack": 0})
        expect(message["Data"]["RequestID"]).to_equal("req-1")
        expect(message["Data"]["MainboardID"]).to_equal(identity.get_mainboard_id())

    def test_status_envelope_has_no_id_field(self) -> None:
        message = messages.status({"CurrentStatus": [0]})
        expect("Id" in message).to_equal(False)
        expect(message["Topic"]).to_equal(f"sdcp/status/{identity.get_mainboard_id()}")
        expect(message["Status"]).to_equal({"CurrentStatus": [0]})

    def test_attributes_envelope_has_no_id_field(self) -> None:
        message = messages.attributes({"Name": "Meepearl"})
        expect("Id" in message).to_equal(False)
        expect(message["Topic"]).to_equal(
            f"sdcp/attributes/{identity.get_mainboard_id()}"
        )

    def test_error_envelope_nests_under_data(self) -> None:
        message = messages.error(int(constants.ErrorCode.MD5_FAILED))
        expect(message["Data"]["Data"]["ErrorCode"]).to_equal(1)
        expect(message["Topic"]).to_equal(f"sdcp/error/{identity.get_mainboard_id()}")

    def test_discovery_response_shape(self) -> None:
        message = messages.discovery_response(
            name="My Printer",
            machine_name="Mars 3",
            brand_name="CBD",
            mainboard_ip="192.168.1.5",
            firmware_version="V1.0.0",
            protocol_version="V3.0.0",
        )
        expect(message["Data"]["Name"]).to_equal("My Printer")
        expect(message["Data"]["MainboardIP"]).to_equal("192.168.1.5")
        expect(message["Data"]["ProtocolVersion"]).to_equal("V3.0.0")
        expect(message["Data"]["MainboardID"]).to_equal(identity.get_mainboard_id())
        # Discovery replies must be a single UDP datagram of valid JSON.
        expect(json.loads(json.dumps(message))).to_equal(message)

    def test_discovery_omits_internal_machine_name_by_default(self) -> None:
        message = messages.discovery_response(
            name="My Printer",
            machine_name="ELEGOO Mars 3",
            brand_name="ELEGOO",
            mainboard_ip="192.168.1.5",
            firmware_version="V1.0.0",
            protocol_version="V3.0.0",
        )
        expect("InternalMachineName" in message["Data"]).to_equal(False)

    def test_discovery_includes_internal_machine_name_when_set(self) -> None:
        message = messages.discovery_response(
            name="My Printer",
            machine_name="ELEGOO Mars 3",
            brand_name="ELEGOO",
            mainboard_ip="192.168.1.5",
            firmware_version="V1.0.0",
            protocol_version="V3.0.0",
            internal_machine_name="Mars 3",
        )
        expect(message["Data"]["InternalMachineName"]).to_equal("Mars 3")
        expect(message["Data"]["BrandName"]).to_equal("ELEGOO")

    def test_client_picture_key_resolves_on_both_lookup_paths(self) -> None:
        """ChituManager derives its image key two different ways.

        Discovery uses BrandName + (InternalMachineName or MachineName);
        attributes uses (InternalMachineName or MachineName) alone. Both must
        normalise to the same key or the printer falls back to a generic
        picture.
        """

        def normalise(value: str) -> str:
            return re.sub(r"\s*", "", value).lower()

        brand = "ELEGOO"
        machine_name = "ELEGOO Mars 3"
        internal = "Mars 3"

        discovery_key = normalise(brand + internal)
        # Attributes deliberately carry no InternalMachineName.
        attributes_key = normalise(machine_name)

        expect(discovery_key).to_equal("elegoomars3")
        expect(attributes_key).to_equal("elegoomars3")

    def test_upload_success_payload(self) -> None:
        expect(messages.upload_success()).to_equal(
            {
                "code": "000000",
                "messages": None,
                "data": {},
                "success": True,
            }
        )

    def test_upload_failure_payload(self) -> None:
        payload = messages.upload_failure(constants.UploadError.OFFSET_MISMATCH)
        expect(payload["success"]).to_equal(False)
        expect(payload["code"]).to_equal("111111")
        expect(payload["messages"][0]["message"]).to_equal(-2)


class SDCPBridgeTest(TestCase):
    ctb_file_contents: bytes
    fs: FakeFilesystem
    printer_mock: Any
    printer_patcher: Any

    def setUp(self) -> None:
        path = (
            pathlib.Path(__file__).parent.parent.parent.parent.absolute()
            / "file_formats"
            / "tests"
            / "stairs.ctb"
        )
        with open(path, "rb") as f:
            self.ctb_file_contents = f.read()

        self.addCleanup(identity._machine_seed.cache_clear)
        self.warned = expect_warnings(
            self,
            "mariner.server.providers.sdcp.bridge",
            "mariner.server.providers.sdcp.uploads",
            "mariner.server.refusals",
            "mariner.server.utils",
            "mariner.server.api",
            "",
        )
        _get_config.cache_clear()
        self.addCleanup(_get_config.cache_clear)
        self.setUpPyfakefs(additional_skip_names=["importlib.metadata"])
        self.fs.create_file(
            "/mnt/usb_share/foobar.ctb", contents=self.ctb_file_contents
        )

        self.printer_mock = Mock(spec=ChiTuPrinter)
        printer_access.forget_everything()
        self.printer_patcher = patch("mariner.server.printer_access.ChiTuPrinter")
        constructor = self.printer_patcher.start()
        constructor.return_value = self.printer_mock
        self.printer_mock.__enter__ = Mock(return_value=self.printer_mock)
        self.printer_mock.__exit__ = Mock(return_value=None)
        # An idle printer with nothing selected, unless a test says otherwise.
        self.printer_mock.get_print_status.return_value = PrintStatus(
            state=PrinterState.IDLE, counters_seen=True
        )
        self.printer_mock.get_selected_file.return_value = ""

        self.bridge = PrinterBridge()

    def tearDown(self) -> None:
        self.printer_patcher.stop()

    def test_status_while_idle(self) -> None:
        self.printer_mock.get_selected_file.return_value = ""
        self.printer_mock.get_print_status.return_value = PrintStatus(
            state=PrinterState.IDLE, counters_seen=True
        )
        status = self.bridge.snapshot_status()
        expect(status["CurrentStatus"]).to_equal([int(constants.MachineStatus.IDLE)])
        expect(status["PrintInfo"]["Status"]).to_equal(int(constants.PrintStatus.IDLE))

    def test_only_an_answer_with_counters_tells_that_nothing_is_printed(self) -> None:
        self.printer_mock.get_selected_file.return_value = ""
        for state, counters_seen, told in (
            (PrinterState.IDLE, True, True),
            (PrinterState.IDLE, False, False),
            (PrinterState.PRINTING, True, False),
        ):
            with self.subTest(state=state, counters_seen=counters_seen):
                printer_access.forget_everything()
                self.printer_mock.get_print_status.return_value = PrintStatus(
                    state=state, counters_seen=counters_seen
                )
                self.bridge.snapshot_status()
                expect(self.bridge.rest_told).to_equal(told)

    def test_a_print_of_a_file_that_is_not_here_is_told_as_the_printer_does(
        self,
    ) -> None:
        self.printer_mock.get_selected_file.return_value = "elsewhere.ctb"
        for layer, count, shown in (
            (50, 100, (50, 100)),
            (101, 100, (100, 100)),
            (50, None, (0, 0)),
            (None, 100, (0, 0)),
        ):
            printer_access.forget_everything()
            self.printer_mock.get_print_status.return_value = PrintStatus(
                state=PrinterState.PRINTING, layer=layer, layer_count=count
            )
            info = self.bridge.snapshot_status()["PrintInfo"]
            expect((info["CurrentLayer"], info["TotalLayer"])).to_equal(shown)

    def test_status_while_printing_reports_layers(self) -> None:
        self.printer_mock.get_selected_file.return_value = "foobar.ctb"
        self.printer_mock.get_print_status.return_value = PrintStatus(
            state=PrinterState.PRINTING,
            current_byte=256537,
            total_bytes=832745,
        )
        status = self.bridge.snapshot_status()
        expect(status["CurrentStatus"]).to_equal(
            [int(constants.MachineStatus.PRINTING)]
        )
        expect(status["PrintInfo"]["Status"]).to_equal(
            int(constants.PrintStatus.EXPOSURING)
        )
        expect(status["PrintInfo"]["TotalLayer"]).to_equal(400)
        expect(status["PrintInfo"]["CurrentLayer"]).to_equal(130)
        expect(status["PrintInfo"]["Filename"]).to_equal("foobar.ctb")
        expect(status["PrintInfo"]["TotalTicks"]).to_equal(5621 * 1000)
        # Eight seconds a layer, a minute for the first five.
        expect(self.bridge.exposure).to_equal((8.0, 60.0, 5))

    def test_the_screen_is_learnt_from_what_a_slicer_watches(self) -> None:
        self.fs.create_file("/mnt/usb_share/spoilt.ctb", contents=b"not a print")
        store = HistoryStore(pathlib.Path(tempfile.gettempdir()) / "watched.json")
        uploads = Mock(spec=UploadManager)
        uploads.is_transferring.return_value = False
        service: SDCPService = SDCPService.__new__(SDCPService)
        service._bridge = self.bridge
        service._uploads = uploads
        service._recorder = PrintRecorder(store)

        async def look() -> None:
            service._loop = asyncio.get_running_loop()
            printer_access.forget_everything()
            await service._status_payload()

        with freeze_time("2026-01-01 12:00:00") as clock:
            # The second cannot be read: it is not taken for the first.
            for filename in ("foobar.ctb", "spoilt.ctb"):
                self.printer_mock.get_selected_file.return_value = filename
                self.printer_mock.get_print_status.return_value = PrintStatus(
                    state=PrinterState.PRINTING,
                    current_byte=832745,
                    total_bytes=832745,
                    counters_seen=True,
                )
                asyncio.run(look())
                self.printer_mock.get_print_status.return_value = PrintStatus(
                    state=PrinterState.IDLE, counters_seen=True
                )
                for _ in range(4):
                    clock.tick(5)
                    asyncio.run(look())
        expect(store.screens_printed_on()).to_equal([((1440, 2560), (68.04, 120.96))])
        expect([SCREEN in task.extra for task in store._tasks]).to_equal([False, True])
        # So is the resin of the whole print, for when the file is gone.
        resin = [kept_resin(task) for task in store._tasks]
        expect(resin[0]).to_equal(None)
        expect([round(amount, 2) for amount in resin[1] or ()]).to_equal([7.77, 8.54])

    def test_details_give_the_resin_noted_during_the_print(self) -> None:
        store = HistoryStore(pathlib.Path(tempfile.gettempdir()) / "resin.json")
        store.start_task("replaced.ctb", 10)
        store.update_progress("replaced.ctb", 10, 10, resin=(5.0, 6.0))
        store.finish_task(TaskStatus.COMPLETED)
        read = Mock(return_value=(70.0, 80.0))
        details = store.details([], lambda *_: "", read)
        expect(details[0]["CurrentLayerTalVolume"]).to_equal(5.0)
        expect(read.called).to_equal(False)

    def test_status_while_paused(self) -> None:
        self.printer_mock.get_selected_file.return_value = "foobar.ctb"
        self.printer_mock.get_print_status.return_value = PrintStatus(
            state=PrinterState.PAUSED,
            current_byte=256537,
            total_bytes=832745,
        )
        status = self.bridge.snapshot_status()
        expect(status["PrintInfo"]["Status"]).to_equal(
            int(constants.PrintStatus.PAUSED)
        )

    def test_status_reports_file_transfer(self) -> None:
        self.printer_mock.get_selected_file.return_value = ""
        self.printer_mock.get_print_status.return_value = PrintStatus(
            state=PrinterState.IDLE, counters_seen=True
        )
        status = self.bridge.snapshot_status(transferring=True)
        expect(status["CurrentStatus"]).to_equal(
            [int(constants.MachineStatus.FILE_TRANSFERRING)]
        )

    def test_attributes_advertise_supported_types(self) -> None:
        self.printer_mock.get_selected_file.return_value = ""
        self.printer_mock.get_print_status.return_value = PrintStatus(
            state=PrinterState.IDLE, counters_seen=True
        )
        attributes = self.bridge.snapshot_attributes()
        expect("CTB" in attributes["SupportFileType"]).to_equal(True)
        expect(attributes["ProtocolVersion"]).to_equal("V3.0.0")
        expect(attributes["MainboardID"]).to_equal(identity.get_mainboard_id())
        expect("FILE_TRANSFER" in attributes["Capabilities"]).to_equal(True)
        expect("PRINT_CONTROL" in attributes["Capabilities"]).to_equal(True)

    def test_absent_hardware_is_omitted_not_reported_broken(self) -> None:
        # SDCP's 0 means "disconnected", which clients show as a fault, so
        # hardware a Mars 3 does not have must be left out entirely rather
        # than reported as 0.
        devices = self.bridge.snapshot_attributes()["DevicesStatus"]
        expect("XMotorStatus" in devices).to_equal(False)
        expect("RotateMotorStatus" in devices).to_equal(False)

    def test_devices_present_on_every_printer_report_healthy(self) -> None:
        devices = self.bridge.snapshot_attributes()["DevicesStatus"]
        expect(devices["ZMotorStatus"]).to_equal(1)
        expect(devices["LCDStatus"]).to_equal(1)
        expect(devices["TempSensorStatusOfUVLED"]).to_equal(1)
        expect(devices["RelaseFilmState"]).to_equal(1)
        expect(devices["SgStatus"]).to_equal(1)

    def test_optional_hardware_is_reported_when_configured(self) -> None:
        with patch.object(config, "get_sdcp_optional_devices", lambda: ["x_motor"]):
            devices = self.bridge.snapshot_attributes()["DevicesStatus"]
        expect(devices["XMotorStatus"]).to_equal(1)
        # Only what was configured; the rotary axis stays omitted.
        expect("RotateMotorStatus" in devices).to_equal(False)

    def test_both_optional_devices_can_be_enabled(self) -> None:
        with patch.object(
            config,
            "get_sdcp_optional_devices",
            lambda: ["x_motor", "rotate_motor"],
        ):
            devices = self.bridge.snapshot_attributes()["DevicesStatus"]
        expect(devices["XMotorStatus"]).to_equal(1)
        expect(devices["RotateMotorStatus"]).to_equal(1)

    def test_firmware_version_is_read_from_the_printer(self) -> None:
        self.printer_mock.get_firmware_version.return_value = "V4.5.0_1.0_e13_LCDE1"
        attributes = self.bridge.snapshot_attributes()
        expect(attributes["FirmwareVersion"]).to_equal("V4.5.0_1.0_e13_LCDE1")

    def test_firmware_version_is_read_only_once(self) -> None:
        self.printer_mock.get_firmware_version.return_value = "V4.5.0"
        self.bridge.firmware_version()
        self.bridge.firmware_version()
        self.bridge.firmware_version()
        # Serial is contended, and the version cannot change while running.
        expect(self.printer_mock.get_firmware_version.call_count).to_equal(1)

    def test_configured_firmware_version_wins(self) -> None:
        self.printer_mock.get_firmware_version.return_value = "V4.5.0"
        with patch.object(config, "get_sdcp_firmware_version", lambda: "V9.9.9"):
            expect(self.bridge.firmware_version()).to_equal("V9.9.9")
        self.printer_mock.get_firmware_version.assert_not_called()

    def test_firmware_version_falls_back_when_printer_is_unreachable(self) -> None:
        self.printer_mock.get_firmware_version.side_effect = UnexpectedPrinterResponse(
            "garbage"
        )
        expect(self.bridge.firmware_version()).to_equal("V1.0.0")

    def test_geometry_skips_an_unreadable_file(self) -> None:
        # A corrupt upload must not leave the printer advertising 0x0 when a
        # readable file is also present.
        self.fs.create_file("/mnt/usb_share/corrupt.ctb", contents="garbage")
        os.utime("/mnt/usb_share/corrupt.ctb", (2_000_000_000, 2_000_000_000))

        attributes = self.bridge.snapshot_attributes()
        expect(attributes["Resolution"]).to_equal("1440x2560")
        expect(attributes["XYZsize"]).to_equal("68.04x120.96x150")

    def test_geometry_falls_back_when_nothing_is_readable(self) -> None:
        os.remove("/mnt/usb_share/foobar.ctb")
        self.fs.create_file("/mnt/usb_share/corrupt.ctb", contents="garbage")

        attributes = self.bridge.snapshot_attributes()
        expect(attributes["Resolution"]).to_equal("0x0")
        expect(attributes["XYZsize"]).to_equal("0x0x0")

    def test_configured_geometry_wins_over_derivation(self) -> None:
        with patch.object(config, "get_sdcp_resolution", lambda: "4098x2560"):
            with patch.object(config, "get_sdcp_xyz_size", lambda: "143.43x89.6x175"):
                attributes = self.bridge.snapshot_attributes()
        expect(attributes["Resolution"]).to_equal("4098x2560")
        expect(attributes["XYZsize"]).to_equal("143.43x89.6x175")

    def test_attributes_never_carry_internal_machine_name(self) -> None:
        # ChituManager's attributes lookup omits BrandName, so MachineName
        # alone has to be the full key; an InternalMachineName here would
        # shadow it and break the picture match.
        attributes = self.bridge.snapshot_attributes()
        expect("InternalMachineName" in attributes).to_equal(False)

    def test_attributes_derive_geometry_from_sliced_file(self) -> None:
        attributes = self.bridge.snapshot_attributes()
        expect(attributes["Resolution"]).to_equal("1440x2560")
        expect(attributes["XYZsize"]).to_equal("68.04x120.96x150")

    def test_start_print_dispatches_to_printer(self) -> None:
        ack = self.bridge.start_print("/local/foobar.ctb")
        expect(ack).to_equal(int(constants.PrintCtrlAck.OK))
        self.printer_mock.start_printing.assert_called_once_with("foobar.ctb")

    def test_uploaded_name_can_be_printed_verbatim(self) -> None:
        """Upload then print, under the name the client actually sends.

        Reproduces the reported failure: the upload stored a rewritten name
        while Cmd 128 asked for the original, so the print was rejected as
        NOT_FOUND even though the file was sitting in the directory.
        """
        name = "a-precise-chimney_6(1).stl_1_0.050_2.500_2026_09_07.ctb"
        manager = UploadManager(unless_in_use=_no_guard)
        result = manager.handle_chunk(
            upload_uuid="abc",
            filename=name,
            offset=0,
            total_size=len(self.ctb_file_contents),
            expected_md5="",
            verify=False,
            data=self.ctb_file_contents,
        )
        expect(result.completed).to_equal(True)

        ack = self.bridge.start_print(f"/local/{name}")
        expect(ack).to_equal(int(constants.PrintCtrlAck.OK))
        self.printer_mock.start_printing.assert_called_once_with(name)

    def test_start_print_refuses_a_file_that_is_still_being_copied(self) -> None:
        with patch("mariner.server.files.is_closed", return_value=False):
            ack = self.bridge.start_print("/local/foobar.ctb")
        expect(ack).to_equal(int(constants.PrintCtrlAck.FILEIO_FAILED))
        self.printer_mock.start_printing.assert_not_called()

    def test_start_print_missing_file(self) -> None:
        ack = self.bridge.start_print("/local/nope.ctb")
        expect(ack).to_equal(int(constants.PrintCtrlAck.NOT_FOUND))
        self.printer_mock.start_printing.assert_not_called()

    def test_start_print_rejects_path_traversal(self) -> None:
        ack = self.bridge.start_print("/local/../../etc/passwd")
        expect(ack).to_equal(int(constants.PrintCtrlAck.NOT_FOUND))
        self.printer_mock.start_printing.assert_not_called()

    def test_pause_resume_stop(self) -> None:
        expect(self.bridge.pause_print()).to_equal(int(constants.PrintCtrlAck.OK))
        self.printer_mock.pause_printing.assert_called_once()

        expect(self.bridge.resume_print()).to_equal(int(constants.PrintCtrlAck.OK))
        self.printer_mock.resume_printing.assert_called_once()

        expect(self.bridge.stop_print()).to_equal(int(constants.PrintCtrlAck.OK))
        self.printer_mock.stop_printing.assert_called_once()

    def test_start_print_is_refused_while_a_print_is_running(self) -> None:
        self.printer_mock.get_selected_file.return_value = "other.ctb"
        self.printer_mock.get_print_status.return_value = PrintStatus(
            state=PrinterState.PRINTING, current_byte=10, total_bytes=100
        )
        expect(self.bridge.start_print("/local/foobar.ctb")).to_equal(
            int(constants.PrintCtrlAck.BUSY)
        )
        self.printer_mock.start_printing.assert_not_called()

    def test_a_stopped_print_still_protects_its_file_for_a_moment(self) -> None:
        self.bridge.start_print("/local/foobar.ctb")
        expect(self.bridge.stop_print()).to_equal(int(constants.PrintCtrlAck.OK))
        self.printer_mock.stop_printing.assert_called_once_with()
        expect(self.bridge.delete(["/local/foobar.ctb"], [])).to_equal(
            ["/local/foobar.ctb"]
        )

    def test_a_second_print_is_refused_until_the_first_is_reported(self) -> None:
        self.fs.create_file("/mnt/usb_share/other.ctb", contents=self.ctb_file_contents)
        self.bridge.start_print("/local/foobar.ctb")
        expect(self.bridge.start_print("/local/other.ctb")).to_equal(
            int(constants.PrintCtrlAck.BUSY)
        )
        self.printer_mock.start_printing.assert_called_once_with("foobar.ctb")

    def test_stop_print_reports_a_printer_that_turned_it_down(self) -> None:
        self.printer_mock.stop_printing.side_effect = UnexpectedPrinterResponse("")
        expect(self.bridge.stop_print()).to_equal(int(constants.PrintCtrlAck.BUSY))

    def test_resume_while_printer_is_busy(self) -> None:
        self.printer_mock.resume_printing.side_effect = PrinterBusy("Er N:12652\r\n")
        expect(self.bridge.resume_print()).to_equal(int(constants.PrintCtrlAck.BUSY))

    def test_list_files(self) -> None:
        self.fs.create_dir("/mnt/usb_share/nested")
        self.fs.create_file("/mnt/usb_share/notes.txt", contents="ignored")

        entries = self.bridge.list_files("/local/")
        names = {entry["name"]: entry for entry in entries}

        expect("/local/foobar.ctb" in names).to_equal(True)
        expect(names["/local/foobar.ctb"]["type"]).to_equal(1)
        expect("/local/nested" in names).to_equal(True)
        expect(names["/local/nested"]["type"]).to_equal(0)
        # Unprintable files are filtered out by the mainboard per the spec.
        expect("/local/notes.txt" in names).to_equal(False)

    def test_list_files_leaves_out_a_link_leading_elsewhere(self) -> None:
        self.fs.create_file("/mnt/outside.ctb", contents=b"x")
        self.fs.create_symlink("/mnt/usb_share/way-out.ctb", "/mnt/outside.ctb")
        self.fs.create_dir("/mnt/elsewhere")
        self.fs.create_symlink("/mnt/usb_share/way-out", "/mnt/elsewhere")

        names = [entry["name"] for entry in self.bridge.list_files("/local/")]

        expect("/local/foobar.ctb" in names).to_equal(True)
        expect([name for name in names if "out" in name]).to_equal([])

    def test_list_files_shows_a_link_under_its_own_name(self) -> None:
        self.fs.create_symlink("/mnt/usb_share/alias.ctb", "/mnt/usb_share/foobar.ctb")
        names = [entry["name"] for entry in self.bridge.list_files("/local/")]
        expect("/local/alias.ctb" in names).to_equal(True)

    def test_list_files_leaves_out_a_link_to_a_transfer_in_progress(self) -> None:
        self.fs.create_file(
            "/mnt/usb_share/.upload-0123456789abcdef.part", contents=b"x"
        )
        self.fs.create_dir("/mnt/usb_share/.sdcp_uploads")
        self.fs.create_symlink(
            "/mnt/usb_share/peek.ctb", "/mnt/usb_share/.upload-0123456789abcdef.part"
        )
        self.fs.create_symlink("/mnt/usb_share/peek", "/mnt/usb_share/.sdcp_uploads")

        names = [entry["name"] for entry in self.bridge.list_files("/local/")]

        expect([name for name in names if "upload" in name or "peek" in name]).to_equal(
            []
        )

    def test_list_files_is_not_cut_short_by_a_link_whose_target_is_gone(
        self,
    ) -> None:
        self.fs.create_symlink("/mnt/usb_share/aaa.ctb", "/mnt/usb_share/gone.ctb")
        names = [entry["name"] for entry in self.bridge.list_files("/local/")]
        expect(names).to_equal(["/local/foobar.ctb"])

    def test_the_geometry_survives_an_entry_that_cannot_be_asked_what_it_is(
        self,
    ) -> None:
        with patch(
            "mariner.server.providers.sdcp.bridge.is_regular_file",
            side_effect=lambda entry: entry.name != "loop.ctb",
        ) as asked:
            self.fs.create_file("/mnt/usb_share/loop.ctb", contents=b"x")
            expect(self.bridge._printable_files_newest_first(5)).to_equal(
                ["foobar.ctb"]
            )
        expect(asked.call_count).to_equal(2)

    def test_list_files_root_lists_the_storage(self) -> None:
        # ChituManager draws each entry of "/" as a storage card. Listing the
        # files there showed every model as an "Internal Storage" that
        # opened empty.
        for url in ("/", ""):
            entries = self.bridge.list_files(url)
            expect(len(entries)).to_equal(1)
            expect(entries[0]["name"]).to_equal("/local")
            expect(entries[0]["type"]).to_equal(0)
            expect(entries[0]["storageType"]).to_equal(0)
            expect(entries[0]["totalSize"] >= entries[0]["usedSize"]).to_equal(True)

    def test_storage_without_disk_usage_reports_zero(self) -> None:
        with patch(
            "mariner.server.providers.sdcp.bridge.shutil.disk_usage",
            side_effect=OSError,
        ):
            entry = self.bridge.list_files("/")[0]
        expect((entry["usedSize"], entry["totalSize"])).to_equal((0, 0))

    def test_opening_the_storage_lists_its_files(self) -> None:
        names = [entry["name"] for entry in self.bridge.list_files("/local")]
        expect("/local/foobar.ctb" in names).to_equal(True)

    def test_resin_estimate_reads_the_file(self) -> None:
        volume, weight = self.bridge.resin_estimate("foobar.ctb") or (0.0, 0.0)
        expect((round(volume, 3), round(weight, 3))).to_equal((7.768, 8.545))

    def test_resin_estimate_of_a_missing_file(self) -> None:
        expect(self.bridge.resin_estimate("missing.ctb")).to_equal(None)

    def test_list_files_rejects_escape(self) -> None:
        expect(self.bridge.list_files("/local/../../etc")).to_equal([])

    def test_delete_files(self) -> None:
        failures = self.bridge.delete(["/local/foobar.ctb"], [])
        expect(failures).to_equal([])
        expect(pathlib.Path("/mnt/usb_share/foobar.ctb").exists()).to_equal(False)

    def test_delete_reports_failures(self) -> None:
        failures = self.bridge.delete(["/local/missing.ctb"], [])
        expect(failures).to_equal(["/local/missing.ctb"])

    def test_delete_refuses_the_file_being_printed(self) -> None:
        self.printer_mock.get_selected_file.return_value = "foobar.ctb"
        self.printer_mock.get_print_status.return_value = PrintStatus(
            state=PrinterState.PRINTING, current_byte=10, total_bytes=100
        )
        failures = self.bridge.delete(["/local/foobar.ctb"], [])
        expect(failures).to_equal(["/local/foobar.ctb"])
        expect(pathlib.Path("/mnt/usb_share/foobar.ctb").exists()).to_equal(True)

    def test_delete_refuses_a_folder_holding_the_file_being_printed(self) -> None:
        self.fs.create_file("/mnt/usb_share/batch/part.ctb", contents=b"x")
        self.printer_mock.get_selected_file.return_value = "batch/part.ctb"
        self.printer_mock.get_print_status.return_value = PrintStatus(
            state=PrinterState.PAUSED, current_byte=10, total_bytes=100
        )
        failures = self.bridge.delete([], ["/local/batch"])
        expect(failures).to_equal(["/local/batch"])
        expect(pathlib.Path("/mnt/usb_share/batch/part.ctb").exists()).to_equal(True)

    def test_delete_is_refused_when_the_printer_is_silent(self) -> None:
        self.printer_mock.get_print_status.return_value = PrintStatus(
            state=PrinterState.CLOSED, silent=True
        )
        failures = self.bridge.delete(["/local/foobar.ctb"], [])
        expect(failures).to_equal(["/local/foobar.ctb"])
        expect(pathlib.Path("/mnt/usb_share/foobar.ctb").exists()).to_equal(True)

    def test_delete_refuses_a_folder_into_which_a_file_is_being_uploaded(
        self,
    ) -> None:
        # The web interface and UVtools write their uploads beside the
        # destination. Removing the folder would take the upload with it.
        self.fs.create_file(
            "/mnt/usb_share/batch/deep/.upload-0123456789abcdef.part", contents=b"x"
        )
        failures = self.bridge.delete([], ["/local/batch"])
        expect(failures).to_equal(["/local/batch"])
        expect(
            pathlib.Path(
                "/mnt/usb_share/batch/deep/.upload-0123456789abcdef.part"
            ).exists()
        ).to_equal(True)

    def test_a_leftover_with_a_line_break_in_its_name_can_be_deleted(self) -> None:
        # Meepearl never stores such a name, but a stick prepared elsewhere
        # can carry one. It must not be stuck there, with or without the
        # storage prefix, as it is not from the other interfaces.
        self.fs.create_file("/mnt/usb_share/x\nold.ctb", contents=b"x")
        self.fs.create_file("/mnt/usb_share/y.ctb\x85", contents=b"x")
        self.fs.create_dir("/mnt/usb_share/z\u2028old")
        failures = self.bridge.delete(
            ["/local/x\nold.ctb", "y.ctb\x85"], ["/local/z\u2028old"]
        )
        expect(failures).to_equal([])
        expect(os.listdir("/mnt/usb_share")).to_equal(["foobar.ctb"])

    def test_a_refused_deletion_cannot_add_lines_to_the_log(self) -> None:
        self.fs.create_file("/mnt/usb_share/x\nWARNING forged.ctb", contents=b"x")
        self.fs.create_dir("/mnt/usb_share/y\nWARNING forged")
        self.printer_mock.get_print_status.return_value = PrintStatus(
            state=PrinterState.CLOSED, silent=True
        )
        with self.assertLogs("mariner.server.providers.sdcp.bridge", "WARNING") as logs:
            failures = self.bridge.delete(
                ["/local/x\nWARNING forged.ctb"], ["/local/y\nWARNING forged"]
            )
        expect(len(failures)).to_equal(2)
        expect(len(logs.records)).to_equal(2)
        for record in logs.records:
            expect("\n" in record.getMessage()).to_equal(False)

    def test_a_line_break_at_the_end_of_a_name_is_not_trimmed_away(self) -> None:
        # The other interfaces refuse such a name; so does this one.
        self.fs.create_file("/mnt/usb_share/sub/part.ctb", contents=b"x")
        for name in (
            "/local/foobar.ctb\n",
            "\u2028/local/foobar.ctb",
            "foobar.ctb\x85",
        ):
            expect(self.bridge.start_print(name)).to_equal(
                int(constants.PrintCtrlAck.NOT_FOUND)
            )
            # Nothing answers to the untrimmed name.
            expect(self.bridge.delete([name], [])).to_equal([name])
            expect(self.bridge.list_files(name)).to_equal([])
        expect(self.bridge.delete([], ["/local/sub\r\n"])).to_equal(["/local/sub\r\n"])
        self.printer_mock.start_printing.assert_not_called()
        expect(os.path.exists("/mnt/usb_share/foobar.ctb")).to_equal(True)
        expect(os.path.exists("/mnt/usb_share/sub/part.ctb")).to_equal(True)
        # Plain spaces around a name are still trimmed.
        expect(strip_storage_prefix("  /local/foobar.ctb ")).to_equal("foobar.ctb")

    def test_delete_cannot_move_aside_a_folder_that_became_hidden(self) -> None:
        # Stands for the short alias FAT gives the transfer folder, asked
        # for just before the first transfer creates it.
        self.fs.create_dir("/mnt/usb_share/SDCP_U~1")
        with patch("mariner.server.providers.sdcp.bridge.move_aside") as move:
            move.side_effect = FileNotFoundError("hidden by now")
            failures = self.bridge.delete([], ["/local/SDCP_U~1"])
        expect(failures).to_equal(["/local/SDCP_U~1"])
        move.assert_called_once_with(pathlib.Path("/mnt/usb_share/SDCP_U~1"))
        expect(os.path.isdir("/mnt/usb_share/SDCP_U~1")).to_equal(True)

    def test_list_files_only_follows_links(self) -> None:
        self.fs.create_file("/mnt/usb_share/second.ctb", contents=b"x")
        self.fs.create_symlink("/mnt/usb_share/alias.ctb", "/mnt/usb_share/foobar.ctb")
        with patch(
            "mariner.server.providers.sdcp.bridge.stays_in_files_directory",
            return_value=True,
        ) as followed:
            self.bridge.list_files("/local/")
        followed.assert_called_once_with(pathlib.Path("/mnt/usb_share/alias.ctb"))

    def test_delete_removes_a_link_to_a_folder_and_leaves_the_folder(self) -> None:
        # Listed as a folder, so a slicer deletes it as one.
        self.fs.create_file("/mnt/usb_share/batch/part.ctb", contents=b"x")
        self.fs.create_symlink("/mnt/usb_share/shortcut", "/mnt/usb_share/batch")
        expect(self.bridge.delete([], ["/local/shortcut"])).to_equal([])
        expect(os.path.lexists("/mnt/usb_share/shortcut")).to_equal(False)
        expect(pathlib.Path("/mnt/usb_share/batch/part.ctb").exists()).to_equal(True)

    def test_delete_keeps_a_link_to_the_folder_being_printed_from(self) -> None:
        self.fs.create_file("/mnt/usb_share/batch/part.ctb", contents=b"x")
        self.fs.create_symlink("/mnt/usb_share/shortcut", "/mnt/usb_share/batch")
        self.printer_mock.get_selected_file.return_value = "batch/part.ctb"
        self.printer_mock.get_print_status.return_value = PrintStatus(
            state=PrinterState.PRINTING, current_byte=10, total_bytes=100
        )
        expect(self.bridge.delete([], ["/local/shortcut"])).to_equal(
            ["/local/shortcut"]
        )
        expect(os.path.lexists("/mnt/usb_share/shortcut")).to_equal(True)

    def test_delete_cannot_reach_a_transfer_that_began_meanwhile(self) -> None:
        with patch("mariner.server.providers.sdcp.bridge.remove_entry") as remove:
            remove.side_effect = FileNotFoundError("hidden by now")
            failures = self.bridge.delete(["/local/foobar.ctb"], [])
        expect(failures).to_equal(["/local/foobar.ctb"])
        remove.assert_called_once_with(pathlib.Path("/mnt/usb_share/foobar.ctb"))

    def test_start_print_of_a_file_that_is_gone(self) -> None:
        expect(self.bridge.start_print("/local/gone.ctb")).to_equal(
            int(constants.PrintCtrlAck.NOT_FOUND)
        )
        self.printer_mock.start_printing.assert_not_called()

    def test_delete_folders(self) -> None:
        self.fs.create_file("/mnt/usb_share/batch/a.ctb", contents=b"x")
        self.fs.create_file("/mnt/usb_share/batch/deep/b.ctb", contents=b"x")
        failures = self.bridge.delete([], ["/local/batch"])
        expect(failures).to_equal([])
        # Gone, and nothing left of the name it was moved aside under.
        expect(sorted(os.listdir("/mnt/usb_share"))).to_equal(["foobar.ctb"])

    def test_delete_does_not_hold_the_printer_while_a_folder_is_removed(self) -> None:
        self.fs.create_file("/mnt/usb_share/batch/a.ctb", contents=b"x")
        held: List[bool] = []
        real_rmtree: Callable[..., None] = cast(Callable[..., None], shutil.rmtree)

        def rmtree(path: Any, *args: Any, **kwargs: Any) -> None:
            held.append(cast(Any, printer_access._change_lock)._is_owned())
            real_rmtree(path, *args, **kwargs)

        with patch("mariner.server.providers.sdcp.bridge.shutil.rmtree", rmtree):
            self.bridge.delete([], ["/local/batch"])
        expect(held).to_equal([False])

    def test_a_folder_only_partly_removed_gets_its_name_back(self) -> None:
        self.fs.create_file("/mnt/usb_share/batch/a.ctb", contents=b"x")

        def rmtree(path: Any, *args: Any, **kwargs: Any) -> None:
            raise OSError("device busy")

        with patch("mariner.server.providers.sdcp.bridge.shutil.rmtree", rmtree):
            failures = self.bridge.delete([], ["/local/batch"])

        expect(failures).to_equal(["/local/batch"])
        # Still there under its own name, not stranded under a hidden one.
        expect(sorted(os.listdir("/mnt/usb_share"))).to_equal(["batch", "foobar.ctb"])
        expect(os.listdir("/mnt/usb_share/batch")).to_equal(["a.ctb"])

    def test_delete_refuses_a_name_that_is_not_valid_unicode(self) -> None:
        # A lone surrogate, which JSON can carry. The rest of the batch must
        # still be dealt with.
        failures = self.bridge.delete(["/local/\ud800.ctb", "/local/foobar.ctb"], [])
        expect(failures).to_equal(["/local/\ud800.ctb"])
        expect(pathlib.Path("/mnt/usb_share/foobar.ctb").exists()).to_equal(False)

    def test_start_print_refuses_a_name_that_is_not_valid_unicode(self) -> None:
        ack = self.bridge.start_print("/local/\ud800.ctb")
        expect(ack).to_equal(int(constants.PrintCtrlAck.NOT_FOUND))
        self.printer_mock.start_printing.assert_not_called()

    def test_start_print_sends_the_path_the_printer_knows(self) -> None:
        self.fs.create_file(
            "/mnt/usb_share/sub/part.ctb", contents=self.ctb_file_contents
        )
        for given, sent in (
            ("/local/foobar.ctb", "foobar.ctb"),
            ("/local/sub/../foobar.ctb", "foobar.ctb"),
            ("/local/./foobar.ctb", "foobar.ctb"),
            ("/local//mnt/usb_share/sub/part.ctb", "sub/part.ctb"),
        ):
            self.printer_mock.start_printing.reset_mock()
            # Each one as the first print of the day.
            printer_access.forget_everything()
            expect(self.bridge.start_print(given)).to_equal(
                int(constants.PrintCtrlAck.OK)
            )
            self.printer_mock.start_printing.assert_called_once_with(sent)

    def test_the_known_firmware_version_never_asks_the_printer(self) -> None:
        # It is what the discovery reply uses, from the event loop.
        self.printer_mock.get_firmware_version.return_value = "V4.4.3_LCDC"
        expect(self.bridge.known_firmware_version()).to_equal("V1.0.0")
        self.printer_mock.get_firmware_version.assert_not_called()

        # Once something else has read it, the real one is known.
        expect(self.bridge.firmware_version()).to_equal("V4.4.3_LCDC")
        expect(self.bridge.known_firmware_version()).to_equal("V4.4.3_LCDC")
        self.printer_mock.get_firmware_version.assert_called_once_with()

    def test_transfers_in_progress_are_out_of_reach(self) -> None:
        self.fs.create_file("/mnt/usb_share/.sdcp_uploads/abcd.part", contents=b"x")
        failures = self.bridge.delete(
            ["/local/.sdcp_uploads/abcd.part"], ["/local/.sdcp_uploads"]
        )
        expect(failures).to_equal(
            ["/local/.sdcp_uploads/abcd.part", "/local/.sdcp_uploads"]
        )
        expect(os.listdir("/mnt/usb_share/.sdcp_uploads")).to_equal(["abcd.part"])
        expect(self.bridge.list_files("/local/.sdcp_uploads")).to_equal([])

    def test_delete_removes_a_link_and_leaves_its_target(self) -> None:
        self.fs.create_symlink("/mnt/usb_share/link.ctb", "/mnt/usb_share/foobar.ctb")
        failures = self.bridge.delete(["/local/link.ctb"], [])
        expect(failures).to_equal([])
        expect(os.path.lexists("/mnt/usb_share/link.ctb")).to_equal(False)
        expect(pathlib.Path("/mnt/usb_share/foobar.ctb").exists()).to_equal(True)

    def test_delete_asks_the_printer_once_for_a_whole_batch(self) -> None:
        self.fs.create_file("/mnt/usb_share/a.ctb", contents=b"x")
        self.fs.create_file("/mnt/usb_share/b.ctb", contents=b"x")
        self.printer_mock.get_selected_file.return_value = ""
        self.printer_mock.get_print_status.return_value = PrintStatus(
            state=PrinterState.IDLE, counters_seen=True
        )
        failures = self.bridge.delete(["/local/a.ctb", "/local/b.ctb"], [])
        expect(failures).to_equal([])
        expect(self.printer_mock.get_print_status.call_count).to_equal(1)

    def test_delete_does_not_walk_a_string_character_by_character(self) -> None:
        # A client sending "FolderList": "a" must not delete the folder "a".
        self.fs.create_dir("/mnt/usb_share/a")
        failures = self.bridge.delete([], "ab")
        expect(failures).to_equal(["ab"])
        expect(pathlib.Path("/mnt/usb_share/a").is_dir()).to_equal(True)

    def test_delete_reports_entries_that_are_not_paths(self) -> None:
        failures = self.bridge.delete([42, None, {"a": 1}], [["x"]])
        expect(failures).to_equal([42, None, {"a": 1}, ["x"]])
        expect(pathlib.Path("/mnt/usb_share/foobar.ctb").exists()).to_equal(True)

    def test_delete_refuses_to_remove_root(self) -> None:
        failures = self.bridge.delete([], ["/local/"])
        expect(failures).to_equal(["/local/"])
        expect(pathlib.Path("/mnt/usb_share").is_dir()).to_equal(True)


class UploadManagerTest(TestCase):
    fs: FakeFilesystem

    def setUp(self) -> None:
        self.warned = expect_warnings(
            self,
            "mariner.server.providers.sdcp.bridge",
            "mariner.server.providers.sdcp.uploads",
            "mariner.server.refusals",
            "mariner.server.utils",
            "mariner.server.api",
            "",
        )
        _get_config.cache_clear()
        self.addCleanup(_get_config.cache_clear)
        self.setUpPyfakefs(additional_skip_names=["importlib.metadata"])
        self.fs.create_dir("/mnt/usb_share")
        self.manager = UploadManager(unless_in_use=_no_guard)

    def _upload(
        self,
        data: bytes,
        *,
        filename: str = "model.ctb",
        chunk_size: int = 1024,
        verify: bool = True,
        md5: str = "",
        upload_uuid: str = "abc",
    ) -> Any:
        digest = md5 or hashlib.md5(data).hexdigest()
        result = None
        for offset in range(0, len(data), chunk_size):
            end = offset + chunk_size
            result = self.manager.handle_chunk(
                upload_uuid=upload_uuid,
                filename=filename,
                offset=offset,
                total_size=len(data),
                expected_md5=digest,
                verify=verify,
                data=data[offset:end],
            )
            if not result.ok:
                return result
        return result

    def _chunk(self, manager: Any, offset: int, data: bytes, total: int) -> Any:
        return manager.handle_chunk(
            upload_uuid="abc",
            filename="model.ctb",
            offset=offset,
            total_size=total,
            expected_md5="",
            verify=False,
            data=data,
        )

    def test_upload_refuses_to_replace_the_file_being_printed(self) -> None:
        self.fs.create_file("/mnt/usb_share/model.ctb", contents=b"printing")
        manager = UploadManager(
            unless_in_use=_refusing_when(lambda path: path.name == "model.ctb")
        )
        result = self._chunk(manager, 0, b"new!", 8)
        expect(result.ok).to_equal(False)
        expect(result.error).to_equal(constants.UploadError.FILE_OPEN_FAILED)
        with open("/mnt/usb_share/model.ctb", "rb") as file:
            expect(file.read()).to_equal(b"printing")
        # Refused before anything was stored.
        expect(manager.is_transferring()).to_equal(False)
        expect(os.path.exists("/mnt/usb_share/.sdcp_uploads")).to_equal(False)

    def test_upload_refuses_when_the_print_starts_during_the_transfer(self) -> None:
        self.fs.create_file("/mnt/usb_share/model.ctb", contents=b"printing")
        printing = {"now": False}
        manager = UploadManager(
            unless_in_use=_refusing_when(lambda path: printing["now"])
        )
        expect(self._chunk(manager, 0, b"new!", 8).ok).to_equal(True)
        printing["now"] = True
        result = self._chunk(manager, 4, b"new!", 8)
        expect(result.ok).to_equal(False)
        expect(result.error).to_equal(constants.UploadError.FILE_OPEN_FAILED)
        with open("/mnt/usb_share/model.ctb", "rb") as file:
            expect(file.read()).to_equal(b"printing")
        expect(manager.is_transferring()).to_equal(False)
        # What was received is gone, and so is the folder it was kept in.
        expect(os.listdir("/mnt/usb_share")).to_equal(["model.ctb"])

    def test_the_log_says_why_a_transfer_was_refused(self) -> None:
        self.fs.create_file("/mnt/usb_share/model.ctb", contents=b"old")
        manager = UploadManager(
            unless_in_use=_refusing_when(
                lambda path: True, printer_access.Usage.PRINTER_UNREACHABLE
            )
        )
        with self.assertLogs(
            "mariner.server.providers.sdcp.uploads", level="WARNING"
        ) as logs:
            self._chunk(manager, 0, b"new!", 8)
        expect(len(logs.output)).to_equal(1)
        expect("printer unreachable" in logs.output[0]).to_equal(True)
        expect("prints" in logs.output[0]).to_equal(False)

    def test_restarting_a_transfer_onto_a_printing_file_drops_what_was_sent(
        self,
    ) -> None:
        printing = {"now": False}
        manager = UploadManager(
            unless_in_use=_refusing_when(lambda path: printing["now"])
        )
        expect(self._chunk(manager, 0, b"new!", 8).ok).to_equal(True)
        printing["now"] = True
        expect(self._chunk(manager, 0, b"new!", 8).ok).to_equal(False)
        expect(manager.is_transferring()).to_equal(False)

    def test_a_transfer_reusing_an_id_cannot_touch_one_being_moved_into_place(
        self,
    ) -> None:
        # While the first transfer waits for the printer before its final
        # move, a second one arrives under the same id (clients that send
        # none all share "default"). Each must end up whole, under its name.
        manager: Any = None
        checks_of_first: List[str] = []

        @contextmanager
        def guard(path: pathlib.Path) -> Iterator[None]:
            if path.name == "first.ctb":
                checks_of_first.append("check")
            # The second check of first.ctb is the one made at its final
            # move, after its session has left the table.
            if path.name == "first.ctb" and len(checks_of_first) == 2:
                started = manager.handle_chunk(
                    upload_uuid="default",
                    filename="second.ctb",
                    offset=0,
                    total_size=8,
                    expected_md5="",
                    verify=False,
                    data=b"BBBB",
                )
                expect(started.ok).to_equal(True)
            yield

        manager = UploadManager(unless_in_use=guard)
        first = manager.handle_chunk(
            upload_uuid="default",
            filename="first.ctb",
            offset=0,
            total_size=4,
            expected_md5="",
            verify=False,
            data=b"AAAA",
        )
        expect(first.completed).to_equal(True)
        second = manager.handle_chunk(
            upload_uuid="default",
            filename="second.ctb",
            offset=4,
            total_size=8,
            expected_md5="",
            verify=False,
            data=b"BBBB",
        )
        expect(second.completed).to_equal(True)

        with open("/mnt/usb_share/first.ctb", "rb") as file:
            expect(file.read()).to_equal(b"AAAA")
        with open("/mnt/usb_share/second.ctb", "rb") as file:
            expect(file.read()).to_equal(b"BBBBBBBB")
        expect(os.path.exists("/mnt/usb_share/.sdcp_uploads")).to_equal(False)

    def test_one_transfer_finishing_leaves_another_being_moved_alone(self) -> None:
        # A small transfer completes, and cleans up, while a big one is still
        # waiting for the printer before its final move.
        manager: Any = None
        checks_of_big: List[str] = []

        @contextmanager
        def guard(path: pathlib.Path) -> Iterator[None]:
            if path.name == "big.ctb":
                checks_of_big.append("check")
            # The second check of big.ctb is the one made at its final move.
            if path.name == "big.ctb" and len(checks_of_big) == 2:
                small = manager.handle_chunk(
                    upload_uuid="small",
                    filename="small.ctb",
                    offset=0,
                    total_size=4,
                    expected_md5="",
                    verify=False,
                    data=b"tiny",
                )
                expect(small.completed).to_equal(True)
            yield

        manager = UploadManager(unless_in_use=guard)
        big = manager.handle_chunk(
            upload_uuid="big",
            filename="big.ctb",
            offset=0,
            total_size=4,
            expected_md5="",
            verify=False,
            data=b"HUGE",
        )
        expect(big.completed).to_equal(True)
        with open("/mnt/usb_share/big.ctb", "rb") as file:
            expect(file.read()).to_equal(b"HUGE")
        with open("/mnt/usb_share/small.ctb", "rb") as file:
            expect(file.read()).to_equal(b"tiny")

    def test_by_default_the_manager_asks_the_printer(self) -> None:
        # The wiring used in production: no stand-ins for the in-use checks.
        self.fs.create_file("/mnt/usb_share/model.ctb", contents=b"printing")
        printer_access.forget_everything()
        printer_mock = Mock(spec=ChiTuPrinter)
        printer_mock.__enter__ = Mock(return_value=printer_mock)
        printer_mock.__exit__ = Mock(return_value=None)
        printer_mock.get_print_status.return_value = PrintStatus(
            state=PrinterState.PRINTING,
            current_byte=10,
            total_bytes=100,
            counters_seen=True,
        )
        printer_mock.get_selected_file.return_value = "model.ctb"
        with patch(
            "mariner.server.printer_access.ChiTuPrinter", return_value=printer_mock
        ):
            result = self._chunk(UploadManager(), 0, b"new!", 4)
            other = UploadManager().handle_chunk(
                upload_uuid="abc",
                filename="other.ctb",
                offset=0,
                total_size=4,
                expected_md5="",
                verify=False,
                data=b"new!",
            )
        printer_access.forget_everything()

        expect(result.ok).to_equal(False)
        expect(result.error).to_equal(constants.UploadError.FILE_OPEN_FAILED)
        with open("/mnt/usb_share/model.ctb", "rb") as file:
            expect(file.read()).to_equal(b"printing")
        expect(other.completed).to_equal(True)

    def test_the_printer_is_never_queried_with_the_upload_lock_held(self) -> None:
        # The SDCP event loop calls is_transferring(), which takes that lock.
        # A serial conversation can take seconds; holding the lock across it
        # would freeze every connected client.
        manager: Any = None
        observed: List[bool] = []

        @contextmanager
        def unless_in_use(path: pathlib.Path) -> Iterator[None]:
            observed.append(manager._lock.locked())
            yield

        manager = UploadManager(unless_in_use=unless_in_use)
        expect(self._chunk(manager, 0, b"new!", 8).ok).to_equal(True)
        expect(self._chunk(manager, 4, b"new!", 8).completed).to_equal(True)
        expect(observed).to_equal([False, False])

    def test_upload_id_cannot_name_a_path(self) -> None:
        self.fs.create_dir("/mnt/outside")
        for upload_uuid in (
            "../../outside/escaped",
            "/mnt/outside/absolute",
            "a/b",
            "..",
            "",
            "x" * 65,
        ):
            result = self._upload(b"x" * 64, upload_uuid=upload_uuid)
            expect(result.ok).to_equal(False)
        expect(os.listdir("/mnt/outside")).to_equal([])
        expect(os.path.exists("/mnt/usb_share/model.ctb")).to_equal(False)

    def test_upload_id_accepts_the_shapes_clients_send(self) -> None:
        for upload_uuid in (
            "default",
            "3f2b8c1e-9d4a-4f6b-8a1c-2e5d7f9b0a13",
            "3f2b8c1e9d4a4f6b8a1c2e5d7f9b0a13",
        ):
            result = self._upload(b"x" * 64, upload_uuid=upload_uuid)
            expect(result.completed).to_equal(True)

    def test_single_chunk_upload(self) -> None:
        payload = b"x" * 512
        with patch("mariner.server.home_assistant.tell") as told:
            watch = Watch()
            watch.look()
            result = self._upload(payload)
            # The watch of the folder does not tell of it a second time.
            for _ in range(8):
                watch.look()
        told.assert_called_once_with(Event.FILE_RECEIVED, "model.ctb")
        expect(result.ok).to_equal(True)
        expect(result.completed).to_equal(True)
        expect(result.filename).to_equal("model.ctb")
        expect(pathlib.Path("/mnt/usb_share/model.ctb").read_bytes()).to_equal(payload)

    def test_multi_chunk_upload_is_reassembled_in_order(self) -> None:
        payload = bytes(range(256)) * 40
        result = self._upload(payload, chunk_size=1024)
        expect(result.ok).to_equal(True)
        expect(result.completed).to_equal(True)
        expect(pathlib.Path("/mnt/usb_share/model.ctb").read_bytes()).to_equal(payload)

    def test_transferring_flag_tracks_active_upload(self) -> None:
        expect(self.manager.is_transferring()).to_equal(False)
        self.manager.handle_chunk(
            upload_uuid="abc",
            filename="model.ctb",
            offset=0,
            total_size=2048,
            expected_md5="",
            verify=False,
            data=b"y" * 1024,
        )
        expect(self.manager.is_transferring()).to_equal(True)
        self.manager.handle_chunk(
            upload_uuid="abc",
            filename="model.ctb",
            offset=1024,
            total_size=2048,
            expected_md5="",
            verify=False,
            data=b"y" * 1024,
        )
        expect(self.manager.is_transferring()).to_equal(False)

    def test_padding_past_total_size_is_dropped(self) -> None:
        # ChiTuBox pads the final packet. Writing the padding makes the file
        # longer than the original, which breaks encrypted CTB parsing since
        # its checksum is read by seeking back from the end.
        payload = b"real-ctb-payload" * 8
        result = self.manager.handle_chunk(
            upload_uuid="abc",
            filename="model.ctb",
            offset=0,
            total_size=len(payload),
            expected_md5="",
            verify=False,
            data=payload + b"\x00\x01\x02\x03",
        )
        expect(result.ok).to_equal(True)
        expect(result.completed).to_equal(True)
        landed = pathlib.Path("/mnt/usb_share/model.ctb").read_bytes()
        expect(len(landed)).to_equal(len(payload))
        expect(landed).to_equal(payload)

    def test_padding_on_the_last_of_several_chunks_is_dropped(self) -> None:
        payload = bytes(range(256)) * 8
        half = len(payload) // 2
        self.manager.handle_chunk(
            upload_uuid="abc",
            filename="model.ctb",
            offset=0,
            total_size=len(payload),
            expected_md5="",
            verify=False,
            data=payload[:half],
        )
        result = self.manager.handle_chunk(
            upload_uuid="abc",
            filename="model.ctb",
            offset=half,
            total_size=len(payload),
            expected_md5="",
            verify=False,
            data=payload[half:] + b"\xde\xad\xbe\xef",
        )
        expect(result.completed).to_equal(True)
        expect(pathlib.Path("/mnt/usb_share/model.ctb").read_bytes()).to_equal(payload)

    def test_md5_is_checked_against_the_unpadded_file(self) -> None:
        payload = b"exactly-this-content" * 4
        digest = hashlib.md5(payload).hexdigest()
        result = self.manager.handle_chunk(
            upload_uuid="abc",
            filename="model.ctb",
            offset=0,
            total_size=len(payload),
            expected_md5=digest,
            verify=True,
            data=payload + b"\x00\x00\x00\x00",
        )
        expect(result.ok).to_equal(True)
        expect(result.md5_failed).to_equal(False)

    def test_offset_mismatch_is_rejected(self) -> None:
        self.manager.handle_chunk(
            upload_uuid="abc",
            filename="model.ctb",
            offset=0,
            total_size=4096,
            expected_md5="",
            verify=False,
            data=b"z" * 1024,
        )
        result = self.manager.handle_chunk(
            upload_uuid="abc",
            filename="model.ctb",
            offset=9999,
            total_size=4096,
            expected_md5="",
            verify=False,
            data=b"z" * 1024,
        )
        expect(result.ok).to_equal(False)
        expect(result.error).to_equal(int(constants.UploadError.OFFSET_MISMATCH))

    def test_negative_offset_is_rejected(self) -> None:
        result = self.manager.handle_chunk(
            upload_uuid="abc",
            filename="model.ctb",
            offset=-1,
            total_size=10,
            expected_md5="",
            verify=False,
            data=b"z",
        )
        expect(result.ok).to_equal(False)
        expect(result.error).to_equal(int(constants.UploadError.OFFSET_ERROR))

    def test_md5_mismatch_discards_the_file(self) -> None:
        result = self._upload(b"q" * 256, md5="0" * 32)
        expect(result.ok).to_equal(False)
        expect(result.md5_failed).to_equal(True)
        # Neither the file nor anything it was assembled from remains.
        expect(os.listdir("/mnt/usb_share")).to_equal([])

    def _send(
        self,
        offset: int,
        data: bytes,
        *,
        filename: str = "model.ctb",
        total: int = 8,
        client: str = "",
        md5: str = "",
        upload_uuid: str = "default",
    ) -> Any:
        return self.manager.handle_chunk(
            upload_uuid=upload_uuid,
            filename=filename,
            offset=offset,
            total_size=total,
            expected_md5=md5,
            verify=False,
            data=data,
            client=client,
        )

    def _stored(self, name: str) -> bytes:
        with open(f"/mnt/usb_share/{name}", "rb") as file:
            return file.read()

    def test_a_chunk_for_another_file_does_not_join_a_transfer(self) -> None:
        expect(self._send(0, b"AAAA", filename="one.ctb").ok).to_equal(True)

        stray = self._send(4, b"BBBB", filename="two.ctb")
        expect(stray.ok).to_equal(False)
        expect(stray.error).to_equal(int(constants.UploadError.OFFSET_MISMATCH))
        other_size = self._send(4, b"BBBB", filename="one.ctb", total=12)
        expect(other_size.ok).to_equal(False)

        # The transfer it tried to join is unharmed.
        expect(self._send(4, b"AAAA", filename="one.ctb").completed).to_equal(True)
        expect(self._stored("one.ctb")).to_equal(b"AAAAAAAA")

    def test_a_transfer_restarted_for_another_file_gets_none_of_the_first(
        self,
    ) -> None:
        # Two clients, neither of which sends an id, behind one address.
        expect(self._send(0, b"AAAA", filename="one.ctb").ok).to_equal(True)
        expect(self._send(0, b"BBBB", filename="two.ctb").ok).to_equal(True)

        late = self._send(4, b"AAAA", filename="one.ctb")
        expect(late.ok).to_equal(False)

        expect(self._send(4, b"BBBB", filename="two.ctb").completed).to_equal(True)
        expect(self._stored("two.ctb")).to_equal(b"BBBBBBBB")
        expect(os.path.exists("/mnt/usb_share/one.ctb")).to_equal(False)

    def test_two_clients_sharing_an_id_do_not_share_a_transfer(self) -> None:
        # Same id, same name, same size: only the address tells them apart.
        expect(self._send(0, b"AAAA", client="10.0.0.1").ok).to_equal(True)
        expect(self._send(0, b"BBBB", client="10.0.0.2").ok).to_equal(True)
        expect(self._send(4, b"AAAA", client="10.0.0.1").completed).to_equal(True)
        expect(self._stored("model.ctb")).to_equal(b"AAAAAAAA")
        expect(self._send(4, b"BBBB", client="10.0.0.2").completed).to_equal(True)
        expect(self._stored("model.ctb")).to_equal(b"BBBBBBBB")
        expect(os.listdir("/mnt/usb_share")).to_equal(["model.ctb"])

    def test_so_many_at_once_from_one_client_and_no_more(self) -> None:
        # Each holds a file open and part of the drive.
        def begin(client: str, number: int) -> bool:
            return self._send(0, b"AAAA", client=client, upload_uuid=f"id-{number}").ok

        for number in range(TRANSFERS_PER_CLIENT):
            expect(begin("10.0.0.1", number)).to_equal(True)
        expect(begin("10.0.0.1", 99)).to_equal(False)
        # Begun again, one of them takes no more room than it had.
        expect(begin("10.0.0.1", 0)).to_equal(True)
        # Another client has room of its own, up to so many in all.
        others = [begin(f"10.0.1.{n}", 0) for n in range(TRANSFERS)]
        expect(others.count(True)).to_equal(TRANSFERS - TRANSFERS_PER_CLIENT)
        expect(self.manager.terminate("id-0", "10.0.0.1")).to_equal(0)
        expect(begin("10.0.0.1", 99)).to_equal(True)

    def test_terminate_ends_the_transfer_of_the_client_that_asks_only(self) -> None:
        self._send(0, b"AAAA", client="10.0.0.1")
        self._send(0, b"BBBB", client="10.0.0.2")

        expect(self.manager.terminate("default", "10.0.0.9")).to_equal(
            int(constants.FileTransferAck.NOT_TRANSFER)
        )
        expect(self.manager.terminate("default", "10.0.0.1")).to_equal(
            int(constants.FileTransferAck.SUCCESS)
        )

        # The other client's transfer goes on to its end.
        expect(self._send(4, b"BBBB", client="10.0.0.2").completed).to_equal(True)
        expect(self._stored("model.ctb")).to_equal(b"BBBBBBBB")
        expect(os.listdir("/mnt/usb_share")).to_equal(["model.ctb"])

    def test_a_chunk_from_the_middle_of_no_transfer_does_not_ask_the_printer(
        self,
    ) -> None:
        self.fs.create_file("/mnt/usb_share/model.ctb", contents=b"old")
        asked: List[Any] = []

        @contextmanager
        def guard(path: Any) -> Iterator[None]:
            asked.append(path)
            yield

        manager = UploadManager(unless_in_use=guard)
        result = self._chunk(manager, 4, b"new!", 8)
        expect(result.error).to_equal(int(constants.UploadError.OFFSET_MISMATCH))
        expect(asked).to_equal([])

    def test_transfers_are_not_led_elsewhere_by_a_link(self) -> None:
        # Where .sdcp_uploads is a link, nothing is written through it.
        self.fs.create_dir("/mnt/elsewhere")
        self.fs.create_symlink("/mnt/usb_share/.sdcp_uploads", "/mnt/elsewhere")
        result = self._send(0, b"AAAA")
        expect(result.ok).to_equal(False)
        expect(result.error).to_equal(int(constants.UploadError.FILE_OPEN_FAILED))
        expect(os.listdir("/mnt/elsewhere")).to_equal([])
        expect(self.manager.is_transferring()).to_equal(False)

    def test_a_chunk_from_the_middle_of_no_transfer_leaves_nothing(self) -> None:
        # Its transfer was abandoned or terminated, or never began.
        result = self._send(4, b"AAAA")
        expect(result.ok).to_equal(False)
        expect(result.error).to_equal(int(constants.UploadError.OFFSET_MISMATCH))
        expect(self.manager.is_transferring()).to_equal(False)
        expect(os.listdir("/mnt/usb_share")).to_equal([])

    def test_a_transfer_left_unfinished_is_dropped_after_a_while(self) -> None:
        with patch("mariner.server.providers.sdcp.uploads.time.monotonic") as clock:
            clock.return_value = 1000.0
            expect(self._send(0, b"AAAA").ok).to_equal(True)

            clock.return_value = 1000.0 + uploads.IDLE_TRANSFER_SECS - 1
            expect(self.manager.is_transferring()).to_equal(True)

            clock.return_value = 1000.0 + uploads.IDLE_TRANSFER_SECS + 1
            expect(self.manager.is_transferring()).to_equal(False)
        expect(os.listdir("/mnt/usb_share")).to_equal([])

    def test_each_chunk_gives_a_transfer_more_time(self) -> None:
        with patch("mariner.server.providers.sdcp.uploads.time.monotonic") as clock:
            clock.return_value = 1000.0
            self._send(0, b"AAAA", total=12)
            clock.return_value = 1000.0 + uploads.IDLE_TRANSFER_SECS - 1
            self._send(4, b"AAAA", total=12)
            clock.return_value = 1000.0 + uploads.IDLE_TRANSFER_SECS + 10
            expect(self._send(8, b"AAAA", total=12).completed).to_equal(True)
        expect(self._stored("model.ctb")).to_equal(b"AAAAAAAAAAAA")

    def test_a_new_transfer_clears_out_the_ones_left_unfinished(self) -> None:
        with patch("mariner.server.providers.sdcp.uploads.time.monotonic") as clock:
            clock.return_value = 1000.0
            self._send(0, b"AAAA", client="10.0.0.1")
            clock.return_value = 1000.0 + uploads.IDLE_TRANSFER_SECS + 1
            self._send(0, b"BBBB", client="10.0.0.2")
            expect(len(os.listdir("/mnt/usb_share/.sdcp_uploads"))).to_equal(1)

    def test_a_declared_md5_that_is_not_one_is_refused(self) -> None:
        with self.assertLogs(
            "mariner.server.providers.sdcp.uploads", level="INFO"
        ) as logs:
            result = self._send(0, b"AAAA", md5="abc\nWARNING forged line")
        expect(result.ok).to_equal(False)
        expect(result.error).to_equal(int(constants.UploadError.UNKNOWN))
        for record in logs.records:
            expect("\n" in record.getMessage()).to_equal(False)
        expect(os.listdir("/mnt/usb_share")).to_equal([])

    def test_a_declared_md5_is_accepted_in_either_case(self) -> None:
        digest = hashlib.md5(b"AAAAAAAA").hexdigest().upper()
        result = self.manager.handle_chunk(
            upload_uuid="abc",
            filename="model.ctb",
            offset=0,
            total_size=8,
            expected_md5=digest,
            verify=True,
            data=b"AAAAAAAA",
        )
        expect(result.completed).to_equal(True)

    def test_a_transfer_whose_last_bytes_could_not_be_stored_is_not_complete(
        self,
    ) -> None:
        # The end of the last chunk is only written out when the file is
        # closed. With no room left for it, the file on disk is short,
        # whatever the checksum of what was received says.
        self.fs.create_file("/mnt/usb_share/model.ctb", contents=b"previous")
        self._send(0, b"AAAA")
        session = next(iter(self.manager._sessions.values()))
        session.handle.close()
        session.handle = Mock(close=Mock(side_effect=OSError(28, "No space left")))

        result = self._send(4, b"AAAA")

        expect(result.ok).to_equal(False)
        expect(result.completed).to_equal(False)
        expect(result.error).to_equal(int(constants.UploadError.FILE_OPEN_FAILED))
        expect(self._stored("model.ctb")).to_equal(b"previous")
        expect(os.listdir("/mnt/usb_share")).to_equal(["model.ctb"])
        expect(self.manager.is_transferring()).to_equal(False)

    def test_a_failed_write_leaves_nothing_behind(self) -> None:
        self._send(0, b"AAAA")
        session = next(iter(self.manager._sessions.values()))
        session.handle.close()
        session.handle = Mock(write=Mock(side_effect=OSError("disk full")))
        result = self._send(4, b"AAAA")
        expect(result.ok).to_equal(False)
        expect(os.listdir("/mnt/usb_share")).to_equal([])

    def test_a_move_that_fails_in_an_unforeseen_way_leaves_nothing(self) -> None:
        # The transfer is out of the table by then: nothing else would
        # ever remove what it received.
        @contextmanager
        def broken_guard(path: Any) -> Iterator[None]:
            raise RuntimeError("the terminal failed")
            yield

        manager = UploadManager(unless_in_use=_no_guard)
        expect(self._chunk(manager, 0, b"new!", 8).ok).to_equal(True)
        manager._unless_in_use = broken_guard
        with self.assertRaises(RuntimeError):
            self._chunk(manager, 4, b"new!", 8)
        expect(os.listdir("/mnt/usb_share")).to_equal([])

    def test_upload_onto_a_link_replaces_the_link_and_not_its_target(self) -> None:
        self.fs.create_file("/mnt/usb_share/sub/notes.txt", contents=b"notes")
        self.fs.create_symlink(
            "/mnt/usb_share/model.ctb", "/mnt/usb_share/sub/notes.txt"
        )
        expect(self._send(0, b"AAAAAAAA").completed).to_equal(True)
        expect(self._stored("sub/notes.txt")).to_equal(b"notes")
        expect(os.path.islink("/mnt/usb_share/model.ctb")).to_equal(False)
        expect(self._stored("model.ctb")).to_equal(b"AAAAAAAA")

    def test_md5_is_not_checked_when_verification_is_off(self) -> None:
        result = self._upload(b"q" * 256, md5="0" * 32, verify=False)
        expect(result.ok).to_equal(True)
        expect(result.completed).to_equal(True)

    def test_unsupported_extension_is_rejected(self) -> None:
        result = self._upload(b"data", filename="notes.txt")
        expect(result.ok).to_equal(False)
        expect(result.format_failed).to_equal(True)

    def test_filename_with_parentheses_is_preserved(self) -> None:
        # ChiTuBox names files like "model_6(1).stl_....ctb" and then asks to
        # print under that exact name. Rewriting it on upload leaves the print
        # command looking for a file that does not exist.
        name = "a-precise-chimney_6(1).stl_1_0.050_2.500.ctb"
        result = self._upload(b"data" * 64, filename=name)
        expect(result.ok).to_equal(True)
        expect(result.filename).to_equal(name)
        expect((pathlib.Path("/mnt/usb_share") / name).exists()).to_equal(True)

    def test_filename_with_spaces_and_unicode_is_preserved(self) -> None:
        name = "my model éà.ctb"
        result = self._upload(b"data" * 64, filename=name)
        expect(result.ok).to_equal(True)
        expect((pathlib.Path("/mnt/usb_share") / name).exists()).to_equal(True)

    def test_filename_with_a_path_separator_is_rejected(self) -> None:
        result = self._upload(b"data" * 64, filename="../../etc/passwd.ctb")
        expect(result.ok).to_equal(False)
        expect(result.format_failed).to_equal(True)
        expect(pathlib.Path("/mnt/usb_share/passwd.ctb").exists()).to_equal(False)

    def test_filename_with_a_backslash_is_rejected(self) -> None:
        result = self._upload(b"data" * 64, filename="..\\..\\evil.ctb")
        expect(result.ok).to_equal(False)
        expect(result.format_failed).to_equal(True)

    def test_restarting_at_offset_zero_resets_the_transfer(self) -> None:
        self.manager.handle_chunk(
            upload_uuid="abc",
            filename="model.ctb",
            offset=0,
            total_size=4096,
            expected_md5="",
            verify=False,
            data=b"a" * 1024,
        )
        payload = b"b" * 2048
        result = self._upload(payload, chunk_size=2048, verify=True)
        expect(result.ok).to_equal(True)
        expect(pathlib.Path("/mnt/usb_share/model.ctb").read_bytes()).to_equal(payload)
        # Nothing of the transfer that was started over is left.
        leftovers = [
            name
            for _, _, names in os.walk("/mnt/usb_share")
            for name in names
            if name != "model.ctb"
        ]
        expect(leftovers).to_equal([])

    def test_a_file_of_no_announced_size_is_refused(self) -> None:
        # It could never be complete, and would be written without end.
        result = self.manager.handle_chunk(
            upload_uuid="abc",
            filename="model.ctb",
            offset=0,
            total_size=0,
            expected_md5="",
            verify=False,
            data=b"x" * 100,
        )
        expect(result.ok).to_equal(False)
        expect(os.listdir("/mnt/usb_share")).to_equal([])

    def test_a_file_announced_larger_than_allowed_is_refused_at_once(self) -> None:
        with patch(
            "mariner.server.providers.sdcp.uploads.config.get_max_upload_bytes",
            return_value=4096,
        ):
            result = self.manager.handle_chunk(
                upload_uuid="abc",
                filename="model.ctb",
                offset=0,
                total_size=4097,
                expected_md5="",
                verify=False,
                data=b"x" * 100,
            )
            expect(result.ok).to_equal(False)
            expect(os.listdir("/mnt/usb_share")).to_equal([])
            allowed = self.manager.handle_chunk(
                upload_uuid="abd",
                filename="model.ctb",
                offset=0,
                total_size=4096,
                expected_md5="",
                verify=False,
                data=b"x" * 100,
            )
            expect(allowed.ok).to_equal(True)

    def test_terminate_without_transfer(self) -> None:
        ack = self.manager.terminate("nope")
        expect(ack).to_equal(int(constants.FileTransferAck.NOT_TRANSFER))

    def test_terminate_active_transfer(self) -> None:
        self.manager.handle_chunk(
            upload_uuid="abc",
            filename="model.ctb",
            offset=0,
            total_size=4096,
            expected_md5="",
            verify=False,
            data=b"a" * 1024,
        )
        ack = self.manager.terminate("abc")
        expect(ack).to_equal(int(constants.FileTransferAck.SUCCESS))
        expect(self.manager.is_transferring()).to_equal(False)
        expect(pathlib.Path("/mnt/usb_share/model.ctb").exists()).to_equal(False)


class _ClosingWebSocket:
    """A socket the peer closed between its ping and our reply."""

    closed: bool = False
    sent: int = 0

    async def send_str(self, text: str) -> None:
        self.sent += 1
        raise ClientConnectionResetError("Cannot write to closing transport")


class _OpenWebSocket:
    closed: bool = False

    def __init__(self) -> None:
        self.sent: List[str] = []

    async def send_str(self, text: str) -> None:
        self.sent.append(text)


class ServiceHeartbeatTest(IsolatedAsyncioTestCase):
    service: SDCPService

    def setUp(self) -> None:
        self.warned = expect_warnings(
            self,
            "mariner.server.providers.sdcp.bridge",
            "mariner.server.providers.sdcp.uploads",
            "mariner.server.refusals",
            "mariner.server.utils",
            "mariner.server.api",
            "",
        )
        _get_config.cache_clear()
        self.addCleanup(_get_config.cache_clear)
        # __init__ reads config and may open a history file; the send paths
        # under test need none of that.
        self.service = SDCPService.__new__(SDCPService)
        self.service._clients = set()

    async def test_ping_is_answered_with_pong(self) -> None:
        ws = _OpenWebSocket()
        await self.service._handle_text(cast(Any, ws), "ping")
        expect(ws.sent).to_equal(["pong"])

    async def test_quoted_ping_is_answered_with_pong(self) -> None:
        ws = _OpenWebSocket()
        await self.service._handle_text(cast(Any, ws), '"ping"')
        expect(ws.sent).to_equal(["pong"])

    async def test_pong_to_a_closing_socket_drops_the_client(self) -> None:
        # aiohttp raises from send_str when the peer has gone away. Letting
        # that escape aborts the read loop with an ERROR traceback for what
        # is an ordinary disconnect.
        ws = _ClosingWebSocket()
        self.service._clients.add(cast(Any, ws))
        await self.service._handle_text(cast(Any, ws), "ping")
        expect(ws.sent).to_equal(1)
        expect(len(self.service._clients)).to_equal(0)


class _UploadedFile:
    filename = "model.ctb"

    def __init__(self, data: bytes) -> None:
        import io

        self.file = io.BytesIO(data)


class _UploadRequest:
    """What ``_handle_upload`` reads from an aiohttp request."""

    headers: Any = {}

    def __init__(self, remote: str, form: Any) -> None:
        self.remote = remote
        self._form = form

    async def post(self) -> Any:
        return self._form


class ServiceUploadTest(IsolatedAsyncioTestCase):
    async def test_the_address_of_the_client_goes_with_each_chunk(self) -> None:
        service = SDCPService.__new__(SDCPService)
        service._uploads = Mock(spec=UploadManager)
        cast(Mock, service._uploads.handle_chunk).return_value = uploads.ChunkResult(
            ok=True
        )

        async def run_now(function: Any, *args: Any) -> Any:
            return function(*args)

        with patch.object(service, "_in_executor", run_now):
            request = _UploadRequest(
                "192.168.1.20",
                {"File": _UploadedFile(b"AAAA"), "TotalSize": "8", "Offset": "0"},
            )
            await service._handle_upload(cast(Any, request))

        sent = cast(Mock, service._uploads.handle_chunk).call_args.kwargs
        expect(sent["client"]).to_equal("192.168.1.20")
        expect(sent["upload_uuid"]).to_equal("default")
        expect(sent["data"]).to_equal(b"AAAA")


from mariner.server import refusals  # noqa: E402


class _BrowserRequest:
    def __init__(self, headers: Any) -> None:
        self.headers = headers
        self.path = "/websocket"
        self.remote = "192.168.1.99"
        self.method = "GET"


class ServiceOddMessagesTest(IsolatedAsyncioTestCase):
    async def test_a_message_that_is_not_an_object_is_passed_over(self) -> None:
        # Valid JSON all the same: a list, a number, a word.
        service = SDCPService.__new__(SDCPService)
        socket = Mock()
        for text in ("[1, 2]", "3", '"word"', "null", '{"Data": [1]}', '{"Data": 3}'):
            with self.assertLogs(
                "mariner.server.providers.sdcp.service", level="WARNING"
            ):
                await service._handle_text(cast(Any, socket), text)

    async def test_inner_data_that_is_not_an_object_counts_as_empty(self) -> None:
        service: SDCPService = SDCPService.__new__(SDCPService)

        async def noop(*args: Any) -> None:
            cast(Any, service)._seen.append(args[2])

        service._seen = []  # type: ignore[attr-defined]
        service._dispatch = noop  # type: ignore[method-assign]
        for inner in ([1], "text", 5):
            await service._handle_text(
                cast(Any, Mock()),
                json.dumps({"Data": {"Cmd": 386, "Data": inner}}),
            )
        expect(service._seen).to_equal([{}, {}, {}])  # type: ignore[attr-defined]


class ServiceCrossSiteTest(IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.warned = expect_warnings(self, "mariner.server.refusals")

    async def _answered(self, headers: Any) -> Any:
        from mariner.server.providers.sdcp.service import refuse_other_sites

        from aiohttp import web

        async def handler(request: Any) -> Any:
            return web.Response(text="served")

        return await refuse_other_sites(cast(Any, _BrowserRequest(headers)), handler)

    async def test_a_slicer_is_served(self) -> None:
        for headers in (
            {"Host": "192.168.1.20:3030"},
            # One built as a desktop application may give an origin of its
            # own kind.
            {"Host": "192.168.1.20:3030", "Origin": "app://slicer"},
        ):
            response = await self._answered(headers)
            expect(response.status).to_equal(200)

    async def test_a_slicer_on_the_internet_is_not_served(self) -> None:
        # SDCP gives no password: nothing of it is for who is not on the
        # local network, should its port ever be let through a router.
        request = _BrowserRequest({"Host": "192.168.1.20:3030"})
        request.remote = "203.0.113.5"
        from mariner.server.providers.sdcp.service import refuse_other_sites

        async def handler(request: Any) -> Any:
            raise AssertionError("served")

        refusals.said.clear()
        with self.assertLogs("mariner.server.refusals", level="WARNING"):
            response = await refuse_other_sites(cast(Any, request), handler)
        expect(response.status).to_equal(403)
        expect(json.loads(response.body)["code"]).to_equal("local_network_only")

    async def test_a_refusal_says_who_was_refused(self) -> None:
        # Should a slicer be turned away, the log must tell enough to see it.
        headers = {"Host": "192.168.1.20:3030", "Origin": "http://evil.example\nX"}
        refusals.said.clear()
        with self.assertLogs("mariner.server.refusals", level="WARNING") as logs:
            await self._answered(headers)
        message = logs.records[0].getMessage()
        expect("evil.example" in message).to_equal(True)
        expect("192.168.1.99" in message).to_equal(True)
        expect("\n" in message).to_equal(False)

    async def test_a_refusal_says_what_gave_the_page_away(self) -> None:
        for headers, told in (
            ({"Referer": "http://evil.example/page"}, 'SDCP: refused GET "/websocket"'),
            ({"Referer": "http://evil.example/page"}, "http://evil.example"),
            ({"Sec-Fetch-Site": "cross-site"}, "cross-site"),
        ):
            refusals.said.clear()
            with self.assertLogs("mariner.server.refusals", level="WARNING") as logs:
                await self._answered({"Host": "192.168.1.20:3030", **headers})
            expect(told in logs.records[0].getMessage()).to_equal(True)

    async def test_an_answer_that_is_an_error_is_not_for_other_sites_either(
        self,
    ) -> None:
        from aiohttp import web

        from mariner.server.providers.sdcp.service import refuse_other_sites

        async def handler(request: Any) -> Any:
            raise web.HTTPNotFound()

        request = cast(Any, _BrowserRequest({"Host": "192.168.1.20:3030"}))
        with self.assertRaises(web.HTTPNotFound) as raised:
            await refuse_other_sites(request, handler)
        headers = raised.exception.headers
        expect(headers["Cross-Origin-Resource-Policy"]).to_equal("same-origin")
        expect(headers["X-Content-Type-Options"]).to_equal("nosniff")

    async def test_refusals_do_not_fill_the_log(self) -> None:
        # A page can have a browser knock without end.
        refusals.said.clear()
        headers = {
            "Host": "192.168.1.20:3030",
            "Origin": "http://e.example/" + "x" * 5000,
        }
        with self.assertLogs("mariner.server.refusals", level="WARNING") as logs:
            for _ in range(50):
                await self._answered(headers)
        expect(len(logs.records)).to_equal(1)
        expect(len(logs.records[0].getMessage()) < 600).to_equal(True)
        # Said again once time has passed, with how many there were.
        with patch.object(
            refusals.time, "monotonic", return_value=10**9
        ), self.assertLogs("mariner.server.refusals", level="WARNING") as logs:
            await self._answered(headers)
        expect("49" in logs.records[0].getMessage()).to_equal(True)

    async def test_answers_are_not_for_other_sites_to_load(self) -> None:
        from aiohttp import web

        from mariner.server.providers.sdcp.service import refuse_other_sites

        async def handler(request: Any) -> Any:
            return web.Response(body=b"picture", content_type="image/png")

        for headers in ({"Host": "192.168.1.20:3030"}, {"Host": "evil.example"}):
            response = await refuse_other_sites(
                cast(Any, _BrowserRequest(headers)), handler
            )
            expect(response.headers["Cross-Origin-Resource-Policy"]).to_equal(
                "same-origin"
            )
            expect(response.headers["X-Content-Type-Options"]).to_equal("nosniff")

    async def test_every_route_of_the_service_goes_through_the_check(self) -> None:
        from mariner.server.providers.sdcp.service import refuse_other_sites

        service = SDCPService.__new__(SDCPService)
        application = service._application()
        expect(list(application.middlewares)).to_equal([refuse_other_sites])
        paths = sorted(
            none_throws(route.resource).canonical
            for route in application.router.routes()
        )
        expect(len(paths) >= 3).to_equal(True)

    async def test_a_page_of_another_site_is_refused(self) -> None:
        # A page can open a WebSocket to any address, and through it start
        # or stop a print.
        for headers in (
            {"Host": "192.168.1.20:3030", "Origin": "http://evil.example"},
            {"Host": "192.168.1.20:3030", "Sec-Fetch-Site": "cross-site"},
            {"Host": "evil.example:3030"},
        ):
            response = await self._answered(headers)
            expect(response.status).to_equal(403)


class _BrokenUploadRequest:
    headers: Any = {}
    remote = "192.168.1.20"

    async def post(self) -> Any:
        raise ValueError("unknown encoding: x\u2028FORGED\x85LINE")


class ServiceUploadLogTest(IsolatedAsyncioTestCase):
    async def test_a_malformed_upload_cannot_add_lines_to_the_log(self) -> None:
        service = SDCPService.__new__(SDCPService)
        with self.assertLogs(
            "mariner.server.providers.sdcp.service", "WARNING"
        ) as logs:
            await service._handle_upload(cast(Any, _BrokenUploadRequest()))
        expect(len(logs.records)).to_equal(1)
        message = logs.records[0].getMessage()
        expect("FORGED" in message).to_equal(True)
        for character in ("\n", "\u2028", "\x85"):
            expect(character in message).to_equal(False)


class ServiceWarningsTest(TestCase):
    def test_the_upload_parser_cannot_write_client_text_past_the_log(self) -> None:
        # On a malformed upload the HTTP library warns with the header as
        # it came. A warning goes straight to the log stream, bypassing
        # every precaution taken for log lines.
        import warnings

        from aiohttp import multipart

        from mariner.server.providers.sdcp.service import silence_upload_parser

        with warnings.catch_warnings(record=True) as shown:
            warnings.simplefilter("always")
            silence_upload_parser()
            warnings.warn(multipart.BadContentDispositionHeader("x\u2028FORGED"))
            warnings.warn(multipart.BadContentDispositionParam("x\x85FORGED"))
            warnings.warn("something else", RuntimeWarning)
        expect([str(warning.message) for warning in shown]).to_equal(["something else"])


class ServiceHousekeepingTest(IsolatedAsyncioTestCase):
    def _service(self) -> Any:
        service = SDCPService.__new__(SDCPService)
        service._uploads = Mock(spec=UploadManager)
        service._clients = set()
        service._addresses = {}

        async def run_now(function: Any, *args: Any) -> Any:
            return function(*args)

        service._in_executor = cast(Any, run_now)
        return service

    async def test_unfinished_transfers_are_dropped_with_no_client_connected(
        self,
    ) -> None:
        # A slicer closed half-way through a transfer leaves no one to
        # trigger the clean-up but the service itself.
        service = self._service()
        ticks = [None, asyncio.CancelledError()]
        with patch(
            "mariner.server.providers.sdcp.service.asyncio.sleep", side_effect=ticks
        ), patch(
            "mariner.server.providers.sdcp.service.config.get_sdcp_poll_interval_secs",
            return_value=1,
        ):
            with self.assertRaises(asyncio.CancelledError):
                await service._poll_status_forever()
        service._uploads.drop_idle_transfers.assert_called_once_with()

    async def test_the_firmware_version_is_read_when_the_service_starts(
        self,
    ) -> None:
        # Otherwise discovery would announce a placeholder until a first
        # client had connected.
        service = self._service()
        service._bridge = Mock(spec=PrinterBridge)
        await service._learn_firmware_version()
        service._bridge.firmware_version.assert_called_once_with()

        service._bridge.firmware_version.side_effect = RuntimeError("no printer")
        with self.assertLogs("mariner.server.providers.sdcp.service", "WARNING"):
            await service._learn_firmware_version()

    async def test_the_service_reads_the_firmware_version_as_it_starts(self) -> None:
        service = self._service()
        service._bridge = Mock(spec=PrinterBridge)
        runner: Mock = Mock()
        runner.cleanup = Mock(wraps=_no_reply)

        async def http_started(port: int) -> Any:
            return runner

        async def no_discovery(port: int) -> Any:
            return None

        async def poll_once() -> None:
            # Lets what was scheduled before it run, then stops the service.
            await asyncio.sleep(0)
            raise asyncio.CancelledError()

        with patch.object(service, "_start_http", http_started), patch.object(
            service, "_start_discovery", no_discovery
        ), patch.object(service, "_poll_status_forever", poll_once):
            with self.assertRaises(asyncio.CancelledError):
                await service._main()
        service._bridge.firmware_version.assert_called_once_with()

    async def test_the_upload_parser_is_silenced_before_requests_are_served(
        self,
    ) -> None:
        service = self._service()
        with patch(
            "mariner.server.providers.sdcp.service.silence_upload_parser"
        ) as silence:
            # Port 0: any free port, on this machine only for the test.
            runner = await service._start_http(0)
        try:
            silence.assert_called_once_with()
        finally:
            if runner is not None:
                await runner.cleanup()

    async def test_terminate_is_asked_for_the_client_that_sent_it(self) -> None:
        service = self._service()
        service._uploads.terminate.return_value = 0
        ws = _OpenWebSocket()
        service._addresses[ws] = "192.168.1.20"
        with patch.object(service, "_reply", Mock(wraps=_no_reply)):
            await service._dispatch(
                cast(Any, ws),
                int(constants.Cmd.TERMINATE_TRANSFER),
                {"Uuid": "abc"},
                "req-1",
            )
        service._uploads.terminate.assert_called_once_with("abc", "192.168.1.20")

    async def test_each_command_of_a_slicer_does_what_it_says(self) -> None:
        # To take one for another would lose a print. The numbers are written
        # as slicers send them.
        name = {"Filename": "/local/a.ctb", "StartLayer": 0}
        files = {"FileList": ["/local/a.ctb"], "FolderList": ["/local/b"]}
        for number, sent, method, given in (
            (128, name, "start_print", ("/local/a.ctb", 0)),
            (129, {}, "pause_print", ()),
            (130, {}, "stop_print", ()),
            (131, {}, "resume_print", ()),
            (259, files, "delete", (["/local/a.ctb"], ["/local/b"])),
        ):
            service = self._service()
            service._bridge = Mock(spec=PrinterBridge)
            # An answer of its own, to know it by.
            getattr(service._bridge, method).return_value = 7
            answer = Mock(wraps=_no_reply)
            with patch.object(service, "_reply", answer), patch.object(
                service, "_broadcast_status", Mock(wraps=_no_reply)
            ):
                await service._dispatch(
                    cast(Any, _OpenWebSocket()), number, sent, "req-1"
                )
            expect(service._bridge.method_calls).to_equal(
                [getattr(call, method)(*given)]
            )
            told = {"Ack": 0, "ErrData": 7} if method == "delete" else {"Ack": 7}
            expect(answer.call_args.args[1:]).to_equal((number, told, "req-1"))

    async def test_a_command_cannot_add_lines_to_the_debug_log(self) -> None:
        # A client may send text where an object is expected.
        service = self._service()
        with patch.object(service, "_reply", Mock(wraps=_no_reply)), patch.object(
            service, "_push_status", Mock(wraps=_no_reply)
        ):
            with self.assertLogs(
                "mariner.server.providers.sdcp.service", "DEBUG"
            ) as logs:
                await service._dispatch(
                    cast(Any, _OpenWebSocket()),
                    int(constants.Cmd.REFRESH_STATUS),
                    cast(Any, "x\nWARNING forged line"),
                    "req-1",
                )
        for record in logs.records:
            expect("\n" in record.getMessage()).to_equal(False)


async def _no_reply(*_: Any) -> None:
    return None


class StatusTaskIdTest(TestCase):
    service: Any

    def setUp(self) -> None:
        self.setUpPyfakefs(additional_skip_names=["importlib.metadata"])
        self.history = HistoryStore(pathlib.Path("/tmp/sdcp_history.json"))
        self.service = SDCPService.__new__(SDCPService)
        self.service._recorder = PrintRecorder(self.history)

    def _status(self, machine: int, print_status: int, filename: str) -> Dict[str, Any]:
        return {
            "CurrentStatus": [machine],
            "PrintInfo": {
                "Status": print_status,
                "Filename": filename,
                "TaskId": "derived-from-filename",
            },
        }

    def _printing(self, filename: str) -> Dict[str, Any]:
        payload = self._status(
            int(constants.MachineStatus.PRINTING),
            int(constants.PrintStatus.EXPOSURING),
            filename,
        )
        self.service._record_history(payload)
        self.service._attach_history_task(payload)
        return payload

    def _idle(self, filename: str) -> Dict[str, Any]:
        payload = self._status(
            int(constants.MachineStatus.IDLE),
            int(constants.PrintStatus.IDLE),
            filename,
        )
        self.service._record_history(payload)
        self.service._attach_history_task(payload)
        return payload

    def test_printing_reports_the_open_history_task(self) -> None:
        # ChituManager asks cmd 321 for this id. An id history does not know
        # is never answered, so the print panel and history stay empty.
        payload = self._printing("model.ctb")
        expect(payload["PrintInfo"]["TaskId"]).to_equal(self.history.open_task_id())
        expect(payload["PrintInfo"]["Status"]).to_equal(
            int(constants.PrintStatus.EXPOSURING)
        )

    def test_a_stopped_print_stays_in_the_status_as_stopped(self) -> None:
        # Seeing STOPPED or COMPLETE with the task's id is what makes the
        # client file the task and download its thumbnail.
        task_id = self._printing("model.ctb")["PrintInfo"]["TaskId"]
        with freeze_time("2026-01-01 12:00:00") as clock:
            payload = self._idle("model.ctb")
            for _ in range(5):
                clock.tick(5)
                payload = self._idle("")
        expect(self.history.open_task_id()).to_equal(None)
        expect(payload["PrintInfo"]["TaskId"]).to_equal(task_id)
        expect(payload["PrintInfo"]["Status"]).to_equal(
            int(constants.PrintStatus.STOPPED)
        )

    def test_an_end_nobody_saw_is_told_to_the_client_that_comes_next(self) -> None:
        # The print ended hours ago, as far as is known; the client learns it
        # now, and files the task only if a status says so.
        with freeze_time("2026-01-01 12:00:00") as clock:
            task_id = self._printing("model.ctb")["PrintInfo"]["TaskId"]
            clock.tick(36000)
            self._idle("")
            clock.tick(10)
            payload = self._idle("")
            expect(payload["PrintInfo"]["TaskId"]).to_equal(task_id)
            expect(payload["PrintInfo"]["Status"]).to_equal(
                int(constants.PrintStatus.STOPPED)
            )
            clock.tick(61)
            expect(self._idle("")["PrintInfo"]["TaskId"]).to_equal("")

    def test_an_upload_during_a_print_does_not_close_the_task(self) -> None:
        self._printing("model.ctb")
        open_id = self.history.open_task_id()
        with freeze_time("2026-01-01 12:00:00") as clock:
            for _ in range(10):
                clock.tick(5)
                payload = self._status(
                    int(constants.MachineStatus.FILE_TRANSFERRING),
                    int(constants.PrintStatus.EXPOSURING),
                    "model.ctb",
                )
                self.service._record_history(payload)
        expect(self.history.open_task_id()).to_equal(open_id)

    def test_a_print_that_ends_during_an_upload_is_closed_then(self) -> None:
        # Read by the page as at rest, by SDCP as busy with the file.
        with freeze_time("2026-01-01 12:00:00") as clock:
            self._printing("model.ctb")
            for _ in range(4):
                clock.tick(5)
                none_throws(self.service._recorder).observe(False, "", 0, 0)
                self.service._record_history(
                    self._status(
                        int(constants.MachineStatus.FILE_TRANSFERRING),
                        int(constants.PrintStatus.IDLE),
                        "",
                    )
                )
        expect(self.history.open_task_id()).to_equal(None)

    def test_a_finished_print_reads_idle_after_a_minute(self) -> None:
        # Otherwise the card shows "Stopped" until the next print. By then
        # the client has filed the task, or files it from cmd 320 later.
        self.history.start_task("model.ctb")
        self.history.finish_task(TaskStatus.STOPPED)
        task = self.history.latest_task()
        assert task is not None
        later = task.end_time + FINISHED_TASK_SECONDS + 1
        clock = "mariner.server.providers.sdcp.service.time.time"
        with patch(clock, return_value=later):
            payload = self._idle("")
        expect(payload["PrintInfo"]["TaskId"]).to_equal("")
        expect(payload["PrintInfo"]["Status"]).to_equal(int(constants.PrintStatus.IDLE))

    def test_a_finished_print_is_reported_up_to_the_last_second_of_the_minute(
        self,
    ) -> None:
        self.history.start_task("model.ctb")
        self.history.finish_task(TaskStatus.STOPPED)
        task = self.history.latest_task()
        assert task is not None
        clock = "mariner.server.providers.sdcp.service.time.time"
        with patch(clock, return_value=task.end_time + FINISHED_TASK_SECONDS):
            payload = self._idle("")
        expect(payload["PrintInfo"]["TaskId"]).to_equal(task.task_id)

    def test_a_clock_set_back_reads_idle(self) -> None:
        self.history.start_task("model.ctb")
        self.history.finish_task(TaskStatus.STOPPED)
        task = self.history.latest_task()
        assert task is not None
        clock = "mariner.server.providers.sdcp.service.time.time"
        with patch(clock, return_value=task.end_time - 1):
            payload = self._idle("")
        expect(payload["PrintInfo"]["TaskId"]).to_equal("")

    def test_a_finished_print_is_reported_from_the_second_it_ends(self) -> None:
        self.history.start_task("model.ctb")
        self.history.finish_task(TaskStatus.STOPPED)
        task = self.history.latest_task()
        assert task is not None
        clock = "mariner.server.providers.sdcp.service.time.time"
        with patch(clock, return_value=task.end_time):
            payload = self._idle("")
        expect(payload["PrintInfo"]["TaskId"]).to_equal(task.task_id)

    def test_a_print_that_has_not_finished_is_never_read_as_idle(self) -> None:
        # The minute counts from the end of a print, which an open one has
        # not reached however long it has been going.
        task_id = self._printing("model.ctb")["PrintInfo"]["TaskId"]
        clock = "mariner.server.providers.sdcp.service.time.time"
        with patch(clock, return_value=time.time() + 10 * FINISHED_TASK_SECONDS):
            payload = self._printing("model.ctb")
        expect(payload["PrintInfo"]["TaskId"]).to_equal(task_id)
        expect(payload["PrintInfo"]["Status"]).to_equal(
            int(constants.PrintStatus.EXPOSURING)
        )

    def test_a_finished_print_reports_the_layers_it_reached(self) -> None:
        # The card divides CurrentLayer by TotalLayer; idle reports 0 / 0,
        # which showed as "NaN %".
        self.history.start_task("model.ctb", 400)
        self.history.update_progress("model.ctb", 100, 400)
        self.history.finish_task(TaskStatus.STOPPED)
        info = self._idle("model.ctb")["PrintInfo"]
        expect((info["CurrentLayer"], info["TotalLayer"])).to_equal((100, 400))

    def test_an_unknown_layer_count_is_never_zero(self) -> None:
        self.history.start_task("model.ctb")
        self.history.finish_task(TaskStatus.STOPPED)
        info = self._idle("model.ctb")["PrintInfo"]
        expect((info["CurrentLayer"], info["TotalLayer"])).to_equal((0, 1))

    def test_a_completed_print_is_reported_complete(self) -> None:
        self.history.start_task("model.ctb", 10)
        self.history.update_progress("model.ctb", 10, 10)
        self.history.finish_task(TaskStatus.STOPPED)
        payload = self._idle("model.ctb")
        expect(payload["PrintInfo"]["Status"]).to_equal(
            int(constants.PrintStatus.COMPLETE)
        )

    def test_the_closing_samples_keep_the_open_task(self) -> None:
        task_id = self._printing("model.ctb")["PrintInfo"]["TaskId"]
        payload = self._idle("model.ctb")
        expect(self.history.open_task_id()).to_equal(task_id)
        expect(payload["PrintInfo"]["TaskId"]).to_equal(task_id)
        expect(payload["PrintInfo"]["Status"]).to_equal(int(constants.PrintStatus.IDLE))

    def test_a_new_print_replaces_the_last_task(self) -> None:
        old = self._printing("a.ctb")["PrintInfo"]["TaskId"]
        for _ in range(3):
            self._idle("")
        new = self._printing("b.ctb")["PrintInfo"]["TaskId"]
        expect(new != old).to_equal(True)
        expect(new).to_equal(self.history.open_task_id())

    def test_no_history_means_no_task_id(self) -> None:
        payload = self._idle("model.ctb")
        expect(payload["PrintInfo"]["TaskId"]).to_equal("")
        expect(payload["PrintInfo"]["Status"]).to_equal(int(constants.PrintStatus.IDLE))

    def test_history_disabled_leaves_the_status_alone(self) -> None:
        self.service._recorder = None
        payload = self._idle("model.ctb")
        expect(payload["PrintInfo"]["TaskId"]).to_equal("derived-from-filename")

    def test_a_print_of_an_unknown_file_does_not_show_the_last_task(self) -> None:
        # Printing with no file name opens no task, so the finished one is
        # still the newest. It must not be reported as this print.
        self.history.start_task("old.ctb")
        self.history.finish_task(TaskStatus.STOPPED)
        payload = self._status(
            int(constants.MachineStatus.PRINTING),
            int(constants.PrintStatus.EXPOSURING),
            "",
        )
        self.service._attach_history_task(payload)
        expect(payload["PrintInfo"]["TaskId"]).to_equal("")
        expect(payload["PrintInfo"]["Status"]).to_equal(
            int(constants.PrintStatus.EXPOSURING)
        )

    def test_a_status_without_print_info_is_left_alone(self) -> None:
        self.history.start_task("model.ctb")
        payload: Dict[str, Any] = {"CurrentStatus": [0]}
        self.service._attach_history_task(payload)
        expect(payload).to_equal({"CurrentStatus": [0]})


class StatusPayloadTest(IsolatedAsyncioTestCase):
    async def test_status_payload_names_the_history_task(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            history = HistoryStore(pathlib.Path(tmp) / "history.json")
            bridge = Mock(spec=PrinterBridge)
            bridge.snapshot_status.return_value = {
                "CurrentStatus": [int(constants.MachineStatus.PRINTING)],
                "PrintInfo": {
                    "Status": int(constants.PrintStatus.EXPOSURING),
                    "Filename": "model.ctb",
                    "TotalLayer": 10,
                    "CurrentLayer": 1,
                    "TaskId": "derived-from-filename",
                },
            }
            bridge.printer_answered = True
            bridge.rest_told = False
            bridge.screen = None
            bridge.resin = None
            bridge.exposure = (2.0, 30.0, 4)
            uploads = Mock(spec=UploadManager)
            uploads.is_transferring.return_value = False
            service = SDCPService.__new__(SDCPService)
            service._bridge = bridge
            service._uploads = uploads
            service._recorder = PrintRecorder(history)
            service._loop = asyncio.get_running_loop()

            payload = await service._status_payload()

            expect(payload["PrintInfo"]["TaskId"]).to_equal(history.open_task_id())
            expect(history.worn()[0].exposed_secs).to_equal(30.0)

            # A printer that does not answer is given as idle, and is not
            # taken for one at rest.
            bridge.printer_answered = False
            bridge.snapshot_status.return_value = {
                "CurrentStatus": [int(constants.MachineStatus.IDLE)],
                "PrintInfo": {"Status": int(constants.PrintStatus.IDLE)},
            }
            with freeze_time("2026-01-01 12:00:00") as clock:
                for _ in range(5):
                    clock.tick(10)
                    await service._status_payload()
            expect(history.open_task_id() is not None).to_equal(True)

            # Once it said that it prints nothing, silence is no print.
            bridge.printer_answered = True
            bridge.rest_told = True
            with freeze_time("2026-01-01 12:01:00") as clock:
                await service._status_payload()
                bridge.printer_answered = False
                bridge.rest_told = False
                for _ in range(3):
                    clock.tick(10)
                    await service._status_payload()
            expect(history.open_task_id()).to_equal(None)


class HistoryCommandTest(IsolatedAsyncioTestCase):
    async def test_history_lists_only_finished_tasks(self) -> None:
        history = Mock(spec=HistoryStore)
        history.finished_task_ids.return_value = ["done"]
        service = SDCPService.__new__(SDCPService)
        service._recorder = PrintRecorder(history)
        ws = _OpenWebSocket()
        await service._handle_text(
            cast(Any, ws),
            json.dumps(
                {
                    "Id": "client",
                    "Data": {
                        "Cmd": int(constants.Cmd.HISTORY_TASKS),
                        "Data": {},
                        "RequestID": "r1",
                        "MainboardID": "m",
                        "TimeStamp": 0,
                        "From": 0,
                    },
                }
            ),
        )
        reply = json.loads(ws.sent[-1])
        expect(reply["Data"]["Data"]["HistoryData"]).to_equal(["done"])

    async def test_task_details_carry_the_resin_estimate(self) -> None:
        history = Mock(spec=HistoryStore)
        history.details.return_value = [{"TaskId": "t1"}]
        bridge = Mock(spec=PrinterBridge)
        service = SDCPService.__new__(SDCPService)
        service._recorder = PrintRecorder(history)
        service._bridge = bridge
        service._loop = asyncio.get_running_loop()
        in_executor = Mock(wraps=service._in_executor)
        service._in_executor = in_executor
        ws = _OpenWebSocket()
        await service._handle_text(
            cast(Any, ws),
            json.dumps(
                {
                    "Id": "client",
                    "Data": {
                        "Cmd": int(constants.Cmd.TASK_DETAILS),
                        "Data": {"Id": ["t1"]},
                        "RequestID": "r2",
                        "MainboardID": "m",
                        "TimeStamp": 0,
                        "From": 0,
                    },
                }
            ),
        )
        # In a thread: the estimate reads each task's file.
        expect(in_executor.call_args.args[0]).to_equal(history.details)
        args = history.details.call_args.args
        expect(args[0]).to_equal(["t1"])
        expect(args[2]).to_equal(bridge.resin_estimate)
        reply = json.loads(ws.sent[-1])
        expect(reply["Data"]["Data"]["HistoryDetailList"]).to_equal([{"TaskId": "t1"}])


class ThumbnailUrlTest(TestCase):
    service: Any
    bridge: Any

    def setUp(self) -> None:
        self.warned = expect_warnings(
            self,
            "mariner.server.providers.sdcp.bridge",
            "mariner.server.providers.sdcp.uploads",
            "mariner.server.refusals",
            "mariner.server.utils",
            "mariner.server.api",
            "",
        )
        _get_config.cache_clear()
        self.addCleanup(_get_config.cache_clear)
        identity._machine_seed.cache_clear()
        self.addCleanup(identity._machine_seed.cache_clear)
        self.bridge = Mock(spec=PrinterBridge)
        self.service = SDCPService.__new__(SDCPService)
        self.service._bridge = self.bridge

    def test_url_ends_in_bmp(self) -> None:
        # ChituManager files a downloaded thumbnail where its page can find
        # it only when the address contains "bmp". A ".png" address lands in
        # Download/OtherFile/ and the history card shows a placeholder.
        self.bridge.has_preview.return_value = True
        url = self.service._thumbnail_url("abc123", "model.ctb")
        expect(url.endswith("/abc123.bmp")).to_equal(True)

    def test_last_path_segment_carries_the_task_id_and_suffix(self) -> None:
        # The client saves the download under this segment and the page
        # loads it back as Download/<segment>.
        self.bridge.has_preview.return_value = True
        url = self.service._thumbnail_url("abc123", "model.ctb")
        expect(url.rsplit("/", 1)[-1]).to_equal("abc123.bmp")

    def test_url_points_at_the_sdcp_server(self) -> None:
        self.bridge.has_preview.return_value = True
        with patch.object(identity, "get_local_ip", return_value="192.168.1.59"):
            url = self.service._thumbnail_url("abc123", "model.ctb")
        expect(url).to_equal(
            f"http://192.168.1.59:{config.get_sdcp_server_port()}/thumbnail/abc123.bmp"
        )

    def test_no_url_without_a_filename(self) -> None:
        self.bridge.has_preview.return_value = True
        expect(self.service._thumbnail_url("abc123", "")).to_equal("")

    def test_no_url_when_the_preview_cannot_be_rendered(self) -> None:
        self.bridge.has_preview.return_value = False
        expect(self.service._thumbnail_url("abc123", "model.ctb")).to_equal("")


def _png(width: int, height: int, rgb_rows: List[List[int]]) -> bytes:
    out = io.BytesIO()
    png.Writer(width, height, greyscale=False).write(out, rgb_rows)
    return out.getvalue()


def _bmp_pixel(bmp: bytes, x: int, y: int) -> Tuple[int, int, int]:
    """RGB of the pixel at (x, y), counting y from the top of the image."""
    offset, width, height = (
        struct.unpack_from("<I", bmp, 10)[0],
        struct.unpack_from("<i", bmp, 18)[0],
        struct.unpack_from("<i", bmp, 22)[0],
    )
    row_size = (width * 3 + 3) & ~3
    start = offset + (height - 1 - y) * row_size + x * 3
    end = start + 3
    blue, green, red = bmp[start:end]
    return (red, green, blue)


class PngToBmpTest(TestCase):
    def setUp(self) -> None:
        png_to_bmp.cache_clear()
        self.addCleanup(png_to_bmp.cache_clear)
        # 3x2 so rows need padding: 9 bytes of pixels pad to 12.
        self.bmp = png_to_bmp(
            _png(
                3,
                2,
                [
                    [255, 0, 0, 0, 255, 0, 0, 0, 255],
                    [10, 20, 30, 40, 50, 60, 70, 80, 90],
                ],
            )
        )

    def test_has_a_bmp_signature(self) -> None:
        expect(self.bmp[:2]).to_equal(b"BM")

    def test_header_describes_a_24_bit_uncompressed_image(self) -> None:
        width, height, planes, bits, compression = struct.unpack_from(
            "<iiHHI", self.bmp, 18
        )
        expect((width, height, planes, bits, compression)).to_equal((3, 2, 1, 24, 0))

    def test_file_size_field_matches_the_data(self) -> None:
        expect(struct.unpack_from("<I", self.bmp, 2)[0]).to_equal(len(self.bmp))
        expect(len(self.bmp)).to_equal(54 + 2 * 12)

    def test_pixels_keep_their_colour_and_position(self) -> None:
        # BMP is stored bottom-up and BGR; reading it back must give the
        # same picture, not a flipped or blue-tinted one.
        expect(_bmp_pixel(self.bmp, 0, 0)).to_equal((255, 0, 0))
        expect(_bmp_pixel(self.bmp, 1, 0)).to_equal((0, 255, 0))
        expect(_bmp_pixel(self.bmp, 2, 0)).to_equal((0, 0, 255))
        expect(_bmp_pixel(self.bmp, 0, 1)).to_equal((10, 20, 30))
        expect(_bmp_pixel(self.bmp, 2, 1)).to_equal((70, 80, 90))

    def test_converts_a_real_preview_format(self) -> None:
        # The file format readers build previews as 5-bit RGB ("RGB;5"),
        # which is what actually reaches the converter.
        out = io.BytesIO()
        png.from_array([[31, 0, 0, 0, 31, 0]], "RGB;5").write(out)
        bmp = png_to_bmp(out.getvalue())
        expect(_bmp_pixel(bmp, 0, 0)).to_equal((255, 0, 0))
        expect(_bmp_pixel(bmp, 1, 0)).to_equal((0, 255, 0))


class ThumbnailsKeptTest(TestCase):
    def test_few_converted_pictures_are_kept(self) -> None:
        # One can take three megabytes, on a board with half a gigabyte;
        # a client asks for those of the prints it lists, once each.
        expect(png_to_bmp.cache_info().maxsize).to_equal(4)


class RenderThumbnailTest(TestCase):
    def setUp(self) -> None:
        png_to_bmp.cache_clear()
        self.addCleanup(png_to_bmp.cache_clear)
        self.bridge = PrinterBridge.__new__(PrinterBridge)

    def test_returns_a_bmp_of_the_preview(self) -> None:
        with patch.object(
            PrinterBridge, "render_preview", return_value=_png(1, 1, [[1, 2, 3]])
        ):
            thumbnail = self.bridge.render_thumbnail("model.ctb")
        expect(thumbnail is not None and thumbnail[:2] == b"BM").to_equal(True)

    def test_none_without_a_preview(self) -> None:
        with patch.object(PrinterBridge, "render_preview", return_value=None):
            expect(self.bridge.render_thumbnail("model.ctb")).to_equal(None)

    def test_none_when_the_preview_is_not_a_png(self) -> None:
        with patch.object(PrinterBridge, "render_preview", return_value=b"junk"):
            expect(self.bridge.render_thumbnail("model.ctb")).to_equal(None)


class ThumbnailHandlerTest(IsolatedAsyncioTestCase):
    service: Any

    def setUp(self) -> None:
        self.service = SDCPService.__new__(SDCPService)
        self.service._bridge = Mock(spec=PrinterBridge)
        self.service._bridge.render_thumbnail.return_value = b"BMdata"
        self.service._bridge.render_preview.return_value = b"PNGdata"
        history = Mock(spec=HistoryStore)
        history.filename_for.side_effect = lambda task_id: (
            "my model.v2.ctb" if task_id == "abc123" else None
        )
        self.service._recorder = PrintRecorder(history)

    async def _get(self, name: str) -> Any:
        self.service._loop = asyncio.get_running_loop()
        request = make_mocked_request(
            "GET", f"/thumbnail/{name}", match_info={"task_id": name}
        )
        return await self.service._handle_thumbnail(request)

    async def test_bmp_address_serves_a_bmp(self) -> None:
        response = await self._get("abc123.bmp")
        expect(response.content_type).to_equal("image/bmp")
        expect(response.body).to_equal(b"BMdata")
        self.service._bridge.render_thumbnail.assert_called_once_with("my model.v2.ctb")

    async def test_old_png_address_still_serves_a_png(self) -> None:
        response = await self._get("abc123.png")
        expect(response.content_type).to_equal("image/png")
        expect(response.body).to_equal(b"PNGdata")

    async def test_bare_task_id_serves_a_bmp(self) -> None:
        response = await self._get("abc123")
        expect(response.content_type).to_equal("image/bmp")

    async def test_unknown_task_is_not_found(self) -> None:
        with self.assertRaises(web.HTTPNotFound):
            await self._get("nope.bmp")

    async def test_unrenderable_file_is_not_found(self) -> None:
        self.service._bridge.render_thumbnail.return_value = None
        with self.assertRaises(web.HTTPNotFound):
            await self._get("abc123.bmp")


class HasPreviewTest(TestCase):
    fs: FakeFilesystem
    bridge: PrinterBridge

    def setUp(self) -> None:
        self.warned = expect_warnings(
            self,
            "mariner.server.providers.sdcp.bridge",
            "mariner.server.providers.sdcp.uploads",
            "mariner.server.refusals",
            "mariner.server.utils",
            "mariner.server.api",
            "",
        )
        _get_config.cache_clear()
        self.addCleanup(_get_config.cache_clear)
        self.setUpPyfakefs(additional_skip_names=["importlib.metadata"])
        self.fs.create_dir("/mnt/usb_share")
        self.bridge = PrinterBridge()

    def test_false_for_a_missing_file(self) -> None:
        expect(self.bridge.has_preview("nope.ctb")).to_equal(False)

    def test_false_for_an_unsupported_extension(self) -> None:
        self.fs.create_file("/mnt/usb_share/notes.txt", contents="hi")
        expect(self.bridge.has_preview("notes.txt")).to_equal(False)

    def test_false_when_the_file_cannot_be_parsed(self) -> None:
        # A supported extension is not a promise the file parses. Saying yes
        # here would advertise a Thumbnail address that 404s, which shows up
        # in the client as a broken image rather than as no image.
        self.fs.create_file("/mnt/usb_share/corrupt.ctb", contents="not a ctb")
        expect(self.bridge.has_preview("corrupt.ctb")).to_equal(False)
