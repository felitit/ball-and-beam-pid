"""ToF bolgesi modu (protokol v2.1, SRC,1) varsayilaninin sahte cihazla kabul olcutleri.
Gozlemleyici + PD secimi ve sim olcutleri: tests/test_tof_observer.py; gerekce: docs/arge/model.md "ToF bolgesi".

Burada: olcum modeli (TofSensor) ve ayni gozlemleyicinin sahte cihaz icinde (ToF ~30 Hz, 2 tick gecikme, sigma 3 mm,
bolge disinda ~114 mm duvar) kapali cevrim davranisi. Olcutler GERCEK konum (fake._plant) uzerinden olculur;
T satirindaki pos_mm gozlemleyici tahminidir.
"""

import numpy as np
import pytest

from ballbeam.controller import DEFAULT_GAINS, TOF_GAINS
from ballbeam.fake_esp32 import FakeESP32
from ballbeam.link import LoopbackLink
from ballbeam.protocol import Telemetry, parse_line
from ballbeam.sim import TofSensor

TOF_PERIOD_S = 0.033
TOF_NVS = {"trim_us": 0.0, "direction": 1, "cal": (0.0, 0.0, 1.0, -278.0), "src": 1}
ZONE_MIN, ZONE_MAX = -245.0, -175.0


def run_fake(ref_mm, seconds, tof_noise_mm, seed=0, x0=-210.0, level_offset_deg=0.0, noise_mm=0.4):
    """(u, x^, gercek x) dizileri; ToF bolgesi modu, ADS yok."""
    dev, pc = LoopbackLink.pair()
    fake = FakeESP32(dev, nvs=dict(TOF_NVS), ads_present=False, noise_mm=noise_mm, seed=seed,
                     tof_noise_mm=tof_noise_mm, x0_mm=x0, level_offset_deg=level_offset_deg)
    kp, ki, kd = TOF_GAINS
    pc.write(f"GAIN,{kp!r},{ki!r},{kd!r}\nREF,{ref_mm}\nRUN\n")
    true_x = []
    for _ in range(round(seconds / 0.01)):
        fake.tick()
        true_x.append(fake._plant.x_mm)
    tele = [m for m in map(parse_line, pc.read_lines()) if isinstance(m, Telemetry)]
    return (np.array([m.u_deg for m in tele]), np.array([m.pos_mm for m in tele]), np.array(true_x),
            np.array([m.state for m in tele]))


# --- olcum modeli ---

def test_tof_sensor_holds_samples_33ms_with_one_sample_delay():
    s = TofSensor(0.01, period_s=TOF_PERIOD_S, delay_samples=1, sigma_mm=0.0)
    out = [s.read(float(k)) for k in range(40)]     # x(t) = tick numarasi
    # ornekleme ani 33 ms izgarasinda: tick 0, 4, 7, 10, 14 ...; okunan deger her seferinde bir onceki ornek
    changes = [k for k in range(1, 40) if out[k] != out[k - 1]]
    assert changes[:3] == [7, 10, 14]
    assert out[:7] == [0.0] * 7                      # tutma + gecikme (tick 4 ornegi henuz yok)
    assert out[7] == 4.0 and out[10] == 7.0 and out[14] == 10.0
    assert all(out[k] == out[7] for k in range(7, 10))   # arada tutulur


def test_tof_sensor_fresh_flag_marks_new_samples_even_when_values_repeat():
    s = TofSensor(0.01, period_s=TOF_PERIOD_S, delay_samples=0, sigma_mm=0.0)
    fresh = [(s.read(5.0), s.fresh)[1] for _ in range(14)]     # sabit konum: degerler esit ama ornekler yeni
    assert [k for k, f in enumerate(fresh) if f] == [0, 4, 7, 10]


def test_tof_sensor_noise_is_seeded_gaussian():
    a = TofSensor(0.01, sigma_mm=2.5, seed=1)
    b = TofSensor(0.01, sigma_mm=2.5, seed=1)
    xa = [a.read(0.0) for _ in range(30000)]
    assert xa == [b.read(0.0) for _ in range(30000)]
    distinct = np.unique(xa)
    assert np.std(distinct) == pytest.approx(2.5, rel=0.05)


# --- varsayilan secimi ---

def test_tof_gains_are_distinct_nonnegative_and_have_small_integral():
    assert TOF_GAINS != DEFAULT_GAINS
    assert all(g >= 0 for g in TOF_GAINS)
    assert 0.0 < TOF_GAINS[1] <= 0.1 * TOF_GAINS[0]      # ki/kp <= 0,1 rad/s: sürtünme kalintisi icin kucuk integral


# --- sahte cihazda kapali cevrim (ToF bolgesi) ---

def test_fake_zone_command_quiet_under_noise():
    for seed in range(10):
        u, _, x, states = run_fake(-210.0, 20.0, tof_noise_mm=3.0, seed=seed)
        assert set(states) == {"RUN"}
        assert u[-1000:].std() <= 3.0, seed              # sahte cihaz sigma 3 mm
        assert x[-1000:].std() < 2.0, seed


def test_fake_zone_20mm_step_settles_inside_zone():
    u, xh, x, states = run_fake(-205.0, 10.0, tof_noise_mm=3.0, x0=-225.0, seed=2)
    assert set(states) == {"RUN"}
    assert x.max() < -205.0 + 6.0 and x.min() > ZONE_MIN
    assert abs(x[-100:].mean() + 205.0) < 3.0
    assert abs(xh[-100:].mean() - x[-100:].mean()) < 3.0     # T satirindaki pos_mm gercege yakin


def test_fake_zone_recovers_from_level_offset_with_small_integral():
    u, _, x, states = run_fake(-205.0, 25.0, tof_noise_mm=3.0, x0=-205.0, level_offset_deg=0.5, seed=4)
    assert set(states) == {"RUN"}
    assert abs(x[-300:].mean() + 205.0) < 3.0 and x.min() > ZONE_MIN and x.max() < ZONE_MAX


def test_fake_zone_no_limit_cycle_without_noise():
    u, _, x, _ = run_fake(-205.0, 15.0, tof_noise_mm=0.0, x0=-225.0, noise_mm=0.0)
    assert np.ptp(u[-500:]) < 3.0          # 1 mm tamsayi nicemleme kaynakli kucuk dalga
    assert np.ptp(x[-500:]) <= 2.0
