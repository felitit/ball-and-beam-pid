import numpy as np
import pytest

from ballbeam.calibration import Calibration, fit_calibration


def quad_mm(counts):
    """Sentetik ikinci derece sensor egrisi (sayim -> mm), 16-bit olcekte."""
    c = np.asarray(counts, dtype=float)
    return 5.0 + 0.004 * (c - 30000.0) + 1.0e-7 * (c - 30000.0) ** 2


def test_noiseless_quadratic_fits_exactly():
    counts = np.linspace(30000, 50000, 7)
    mm = quad_mm(counts)
    cal = fit_calibration(counts, mm)
    assert isinstance(cal, Calibration)
    assert cal.rms_mm < 0.05
    assert np.allclose(cal.to_mm(counts), mm, atol=1e-6)


def test_too_few_points_for_degree_raises():
    counts = np.array([30000.0, 40000.0, 50000.0])
    with pytest.raises(ValueError):
        fit_calibration(counts, quad_mm(counts), degree=3)
    with pytest.raises(ValueError):
        fit_calibration(counts[:2], quad_mm(counts[:2]), degree=2)


def test_noisy_data_rms_close_to_noise_std():
    rng = np.random.default_rng(12345)
    counts = np.linspace(30000, 50000, 200)
    noise = 0.2
    mm = quad_mm(counts) + rng.normal(0.0, noise, counts.shape)
    cal = fit_calibration(counts, mm)
    assert cal.rms_mm == pytest.approx(noise, rel=0.15)
    # kalibrasyon gurultusuz egriyi gurultunun cok altinda hatayla bulur
    assert np.max(np.abs(cal.to_mm(counts) - quad_mm(counts))) < 0.1


def test_to_mm_scalar_and_array():
    counts = np.linspace(30000, 50000, 7)
    cal = fit_calibration(counts, quad_mm(counts))

    scalar = cal.to_mm(40000.0)
    assert isinstance(scalar, float)
    assert scalar == pytest.approx(float(quad_mm(40000.0)), abs=1e-6)

    arr = cal.to_mm(counts)
    assert isinstance(arr, np.ndarray)
    assert arr.shape == counts.shape

    # liste / int girdisi de calisir; skaler ve dizi sonuclari tutarli
    assert cal.to_mm(40000) == pytest.approx(scalar)
    assert cal.to_mm(counts)[3] == pytest.approx(cal.to_mm(float(counts[3])))


def test_mismatched_lengths_raise():
    with pytest.raises(ValueError):
        fit_calibration(np.arange(7.0), np.arange(6.0))


def test_16bit_scale_is_well_conditioned():
    # ham 16-bit sayimlarda (~1e4) x^2 ~ 1e9: normalize edilmezse kotu kosullu
    counts = np.linspace(30000, 50000, 7)
    mm = quad_mm(counts)
    cal = fit_calibration(counts, mm, degree=2)
    assert cal.rms_mm < 1e-6
    assert np.all(np.isfinite(cal.coeffs))
    # normalize edilmis degiskende katsayilar makul buyuklukte kalir
    assert np.max(np.abs(cal.coeffs)) < 1e4
    # uydurma aralik disindaki (ornek: 0 ve 65535) sayimlar da sonlu doner
    assert np.all(np.isfinite(cal.to_mm(np.array([0.0, 65535.0]))))


def test_coeffs_and_to_mm_are_consistent():
    counts = np.linspace(30000, 50000, 7)
    cal = fit_calibration(counts, quad_mm(counts))
    u = (counts - cal.center) / cal.scale
    assert np.allclose(np.polyval(cal.coeffs, u), cal.to_mm(counts))


def test_degree_one_linear():
    counts = np.array([100.0, 200.0, 300.0, 400.0])
    mm = 0.5 * counts - 10.0
    cal = fit_calibration(counts, mm, degree=1)
    assert cal.rms_mm < 1e-9
    assert cal.to_mm(250.0) == pytest.approx(115.0)


def test_calibration_is_frozen():
    import dataclasses
    cal = fit_calibration(np.array([1.0, 2.0, 3.0]), np.array([1.0, 2.0, 3.0]), degree=1)
    with pytest.raises(dataclasses.FrozenInstanceError):
        cal.rms_mm = 1.0


def test_degree_needs_distinct_x_values():
    # 4 nokta ama yalniz 2 farkli x: derece 2 belirsiz
    with pytest.raises(ValueError):
        fit_calibration(np.array([1.0, 1.0, 5.0, 5.0]), np.array([0.0, 0.1, 9.0, 9.1]), degree=2)


def test_fit_linear_two_point():
    from ballbeam.calibration import fit_linear_two_point
    cal = fit_linear_two_point(1000.0, -248.0, 8000.0, 248.0)
    assert cal.to_mm(1000.0) == pytest.approx(-248.0)
    assert cal.to_mm(8000.0) == pytest.approx(248.0)
    assert cal.to_mm(4500.0) == pytest.approx(0.0)
    assert cal.rms_mm < 1e-9
    with pytest.raises(ValueError):
        fit_linear_two_point(5.0, 1.0, 5.0, 2.0)
