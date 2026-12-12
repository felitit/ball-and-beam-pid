"""Basamak yanıtı metrikleri ve bozucu etki tespiti (saf numpy).

Zamanlar saniye, konum/hata mm. Basamak t[0]'da uygulanmış sayılır ve
dönen tüm süreler t[0]'a göre görelidir.
"""

from dataclasses import dataclass

import numpy as np

_EPS = 1e-9
_LOOKBACK_S = 0.2  # bozucu etki tespitinde geriye bakış penceresi
_REF_TOL_MM = 1.0  # pencere içinde hedef bundan fazla değiştiyse olay sayılmaz
_HOLD_S = 0.3  # toparlanma için bandın içinde kalma süresi


@dataclass(frozen=True)
class StepMetrics:
    overshoot_pct: float
    rise_time_s: float
    settling_time_s: float
    steady_state_error_mm: float


@dataclass(frozen=True)
class Disturbance:
    t_start: float
    peak_dev_mm: float
    recovery_s: float


def _arrays(*arrays):
    out = [np.asarray(a, dtype=float) for a in arrays]
    n = len(out[0])
    for a in out:
        if a.ndim != 1 or len(a) != n:
            raise ValueError("diziler 1 boyutlu ve ayni uzunlukta olmali")
        if not np.all(np.isfinite(a)):
            raise ValueError("diziler sonlu degerler icermeli")
    if n < 3:
        raise ValueError("en az 3 ornek gerekli")
    if np.any(np.diff(out[0]) <= 0):
        raise ValueError("t kesin artan olmali")
    return out


def _crossing_time(t, p, level):
    """p'nin level'i ilk kez gectigi an (dogrusal enterpolasyon) veya nan."""
    idx = np.flatnonzero(p >= level)
    if idx.size == 0:
        return float("nan")
    i = int(idx[0])
    if i == 0:
        return float(t[0])
    frac = (level - p[i - 1]) / (p[i] - p[i - 1])
    return float(t[i - 1] + frac * (t[i] - t[i - 1]))


def step_metrics(t, y, initial_mm: float, final_mm: float, band_mm: float) -> StepMetrics:
    t, y = _arrays(t, y)
    if not (np.isfinite(initial_mm) and np.isfinite(final_mm) and np.isfinite(band_mm)):
        raise ValueError("initial_mm, final_mm ve band_mm sonlu olmali")
    if final_mm == initial_mm:
        raise ValueError("final_mm initial_mm'den farkli olmali")
    if band_mm <= 0:
        raise ValueError("band_mm > 0 olmali")

    p = (y - initial_mm) / (final_mm - initial_mm)
    overshoot = max(0.0, float(p.max()) - 1.0) * 100.0

    t10 = _crossing_time(t, p, 0.1)
    t90 = _crossing_time(t, p, 0.9)
    rise = t90 - t10  # nan, p hic 0.9'a ulasmazsa

    err = np.abs(y - final_mm)
    outside = np.flatnonzero(err > band_mm)
    if outside.size == 0:
        settling = 0.0
    elif outside[-1] == len(t) - 1:
        settling = float("nan")
    else:
        settling = float(t[outside[-1]] - t[0])

    tail = max(1, int(round(0.1 * len(t))))
    sse = float(err[-tail:].mean())
    return StepMetrics(overshoot, float(rise), settling, sse)


def compare_metrics(model: StepMetrics, real: StepMetrics) -> dict[str, float]:
    """Alan basina gercek - model."""
    return {
        "overshoot_pct": real.overshoot_pct - model.overshoot_pct,
        "rise_time_s": real.rise_time_s - model.rise_time_s,
        "settling_time_s": real.settling_time_s - model.settling_time_s,
        "steady_state_error_mm": real.steady_state_error_mm - model.steady_state_error_mm,
    }


def detect_disturbances(
    t, ref, y, threshold_mm: float = 10.0, band_mm: float = 5.0, holdoff_s: float = 3.0
) -> list[Disturbance]:
    """e = |y - ref| son 0.2 s'deki en kucuk e'yi threshold_mm'den fazla asarsa
    (ve ayni pencerede hedef 1 mm'den az degistiyse) olay baslar. Olay, e en az
    0.3 s boyunca band_mm'nin altinda kaldiginda biter; ondan once yeni olay yok.

    Hedef degisimleri ve rampalar, yerlesme asimi bozucu etki sanilmasin diye,
    olaydan onceki max(0.2, holdoff_s) saniyede hedef 1 mm'den fazla
    degistiyse tespiti bastirir (yani degisimden sonra holdoff_s s boyunca).
    """
    t, ref, y = _arrays(t, ref, y)
    if not np.isfinite(holdoff_s) or holdoff_s < 0:
        raise ValueError("holdoff_s sonlu ve >= 0 olmali")
    ref_lookback = max(_LOOKBACK_S, holdoff_s)
    e = np.abs(y - ref)
    n = len(t)

    # next_above[k]: k'dan itibaren ilk e >= band indeksi (yoksa n)
    next_above = np.full(n + 1, n)
    for k in range(n - 1, -1, -1):
        next_above[k] = k if e[k] >= band_mm else next_above[k + 1]

    events: list[Disturbance] = []
    i = 1
    while i < n:
        lo = int(np.searchsorted(t, t[i] - _LOOKBACK_S - _EPS, side="left"))
        if lo >= i:
            i += 1
            continue
        ref_lo = int(np.searchsorted(t, t[i] - ref_lookback - _EPS, side="left"))
        ref_win = ref[ref_lo : i + 1]
        if (
            e[i] - e[lo:i].min() > threshold_mm
            and ref_win.max() - ref_win.min() < _REF_TOL_MM
        ):
            end = None
            for k in range(i, n):
                if e[k] >= band_mm or t[-1] < t[k] + _HOLD_S - _EPS:
                    continue
                if next_above[k] >= n or t[next_above[k]] > t[k] + _HOLD_S + _EPS:
                    end = k
                    break
            last = n - 1 if end is None else end
            events.append(
                Disturbance(
                    t_start=float(t[i]),
                    peak_dev_mm=float(e[i : last + 1].max()),
                    recovery_s=float("nan") if end is None else float(t[end] - t[i]),
                )
            )
            if end is None:
                break
            i = end
        i += 1
    return events
