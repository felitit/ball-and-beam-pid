import json
from types import SimpleNamespace

import pytest

from ballbeam.app_core import ModelOverlay
from ballbeam.client import DeviceClient
from ballbeam.fake_esp32 import FakeESP32
from ballbeam.gui import MainWindow
from ballbeam.link import LoopbackLink
from ballbeam.params import BeamParams


def make_rig(qtbot, tmp_path, **fake_kw):
    pc, dev = LoopbackLink.pair()
    fake = FakeESP32(dev, **fake_kw)
    win = MainWindow(DeviceClient(pc), ModelOverlay(BeamParams()), data_dir=tmp_path)
    qtbot.addWidget(win)
    return SimpleNamespace(win=win, fake=fake, page=win._pages["wizard"], tmp=tmp_path)


def pump(r, seconds=0.1):
    for _ in range(round(seconds / 0.05)):
        for _ in range(5):
            r.fake.tick()
        r.win.update_from_device()
    r.page.refresh()


def labels(r):
    return [lab.text() for lab in r.page.status_labels]


def test_wizard_lists_six_steps_with_text_status(qtbot, tmp_path):
    r = make_rig(qtbot, tmp_path)
    assert len(r.page.step_buttons) == 6 and labels(r) == ["Bekliyor"] * 6
    assert r.page.step_buttons[4].text() == "5. Tampon kalibrasyonu"
    assert r.page.btn_start.text() == "Başlat" and not r.page.chk_auto.isVisibleTo(r.page)


def test_connect_step_runs_from_button_and_saves_result(qtbot, tmp_path):
    r = make_rig(qtbot, tmp_path)
    r.win.show_page("wizard")
    r.page.btn_start.click()
    assert labels(r)[0] == "Sürüyor"
    pump(r, 0.6)
    assert labels(r)[0] == "Geçti" and r.page.verdict.text() == "Geçti"
    assert "0x48" in r.page.message.text()
    assert list((tmp_path / "tests").rglob("*_connect.json"))
    assert r.page.btn_start.text() == "Yeniden çalıştır"


def test_failed_step_warns_but_next_step_can_continue(qtbot, tmp_path):
    r = make_rig(qtbot, tmp_path, tof_present=False)
    r.win.show_page("wizard")
    r.page.btn_start.click()
    pump(r, 0.6)
    assert labels(r)[0] == "Kaldı" and r.page.message.text().startswith("ToF sensörü bulunamadı (0x29).")
    r.page.select_index(1)
    assert not r.page.warn.isHidden() and "Bağlantı ve I2C" in r.page.warn.text()
    assert not r.page.btn_start.isEnabled()
    r.page.btn_override.click()
    assert r.page.warn.isHidden() and r.page.btn_start.isEnabled()


def test_servo_step_form_reads_inputs_and_restarts_come_from_servo_page(qtbot, tmp_path):
    r = make_rig(qtbot, tmp_path)
    r.win.show_page("wizard")
    r.page.select_step("servo")
    r.page.btn_start.click()
    assert set(r.page._fields) == {"v_min", "angle", "touchable"}
    assert "yeniden başlama sayısı: 0" in r.page.lines.text()
    r.page._fields["v_min"].setText("4,9")
    r.page._fields["angle"].setText("0.1")
    r.page._fields["touchable"].setChecked(True)
    r.page.do_action("submit")
    pump(r, 0.3)
    assert labels(r)[1] == "Geçti"


def test_calibrate_from_top_bar_then_run_unblocked(qtbot, tmp_path):
    r = make_rig(qtbot, tmp_path, nvs={})
    pump(r, 0.3)
    assert r.win.no_cal and not r.win.btn_run.isEnabled()
    r.win.btn_calibrate.click()
    assert r.win.current_page() == "wizard" and r.page.step.key == "cal"
    assert r.page.btn_start.text() == "Kalibre et" and not r.page.chk_auto.isHidden()
    r.page.btn_start.click()
    pump(r, 1.0)
    assert "Kiriş servo tarafına yatırılıyor" in r.page.progress.text()
    pump(r, 25.0)
    assert labels(r)[4] == "Geçti"
    assert "Karta yazıldı ve geri okundu" in r.page.message.text()
    assert (tmp_path / "calibration" / "latest.json").exists()
    assert not r.win.no_cal and r.win.btn_run.isEnabled()


def test_stop_button_cancels_running_calibration(qtbot, tmp_path):
    r = make_rig(qtbot, tmp_path, nvs={})
    r.page.start_step("cal")
    pump(r, 0.5)
    r.win.btn_stop.click()
    pump(r, 0.2)
    assert not r.page.core.step("cal").running and r.fake._mode == "IDLE"
    assert r.fake._raw is False


def test_auto_calibrate_setting_roundtrip_and_startup_run(qtbot, tmp_path):
    r = make_rig(qtbot, tmp_path, nvs={})
    r.page.chk_auto.setChecked(True)
    assert json.loads((tmp_path / "app_settings.json").read_text(encoding="utf-8")) == {"auto_calibrate": True}
    r2 = make_rig(qtbot, tmp_path, nvs={})            # ayar açık: bağlantıdan sonra kalibrasyon başlar
    assert r2.page.chk_auto.isChecked()
    pump(r2, 0.5)
    assert r2.page.core.step("cal").running
    pump(r2, 25.0)
    assert labels(r2)[4] == "Geçti" and not r2.win.no_cal


def test_auto_calibrate_default_off(qtbot, tmp_path):
    r = make_rig(qtbot, tmp_path, nvs={})
    pump(r, 1.0)
    assert not r.page.chk_auto.isChecked() and not r.page.core.step("cal").running


def test_sensor_step_shows_result_and_lattice_form(qtbot, tmp_path):
    r = make_rig(qtbot, tmp_path)
    r.page.start_step("sensor")
    pump(r, 40.0)
    assert labels(r)[5] in ("Belirsiz", "Geçti")
    assert r.page.message.text().startswith("Gürültü: tepeden tepeye")
    assert "x" in r.page._fields and r.page._fields["x"].text() == "-230"
    assert "Kafes doğrulaması (isteğe bağlı, tünel sökülür)" in r.page.lines.text()


def test_skip_marks_step_and_every_button_has_text(qtbot, tmp_path):
    r = make_rig(qtbot, tmp_path)
    r.page.select_index(2)
    r.page.btn_skip.click()
    assert labels(r)[2] == "Atlandı"
    for b in r.page.findChildren(type(r.page.btn_start)):
        assert b.text().strip()
