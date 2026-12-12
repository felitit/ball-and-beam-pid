import json

import numpy as np
import pytest

from ballbeam import tof_learn as tl

TEL_K, TEL_B = 0.05, -20.0


def synth(n=6000, delay_ms=30, seed=1, contact=0.3, noise=0.5, stale=0.05):
    """x(t) salinimi; ToF x(t-gecikme)+doğrusal olmayan hata; tel aralıklı (20 tick'lik bloklar)."""
    rng = np.random.default_rng(seed)
    t = np.arange(n) * 10.0
    x = lambda tt: 300 + 150 * np.sin(2 * np.pi * tt / 8000.0)
    err = lambda xx: 8 * np.sin(2 * np.pi * (xx - 150) / 300.0)
    xs = x(t)
    xd = x(t - delay_ms)
    tof = xd + err(xd) + rng.normal(0, noise, n)
    tof[rng.random(n) < stale] = -1.0
    blocks = rng.random(n // 20 + 1) < contact
    touch = np.repeat(blocks, 20)[:n]
    adc = np.where(touch, np.round((xs + rng.normal(0, 0.3, n) - TEL_B) / TEL_K), 0)
    used = np.where(touch, 3, 1) * (tof >= 0) + np.where(touch & (tof < 0), 2, 0)
    v = np.gradient(xs, t / 1000.0)
    return {"t_ms": t, "adc": adc, "tof_mm": tof, "x_hat": xs, "v_hat": v,
            "u_deg": np.zeros(n), "used": used}, err


def test_csv_roundtrip_and_merge(tmp_path):
    d, _ = synth(n=100)
    log = tl.FusionLog(tmp_path)
    p1 = log.write(d, stamp="20261201_100000")
    p2 = log.write(d, stamp="20261201_110000")
    assert p1.name == "fusion_20261201_100000.csv"
    back = log.read(p1)
    for k in tl.FUSION_COLUMNS:
        assert np.allclose(back[k], d[k])
    merged = log.merge()
    assert len(merged["t_ms"]) == 200
    assert np.all(np.diff(merged["t_ms"]) > 0)  # oturumlar zamanda ardışık


def test_delay_estimation():
    d, _ = synth(delay_ms=30)
    est = tl.estimate_delay_ms(d, TEL_K, TEL_B)
    assert abs(est - 30) <= 5
    d0, _ = synth(delay_ms=0, seed=2)
    assert tl.estimate_delay_ms(d0, TEL_K, TEL_B) <= 5


def test_select_filters_velocity_and_stale():
    d, _ = synth()
    sel = tl.select_training(d, TEL_K, TEL_B, delay_ms=30, vmax=150)
    assert len(sel["tof_mm"]) > 300
    assert np.all(np.abs(sel["v"]) < 150) and np.all(sel["tof_mm"] >= 0)
    tight = tl.select_training(d, TEL_K, TEL_B, delay_ms=30, vmax=20)
    assert len(tight["tof_mm"]) < len(sel["tof_mm"])


def test_learning_reduces_error_by_half():
    d, err = synth()
    c = tl.learn(d, TEL_K, TEL_B)
    assert c.usable and c.status == "ok"
    assert c.rms_after < 0.5 * c.rms_before
    # bağımsız doğrulama: gerçek (gecikmesiz) konumda düzeltilmiş ToF
    xs = np.linspace(170, 430, 50)
    raw = xs + err(xs)
    fixed = np.array([c.apply(v) for v in raw])
    assert np.sqrt(np.mean((fixed - xs) ** 2)) < 0.5 * np.sqrt(np.mean((raw - xs) ** 2))


def test_insufficient_data_not_applied():
    d, _ = synth(n=6000)
    small = {k: v[:400] for k, v in d.items()}
    c = tl.learn(small, TEL_K, TEL_B)
    assert not c.usable and c.status == "yetersiz_veri"
    assert c.apply(250.0) == 250.0
    assert "yetersiz" in tl.report(c)["text"].lower()


def test_piecewise_linear_continuity_and_ties():
    x = np.linspace(0, 100, 400)
    e = np.where(x < 40, 0.0, 0.1 * (x - 40))  # 40'tan sonra veri yok değil; ama 90+ boş bırakılır
    keep = x < 80
    knots = np.linspace(0, 100, 8)
    off = tl.fit_piecewise(x[keep], e[keep], knots)
    assert off.shape == (8,) and np.all(np.isfinite(off))
    # veri olmayan uç düğüm komşuya bağlı (aşırı kestirim yok)
    assert off[-1] == pytest.approx(off[-2], abs=1e-6)
    xs = np.linspace(0, 100, 2001)
    y = np.interp(xs, knots, off)
    assert np.max(np.abs(np.diff(y))) < 0.2  # süreksizlik yok


def test_json_roundtrip_and_report(tmp_path):
    d, _ = synth()
    c = tl.learn(d, TEL_K, TEL_B)
    latest = tl.save_correction(c, tmp_path)
    assert latest.name == "tof_correction_latest.json"
    assert len(list(tmp_path.glob("tof_correction_2*.json"))) == 1
    back = tl.load_correction(latest)
    assert back == c and back.apply(250.0) == c.apply(250.0)
    json.loads(latest.read_text(encoding="utf-8"))
    r = tl.report(c)
    assert "mm" in r["text"] and "örnek" in r["text"] and "%" in r["text"]
    assert r["n_samples"] == c.n_samples
