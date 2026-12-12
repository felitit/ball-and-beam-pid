import math
import re
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QPushButton

import app
from ballbeam import gui, gui_analysis, gui_theme
from ballbeam.app_core import ModelOverlay, load_csv
from ballbeam.client import DeviceClient
from ballbeam.controller import DEFAULT_GAINS
from ballbeam.fake_esp32 import FakeESP32
from ballbeam.gui import MainWindow
from ballbeam.link import LoopbackLink
from ballbeam.params import BeamParams

ROOT = Path(__file__).resolve().parent.parent
HEX = re.compile(r"#[0-9A-Fa-f]{6}\b")


def make_rig(qtbot, reconnect=None):
    pc, dev = LoopbackLink.pair()
    fake = FakeESP32(dev)
    win = MainWindow(DeviceClient(pc), ModelOverlay(BeamParams()), reconnect)
    qtbot.addWidget(win)
    return SimpleNamespace(win=win, fake=fake, pc=pc, peer=dev)


@pytest.fixture
def rig(qtbot):
    return make_rig(qtbot)


def run(r, seconds):
    for _ in range(round(seconds / 0.1)):
        r.fake.run_for(0.1)
        r.win.update_from_device()


def push(r, t_ms, pos, ref=0.0, state="RUN"):
    r.peer.write(f"T,{t_ms},{ref!r},{pos!r},0.0,{state}\n")


def test_builds_without_writing_and_shows_state(rig):
    assert rig.peer.read_lines() == ["TOL,0.0", "SLEW,45.0", "ULIM,13.0", "CFG"]        # açılışta yalnız okuma: ana sensör ve kalibrasyon
    run(rig, 0.3)
    assert rig.win._state_badge.text() == "Boşta"
    assert "Oturum: 0" in rig.win.status_text()
    assert len(rig.win.plot_data()["t"]) == 30


def test_start_step_writes_sig_then_run(rig):
    rig.peer.read_lines()
    rig.win.start_signal("step", 50, 0, 0)
    assert rig.peer.read_lines() == ["SIG,step,50.0,0.0,0.0", "TOL,0.0", "SLEW,45.0", "ULIM,13.0", "RUN"]


def test_step_response_fills_curves_and_metrics(rig):
    rig.win.start_signal("step", 50, 0, 0)
    run(rig, 3.0)
    data = rig.win.plot_data()
    assert len(data["pos"]) > 100
    assert len(data["model"]) > 100 and len(data["model_t"]) == len(data["model"])
    m = rig.win.last_metrics
    assert math.isfinite(m["real"]["overshoot_pct"])
    assert math.isfinite(m["model"]["overshoot_pct"])
    assert set(m["diff"]) == set(m["real"])
    assert rig.win._metric_cells[0][1].text() != "—"      # Gerçek sütunu, aşım
    assert rig.win._state_badge.text() == "Çalışıyor"
    assert data["pos"][-1] > 30                              # top hedefe doğru gitti


def test_second_signal_does_not_resend_run_when_running(rig):
    rig.win.start_signal("step", 50, 0, 0)
    run(rig, 0.3)
    rig.peer.read_lines()
    rig.win.start_signal("ramp", 40, 10, 0)
    assert rig.peer.read_lines() == ["SIG,ramp,40.0,10.0,0.0"]


def test_non_step_signal_leaves_metrics_empty(rig):
    rig.win.start_signal("sine", 20, 0.5, 0)
    run(rig, 2.0)
    assert rig.win.last_metrics == {"model": {}, "real": {}, "diff": {}}
    assert all(c.text() == "—" for row in rig.win._metric_cells for c in row)
    assert len(rig.win.plot_data()["model"]) > 0


def test_invalid_gains_never_sent(rig):
    rig.peer.read_lines()
    for bad in ((-1, 0, 0), (math.nan, 0, 0), (1, math.inf, 0)):
        rig.win.set_gains(*bad)
        assert "Geçersiz" in rig.win.status_text()
        assert not rig.win._errors["gains"].isHidden()
    rig.win.set_gains("x", 0, 0)
    assert "sayı olmalı" in rig.win.status_text()
    assert rig.peer.read_lines() == []


def test_invalid_gain_text_in_field(rig):
    rig.peer.read_lines()
    rig.win._gain_edits[0].setText("-1")
    rig.win.btn_apply.click()
    assert rig.peer.read_lines() == []
    assert "Geçersiz" in rig.win._errors["gains"].text()
    rig.win._gain_edits[0].setText("1,5")           # Türkçe ondalık virgül
    rig.win.btn_apply.click()
    assert rig.peer.read_lines() == [f"GAIN,1.5,{DEFAULT_GAINS[1]},{DEFAULT_GAINS[2]}"]
    assert rig.win._errors["gains"].isHidden()


def test_invalid_ref_and_signals_never_sent(rig):
    rig.peer.read_lines()
    for ref in (231, -500, math.nan, math.inf):
        rig.win.set_ref(ref)
    for args in (("tri", 10, 1, 0), ("step", math.nan, 0, 0), ("sine", 10, 0, 0),
                 ("square", 10, -1, 0), ("ramp", 10, math.inf, 0), ("step", 10, 0, math.nan)):
        rig.win.start_signal(*args)
    assert rig.peer.read_lines() == []
    assert rig.win.plot_data()["model"].size == 0
    rig.win.set_ref(230)
    rig.win.set_ref(-12.5)
    assert rig.peer.read_lines() == ["REF,230.0", "REF,-12.5"]


def test_device_error_shown_in_status_and_field(rig):
    rig.win.set_gains(1, 0, 0.5)
    rig.peer.write("E,bad_args\n")
    rig.win.update_from_device()
    assert "bad_args" in rig.win.status_text()
    assert "bad_args" in rig.win._errors["gains"].text()


def test_bad_lines_counted_in_status(rig):
    rig.peer.write("garbage\n")
    rig.win.update_from_device()
    assert "Bozuk satır: 1" in rig.win.status_text()


def test_segment_change_clears_plot_and_sets_status(rig):
    rig.win.start_signal("step", 50, 0, 0)
    run(rig, 1.0)
    assert len(rig.win.plot_data()["pos"]) == 100
    rig.fake = FakeESP32(rig.peer)                  # cihaz yeniden başladı: saat sıfırlandı
    run(rig, 0.5)
    data = rig.win.plot_data()
    assert len(data["pos"]) == 50 and data["t"][0] == 0.0
    assert "Cihaz yeniden başladı (oturum 1)" in rig.win.status_text()
    assert data["model"].size == 0 and rig.win.last_metrics["model"] == {}


def test_decreasing_t_ms_through_peer_restarts_session(rig):
    for k in range(5):
        push(rig, 1000 + 10 * k, 1.0)
    rig.win.update_from_device()
    for k in range(3):
        push(rig, 10 * k, 2.0)
    rig.win.update_from_device()
    assert list(rig.win.plot_data()["pos"]) == [2.0, 2.0, 2.0]
    assert "yeniden başladı" in rig.win.status_text()


def test_disturbance_marked_and_listed(rig):
    for k in range(800):
        t = k * 10
        pos = 30.0 if 4000 <= t < 5000 else 0.0
        push(rig, t, pos)
        if k % 10 == 9:
            rig.win.update_from_device()
    rig.win.update_from_device()
    d = rig.win.disturbances
    assert len(d) == 1 and d[0].peak_dev_mm == pytest.approx(30.0)
    assert len(rig.win._dist_lines) == 1
    assert "30 mm" in rig.win._dist_label.text()


def test_analysis_throttled_by_data_time(rig, monkeypatch):
    calls = []
    real = gui_analysis.detect_disturbances
    monkeypatch.setattr(gui_analysis, "detect_disturbances", lambda *a, **k: calls.append(1) or real(*a, **k))
    for k in range(250):                              # 2.5 s veri, 10 örnek/çağrı
        push(rig, k * 10, 0.0)
        if k % 10 == 9:
            rig.win.update_from_device()
    assert len(calls) == 3                            # t=0.09 (ilk), 1.09, 2.09


def test_connection_loss_disables_sending(rig):
    run(rig, 0.3)
    rig.pc.close()
    rig.win.update_from_device()
    win = rig.win
    assert win._conn_label.text() == "Bağlantı koptu"
    assert win._conn_label.color() == gui_theme.tokens(gui_theme.active_scheme())["warn"]
    for b in (win.btn_run, win.btn_stop, win.btn_apply, win.btn_signal):
        assert not b.isEnabled()
    assert win.btn_reconnect.isHidden()               # reconnect verilmedi
    assert len(win.plot_data()["pos"]) == 30          # grafik son veriyle kalır
    win.set_gains(1, 0, 0)
    assert "Bağlantı yok" in win.status_text()


def test_reconnect_swaps_client(qtbot):
    made = {}

    def reconnect():
        pc, dev = LoopbackLink.pair()
        made["fake"] = FakeESP32(dev)
        return DeviceClient(pc)

    r = make_rig(qtbot, reconnect)
    run(r, 0.2)
    r.pc.close()
    r.win.update_from_device()
    assert not r.win.btn_reconnect.isHidden() and r.win.btn_reconnect.isEnabled()
    r.win.btn_reconnect.click()
    assert r.win.btn_run.isEnabled() and r.win.btn_reconnect.isHidden()
    made["fake"].run_for(0.3)
    r.win.update_from_device()
    assert len(r.win.plot_data()["pos"]) == 30
    assert r.win._conn_label.text() == "Bağlı"


def test_stop_and_run_buttons_and_escape(rig):
    rig.peer.read_lines()
    rig.win.btn_stop.click()
    rig.win.btn_run.click()
    assert rig.peer.read_lines() == ["STOP", "TOL,0.0", "SLEW,45.0", "ULIM,13.0", "RUN"]
    esc = [s for s in rig.win.findChildren(QShortcut) if s.key() == QKeySequence(Qt.Key_Escape)]
    assert len(esc) == 1
    esc[0].activated.emit()
    assert rig.peer.read_lines() == ["STOP"]


def test_slider_release_sends_ref_not_drag(rig):
    rig.peer.read_lines()
    rig.win._slider.setSliderDown(True)
    rig.win._slider.setValue(500)
    assert rig.peer.read_lines() == []
    assert rig.win._ref_edit.text() == "50.0"
    rig.win._slider.setSliderDown(False)              # bırakma
    assert rig.peer.read_lines() == ["REF,50.0"]


def test_signal_param_row_follows_selection(rig):
    win = rig.win
    assert win._param_edit.isHidden()
    win._signal_box.setCurrentIndex(2)
    assert not win._param_edit.isHidden() and win._param_caption.text() == "Frekans (Hz)"
    win._signal_box.setCurrentIndex(1)
    assert win._param_caption.text() == "Hız (mm/s)"
    win._signal_box.setCurrentIndex(0)
    assert win._param_edit.isHidden()


def test_pause_freezes_plot_but_keeps_collecting(rig):
    run(rig, 0.5)
    rig.win._pause_btn.setChecked(True)
    run(rig, 0.5)
    assert len(rig.win.plot_data()["pos"]) == 100
    assert len(rig.win._c_pos.getData()[0]) == 50
    rig.win._pause_btn.setChecked(False)
    run(rig, 0.1)
    assert len(rig.win._c_pos.getData()[0]) == 110


def test_save_to_writes_csv_and_png(rig, tmp_path):
    rig.win.start_signal("step", 50, 0, 0)
    run(rig, 2.0)
    path = tmp_path / "run.csv"
    rig.win.save_to(str(path))
    saved = load_csv(path)
    assert len(saved["t_s"]) == 200
    assert saved["pos_mm"][-1] == pytest.approx(rig.win.plot_data()["pos"][-1])
    assert math.isfinite(saved["model_mm"][100])
    assert (tmp_path / "run.png").stat().st_size > 0


def test_save_failure_reported_not_raised(rig, tmp_path):
    rig.win.save_to(str(tmp_path / "yok" / "run.csv"))
    assert "Kaydedilemedi" in rig.win.status_text()


def test_run_realtime_ticks_and_stops_promptly():
    pc, dev = LoopbackLink.pair()
    stop = threading.Event()
    th = threading.Thread(target=app.run_realtime, args=(FakeESP32(dev), stop), daemon=True)
    th.start()
    time.sleep(0.5)
    stop.set()
    t0 = time.monotonic()
    th.join(timeout=2.0)
    assert not th.is_alive() and time.monotonic() - t0 < 0.5
    assert 25 <= len(pc.read_lines()) <= 75           # ~50 tick, monotonic takvim


def test_start_fake_streams_telemetry():
    pc, stop, th = app.start_fake()
    time.sleep(0.2)
    stop.set()
    th.join(timeout=2.0)
    assert not th.is_alive() and pc.read_lines()


def test_parse_args():
    assert app.parse_args(["--fake"]).fake
    assert app.parse_args(["--port", "COM3"]).port == "COM3"
    with pytest.raises(SystemExit):
        app.parse_args(["--fake", "--port", "COM3"])


def test_parse_number():
    assert gui._parse_number(" 1,5 ", "x") == 1.5
    for bad in ("", "nan", "inf", "1_0", "abc"):
        with pytest.raises(ValueError):
            gui._parse_number(bad, "x")


def test_colors_only_from_design_tokens():
    doc = (ROOT / "docs" / "gui-design.md").read_text(encoding="utf-8")
    allowed = {h.upper() for h in HEX.findall(doc)}
    theme_src = (ROOT / "ballbeam" / "gui_theme.py").read_text(encoding="utf-8")
    used = {h.upper() for h in HEX.findall(theme_src)}
    assert used and used <= allowed
    for scheme in (gui_theme.LIGHT, gui_theme.DARK):
        assert {v.upper() for v in gui_theme.tokens(scheme).values()} <= allowed
    for path in sorted((ROOT / "ballbeam").glob("gui*.py")) + [ROOT / "app.py"]:
        if path.name != "gui_theme.py":
            assert HEX.findall(path.read_text(encoding="utf-8")) == [], path.name


def _luminance(hex_color):
    def lin(c):
        c /= 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(int(hex_color[i:i + 2], 16)) for i in (1, 3, 5))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    hi, lo = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_token_contrast_at_least_4_5(scheme):
    t = gui_theme.tokens(scheme)
    for fg, bg in (("fg", "card"), ("fg", "bg"), ("mfg", "card"), ("mfg", "bg"), ("on_fill", "accent_fill"), ("on_fill", "bad_fill"), ("bad_text", "card"),
                   ("ok_text", "card"), ("warn_text", "card"), ("warn_text", "bg"),
                   ("fg", "selected")):
        assert contrast(t[fg], t[bg]) >= 4.5, (scheme, fg, bg)


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_window_builds_in_both_schemes(rig, scheme):
    win = rig.win
    gui_theme.apply_theme(win, scheme)
    assert gui_theme.active_scheme() == scheme
    assert win.btn_stop.minimumSizeHint().height() >= 44 or win.btn_stop.sizeHint().height() >= 44
    assert win.btn_stop.isVisibleTo(win) and win.btn_stop.text() == "Durdur"
    assert gui_theme.tokens(scheme)["accent"] in win.styleSheet()      # odak halkası vurgu rengi
    for page in ("servo", "wizard", "control"):
        win.show_page(page)
        assert win.current_page() == page
        for b in win.findChildren(QPushButton):
            assert b.text().strip(), b.objectName()
    assert win._plot_pos.getViewBox().state["background"] == gui_theme.tokens(scheme)["card"]
    gui_theme.apply_theme(win, "light")


def test_state_badges_have_text_for_every_state(rig):
    assert set(gui_theme.STATE_LABELS) == set(gui_theme.STATE_COLORS) >= {"SETUP", "FAULT_END"}
    assert gui_theme.STATE_COLORS["SETUP"]["light"] != gui_theme.STATE_COLORS["OPEN"]["light"]
    push(rig, 0, 0.0, state="FAULT_NOBALL")
    rig.win.update_from_device()
    assert rig.win._state_badge.text() == "Bilye algılanmıyor"


def test_add_page_registers_sidebar_item(rig):
    from PySide6.QtWidgets import QWidget
    rig.win.add_page("x", "Deneme", QWidget())
    rig.win.show_page("x")
    assert rig.win.current_page() == "x" and rig.win._nav["x"].text() == "Deneme"


def test_fmt_hides_negative_zero_and_nan():
    assert gui._fmt(-1e-14, "{:+.2f}") == "+0.00"
    assert gui._fmt(1.234, "{:.1f}") == "1.2"
    assert gui._fmt(math.nan, "{:.1f}") == "—" and gui._fmt(None, "{:.1f}") == "—"


@pytest.mark.parametrize("window_index", [1, 2], ids=["pencere30", "pencere60"])
def test_real_metrics_frozen_after_horizon(rig, window_index):
    """R18: ufuk dolunca bir kez son hesap; sonra (tampon 60 s'de dönse de) değerler değişmez."""
    rig.win.set_tol(0.0)   # metrikler bantsız basamak yanıtını ölçer (tolerans bandı 2026-12-02)
    rig.win._window_box.setCurrentIndex(window_index)
    horizon = rig.win._window_s()
    rig.win.start_signal("step", 50, 0, 0)
    snaps = {}
    for sec in range(1, 131):
        rig.fake.run_for(1.0)
        rig.win.update_from_device()
        if sec in (horizon + 5, 80, 100, 130):
            snaps[sec] = dict(rig.win.last_metrics["real"])
    assert len(rig.win.plot_data()["t"]) == 6000 and rig.win.plot_data()["t"][0] > 0   # tampon döndü
    first = snaps[horizon + 5]
    assert math.isfinite(first["overshoot_pct"]) and math.isfinite(first["settling_time_s"])
    assert math.isfinite(first["rise_time_s"])
    for sec in (80, 100, 130):
        assert snaps[sec] == first, sec


def test_gains_reset_to_defaults_on_device_restart(rig):
    calls = []
    real_predict = rig.win._overlay.predict
    rig.win._overlay.predict = lambda sig, gains, x0, t_end: calls.append(gains) or real_predict(sig, gains, x0, t_end)
    rig.win.set_gains(2.0, 0.1, 0.8)
    run(rig, 0.5)
    rig.win.start_signal("step", 50, 0, 0)
    assert calls[-1] == (2.0, 0.1, 0.8)
    rig.fake = FakeESP32(rig.peer)                  # cihaz yeniden başladı
    run(rig, 0.3)
    assert [float(e.text()) for e in rig.win._gain_edits] == list(gui.WIRE_GAINS)   # CFG src 0 -> uygulamanın tel kazançları
    assert "kazançlar varsayılana döndü" in rig.win.status_text()
    rig.win.start_signal("step", 50, 0, 0)
    assert calls[-1] == gui.WIRE_GAINS


def test_gains_reset_to_defaults_on_reconnect(qtbot):
    from ballbeam.controller import DEFAULT_GAINS

    def reconnect():
        pc, dev = LoopbackLink.pair()
        FakeESP32(dev)
        return DeviceClient(pc)

    r = make_rig(qtbot, reconnect)
    calls = []
    real_predict = r.win._overlay.predict
    r.win._overlay.predict = lambda sig, gains, x0, t_end: calls.append(gains) or real_predict(sig, gains, x0, t_end)
    r.win.set_gains(2.0, 0.1, 0.8)
    r.pc.close()
    r.win.update_from_device()
    r.win.btn_reconnect.click()
    assert [float(e.text()) for e in r.win._gain_edits] == list(DEFAULT_GAINS)
    assert "kazançlar varsayılana döndü" in r.win.status_text()
    r.win.start_signal("step", 50, 0, 0)
    assert calls[-1] == DEFAULT_GAINS


def test_fake_nocal_flag_starts_without_calibration():
    assert app.parse_args(["--fake-nocal"]).fake_nocal
    with pytest.raises(SystemExit):
        app.parse_args(["--fake", "--fake-nocal"])
    pc, stop, th = app.start_fake({})
    try:
        pc.write("CFG\n")
        deadline = time.time() + 2.0
        lines = []
        while time.time() < deadline and not any(l.startswith("K,cfg") for l in lines):
            lines += pc.read_lines()
            time.sleep(0.02)
        assert any(l.startswith("K,cfg") and l.split(",")[4] == "0" for l in lines)
    finally:
        stop.set()
        th.join(timeout=2.0)
