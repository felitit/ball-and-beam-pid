"""Kimlik tespiti: acik cevrim ANG basamak verisinden k_s, tau ve servo ofseti uydurma.

Model (params.py ile ayni, plant_ss_discrete ZOH, durum [x, v, phi]):
    x'' = K_b * k_s * (phi + ang0),   phi' = (ang - phi) / tau
`K_b` p0'dan sabit alinir; uydurulan `k_s` bu yuzden K_b*k_s carpimini tasiyan
ETKIN orandir. Konum mm, aci derece.

Kurallar (varsayimlar):
- Her segment kendi baslangic x0 (mm) ve v0 (mm/s) degerine sahiptir (serbest);
  k_s, tau, ang0 butun segmentlerde ortaktir.
- Servo baslangic durumu: segment basinda komuta yerlesmis, phi(0) = ang[bas].
  Bu yuzden her segment, ANG sabitken (ornegin ~0.2 s ANG=0) baslamali ve basamak
  sonra gelmelidir; aksi halde gecis, x0/v0 tarafindan yanlis emilir.
- ang0, komuta eklenen sabit ofset olarak modellenir (theta = k_s*(phi + ang0)).
- Ornek zamanlamasi simulate_closed_loop ile aynidir: y[k], ang[k] uygulanmadan
  onceki durumdur (ZOH: ang[k] [t_k, t_k+1) boyunca sabit).
- Top kiriste kalir (kenara carpma/kirpma yok); segment verisi buna uygun olmali.

Deney tasarimi uyarilari (15b icin ZORUNLU okuma):
- Tek yonlu tek basamak tau'yu v0 ile karistirir (basamak sonrasi cizgisel terim
  v0'a emilir): tek basamakla tau ~%20 sapar. Segment basinda ANG=0 kolu ve
  +A / -A (basamak + geri donus veya cift darbe) kullan; 12 tohumda en kotu sapma ~%6.
- ang0'in k_s'e sizmasi tasarima baglidir: dengeli (toplam genlik ~0, orn. +-3/+-6)
  tasarimda sabit ang0 k_s'i bozmaz, dengesiz (pozitif agirlikli) tasarimda k_s
  %12-25 sapar. fit_ang0=True (varsayilan) her iki durumda guvenlidir.
- Modelde YOK: servo hiz siniri (300 derece/s; fake_esp32 tick basina 3 derece uygular)
  ve olu bant/bosluk. +-6 derece darbe adimlarinda hiz siniri tau'yu bozabilir;
  gercek veriden once fake_esp32 ile de denenmeli.
- Uydurma kalitesi: rms_mm'e ve FitResult.warnings'e bak; yakinsama basarisizligi ve sinira
  yapisma (k_s [1e-3, 2], tau [1e-3, 1]) uyari olarak doner (bos tuple = uyari yok).
- Segmentler ortusemez/yinelenemez; her segment kendi icinde duzgun ornekli olmali,
  segmentler arasi zaman boslugu serbest (ortak periyot sart).
"""

from dataclasses import dataclass, replace

import numpy as np
from scipy import signal
from scipy.optimize import least_squares

from ballbeam.params import BeamParams, ball_gain, plant_ss_discrete

_MIN_SEG = 10
# Parametre olcekleri: k_s ~0.1, tau ~0.05, ang0 ~1 derece, x0 ~10 mm, v0 ~10 mm/s
_X_SCALE_SHARED = (0.1, 0.05, 1.0)
_X_SCALE_X0, _X_SCALE_V0 = 10.0, 10.0
_K_S_BOUNDS = (1e-3, 2.0)
_TAU_BOUNDS = (1e-3, 1.0)
_BOUND_FACTOR = 1.5       # sinira bu carpan kadar yakin (log olcekte) sonuc yapisma sayilir
_TS_REL_TOL = 1e-3        # ornekleme periyodu duzgunluk ve segmentler arasi esitlik toleransi


@dataclass(frozen=True)
class FitResult:
    params: BeamParams
    ang0_deg: float
    x0_mm: np.ndarray
    v0_mm_s: np.ndarray
    rms_mm: float
    warnings: tuple[str, ...] = ()


def _segment_bounds(segments, n: int) -> list[tuple[int, int]]:
    if not segments:
        raise ValueError("en az bir segment gerekli")
    out = []
    for s in segments:
        if s.step not in (None, 1):
            raise ValueError(f"segment adimi 1 olmali: {s}")
        if s.start is None or s.stop is None or s.start < 0 or s.stop > n:
            raise ValueError(f"segment sinirlari [0, {n}] icinde ve acik olmali: {s}")
        if s.stop - s.start < _MIN_SEG:
            raise ValueError(f"segment en az {_MIN_SEG} ornek olmali: {s}")
        out.append((s.start, s.stop))
    ordered = sorted(out)
    for (_, prev_stop), (next_start, _) in zip(ordered, ordered[1:]):
        if next_start < prev_stop:
            raise ValueError(f"segmentler ortusuyor veya yinelenmis: {out}")
    return out


def _segment_period(t: np.ndarray, bounds: list[tuple[int, int]]) -> float:
    """Her segment icinde duzgun ornekleme ve segmentler arasi ortak periyot; ts dondurur."""
    periods = []
    for a, b in bounds:
        dt = np.diff(t[a:b])
        ts = float(np.mean(dt))
        if ts <= 0 or np.max(np.abs(dt - ts)) > _TS_REL_TOL * ts:
            raise ValueError(f"segment [{a}, {b}) icinde t duzgun ve artan ornekli olmali")
        periods.append(ts)
    ts = float(np.mean(periods))
    if max(abs(p - ts) for p in periods) > _TS_REL_TOL * ts:
        raise ValueError(f"segmentlerin ornekleme periyodu ayni olmali: {periods}")
    return ts


def _fit_warnings(sol, k_s: float, tau: float) -> tuple[str, ...]:
    out = []
    if not sol.success:
        out.append(f"yakinsama basarisiz: {sol.message}")
    for name, v, (lo, hi) in (("k_s", k_s, _K_S_BOUNDS), ("tau", tau, _TAU_BOUNDS)):
        if v <= lo * _BOUND_FACTOR or v >= hi / _BOUND_FACTOR:
            out.append(f"{name}={v:.4g} siniri [{lo:g}, {hi:g}] civarinda (yapisma): sonuc guvenilmez")
    return tuple(out)


def _forced_response_mm(p: BeamParams, ts: float, ang_deg: np.ndarray, ang0_deg: float) -> np.ndarray:
    """x(0)=v(0)=0 baslangicli konum cevabi [mm]; servo ang[0]+ang0'da yerlesmis.

    Dogrusal ayristirma: sabit u0 = ang[0]+ang0 icin x = a*(k*ts)^2/2 (a = K_b*k_s*u0,
    ZOH altinda tam); kalan (u - u0) sifir baslangicli cevap lfilter ile (ss2tf).
    """
    ad, bd, cd = plant_ss_discrete(p, ts)
    u = np.radians(ang_deg + ang0_deg)
    num, den = signal.ss2tf(ad, bd, cd, np.zeros((1, 1)))
    k = np.arange(len(u))
    a0 = ball_gain(p) * p.k_s * u[0]
    x = 0.5 * a0 * (k * ts) ** 2 + signal.lfilter(num[0], den, u - u[0])
    return x * 1000.0


def fit_plant(t: np.ndarray, ang_deg: np.ndarray, y_mm: np.ndarray, p0: BeamParams,
              segments: list[slice], *, fit_ang0: bool = True) -> FitResult:
    """Segmentlerde birlesik en kucuk kareler ile k_s, tau, ang0 ve segment x0/v0 uydurur.

    `fit_ang0=False` ang0'i 0'da sabit tutur (yalniz tani/test icin: ang0 serbestligi
    gerektigini gostermek). Kalinti = (model - y_mm), butun segmentler birlestirilmis.
    """
    t = np.asarray(t, dtype=float)
    ang = np.asarray(ang_deg, dtype=float)
    y = np.asarray(y_mm, dtype=float)
    if not (t.ndim == ang.ndim == y.ndim == 1 and len(t) == len(ang) == len(y)):
        raise ValueError("t, ang_deg ve y_mm 1 boyutlu ve ayni uzunlukta olmali")
    if not (np.all(np.isfinite(t)) and np.all(np.isfinite(ang)) and np.all(np.isfinite(y))):
        raise ValueError("t, ang_deg ve y_mm sonlu degerler icermeli")
    if len(t) < 2:
        raise ValueError("en az 2 ornek gerekli")
    bounds_idx = _segment_bounds(segments, len(t))
    ts = _segment_period(t, bounds_idx)
    n_seg = len(bounds_idx)
    n_shared = 3 if fit_ang0 else 2

    def unpack(q):
        ang0 = q[2] if fit_ang0 else 0.0
        return q[0], q[1], ang0, q[n_shared:n_shared + n_seg], q[n_shared + n_seg:]

    def residual(q):
        k_s, tau, ang0, x0, v0 = unpack(q)
        p = replace(p0, k_s=k_s, tau=tau)
        res = []
        for i, (a, b) in enumerate(bounds_idx):
            t_rel = t[a:b] - t[a]
            model = _forced_response_mm(p, ts, ang[a:b], ang0) + x0[i] + v0[i] * t_rel
            res.append(model - y[a:b])
        return np.concatenate(res)

    # Baslangic x0/v0: segment basi dogru uydurmasi (p0'dan bagimsiz)
    x0_init, v0_init = np.empty(n_seg), np.empty(n_seg)
    for i, (a, b) in enumerate(bounds_idx):
        m = min(_MIN_SEG, b - a)
        slope, icpt = np.polyfit(t[a:a + m] - t[a], y[a:a + m], 1)
        x0_init[i], v0_init[i] = icpt, slope
    q0 = np.concatenate([[p0.k_s, p0.tau], [0.0] if fit_ang0 else [], x0_init, v0_init])
    scale = np.concatenate([_X_SCALE_SHARED[:n_shared],
                            np.full(n_seg, _X_SCALE_X0), np.full(n_seg, _X_SCALE_V0)])
    lo = np.concatenate([[_K_S_BOUNDS[0], _TAU_BOUNDS[0]], [-np.inf] if fit_ang0 else [], np.full(2 * n_seg, -np.inf)])
    hi = np.concatenate([[_K_S_BOUNDS[1], _TAU_BOUNDS[1]], [np.inf] if fit_ang0 else [], np.full(2 * n_seg, np.inf)])
    q0 = np.clip(q0, lo + 1e-9, hi - 1e-9)

    sol = least_squares(residual, q0, x_scale=scale, bounds=(lo, hi),
                        xtol=1e-12, ftol=1e-12, gtol=1e-12)
    k_s, tau, ang0, x0, v0 = unpack(sol.x)
    rms = float(np.sqrt(np.mean(sol.fun ** 2)))
    return FitResult(params=replace(p0, k_s=float(k_s), tau=float(tau)), ang0_deg=float(ang0),
                     x0_mm=np.array(x0), v0_mm_s=np.array(v0), rms_mm=rms,
                     warnings=_fit_warnings(sol, float(k_s), float(tau)))
