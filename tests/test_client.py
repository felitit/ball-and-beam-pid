import pytest

from ballbeam.client import MAX_PENDING, DeviceClient
from ballbeam.fake_esp32 import FakeESP32
from ballbeam.link import LoopbackLink, SerialLink
from ballbeam.protocol import Config, RawSample, Status, Telemetry


def make():
    dev, pc = LoopbackLink.pair()
    return DeviceClient(pc), dev


def feed(dev, *lines):
    dev.write("".join(line + "\n" for line in lines))


def T(t):
    return f"T,{t},0.0,1.0,0.0,RUN"


def test_garbage_lines_counted_valid_lines_returned():
    client, dev = make()
    feed(dev, "T,1,2", "", "T,1,nan,2,3,RUN", "\x00\x01", "A" * 300, T(10), "R,20,100")
    out = client.poll()
    assert out == [Telemetry(10, 0.0, 1.0, 0.0, "RUN"), RawSample(20, 100)]
    assert client.bad_lines == 5


def test_half_line_waits_for_completion():
    client, dev = make()
    dev.write("T,10,0.0,1.0,0.0,R")
    assert client.poll() == []
    assert client.bad_lines == 0
    dev.write("UN\n")
    assert [m.t_ms for m in client.poll()] == [10]


def test_t_ms_going_backwards_starts_new_segment_telemetry():
    client, dev = make()
    feed(dev, T(4990), T(5000), T(20), T(30))
    first = client.poll()
    assert [m.t_ms for m in first] == [4990, 5000]
    assert client.segment == 0
    second = client.poll()
    assert [m.t_ms for m in second] == [20, 30]
    assert client.segment == 1
    assert client.poll() == []
    assert client.segment == 1


def test_t_ms_going_backwards_starts_new_segment_raw():
    client, dev = make()
    feed(dev, "R,5000,1", "R,20,2", "R,30,3")
    assert [m.t_ms for m in client.poll()] == [5000]
    assert client.segment == 0
    assert [m.t_ms for m in client.poll()] == [20, 30]
    assert client.segment == 1


def test_equal_t_ms_does_not_bump_segment_and_mixed_kinds_share_tracking():
    client, dev = make()
    feed(dev, T(100), T(100), "R,50,1")
    assert [m.t_ms for m in client.poll()] == [100, 100]
    assert [m.t_ms for m in client.poll()] == [50]
    assert client.segment == 1


def test_queue_drains_before_new_lines_and_new_lines_append_behind():
    client, dev = make()
    feed(dev, T(100), T(10), T(5))  # segments 0, 1, 2
    assert [m.t_ms for m in client.poll()] == [100]
    feed(dev, T(7))  # segment 2 continues
    assert [m.t_ms for m in client.poll()] == [10]
    assert client.segment == 1
    assert [m.t_ms for m in client.poll()] == [5, 7]
    assert client.segment == 2


def test_empty_poll_leaves_segment_unchanged():
    client, dev = make()
    feed(dev, T(100), T(10))
    client.poll()
    client.poll()
    assert client.segment == 1
    assert client.poll() == []
    assert client.segment == 1


def test_pending_queue_is_bounded():
    client, dev = make()
    # her örnek ayrı segment (t_ms sürekli geriler): poll başına 1 örnek döner, kuyruk birikir
    feed(dev, *[T(MAX_PENDING + 500 - i) for i in range(MAX_PENDING + 500)])
    client.poll()
    assert len(client._pending) <= MAX_PENDING
    # en eski örnekler atıldı: kalan ilk örnek en yeni MAX_PENDING içinden
    assert client.poll()[0].t_ms < MAX_PENDING + 500 - 400


def test_ack_and_err_are_consumed():
    client, dev = make()
    assert client.last_error is None and client.last_ack is None
    feed(dev, "A,PING", T(10), "E,range", "A,REF")
    out = client.poll()
    assert [m.t_ms for m in out] == [10]
    assert client.last_ack == "REF"
    assert client.last_error == "range"
    assert client.bad_lines == 0


def test_send_writes_exact_line():
    client, dev = make()
    client.send("GAIN", 1.0, 0.0, 0.6)
    assert dev.read_lines() == ["GAIN,1.0,0.0,0.6"]
    client.send("RUN")
    assert dev.read_lines() == ["RUN"]


def test_send_invalid_raises_and_writes_nothing():
    client, dev = make()
    with pytest.raises(ValueError):
        client.send("GAIN", float("nan"), 0, 0)
    with pytest.raises(ValueError):
        client.send("NOPE")
    assert dev.read_lines() == []


def test_connected_mirrors_link_and_poll_empty_when_closed():
    client, dev = make()
    assert client.connected
    dev.close()
    assert not client.connected
    assert client.poll() == []


def test_end_to_end_with_fake_esp32():
    dev, pc = LoopbackLink.pair()
    fake = FakeESP32(dev)
    client = DeviceClient(pc)
    client.send("RUN")
    client.send("REF", 50.0)
    for _ in range(600):
        fake.tick()
    out = client.poll()
    # v2: K,stat (10 Hz) de poll'dan gelir; telemetri sayımı için süz
    assert len(out) == 600 + 60
    out = [m for m in out if isinstance(m, Telemetry)]
    assert len(out) == 600
    ts = [m.t_ms for m in out]
    assert ts == sorted(set(ts))
    assert abs(out[-1].pos_mm - 50.0) < 10
    assert client.bad_lines == 0
    assert client.last_ack == "REF"
    assert client.segment == 0


def test_serial_link_end_to_end_loop():
    link = SerialLink("loop://")
    try:
        client = DeviceClient(link)
        client.send("PING")
        link.write("A,PING\n" + T(10) + "\n")
        out = client.poll()
        assert [m.t_ms for m in out] == [10]
    finally:
        link.close()


# --- v2: K,stat / K,cfg ---

STAT = "K,stat,{t},1,1,1,526,0,0"
CFG = "K,cfg,0.0,1,1,0.0356,-1413.2,1.0,-278.0,1,0"


def test_status_hidden_on_request_but_tracked():
    client, dev = make()
    feed(dev, T(10), STAT.format(t=10), T(20))
    out = client.poll(include_status=False)
    assert [type(m) for m in out] == [Telemetry, Telemetry]  # eski davranış: Status gelmez
    assert client.last_status == Status(10, True, True, True, 526, 0, False)
    assert client.bad_lines == 0


def test_status_and_config_returned_by_default_in_order():
    client, dev = make()
    feed(dev, T(10), STAT.format(t=10), CFG, "A,CFG")
    out = client.poll()
    assert [type(m) for m in out] == [Telemetry, Status, Config]
    assert client.last_config == out[2]
    assert client.last_ack == "CFG"


def test_last_config_without_include_flag():
    client, dev = make()
    assert client.last_config is None and client.last_status is None
    feed(dev, CFG)
    assert client.poll(include_status=False) == []
    assert client.last_config.tel_k == 0.0356 and client.last_config.saved is True


def test_status_time_going_backwards_starts_new_segment():
    client, dev = make()
    feed(dev, STAT.format(t=5000), STAT.format(t=20))
    first = client.poll(include_status=True)
    assert [m.t_ms for m in first] == [5000]
    assert [m.t_ms for m in client.poll(include_status=True)] == [20]
    assert client.segment == 1
