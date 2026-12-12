from ballbeam.app_core import BandTracker
from tests.test_gui import make_rig


def feed(b, t0, n, ref, pos, state="RUN", dt=0.1):
    for i in range(n):
        b.add(t0 + i * dt, ref, pos, state)


def test_percent_counts_only_run_ticks_inside_band():
    b = BandTracker()
    feed(b, 0.0, 6, 0.0, 10.0)      # içinde (|10| <= 15)
    feed(b, 0.6, 4, 0.0, 20.0)      # dışında
    feed(b, 1.0, 5, 0.0, 0.0, state="IDLE")
    b.add(1.5, 0.0, 0.0, "RUN")
    assert b.percent(15.0) == 100.0 * 7 / 11


def test_neutral_when_not_running_or_empty():
    b = BandTracker()
    assert b.percent(15.0) is None
    feed(b, 0.0, 5, 0.0, 0.0)
    assert b.percent(15.0) == 100.0
    b.add(0.6, 0.0, 0.0, "IDLE")
    assert b.percent(15.0) is None


def test_window_slides_and_ref_change_uses_per_tick_ref():
    b = BandTracker(window_s=10.0)
    feed(b, 0.0, 40, 0.0, 100.0, dt=0.1)        # hep dışarıda, t<4
    feed(b, 5.0, 100, 0.0, 0.0, dt=0.1)         # t=5..14.9 içeride; ilk 5 sn düştü
    assert b.percent(15.0) == 100.0
    b.add(15.0, 100.0, 0.0, "RUN")              # ref değişti: pos artık 100 uzakta
    assert b.percent(15.0) < 100.0
    assert b.percent(150.0) == 100.0            # tol sorgu anında uygulanır


def test_time_going_backwards_resets():
    b = BandTracker()
    feed(b, 10.0, 5, 0.0, 100.0)
    b.add(0.0, 0.0, 0.0, "RUN")
    assert b.percent(15.0) == 100.0


def test_gui_tol_validation_and_silent_unknown(qtbot):
    r = make_rig(qtbot)
    win = r.win
    win.set_tol(250.0)
    assert win._tol_mm == 0.0 and not win._errors["tol"].isHidden()
    win.set_tol(30.0)
    assert win._tol_mm == 30.0 and win._errors["tol"].isHidden()
    win._quiet_pending = 1
    win._client.last_error = "unknown"
    win.update_from_device()
    assert win._last_error is None and "Cihaz hatası" not in win._message
    win.btn_run.click()
    assert win._readouts["band"].value.text() in ("—", "%0", "%100") or win._readouts["band"].value.text().startswith("%")


def test_servo_limit_fields_defaults_and_validation(qtbot):
    win = make_rig(qtbot).win
    assert win._slew_edit.text() == "45" and win._ulim_edit.text() == "13"
    assert (win._slew_deg_s, win._ulim_deg) == (45.0, 13.0)
    win.set_slew(9.0)
    assert win._slew_deg_s == 45.0 and not win._errors["slew"].isHidden()
    win.set_slew(300.1)
    assert win._slew_deg_s == 45.0
    win.set_slew(300.0)
    assert win._slew_deg_s == 300.0 and win._errors["slew"].isHidden() and win._slew_edit.text() == "300"
    win.set_ulim(0.5)
    assert win._ulim_deg == 13.0 and not win._errors["ulim"].isHidden()
    win.set_ulim(30.1)
    assert win._ulim_deg == 13.0
    win.set_ulim(1.0)
    assert win._ulim_deg == 1.0 and win._errors["ulim"].isHidden()
    win.set_slew("abc")
    assert win._slew_deg_s == 300.0


def test_servo_limit_fields_send_on_entry_and_ignore_bad_text(qtbot):
    r = make_rig(qtbot)
    r.peer.read_lines()
    r.win._slew_edit.setText("60")
    r.win._on_slew_entered()
    r.win._ulim_edit.setText("12.5")
    r.win._on_ulim_entered()
    assert r.peer.read_lines() == ["SLEW,60.0", "ULIM,12.5"]
    r.win._slew_edit.setText("x")
    r.win._on_slew_entered()
    assert r.peer.read_lines() == [] and not r.win._errors["slew"].isHidden()


def test_servo_limits_sent_on_connect_run_and_device_restart(qtbot):
    r = make_rig(qtbot)
    r.win.set_slew(80.0)
    r.win.set_ulim(7.0)
    r.peer.read_lines()
    r.win.btn_run.click()
    assert r.peer.read_lines() == ["TOL,0.0", "SLEW,80.0", "ULIM,7.0", "RUN"]


def test_unknown_error_swallowed_for_old_firmware_slew_ulim(qtbot):
    win = make_rig(qtbot).win
    win._quiet_pending = 2
    for _ in range(2):
        win._client.last_error = "unknown"
        win.update_from_device()
        assert win._last_error is None
    assert win._quiet_pending == 0
    win._client.last_error = "unknown"
    win.update_from_device()
    assert win._last_error == "unknown"


def test_wire_gains_constant_matches_bench_sweep():
    from ballbeam.gui import WIRE_GAINS
    assert WIRE_GAINS == (0.5, 0.0, 0.2)


def test_app_default_tolerance_is_zero_band():
    """Tezgâh 2026-12-03: 15 mm bant merkezde PID'yi uyutuyor; uygulama bağlanınca TOL,0 gönderir (firmware açılışı 15 kalır)."""
    from ballbeam.app_core import TOL_DEFAULT_MM
    assert TOL_DEFAULT_MM == 0.0
