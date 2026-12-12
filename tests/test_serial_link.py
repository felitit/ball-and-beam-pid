import pytest
import serial

from ballbeam.link import SerialLink


def test_loop_roundtrip_with_line_split_across_writes():
    link = SerialLink("loop://")
    try:
        link.write("PING\nT,1,2")
        assert link.read_lines() == ["PING"]
        link.write(",3\r\nA,RUN\n")
        assert link.read_lines() == ["T,1,2,3", "A,RUN"]
        assert link.read_lines() == []
        assert link.connected
    finally:
        link.close()


def test_closing_port_makes_read_empty_and_disconnected():
    link = SerialLink("loop://")
    link._ser.close()
    assert link.read_lines() == []
    assert link.connected is False
    link.write("PING\n")  # no-op, no exception
    assert link.read_lines() == []


def test_read_error_disconnects_without_raising():
    link = SerialLink("loop://")

    class Broken:
        is_open = True

        @property
        def in_waiting(self):
            raise OSError("device gone")

        def read(self, n):
            return b""

    link._ser = Broken()
    assert link.read_lines() == []
    assert link.connected is False


def test_write_error_disconnects_without_raising():
    link = SerialLink("loop://")

    class Broken:
        is_open = True

        def write(self, data):
            raise serial.SerialTimeoutException("timeout")

    link._ser = Broken()
    link.write("PING\n")
    assert link.connected is False


def test_close_is_idempotent():
    link = SerialLink("loop://")
    link.close()
    link.close()
    assert link.connected is False
    assert link.read_lines() == []


def test_open_failure_raises_serial_exception():
    with pytest.raises(serial.SerialException):
        SerialLink("COM999")


def test_garbage_without_newline_does_not_grow_unbounded():
    link = SerialLink("loop://")
    try:
        link.write("X" * 3000)
        assert link.read_lines() == []
        assert len(link._partial) == 3000
        link.write("X" * 3000)
        assert link.read_lines() == []
        assert len(link._partial) == 0  # 6000 > 4096: dropped
        link.write("OK\n")
        assert link.read_lines() == ["OK"]
    finally:
        link.close()


def test_non_ascii_bytes_are_replaced_not_raised():
    link = SerialLink("loop://")
    try:
        link._ser.write(b"T,\xff\xfe\n")
        lines = link.read_lines()
        assert len(lines) == 1 and lines[0].startswith("T,")
    finally:
        link.close()
