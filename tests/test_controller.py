import pytest

from ballbeam.controller import DEFAULT_GAINS, Pid

TS = 0.02


def test_default_gains():
    assert DEFAULT_GAINS == (0.5, 0.0, 0.3)


def test_p_only():
    pid = Pid(1.0, 0.0, 0.0, TS)
    assert pid.step(10.0, 0.0) == pytest.approx(10.0)


def test_output_clamped():
    pid = Pid(10.0, 0.0, 0.0, TS)
    assert pid.step(50.0, 0.0) == 30.0
    assert pid.step(-50.0, 0.0) == -30.0


def test_no_derivative_kick():
    pid = Pid(0.0, 0.0, 1.0, TS)
    pid.step(0.0, 0.0)
    assert pid.step(50.0, 0.0) == pytest.approx(0.0)


def test_no_derivative_spike_on_first_step():
    pid = Pid(0.0, 0.0, 1.0, TS)
    assert pid.step(0.0, 100.0) == pytest.approx(0.0)


def test_derivative_opposes_measurement_motion():
    pid = Pid(0.0, 0.0, 1.0, TS)
    pid.step(0.0, 0.0)
    assert pid.step(0.0, 5.0) < 0.0


def test_anti_windup():
    pid = Pid(1.0, 1.0, 0.0, TS)
    for _ in range(500):
        assert pid.step(50.0, 0.0) == 30.0
    us = [pid.step(-10.0, 0.0) for _ in range(10)]
    assert us[-1] < 30.0
    assert min(us) < 30.0


def test_reset_clears_state():
    # Integrator, filter state and first-step flag must all be cleared.
    pid = Pid(1.0, 1.0, 0.5, TS)
    for _ in range(20):
        pid.step(10.0, 3.0)
    pid.step(10.0, 0.0)
    pid.step(10.0, 50.0)
    pid.reset()
    fresh = Pid(1.0, 1.0, 0.5, TS)
    assert pid.step(10.0, 100.0) == pytest.approx(fresh.step(10.0, 100.0))

    # Derivative-only: first step after reset must not spike.
    d_only = Pid(0.0, 0.0, 1.0, TS)
    d_only.step(10.0, 0.0)
    d_only.step(10.0, 50.0)
    d_only.reset()
    assert d_only.step(0.0, 100.0) == pytest.approx(0.0)


def test_rejects_bad_gains():
    pid = Pid(*DEFAULT_GAINS, TS)
    with pytest.raises(ValueError):
        pid.set_gains(float("nan"), 0, 0)
    with pytest.raises(ValueError):
        pid.set_gains(-1, 0, 0)
    with pytest.raises(ValueError):
        pid.set_gains(1, float("inf"), 0)


def test_init_validates():
    with pytest.raises(ValueError):
        Pid(-1.0, 0.0, 0.0, TS)
    with pytest.raises(ValueError):
        Pid(1.0, 0.0, 0.0, 0.0)
    with pytest.raises(ValueError):
        Pid(1.0, 0.0, 0.0, -0.01)


def test_set_gains_ki_zero_clears_stale_integrator():
    pid = Pid(1.0, 5.0, 0.0, 0.01)
    for _ in range(50):
        pid.step(10.0, 0.0)
    assert pid._integ > 0.0
    assert pid.step(10.0, 0.0) > 10.0
    pid.set_gains(1.0, 0.0, 0.0)
    assert pid._integ == 0.0
    assert pid.step(10.0, 0.0) == pytest.approx(10.0)  # yalnız kp*e
    pid.set_gains(1.0, 5.0, 0.0)  # ki tekrar > 0: sıfırdan başlar, geri sıçrama yok
    assert pid.step(10.0, 0.0) == pytest.approx(10.0 + 5.0 * 10.0 * 0.01)


def test_set_gains_with_ki_positive_keeps_integrator():
    pid = Pid(1.0, 5.0, 0.0, 0.01)
    for _ in range(50):
        pid.step(10.0, 0.0)
    before = pid._integ
    assert before > 0.0
    pid.set_gains(2.0, 3.0, 0.1)
    assert pid._integ == before
