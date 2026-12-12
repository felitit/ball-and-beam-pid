"""Doğrulama raporu: kaydedilmiş basamak CSV'sinden gerçek-model üst üste çizim (PNG) ve
metrik tablosu (JSON). GUI'siz: matplotlib Figure API'si (Agg), Qt yok."""

import json
import math
import os
from dataclasses import asdict
from pathlib import Path

import numpy as np
from matplotlib.figure import Figure

from ballbeam.app_core import load_csv
from ballbeam.metrics import compare_metrics, step_metrics
from ballbeam.params import BeamParams, band_mm
from ballbeam.sim import simulate_closed_loop

TS = 0.01                   # cihaz döngü periyodu (model yeniden üretilirken)
_MIN_SAMPLES = 3
_PRE_SAMPLES = 10           # başlangıç konumu: basamaktan önceki en fazla bu kadar örneğin ortalaması
_STEP_TOL_MM = 1.0          # hedefteki bundan büyük sıçrama basamak sayılır (metrics._REF_TOL_MM ile aynı)


def _step_index(ref: np.ndarray) -> int:
    """Son sabit-hedef bölümünün ilk örneği (basamak anı); hedef hiç sıçramadıysa 0."""
    jumps = np.flatnonzero(np.abs(np.diff(ref)) > _STEP_TOL_MM)
    return int(jumps[-1]) + 1 if jumps.size else 0


def _json_safe(d: dict[str, float]) -> dict[str, float | None]:
    return {k: (v if math.isfinite(v) else None) for k, v in d.items()}


def _model_curve(data: dict[str, np.ndarray], t: np.ndarray, x0_mm: float,
                 params: BeamParams, gains: tuple[float, float, float]) -> tuple[np.ndarray, bool]:
    """(model_mm, csv_den_mi): CSV'deki model_mm tamamen doluysa o, değilse CSV hedefinden simülasyon."""
    csv_model = data["model_mm"]
    if np.all(np.isfinite(csv_model)):
        return csv_model, True
    t_abs = data["t_s"]
    ref_fn = lambda tt: float(np.interp(tt + t_abs[0], t_abs, data["ref_mm"]))
    res = simulate_closed_loop(params, gains, ref_fn, float(t[-1]), TS, x0_mm)
    return np.interp(t, res.t, res.y), False


def build_report(csv_path: str, params: BeamParams, gains: tuple[float, float, float],
                 out_dir: str) -> dict[str, float]:
    """Temiz basamak CSV'sini okur, `<csv adı>_report.png/.json` yazar, gerçek - model farkını döndürür.

    Yalnız temiz basamak kaydı raporlanır; rampa/sinüs raporu bilerek yoktur. Basamak anı = hedefin
    son sıçradığı örnek (sıçrama yoksa kaydın başı); öncesi atılır, süreler bu andan ölçülür.
    Başlangıç = basamaktan önceki en fazla 10 örneğin ortalaması (öncesi yoksa ilk örnek),
    son değer = son hedef, bant = band_mm(params) (kiriş boyunun %2'si).
    ValueError (dosya yazılmaz): bozuk/boş CSV, basamaktan sonra < 3 örnek, basamaktan sonra hedef
    sabit değil (rampa/sinüs), |son - başlangıç| <= bant (basamak yok).
    """
    data = load_csv(csv_path)
    if len(data["t_s"]) < _MIN_SAMPLES:
        raise ValueError(f"CSV'de en az {_MIN_SAMPLES} örnek gerekli: {len(data['t_s'])} var")
    k = _step_index(data["ref_mm"])
    t_step = float(data["t_s"][k])
    pre_pos = data["pos_mm"][:k]
    data = {name: col[k:] for name, col in data.items()}      # basamaktan önceki bekleme verisi atılır
    if len(data["t_s"]) < _MIN_SAMPLES:
        raise ValueError(f"Basamaktan sonra en az {_MIN_SAMPLES} örnek gerekli: {len(data['t_s'])} var")
    t = data["t_s"] - data["t_s"][0]
    pos, ref = data["pos_mm"], data["ref_mm"]
    final = float(ref[-1])
    if np.max(np.abs(ref - final)) > _STEP_TOL_MM:
        raise ValueError("basamak dışı sinyal: basamaktan sonra hedef sabit değil (rampa/sinüs raporu yok)")
    initial = float(pos[0]) if k == 0 else float(np.mean(pre_pos[-_PRE_SAMPLES:]))
    band = band_mm(params)
    if abs(final - initial) <= band:
        raise ValueError(
            f"basamak yok: |son - başlangıç| = {abs(final - initial):.2f} mm <= bant {band:g} mm")

    model, from_csv = _model_curve(data, t, initial, params, gains)
    real_m = step_metrics(t, pos, initial, final, band)       # ValueError: basamak yok vb.
    model_m = step_metrics(t, model, initial, final, band)
    diff = compare_metrics(model_m, real_m)

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    stem = Path(csv_path).stem + "_report"

    fig = Figure(figsize=(9, 5), dpi=100)
    ax = fig.add_subplot()
    ax.plot(t, ref, color="0.5", linestyle="--", label="Hedef")
    ax.plot(t, pos, color="tab:blue", label="Gerçek")
    ax.plot(t, model, color="tab:orange", label="Model")
    ax.axhspan(final - band, final + band, color="tab:green", alpha=0.12, label="Yerleşme bandı")
    ax.set_xlabel("Zaman (s)")
    ax.set_ylabel("Konum (mm)")
    src = "CSV modeli" if from_csv else f"Kp={gains[0]:g}, Ki={gains[1]:g}, Kd={gains[2]:g}"
    ax.set_title(f"Gerçek ve model basamak yanıtı ({src})")
    ax.grid(True, alpha=0.3)
    ax.legend(loc="best")
    fig.tight_layout()
    fig.savefig(out / f"{stem}.png")

    doc = {
        "csv": os.path.basename(csv_path),
        "model_source": "csv" if from_csv else "simulation",
        "gains": None if from_csv else list(gains),   # CSV modeli bu kazançlarla üretilmedi
        "params": asdict(params),
        "t_step_s": t_step,
        "band_mm": band,
        "initial_mm": initial,
        "final_mm": final,
        "model": _json_safe(asdict(model_m)),
        "real": _json_safe(asdict(real_m)),
        "diff": _json_safe(diff),
    }
    (out / f"{stem}.json").write_text(
        json.dumps(doc, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
    return diff
