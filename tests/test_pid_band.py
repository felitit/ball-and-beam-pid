"""PID tolerans bandi (olu bolge, band_mm): bant ici P=0 ve integrator donar, bant disi e_eff = e - sign(e)*band,
turev/hiz terimi bant icinde de calisir. band_mm = 0 eski davranisin birebir aynisi."""

import math

import pytest

from ballbeam.controller import DEFAULT_BAND_MM, Pid

pytestmark = pytest.mark.default_band

TS = 0.02


def test_default_band_is_15_mm():
    assert DEFAULT_BAND_MM == 15.0
    assert Pid(1.0, 0.0, 0.0, TS).band_mm == 15.0


def test_inside_band_p_is_zero_and_edge_is_inclusive():
    pid = Pid(2.0, 0.0, 0.0, TS, band_mm=15.0)
    assert pid.step(10.0, 0.0) == 0.0
    assert pid.step(15.0, 0.0) == 0.0
    assert pid.step(-15.0, 0.0) == 0.0


def test_outside_band_uses_shifted_error_continuous_at_edge():
    pid = Pid(2.0, 0.0, 0.0, TS, band_mm=15.0)
    assert pid.step(20.0, 0.0) == pytest.approx(2.0 * 5.0)
    assert pid.step(-20.0, 0.0) == pytest.approx(-2.0 * 5.0)
    assert pid.step(15.0 + 1e-6, 0.0) == pytest.approx(0.0, abs=1e-4)


def test_zero_band_is_legacy_behavior():
    pid = Pid(2.0, 0.0, 0.0, TS, band_mm=0.0)
    assert pid.step(10.0, 0.0) == pytest.approx(20.0)


def test_integrator_frozen_inside_band_not_cleared():
    pid = Pid(0.0, 1.0, 0.0, TS, band_mm=10.0)
    for _ in range(50):
        pid.step(30.0, 0.0)   # e_eff = 20 -> birikir
    held = pid.step(5.0, 0.0)  # bant icinde: P=0, integrator donuk
    assert held > 0.0
    for _ in range(50):
        assert pid.step(5.0, 0.0) == pytest.approx(held)
    assert pid.step(-5.0, 0.0) == pytest.approx(held)   # donuk, sifirlanmadi
    assert pid.step(30.0, 0.0) > held                  # bant disinda tekrar birikir


def test_integrator_accumulates_with_effective_error():
    pid = Pid(0.0, 1.0, 0.0, TS, band_mm=10.0)
    assert pid.step(30.0, 0.0) == pytest.approx(1.0 * 20.0 * TS)


def test_derivative_works_inside_band():
    pid = Pid(1.0, 0.0, 1.0, TS, band_mm=15.0, d_tau=0.0)
    pid.step(0.0, 0.0)
    # y 0 -> 5 mm: e = -5 (bant ici), d_meas = 5/TS; u = -kd * d_meas
    assert pid.step(0.0, 5.0) == pytest.approx(-5.0 / TS if 5.0 / TS < 30 else -30.0)


def test_step_state_inside_band_velocity_brake_still_acts():
    pid = Pid(1.0, 0.0, 0.2, TS, band_mm=15.0)
    assert pid.step_state(0.0, 10.0, 0.0) == 0.0
    assert pid.step_state(0.0, 10.0, 20.0) == pytest.approx(-0.2 * 20.0)


def test_step_state_outside_band_shifted_error():
    pid = Pid(1.0, 0.0, 0.2, TS, band_mm=15.0)
    assert pid.step_state(40.0, 0.0, 10.0) == pytest.approx(25.0 - 2.0)


def test_step_state_integral_window_is_relative_to_band():
    # integrator yalniz |e_eff| <= INTEGRAL_BAND_MM (10) iken birikir: bant 15 ile |e| in (15, 25].
    pid = Pid(0.0, 1.0, 0.0, TS, band_mm=15.0)
    assert pid.step_state(10.0, 0.0, 0.0) == 0.0               # bant ici: donuk
    assert pid.step_state(20.0, 0.0, 0.0) == pytest.approx(5.0 * TS)   # e_eff = 5: birikir
    held = pid.step_state(40.0, 0.0, 0.0)                      # e_eff = 25 > 10: birikmez
    assert held == pytest.approx(5.0 * TS)


def test_set_band_validates_and_keeps_old_value():
    pid = Pid(1.0, 0.0, 0.0, TS)
    pid.set_band(0.0)
    assert pid.band_mm == 0.0
    pid.set_band(7.5)
    assert pid.band_mm == 7.5
    for bad in (-1.0, math.nan, math.inf):
        with pytest.raises(ValueError):
            pid.set_band(bad)
        assert pid.band_mm == 7.5


def test_constructor_rejects_bad_band():
    for bad in (-0.1, math.nan, math.inf):
        with pytest.raises(ValueError):
            Pid(1.0, 0.0, 0.0, TS, band_mm=bad)


def test_closed_loop_inside_band_servo_is_quiet_and_band_arg_reaches_sim():
    from ballbeam.params import BeamParams
    from ballbeam.sim import simulate_closed_loop

    p = BeamParams()
    # baslangic hedefin 10 mm yaninda (bant ici): bantli kosuda servo komutu hic hareket etmez, bantsizda eder
    banded = simulate_closed_loop(p, (0.5, 0.0, 0.3), lambda t: 10.0, 2.0, band_mm=15.0)
    legacy = simulate_closed_loop(p, (0.5, 0.0, 0.3), lambda t: 10.0, 2.0, band_mm=0.0)
    assert abs(banded.u).max() == 0.0
    assert abs(legacy.u).max() > 1.0
