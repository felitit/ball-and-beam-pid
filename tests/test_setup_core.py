import math

import pytest

from ballbeam.setup_core import (
    US_PER_DEG,
    ServoSetup,
    deg_to_us,
    lever_warning,
    sweep_angle,
    us_to_deg,
)


def test_trim_unit_conversion():
    assert US_PER_DEG == pytest.approx(2000.0 / 180.0)
    assert us_to_deg(100.0) == pytest.approx(9.0)
    assert deg_to_us(9.0) == pytest.approx(100.0)
    assert us_to_deg(deg_to_us(1.234)) == pytest.approx(1.234)


def test_go_zero_and_jog_are_absolute_srv_commands():
    s = ServoSetup()
    assert s.angle == 0.0
    assert s.jog(2.0) == [("SRV", 2.0)]
    assert s.jog(-0.5) == [("SRV", 1.5)]
    assert s.angle == 1.5
    assert s.go_zero() == [("SRV", 0.0)]
    assert s.angle == 0.0


def test_jog_clips_target_at_30_degrees():
    s = ServoSetup()
    assert s.jog(100.0) == [("SRV", 30.0)]
    assert s.angle == 30.0
    assert s.jog(5.0) == [("SRV", 30.0)]   # sınırda kalır
    assert s.jog(-100.0) == [("SRV", -30.0)]


@pytest.mark.parametrize("bad", [float("nan"), float("inf")])
def test_jog_rejects_non_finite(bad):
    s = ServoSetup()
    with pytest.raises(ValueError):
        s.jog(bad)
    assert s.angle == 0.0


def test_set_trim_clips_to_100_us():
    s = ServoSetup()
    assert s.set_trim(40.0) == [("TRIM", 40.0)]
    assert s.trim_us == 40.0
    assert s.set_trim(250.0) == [("TRIM", 100.0)]
    assert s.set_trim(-250.0) == [("TRIM", -100.0)]
    with pytest.raises(ValueError):
        s.set_trim(float("nan"))


def test_set_direction_only_plus_minus_one():
    s = ServoSetup()
    assert s.set_direction(-1) == [("SDIR", -1)]
    assert s.direction == -1
    for bad in (0, 2, 1.5):
        with pytest.raises(ValueError):
            s.set_direction(bad)


def test_sweep_angle_is_sine_of_given_amplitude_and_period():
    assert sweep_angle(0.0) == pytest.approx(0.0)
    assert sweep_angle(0.5) == pytest.approx(10.0)    # çeyrek periyot (2 s)
    assert sweep_angle(1.0) == pytest.approx(0.0, abs=1e-9)
    assert sweep_angle(1.5) == pytest.approx(-10.0)
    assert sweep_angle(0.25, amp=4.0, period_s=1.0) == pytest.approx(4.0)
    assert sweep_angle(0.5, amp=10.0, period_s=2.0) == pytest.approx(10.0 * math.sin(math.pi / 2))


def test_sweep_step_returns_srv_and_tracks_angle():
    s = ServoSetup()
    assert s.sweep(0.5) == [("SRV", pytest.approx(10.0))]
    assert s.angle == pytest.approx(10.0)
    with pytest.raises(ValueError):
        s.sweep(0.0, amp=31.0)
    with pytest.raises(ValueError):
        s.sweep(0.0, period_s=0.0)


@pytest.mark.parametrize("angle,expected", [(0.0, False), (20.0, False), (-20.0, False),
                                            (20.01, True), (-25.0, True), (30.0, True)])
def test_lever_warning_over_20_degrees(angle, expected):
    assert lever_warning(angle) is expected
