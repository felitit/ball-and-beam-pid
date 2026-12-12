"""Rig: GUI'siz cihaz sürücüsü (gerçek seri port ya da FakeESP32), tools/ komut satırı araçlarının tabanı."""
import pytest

from ballbeam.protocol import Telemetry
from ballbeam.fake_esp32 import TS
from ballbeam.rig import DeviceFault, Rig, open_rig, regularize_time


def test_fake_rig_returns_telemetry_for_requested_duration():
    rig = open_rig(fake=True)
    tel = rig.advance(0.5)
    assert len(tel) == 50 and all(isinstance(m, Telemetry) for m in tel)
    assert tel[-1].t_ms - tel[0].t_ms == 490
    rig.close()


def test_cfg_returns_device_configuration():
    rig = open_rig(fake=True)
    cfg = rig.cfg()
    assert cfg is not None and cfg.cal_ok is True
    rig.close()
    nocal = open_rig(fake=True, nvs={})
    assert nocal.cfg().cal_ok is False


def test_commands_reach_the_device():
    rig = open_rig(fake=True)
    rig.send("ANG", 3.0)
    tel = rig.advance(0.2)
    assert tel[-1].state == "OPEN" and tel[-1].u_deg == 3.0


def test_open_rig_needs_exactly_one_target():
    with pytest.raises(ValueError):
        open_rig()
    with pytest.raises(ValueError):
        open_rig(port="COM8", fake=True)


def test_regularize_time_snaps_millisecond_jitter_to_uniform_grid():
    t_ms = [1000, 1010, 1021, 1030, 1040, 1049, 1060]
    t = regularize_time(t_ms)
    assert t is not None
    assert t[0] == pytest.approx(1.0)
    assert list(t[1:] - t[:-1]) == pytest.approx([0.01] * 6)


def test_regularize_time_rejects_dropped_samples_and_bad_periods():
    assert regularize_time([0, 10, 20, 50, 60, 70]) is None        # 2 örnek kayıp
    assert regularize_time([0, 100, 200, 300]) is None              # 10 Hz değil
    assert regularize_time([0]) is None


def test_balance_accepts_custom_tolerance_hold_and_timeout():
    rig = open_rig(fake=True)
    rig.balance(0.0, tol_mm=8.0, hold_s=0.5, timeout_s=10.0)
    assert rig.advance(0.1)[-1].state == "RUN"
    rig2 = open_rig(fake=True)
    with pytest.raises(DeviceFault, match="3 s"):
        rig2.balance(100.0, tol_mm=0.001, hold_s=100.0, timeout_s=3.0)


def test_configure_sends_src_first_then_gains_slew_ulim_tol():
    rig = open_rig(fake=True)
    rig.send("RUN")
    rig.advance(0.1)
    rig.configure(gains=(0.15, 0.0, 0.14), slew=45.0, ulim=13.0, tol=0.0, src=2)
    f = rig.fake
    assert f._src == 2                        # RUN iken bile: önce STOP
    assert (f._pid.kp, f._pid.ki, f._pid.kd) == (0.15, 0.0, 0.14)
    assert f._max_step_deg == pytest.approx(45.0 * TS)
    assert f._pid.u_limit == 13.0 and f._pid.band_mm == 0.0
    assert rig.advance(0.1)[-1].state == "IDLE"


def test_configure_only_sends_given_values():
    rig = open_rig(fake=True)
    sent = []
    orig = rig.send
    rig.send = lambda name, *a: (sent.append(name), orig(name, *a))[1]
    rig.configure(slew=60.0)
    assert sent == ["SLEW"]
    sent.clear()
    rig.configure()
    assert sent == []


def test_configure_raises_on_device_rejection():
    rig = open_rig(fake=True)
    with pytest.raises(DeviceFault, match="SLEW"):
        rig.configure(slew=5.0)      # 10..300 dışı -> E,range


def test_send_checked_raises_with_command_text_and_reason():
    rig = open_rig(fake=True)
    with pytest.raises(DeviceFault, match=r"ANG,25.*reddetti.*range"):
        rig.send_checked("ANG", 25.0)
    rig.send_checked("ANG", 5.0)          # kabul edilen: hata yok


def test_fusion_samples_collected_only_when_enabled():
    rig = open_rig(fake=True)
    rig.send("SRC", 2)
    rig.send("LOG", 1)
    rig.advance(0.5)
    assert rig.fusion == []               # toplama kapalı: F örnekleri atılır
    rig.collect_fusion = True
    rig.advance(0.5)
    assert len(rig.fusion) > 5 and rig.fusion[0].t_ms > 0
    assert all(isinstance(m, Telemetry) for m in rig.advance(0.1))   # advance dönüş tipi aynı


def test_balance_waits_out_end_fault_the_device_recovers_from():
    rig = open_rig(fake=True, noise_mm=0.0)
    rig.fake.place_ball(246.0)           # FAULT_END eşiğinin ötesi; cihaz merkeze kurtarır
    rig.balance(0.0)


def test_shutdown_sends_log_0_even_if_stop_raises():
    rig = open_rig(fake=True, noise_mm=0.0)
    sent, said = [], []

    def send(name, *args):
        sent.append(name)
        if name == "STOP":
            raise OSError("port koptu")

    rig.send = send
    rig.shutdown(fusion_log=True, log=said.append)
    assert sent == ["STOP", "LOG"]
    assert any("STOP" in m and "port koptu" in m for m in said)
    assert rig.collect_fusion is False
