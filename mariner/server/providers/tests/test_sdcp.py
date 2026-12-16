import asyncio
import hashlib
import io
import json
import os
import pathlib
import re
import struct
import tempfile
from typing import Any, Dict, List, Tuple, cast
from unittest import IsolatedAsyncioTestCase
from unittest.mock import Mock, patch

import png
from aiohttp import web
from aiohttp.client_exceptions import ClientConnectionResetError
from aiohttp.test_utils import make_mocked_request
from pyexpect import expect
from pyfakefs.fake_filesystem import FakeFilesystem
from pyfakefs.fake_filesystem_unittest import TestCase

from mariner import config
from mariner.config import _get_config
from mariner.exceptions import PrinterBusy, UnexpectedPrinterResponse
from mariner.printer import ChiTuPrinter, PrinterState, PrintStatus
from mariner.server.providers.sdcp import constants, identity, messages
from mariner.server.providers.sdcp.bridge import PrinterBridge, strip_storage_prefix
from mariner.server.providers.sdcp.history import HistoryStore, TaskStatus
from mariner.server.providers.sdcp.service import (
    FINISHED_TASK_SECONDS,
    SDCPService,
)
from mariner.server.providers.sdcp.thumbnails import png_to_bmp
from mariner.server.providers.sdcp.uploads import UploadManager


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
        _get_config.cache_clear()
        identity._machine_seed.cache_clear()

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
        message = messages.attributes({"Name": "Mariner"})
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

        _get_config.cache_clear()
        self.setUpPyfakefs(additional_skip_names=["importlib.metadata"])
        self.fs.create_file(
            "/mnt/usb_share/foobar.ctb", contents=self.ctb_file_contents
        )

        self.printer_mock = Mock(spec=ChiTuPrinter)
        self.printer_patcher = patch(
            "mariner.server.providers.sdcp.bridge.ChiTuPrinter"
        )
        constructor = self.printer_patcher.start()
        constructor.return_value = self.printer_mock
        self.printer_mock.__enter__ = Mock(return_value=self.printer_mock)
        self.printer_mock.__exit__ = Mock(return_value=None)

        self.bridge = PrinterBridge()

    def tearDown(self) -> None:
        self.printer_patcher.stop()

    def test_status_while_idle(self) -> None:
        self.printer_mock.get_selected_file.return_value = ""
        self.printer_mock.get_print_status.return_value = PrintStatus(
            state=PrinterState.IDLE
        )
        status = self.bridge.snapshot_status()
        expect(status["CurrentStatus"]).to_equal([int(constants.MachineStatus.IDLE)])
        expect(status["PrintInfo"]["Status"]).to_equal(int(constants.PrintStatus.IDLE))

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
            state=PrinterState.IDLE
        )
        status = self.bridge.snapshot_status(transferring=True)
        expect(status["CurrentStatus"]).to_equal(
            [int(constants.MachineStatus.FILE_TRANSFERRING)]
        )

    def test_attributes_advertise_supported_types(self) -> None:
        self.printer_mock.get_selected_file.return_value = ""
        self.printer_mock.get_print_status.return_value = PrintStatus(
            state=PrinterState.IDLE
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
        manager = UploadManager()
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

    def test_delete_refuses_to_remove_root(self) -> None:
        failures = self.bridge.delete([], ["/local/"])
        expect(failures).to_equal(["/local/"])
        expect(pathlib.Path("/mnt/usb_share").is_dir()).to_equal(True)


class UploadManagerTest(TestCase):
    fs: FakeFilesystem

    def setUp(self) -> None:
        _get_config.cache_clear()
        self.setUpPyfakefs(additional_skip_names=["importlib.metadata"])
        self.fs.create_dir("/mnt/usb_share")
        self.manager = UploadManager()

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

    def test_single_chunk_upload(self) -> None:
        payload = b"x" * 512
        result = self._upload(payload)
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
        expect(pathlib.Path("/mnt/usb_share/model.ctb").exists()).to_equal(False)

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
        _get_config.cache_clear()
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


class StatusTaskIdTest(TestCase):
    service: Any

    def setUp(self) -> None:
        self.setUpPyfakefs(additional_skip_names=["importlib.metadata"])
        self.history = HistoryStore(pathlib.Path("/tmp/sdcp_history.json"))
        self.service = SDCPService.__new__(SDCPService)
        self.service._history = self.history
        self.service._idle_observations = 0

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
        payload = self._idle("model.ctb")
        for _ in range(5):
            payload = self._idle("")
        expect(self.history.open_task_id()).to_equal(None)
        expect(payload["PrintInfo"]["TaskId"]).to_equal(task_id)
        expect(payload["PrintInfo"]["Status"]).to_equal(
            int(constants.PrintStatus.STOPPED)
        )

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
        self.service._history = None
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
            uploads = Mock(spec=UploadManager)
            uploads.is_transferring.return_value = False
            service = SDCPService.__new__(SDCPService)
            service._bridge = bridge
            service._uploads = uploads
            service._history = history
            service._idle_observations = 0
            service._loop = asyncio.get_running_loop()

            payload = await service._status_payload()

            expect(payload["PrintInfo"]["TaskId"]).to_equal(history.open_task_id())


class HistoryCommandTest(IsolatedAsyncioTestCase):
    async def test_history_lists_only_finished_tasks(self) -> None:
        history = Mock(spec=HistoryStore)
        history.finished_task_ids.return_value = ["done"]
        service = SDCPService.__new__(SDCPService)
        service._history = history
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
        service._history = history
        service._bridge = bridge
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
        args = history.details.call_args.args
        expect(args[0]).to_equal(["t1"])
        expect(args[2]).to_equal(bridge.resin_estimate)
        reply = json.loads(ws.sent[-1])
        expect(reply["Data"]["Data"]["HistoryDetailList"]).to_equal([{"TaskId": "t1"}])


class ThumbnailUrlTest(TestCase):
    service: Any
    bridge: Any

    def setUp(self) -> None:
        _get_config.cache_clear()
        identity._machine_seed.cache_clear()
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


class RenderThumbnailTest(TestCase):
    def setUp(self) -> None:
        png_to_bmp.cache_clear()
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
        self.service._history = Mock()
        self.service._history.filename_for.side_effect = lambda task_id: (
            "my model.v2.ctb" if task_id == "abc123" else None
        )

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
        _get_config.cache_clear()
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
