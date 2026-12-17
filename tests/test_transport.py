"""Tests for Member 3 transport layer."""

import pytest

from transport import VirtualTransport, crc16_ccitt


def test_virtual_transport_connect():
    vt = VirtualTransport()
    assert vt.connect()
    assert vt.is_connected()
    vt.disconnect()
    assert not vt.is_connected()


def test_virtual_transport_read_write():
    vt = VirtualTransport(supports_calibration=True)
    vt.connect()

    assert vt.write_raw(0x1000, b"\x01\x02\x03\x04")
    data = vt.read_raw(0x1000, 4)
    assert data == b"\x01\x02\x03\x04"

    data = vt.read_raw(0x2000, 4)
    assert data == b"\x00\x00\x00\x00"

    vt.disconnect()


def test_virtual_transport_no_calibration_write():
    vt = VirtualTransport(supports_calibration=False)
    vt.connect()
    assert not vt.write_raw(0x1000, b"\x01")
    vt.disconnect()


def test_crc16():
    assert crc16_ccitt(b"123456789") == 0x29B1
    assert crc16_ccitt(b"") == 0xFFFF
