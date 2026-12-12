import dataclasses
import math

import numpy as np
import pytest

from ballbeam.metrics import (
    Disturbance,
    StepMetrics,
    compare_metrics,
    detect_disturbances,
    step_metrics,
)


def second_order(t, wn=5.0, zeta=0.5, initial=0.0, final=50.0):
    wd = wn * math.sqrt(1 - zeta**2)
    phi = math.acos(zeta)
    p = 1 - np.exp(-zeta * wn * t) / math.sqrt(1 - zeta**2) * np.sin(wd * t + phi)
    return initial + (final - initial) * p


@pytest.fixture
def t():
    return np.arange(0.0, 5.0, 0.01)


def test_step_metrics_second_order(t):
    m = step_metrics(t, second_order(t), 0.0, 50.0, 1.0)
    assert m.overshoot_pct == pytest.approx(16.3, abs=0.5)
    assert 0.28 < m.rise_time_s < 0.38
    assert 1.0 < m.settling_time_s < 1.7
    assert m.steady_state_error_mm < 0.1


def test_step_metrics_downward_step(t):
    m = step_metrics(t, second_order(t, initial=50.0, final=-20.0), 50.0, -20.0, 1.0)
    up = step_metrics(t, second_order(t), 0.0, 50.0, 1.0)
    assert m.overshoot_pct == pytest.approx(16.3, abs=0.5)
    assert 0.28 < m.rise_time_s < 0.38
    assert m.settling_time_s > 0.0
    assert up.overshoot_pct == pytest.approx(m.overshoot_pct, abs=0.5)


def test_step_metrics_times_relative_to_first_sample():
    t = np.arange(10.0, 15.0, 0.01)
    m = step_metrics(t, second_order(t - 10.0), 0.0, 50.0, 1.0)
    assert 0.28 < m.rise_time_s < 0.38
    assert 1.0 < m.settling_time_s < 1.7


def test_step_metrics_no_overshoot_when_monotonic(t):
    y = 50.0 * (1 - np.exp(-t / 0.3))
    m = step_metrics(t, y, 0.0, 50.0, 1.0)
    assert m.overshoot_pct == 0.0
    assert m.rise_time_s == pytest.approx(0.3 * math.log(9), abs=0.02)


def test_step_metrics_never_inside_band(t):
    m = step_metrics(t, np.zeros_like(t), 0.0, 50.0, 1.0)
    assert math.isnan(m.settling_time_s)
    assert math.isnan(m.rise_time_s)
    assert m.steady_state_error_mm == pytest.approx(50.0)


def test_step_metrics_always_inside_band():
    t = np.arange(0.0, 1.0, 0.01)
    m = step_metrics(t, np.full_like(t, 49.9), 0.0, 50.0, 1.0)
    assert m.settling_time_s == 0.0


@pytest.mark.parametrize(
    "mutate",
    [
        lambda t, y: (t, np.where(np.arange(len(y)) == 3, np.nan, y)),
        lambda t, y: (np.where(np.arange(len(t)) == 3, np.inf, t), y),
        lambda t, y: (t[:2], y[:2]),
        lambda t, y: (t, y[:-1]),
        lambda t, y: (t[::-1].copy(), y),
    ],
)
def test_step_metrics_rejects_bad_arrays(t, mutate):
    tt, yy = mutate(t, second_order(t))
    with pytest.raises(ValueError):
        step_metrics(tt, yy, 0.0, 50.0, 1.0)


@pytest.mark.parametrize(
    "initial, final, band",
    [(0.0, 0.0, 1.0), (0.0, 50.0, 0.0), (0.0, 50.0, -1.0), (0.0, float("nan"), 1.0)],
)
def test_step_metrics_rejects_bad_scalars(t, initial, final, band):
    with pytest.raises(ValueError):
        step_metrics(t, second_order(t), initial, final, band)


def test_compare_metrics_is_real_minus_model():
    model = StepMetrics(10.0, 0.3, 1.2, 0.1)
    real = StepMetrics(15.0, 0.35, 1.0, 0.6)
    d = compare_metrics(model, real)
    assert set(d) == {
        "overshoot_pct",
        "rise_time_s",
        "settling_time_s",
        "steady_state_error_mm",
    }
    assert d["overshoot_pct"] == pytest.approx(5.0)
    assert d["rise_time_s"] == pytest.approx(0.05)
    assert d["settling_time_s"] == pytest.approx(-0.2)
    assert d["steady_state_error_mm"] == pytest.approx(0.5)


def test_dataclasses_are_frozen():
    with pytest.raises(dataclasses.FrozenInstanceError):
        StepMetrics(1.0, 1.0, 1.0, 1.0).overshoot_pct = 2.0
    with pytest.raises(dataclasses.FrozenInstanceError):
        Disturbance(1.0, 1.0, 1.0).t_start = 2.0


def _kick(t, at=5.0, size=30.0, tau=0.5):
    y = np.zeros_like(t)
    m = t >= at
    y[m] = size * np.exp(-(t[m] - at) / tau)
    return y


def test_detect_single_disturbance():
    t = np.arange(0.0, 10.0, 0.01)
    ev = detect_disturbances(t, np.zeros_like(t), _kick(t))
    assert len(ev) == 1
    assert ev[0].t_start == pytest.approx(5.0, abs=0.02)
    assert ev[0].peak_dev_mm == pytest.approx(30.0, abs=0.5)
    assert 0.8 < ev[0].recovery_s < 1.0


def test_detect_ignores_setpoint_step():
    t = np.arange(0.0, 10.0, 0.01)
    ref = np.where(t >= 5.0, 40.0, 0.0)
    # y tracks ref with a first-order lag; deviation briefly large
    y = np.where(t >= 5.0, 40.0 * (1 - np.exp(-(t - 5.0) / 0.2)), 0.0)
    assert detect_disturbances(t, ref, y) == []


def test_detect_unrecovered_gives_nan():
    t = np.arange(0.0, 10.0, 0.01)
    y = np.where(t >= 5.0, 30.0, 0.0)
    ev = detect_disturbances(t, np.zeros_like(t), y)
    assert len(ev) == 1
    assert math.isnan(ev[0].recovery_s)
    assert ev[0].peak_dev_mm == pytest.approx(30.0)


def test_detect_two_separated_events():
    t = np.arange(0.0, 15.0, 0.01)
    y = _kick(t, at=4.0) + _kick(t, at=10.0, size=20.0)
    ev = detect_disturbances(t, np.zeros_like(t), y)
    assert [round(e.t_start) for e in ev] == [4, 10]
    assert ev[1].peak_dev_mm == pytest.approx(20.0, abs=0.5)


def test_detect_requires_full_hold_for_recovery():
    t = np.arange(0.0, 10.0, 0.01)
    y = _kick(t)
    # first dip below band is at ~5.9 s; re-excursion 0.05 s later means no recovery yet
    y[(t >= 5.95) & (t < 6.05)] = 20.0
    ev = detect_disturbances(t, np.zeros_like(t), y)
    assert len(ev) == 1
    assert ev[0].recovery_s > 1.0


def test_detect_rejects_bad_arrays():
    t = np.arange(0.0, 1.0, 0.01)
    z = np.zeros_like(t)
    with pytest.raises(ValueError):
        detect_disturbances(t, z[:-1], z)
    with pytest.raises(ValueError):
        detect_disturbances(t[::-1].copy(), z, z)
    bad = z.copy()
    bad[5] = np.nan
    with pytest.raises(ValueError):
        detect_disturbances(t, z, bad)


def _underdamped_tracking(t, step_at=1.0, size=100.0):
    """Underdamped closed-loop response (wn=5, zeta=0.5) to a ref step."""
    ref = np.where(t >= step_at, size, 0.0)
    y = second_order(np.clip(t - step_at, 0.0, None), initial=0.0, final=size)
    return ref, y


def test_detect_ignores_underdamped_setpoint_overshoot():
    t = np.arange(0.0, 10.0, 0.01)
    ref, y = _underdamped_tracking(t)
    assert detect_disturbances(t, ref, y) == []


def test_detect_kick_after_underdamped_step_still_found():
    t = np.arange(0.0, 10.0, 0.01)
    ref, y = _underdamped_tracking(t)
    y = y + _kick(t, at=6.0)
    ev = detect_disturbances(t, ref, y)
    assert len(ev) == 1
    assert ev[0].t_start == pytest.approx(6.0, abs=0.02)
    assert ev[0].peak_dev_mm == pytest.approx(30.0, abs=0.5)


def test_detect_holdoff_controls_suppression_after_setpoint_step():
    t = np.arange(0.0, 10.0, 0.01)
    ref = np.where(t >= 4.0, 50.0, 0.0)
    y = np.where(t >= 4.0, 50.0, 0.0) + _kick(t, at=5.0)
    assert detect_disturbances(t, ref, y) == []
    ev = detect_disturbances(t, ref, y, holdoff_s=0.2)
    assert len(ev) == 1
    assert ev[0].t_start == pytest.approx(5.0, abs=0.02)


@pytest.mark.parametrize("bad", [-1.0, float("nan"), float("inf")])
def test_detect_rejects_bad_holdoff(bad):
    t = np.arange(0.0, 1.0, 0.01)
    z = np.zeros_like(t)
    with pytest.raises(ValueError):
        detect_disturbances(t, z, z, holdoff_s=bad)
