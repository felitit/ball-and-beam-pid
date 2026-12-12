"""Ana sensör seçimi (protokol v2.1 SRC): rozet, kazanç, ToF kalibrasyonu, go/no-go atlama."""

from types import SimpleNamespace

from ballbeam.app_core import ModelOverlay
from ballbeam.client import DeviceClient
from ballbeam.controller import TOF_GAINS
from ballbeam.fake_esp32 import FakeESP32
from ballbeam.gui import WIRE_GAINS, MainWindow
from ballbeam.link import LoopbackLink
from ballbeam.params import BeamParams

TOF_NVS = {"trim_us": 0.0, "direction": 1, "cal": (0.0, 0.0, 1.0, -278.0), "src": 1}


def make_rig(qtbot, tmp_path, **fake_kw):
    pc, dev = LoopbackLink.pair()
    fake = FakeESP32(dev, **fake_kw)
    win = MainWindow(DeviceClient(pc), ModelOverlay(BeamParams()), data_dir=tmp_path)
    qtbot.addWidget(win)
    return SimpleNamespace(win=win, fake=fake, page=win._pages["wizard"])


def pump(r, seconds=0.1):
    for _ in range(round(seconds / 0.05)):
        for _ in range(5):
            r.fake.tick()
        r.win.update_from_device()
    r.page.refresh()


def gains_text(r):
    return tuple(float(e.text()) for e in r.win._gain_edits)


def test_wire_mode_default_has_no_badge_and_default_gains(qtbot, tmp_path):
    r = make_rig(qtbot, tmp_path)
    pump(r, 0.3)
    assert r.win.source == 0 and not r.win._src_badge.isVisibleTo(r.win)
    assert gains_text(r) == WIRE_GAINS and r.page.source_buttons[0].isChecked()


def test_startup_reads_src_from_cfg_shows_badge_and_sends_tof_gains(qtbot, tmp_path):
    r = make_rig(qtbot, tmp_path, nvs=dict(TOF_NVS), ads_present=False)
    pump(r, 0.3)
    assert r.win.source == 1 and r.win._src_badge.text() == "ToF modu (geçici)"
    assert gains_text(r) == TOF_GAINS and tuple(r.fake._pid.kp for _ in (0,)) == (TOF_GAINS[0],)
    assert r.page.source_buttons[1].isChecked() and not r.win.no_cal


def test_choosing_tof_sends_src_save_and_switches_gains_back_and_forth(qtbot, tmp_path):
    r = make_rig(qtbot, tmp_path, ads_present=False)
    pump(r, 0.3)
    r.page.source_buttons[1].click()
    pump(r, 0.3)
    assert r.win.source == 1 and r.fake.nvs["src"] == 1 and gains_text(r) == TOF_GAINS
    assert r.win._src_badge.isVisibleTo(r.win)
    r.page.source_buttons[0].click()
    pump(r, 0.3)
    assert r.win.source == 0 and gains_text(r) == WIRE_GAINS and not r.win._src_badge.isVisibleTo(r.win)


def test_no_cal_warning_names_the_active_source(qtbot, tmp_path):
    r = make_rig(qtbot, tmp_path, nvs={}, ads_present=False)
    pump(r, 0.3)
    r.page.source_buttons[1].click()
    pump(r, 0.3)
    assert r.win.no_cal and r.win._cal_badge.text().startswith("ToF kalibrasyonu yok")
    assert r.win.status_text() is not None


def test_tof_calibration_needs_no_ads_and_reports_plain_result(qtbot, tmp_path):
    r = make_rig(qtbot, tmp_path, nvs={}, ads_present=False)
    pump(r, 0.3)
    r.page.source_buttons[1].click()
    pump(r, 0.3)
    r.page.select_step("cal")
    r.page.btn_start.click()
    pump(r, 30.0)
    assert r.page.core.label("cal") == "Geçti"
    assert r.page.message.text() == "Kalibrasyon tamam (ToF). Karta yazıldı."
    assert "ToF: konum" in r.page.detail.text() and not r.page.detail.isHidden()
    assert not r.win.no_cal and r.fake.nvs["src"] == 1


def test_tof_calibration_refused_without_tof_sensor_and_beam_untouched(qtbot, tmp_path):
    r = make_rig(qtbot, tmp_path, nvs=dict(TOF_NVS), ads_present=False, tof_present=False)
    pump(r, 0.3)
    r.page.start_step("cal")
    pump(r, 0.3)
    assert r.page.core.label("cal") == "Kaldı"
    assert r.page.message.text().startswith("ToF sensörü (0x29) bulunamadı")
    assert r.fake._mode == "IDLE"


def test_wire_calibration_still_refuses_without_ads(qtbot, tmp_path):
    r = make_rig(qtbot, tmp_path, nvs={}, ads_present=False)
    pump(r, 0.3)
    r.page.start_step("cal")
    pump(r, 0.2)
    assert "ADS1115" in r.page.message.text()


def test_sensor_step_in_tof_mode_is_suggested_skip_not_failure(qtbot, tmp_path):
    r = make_rig(qtbot, tmp_path, nvs=dict(TOF_NVS), ads_present=False)
    pump(r, 0.3)
    r.page.select_step("sensor")
    assert "tel sensörünü ölçer" in r.page.lines.text()
    r.page.btn_start.click()
    pump(r, 0.3)
    assert r.page.core.label("sensor") == "Atlandı" and not r.page.core.step("sensor").running
    assert r.fake._mode == "IDLE"


def test_segmented_control_disabled_while_step_runs(qtbot, tmp_path):
    r = make_rig(qtbot, tmp_path, nvs={})
    pump(r, 0.3)
    r.page.start_step("cal")
    pump(r, 0.3)
    assert not r.page.source_buttons[1].isEnabled()
