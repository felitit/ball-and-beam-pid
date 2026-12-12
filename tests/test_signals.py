import math

import pytest

from ballbeam.signals import make_signal

LIM = 230.0


def test_step_is_offset_plus_amp_from_t0():
    f = make_signal("step", 40.0, 123.0, 5.0, LIM)
    assert f(0.0) == 45.0
    assert f(7.5) == 45.0


def test_ramp_slope_and_hold():
    f = make_signal("ramp", 50.0, 10.0, 0.0, LIM)
    assert f(0.0) == 0.0
    assert f(2.0) == pytest.approx(20.0)
    assert f(10.0) == pytest.approx(50.0)
    assert f(100.0) == pytest.approx(50.0)


def test_ramp_negative_slope_holds_at_minus_amp():
    f = make_signal("ramp", 50.0, -10.0, 5.0, LIM)
    assert f(2.0) == pytest.approx(5.0 - 20.0)
    assert f(100.0) == pytest.approx(5.0 - 50.0)


def test_ramp_negative_amp_uses_magnitude():
    f = make_signal("ramp", -50.0, 10.0, 0.0, LIM)
    assert f(2.0) == pytest.approx(20.0)
    assert f(100.0) == pytest.approx(50.0)


def test_sine_quarter_period_is_peak():
    freq = 0.5
    f = make_signal("sine", 30.0, freq, 10.0, LIM)
    assert f(0.0) == pytest.approx(10.0)
    assert f(1.0 / (4 * freq)) == pytest.approx(40.0)
    assert f(3.0 / (4 * freq)) == pytest.approx(-20.0)


def test_square_halves_and_repetition():
    f = make_signal("square", 30.0, 2.0, 10.0, LIM)  # period 0.5 s
    assert f(0.0) == 40.0
    assert f(0.1) == 40.0
    assert f(0.25) == -20.0  # boundary belongs to the new half
    assert f(0.4) == -20.0
    assert f(0.5) == 40.0
    assert f(0.75) == -20.0


def test_output_clamped_to_ref_limit():
    assert make_signal("step", 1000.0, 0.0, 0.0, LIM)(0.0) == LIM
    assert make_signal("step", -1000.0, 0.0, 0.0, LIM)(0.0) == -LIM
    assert make_signal("ramp", 1000.0, 1000.0, 0.0, LIM)(5.0) == LIM
    assert make_signal("square", 1000.0, 1.0, 0.0, LIM)(0.75) == -LIM


@pytest.mark.parametrize("name", ["step", "ramp", "sine", "square"])
def test_finite_for_huge_t(name):
    f = make_signal(name, 50.0, 1.0, 0.0, LIM)
    for t in (0.0, 1e6, 1e300, 1.7e308):
        v = f(t)
        assert math.isfinite(v)
        assert -LIM <= v <= LIM


def test_unknown_name_raises():
    with pytest.raises(ValueError):
        make_signal("saw", 10.0, 1.0, 0.0, LIM)


@pytest.mark.parametrize("name", ["sine", "square"])
@pytest.mark.parametrize("freq", [0.0, -1.0])
def test_nonpositive_freq_raises(name, freq):
    with pytest.raises(ValueError):
        make_signal(name, 10.0, freq, 0.0, LIM)


@pytest.mark.parametrize("name", ["step", "ramp", "sine", "square"])
@pytest.mark.parametrize("bad", [math.nan, math.inf, -math.inf])
def test_non_finite_arguments_raise(name, bad):
    for args in ((bad, 1.0, 0.0, LIM), (10.0, bad, 0.0, LIM),
                 (10.0, 1.0, bad, LIM), (10.0, 1.0, 0.0, bad)):
        with pytest.raises(ValueError):
            make_signal(name, *args)


@pytest.mark.parametrize("limit", [0.0, -5.0])
def test_nonpositive_ref_limit_raises(limit):
    with pytest.raises(ValueError):
        make_signal("step", 10.0, 1.0, 0.0, limit)


def test_step_and_ramp_accept_any_finite_param():
    make_signal("step", 10.0, 0.0, 0.0, LIM)
    make_signal("ramp", 10.0, -3.0, 0.0, LIM)
