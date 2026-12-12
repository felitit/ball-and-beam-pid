import numpy as np
import pytest

from ballbeam.controller import U_FILTER_TAU_S

from ballbeam.fake_esp32 import END_RECOVER_DEG, BRIDGE_TEL_TICKS, FakeESP32
from ballbeam.link import LoopbackLink
from ballbeam.params import BeamParams
from ballbeam.protocol import Ack, Err, RawSample, Telemetry, parse_line

HALF = BeamParams().L / 2 * 1000  # 250 mm
REF_LIMIT = HALF - 20.0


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


def tele(pc):
    return [m for m in parsed(pc) if isinstance(m, Telemetry)]


def replies(pc):
    return [m for m in parsed(pc) if isinstance(m, (Ack, Err))]


def test_run_ref_converges_on_true_plant():
    fake, pc = make()
    send(pc, "REF,50", "RUN")
    fake.run_for(6.0)
    t = tele(pc)
    assert len(t) == 600
    assert abs(t[-1].pos_mm - 50.0) < 10.0
    assert t[-1].state == "RUN"


def test_boot_is_idle_with_zero_output():
    fake, pc = make()
    fake.run_for(0.1)
    t = tele(pc)
    assert [m.state for m in t] == ["IDLE"] * 10
    assert all(m.u_deg == 0.0 and m.ref_mm == 0.0 for m in t)


def test_sig_step_sets_reference():
    fake, pc = make()
    send(pc, "SIG,step,50,0,0", "RUN")
    fake.tick()
    msgs = parsed(pc)
    assert msgs[:2] == [Ack("SIG"), Ack("RUN")]
    assert msgs[2] == Telemetry(0, 50.0, msgs[2].pos_mm, msgs[2].u_deg, "RUN")


def test_ref_cancels_signal_and_clamps():
    fake, pc = make()
    send(pc, "SIG,step,50,0,0")
    fake.tick()
    pc.read_lines()
    send(pc, "REF,10")
    fake.tick()
    assert tele(pc)[-1].ref_mm == 10.0
    for big in ("REF,1e9", "REF,-1e9"):
        send(pc, big)
        fake.tick()
        assert abs(tele(pc)[-1].ref_mm) <= REF_LIMIT


@pytest.mark.parametrize("bad", ["GAIN,nan,0,0", "GAIN,-1,0,0", "GAIN,1,0", "GAIN,a,b,c",
                                 "GAIN,inf,0,0"])
def test_bad_gain_rejected_and_gains_unchanged(bad):
    fake, pc = make()
    ref, pc_ref = make()
    for p in (pc, pc_ref):
        send(p, "REF,30", "RUN")
    fake.run_for(0.3)
    send(pc, bad)
    fake.run_for(1.0)
    ref.run_for(1.3)
    msgs = parsed(pc)
    assert Err("bad_args") in msgs
    assert [m for m in msgs if isinstance(m, Telemetry)] == tele(pc_ref)


def test_good_gain_changes_behavior():
    fake, pc = make()
    ref, pc_ref = make()
    for p in (pc, pc_ref):
        send(p, "REF,30", "RUN")
    send(pc, "GAIN,2,0,1")
    fake.run_for(1.0)
    ref.run_for(1.0)
    msgs = parsed(pc)
    assert Ack("GAIN") in msgs
    assert [m for m in msgs if isinstance(m, Telemetry)] != tele(pc_ref)


def test_gain_ki_zero_midrun_drops_stale_integral():
    fake, pc = make()
    send(pc, "GAIN,1,5,0", "REF,30", "RUN")
    fake.run_for(0.5)
    assert fake._pid._integ != 0.0
    prev = tele(pc)[-1]
    send(pc, "GAIN,1,0,0")
    fake.tick()
    assert fake._pid._integ == 0.0
    last = tele(pc)[-1]
    # P-only: ham u = kp*(ref - pos); çıkış süzgeçten geçer (U_FILTER_TAU_S)
    raw = max(-30.0, min(30.0, 1.0 * (last.ref_mm - last.pos_mm)))
    a = 0.01 / (U_FILTER_TAU_S + 0.01)
    assert last.u_deg == pytest.approx(prev.u_deg + a * (raw - prev.u_deg))


@pytest.mark.parametrize("line", ["garbage", "", "FOO,1", "ref,5", "X" * 300,
                                  "REF," + "1" * 300, "REF,5é", "PING€"])
def test_unparsable_lines_give_unknown(line):
    fake, pc = make()
    send(pc, line)
    fake.tick()
    assert replies(pc) == [Err("unknown")]
    fake.run_for(0.1)
    assert len(tele(pc)) == 10


@pytest.mark.parametrize("line,reason", [
    ("REF", "bad_args"), ("REF,nan", "bad_args"), ("REF,1,2", "bad_args"),
    ("REF,1e999", "bad_args"), ("RUN,1", "bad_args"), ("STOP,x", "bad_args"),
    ("PING,1", "bad_args"), ("SIG,step,1,0", "bad_args"), ("SIG,tri,1,1,0", "bad_args"),
    ("SIG,sine,1,0,0", "bad_args"), ("SIG,step,nan,0,0", "bad_args"),
    ("ANG", "bad_args"), ("ANG,nan", "bad_args"), ("ANG,abc", "bad_args"),
    ("ANG,20.5", "range"), ("ANG,-21", "range"),
    ("RAW", "bad_args"), ("RAW,x", "bad_args"), ("RAW,2", "range"), ("RAW,-1", "range"),
])
def test_rejected_commands_reply_error_and_change_nothing(line, reason):
    fake, pc = make()
    send(pc, "REF,20", "RUN")
    fake.tick()
    pc.read_lines()
    send(pc, line)
    fake.tick()
    msgs = parsed(pc)
    assert msgs[0] == Err(reason)
    t = msgs[1]
    assert isinstance(t, Telemetry) and t.state == "RUN" and t.ref_mm == 20.0


def test_ping_acks():
    fake, pc = make()
    send(pc, "PING")
    fake.tick()
    assert replies(pc) == [Ack("PING")]


def test_fault_end_at_beam_end():
    fake, pc = make(x0_mm=HALF - 2.0)
    send(pc, "RUN")
    fake.run_for(0.1)
    t = tele(pc)
    # uçtan kurtarma (2026-12-02): FAULT_END'de kiriş merkeze doğru END_RECOVER_DEG eğilir (+ uçta u < 0)
    assert all(m.state == "FAULT_END" and m.u_deg == pytest.approx(-END_RECOVER_DEG) for m in t)
    fake.run_for(3.0)
    assert tele(pc)[-1].state == "RUN"                  # bilye tampondan ayrıldı, kontrol döndü


def test_fault_end_recovery_respects_ulim_and_not_in_open():
    fake, pc = make(x0_mm=-(HALF - 2.0))
    send(pc, "ULIM,3", "RUN")
    fake.run_for(0.05)
    last = tele(pc)[-1]
    assert last.state == "FAULT_END" and last.u_deg == pytest.approx(3.0)   # - uçta u > 0, ULIM ile sınırlı
    fake2, pc2 = make(x0_mm=HALF - 2.0)
    send(pc2, "ANG,0")
    fake2.run_for(0.05)
    last2 = tele(pc2)[-1]
    assert last2.state == "FAULT_END" and last2.u_deg == 0.0                 # OPEN: kurtarma yok


@pytest.mark.parametrize("ulim,beklenen", [(12, 12.0), (30, 15.0)])
def test_fault_end_recovery_is_min_of_15_and_ulim(ulim, beklenen):
    fake, pc = make(x0_mm=-(HALF - 2.0))
    send(pc, f"ULIM,{ulim}", "RUN")
    fake.run_for(0.05)
    last = tele(pc)[-1]
    assert last.state == "FAULT_END" and last.u_deg == pytest.approx(beklenen)


def test_faults_do_not_apply_in_idle():
    fake, pc = make(x0_mm=HALF - 2.0)
    fake.run_for(0.2)
    assert {m.state for m in tele(pc)} == {"IDLE"}


def test_fault_end_hysteresis():
    fake, pc = make(noise_mm=0.0)
    send(pc, "ULIM,5", "RUN")   # kurtarma eğimi 5° ile sınırlı: histerezis bandı fiziksel sürüklenmeyle aşılmasın
    fake.place_ball(HALF - 8.0)       # > L/2-10 (242 > 240): arıza
    fake.run_for(0.3)
    assert {m.state for m in tele(pc)} == {"FAULT_END"}
    fake.place_ball(HALF - 15.0)      # 235: histerezis bandı (230..240), arıza sürer
    fake.run_for(0.5)
    assert {m.state for m in tele(pc)} == {"FAULT_END"}
    fake.place_ball(HALF - 30.0)      # 220 < L/2-20: temizlenir
    fake.run_for(0.3)
    assert tele(pc)[-1].state == "RUN"


# --- FAULT_END ve tampon (R5 revizyonu: tetik L/2-10 = 240, temizleme L/2-20 = 230) ---
# Tampon yüzü ±255, bilye merkezi en çok 248,0 mm; konum gürültüsü p-p 5 mm (±2,5).
# Okumalar tick başına elle verilir (gürültüsüz plant, açık çevrim ANG,0 = kiriş yatay).

NOISE_HALF_PP = 2.5
BUFFER_MM = HALF - 2.0          # 248,0


def feed(fake, pc, readings):
    """Her tick için bilyeyi verilen konuma koyup bir tick işletir; durumları döndürür."""
    states = []
    for x in readings:
        fake.place_ball(x)
        fake.tick()
        states.append(tele(pc)[-1].state)
    return states


def noisy(center, n=300, seed=1, amp=NOISE_HALF_PP):
    """center ± amp aralığında düzgün gürültü; uç değerler her zaman dahil."""
    rng = np.random.default_rng(seed)
    r = rng.uniform(-amp, amp, n)
    r[0], r[1] = -amp, amp
    return center + r


def open_loop_fake():
    fake, pc = make(noise_mm=0.0)
    send(pc, "ANG,0")
    fake.tick()
    parsed(pc)
    return fake, pc


@pytest.mark.parametrize("sign", [1.0, -1.0])
def test_fault_end_always_trips_at_buffer_with_noise(sign):
    fake, pc = open_loop_fake()
    states = feed(fake, pc, sign * noisy(BUFFER_MM))   # okuma 245 ... 250
    assert states == ["FAULT_END"] * len(states)       # ilk tick'ten itibaren, hiç düşmez


@pytest.mark.parametrize("sign", [1.0, -1.0])
def test_fault_end_buffer_lowest_reading_trips_first_tick(sign):
    fake, pc = open_loop_fake()
    assert feed(fake, pc, [sign * (BUFFER_MM - NOISE_HALF_PP)]) == ["FAULT_END"]


@pytest.mark.parametrize("center", [230.0, 232.0])
@pytest.mark.parametrize("sign", [1.0, -1.0])
def test_fault_end_not_tripped_at_target_limit_with_noise(center, sign):
    fake, pc = open_loop_fake()
    states = feed(fake, pc, sign * noisy(center))      # en çok 234,5
    assert set(states) == {"OPEN"}


def test_fault_end_clears_below_clear_threshold_even_with_noise():
    fake, pc = open_loop_fake()
    assert feed(fake, pc, [BUFFER_MM]) == ["FAULT_END"]
    states = feed(fake, pc, noisy(225.0))              # okuma en çok 227,5 < 230
    assert states[-1] == "OPEN"
    assert "FAULT_END" not in states[10:]              # tutma süresi sonrası arıza yok


def test_fault_end_latched_in_hysteresis_band_with_noise():
    fake, pc = open_loop_fake()
    feed(fake, pc, [BUFFER_MM])
    states = feed(fake, pc, noisy(235.0, n=500))       # 232,5 ... 237,5: bant içinde
    assert set(states) == {"FAULT_END"}


def test_fault_end_no_chatter_around_trigger_threshold():
    fake, pc = open_loop_fake()
    states = feed(fake, pc, noisy(240.0, n=1000, seed=7))   # eşik etrafında 237,5 ... 242,5
    changes = sum(a != b for a, b in zip(states, states[1:]))
    assert changes <= 1                                # en çok OPEN -> FAULT_END, geri dönmez
    assert states[-1] == "FAULT_END"


def test_fault_end_no_chatter_around_clear_threshold():
    fake, pc = open_loop_fake()
    feed(fake, pc, [BUFFER_MM])
    states = feed(fake, pc, noisy(230.0, n=1000, seed=3))   # temizleme eşiği etrafında
    changes = sum(a != b for a, b in zip(states, states[1:]))
    assert changes <= 1                                # FAULT_END -> OPEN tek geçiş, geri dönüş yok
    assert states[-1] == "OPEN"


def test_no_ball_fault_hold_and_recovery_without_windup():
    # v2: temas kopması BRIDGE_TEL_TICKS tick köprülenir (tahmin), ToF karşı tamponu gösterir (geçersiz);
    # bu yüzden remove_ball'dan BRIDGE_TEL_TICKS tick sonra FAULT_NOBALL (eskiden hemen)
    fake, pc = make(noise_mm=0.0)
    send(pc, "GAIN,1,20,0.6", "REF,20", "RUN")
    fake.run_for(0.15)  # integratör birikir
    assert tele(pc)[-1].state == "RUN"
    fake.remove_ball()
    fake.run_for(0.01 * (BRIDGE_TEL_TICKS + 5))
    t = tele(pc)
    assert [m.state for m in t[-5:]] == ["FAULT_NOBALL"] * 5
    assert all(m.u_deg == 0.0 for m in t[-5:])
    last_pos = t[-1].pos_mm
    fake.run_for(0.05)
    assert all(m.pos_mm == last_pos for m in tele(pc))  # son geçerli ölçüm
    fake.place_ball(20.0)
    fake.run_for(0.2)
    t = tele(pc)
    # temizlendikten sonra 10 ardışık tick bekler: 9 tick arıza, 10. tick RUN
    assert [m.state for m in t[:9]] == ["FAULT_NOBALL"] * 9
    assert t[9].state == "RUN"
    assert abs(t[9].u_deg) < 1.0  # integratör sıfırlanmış (birikmiş olsa >>1°); 120°/s servo arızadan yavaş döner, bilye ~0,3 mm kayar


def test_disconnected_link_does_not_stop_device():
    fake, pc = make()
    send(pc, "REF,40", "RUN")
    fake.tick()
    pc.close()
    fake.run_for(5.0)  # yazmalar sessizce düşer, istisna yok
    assert not pc.connected


def test_silent_link_1000_ticks():
    fake, pc = make()
    send(pc, "REF,40", "RUN")
    fake.run_for(10.0)
    t = tele(pc)
    assert len(t) == 1000
    assert t[-1].state == "RUN" and abs(t[-1].pos_mm - t[-1].ref_mm) < 10.0


def test_raw_mode_adc_monotone_in_position():
    # v2: ADS1115 benzeri 16 bit sayım: 32768 + 28,03*(x+250), 0..65535 (eski 0..4095 modeli kalktı)
    xs = [-240.0, -120.0, -10.0, 0.0, 10.0, 120.0, 240.0]
    adcs = []
    for x in xs:
        fake, pc = make(x0_mm=x, noise_mm=0.0)
        send(pc, "RAW,1")
        fake.run_for(0.05)
        lines = [m for m in parsed(pc) if isinstance(m, RawSample)]
        assert len(lines) >= 4
        assert all(0 <= m.adc <= 65535 for m in lines)
        adcs.append(lines[0].adc)
    assert adcs == sorted(adcs) and len(set(adcs)) == len(adcs)
    assert abs(adcs[3] - (32768 + 28.03 * 250.0)) <= 1.0


def test_raw_mode_switch_and_control_continues():
    fake, pc = make()
    send(pc, "REF,30", "RUN", "RAW,1")
    fake.run_for(0.5)
    msgs = parsed(pc)
    assert all(not isinstance(m, Telemetry) for m in msgs)
    assert sum(isinstance(m, RawSample) for m in msgs) == 50
    send(pc, "RAW,0")
    fake.run_for(5.0)
    t = tele(pc)
    assert t[-1].state == "RUN" and abs(t[-1].pos_mm - 30.0) < 10.0  # döngü durmadı


def test_raw_with_no_ball_is_zero():
    fake, pc = make()
    send(pc, "RAW,1")
    fake.remove_ball()
    fake.run_for(0.05)
    assert all(m.adc == 0 for m in parsed(pc) if isinstance(m, RawSample))


def test_raw_still_reports_faults_via_control():
    fake, pc = make(x0_mm=HALF - 2.0)
    send(pc, "RUN", "RAW,1")
    fake.run_for(0.1)
    send(pc, "RAW,0")
    fake.tick()
    assert tele(pc)[-1].state == "FAULT_END"


def test_ang_open_loop_and_range():
    fake, pc = make()
    send(pc, "ANG,5")
    fake.run_for(0.1)
    t = tele(pc)
    assert t[-1].state == "OPEN" and abs(t[-1].u_deg - 5.0) < 1e-9
    send(pc, "ANG,50")
    fake.tick()
    msgs = parsed(pc)
    assert msgs[0] == Err("range")
    assert msgs[1].state == "OPEN" and abs(msgs[1].u_deg - 5.0) < 1e-9


def test_ang_range_error_reply_and_state_unchanged():
    fake, pc = make()
    send(pc, "ANG,50")
    fake.tick()
    assert replies(pc) == [Err("range")]
    fake.tick()
    assert tele(pc)[-1].state == "IDLE"


def test_rate_limit_slows_servo():
    def travel(rate):
        fake, pc = make(rate_limit_deg_s=rate, noise_mm=0.0)
        send(pc, "ANG,10")
        fake.run_for(0.3)
        return tele(pc)[-1].pos_mm
    assert travel(20.0) < travel(300.0)


def test_stop_returns_to_idle_and_cancels_signal():
    fake, pc = make()
    send(pc, "SIG,step,50,0,0", "RUN")
    fake.run_for(0.3)
    send(pc, "STOP")
    fake.run_for(0.1)
    t = tele(pc)
    assert t[-1].state == "IDLE" and t[-1].u_deg == 0.0
    assert t[-1].ref_mm == 0.0  # sinyal iptal, statik ref başlangıç değeri
    send(pc, "RUN")
    fake.tick()
    assert tele(pc)[-1].state == "RUN"


def test_all_lines_parse_and_time_increases_by_10():
    fake, pc = make()
    send(pc, "SIG,sine,60,0.5,0", "RUN")
    fake.run_for(3.0)
    send(pc, "STOP", "ANG,5", "RAW,1")
    fake.run_for(0.5)
    send(pc, "RAW,0", "RUN", "ANG,-9")
    fake.run_for(0.5)
    msgs = parsed(pc)
    ts = [m.t_ms for m in msgs if isinstance(m, (Telemetry, RawSample))]
    assert ts[0] == 0
    assert all(b - a == 10 for a, b in zip(ts, ts[1:]))
    assert all(abs(m.u_deg) <= 30.0 for m in msgs if isinstance(m, Telemetry))


def test_t_ms_wraps_at_uint32():
    fake, pc = make()
    fake._tick_count = (2**32) // 10 - 2
    fake.run_for(0.05)
    ts = [m.t_ms for m in tele(pc)]
    assert ts[0] == ((2**32) // 10 - 2) * 10
    assert ts[-1] == (((2**32) // 10 + 2) * 10) % 2**32
    assert all(0 <= t < 2**32 for t in ts)


def test_same_seed_is_deterministic_and_seed_matters():
    def run(seed):
        fake, pc = make(seed=seed)
        send(pc, "REF,30", "RUN")
        fake.run_for(1.0)
        return pc.read_lines()
    assert run(1) == run(1)
    assert run(1) != run(2)


def test_plant_differs_from_model_default():
    # aynı komutlar, farklı plant parametreleri -> farklı yanıt
    a, pa = make()
    b, pb = make(true_params=BeamParams())
    for p in (pa, pb):
        send(p, "REF,50", "RUN")
    a.run_for(2.0)
    b.run_for(2.0)
    assert tele(pa)[-1].pos_mm != tele(pb)[-1].pos_mm


def test_ref_limit_follows_true_params_length():
    fake, pc = make(true_params=BeamParams(m=0.0113, r=0.007, k_s=0.14, tau=0.06, L=0.4))
    send(pc, "REF,1e9")
    fake.tick()
    pc.read_lines()
    fake.tick()
    assert tele(pc)[-1].ref_mm == pytest.approx(200.0 - 20.0)


@pytest.mark.parametrize("deg", [15.0, -20.0, 20.0])
def test_ang_accepts_up_to_20_degrees(deg):
    fake, pc = make()
    send(pc, f"ANG,{deg}")
    fake.tick()
    msgs = parsed(pc)
    assert msgs[0] == Ack("ANG")
    assert msgs[1].state == "OPEN" and msgs[1].u_deg == deg
