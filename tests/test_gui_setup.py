import json
from types import SimpleNamespace

import pytest

from ballbeam import calib_store
from ballbeam.app_core import ModelOverlay
from ballbeam.client import DeviceClient
from ballbeam.fake_esp32 import FakeESP32
from ballbeam.gui import MainWindow
from ballbeam.gui_setup import LEVER_TEXT, SAVE_FAIL, fmt_trim
from ballbeam.link import LoopbackLink
from ballbeam.params import BeamParams
from ballbeam.protocol import Config
from ballbeam.setup_core import SweepRun


def make_rig(qtbot, tmp_path, nvs=None):
    pc, dev = LoopbackLink.pair()
    fake = FakeESP32(dev, nvs=nvs)
    win = MainWindow(DeviceClient(pc), ModelOverlay(BeamParams()), data_dir=tmp_path)
    qtbot.addWidget(win)
    page = win._pages["servo"]
    return SimpleNamespace(win=win, fake=fake, page=page, tmp=tmp_path)


def pump(r, seconds=0.1):
    for _ in range(round(seconds / 0.01)):
        r.fake.tick()
    r.win.update_from_device()


@pytest.fixture
def rig(qtbot, tmp_path):
    r = make_rig(qtbot, tmp_path)
    r.win.show_page("servo")
    pump(r)
    return r


def test_fmt_trim_and_sweep_run():
    assert fmt_trim(12) == "+12 µs (≈ +1,1°)"
    assert fmt_trim(-10) == "−10 µs (≈ −0,9°)"
    assert fmt_trim(0) == "0 µs (≈ 0,0°)"
    run = SweepRun(60.0)
    assert not run.done(59.9) and run.done(60.0) and run.remaining(45.0) == 15.0


def test_zero_and_jog_send_absolute_srv_and_show_angle(rig):
    p = rig.page
    p.jog(2.0)
    p.jog(-0.5)
    pump(rig)
    assert rig.fake._srv == 1.5
    assert p.angle_value.text() == "1,5°"
    p.btn_zero.click()
    assert p.angle_value.text() == "0,0°" and p.setup.angle == 0.0


def test_lever_warning_over_20_and_limit_disables_buttons(rig):
    p = rig.page
    assert p.lever_warn.isHidden() and LEVER_TEXT.startswith("Kol takılıyken")
    for _ in range(10):
        p.jog(2.0)
    assert p.setup.angle == 20.0 and p.lever_warn.isHidden()
    p.jog(0.5)
    assert not p.lever_warn.isHidden()
    for _ in range(4):
        p.jog(2.0)
    for _ in range(3):
        p.jog(0.5)
    assert p.setup.angle == 30.0
    plus = [b for b, d in p._jog_buttons if d > 0]
    assert all(not b.isEnabled() for b in plus)
    p.jog(2.0)
    assert p.setup.angle == 30.0


def test_trim_buttons_send_trim_and_clamp(rig):
    p = rig.page
    for _ in range(11):
        p.trim_by(10.0)
    assert p.setup.trim_us == 100.0 and p.trim_value.text() == "+100 µs (≈ +9,0°)"
    assert all(not b.isEnabled() for b, d in p._trim_buttons if d > 0)
    pump(rig)
    p.trim_by(-1.0)
    assert p.setup.trim_us == 99.0


def test_trim_save_writes_json_and_shows_saved(rig):
    p = rig.page
    p.trim_by(10.0)
    p.btn_save_trim.click()
    pump(rig)
    assert not p.save_badge.isHidden() and p.save_badge.text() == "Kaydedildi"
    assert rig.fake.nvs["trim_us"] == 10.0
    rec = calib_store.load_latest(rig.tmp / "calibration")
    assert rec.trim_us == 10.0 and rec.tel_k == pytest.approx(1 / 28.03)   # kalibrasyon alanları korunur


def test_trim_save_failure_shows_warning_not_saved(rig):
    rig.fake.store_fails = True
    p = rig.page
    p.trim_by(5.0)
    p.btn_save_trim.click()
    pump(rig)
    assert p.save_badge.isHidden() and p.save_msg.text() == SAVE_FAIL
    assert calib_store.load_latest(rig.tmp / "calibration") is None


def test_save_timeout_without_reply(rig):
    p = rig.page
    p.save_trim()
    p.tick(p._clock() + 10.0)           # cihaz konuşmadı
    assert p.save_msg.text() == SAVE_FAIL


def test_entering_page_reads_trim_from_device(qtbot, tmp_path):
    r = make_rig(qtbot, tmp_path, nvs={"trim_us": 12.0, "direction": 1})
    r.win.show_page("servo")
    pump(r)
    assert r.page.trim_value.text() == "+12 µs (≈ +1,1°)"


def test_sweep_countdown_restart_count_and_return_to_zero(rig):
    p, t = rig.page, [1000.0]
    p._clock = lambda: t[0]
    p.start_sweep(60.0)
    assert p.sweeping and p.btn_sweep.text() == "Süpürmeyi durdur"
    for step in range(1, 16):
        t[0] = 1000.0 + step
        p.tick(t[0])
        pump(rig, 0.05)
    assert "Kalan süre: 00:4" in p.sweep_info.text()
    rig.fake.reboot()
    pump(rig, 0.3)
    p.tick(1016.0)
    assert p.restarts == 1 and "yeniden başlama sayısı: 1" in p.sweep_info.text()
    p.tick(1061.0)                      # süre doldu
    assert not p.sweeping and p.setup.angle == 0.0 and p.btn_sweep.text() == "Süpürmeyi başlat"
    assert p.sweep_box.currentData() == 600.0


def test_leaving_page_and_stop_button_send_stop(rig):
    p = rig.page
    p.jog(2.0)
    p.start_sweep(60.0)
    rig.win.btn_stop.click()
    assert not p.sweeping and p.setup.angle == 0.0
    pump(rig, 0.05)
    assert rig.fake._mode == "IDLE"      # STOP işlendi
    p.start_sweep(60.0)
    rig.win.show_page("control")
    assert not p.sweeping
    sent = []
    rig.win._client.send = lambda *a: sent.append(a)
    p.on_leave()
    assert sent == [("STOP",)]


def test_trim_record_keeps_points_and_prefers_device_cal(tmp_path):
    base = calib_store.CalibRecord("2026-11-20T10:00:00", 0.0, 1, 0.03, -1.0, 1.0, -2.0, points={"a": 1}, notes="n")
    calib_store.save_record(base, tmp_path)
    cfg = Config(7.0, -1, False, 9.0, 9.0, 9.0, 9.0, True)
    rec = calib_store.trim_record(cfg, tmp_path, lambda: __import__("datetime").datetime(2026, 12, 1))
    assert (rec.trim_us, rec.direction, rec.tel_k, rec.points, rec.notes) == (7.0, -1, 0.03, {"a": 1}, "n")
    cfg2 = Config(7.0, 1, True, 0.04, 0.5, 1.0, -3.0, True)
    assert calib_store.trim_record(cfg2, tmp_path).tof_b == -3.0


def test_no_calibration_warns_in_top_bar_and_blocks_run(qtbot, tmp_path):
    r = make_rig(qtbot, tmp_path, nvs={})
    pump(r, 0.2)
    win = r.win
    assert win.no_cal and not win._cal_badge.isHidden()
    assert win._cal_badge.text() == "Kalibrasyon yok. Test sihirbazında Kalibre et'e basın."
    assert not win.btn_run.isEnabled() and "Kalibre et" in win.btn_run.toolTip()
    assert win._errors["run"].text() == win._cal_badge.text()
    win._set_connected(False)
    win._connected = None
    win._set_connected(True)             # yeniden bağlanınca da kapalı kalır
    assert not win.btn_run.isEnabled() and win.btn_stop.isEnabled()
    r.win.send_run()                     # cihaz E,no_cal döner
    pump(r, 0.1)
    assert win.status_text().startswith("Kalibrasyon yok.")


def test_with_calibration_run_stays_enabled(rig):
    pump(rig, 0.2)
    assert not rig.win.no_cal and rig.win._cal_badge.isHidden() and rig.win.btn_run.isEnabled()
