import os
import tempfile
from unittest import TestCase, TestResult
from unittest.mock import patch

import serial
from pyexpect import expect

from mariner.tests import serial_guard
from mariner.tests.serial_guard import RealPortOpened


class SerialGuardTest(TestCase):
    def setUp(self) -> None:
        # The refusals made here are made on purpose: the check at the end
        # of each test must not count them.
        refused = patch.object(serial_guard, "REFUSED", [])
        self.refused = refused.start()
        self.addCleanup(refused.stop)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        # A path that is nowhere: never a port of the host.
        self.absent = os.path.join(folder.name, "absent-port")

    def test_a_real_port_is_never_opened_by_a_test(self) -> None:
        port = serial.Serial(baudrate=115200, timeout=0.1)
        port.port = self.absent
        with self.assertRaises(RealPortOpened):
            port.open()
        expect(port.is_open).to_equal(False)
        expect(os.path.lexists(self.absent)).to_equal(False)

    def test_a_refusal_swallowed_by_the_code_is_recorded_all_the_same(self) -> None:
        port = serial.Serial(baudrate=115200, timeout=0.1)
        port.port = self.absent
        try:
            port.open()
        except Exception:
            pass
        expect(self.refused).to_equal([self.absent])

    def test_a_test_whose_code_swallows_the_refusal_fails(self) -> None:
        absent = self.absent

        class Swallows(TestCase):
            def test_it(self) -> None:
                try:
                    serial.Serial(port=absent, baudrate=115200).open()
                except Exception:
                    pass

        result = TestResult()
        Swallows("test_it").run(result)
        expect(len(result.failures)).to_equal(1)
        expect(absent in result.failures[0][1]).to_equal(True)
        expect(result.errors).to_equal([])

    def test_a_port_without_a_path_is_left_to_pyserial(self) -> None:
        port = serial.Serial(baudrate=115200, timeout=0.1)
        with self.assertRaises(serial.SerialException):
            port.open()
