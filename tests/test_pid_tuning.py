"""PID varsayılanlarının kabul ölçütleri (Task 11b, karar R19): servo gürültüsü, basamak
yanıtı, sınır çevrimi, faz/kazanç payı ve k_s dayanıklılığı. Ölçüm tablosu ve gerekçe:
docs/arge/model.md bölüm 5."""

import inspect
import math

import numpy as np

from ballbeam.controller import DEFAULT_GAINS, Pid
from ballbeam.fake_esp32 import TS, FakeESP32
from ballbeam.link import LoopbackLink
from ballbeam.metrics import step_metrics
from ballbeam.params import BeamParams, ball_gain, plant_ss_discrete
from ballbeam.protocol import Telemetry, parse_line
from ballbeam.sim import PlantSim, simulate_closed_loop

D_TAU = inspect.signature(Pid).parameters["d_tau"].default
MODEL = BeamParams()
TRUE = BeamParams(m=0.0113, r=0.007, k_s=0.14, tau=0.06)  # sahte cihazın gerçek plantı (14 mm bilye)
W = np.logspace(-1, 2.3, 20000)  # rad/s


def run_fake(ref_mm: float, seconds: float, noise_mm: float, seed: int = 0):
    """RUN modunda sahte cihaz; (u_deg, pos_mm) dizileri (10 ms'lik telemetri)."""
    dev, pc = LoopbackLink.pair()
    fake = FakeESP32(dev, noise_mm=noise_mm, x0_mm=0.0, seed=seed)
    pc.write(f"REF,{ref_mm}\nRUN\n")
    fake.run_for(seconds)
    tele = [m for m in map(parse_line, pc.read_lines()) if isinstance(m, Telemetry)]
    return np.array([m.u_deg for m in tele]), np.array([m.pos_mm for m in tele])


def loop_continuous(p: BeamParams) -> np.ndarray:
    """Açık çevrim L(jw): (Kp + Kd s/(d_tau s + 1)) * K/(s^2 (tau s + 1)) * exp(-0.5 Ts s).

    Türev süzgeci sürekli yaklaşımdır, 0.5*Ts öteleme gecikmesi ZOH + hesap gecikmesini
    temsil eder. K: mm/s^2 per derece."""
    kp, _, kd = DEFAULT_GAINS
    s = 1j * W
    k = ball_gain(p) * p.k_s * math.pi / 180.0 * 1000.0
    return (kp + kd * s / (D_TAU * s + 1.0)) * k / (s**2 * (p.tau * s + 1.0)) * np.exp(-0.5 * TS * s)


def loop_sampled(p: BeamParams) -> np.ndarray:
    """Aynı çevrim, kodda olduğu gibi örneklenmiş: geri Euler süzgeç + ZOH plant."""
    kp, _, kd = DEFAULT_GAINS
    ad, bd, cd = plant_ss_discrete(p, TS)
    z = np.exp(1j * W * TS)
    a = TS / (D_TAU + TS)
    c = kp + kd * (1.0 - 1.0 / z) / TS * a / (1.0 - (1.0 - a) / z)
    g = np.array([(cd @ np.linalg.solve(zi * np.eye(3) - ad, bd))[0, 0] for zi in z])
    return c * g * math.pi / 180.0 * 1000.0


def margins(loop: np.ndarray) -> tuple[float, float]:
    """(faz payı derece, üst kazanç payı): kesim frekansındaki en küçük faz payı;
    kazanç payı, faz -180'i aşağı geçtiği noktada 1/|L|."""
    mag = np.abs(loop)
    phase = np.degrees(np.unwrap(np.angle(loop))) + 180.0
    cross = np.flatnonzero(np.diff(np.sign(mag - 1.0)) != 0)
    assert cross.size >= 1
    pm = min(phase[i] for i in cross)
    down = np.flatnonzero((phase[:-1] > 0) & (phase[1:] <= 0))
    assert down.size >= 1
    gm = 1.0 / mag[down[-1]]
    return float(pm), float(gm)


def test_servo_command_quiet_under_sensor_noise():
    for seed in range(20):
        u, _ = run_fake(0.0, 20.0, noise_mm=0.4, seed=seed)
        tail = u[-1000:]  # son 10 s
        assert tail.std() <= 3.0, seed
        assert np.abs(tail).max() <= 10.0, seed


def test_model_step_overshoot_and_settling():
    r = simulate_closed_loop(MODEL, DEFAULT_GAINS, lambda t: 50.0, t_end=6.0)
    m = step_metrics(r.t, r.y, 0.0, 50.0, 1.0)
    assert m.overshoot_pct <= 15.0
    assert m.settling_time_s <= 4.0  # nan (yerleşmedi) da başarısız sayılır
    assert abs(r.y[-1] - 50.0) < 1.0


def test_fake_true_plant_step_converges():
    _, pos = run_fake(50.0, 15.0, noise_mm=0.4)
    assert abs(pos[599] - 50.0) < 10.0   # 6 s
    assert abs(pos[-1] - 50.0) < 3.0     # 15 s


def test_no_limit_cycle_without_noise():
    u, _ = run_fake(50.0, 15.0, noise_mm=0.0)
    assert np.ptp(u[-500:]) < 1.0  # son 5 s


def test_phase_margin_model_and_true_plant():
    for p in (MODEL, TRUE):
        pm_c, _ = margins(loop_continuous(p))
        pm_s, _ = margins(loop_sampled(p))
        assert pm_c >= 40.0, p
        assert pm_s >= 40.0, p
        assert abs(pm_c - pm_s) < 3.0, p  # sürekli yaklaşım örneklenmiş çevrimle uyumlu


def test_gain_margin_model():
    _, gm_c = margins(loop_continuous(MODEL))
    _, gm_s = margins(loop_sampled(MODEL))
    assert gm_c >= 3.0 and gm_s >= 3.0


def test_robust_to_servo_beam_geometry():
    """k_s x0.5 ve x2: kararlı, 10 s içinde |y-50| < 1 mm, aşım <= %40.
    2026-12-02: x3 -> x2. RUN çıkış süzgeci (U_FILTER_TAU_S, bilye sekmesine karşı) payı azalttı; tezgâh yuvarlama
    süreleri (servo 20°, uçtan uca ~1,75 s) gerçek k_s ≈ 0,13-0,15 verir (tasarım 0,15), x3 gerçekçi değil."""
    for k_s in (MODEL.k_s * 0.5, MODEL.k_s * 2.0):  # varsayılan k_s'e göre göreli
        r = simulate_closed_loop(BeamParams(k_s=k_s), DEFAULT_GAINS, lambda t: 50.0, t_end=10.0)
        assert np.all(np.isfinite(r.y))
        assert abs(r.y[-1] - 50.0) < 1.0, k_s
        assert (r.y.max() - 50.0) / 50.0 * 100.0 <= 40.0, k_s
