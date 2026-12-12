"""Sensor kalibrasyonu: ham ADC sayimi -> bilye konumu (mm), saf numpy.

Ham sayim ADS1115 icin 0..65535 (+32768 ofsetli) araligindadir. Sayisal
kosullandirma icin uydurma normalize edilmis u = (sayim - center) / scale
uzerinde yapilir; `coeffs` bu u degiskeninin polinom katsayilaridir
(en yuksek derece basta, np.polyval sirasi) ve `to_mm` ayni donusumu uygular.
"""

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Calibration:
    coeffs: np.ndarray
    rms_mm: float
    center: float = 0.0
    scale: float = 1.0

    def to_mm(self, counts):
        """Sayimi mm'ye cevirir; skaler girdiye float, diziye ndarray doner."""
        c = np.asarray(counts, dtype=float)
        mm = np.polyval(self.coeffs, (c - self.center) / self.scale)
        return float(mm) if mm.ndim == 0 else mm


def fit_calibration(counts, mm, degree: int = 2) -> Calibration:
    """Sayim/mm ciftlerine `degree` dereceli polinom uydurur."""
    x = np.asarray(counts, dtype=float)
    y = np.asarray(mm, dtype=float)
    if x.ndim != 1 or y.ndim != 1 or len(x) != len(y):
        raise ValueError("counts ve mm 1 boyutlu ve ayni uzunlukta olmali")
    if not (np.all(np.isfinite(x)) and np.all(np.isfinite(y))):
        raise ValueError("counts ve mm sonlu degerler icermeli")
    if degree < 1:
        raise ValueError("degree en az 1 olmali")
    if len(x) <= degree:
        raise ValueError(f"degree={degree} icin en az {degree + 1} nokta gerekir")
    if len(np.unique(x)) <= degree:
        raise ValueError(f"degree={degree} icin en az {degree + 1} farkli counts degeri gerekir")

    center = float((x.max() + x.min()) / 2.0)
    scale = float((x.max() - x.min()) / 2.0)
    if scale <= 0.0:
        raise ValueError("counts en az iki farkli deger icermeli")

    u = (x - center) / scale
    coeffs = np.polyfit(u, y, degree)
    rms = float(np.sqrt(np.mean((np.polyval(coeffs, u) - y) ** 2)))
    return Calibration(coeffs=coeffs, rms_mm=rms, center=center, scale=scale)


def fit_linear_two_point(c1: float, mm1: float, c2: float, mm2: float) -> Calibration:
    """Iki (sayim, mm) noktasindan derece 1 kalibrasyon (tampon kalibrasyonu)."""
    return fit_calibration([c1, c2], [mm1, mm2], degree=1)
