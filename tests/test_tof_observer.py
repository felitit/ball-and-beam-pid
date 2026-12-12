"""ToF/füzyon gözlemleyicisi (ballbeam/observer.py) ve sim ölçütleri. Gerekçe: docs/arge/model.md "ToF bölgesi".

Ölçütler (sahte plant k_s 0,14 / τ 0,06 ve model k_s 0,15; ToF σ 2,5 mm, 30 Hz, ~1 örnek gecikme):
faz payı >= 40°, kazanç payı >= 3, std(u) <= 3° (20 tohum en kötü), 20 mm basamak/sinüs ToF bölgesinden çıkmaz,
k_s x0,7...x1,5 ve τ 0,04...0,08 dayanıklılık.
"""

import importlib.util
from pathlib import Path

import numpy as np
import pytest

from ballbeam.controller import DEFAULT_GAINS, FUSION_GAINS, FUSION_OBSERVER, TOF_GAINS, TOF_OBSERVER, tof_zone_ref_limits
from ballbeam.observer import TOF_USED, WIRE_USED, TofObserver, contact_sequence, plant_discrete_mm_deg
from ballbeam.params import BeamParams
from ballbeam.sim import TofSensor, simulate_closed_loop, simulate_observer_loop
from ballbeam.tof_analysis import loop_margins, monodromy_stable

MODEL = BeamParams(k_s=0.15, tau=0.06)
TRUE = BeamParams(m=0.0113, r=0.007, k_s=0.14, tau=0.06)
ZONE_MIN, ZONE_MAX = -245.0, -175.0     # ToF bölgesi (kalibre mm); ref [-235, -185]


def settle_time(y, ref, tol=3.0, ts=0.01, t0=0.0):
    for k in range(int(t0 / ts), len(y)):
        if np.all(np.abs(y[k:] - ref) < tol):
            return k * ts - t0
    return float("inf")


def zone_run(gains, ref_fn, t_end, x0=-210.0, p=TRUE, seed=0, sigma=2.5, model=TOF_OBSERVER, wall=True, **kw):
    sensor = TofSensor(0.01, sigma_mm=sigma, seed=seed)
    return simulate_observer_loop(p, gains, model, ref_fn, t_end, sensor, x0_mm=x0, seed=seed, tof_wall=wall, **kw)


# --- gözlemleyici birim davranışı ---

def test_first_sample_initializes_state_and_delay_chain():
    obs = TofObserver(TOF_OBSERVER)
    assert not obs.initialized
    assert obs.correct(y_tof=-200.0) == TOF_USED
    assert (obs.x, obs.v) == (-200.0, 0.0) and obs.initialized


def test_static_ball_estimate_converges_to_measurement_with_zero_velocity():
    obs = TofObserver(TOF_OBSERVER)
    for k in range(300):
        obs.correct(y_tof=-190.0 if k % 3 == 0 else None)
        obs.advance(0.0)
    assert obs.x == pytest.approx(-190.0, abs=1e-6) and obs.v == pytest.approx(0.0, abs=1e-6)


def test_ramp_is_tracked_without_the_measurement_delay():
    """Gecikmeli (3 tick) gürültüsüz ToF ile sabit hızda giden bilye: x̂ gerçek konuma oturur (gecikme telafisi)."""
    obs = TofObserver(TOF_OBSERVER)
    v_true = 20.0                                        # mm/s

    def x_true(k):
        return -200.0 + v_true * 0.01 * k

    err = 0.0
    for k in range(600):
        obs.correct(y_tof=x_true(k - 3) if k % 3 == 0 else None)
        err = obs.x - x_true(k)
        obs.advance(0.0)
    assert abs(err) < 0.5
    assert obs.v == pytest.approx(v_true, rel=0.05)


def test_advance_applies_servo_rate_limit_and_u_clamp():
    obs = TofObserver(TOF_OBSERVER)
    obs.correct(y_tof=0.0)
    obs.advance(100.0)                                   # ±30° kırpılır, hız sınırı 1,2°/tick
    _, bd = plant_discrete_mm_deg(MODEL)
    assert obs.phi == pytest.approx(bd[2] * 1.2, rel=1e-4)


def test_tof_innovation_beyond_gate_reinitializes_on_measurement():
    obs = TofObserver(TOF_OBSERVER)
    obs.correct(y_tof=-200.0)
    obs.correct(y_tof=-100.0)                            # 100 mm sıçrama: bilye yerleşti/alındı
    assert obs.x == -100.0 and obs.v == 0.0


def test_wire_innovation_gate_rejects_half_contact_spikes_then_reacquires():
    obs = TofObserver(FUSION_OBSERVER)
    assert [obs.correct(y_wire=-100.0) for _ in range(2)] == [0, WIRE_USED]   # ToF yokken 2 tutarlı tel örneği başlatır
    for _ in range(9):
        assert obs.correct(y_wire=-140.0) == 0           # -40 mm: yarı temas (aşağı), reddedilir
        obs.advance(0.0)
    assert abs(obs.x + 100.0) < 1.0
    # 10. ardışık red: geçmişte (WIRE_HIST=15) eski -100 örnekleri hâlâ en yüksek tutarlı ikili; tahmin onlara oturur
    assert obs.correct(y_wire=-140.0) == WIRE_USED and obs.x == -100.0
    obs.advance(0.0)
    for _ in range(9):
        assert obs.correct(y_wire=-140.0) == 0
        obs.advance(0.0)
    assert obs.correct(y_wire=-140.0) == WIRE_USED       # eski örnekler geçmişten düştü: kalıcı kayma tele yeniden kurulur
    assert obs.x == -140.0


@pytest.mark.parametrize("offset_mm,accepted", [(-9.0, False), (-7.0, True), (49.0, True), (51.0, False)])
def test_wire_gate_is_asymmetric_up_50_down_8(offset_mm, accepted):
    """Dirençli temas A0'ı yalnız aşağı çeker (tel_k > 0): -8 mm'den fazla çöken örnekler reddedilir, +50 mm'ye kadar yukarısı kabul."""
    obs = TofObserver(FUSION_OBSERVER)
    for _ in range(2):
        obs.correct(y_wire=-100.0)
    assert obs.initialized and obs.x == -100.0
    used = obs.correct(y_wire=-100.0 + offset_mm)
    assert used == (WIRE_USED if accepted else 0)
    assert (abs(obs.x + 100.0) > 0.1) == accepted


def _wire_obs(at=-100.0):
    obs = TofObserver(FUSION_OBSERVER)
    for _ in range(2):
        obs.correct(y_wire=at)
    assert obs.initialized and obs.x == at
    return obs


@pytest.mark.parametrize("offset_mm,accepted", [(-8.0, True), (0.0, True), (50.0, True), (-8.01, False), (50.01, False)])
def test_wire_gate_boundaries_are_inclusive(offset_mm, accepted):
    obs = _wire_obs()
    assert obs.correct(y_wire=-100.0 + offset_mm) == (WIRE_USED if accepted else 0)


@pytest.mark.parametrize("adc_dir_mm,accepted", [(-9.0, False), (-8.0, True), (-7.0, True), (0.0, True), (49.0, True),
                                                 (50.0, True), (50.01, False), (51.0, False)])
def test_wire_gate_is_applied_in_adc_direction_when_tel_k_is_negative(adc_dir_mm, accepted):
    """tel_k < 0: dusuk ADC = yuksek mm; direncli temas ADC'yi asagi ceker, yani mm yukari. Kapi ADC yonunde: iw = x_hat - y_wire."""
    obs = _wire_obs()
    assert obs.correct(y_wire=-100.0 - adc_dir_mm, wire_inv=True) == (WIRE_USED if accepted else 0)


@pytest.mark.parametrize("inv", [False, True])
def test_ten_consecutive_down_rejects_reacquire_to_the_wire(inv):
    """Asagi (ADC dusuk) yonde kapiyi hafifce asan tutarli ornekler: 9 red x_hat'i korur; kalici kayma (eski ornekler
    gecmisten dusunce) tele yeniden kurulur."""
    sign = -1.0 if inv else 1.0
    obs = _wire_obs()
    y = -100.0 - 12.0 * sign      # ADC yonunde 12 mm asagi (kapi 8 mm)
    for _ in range(9):
        assert obs.correct(y_wire=y, wire_inv=inv) == 0
        obs.advance(0.0)
    assert abs(obs.x + 100.0) < 1.0
    assert obs.correct(y_wire=y, wire_inv=inv) == WIRE_USED and obs.x == -100.0   # gecmiste eski ornekler en yuksek tutarli ikili
    obs.advance(0.0)
    for _ in range(9):
        assert obs.correct(y_wire=y, wire_inv=inv) == 0
        obs.advance(0.0)
    assert obs.correct(y_wire=y, wire_inv=inv) == WIRE_USED
    assert obs.x == y


def test_inverted_consistent_pair_in_adc_up_direction_reacquires_immediately():
    """tel_k < 0: ADC yonunde YUKARI (mm asagi, >50 mm) tutarli ikili kesin kanit; en yuksek ADC'li (en kucuk mm) ikili aranir."""
    obs = _wire_obs()
    assert [obs.correct(y_wire=-160.0, wire_inv=True) for _ in range(2)] == [0, WIRE_USED]
    assert obs.x == -160.0


def test_inverted_down_scatter_does_not_reacquire_to_a_single_high_mm_sample():
    obs = _wire_obs()
    for y in (-60.0, -250.0, -40.0, -200.0):     # mm yuksek = ADC dusuk = bozuk; ADC-yukari uclu yok
        obs.correct(y_wire=y, wire_inv=True)
    assert obs.x == -100.0


def test_wire_spike_run_shorter_than_reacquire_is_ignored():
    obs = TofObserver(FUSION_OBSERVER)
    for _ in range(3):
        obs.correct(y_wire=-100.0)
    for y in (-140.0, -140.0, -100.0, -140.0):
        obs.correct(y_wire=y)
        obs.advance(0.0)
    assert abs(obs.x + 100.0) < 1.0


def test_tof_only_model_ignores_wire():
    obs = TofObserver(TOF_OBSERVER)
    assert obs.correct(y_wire=-100.0) == 0 and not obs.initialized


def test_contact_sequence_fraction_and_gap_lengths():
    seq = contact_sequence(200000, 0.7, mean_gap=10.0, seed=1)
    assert seq.mean() == pytest.approx(0.7, abs=0.03)
    edges = np.flatnonzero(np.diff(seq.astype(int)) != 0)
    gaps = [b - a for a, b, s in zip(edges, edges[1:], seq[edges + 1]) if not s]
    assert np.mean(gaps) == pytest.approx(10.0, rel=0.1)
    assert contact_sequence(50, 1.0).all() and not contact_sequence(50, 0.0).any()


def test_stored_constants_match_a_fresh_design():
    path = Path(__file__).resolve().parent.parent / "tools" / "design_tof_observer.py"
    spec = importlib.util.spec_from_file_location("design_tof", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    fresh = mod.compute()
    assert np.allclose(TOF_OBSERVER.gain, fresh["tof"], atol=1e-5)
    assert np.allclose(FUSION_OBSERVER.gain_wire, fresh["wire"], atol=1e-5)
    assert np.allclose(FUSION_OBSERVER.gain_both, fresh["both"], atol=1e-5)
    assert np.allclose(TOF_OBSERVER.ad, fresh["ad"], atol=1e-6)


# --- marjin analizi doğrulaması ---

def test_delay_margin_agrees_with_phase_margin():
    m = loop_margins(TRUE, TOF_OBSERVER, TOF_GAINS, 3, 3)
    ticks = 0
    while monodromy_stable(TRUE, TOF_OBSERVER, TOF_GAINS, 3, 3, 1.0, ticks + 1):
        ticks += 1
    delay_phase_deg = np.degrees(m.crossover_rad_s * 0.01 * (ticks + 0.5))
    assert delay_phase_deg == pytest.approx(m.phase_deg, rel=0.25)


def test_gain_margin_matches_time_domain_divergence():
    m = loop_margins(TRUE, TOF_OBSERVER, (TOF_GAINS[0], 0.0, TOF_GAINS[2]), 3, 3)
    grown = []
    for scale in (0.9, 1.1):
        p = BeamParams(m=0.0113, r=0.007, k_s=0.14 * m.gain_up * scale, tau=0.06)
        r = zone_run((TOF_GAINS[0], 0.0, TOF_GAINS[2]), lambda t: 0.0, 12, x0=-5.0, p=p, sigma=0.0, wall=False)
        grown.append(np.abs(r.y[-100:]).max())
    assert grown[0] < 5.0          # 0,9 x sınır: sönümlenir
    assert grown[1] > 20.0         # 1,1 x sınır: büyür (doyma sınırlar)


# --- ToF bölgesi (SRC,1) ölçütleri ---

@pytest.mark.parametrize("plant_delay,min_gain_margin", [(1, 3.0), (2, 3.0), (3, 3.0), (4, 2.8)])
def test_tof_loop_margins(plant_delay, min_gain_margin):
    """Gözlemleyici gecikme modeli 3 tick; gerçek ölçüm gecikmesi 1-3 tick'te payların tamamı, +1 tick sapmada
    (4) kazanç payı >= 2,8."""
    for p in (MODEL, TRUE):
        m = loop_margins(p, TOF_OBSERVER, TOF_GAINS, 3, plant_delay)
        assert m.phase_deg >= 40.0 and m.gain_up >= min_gain_margin, (p, m)


def test_tof_command_quiet_under_noise_20_seeds_sigma_2_5_and_3():
    for sigma in (2.5, 3.0):
        worst = max(zone_run(TOF_GAINS, lambda t: -210.0, 20, seed=s, sigma=sigma).u[-1000:].std() for s in range(20))
        assert worst <= 3.0, sigma


def test_tof_20mm_step_settles_without_leaving_zone():
    r = zone_run(TOF_GAINS, lambda t: -205.0 if t > 0.5 else -225.0, 8, x0=-225.0)
    assert r.y.max() < -205.0 + 6.0 and r.y.min() > ZONE_MIN
    assert settle_time(r.y, -205.0, t0=0.5) <= 3.0


def test_tof_sine_15mm_02hz_stays_inside_zone():
    r = zone_run(TOF_GAINS, lambda t: -210.0 + 15.0 * np.sin(2 * np.pi * 0.2 * t), 25)
    assert r.y[300:].max() < ZONE_MAX and r.y[300:].min() > ZONE_MIN
    assert np.abs(r.xhat[300:] - r.y[300:]).max() < 6.0


def test_tof_disturbance_pulse_recovers_in_zone():
    r = zone_run(TOF_GAINS, lambda t: -210.0, 10, disturbance_deg=lambda t: 3.0 if 3.0 <= t < 3.2 else 0.0)
    assert np.abs(r.y + 210.0).max() < 8.0 and r.y.max() < ZONE_MAX
    assert settle_time(r.y[300:], -210.0, t0=0.0) <= 3.5


@pytest.mark.parametrize("ks_scale", [0.7, 1.0, 1.5])
@pytest.mark.parametrize("tau", [0.04, 0.06, 0.08])
def test_tof_step_robust_to_ks_and_tau(ks_scale, tau):
    p = BeamParams(m=0.0113, r=0.007, k_s=0.15 * ks_scale, tau=tau)
    r = zone_run(TOF_GAINS, lambda t: 50.0, 12, x0=0.0, p=p, wall=False)
    assert (r.y.max() - 50.0) / 50.0 <= 0.20
    assert settle_time(r.y, 50.0) <= 10.0             # köşelerde (ks x1,5 + tau 0,08) yavaşlar; nominal <= 3 s (bölge basamağı)


def test_tof_observer_loop_settles_much_faster_than_old_pid():
    old_step = simulate_closed_loop(TRUE, (0.04, 0.0, 0.06), lambda t: 50.0, 20.0,
                                    sensor=TofSensor(0.01, sigma_mm=2.5, seed=3))
    new_step = zone_run(TOF_GAINS, lambda t: 50.0, 20, x0=0.0, seed=3, wall=False)
    assert settle_time(new_step.y, 50.0) < 0.5 * settle_time(old_step.y, 50.0)


def test_mild_stiction_residual_error_is_removed_by_small_integral():
    stic = (1.0, 0.5)
    no_i = zone_run((TOF_GAINS[0], 0.0, TOF_GAINS[2]), lambda t: -200.0, 30, stiction_deg=stic)
    with_i = zone_run(TOF_GAINS, lambda t: -200.0, 30, stiction_deg=stic)
    assert abs(with_i.y[-500:].mean() + 200.0) < abs(no_i.y[-500:].mean() + 200.0)
    assert np.abs(with_i.y[-500:] + 200.0).max() < 3.0


def test_tof_no_limit_cycle_without_noise():
    r = zone_run(TOF_GAINS, lambda t: -205.0, 20, sigma=0.0)
    assert np.ptp(r.u[-500:]) < 0.1 and np.ptp(r.y[-500:]) < 0.1


# --- füzyon (SRC,2, ikincil) ---

def test_fusion_margins_wire_only_and_tof_only_fallback():
    for p in (MODEL, TRUE):
        wire = loop_margins(p, FUSION_OBSERVER, FUSION_GAINS, 3, 3, wire=True, tof=False)
        both = loop_margins(p, FUSION_OBSERVER, FUSION_GAINS, 3, 3, wire=True)
        tof_only = loop_margins(p, FUSION_OBSERVER, FUSION_GAINS, 3, 3)
        assert wire.phase_deg >= 40.0 and wire.gain_up >= 3.0
        assert both.phase_deg >= 40.0 and both.gain_up >= 3.0
        assert tof_only.phase_deg >= 40.0 and tof_only.gain_up >= 2.5      # tel hiç yoksa ToF düşüşü


@pytest.mark.parametrize("contact,gap", [(0.3, 10), (0.5, 30), (0.7, 10), (0.95, 2), (1.0, 1)])
def test_fusion_quiet_and_better_than_tof_only(contact, gap):
    tof_only = max(zone_run(TOF_GAINS, lambda t: 0.0, 20, x0=0.0, seed=s, wall=False).y[-1000:].std() for s in range(6))
    runs = [zone_run(FUSION_GAINS, lambda t: 0.0, 20, x0=0.0, seed=s, model=FUSION_OBSERVER,
                     wire_contact=contact, wire_gap_ticks=gap) for s in range(6)]
    assert max(r.y[-1000:].std() for r in runs) < tof_only
    assert max(r.u[-1000:].std() for r in runs) <= 3.0


@pytest.mark.parametrize("gap_ticks", [5, 20, 30, 50])
def test_fusion_bridges_wire_dropout_with_model_prediction(gap_ticks):
    mask = np.ones(1001, dtype=bool)
    mask[50:50 + gap_ticks] = False                      # 50 mm basamak hareketinin ortasında kopma
    r = zone_run(FUSION_GAINS, lambda t: 50.0, 10, x0=0.0, model=FUSION_OBSERVER, contact_mask=mask)
    assert np.abs(r.xhat - r.y)[50:50 + gap_ticks + 20].max() < 2.0
    assert (r.y.max() - 50.0) / 50.0 <= 0.2
    assert settle_time(r.y, 50.0) <= 5.0


# --- SRC,1 hedef araligi kalibrasyondan turetilir ---

def test_zone_ref_limits_follow_calibration_and_degenerate_window_collapses_to_lo():
    assert tof_zone_ref_limits(1.0, -278.0, 230.0) == (-230.0, -188.0)      # sahte kalibrasyon: esik x = -178
    assert tof_zone_ref_limits(1.0, -313.0, 230.0) == (-230.0, -223.0)      # tezgah: tampon ~65 mm, esik x = -213
    lo, hi = tof_zone_ref_limits(1.0, -330.0, 230.0)                        # bolge cok dar: hi < lo -> lo
    assert lo == hi == -230.0
    assert tof_zone_ref_limits(-1.0, 278.0, 230.0) == (188.0, 230.0)        # ToF + uctaysa ayna


def test_fusion_observer_with_gui_default_gains_in_src2_margin_report():
    """GUI SRC,2'de DEFAULT_GAINS gonderir (FUSION_GAINS degil): bu kazanclarla payi raporla, kararsiz olmasin."""
    m = loop_margins(TRUE, FUSION_OBSERVER, DEFAULT_GAINS, 3, 3, wire=True, tof=False)
    assert m.gain_up > 1.0                        # tel var: kararli (payi model.md'de raporlanir)


def test_wire_init_needs_two_consistent_samples_scattered_never_init():
    """Tezgâh 2026-12-02: dirençli temas örnekleri gerçeğin altına saçılır; tek örneğe kurulmak sahte konum verir."""
    obs = TofObserver(FUSION_OBSERVER)
    for y in (-240.0, -35.0, -180.0, -90.0, -120.0, -200.0):
        assert obs.correct(y_wire=y) == 0
    assert not obs.initialized
    assert obs.correct(y_wire=2.0) == 0                   # en yüksek ikili (2, -35) 25 mm'den yayık
    assert obs.correct(y_wire=-3.0) == WIRE_USED and obs.x == pytest.approx(-3.0)   # en yüksek ikili (2, -3): yayılım 5 mm


def test_wire_reacquire_below_waits_for_rejections_and_consensus():
    obs = TofObserver(FUSION_OBSERVER)
    for _ in range(2):
        obs.correct(y_wire=0.0)
    for y in (-240.0, -150.0, -120.0, -200.0, -60.0, -90.0, -180.0, -30.0, -200.0, -130.0, -240.0, -170.0):
        obs.correct(y_wire=y)
        obs.advance(0.0)
    assert abs(obs.x) < 1.0                               # hep aşağıda ve tutarsız: yeniden kurulmaz
    for _ in range(40):                                   # tutarlı -60: eski 0 örnekleri geçmişten düşene dek tahmin korunur
        if obs.correct(y_wire=-60.0) == WIRE_USED and abs(obs.x + 60.0) < 1e-6:
            break
        assert abs(obs.x) < 1.0
        obs.advance(0.0)
    assert obs.x == pytest.approx(-60.0)


def test_wire_consistent_samples_above_estimate_reacquire_immediately():
    """Dirençli temas okumayı yalnız aşağı çeker: tahminin üstünde tutarlı örnek = bilye gerçekten orada (tezgâh: x̂ 0, bilye +195)."""
    obs = TofObserver(FUSION_OBSERVER)
    for _ in range(2):
        obs.correct(y_wire=0.0)
    used = [obs.correct(y_wire=y) for y in (195.0, -200.0, 199.0)]
    assert used == [0, 0, WIRE_USED] and obs.x == pytest.approx(195.0)   # en yüksek ikili (199, 195): alttaki medyan
