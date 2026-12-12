"""Tampon kalibrasyonu, ToF kaynagi (protokol v2.1): ADS1115 yokken yalniz ToF ucundaki tampondan (x = -248, tek
nokta, egim nominal 1,0) CAL,0,0,1.0,tof_b + SRC,1 + SAVE + CFG dogrulamasi. ToF karsi tamponu gormez."""

from datetime import datetime

import pytest

from ballbeam.calib_store import BumperCalibration, bumper_fit
from ballbeam.client import DeviceClient
from ballbeam.fake_esp32 import FakeESP32
from ballbeam.link import LoopbackLink
from ballbeam.protocol import Config, RawSample, Status

JITTER = [0, 3, -2, 1, -3, 2, 0, -1, 3, -2, 1, -3, 2, -1, 0, 2]   # mm, tepeden tepeye 6


def stat(t, tof, tof_ok=True):
    return Status(t, False, tof_ok, True, tof, 0, False)


def stats(center, t0, t1, jitter=JITTER):
    """10 Hz K,stat akisi."""
    return [stat(t, center + jitter[(t // 100) % len(jitter)]) for t in range(t0, t1, 100)]


def good_cfg(tof_k, tof_b, **kw):
    base = dict(trim_us=0.0, direction=1, cal_ok=True, tel_k=0.0, tel_b=0.0,
                tof_k=tof_k, tof_b=tof_b, saved=True, src=1)
    base.update(kw)
    return Config(**base)


def tof_cal():
    return BumperCalibration(source="tof", clock=lambda: datetime(2026, 12, 1, 10, 20, 30))


def drive(cal, msgs):
    out = []
    for m in msgs:
        out.extend(cal.feed(m))
    return out


def minus_side(cal, minus=65, t1=2300):
    cmds = cal.start()
    cmds += drive(cal, stats(minus, 0, t1))
    return cmds


def test_tof_start_levels_beam_to_tof_side_without_raw_mode():
    assert tof_cal().start() == [("SRV", -20.0)]


def test_tof_happy_path_command_order_and_single_point_fit():
    cal = tof_cal()
    cmds = minus_side(cal)
    assert cmds[0] == ("SRV", -20.0)
    tail = cmds[1:]
    assert [c[0] for c in tail] == ["SRV", "CAL", "SRC", "SAVE", "CFG"]   # SRC, SAVE'den once
    assert tail[0] == ("SRV", 0.0) and tail[2] == ("SRC", 1)
    assert tail[1][1:3] == (0.0, 0.0)
    assert tail[1][3] == 1.0                                              # nominal egim
    assert tail[1][4] == pytest.approx(-248.0 - 65.0, abs=2.0)          # konum = tof - 313
    assert cal.state == "verify"
    cal.feed(good_cfg(tail[1][3], tail[1][4], trim_us=4.0, direction=-1))
    assert cal.state == "done" and cal.error is None
    rec = cal.result
    assert (rec.tel_k, rec.tel_b) == (0.0, 0.0)
    assert (rec.trim_us, rec.direction) == (4.0, -1)
    assert rec.points["tof_minus"] == pytest.approx(65, abs=2) and rec.points["tof_plus"] is None
    assert rec.points["adc_plus"] is None and rec.points["adc_minus"] is None


def test_tof_ignores_raw_samples():
    cal = tof_cal()
    cal.start()
    cmds = drive(cal, [RawSample(t, 40000) for t in range(0, 3000, 10)])
    assert cmds == [] and cal.state == "minus"


def test_tof_settle_needs_quiet_window_not_single_samples():
    cal = tof_cal()
    cal.start()
    wild = [stat(t, 65 + (40 if (t // 100) % 2 else -40)) for t in range(0, 16000, 100)]
    drive(cal, wild)
    assert cal.state == "failed" and "oturmad" in cal.error


def test_tof_does_not_settle_before_min_phase_time():
    cal = tof_cal()
    cal.start()
    assert drive(cal, stats(65, 0, 900)) == [] and cal.state == "minus"


def test_tof_no_readings_times_out_with_reason():
    cal = tof_cal()
    cal.start()
    drive(cal, [stat(t, None, tof_ok=False) for t in range(0, 16000, 100)])
    assert cal.state == "failed" and "oturmad" in cal.error


def test_tof_rolling_ball_is_not_settled():
    cal = tof_cal()
    cal.start()
    drive(cal, [stat(t, 30 + t // 20) for t in range(0, 1500, 100)])   # 5 mm/100 ms kayiyor
    assert cal.state == "minus"


def test_tof_wall_reading_outside_window_never_counts_as_settled():
    cal = tof_cal()
    cmds = minus_side(cal, minus=114, t1=16000)  # tunel zemini sabit 114: bilye hala tamponda degil
    assert cal.state == "failed" and "oturmad" in cal.error
    assert not any(c[0] == "CAL" for c in cmds)


def _verified(cal):
    cmds = minus_side(cal)
    return next(c for c in cmds if c[0] == "CAL")


def test_tof_verify_fails_if_source_did_not_switch():
    cal = tof_cal()
    c = _verified(cal)
    cal.feed(good_cfg(c[3], c[4], src=0))
    assert cal.state == "failed" and "ToF" in cal.error and "ana sensör" in cal.error.lower()


def test_tof_verify_fails_on_coefficient_mismatch_or_unsaved():
    cal = tof_cal()
    c = _verified(cal)
    cal.feed(good_cfg(c[3] + 0.2, c[4]))
    assert cal.state == "failed" and "doğrula" in cal.error.lower()
    cal2 = tof_cal()
    c = _verified(cal2)
    cal2.feed(good_cfg(c[3], c[4], saved=False))
    assert cal2.state == "failed" and "kaydedil" in cal2.error.lower()


def test_tof_cancel_levels_beam():
    cal = tof_cal()
    cal.start()
    assert cal.cancel() == [("SRV", 0.0)]


def test_unknown_source_rejected():
    with pytest.raises(ValueError):
        BumperCalibration(source="lidar")


# --- uctan uca: ADS1115 yok, bos NVS ---

def run_calibration(fake, pc, cal, max_s=40.0):
    client = DeviceClient(pc)
    for cmd, *args in cal.start():
        client.send(cmd, *args)
    for _ in range(int(max_s / 0.1)):
        fake.run_for(0.1)
        for msg in client.poll(include_status=True):
            for cmd, *args in cal.feed(msg):
                client.send(cmd, *args)
        if cal.state in ("done", "failed"):
            break
    return client


def test_end_to_end_tof_calibration_without_ads():
    dev, pc = LoopbackLink.pair()
    nvs = {}
    fake = FakeESP32(dev, nvs=nvs, ads_present=False)
    cal = BumperCalibration(source="tof")
    client = run_calibration(fake, pc, cal)
    assert cal.state == "done", cal.error
    rec = cal.result
    assert (rec.tel_k, rec.tel_b) == (0.0, 0.0)
    assert rec.tof_k == 1.0
    assert rec.tof_b == pytest.approx(-278.0, abs=6.0)
    assert nvs["src"] == 1 and nvs["cal"][:2] == (0.0, 0.0)
    fake.reboot()
    client.send("CFG")
    fake.tick()
    client.poll(include_status=True)
    cfg = client.last_config
    assert cfg.src == 1 and cfg.cal_ok and cfg.saved
    client.send("RUN")
    fake.run_for(0.3)
    while client.poll():
        pass
    assert client.last_ack == "RUN" and client.last_error is None
