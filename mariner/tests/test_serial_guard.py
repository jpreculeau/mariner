from unittest import TestCase

import serial
from pyexpect import expect

from mariner.tests.serial_guard import RealPortOpened


class SerialGuardTest(TestCase):
    def test_a_real_port_is_never_opened_by_a_test(self) -> None:
        port = serial.Serial(baudrate=115200, timeout=0.1)
        port.port = "/dev/serial0"
        with self.assertRaises(RealPortOpened):
            port.open()
        expect(port.is_open).to_equal(False)

    def test_a_port_without_a_path_is_left_to_pyserial(self) -> None:
        port = serial.Serial(baudrate=115200, timeout=0.1)
        with self.assertRaises(serial.SerialException):
            port.open()
