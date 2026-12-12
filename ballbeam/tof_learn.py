"""Tel temaslı anlardan ToF hata modelini öğrenme (Qt'siz; dizi/CSV girdisi).

F kaydı (protokol v2.2): t_ms, adc, tof_mm, x_hat, v_hat, u_deg, used (bit0=ToF, bit1=tel).
Hedef e = x_tel - x_tof_lin; model tof_mm'in fonksiyonu olan N düğümlü LUT (firmware'e taşınabilir).
"""

from __future__ import annotations

import csv
import json
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

import numpy as np

FUSION_COLUMNS = ("t_ms", "adc", "tof_mm", "x_hat", "v_hat", "u_deg", "used")
DEFAULT_DIR = Path("data/fusion")
USED_TOF, USED_TEL = 1, 2
MIN_SAMPLES = 300
MIN_COVERAGE = 0.4
N_KNOTS = 8
V_MAX_MM_S = 150.0
MAX_TEL_GAP_MS = 40.0       # iki tel örneği arası bundan uzaksa aradeğerleme yapılmaz
SESSION_GAP_MS = 1000.0
COVERAGE_BINS = 20
COVERAGE_MIN_PER_BIN = 5
MIN_NODE_WEIGHT = 5.0       # düğümün hat-ağırlık toplamı bundan azsa komşuya bağlanır
SMOOTH_LAMBDA = 1e-3
CV_FOLDS = 5


def _columns(data) -> dict[str, np.ndarray]:
    return {k: np.asarray(data[k], dtype=float) for k in FUSION_COLUMNS}


class FusionLog:
    def __init__(self, directory=DEFAULT_DIR):
        self.dir = Path(directory)

    def write(self, data, stamp: str | None = None) -> Path:
        cols = _columns(data)
        self.dir.mkdir(parents=True, exist_ok=True)
        stamp = stamp or datetime.now().strftime("%Y%m%d_%H%M%S")
        path = self.dir / f"fusion_{stamp}.csv"
        with path.open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(FUSION_COLUMNS)
            for row in zip(*(cols[k] for k in FUSION_COLUMNS)):
                w.writerow([repr(float(v)) for v in row])
        return path

    @staticmethod
    def read(path) -> dict[str, np.ndarray]:
        with Path(path).open(newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        return {k: np.array([float(r[k]) for r in rows]) for k in FUSION_COLUMNS}

    def merge(self, paths=None) -> dict[str, np.ndarray]:
        """Oturumları birleştirir; t_ms ardışık olacak biçimde kaydırılır."""
        paths = sorted(self.dir.glob("fusion_*.csv")) if paths is None else list(paths)
        parts, offset = [], 0.0
        for p in paths:
            d = self.read(p)
            if len(d["t_ms"]) == 0:
                continue
            t = d["t_ms"] - d["t_ms"][0] + offset
            parts.append({**d, "t_ms": t})
            offset = t[-1] + SESSION_GAP_MS
        if not parts:
            return {k: np.array([]) for k in FUSION_COLUMNS}
        return {k: np.concatenate([p[k] for p in parts]) for k in FUSION_COLUMNS}


def _tel_series(d, tel_k, tel_b):
    used = d["used"].astype(int)
    ok = ((used & USED_TEL) != 0) & (d["adc"] > 0)
    return d["t_ms"][ok], tel_k * d["adc"][ok] + tel_b


def _tel_at(t_tel, x_tel, t_query, max_gap=MAX_TEL_GAP_MS):
    """Tel konumunu t_query'de doğrusal aradeğerler; komşu örnekler uzaksa NaN."""
    out = np.full(len(t_query), np.nan)
    if len(t_tel) < 2:
        return out
    i = np.searchsorted(t_tel, t_query)
    inside = (i > 0) & (i < len(t_tel))
    lo, hi = np.clip(i - 1, 0, len(t_tel) - 1), np.clip(i, 0, len(t_tel) - 1)
    near = inside & ((t_tel[hi] - t_tel[lo]) <= max_gap)
    out[near] = np.interp(t_query[near], t_tel, x_tel)
    return out


def select_training(data, tel_k, tel_b, delay_ms=0.0, vmax=V_MAX_MM_S, tof_k=1.0, tof_b=0.0):
    """Eğitim çiftleri: taze ToF, gecikme telafili tel konumu, |v| < vmax."""
    d = _columns(data)
    t_tel, x_tel = _tel_series(d, tel_k, tel_b)
    fresh = d["tof_mm"] >= 0
    x_ref = _tel_at(t_tel, x_tel, d["t_ms"] - delay_ms)
    keep = fresh & np.isfinite(x_ref) & (np.abs(d["v_hat"]) < vmax)
    tof = d["tof_mm"][keep]
    return {"t_ms": d["t_ms"][keep], "tof_mm": tof, "v": d["v_hat"][keep],
            "x_tel": x_ref[keep], "e": x_ref[keep] - (tof_k * tof + tof_b)}


def _hat_matrix(x, knots):
    n = len(knots)
    h = np.zeros((len(x), n))
    xc = np.clip(x, knots[0], knots[-1])
    j = np.clip(np.searchsorted(knots, xc, side="right") - 1, 0, n - 2)
    w = (xc - knots[j]) / (knots[j + 1] - knots[j])
    h[np.arange(len(x)), j] = 1 - w
    h[np.arange(len(x)), j + 1] = w
    return h


def fit_piecewise(x, e, knots, lam=SMOOTH_LAMBDA, min_weight=MIN_NODE_WEIGHT):
    """Düzenlileştirilmiş EKK parçalı doğrusal LUT; az veri düğümleri en yakın dolu düğüme bağlanır."""
    x, e, knots = np.asarray(x, float), np.asarray(e, float), np.asarray(knots, float)
    n = len(knots)
    h = _hat_matrix(x, knots)
    supported = np.flatnonzero(h.sum(axis=0) >= min_weight)
    if len(supported) == 0:
        return np.zeros(n)
    nearest = np.abs(np.arange(n)[:, None] - supported[None, :]).argmin(axis=1)
    m = np.zeros((n, len(supported)))
    m[np.arange(n), nearest] = 1.0
    a = h @ m
    d2 = np.diff(np.eye(n), n=2, axis=0) @ m
    reg = lam * len(x) / n * d2
    sol = np.linalg.lstsq(np.vstack([a, reg]), np.concatenate([e, np.zeros(len(reg))]), rcond=None)[0]
    return m @ sol


def fit_poly_lut(x, e, knots, degree):
    lo, hi = knots[0], knots[-1]

    def scale(v):
        return 2 * (np.asarray(v, float) - lo) / (hi - lo) - 1

    coef = np.polynomial.polynomial.polyfit(scale(x), e, degree)
    return np.polynomial.polynomial.polyval(scale(knots), coef)


def _fitters(knots):
    return {
        "poly2": lambda x, e: fit_poly_lut(x, e, knots, 2),
        "poly3": lambda x, e: fit_poly_lut(x, e, knots, 3),
        "pwl": lambda x, e: fit_piecewise(x, e, knots),
    }


def _rms(v):
    return float(np.sqrt(np.mean(np.square(v)))) if len(v) else 0.0


def estimate_delay_ms(data, tel_k, tel_b, max_delay_ms=60.0, step_ms=5.0, n_knots=N_KNOTS):
    """ToF gecikmesi: telafi sonrası model artığı en küçük olan gecikme (hız süzgeci yok)."""
    best, best_rms = 0.0, np.inf
    for delay in np.arange(0.0, max_delay_ms + step_ms / 2, step_ms):
        sel = select_training(data, tel_k, tel_b, delay_ms=delay, vmax=np.inf)
        if len(sel["tof_mm"]) < 20:
            continue
        knots = np.linspace(sel["tof_mm"].min(), sel["tof_mm"].max(), n_knots)
        off = fit_piecewise(sel["tof_mm"], sel["e"], knots)
        rms = _rms(sel["e"] - np.interp(sel["tof_mm"], knots, off))
        if rms < best_rms - 1e-9:
            best, best_rms = float(delay), rms
    return best


def _coverage(x, lo, hi):
    if hi <= lo or len(x) == 0:
        return 0.0
    counts, _ = np.histogram(x, bins=COVERAGE_BINS, range=(lo, hi))
    return float(np.mean(counts >= COVERAGE_MIN_PER_BIN))


def _cv_rms(fit, x, e, knots, folds=CV_FOLDS):
    """Zaman bloklu k-kat çapraz doğrulama RMS (x zamana göre sıralı)."""
    res = []
    for b in np.array_split(np.arange(len(x)), folds):
        tr = np.setdiff1d(np.arange(len(x)), b)
        res.append(e[b] - np.interp(x[b], knots, fit(x[tr], e[tr])))
    return _rms(np.concatenate(res))


@dataclass(frozen=True)
class ToFCorrection:
    knots_mm: tuple
    offsets_mm: tuple
    rms_before: float
    rms_after: float
    n_samples: int
    coverage: float
    date: str
    model: str = "none"
    delay_ms: float = 0.0
    cv_rms: float = 0.0
    tof_k: float = 1.0
    tof_b: float = 0.0
    usable: bool = False
    status: str = "yetersiz_veri"

    def apply(self, tof_mm: float) -> float:
        lin = self.tof_k * tof_mm + self.tof_b
        if not self.usable:
            return lin
        return lin + float(np.interp(tof_mm, self.knots_mm, self.offsets_mm))


def learn(data, tel_k, tel_b, tof_k=1.0, tof_b=0.0, delay_ms=None, vmax=V_MAX_MM_S,
          n_knots=N_KNOTS, now: datetime | None = None) -> ToFCorrection:
    d = _columns(data)
    if delay_ms is None:
        delay_ms = estimate_delay_ms(d, tel_k, tel_b, n_knots=n_knots)
    sel = select_training(d, tel_k, tel_b, delay_ms, vmax, tof_k, tof_b)
    fresh = d["tof_mm"][d["tof_mm"] >= 0]
    date = (now or datetime.now()).isoformat(timespec="seconds")
    base = dict(date=date, delay_ms=float(delay_ms), tof_k=tof_k, tof_b=tof_b)
    if len(fresh) == 0:
        return ToFCorrection((), (), 0.0, 0.0, 0, 0.0, **base)
    lo, hi = float(fresh.min()), float(fresh.max())
    knots = np.linspace(lo, hi if hi > lo else lo + 1.0, n_knots)
    x, e = sel["tof_mm"], sel["e"]
    n, cov, before = len(x), _coverage(x, lo, hi), _rms(e)
    zero = tuple(0.0 for _ in knots)
    if n < MIN_SAMPLES or cov < MIN_COVERAGE:
        return ToFCorrection(tuple(map(float, knots)), zero, before, before, n, cov, **base)
    order = np.argsort(sel["t_ms"], kind="stable")
    x, e = x[order], e[order]
    fitters = _fitters(knots)
    scores = {name: _cv_rms(f, x, e, knots) for name, f in fitters.items()}
    name = min(scores, key=scores.get)
    if scores[name] >= before:
        return ToFCorrection(tuple(map(float, knots)), zero, before, before, n, cov,
                             cv_rms=scores[name], status="iyilestirme_yok", **base)
    off = fitters[name](x, e)
    after = _rms(e - np.interp(x, knots, off))
    return ToFCorrection(tuple(map(float, knots)), tuple(map(float, off)), before, after, n, cov,
                         model=name, cv_rms=scores[name], usable=True, status="ok", **base)


def save_correction(c: ToFCorrection, directory=DEFAULT_DIR, stamp: str | None = None) -> Path:
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    stamp = stamp or datetime.now().strftime("%Y%m%d_%H%M%S")
    text = json.dumps(asdict(c), ensure_ascii=False, indent=2)
    (directory / f"tof_correction_{stamp}.json").write_text(text, encoding="utf-8")
    latest = directory / "tof_correction_latest.json"
    latest.write_text(text, encoding="utf-8")
    return latest


def load_correction(path) -> ToFCorrection:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    raw["knots_mm"], raw["offsets_mm"] = tuple(raw["knots_mm"]), tuple(raw["offsets_mm"])
    return ToFCorrection(**raw)


def report(c: ToFCorrection) -> dict:
    pct = round(100 * c.coverage)
    if c.status == "yetersiz_veri":
        text = (f"Yetersiz veri: {c.n_samples} örnek, menzilin %{pct} kadarı "
                f"(en az {MIN_SAMPLES} örnek ve %{round(100 * MIN_COVERAGE)} gerekli); düzeltme uygulanmadı.")
    elif c.status == "iyilestirme_yok":
        text = (f"ToF hatası {c.rms_before:.2f} mm; model çapraz doğrulamada iyileşme "
                f"sağlamadı ({c.n_samples} örnek); düzeltme uygulanmadı.")
    else:
        text = (f"ToF hatası {c.rms_before:.2f} mm → {c.rms_after:.2f} mm "
                f"({c.n_samples} örnek, menzilin %{pct} kadarı, model {c.model}, "
                f"çapraz doğrulama {c.cv_rms:.2f} mm).")
    return {"rms_before": c.rms_before, "rms_after": c.rms_after, "n_samples": c.n_samples,
            "coverage": c.coverage, "usable": c.usable, "status": c.status,
            "model": c.model, "delay_ms": c.delay_ms, "text": text}
