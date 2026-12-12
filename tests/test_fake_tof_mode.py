"""Sahte ESP32 protokol v2.1 (docs/protocol.md "(v2.1)"): SRC komutu, K,cfg src alani,
CAL'de tel_k=tel_b=0 izni ve ToF modu (ADS1115 yokken ana sensor ToF)."""

import numpy as np
import pytest

from ballbeam.controller import TOF_GAINS

from ballbeam.fake_esp32 import FakeESP32
from ballbeam.link import LoopbackLink
from ballbeam.protocol import Ack, Config, Err, Status, Telemetry, parse_line

TOF_CAL = "CAL,0,0,1.0,-278.0"


def make(**kw):
    dev, pc = LoopbackLink.pair()
    return FakeESP32(dev, **kw), pc


def send(pc, *cmds):
    pc.write("".join(c + "\n" for c in cmds))


def of(pc, kind):
    log = pc.__dict__.setdefault("_log", [])
    for line in pc.read_lines():
        msg = parse_line(line)
        assert msg is not None, f"ayrıştırılamayan satır: {line!r}"
        log.append(msg)
    return [m for m in log if isinstance(m, kind)]


def cfg_of(fake, pc):
    send(pc, "CFG")
    fake.tick()
    return of(pc, Config)[-1]


def tof_fake(**kw):
    """ADS1115 yok, yalniz ToF kalibreli, SRC,1 kayitli (ToF bolgesi modu); bilye varsayilan ToF bolgesinde (x = -210)."""
    nvs = {"trim_us": 0.0, "direction": 1, "cal": (0.0, 0.0, 1.0, -278.0), "src": 1}
    kw.setdefault("x0_mm", -210.0)
    return make(nvs=nvs, ads_present=False, **kw)


# --- SRC komutu, K,cfg src, CAL ---

def test_default_src_is_wire_and_cfg_reports_it():
    fake, pc = make()
    assert cfg_of(fake, pc).src == 0


def test_src_switches_and_unsaved_until_save_then_reboot_restores():
    fake, pc = make()
    send(pc, "SRC,1")
    fake.tick()
    assert of(pc, Ack)[-1] == Ack("SRC")
    cfg = cfg_of(fake, pc)
    assert cfg.src == 1 and not cfg.saved
    send(pc, "SAVE")
    fake.tick()
    assert fake.nvs["src"] == 1 and cfg_of(fake, pc).saved
    fake.reboot()
    assert cfg_of(fake, pc).src == 1


def test_reboot_drops_unsaved_src():
    fake, pc = make()
    send(pc, "SRC,1")
    fake.tick()
    fake.reboot()
    assert cfg_of(fake, pc).src == 0


@pytest.mark.parametrize("line,reason", [
    ("SRC,3", "range"), ("SRC,-1", "range"), ("SRC,0.5", "range"),
    ("SRC", "bad_args"), ("SRC,a", "bad_args"), ("SRC,1,0", "bad_args"), ("SRC,nan", "bad_args"),
])
def test_src_rejected_changes_nothing(line, reason):
    fake, pc = make()
    before = cfg_of(fake, pc)
    send(pc, line)
    fake.tick()
    assert of(pc, Err) == [Err(reason)]
    assert cfg_of(fake, pc) == before


def test_src_busy_while_running_allowed_in_setup():
    fake, pc = make()
    send(pc, "RUN")
    fake.tick()
    send(pc, "SRC,1")
    fake.tick()
    assert of(pc, Err) == [Err("busy")] and cfg_of(fake, pc).src == 0
    send(pc, "SRV,0", "SRC,1")
    fake.run_for(0.02)
    assert cfg_of(fake, pc).src == 1


def test_src_accepts_float_one_like_other_flags():
    fake, pc = make()
    send(pc, "SRC,1.0")
    fake.tick()
    assert of(pc, Ack)[-1] == Ack("SRC")


@pytest.mark.parametrize("line", [TOF_CAL, "CAL,0,0,-1.0,278.0"])
def test_cal_accepts_wire_off_tof_only(line):
    fake, pc = make(nvs={})
    send(pc, line)
    fake.tick()
    assert of(pc, Ack) == [Ack("CAL")]
    cfg = cfg_of(fake, pc)
    assert (cfg.tel_k, cfg.tel_b) == (0.0, 0.0) and cfg.tof_k != 0.0
    assert not cfg.cal_ok            # kaynak tel: tel kalibrasyonu yok


@pytest.mark.parametrize("line", [
    "CAL,0,0,0,0", "CAL,0,5,1,0", "CAL,0.0005,0,1,0", "CAL,0,0,0.4,0", "CAL,0,0,0,5",
])
def test_cal_range_with_wire_off(line):
    fake, pc = make(nvs={})
    send(pc, line)
    fake.tick()
    assert of(pc, Err) == [Err("range")]


# --- cal_ok kaynaga gore, RUN kapisi ---

def test_run_gate_follows_source_calibration():
    fake, pc = make(nvs={})
    send(pc, TOF_CAL, "RUN")           # tel yok, kaynak tel -> no_cal
    fake.tick()
    assert of(pc, Err) == [Err("no_cal")]
    send(pc, "SRC,1", "RUN")
    fake.tick()
    assert of(pc, Ack)[-1] == Ack("RUN") and len(of(pc, Err)) == 1


def test_run_no_cal_in_tof_mode_when_only_wire_calibrated():
    fake, pc = make(nvs={"trim_us": 0.0, "direction": 1, "cal": (0.0356, -1000.0, 0.0, 0.0), "src": 1})
    send(pc, "RUN")
    fake.tick()
    assert of(pc, Err) == [Err("no_cal")]


def test_status_cal_ok_follows_source():
    fake, pc = make(nvs={"cal": (0.0356, -1000.0, 0.0, 0.0)})
    fake.run_for(0.05)
    assert of(pc, Status)[-1].cal_ok is True
    send(pc, "SRC,1")
    fake.run_for(0.15)
    assert of(pc, Status)[-1].cal_ok is False


# --- ToF bolgesi modu davranisi (SRC,1): gozlemleyici, gecerlilik penceresi, hedef kirpmasi ---

def test_tof_zone_mode_runs_without_ads_and_holds_ball():
    fake, pc = tof_fake(x0_mm=-210.0, seed=1)
    send(pc, f"GAIN,{TOF_GAINS[0]!r},{TOF_GAINS[1]!r},{TOF_GAINS[2]!r}", "REF,-210", "RUN")
    fake.run_for(3.0)
    tele = of(pc, Telemetry)
    assert {m.state for m in tele} == {"RUN"}
    assert all(abs(m.pos_mm + 210.0) < 12.0 for m in tele)
    st = of(pc, Status)[-1]
    assert (st.ads_ok, st.tof_ok, st.cal_ok, st.mismatch, st.drops) == (False, True, True, False, 0)


def test_tof_zone_mode_pos_is_observer_estimate_and_status_reports_raw_tof():
    fake, pc = tof_fake(x0_mm=-200.0, seed=2, tof_noise_mm=0.0)
    fake.run_for(1.0)
    tele = of(pc, Telemetry)
    assert abs(tele[-1].pos_mm + 200.0) < 0.6                  # sabit bilye: x^ ToF'a oturur
    assert {s.tof_mm for s in of(pc, Status)} == {78}          # ham ToF = x + 278 (tof_k 1, tof_b -278)
    assert len(tele) == 100


def test_tof_zone_ref_is_clipped_to_zone_and_other_sources_are_not():
    fake, pc = tof_fake(x0_mm=-210.0)
    send(pc, "REF,0")
    fake.run_for(0.03)
    assert of(pc, Telemetry)[-1].ref_mm == -188.0              # (tof_k*100 + tof_b) - 10 = -178 - 10
    send(pc, "REF,-230")
    fake.run_for(0.03)
    assert of(pc, Telemetry)[-1].ref_mm == -230.0
    send(pc, "SIG,step,100.0,0.0,0.0")                         # sinyal de kirpilir
    fake.run_for(0.2)
    assert max(m.ref_mm for m in of(pc, Telemetry)[-10:]) <= -188.0
    wire, pcw = make()
    send(pcw, "REF,0")
    wire.run_for(0.03)
    assert of(pcw, Telemetry)[-1].ref_mm == 0.0                # SRC,0: kirpma yok


def test_tof_zone_ball_outside_window_is_no_ball_after_30_invalid_ticks():
    fake, pc = tof_fake(x0_mm=0.0)                             # ortada: ToF ~114 mm tunel zeminini okur
    send(pc, "RUN")
    fake.run_for(0.5)
    st = {m.t_ms // 10: m.state for m in of(pc, Telemetry)}
    assert st[29] == "RUN" and st[30] == "FAULT_NOBALL"        # olcumsuz tick n = 31 (tick 0'dan itibaren) arizadir
    assert of(pc, Status)[-1].tof_mm is not None               # ham okuma raporlanir (taze), ama gecersiz sayilir


def test_tof_mode_ignores_wire_loss_and_mismatch():
    fake, pc = make(noise_mm=0.0, x0_mm=-210.0, nvs={"cal": (1 / 28.03, -1413.2, 1.0, -228.0), "src": 1})
    send(pc, "REF,-210", "RUN")
    fake.run_for(0.05)
    fake.drop_contact(40)             # tel kopar: ToF modunda onemsiz
    fake.run_for(0.5)
    tele = of(pc, Telemetry)
    assert {m.state for m in tele} == {"RUN"}
    assert not any(s.mismatch for s in of(pc, Status))   # tel/ToF 50 mm ayrik olsa da kapali


def test_tof_mode_raw_line_reports_ads_count_zero_without_ads():
    from ballbeam.protocol import RawSample
    fake, pc = tof_fake()
    send(pc, "RAW,1")
    fake.run_for(0.05)
    assert all(r.adc == 0 for r in of(pc, RawSample))


def test_tof_invalid_predicts_30_ticks_then_noball_at_31st():
    fake, pc = tof_fake(seed=3)
    send(pc, "RUN")
    fake.run_for(0.3)                  # tick 0..29; son ToF guncellemesi tick 27
    fake.drop_tof(1000)
    fake.run_for(0.6)
    st = {m.t_ms // 10: m.state for m in of(pc, Telemetry)}
    # taze: tick 27 + 15 = 42; gecersiz n=1 -> tick 43; n=30 -> 72 (gozlemleyici tahmini); n=31 -> 73
    assert st[42] == "RUN" and st[72] == "RUN"
    assert st[73] == "FAULT_NOBALL" and st[89] == "FAULT_NOBALL"


def test_tof_mode_recovers_after_fault_when_readings_return():
    fake, pc = tof_fake(seed=3)
    send(pc, "RUN")
    fake.run_for(0.3)
    fake.drop_tof(60)                  # tick 30..89 guncelleme yok
    fake.run_for(1.5)
    assert of(pc, Telemetry)[-1].state == "RUN"


def test_removed_ball_in_tof_mode_is_no_ball_not_end():
    fake, pc = tof_fake(seed=4)
    send(pc, "RUN")
    fake.run_for(0.2)
    fake.remove_ball()                 # ToF karsi tamponu (~540 mm): pencere disi, gecersiz
    fake.run_for(0.6)
    assert of(pc, Telemetry)[-1].state == "FAULT_NOBALL"


def test_tof_zone_wall_reading_beyond_window_is_constant_114():
    fake, pc = tof_fake(x0_mm=-100.0, tof_noise_mm=0.0)
    fake.run_for(0.2)
    assert {s.tof_mm for s in of(pc, Status)} == {114}
    legacy, pcl = make(x0_mm=-100.0, tof_wall_mm=None, tof_noise_mm=0.0)
    legacy.run_for(0.2)
    assert {s.tof_mm for s in of(pcl, Status)} == {178}


def test_wire_mode_unchanged_by_tof_calibration_only():
    """tel kalibrasyonu yoksa tel modunda pos 0 ve kopru yok."""
    fake, pc = make(nvs={"cal": (0.0, 0.0, 1.0, -278.0)}, noise_mm=0.0, x0_mm=40.0)
    send(pc, "ANG,0")
    fake.run_for(0.1)
    assert of(pc, Telemetry)[-1].pos_mm == 0.0


def test_stale_tof_reports_minus_one_in_status():
    fake, pc = make()
    fake.run_for(0.1)
    fake.drop_tof(1000)
    fake.run_for(0.4)
    assert of(pc, Status)[-1].tof_mm is None


def test_tof_noise_param_zero_gives_exact_readings():
    fake, pc = tof_fake(x0_mm=-210.0, tof_noise_mm=0.0)
    fake.run_for(0.1)
    assert {s.tof_mm for s in of(pc, Status)} == {68}


# --- fuzyon (SRC,2) ve LOG/F satiri (v2.2) ---

def fusion_fake(**kw):
    """ADS var, tel + ToF kalibreli, SRC,2 kayitli."""
    from ballbeam.fake_esp32 import default_cal
    nvs = {"trim_us": 0.0, "direction": 1, "cal": default_cal(), "src": 2}
    return make(nvs=nvs, **kw)


@pytest.mark.parametrize("line,reason", [("LOG", "bad_args"), ("LOG,x", "bad_args"), ("LOG,2", "range"),
                                         ("LOG,1,0", "bad_args"), ("SRC,3", "range")])
def test_log_and_src_argument_errors(line, reason):
    fake, pc = make()
    send(pc, line)
    fake.tick()
    assert of(pc, Err) == [Err(reason)]


def test_log_accepted_in_any_mode_and_f_lines_only_when_enabled():
    from ballbeam.protocol import FusionSample
    fake, pc = tof_fake(x0_mm=-210.0, seed=5)
    send(pc, "REF,-210", "RUN")
    fake.run_for(0.3)
    assert of(pc, FusionSample) == []
    send(pc, "LOG,1")
    fake.run_for(0.3)
    fs = of(pc, FusionSample)
    assert len(fs) == 10                                       # ~30 Hz, 0,3 s
    assert all(f.used == 1 and f.adc == 0 and f.tof_mm is not None for f in fs)
    assert all(abs(f.x_hat + 210.0) < 10.0 for f in fs)
    send(pc, "LOG,0")
    fake.run_for(0.1)
    assert len(of(pc, FusionSample)) == 10


def test_fusion_uses_wire_and_tof_in_window_and_wire_only_outside():
    from ballbeam.protocol import FusionSample
    fake, pc = fusion_fake(x0_mm=-210.0, seed=6)
    send(pc, "LOG,1", "REF,-210", "RUN")
    fake.run_for(0.6)
    fs = of(pc, FusionSample)
    assert fs and all(f.used == 3 and f.adc > 0 for f in fs[3:])        # tel + ToF penceresi icinde
    fake.place_ball(0.0)                                                # ToF'un gormedigi bolge
    fake.run_for(0.6)
    out = [f for f in of(pc, FusionSample)][-5:]
    assert all(f.used == 2 and 105 < f.tof_mm < 125 for f in out)    # ToF ham ~114 (duvar): pencere disi, kullanilmaz
    assert of(pc, Telemetry)[-1].state in ("RUN",)                      # tel tuttugu surece ariza yok


def test_fusion_bridges_wire_dropout_with_prediction_for_100_ticks():
    fake, pc = fusion_fake(x0_mm=0.0, seed=7, tof_present=True)
    send(pc, "REF,0", "RUN")
    fake.run_for(0.5)
    fake.drop_contact(100)                                              # ToF ortada gormuyor: yalniz tahmin
    fake.run_for(1.2)
    st = {m.t_ms // 10: m.state for m in of(pc, Telemetry)}
    assert all(st[k] == "RUN" for k in range(50, 150))
    fake2, pc2 = fusion_fake(x0_mm=0.0, seed=7)
    send(pc2, "REF,0", "RUN")
    fake2.run_for(0.5)
    fake2.drop_contact(101)
    fake2.run_for(1.2)
    st2 = {m.t_ms // 10: m.state for m in of(pc2, Telemetry)}
    assert st2[149] == "RUN" and st2[150] == "FAULT_NOBALL"


def test_fusion_cfg_reports_src_2_and_cal_ok_follows_tof_calibration():
    fake, pc = fusion_fake()
    cfg = cfg_of(fake, pc)
    assert cfg.src == 2 and cfg.cal_ok


def test_tof_zone_bumper_side_does_not_trip_fault_end():
    """Tezgâh 2026-12-01: ToF bölgesi (-248..-221) |pos|>240 eşiğiyle çakışıyordu; tamponda bilye
    FAULT_END'de kilitli kalıyordu. ToF yanında uç arızası yok, kontrol tampondan çıkarabilir."""
    fake, pc = tof_fake(x0_mm=-247.0, noise_mm=0.0)
    send(pc, "GAIN,%r,%r,%r" % TOF_GAINS, "REF,-232", "RUN")
    fake.run_for(1.0)
    states = {m.state for m in of(pc, Telemetry)}
    assert "FAULT_END" not in states
    assert "RUN" in states
