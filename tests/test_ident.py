"""Kimlik tespiti testleri: sentetik acik cevrim ANG basamak verisi (donanim yok).

Veri ureteci ident.py'den BAGIMSIZDIR: plant_ss_discrete ile gercek parametrelerde,
acik durum [x, v, phi] dongusuyle uretilir (isaret/hizalama hatasi birbirini goturmesin).
Zamanlama simulate_closed_loop ile aynidir: y[k], u[k] uygulanmadan onceki durumdur.
"""
from dataclasses import replace

import numpy as np
import pytest

from ballbeam.ident import FitResult, fit_plant
from ballbeam.params import BeamParams, ball_gain, plant_ss_discrete

TS = 0.01            # 100 Hz
K_S, TAU, ANG0 = 0.10, 0.07, 0.8
SIGMA_MM = 0.5
# Segment profili (2.0 s): (sure_s, seviye carpani). Basta ANG=0 (servo yerlesik, ofset
# ivmesi gorunur), sonra +A, -A darbesi (bilye kirista kalir, tau gecisi iki kez gorulur).
# Tek basamak + serbest v0 tau'yu v0 ile cakistirir (cizgisel terim); darbe bunu cozer.
SHAPE = [(0.3, 0.0), (0.7, 1.0), (0.7, -1.0), (0.3, 0.0)]

# Darbe genlikleri [derece]: +-3 ve +-6, bilincli olarak dengesiz (pozitif agirlikli).
# Dengeli tasarimda (toplam genlik ~0) ang0 k_s'e sizmaz; bkz. test_fixed_ang0_biases_k_s.
LEVELS = [3.0, 6.0, 3.0, 6.0, 3.0, 6.0, -3.0, 3.0]
X0_MM = [0.0, 12.0, -15.0, 8.0, -5.0, 20.0, -10.0, 4.0]
V0_MM_S = [0.0, 6.0, -8.0, 3.0, -4.0, 10.0, -6.0, 2.0]


def make_data(levels=LEVELS, x0=X0_MM, v0=V0_MM_S, seed=7, d=None):
    p = BeamParams(k_s=K_S, tau=TAU) if d is None else BeamParams(k_s=K_S, tau=TAU, d=d)
    ad, bd, _ = plant_ss_discrete(p, TS)
    rng = np.random.default_rng(seed)
    angs, ys, segs = [], [], []
    pos = 0
    for lvl, x_0, v_0 in zip(levels, x0, v0):
        ang = np.concatenate([np.full(round(d / TS), lvl * m) for d, m in SHAPE])
        # servo(+ofset) ilk durumu: segment basindaki komutta yerlesmis, phi~ = ang[0] + ang0
        s = np.array([x_0 / 1000.0, v_0 / 1000.0, np.radians(ang[0] + ANG0)])
        y = np.empty(len(ang))
        for k, a in enumerate(ang):
            y[k] = s[0] * 1000.0
            s = ad @ s + bd[:, 0] * np.radians(a + ANG0)
        angs.append(ang)
        ys.append(y)
        segs.append(slice(pos, pos + len(ang)))
        pos += len(ang)
    y = np.concatenate(ys)
    assert np.max(np.abs(y)) < 200.0, "kiris ucuna varmamali"
    y = y + rng.normal(0.0, SIGMA_MM, len(y))
    ang = np.concatenate(angs)
    t = np.arange(len(ang)) * TS
    return t, ang, y, segs


def p0_with(k_s, tau):
    return BeamParams(k_s=k_s, tau=tau)


@pytest.fixture(scope="module")
def data():
    return make_data()


@pytest.fixture(scope="module")
def fit(data):
    t, ang, y, segs = data
    return fit_plant(t, ang, y, p0_with(0.12, 0.05), segs)


def test_recovers_parameters(fit):
    assert isinstance(fit, FitResult)
    assert fit.params.k_s == pytest.approx(K_S, rel=0.05)
    assert fit.params.tau == pytest.approx(TAU, rel=0.05)
    assert abs(fit.ang0_deg - ANG0) < 0.3
    # diger BeamParams alanlari p0'dan aynen tasinir
    assert fit.params.m == BeamParams().m
    # gurultu sigma'sina yakin kalinti
    assert fit.rms_mm == pytest.approx(SIGMA_MM, rel=0.15)


def test_recovers_per_segment_initial_state(fit):
    assert fit.x0_mm.shape == (len(LEVELS),) and fit.v0_mm_s.shape == (len(LEVELS),)
    assert np.allclose(fit.x0_mm, X0_MM, atol=2.0)
    assert np.allclose(fit.v0_mm_s, V0_MM_S, atol=1.0)


def test_different_p0_same_result(data, fit):
    t, ang, y, segs = data
    other = fit_plant(t, ang, y, p0_with(0.06, 0.03), segs)
    third = fit_plant(t, ang, y, p0_with(0.15, 0.12), segs)
    for f in (other, third):
        assert f.params.k_s == pytest.approx(fit.params.k_s, rel=1e-3)
        assert f.params.tau == pytest.approx(fit.params.tau, rel=1e-3)
        assert f.ang0_deg == pytest.approx(fit.ang0_deg, abs=0.01)
        assert f.params.k_s == pytest.approx(K_S, rel=0.05)


def test_fixed_ang0_biases_k_s(data):
    """ang0 sabit 0 tutulursa ayni veri k_s'te >%10 sapma verir: serbestlik gerekli."""
    t, ang, y, segs = data
    f = fit_plant(t, ang, y, p0_with(0.12, 0.05), segs, fit_ang0=False)
    assert f.ang0_deg == 0.0
    assert abs(f.params.k_s - K_S) / K_S > 0.10
    assert f.rms_mm > 1.5 * SIGMA_MM   # model uyumsuzlugu kalintida da gorunur


def test_balanced_design_hides_ang0_from_k_s():
    """Bulgu belgesi: dengeli +-3/+-6 tasariminda ang0 sabit olsa da k_s sapmaz."""
    levels = [3.0, 6.0, -3.0, -6.0] * 2
    n = len(levels)
    t, ang, y, segs = make_data(levels, X0_MM[:n], V0_MM_S[:n], seed=3)
    f = fit_plant(t, ang, y, p0_with(0.12, 0.05), segs, fit_ang0=False)
    assert abs(f.params.k_s - K_S) / K_S < 0.10


def test_bad_inputs_raise(data):
    t, ang, y, segs = data
    p0 = p0_with(0.12, 0.05)
    with pytest.raises(ValueError):
        fit_plant(t, ang, y[:-1], p0, segs)
    with pytest.raises(ValueError):
        fit_plant(t, ang, y, p0, [])
    with pytest.raises(ValueError):
        fit_plant(t, ang, y, p0, [slice(0, 3)])            # cok kisa
    with pytest.raises(ValueError):
        fit_plant(t, ang, y, p0, [slice(0, 100, 2)])       # adimli dilim
    with pytest.raises(ValueError):
        fit_plant(t, ang, y, p0, [slice(0, len(t) + 50)])  # sinir disi
    t_bad = t.copy()
    t_bad[50:] += 0.004
    with pytest.raises(ValueError):
        fit_plant(t_bad, ang, y, p0, segs)                 # duzensiz ornekleme


def test_good_fit_has_no_warnings(fit):
    assert fit.warnings == ()


def test_effective_k_s_absorbs_different_rail_spacing():
    """Veri farkli d (dolayisiyla K_b) ile uretilir; p0 d=0.004 kalir: k_s*K_b carpimi dogru bulunur."""
    d_true = 0.002
    t, ang, y, segs = make_data(d=d_true)
    f = fit_plant(t, ang, y, p0_with(0.12, 0.05), segs)
    true_product = ball_gain(BeamParams(d=d_true)) * K_S
    assert ball_gain(BeamParams()) * f.params.k_s == pytest.approx(true_product, rel=0.05)
    assert f.params.k_s != pytest.approx(K_S, rel=0.05)   # ayri K_b: k_s tek basina ayni degil
    assert f.params.tau == pytest.approx(TAU, rel=0.05)


def test_bound_sticking_warns(data):
    """Basamaktan bagimsiz (sifir) konum: k_s alt sinira yapisir, uyari verilir."""
    t, ang, _, segs = data
    y = np.random.default_rng(1).normal(0.0, 0.3, len(t))
    f = fit_plant(t, ang, y, p0_with(0.12, 0.05), segs)
    assert any("k_s" in w and "sinir" in w for w in f.warnings)


def test_unsuccessful_solver_warns(data, monkeypatch):
    import ballbeam.ident as ident

    real = ident.least_squares

    def failing(*a, **kw):
        sol = real(*a, **kw)
        sol.success = False
        sol.message = "uydurma"
        return sol

    monkeypatch.setattr(ident, "least_squares", failing)
    t, ang, y, segs = data
    f = fit_plant(t, ang, y, p0_with(0.12, 0.05), segs)
    assert any("yakinsam" in w for w in f.warnings)


def test_overlapping_or_duplicate_segments_raise(data):
    t, ang, y, segs = data
    p0 = p0_with(0.12, 0.05)
    with pytest.raises(ValueError, match="ortus"):
        fit_plant(t, ang, y, p0, [segs[0], segs[0]])
    with pytest.raises(ValueError, match="ortus"):
        fit_plant(t, ang, y, p0, [slice(0, 100), slice(50, 200)])
    # sirasiz ama ayrik segmentler gecerli
    fit_plant(t, ang, y, p0, [segs[1], segs[0]])


def test_gap_between_segments_is_allowed_but_irregular_sampling_inside_is_not(data):
    """Segmentler arasi zaman boslugu (cihaz bekleme) gecerli; segment ICINDE bozukluk reddedilir."""
    t, ang, y, segs = data
    p0 = p0_with(0.12, 0.05)
    t_gap = t.copy()
    t_gap[segs[1].start:] += 3.0                     # segment 0 ile 1 arasi bosluk
    f = fit_plant(t_gap, ang, y, p0, segs)
    assert f.params.k_s == pytest.approx(K_S, rel=0.05)
    t_bad = t.copy()
    t_bad[segs[2].start + 50:] += 0.004             # segment 2 icinde kayma
    with pytest.raises(ValueError, match="ornek"):
        fit_plant(t_bad, ang, y, p0, segs)


def test_segments_must_share_sample_period(data):
    t, ang, y, segs = data
    t_mix = t.copy()
    s1 = segs[1]
    t_mix[s1] = t[s1.start] + (t[s1] - t[s1.start]) * 1.5   # segment 1 icin ts 1.5x
    with pytest.raises(ValueError, match="ornekleme"):
        fit_plant(t_mix, ang, y, p0_with(0.12, 0.05), segs)
