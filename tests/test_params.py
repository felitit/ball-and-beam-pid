import numpy as np
import pytest
from pytest import approx

from ballbeam.params import BeamParams, ball_gain, band_mm, plant_ss_discrete, plant_tf


def test_ball_gain_flat_rolling():
    assert ball_gain(BeamParams(d=0.0)) == approx(5 / 7 * 9.81, rel=1e-6)


def test_ball_gain_default_pinned():
    p = BeamParams()
    expected = p.g / (1 + 0.4 * p.r**2 / (p.r**2 - p.d**2))
    assert ball_gain(p) == approx(expected, rel=1e-9)


def test_ball_gain_decreases_with_d():
    gains = [ball_gain(BeamParams(d=d)) for d in (0.0, 0.002, 0.004, 0.006)]
    assert gains == sorted(gains, reverse=True)
    assert gains[0] == approx(5 / 7 * 9.81, rel=1e-9)
    assert gains[0] > gains[1]


@pytest.mark.parametrize("d", [0.0075, 0.01])
def test_d_not_less_than_r_raises(d):
    with pytest.raises(ValueError):
        BeamParams(d=d)


def test_plant_poles():
    p = BeamParams()
    poles = np.sort_complex(np.asarray(plant_tf(p).poles, dtype=complex))
    expected = np.sort_complex(np.array([0, 0, -1 / p.tau], dtype=complex))
    assert poles == approx(expected, abs=1e-6)


def test_discrete_matches_continuous_dc():
    p = BeamParams()
    ts = 0.02
    ad, _, _ = plant_ss_discrete(p, ts)
    eig = np.sort(np.linalg.eigvals(ad).real)
    expected = np.sort([np.exp(-ts / p.tau), 1.0, 1.0])
    assert eig == approx(expected, abs=1e-6)


def test_band_mm_is_two_percent_of_beam_length():
    assert band_mm(BeamParams()) == approx(10.0)
    assert band_mm(BeamParams(L=0.8)) == approx(16.0)
    assert band_mm(BeamParams(L=0.25)) == approx(5.0)


def test_defaults_are_14mm_steel_ball():
    p = BeamParams()
    assert p.m == approx(0.0113) and p.r == approx(0.007) and p.k_s == approx(0.15)
    # bagimsiz kaynak: 9,81 / (1 + 0,4*49/33) elle hesap (BILYE_14MM.md)
    assert ball_gain(p) == approx(6.155, abs=0.005)
