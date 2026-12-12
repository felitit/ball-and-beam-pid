import numpy as np
import pytest

from ballbeam.controller import DEFAULT_GAINS
from ballbeam.params import BeamParams
from ballbeam.sim import PlantSim, simulate_closed_loop

P = BeamParams()


def test_step_default_gains():
    r = simulate_closed_loop(P, DEFAULT_GAINS, lambda t: 50.0, t_end=6.0)
    assert abs(r.y[-1] - 50.0) < 1.0
    overshoot = (r.y.max() - 50.0) / 50.0 * 100.0
    assert overshoot < 25.0


def test_length_and_time_axis():
    r = simulate_closed_loop(P, DEFAULT_GAINS, lambda t: 0.0, t_end=2.0, ts=0.01)
    n = round(2.0 / 0.01) + 1
    assert len(r.t) == len(r.ref) == len(r.y) == len(r.u) == n
    assert r.t[0] == 0.0
    assert r.t[-1] == pytest.approx(2.0)


def test_zero_gains_hold_position():
    r = simulate_closed_loop(P, (0.0, 0.0, 0.0), lambda t: 0.0, t_end=2.0, x0_mm=10.0)
    assert abs(r.y[-1] - 10.0) < 1e-6
    assert np.all(r.u == 0.0)


def test_plant_sim_reset_and_state():
    s = PlantSim(P, 0.01, x0_mm=5.0)
    assert s.x_mm == 5.0
    s.step(10.0)
    assert s.x_mm != 5.0
    s.reset(-3.0)
    assert s.x_mm == -3.0
    assert s.step(0.0) == -3.0


def test_plant_sim_step_returns_position_mm():
    s = PlantSim(P, 0.01)
    y = s.step(5.0)
    assert y == s.x_mm


def test_ball_stops_at_beam_end():
    lim = P.L / 2 * 1000.0
    s = PlantSim(P, 0.01)
    ys = [s.step(30.0) for _ in range(500)]
    assert max(ys) == pytest.approx(lim)
    assert all(abs(y) <= lim for y in ys)
    # velocity zeroed: reversing the push moves the ball off the end right away
    for _ in range(300):
        y = s.step(-30.0)
    assert y < lim - 1.0


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), float("-inf")])
def test_plant_step_rejects_non_finite(bad):
    s = PlantSim(P, 0.01, x0_mm=7.0)
    with pytest.raises(ValueError):
        s.step(bad)
    assert s.x_mm == 7.0
    assert s.step(0.0) == 7.0  # state not corrupted


def test_plant_reset_rejects_non_finite():
    s = PlantSim(P, 0.01, x0_mm=7.0)
    with pytest.raises(ValueError):
        s.reset(float("nan"))
    assert s.x_mm == 7.0


def test_plant_init_rejects_non_finite_x0():
    with pytest.raises(ValueError):
        PlantSim(P, 0.01, x0_mm=float("nan"))


def test_closed_loop_rejects_non_finite_ref():
    with pytest.raises(ValueError):
        simulate_closed_loop(P, DEFAULT_GAINS, lambda t: float("nan"), t_end=1.0)
    with pytest.raises(ValueError):
        simulate_closed_loop(P, DEFAULT_GAINS, lambda t: 0.0 if t < 0.5 else float("inf"), t_end=1.0)


def test_plant_stops_at_custom_limit_with_zero_velocity():
    from ballbeam.sim import PlantSim
    plant = PlantSim(P, 0.01, x0_mm=0.0, x_limit_mm=248.0)
    for _ in range(600):
        plant.step(10.0)
    assert plant.x_mm == pytest.approx(248.0)
    plant.reset(300.0)  # sinir disi baslangic de kirpilir
    assert plant.x_mm == pytest.approx(248.0)
    assert plant.step(0.0) == pytest.approx(248.0)  # hiz sifirdi, kirisi yatay: kalir
