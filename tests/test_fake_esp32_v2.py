"""Sahte ESP32 protokol v2 paritesi (docs/protocol.md "(v2)" maddeleri):
SETUP/SRV/TRIM/SDIR/CAL/SAVE/CFG, NVS, ADS benzeri ham sayim, ToF, K,stat, temas koprusu."""

import pytest

from ballbeam.fake_esp32 import BRIDGE_TEL_TICKS, COUNTS_PER_MM, WIRE_RANGE_MARGIN_MM, FakeESP32, default_cal
from ballbeam.link import LoopbackLink
from ballbeam.protocol import Ack, Config, Err, RawSample, Status, Telemetry, parse_line

US_PER_DEG = 2000.0 / 180.0


def make(**kw):
    dev, pc = LoopbackLink.pair()
    return FakeESP32(dev, **kw), pc


def send(pc, *cmds):
    pc.write("".join(c + "\n" for c in cmds))


def parsed(pc):
    out = []
    for line in pc.read_lines():
        msg = parse_line(line)
        assert msg is not None, f"ayrıştırılamayan satır: {line!r}"
        out.append(msg)
    return out


def of(pc, kind):
    """Bu bağlantıdan şimdiye dek okunan `kind` mesajlarının tamamı (birikimli)."""
    log = pc.__dict__.setdefault("_log", [])
    log.extend(parsed(pc))
    return [m for m in log if isinstance(m, kind)]


def cfg_of(fake, pc):
    send(pc, "CFG")
    fake.tick()
    return of(pc, Config)[-1]


def states(fake, pc, n):
    out = []
    for _ in range(n):
        fake.tick()
        out.append(of(pc, Telemetry)[-1].state)
    return out


def last_status(fake, pc, seconds=0.2):
    fake.run_for(seconds)
    return of(pc, Status)[-1]


# --- NVS, CFG, kalibrasyon ---

def test_default_boot_has_model_calibration_saved():
    fake, pc = make()
    send(pc, "CFG")
    fake.tick()
    msgs = [m for m in parsed(pc) if isinstance(m, (Config, Ack, Err))]
    assert [type(m) for m in msgs] == [Config, Ack]  # önce K,cfg sonra A,CFG
    assert msgs[1] == Ack("CFG")
    cfg = msgs[0]
    assert cfg.cal_ok and cfg.saved and cfg.direction == 1 and cfg.trim_us == 0.0
    assert cfg.tel_k == pytest.approx(1.0 / COUNTS_PER_MM)
    assert (cfg.tof_k, cfg.tof_b) == (1.0, -278.0)


def test_empty_nvs_boots_without_calibration_and_rejects_run():
    fake, pc = make(nvs={})
    cfg = cfg_of(fake, pc)
    assert not cfg.cal_ok and cfg.saved
    send(pc, "RUN")
    fake.tick()
    assert of(pc, Err) == [Err("no_cal")]
    assert of(pc, Telemetry)[-1].state == "IDLE"  # durum değişmez
    send(pc, "ANG,5")
    fake.tick()
    assert of(pc, Telemetry)[-1].state == "OPEN"  # kalibrasyonsuz OPEN çalışır


@pytest.mark.parametrize("line,reason", [
    ("CAL,0,0,0,0", "range"), ("CAL,0,5,1,0", "range"), ("CAL,0.0005,0,1,0", "range"), ("CAL,2,0,1,0", "range"),
    ("CAL,0.0356,0,0,5", "range"), ("CAL,0.0356,0,0.4,0", "range"),
    ("CAL,0.0356,0,2.5,0", "range"),
    ("CAL,0.0356,0,1", "bad_args"), ("CAL,a,0,1,0", "bad_args"), ("CAL,nan,0,1,0", "bad_args"),
])
def test_cal_rejected_changes_nothing(line, reason):
    fake, pc = make()
    before = cfg_of(fake, pc)
    send(pc, line)
    fake.tick()
    assert of(pc, Err) == [Err(reason)]
    assert cfg_of(fake, pc) == before


def test_cal_accepts_negative_slope_and_no_tof_and_marks_unsaved():
    fake, pc = make(nvs={})
    send(pc, "CAL,-0.0356,900,0,0")
    fake.tick()
    assert of(pc, Ack) == [Ack("CAL")]
    cfg = cfg_of(fake, pc)
    assert cfg.cal_ok and not cfg.saved
    assert (cfg.tel_k, cfg.tel_b, cfg.tof_k, cfg.tof_b) == (-0.0356, 900.0, 0.0, 0.0)
    send(pc, "RUN")
    fake.tick()
    assert of(pc, Ack)[-1] == Ack("RUN") and of(pc, Err) == []  # artık no_cal yok


def test_save_persists_and_reboot_restores_from_nvs():
    nvs = {}
    fake, pc = make(nvs=nvs)
    send(pc, "TRIM,40", "SDIR,-1", "CAL,0.0356,-1413.2,1.0,-278.0", "SAVE")
    fake.tick()
    assert of(pc, Ack) == [Ack("TRIM"), Ack("SDIR"), Ack("CAL"), Ack("SAVE")]
    saved = cfg_of(fake, pc)
    assert saved.saved and saved.trim_us == 40.0 and saved.direction == -1
    fake.run_for(0.5)
    pc.read_lines()
    fake.reboot()
    assert cfg_of(fake, pc) == saved
    # aynı NVS nesnesiyle yeni cihaz da aynı ayarları görür
    dev2, pc2 = LoopbackLink.pair()
    other = FakeESP32(dev2, nvs=nvs)
    assert cfg_of(other, pc2) == saved


def test_reboot_drops_unsaved_changes_and_resets_clock_and_mode():
    fake, pc = make()
    original = cfg_of(fake, pc)
    send(pc, "TRIM,40", "CAL,0.05,0,0,0", "RUN")
    fake.run_for(0.3)
    pc.read_lines()
    fake.reboot()
    fake.tick()
    msgs = parsed(pc)
    t = [m for m in msgs if isinstance(m, Telemetry)]
    assert t[0].t_ms == 0 and t[0].state == "IDLE"
    assert cfg_of(fake, pc) == original


def test_save_store_failure_replies_store_and_stays_unsaved():
    fake, pc = make()
    send(pc, "TRIM,10")
    fake.tick()
    fake.store_fails = True
    send(pc, "SAVE")
    fake.tick()
    assert Err("store") in of(pc, Err)
    assert not cfg_of(fake, pc).saved


@pytest.mark.parametrize("cmd", ["TRIM,10", "SDIR,-1", "CAL,0.0356,0,1,0", "SAVE"])
def test_settings_commands_busy_while_running(cmd):
    fake, pc = make()
    send(pc, "RUN")
    fake.tick()
    pc.read_lines()
    send(pc, cmd)
    fake.tick()
    assert of(pc, Err) == [Err("busy")]
    assert of(pc, Telemetry)[-1].state == "RUN"


@pytest.mark.parametrize("cmd", ["TRIM,10", "SDIR,-1", "CAL,0.0356,0,1,0", "SAVE"])
def test_settings_commands_allowed_in_setup(cmd):
    fake, pc = make()
    send(pc, "SRV,5")
    fake.tick()
    pc.read_lines()
    send(pc, cmd)
    fake.tick()
    assert of(pc, Err) == []
    assert of(pc, Telemetry)[-1].state == "SETUP"


# --- SETUP / SRV / servo ---

def test_srv_enters_setup_reports_command_and_stop_leaves():
    fake, pc = make()
    send(pc, "SRV,12.5")
    fake.run_for(0.1)
    t = of(pc, Telemetry)
    assert all(m.state == "SETUP" and m.u_deg == 12.5 for m in t)
    send(pc, "STOP")
    fake.tick()
    assert of(pc, Telemetry)[-1].state == "IDLE" and of(pc, Telemetry)[-1].u_deg == 0.0


@pytest.mark.parametrize("line,reason", [("SRV,30.5", "range"), ("SRV,-31", "range"),
                                        ("SRV", "bad_args"), ("SRV,x", "bad_args"),
                                        ("SRV,1,2", "bad_args"), ("SRV,nan", "bad_args"),
                                        ("TRIM,100.5", "range"), ("TRIM,-101", "range"),
                                        ("TRIM", "bad_args"), ("SDIR,0", "range"),
                                        ("SDIR,2", "range"), ("SDIR,x", "bad_args"),
                                        ("SAVE,1", "bad_args"), ("CFG,1", "bad_args")])
def test_v2_command_errors(line, reason):
    fake, pc = make()
    send(pc, line)
    fake.tick()
    assert of(pc, Err) == [Err(reason)]
    assert of(pc, Telemetry)[-1].state == "IDLE"


def test_srv_limits_inclusive():
    fake, pc = make()
    send(pc, "SRV,30", "SRV,-30", "TRIM,100", "TRIM,-100", "SDIR,1", "SDIR,-1")
    fake.tick()
    assert of(pc, Err) == []


def test_setup_servo_rate_is_60_deg_per_s_other_modes_120():
    fake, pc = make()
    send(pc, "SRV,20")
    fake.run_for(0.05)  # 5 tick
    assert fake.servo_deg == pytest.approx(3.0, abs=1e-9)
    fake2, pc2 = make()
    send(pc2, "ANG,10")
    fake2.run_for(0.02)
    assert fake2.servo_deg == pytest.approx(2.4, abs=1e-9)  # 2 tick x 1,2 derece (tezgâh 2026-12-02: 300 sert, bilye sekiyor)


def test_setup_sends_no_faults_at_bumper_or_without_ball():
    fake, pc = make(x0_mm=0.0)
    send(pc, "SRV,0")
    fake.tick()
    fake.place_ball(300.0)  # tampona dayanır
    assert set(states(fake, pc, 40)) == {"SETUP"}
    fake.remove_ball()
    assert set(states(fake, pc, 40)) == {"SETUP"}


def test_setup_exit_by_run_or_ang():
    fake, pc = make()
    send(pc, "SRV,5")
    fake.tick()
    send(pc, "RUN")
    fake.tick()
    assert of(pc, Telemetry)[-1].state == "RUN"
    send(pc, "SRV,5")
    fake.tick()
    send(pc, "ANG,3")
    fake.tick()
    assert of(pc, Telemetry)[-1].state == "OPEN"


def test_physical_angle_is_dir_times_command_plus_trim_clipped():
    fake, pc = make()
    send(pc, "SDIR,-1", "SRV,8")
    fake.run_for(0.5)
    t = of(pc, Telemetry)[-1]
    assert fake.servo_deg == pytest.approx(-8.0) and t.u_deg == 8.0  # u_deg yön/trim öncesi komut
    send(pc, "SDIR,1", "TRIM,90", "SRV,0")
    fake.run_for(0.5)
    assert fake.servo_deg == pytest.approx(90.0 / US_PER_DEG)  # 8,1 derece
    send(pc, "TRIM,100", "SRV,30")
    fake.run_for(1.0)
    assert fake.servo_deg == pytest.approx(30.0)  # +9 derece trim, ±30'a kırpılır


def test_trim_change_applied_with_rate_limit_no_jump():
    fake, pc = make()
    send(pc, "SRV,0")
    fake.tick()
    send(pc, "TRIM,100")  # 9 derece, SETUP hizi 0,6 derece/tick
    fake.tick()
    assert fake.servo_deg == pytest.approx(0.6)


def test_level_offset_corrected_by_trim():
    def drift(trim_us):
        fake, pc = make(noise_mm=0.0, level_offset_deg=1.0)
        send(pc, f"TRIM,{trim_us!r}")
        fake.run_for(2.0)
        return of(pc, Telemetry)[-1].pos_mm

    assert abs(drift(0.0)) > 15.0       # kiriş seviyesiz: bilye kayar
    assert abs(drift(-US_PER_DEG)) < 1.0  # -1 derece trim seviyeler


def test_sdir_minus_one_moves_ball_opposite():
    def x_after(direction):
        fake, pc = make(noise_mm=0.0)
        send(pc, f"SDIR,{direction}", "SRV,8")
        fake.run_for(1.5)
        return of(pc, Telemetry)[-1].pos_mm
    assert x_after(1) > 20.0 and x_after(-1) < -20.0


# --- ADS benzeri ham sayim, konum ---

def test_raw_adc_follows_ads_model_and_clips():
    xs = [-240.0, -120.0, 0.0, 120.0, 240.0]
    adcs = []
    for x in xs:
        fake, pc = make(x0_mm=x, noise_mm=0.0)
        send(pc, "RAW,1")
        fake.run_for(0.05)
        raws = of(pc, RawSample)
        assert len(raws) >= 4
        adcs.append(raws[0].adc)
        assert raws[0].adc == pytest.approx(32768 + 28.03 * (x + 250.0), abs=1.0)
    assert adcs == sorted(adcs) and len(set(adcs)) == len(adcs)


def test_ball_stops_at_bumper_248_and_adc_reflects_it():
    fake, pc = make(noise_mm=0.0)
    fake.place_ball(300.0)
    send(pc, "RAW,1")
    fake.run_for(0.05)
    assert of(pc, RawSample)[0].adc == pytest.approx(32768 + 28.03 * 498.0, abs=1.0)
    fake.place_ball(-300.0)
    fake.run_for(0.05)
    assert of(pc, RawSample)[-1].adc == pytest.approx(32768 + 28.03 * 2.0, abs=1.0)


def test_position_from_calibrated_counts_and_zero_without_calibration():
    fake, pc = make(x0_mm=100.0, noise_mm=0.0)
    fake.run_for(0.05)
    assert of(pc, Telemetry)[-1].pos_mm == pytest.approx(100.0, abs=0.05)
    bare, pcb = make(nvs={}, x0_mm=100.0, noise_mm=0.0)
    bare.run_for(0.05)
    assert all(m.pos_mm == 0.0 for m in of(pcb, Telemetry))


def test_adc_noise_in_counts_is_reproducible_and_raw_zero_without_ball():
    fake, pc = make(noise_mm=0.4)
    send(pc, "RAW,1")
    fake.remove_ball()
    fake.run_for(0.05)
    assert all(m.adc == 0 for m in of(pc, RawSample))


# --- K,stat ---

def test_status_every_10_ticks_with_tof_model():
    fake, pc = make(x0_mm=100.0, tof_wall_mm=None)   # eski doğrusal ToF (duvarsız)
    fake.run_for(0.35)
    st = of(pc, Status)
    assert [s.t_ms for s in st] == [0, 100, 200, 300]
    assert all(s.ads_ok and s.tof_ok and s.cal_ok and not s.mismatch for s in st)
    assert all(abs(s.tof_mm - 378) <= 15 for s in st)  # x + 278, sigma 3 mm
    assert st[0].drops == 0


def test_status_reflects_missing_sensors_and_no_cal():
    fake, pc = make(nvs={}, ads_present=False, tof_present=False)
    fake.run_for(0.15)
    s = of(pc, Status)[-1]
    assert (s.ads_ok, s.tof_ok, s.cal_ok, s.tof_mm) == (False, False, False, None)


def test_tof_reads_far_bumper_when_ball_missing():
    fake, pc = make()
    fake.remove_ball()
    fake.run_for(0.3)
    assert abs(of(pc, Status)[-1].tof_mm - 540) <= 15


def test_drops_counts_contact_loss_events_not_ticks():
    fake, pc = make(noise_mm=0.0)
    fake.run_for(0.1)
    pc.read_lines()
    fake.drop_contact(4)
    fake.run_for(0.2)
    assert of(pc, Status)[-1].drops == 1
    fake.drop_contact(3)
    fake.run_for(0.2)
    assert of(pc, Status)[-1].drops == 2


def test_mismatch_when_tel_and_tof_disagree_over_30mm():
    fake, pc = make(x0_mm=0.0, tof_wall_mm=None)
    assert not last_status(fake, pc).mismatch
    tel_k, tel_b, _, _ = default_cal()
    send(pc, f"CAL,{tel_k!r},{tel_b!r},1.0,-228.0")  # ToF konumu 50 mm kayık
    assert last_status(fake, pc).mismatch
    send(pc, f"CAL,{tel_k!r},{tel_b!r},1.0,-258.0")  # 20 mm: eşik altı
    assert not last_status(fake, pc).mismatch


# --- temas kopmasi koprusu ---

def run_with_drop(ticks, nvs=None, n=60):
    fake, pc = make(noise_mm=0.0, nvs=nvs, tof_wall_mm=None)   # köprü doğrusal ToF'a dayanır
    send(pc, "RUN")
    fake.run_for(0.05)
    pc.read_lines()
    fake.drop_contact(ticks)
    return states(fake, pc, n), of(pc, Telemetry)


def tel_only_nvs():
    tel_k, tel_b, _, _ = default_cal()
    return {"trim_us": 0.0, "direction": 1, "cal": (tel_k, tel_b, 0.0, 0.0)}


def test_contact_loss_bridged_predict_ticks_without_tof_then_noball():
    n = BRIDGE_TEL_TICKS
    st, _ = run_with_drop(n, nvs=tel_only_nvs(), n=n + 7)
    assert set(st) == {"RUN"}
    st, _ = run_with_drop(n + 1, nvs=tel_only_nvs(), n=n + 7)
    assert st[:n] == ["RUN"] * n and st[n] == "FAULT_NOBALL"


def test_bridge_predict_ticks_is_15():
    assert BRIDGE_TEL_TICKS == 15


def test_contact_loss_bridged_by_tof_up_to_30_ticks():
    st, tele_ = run_with_drop(30, n=50)
    assert set(st[:30]) == {"RUN"}
    assert all(abs(m.pos_mm) < 15.0 for m in tele_)  # köprüdeki konum tahmini bilyeye yakın
    st, _ = run_with_drop(31, n=50)
    assert st[29] == "RUN" and st[30] == "FAULT_NOBALL"


def test_no_bridge_without_calibration_noball_immediately():
    fake, pc = make(nvs={}, noise_mm=0.0)
    send(pc, "ANG,0")
    fake.tick()
    fake.remove_ball()
    assert states(fake, pc, 1) == ["FAULT_NOBALL"]


def test_removed_ball_noball_after_bridge_and_pos_is_last_valid():
    fake, pc = make(noise_mm=0.0, x0_mm=20.0)
    send(pc, "ANG,0")
    fake.run_for(0.05)
    pc.read_lines()
    fake.remove_ball()  # ToF karşı tamponu görür (geçersiz): yalnız 5 tick tahmin
    st = states(fake, pc, BRIDGE_TEL_TICKS + 7)
    assert st[:BRIDGE_TEL_TICKS] == ["OPEN"] * BRIDGE_TEL_TICKS and set(st[BRIDGE_TEL_TICKS:]) == {"FAULT_NOBALL"}
    fake.tick()
    assert of(pc, Telemetry)[-1].pos_mm == pytest.approx(20.0, abs=0.1)


# --- tel aralik kapisi: |meas| > L/2 + WIRE_RANGE_MARGIN_MM => temas yok (kopma) ---

def shifted_tel_nvs(shift_mm):
    """Tel kalibrasyonu `shift_mm` kaydirilmis: bilye x=0'da tel konumu = shift_mm okunur (ToF kalibrasyonu yok)."""
    tel_k, tel_b, _, _ = default_cal()
    return {"trim_us": 0.0, "direction": 1, "cal": (tel_k, tel_b + shift_mm, 0.0, 0.0)}


def test_wire_range_margin_is_15_mm():
    assert WIRE_RANGE_MARGIN_MM == 15.0


def test_wire_reading_inside_range_margin_is_contact():
    fake, pc = make(noise_mm=0.0, x0_mm=0.0, nvs=shifted_tel_nvs(250.0 + WIRE_RANGE_MARGIN_MM - 0.5))
    send(pc, "ANG,0")
    st = states(fake, pc, BRIDGE_TEL_TICKS + 5)
    assert set(st) == {"FAULT_END"}  # temas var (kapi gecmedi): okuma kiris ucunu gosterir
    assert last_status(fake, pc).drops == 0


def test_wire_reading_beyond_range_margin_counts_as_drop_and_noballs_after_bridge():
    fake, pc = make(noise_mm=0.0, x0_mm=0.0, nvs=shifted_tel_nvs(250.0 + WIRE_RANGE_MARGIN_MM + 1.0))
    send(pc, "ANG,0")
    st = states(fake, pc, BRIDGE_TEL_TICKS + 5)
    assert st[:BRIDGE_TEL_TICKS] == ["OPEN"] * BRIDGE_TEL_TICKS
    assert set(st[BRIDGE_TEL_TICKS:]) == {"FAULT_NOBALL"}
    assert last_status(fake, pc).drops == 1


def test_wire_range_gate_inactive_without_tel_calibration():
    fake, pc = make(noise_mm=0.0, x0_mm=0.0, nvs={})
    send(pc, "ANG,0")
    fake.tick()
    fake.run_for(0.05)
    assert last_status(fake, pc).drops == 0


def test_fusion_src2_runs_with_wire_calibration_only():
    """Tezgâh 2026-12-02: ToF bilyeyi görmüyor; SRC,2 yalnız tel kalibrasyonuyla gözlemleyici (tel kapısı) olarak çalışır."""
    fake, pc = make(nvs={})
    send(pc, "CAL,0.0078125,-250.0,0,0")
    send(pc, "SRC,2")
    send(pc, "RUN")
    fake.tick()
    assert of(pc, Err) == [] and of(pc, Ack)[-1] == Ack("RUN")


def test_fusion_wire_only_single_spike_near_end_does_not_trip_fault_end():
    """Tezgâh 2026-12-02: bilye merkezdeyken tek dirençli örnek -250 okununca FAULT_END olmamalı (uç denetimi x̂ üzerinden)."""
    tel_k, tel_b, _, _ = default_cal()
    fake, pc = make(noise_mm=0.0, x0_mm=0.0, nvs={"trim_us": 0.0, "direction": 1, "cal": (tel_k, tel_b, 0.0, 0.0)})
    send(pc, "SRC,2", "RUN")
    assert "FAULT_END" not in states(fake, pc, 50)
    fake.wire_spike(-250.0, 1)
    assert "FAULT_END" not in states(fake, pc, 20)


def test_fusion_holds_level_until_observer_initialized():
    """Tezgâh 2026-12-02: gözlemleyici kurulmadan kontrolcü bayat konumla servoyu sürdü (u=-17, bilye uca kaçtı)."""
    tel_k, tel_b, _, _ = default_cal()
    fake, pc = make(noise_mm=0.0, x0_mm=100.0, nvs={"trim_us": 0.0, "direction": 1, "cal": (tel_k, tel_b, 0.0, 0.0)})
    send(pc, "SRC,2", "REF,50", "RUN")
    us = []
    for _ in range(2):                                    # uzlaşı 2 örnek ister: ilk tick kurulmamış, 2. tick kurulur
        fake.tick()
        us.append(of(pc, Telemetry)[-1].u_deg)
    assert us[0] == 0.0 and us[1] != 0.0


def _wake_fake():
    tel_k, tel_b, _, _ = default_cal()
    fake, pc = make(noise_mm=0.0, x0_mm=0.0, nvs={"trim_us": 0.0, "direction": 1, "cal": (tel_k, tel_b, 0.0, 0.0)},
                    friction_comp=False)   # uyandırma testi telafisiz (telafi küçük u'yu 3x büyütür)
    send(pc, "SRC,2", "REF,0", "RUN")
    states(fake, pc, 20)
    return fake, pc


def test_fusion_contact_wake_dither_after_20_dry_ticks_when_ball_is_slow():
    """Tezgâh 2026-12-02: 11 g bilye durunca µA ölçüm akımında temas kuruluyor değil (kuru temas); ±1° kare titreşim
    teması geri getirir. Yalnız bilye neredeyse dururken (|v̂| < 30 mm/s) ve 20 tick temassızlıktan sonra u'ya ±1° eklenir,
    her 10 tick'te yön değişir, temasla durur."""
    fake, pc = _wake_fake()
    fake.drop_contact(35)
    us = []
    for _ in range(36):
        fake.tick()
        us.append(of(pc, Telemetry)[-1].u_deg)
    assert all(abs(u) < 0.05 for u in us[:19])                    # 1..19: titreşim yok
    assert us[19] == pytest.approx(1.0, abs=0.05)                # 20. kuru tick: +1
    assert us[29] - us[28] == pytest.approx(-2.0, abs=0.1)        # 30.: yön değişti (+1 -> -1; PID katkısı yavaş)
    assert abs(us[35] - us[34]) > 0.9 and abs(us[35]) < 0.5        # temas geri geldi: titreşim kalktı


def test_wake_dither_is_off_while_ball_moves_fast_and_on_when_observer_is_not_initialized():
    from ballbeam.fake_esp32 import WAKE_MAX_SPEED_MM_S
    fake, _ = _wake_fake()
    fake._dry_ticks = 25
    fake._obs._z[1] = WAKE_MAX_SPEED_MM_S + 1.0
    assert fake._wake_dither() == 0.0                              # hızlı bilye: titreşim yok
    fake._obs._z[1] = -(WAKE_MAX_SPEED_MM_S + 1.0)
    assert fake._wake_dither() == 0.0
    fake._obs._z[1] = WAKE_MAX_SPEED_MM_S - 1.0
    assert abs(fake._wake_dither()) == 1.0                         # yavaş: açık
    fake._obs.reset()
    assert abs(fake._wake_dither()) == 1.0                         # kurulmamış gözlemleyici: açık
    fake._dry_ticks = 19
    assert fake._wake_dither() == 0.0                              # 20 tick dolmadan kapalı


def test_fusion_wire_dropout_bridges_100_ticks_then_noball_at_101st():
    """Tezgâh 2026-12-02: yuvarlanırken kuru temas koşuları 42-66 tick; SRC,2 köprüsü 30 tick'te bırakıyordu."""
    tel_k, tel_b, _, _ = default_cal()
    for drop, noball_tick in ((99, None), (100, None), (101, 101)):
        fake, pc = make(noise_mm=0.0, x0_mm=0.0, nvs={"trim_us": 0.0, "direction": 1, "cal": (tel_k, tel_b, 0.0, 0.0)})
        send(pc, "SRC,2", "REF,0", "RUN")
        states(fake, pc, 20)
        fake.drop_contact(drop)
        st = states(fake, pc, 105)
        assert all(x == "RUN" for x in st[:100])                   # kuru tick 1..100: köprü
        assert (st[100] == "FAULT_NOBALL") == (noball_tick is not None)


def test_fusion_wire_gate_is_asymmetric_in_fake():
    tel_k, tel_b, _, _ = default_cal()
    moved = {}
    for dx in (-9.0, -7.0, 49.0, 51.0):
        fake, pc = make(noise_mm=0.0, x0_mm=0.0, nvs={"trim_us": 0.0, "direction": 1, "cal": (tel_k, tel_b, 0.0, 0.0)})
        send(pc, "SRC,2", "REF,0", "RUN")
        states(fake, pc, 40)
        fake.wire_spike(dx, 1)
        fake.tick()
        moved[dx] = abs(of(pc, Telemetry)[-1].pos_mm) > 0.2
    assert moved == {-9.0: False, -7.0: True, 49.0: True, 51.0: False}


def test_fusion_wire_gate_follows_adc_direction_when_tel_k_is_negative_in_fake():
    from ballbeam.fake_esp32 import ADC_ZERO
    tel_k, _, _, _ = default_cal()
    cal = (-tel_k, 250.0 + tel_k * ADC_ZERO, 0.0, 0.0)      # pos = -x_plant: ters bagli tel
    moved = {}
    for dx in (-9.0, -7.0, 49.0, 51.0):
        fake, pc = make(noise_mm=0.0, x0_mm=0.0, nvs={"trim_us": 0.0, "direction": 1, "cal": cal})
        send(pc, "SRC,2", "REF,0", "RUN")
        states(fake, pc, 40)
        fake.wire_spike(dx, 1)                              # ADC yonunde dx mm
        fake.tick()
        moved[dx] = abs(of(pc, Telemetry)[-1].pos_mm) > 0.2
    assert moved == {-9.0: False, -7.0: True, 49.0: True, 51.0: False}


def test_dry_ticks_saturate_at_65535_like_the_firmware():
    fake, _ = _wake_fake()
    fake._dry_ticks = 65535
    fake.drop_contact(3)
    fake.tick()
    assert fake._dry_ticks == 65535


def test_wake_dither_speed_threshold_is_strict_at_30():
    from ballbeam.fake_esp32 import WAKE_MAX_SPEED_MM_S
    fake, _ = _wake_fake()
    fake._dry_ticks = 25
    fake._obs._z[1] = WAKE_MAX_SPEED_MM_S
    assert WAKE_MAX_SPEED_MM_S == 30.0 and fake._wake_dither() == 0.0
    fake._obs._z[1] = 29.999
    assert abs(fake._wake_dither()) == 1.0


def test_run_output_low_pass_softens_sharp_reversals():
    """Tezgâh 2026-12-02: sert yön değişiminde bilye sekiyor. RUN çıkışı U_FILTER_TAU_S (0,08 s) birinci derece süzgeçten geçer."""
    from ballbeam.fake_esp32 import U_FILTER_TAU_S
    a = 0.01 / (U_FILTER_TAU_S + 0.01)
    fake, pc = make(noise_mm=0.0, x0_mm=0.0)
    send(pc, "GAIN,1,0,0", "REF,0", "RUN")
    states(fake, pc, 5)
    send(pc, "REF,50")
    fake.tick()
    u0 = of(pc, Telemetry)[-1].u_deg
    assert u0 == pytest.approx(a * 30.0, rel=0.05)          # ham 30° (kırpılmış) yerine süzgeçli ilk adım


# --- TOL (tolerans bandi) ---------------------------------------------------

def test_tol_acks_in_every_mode_and_sets_band():
    fake, pc = make()
    for pre in ("STOP", "RUN", "ANG,1", "SRV,0"):
        send(pc, pre, "TOL,7.5")
        fake.tick()
        assert Ack("TOL") in of(pc, Ack)
        assert fake._pid.band_mm == 7.5
        send(pc, "TOL,0")
        fake.tick()
        assert fake._pid.band_mm == 0.0


@pytest.mark.parametrize("line,reason", [("TOL,-0.1", "range"), ("TOL,100.1", "range"), ("TOL,abc", "bad_args"),
                                         ("TOL", "bad_args"), ("TOL,1,2", "bad_args"), ("TOL,nan", "bad_args")])
@pytest.mark.default_band
def test_tol_errors_keep_band(line, reason):
    fake, pc = make()
    send(pc, line)
    fake.tick()
    assert Err(reason) in of(pc, Err)
    assert fake._pid.band_mm == 15.0


@pytest.mark.default_band
def test_tol_limits_inclusive_and_default_band_15_after_boot():
    fake, pc = make()
    assert fake._pid.band_mm == 15.0
    send(pc, "TOL,100", "TOL,0")
    fake.tick()
    assert [m for m in of(pc, Ack)].count(Ack("TOL")) == 2
    send(pc, "TOL,3")
    fake.tick()
    fake.reboot()
    assert fake._pid.band_mm == 15.0


# --- SLEW / ULIM (servo hiz siniri, PID cikis siniri; tezgah 2026-12-02) -----

@pytest.mark.parametrize("cmd_name", ["SLEW", "ULIM"])
def test_slew_ulim_ack_in_every_mode(cmd_name):
    fake, pc = make()
    for pre in ("STOP", "RUN", "ANG,1", "SRV,0"):
        send(pc, pre, f"{cmd_name},20")
        fake.tick()
    assert [m for m in of(pc, Ack)].count(Ack(cmd_name)) == 4


@pytest.mark.parametrize("line,reason", [
    ("SLEW,9.9", "range"), ("SLEW,300.1", "range"), ("SLEW,abc", "bad_args"), ("SLEW", "bad_args"),
    ("SLEW,1,2", "bad_args"), ("SLEW,nan", "bad_args"),
    ("ULIM,0.9", "range"), ("ULIM,30.1", "range"), ("ULIM,abc", "bad_args"), ("ULIM", "bad_args"),
    ("ULIM,1,2", "bad_args"), ("ULIM,nan", "bad_args")])
def test_slew_ulim_errors_keep_values(line, reason):
    fake, pc = make()
    step0, lim0 = fake._max_step_deg, fake._pid.u_limit
    send(pc, line)
    fake.tick()
    assert Err(reason) in of(pc, Err)
    assert (fake._max_step_deg, fake._pid.u_limit) == (step0, lim0)


def test_slew_ulim_limits_inclusive():
    fake, pc = make()
    send(pc, "SLEW,10", "SLEW,300", "ULIM,1", "ULIM,30")
    fake.tick()
    assert not of(pc, Err)


def test_slew_limits_servo_step_in_open_mode():
    fake, pc = make(noise_mm=0.0)
    send(pc, "SLEW,40", "ANG,10")
    fake.tick()
    assert fake.servo_deg == pytest.approx(40.0 * 0.01)
    fake.tick()
    assert fake.servo_deg == pytest.approx(2 * 40.0 * 0.01)


def test_slew_does_not_change_setup_rate():
    fake, pc = make(noise_mm=0.0)
    send(pc, "SLEW,40", "SRV,30")
    fake.tick()
    assert fake.servo_deg == pytest.approx(60.0 * 0.01)


def test_ulim_clips_run_output_but_not_open_or_setup():
    fake, pc = make(noise_mm=0.0)
    send(pc, "ULIM,3", "REF,100", "RUN")
    fake.run_for(0.3)
    us = [t.u_deg for t in of(pc, Telemetry) if t.state == "RUN"]
    assert us and max(abs(u) for u in us) <= 3.0 + 1e-9
    send(pc, "ANG,10")
    fake.tick()
    assert of(pc, Telemetry)[-1].u_deg == pytest.approx(10.0)
    send(pc, "SRV,25")
    fake.tick()
    assert of(pc, Telemetry)[-1].u_deg == pytest.approx(25.0)


def test_slew_ulim_reset_on_reboot():
    fake, pc = make()
    step0 = fake._max_step_deg
    send(pc, "SLEW,40", "ULIM,5")
    fake.tick()
    fake.reboot()
    assert fake._max_step_deg == step0 and fake._pid.u_limit == 30.0


# --- Yumuşak Coulomb sürtünme telafisi (SRC,2 RUN; tezgâh 2026-12-03) ---------

def _friction_fake(src=2, ulim=None, **kw):
    tel_k, tel_b, _, _ = default_cal()
    fake, pc = make(noise_mm=0.0, x0_mm=0.0, nvs={"trim_us": 0.0, "direction": 1, "cal": (tel_k, tel_b, 0.0, 0.0)}, **kw)
    send(pc, f"SRC,{src}", "REF,0")
    if ulim is not None:
        send(pc, f"ULIM,{ulim}")
    send(pc, "RUN")
    fake.run_for(0.3)                      # gözlemleyici kurulur, RUN
    of(pc, Telemetry)
    return fake, pc


def _tick_with_raw_u(fake, pc, u_raw):
    """PID çıkışını u_raw'a sabitle (süzgeç öncesi); (telemetri u, gözlemleyicinin gördüğü u, süzgeç çıkışı u_lin)."""
    seen = []
    orig = fake._obs.advance
    fake._obs.advance = lambda u, step: (seen.append(u), orig(u, step))[1]
    fake._control = lambda ref, pos: u_raw
    fake._u_f = u_raw                      # süzgeç kararlı: u_lin = u_raw
    fake.tick()
    return of(pc, Telemetry)[-1].u_deg, seen[-1], fake._u_f


def test_friction_comp_zero_input_gives_zero():
    fake, pc = _friction_fake()
    fake._dry_ticks = 0
    u, seen, u_lin = _tick_with_raw_u(fake, pc, 0.0)
    assert u == 0.0 and seen == 0.0 and u_lin == 0.0


def test_friction_comp_adds_soft_coulomb_term_and_observer_sees_linear_u():
    fake, pc = _friction_fake()
    u, seen, u_lin = _tick_with_raw_u(fake, pc, 1.0)
    assert u_lin == pytest.approx(1.0)
    assert u == pytest.approx(1.0 + 6.0 * 0.46211715726000974, abs=1e-6)   # 1 + 6*tanh(0.5)
    assert seen == pytest.approx(1.0)                                       # telafi açısı gözlemleyiciye girmez
    u, seen, _ = _tick_with_raw_u(fake, pc, -1.0)
    assert u == pytest.approx(-(1.0 + 6.0 * 0.46211715726000974), abs=1e-6)


def test_friction_comp_clamps_to_ulim():
    fake, pc = _friction_fake(ulim=10)
    u, seen, _ = _tick_with_raw_u(fake, pc, 8.0)       # 8 + 6*tanh(4) ~ 13.99 -> 10
    assert u == pytest.approx(10.0) and seen == pytest.approx(8.0)


@pytest.mark.parametrize("src", [0, 1])
def test_friction_comp_off_for_src_0_and_1(src):
    tel_k, tel_b, tof_k, tof_b = default_cal()
    fake, pc = make(noise_mm=0.0, x0_mm=0.0)
    send(pc, f"SRC,{src}", "REF,0", "RUN")
    fake.run_for(0.2)
    of(pc, Telemetry)
    fake._control = lambda ref, pos: 1.0
    fake._u_f = 1.0
    fake.tick()
    assert of(pc, Telemetry)[-1].u_deg == pytest.approx(1.0)


def test_friction_comp_off_in_fault_end_recovery():
    fake, pc = _friction_fake()
    fake.place_ball(245.0)
    states(fake, pc, 3)
    assert states(fake, pc, 1)[-1] == "FAULT_END"
    assert of(pc, Telemetry)[-1].u_deg == pytest.approx(-15.0)    # kurtarma açısı telafisiz


def test_friction_comp_flag_off_restores_old_behavior():
    fake, pc = _friction_fake(friction_comp=False)
    u, seen, _ = _tick_with_raw_u(fake, pc, 1.0)
    assert u == pytest.approx(1.0) and seen == pytest.approx(1.0)
