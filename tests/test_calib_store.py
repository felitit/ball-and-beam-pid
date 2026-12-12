import json
from datetime import datetime

import pytest

from ballbeam.calib_store import (
    BumperCalibration,
    CalibRecord,
    SettleDetector,
    WIGGLE_AFTER_S,
    WIGGLE_DEG,
    WIGGLE_HOLD_S,
    WIGGLE_MAX,
    bumper_fit,
    load_latest,
    load_record,
    save_record,
)
from ballbeam.client import DeviceClient
from ballbeam.fake_esp32 import COUNTS_PER_MM, FakeESP32
from ballbeam.link import LoopbackLink
from ballbeam.protocol import Config, RawSample, Status


def record(**kw):
    base = dict(date="2026-12-01T10:20:30", trim_us=12.5, direction=-1, tel_k=0.0356,
                tel_b=-1413.2, tof_k=1.0, tof_b=-278.0,
                points={"adc_minus": 1000, "adc_plus": 14903}, notes="deneme")
    base.update(kw)
    return CalibRecord(**base)


# --- bumper_fit ---

def test_bumper_fit_maps_buffer_counts_to_plus_minus_248():
    tel_k, tel_b, tof_k, tof_b = bumper_fit(1000, 14903, 30, 526)
    assert tel_k * 1000 + tel_b == pytest.approx(-248.0)
    assert tel_k * 14903 + tel_b == pytest.approx(248.0)
    assert tel_k == pytest.approx(496.0 / 13903.0)
    assert (tof_k, tof_b) == (pytest.approx(1.0), pytest.approx(-278.0))


def test_bumper_fit_without_tof_and_custom_bumper():
    tel_k, tel_b, tof_k, tof_b = bumper_fit(5000, 1000, None, None, x_bumper=100.0)
    assert tel_k * 5000 + tel_b == pytest.approx(-100.0)   # ters bağlı tel: negatif eğim
    assert tel_k < 0
    assert (tof_k, tof_b) == (0.0, 0.0)
    assert bumper_fit(1000, 2000, 30, None)[2:] == (1.0, -278.0)  # ToF yalnız − tampondan, tek nokta, eğim 1
    assert bumper_fit(1000, 2000, 150, None)[2:] == (0.0, 0.0)    # pencere dışı (tünel zemini): ToF kalibrasyonu yok


def test_bumper_fit_rejects_identical_points():
    with pytest.raises(ValueError):
        bumper_fit(1000, 1000, None, None)


# --- SettleDetector ---

def test_settle_requires_full_window_and_returns_median():
    d = SettleDetector(window=50, max_spread_counts=20.0)
    for _ in range(49):
        assert d.feed(40000) is None
    assert d.feed(40000) == 40000.0
    assert d.feed(40010) == 40000.0   # kayan pencere: medyan


def test_settle_rejects_moving_signal_and_invalid_samples():
    d = SettleDetector(window=10, max_spread_counts=20.0)
    assert all(d.feed(1000 + 50 * i) is None for i in range(30))   # rampa
    d = SettleDetector(window=10, max_spread_counts=20.0)
    out = [d.feed(500 if i != 4 else 0, valid=i != 4) for i in range(10)]
    assert out[-1] is None          # pencerede geçersiz örnek var
    out = [d.feed(500) for _ in range(10)]
    assert out[-1] == 500.0         # geçersiz örnek pencereden çıkınca oturur


def test_settle_default_spread_is_about_2_5_mm():
    d = SettleDetector()
    assert d.window == 50
    assert 1.5 * COUNTS_PER_MM <= d.max_spread_counts <= 3.0 * COUNTS_PER_MM


# --- CalibRecord JSON ---

def test_record_round_trip_and_latest(tmp_path):
    rec = record()
    path = save_record(rec, tmp_path)
    assert path.name == "calib_20261201_102030.json"
    assert (tmp_path / "latest.json").exists()
    assert load_record(path) == rec
    assert load_latest(tmp_path) == rec
    newer = record(date="2026-12-02T08:00:00", tel_k=0.04)
    save_record(newer, tmp_path)
    assert load_latest(tmp_path) == newer
    assert load_record(path) == rec         # eski kayıt korunur


def test_same_second_does_not_overwrite(tmp_path):
    a = save_record(record(), tmp_path)
    b = save_record(record(tel_k=0.05), tmp_path)
    assert a != b and a.exists() and b.exists()


def test_load_latest_empty_dir_is_none(tmp_path):
    assert load_latest(tmp_path) is None
    assert load_latest(tmp_path / "yok") is None


def test_corrupt_or_incomplete_json_raises_value_error(tmp_path):
    (tmp_path / "latest.json").write_text("{bozuk", encoding="utf-8")
    with pytest.raises(ValueError):
        load_latest(tmp_path)
    data = json.loads(json.dumps(record().to_dict()))
    del data["tel_k"]
    (tmp_path / "latest.json").write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError):
        load_latest(tmp_path)


def test_record_validates_fields():
    with pytest.raises(ValueError):
        record(direction=0)
    with pytest.raises(ValueError):
        record(tel_k=float("nan"))
    with pytest.raises(ValueError):
        record(date="dün")


# --- BumperCalibration: betiklenmiş akış ---

def raw_stream(adc, t0, t1, step=10):
    return [RawSample(t, adc) for t in range(t0, t1, step)]


def drive(cal, msgs):
    out = []
    for m in msgs:
        out.extend(cal.feed(m))
    return out


def stat(t, tof):
    return Status(t, True, True, True, tof, 0, False)


def good_cfg(tel_k, tel_b, tof_k, tof_b, **kw):
    base = dict(trim_us=0.0, direction=1, cal_ok=True, tel_k=tel_k, tel_b=tel_b,
                tof_k=tof_k, tof_b=tof_b, saved=True)
    base.update(kw)
    return Config(**base)


def fresh():
    return BumperCalibration(clock=lambda: datetime(2026, 12, 1, 10, 20, 30))


def run_both_sides(cal, adc_plus=40000, adc_minus=5000, tof_plus=526, tof_minus=30):
    """Faz 1: t=0..1000 (1000'de oturur); faz 2: 1010..2000 (faz başlangıcından 1 s sonra)."""
    cmds = cal.start()
    msgs = raw_stream(adc_plus, 0, 1001) + [stat(600, tof_plus), stat(900, tof_plus)]
    cmds += drive(cal, sorted(msgs, key=lambda m: m.t_ms))
    msgs = raw_stream(adc_minus, 1010, 2001) + [stat(1600, tof_minus), stat(1900, tof_minus)]
    cmds += drive(cal, sorted(msgs, key=lambda m: m.t_ms))
    return cmds


def test_scripted_happy_path_commands_in_order():
    cal = fresh()
    cmds = run_both_sides(cal)
    assert cmds[0] == ("RAW", 1) and cmds[1] == ("SRV", 20.0)
    assert ("SRV", -20.0) in cmds
    tel_k, tel_b, tof_k, tof_b = bumper_fit(5000, 40000, 30, 526)
    tail = cmds[cmds.index(("SRV", -20.0)) + 1:]
    assert [c[0] for c in tail] == ["SRV", "CAL", "SAVE", "RAW", "CFG"]
    assert tail[0] == ("SRV", 0.0)
    assert tail[1][1:] == pytest.approx((tel_k, tel_b, tof_k, tof_b))
    assert cal.state == "verify" and cal.result is None
    cal.feed(good_cfg(tel_k, tel_b, tof_k, tof_b, trim_us=7.0, direction=-1))
    assert cal.state == "done" and cal.error is None
    rec = cal.result
    assert rec.date == "2026-12-01T10:20:30"
    assert (rec.trim_us, rec.direction) == (7.0, -1)       # cihazın doğrulanmış ayarı
    assert rec.points["adc_plus"] == 40000 and rec.points["adc_minus"] == 5000
    assert rec.points["tof_plus"] == 526 and rec.points["tof_minus"] == 30


def test_does_not_settle_before_min_phase_time():
    cal = fresh()
    cal.start()
    cmds = drive(cal, raw_stream(40000, 0, 900))     # pencere dolu ama 1 s dolmadı
    assert cmds == [] and cal.state == "plus"
    assert drive(cal, raw_stream(40000, 900, 1100)) == [("SRV", -20.0)]


def test_config_mismatch_fails_with_turkish_reason():
    cal = fresh()
    run_both_sides(cal)
    cal.feed(good_cfg(0.01, 0.0, 1.0, 0.0))
    assert cal.state == "failed" and "doğrula" in cal.error.lower()
    cal2 = fresh()
    run_both_sides(cal2)
    tel_k, tel_b, tof_k, tof_b = bumper_fit(5000, 40000, 30, 526)
    cal2.feed(good_cfg(tel_k, tel_b, tof_k, tof_b, saved=False))
    assert cal2.state == "failed" and "kaydedil" in cal2.error.lower()


def test_timeout_when_ball_never_settles():
    cal = fresh()
    cal.start()
    noisy = [RawSample(t, 20000 + (t % 7) * 400) for t in range(0, 16000, 10)]
    cmds = drive(cal, noisy)
    assert cal.state == "failed" and "oturmad" in cal.error
    assert ("SRV", 0.0) in cmds and ("RAW", 0) in cmds      # kirişi yataya al, telemetriyi geri aç
    assert cal.feed(RawSample(20000, 5)) == []               # bittikten sonra sessiz


def test_invalid_counts_never_settle():
    cal = fresh()
    cal.start()
    drive(cal, raw_stream(0, 0, 30000))
    assert cal.state == "failed"


def test_device_reboot_mid_run_fails():
    cal = fresh()
    cal.start()
    drive(cal, raw_stream(40000, 0, 500))
    cal.feed(RawSample(20, 40000))
    assert cal.state == "failed" and "yeniden" in cal.error


def test_same_counts_on_both_sides_fails_with_reason():
    cal = fresh()
    run_both_sides(cal, adc_plus=20000, adc_minus=20000)
    assert cal.state == "failed" and "aynı" in cal.error


def test_tof_outside_window_at_minus_buffer_skips_tof_calibration():
    cal = fresh()
    cmds = run_both_sides(cal, tof_plus=300, tof_minus=250)   # 250 mm: ToF tünel zeminini görüyor, tamponu değil
    assert next(c for c in cmds if c[0] == "CAL")[3:] == (0.0, 0.0)


def test_missing_tof_still_calibrates_wire_only():
    cal = fresh()
    cal.start()
    cmds = drive(cal, raw_stream(40000, 0, 1600))
    cmds += drive(cal, raw_stream(5000, 1600, 3200))
    cal_cmd = next(c for c in cmds if c[0] == "CAL")
    assert cal_cmd[3:] == (0.0, 0.0)


def test_cancel_levels_beam_and_stops():
    cal = fresh()
    cal.start()
    assert cal.cancel() == [("SRV", 0.0), ("RAW", 0)]
    assert cal.state == "failed" and "iptal" in cal.error
    assert cal.feed(RawSample(10, 1)) == []


# --- uçtan uca: sahte cihaz + istemci + tampon kalibrasyonu ---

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


def test_end_to_end_bumper_calibration_on_fake_device(tmp_path):
    dev, pc = LoopbackLink.pair()
    nvs = {}
    fake = FakeESP32(dev, nvs=nvs)
    cal = BumperCalibration()
    client = run_calibration(fake, pc, cal)
    assert cal.state == "done", cal.error
    rec = cal.result
    assert rec.tel_k == pytest.approx(1.0 / COUNTS_PER_MM, rel=0.01)
    assert rec.tof_k == pytest.approx(1.0, rel=0.02)
    assert rec.tof_b == pytest.approx(-278.0, abs=6.0)
    # model: x = (adc - 32768)/28.03 - 250 -> iki ucta ±248 mm
    for adc, x in ((32768 + COUNTS_PER_MM * 2.0, -248.0), (32768 + COUNTS_PER_MM * 498.0, 248.0)):
        assert rec.tel_k * adc + rec.tel_b == pytest.approx(x, abs=2.5)
    # NVS'e yazıldı, reboot sonrası CFG aynı
    assert "cal" in nvs and nvs["cal"][0] == pytest.approx(rec.tel_k)
    client.send("CFG")
    fake.tick()
    client.poll(include_status=True)
    before = client.last_config
    assert before.cal_ok and before.saved
    fake.reboot()
    client.send("CFG")
    fake.tick()
    client.poll(include_status=True)
    assert client.last_config == before
    # RUN artık kabul (E,no_cal yok)
    client.send("RUN")
    fake.run_for(0.1)
    while client.poll():
        pass
    assert client.last_ack == "RUN" and client.last_error is None
    # JSON'a yazılıp okunur
    save_record(rec, tmp_path)
    assert load_latest(tmp_path) == rec


# --- SettleDetector tel modu (dirençli temas: yalnız aşağı bozuk örnek) ---

def _tel_detector():
    return SettleDetector(window=50, max_spread_counts=60.0, mode="tel")


def _feed_all(d, samples):
    out = None
    for adc, valid in samples:
        out = d.feed(adc, valid=valid)
    return out


def _noisy_with_collapse(n_bad, true=20000.0):
    # iyi örnekler true±10 gürültülü, bozuklar çökmüş (düşük adc, bir kısmı 0 = geçersiz)
    s = []
    for i in range(50):
        if i % 50 < n_bad:
            s.append((0.0, False) if i % 2 else (true * 0.3, True))
        else:
            s.append((true + (10 if i % 2 else -10), True))
    return s


def test_tel_settles_with_30_percent_collapsed_samples_and_returns_true_value():
    out = _feed_all(_tel_detector(), _noisy_with_collapse(15))
    assert out is not None
    assert out == pytest.approx(20000.0, abs=15)


def test_tel_does_not_settle_when_more_than_30_percent_invalid():
    s = [(20000.0, False if i < 16 else True) for i in range(50)]
    assert _feed_all(_tel_detector(), s) is None


def test_tel_does_not_settle_when_upper_band_spread_too_large():
    s = [(20000.0 + 40 * (i % 10), True) for i in range(50)]   # üst dilim yayılımı > 60 sayım
    assert _feed_all(_tel_detector(), s) is None


def test_tel_requires_full_window():
    d = _tel_detector()
    assert all(d.feed(20000.0) is None for _ in range(49))
    assert d.feed(20000.0) == 20000.0


def test_tof_strict_mode_unchanged_one_invalid_sample_blocks():
    d = SettleDetector(12, 15.0)
    out = [d.feed(50 if i != 5 else 0, valid=i != 5) for i in range(12)]
    assert out[-1] is None


def test_bumper_calibration_default_factories_use_expected_modes():
    assert BumperCalibration(source="tel")._detector.mode == "tel"
    assert BumperCalibration(source="tof")._detector.mode == "strict"


def _tel_samples(n_valid, window=50, true=20000.0):
    # önce geçersizler, sonra gürültüsüz geçerli örnekler (en yeniler hep geçerli)
    return [(0.0, False)] * (window - n_valid) + [(true, True)] * n_valid


def test_tel_valid_fraction_boundary_is_exactly_70_percent():
    assert _feed_all(_tel_detector(), _tel_samples(35)) == 20000.0
    assert _feed_all(_tel_detector(), _tel_samples(34)) is None


def test_tel_collapsed_samples_below_band_do_not_enter_spread():
    # %24 çökmüş ama geçerli örnek p60 altında kalır; yayılım yalnız p60..p90'dan
    s = [(3000.0 + 700 * i, True) for i in range(12)] + [(20000.0 + (i % 3) * 20, True) for i in range(38)]
    assert max(a for a, _ in s) - min(a for a, _ in s) > 60.0
    assert _feed_all(_tel_detector(), s) == pytest.approx(20020.0, abs=20)


def test_tel_not_settled_when_newest_valid_samples_all_far_below_output():
    # eski üst dilim 20000'de, en yeni 10 geçerli örnek 19000: bilye düşük adc'ye gidiyor
    s = [(20000.0, True)] * 40 + [(19000.0, True)] * 10
    assert _feed_all(_tel_detector(), s) is None


def test_tel_recency_uses_valid_samples_only_and_settles_with_resistive_dips():
    # en yeni örneklerin bir kısmı geçersiz/çökmüş olsa da en yeni 10 geçerlinin en büyüğü gerçek değerde
    s = [(20000.0, True)] * 38 + [(0.0, False)] * 2 + [(6000.0, True)] * 3 + [(20000.0, True)] * 7
    assert _feed_all(_tel_detector(), s) == 20000.0


def _slow_roll_then_arrive(start, target, t0, slow_steps=300, slow_rate=3.0, fast_rate=100.0, hold=100):
    """Düşük adc'ye doğru önce çok yavaş (3 sayım/10 ms), sonra hızlı yuvarlanıp tampona varan akış."""
    msgs, t, adc = [], t0, float(start)
    for _ in range(slow_steps):
        adc -= slow_rate
        msgs.append(RawSample(t, int(adc)))
        t += 10
    while adc > target:
        adc = max(adc - fast_rate, target)
        msgs.append(RawSample(t, int(adc)))
        t += 10
    slow_part = msgs[:slow_steps]
    return slow_part, msgs[slow_steps:] + raw_stream(int(target), t, t + 10 * hold), t + 10 * hold


def test_tel_minus_phase_slow_roll_to_low_adc_does_not_settle_early():
    cal = BumperCalibration(min_phase_s=1.0)
    cal.start()
    drive(cal, raw_stream(40000, 0, 1001))
    assert cal.state == "minus"
    slow, rest, _ = _slow_roll_then_arrive(40000, 5000, 1010)
    assert drive(cal, slow) == [] and cal.state == "minus"
    drive(cal, rest)
    assert cal.state == "verify" and cal._minus[0] == pytest.approx(5000, abs=1)


def test_tel_plus_phase_slow_roll_to_low_adc_does_not_settle_early_reversed_wire():
    cal = BumperCalibration(min_phase_s=1.0)
    cal.start()
    slow, rest, t_end = _slow_roll_then_arrive(20000, 5000, 0)    # tel_k<0: + tampon düşük adc
    assert drive(cal, slow) == [] and cal.state == "plus"
    drive(cal, rest)
    assert cal.state == "minus" and cal._plus[0] == pytest.approx(5000, abs=1)
    drive(cal, raw_stream(40000, t_end, t_end + 1500))
    assert cal.state == "verify" and cal._minus[0] == pytest.approx(40000, abs=1)
    assert cal._expected[0] < 0


# --- makullük: tampon ayrımı ve eğim işareti ---

def test_bench_incident_counts_rejected_and_nothing_sent_to_device():
    cal = fresh()
    cmds = run_both_sides(cal, adc_plus=50164.75, adc_minus=50960.0)
    assert cal.state == "failed" and "tampon" in cal.error
    assert "mm" in cal.error
    assert not any(c[0] in ("CAL", "SAVE") for c in cmds)


def test_separation_below_threshold_rejected_above_accepted():
    low = fresh()
    cmds = run_both_sides(low, adc_plus=20000 + 6900, adc_minus=20000)
    assert low.state == "failed" and not any(c[0] == "CAL" for c in cmds)
    ok = fresh()
    cmds = run_both_sides(ok, adc_plus=20000 + 7100, adc_minus=20000)
    assert ok.state == "verify" and any(c[0] == "CAL" for c in cmds)


def test_sign_opposite_to_previous_calibration_rejected():
    cal = BumperCalibration(prev_tel_k=-0.0304)
    cmds = run_both_sides(cal)                       # yeni tel_k pozitif
    assert cal.state == "failed" and "işaret" in cal.error
    assert not any(c[0] == "CAL" for c in cmds)


def test_same_sign_as_previous_accepted_and_no_previous_skips_sign_check():
    same = BumperCalibration(prev_tel_k=0.0304)
    run_both_sides(same)
    assert same.state == "verify"
    none = BumperCalibration(prev_tel_k=None)
    run_both_sides(none, adc_plus=5000, adc_minus=40000)   # negatif eğim, önceki yok
    assert none.state == "verify"


# --- tel temas sallaması ---

def timeline(cal, msgs):
    """(t_ms, komut) listesi: her mesajda dönen komutlar o mesajın zamanıyla."""
    out = []
    for m in msgs:
        out.extend((m.t_ms, c) for c in cal.feed(m))
    return out


def wiggle_srv(sign, alpha=20.0, t0=3000):
    a = sign * alpha
    b = sign * (alpha - WIGGLE_DEG)
    return [(t0, ("SRV", b)), (t0 + 350, ("SRV", a)), (t0 + 700, ("SRV", b)), (t0 + 1050, ("SRV", a))]


def test_plus_dry_3s_wiggles_beam_with_exact_srv_sequence_and_timing():
    cal = fresh()
    cal.start()
    got = timeline(cal, raw_stream(0, 0, 5000))
    assert got == wiggle_srv(+1)
    assert (WIGGLE_AFTER_S, WIGGLE_DEG, WIGGLE_HOLD_S, WIGGLE_MAX) == (3.0, 3.0, 0.35, 3)


def test_progress_reports_wiggling_only_while_it_lasts():
    cal = fresh()
    cal.start()
    drive(cal, raw_stream(0, 0, 3500))
    assert cal.wiggling and "sallan" in cal.progress
    drive(cal, raw_stream(0, 3500, 4500))
    assert not cal.wiggling and cal.state == "plus"


def test_settles_with_true_value_after_wiggle_contact_returns():
    cal = fresh()
    cal.start()
    cmds = drive(cal, raw_stream(0, 0, 4060))
    t = 4060
    while cal.state == "plus":
        cmds += cal.feed(RawSample(t, 30000))
        t += 10
    assert t < 6000 and ("SRV", -20.0) in cmds
    cmds += drive(cal, raw_stream(5000, t, t + 1500))
    assert cal.state == "verify"
    tel_k, tel_b, _, _ = bumper_fit(5000, 30000, None, None)
    assert next(c for c in cmds if c[0] == "CAL")[1:3] == pytest.approx((tel_k, tel_b))


def test_wiggle_samples_do_not_count_toward_settling():
    cal = fresh()
    cal.start()
    # sallama sırasında (3000..4400) kararlı geçerli örnek gelse bile oturma yalnız sallama sonrası örneklerle
    cmds = drive(cal, raw_stream(0, 0, 3010) + raw_stream(30000, 3010, 4800))
    assert ("SRV", -20.0) not in cmds and cal.state == "plus"
    assert drive(cal, raw_stream(30000, 4800, 5000)) == [("SRV", -20.0)]


def test_minus_phase_wiggle_signs_are_symmetric():
    cal = fresh()
    cal.start()
    drive(cal, raw_stream(40000, 0, 1001))               # plus 1000'de oturur, minus başlar
    got = timeline(cal, raw_stream(0, 1010, 5100))
    assert got == wiggle_srv(-1, t0=4000)


def test_gives_up_after_wiggle_max_with_extended_timeout_and_count_in_message():
    cal = fresh()
    cal.start()
    cmds = []
    fail_t = None
    for m in raw_stream(0, 0, 40000):
        cmds += cal.feed(m)
        if cal.state == "failed":
            fail_t = m.t_ms
            break
    assert cmds.count(("SRV", 17.0)) == 6                # 3 sallama x 2 geri alma
    assert 28200 <= fail_t < 28300                       # 15 s + 3 x (4 x 0,35 + 3) s
    assert "oturmadı" in cal.error and "(3 kez sallandı)" in cal.error


def test_no_wiggle_while_wire_contact_keeps_arriving():
    cal = fresh()
    cal.start()
    msgs = [RawSample(t, 20000 if t % 2000 == 0 else 0) for t in range(0, 14000, 10)]
    cmds = drive(cal, msgs)
    assert ("SRV", 17.0) not in cmds and cal.state == "plus"


def test_no_wiggle_on_tof_source():
    cal = BumperCalibration(source="tof", clock=lambda: datetime(2026, 12, 1))
    cmds = cal.start()
    cmds += drive(cal, [Status(t, True, False, True, None, 0, False) for t in range(0, 16000, 10)])
    assert cal.state == "failed" and "kez sallandı" not in cal.error
    assert [c for c in cmds if c[0] == "SRV"] == [("SRV", -20.0), ("SRV", 0.0)]
