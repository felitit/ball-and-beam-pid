"""Referans test sinyalleri (mm). t: sinyal başlangıcından itibaren saniye.

param: rampada mm/s (işaretli), sinüs/karede Hz (> 0), basamakta yok sayılır.
Çıkış her zaman [-ref_limit_mm, +ref_limit_mm] aralığına sınırlanır.
"""

import math
from typing import Callable

NAMES = ("step", "ramp", "sine", "square")


def _clip(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def _cycles(freq: float, t: float) -> float:
    c = freq * t
    return c if math.isfinite(c) else 0.0


def make_signal(name: str, amp_mm: float, param: float, offset_mm: float,
                ref_limit_mm: float) -> Callable[[float], float]:
    if name not in NAMES:
        raise ValueError(f"bilinmeyen sinyal: {name!r}")
    for v in (amp_mm, param, offset_mm, ref_limit_mm):
        if not math.isfinite(v):
            raise ValueError(f"sinyal parametreleri sonlu olmalı: {v}")
    if ref_limit_mm <= 0.0:
        raise ValueError(f"ref_limit_mm > 0 olmalı: {ref_limit_mm}")
    if name in ("sine", "square") and param <= 0.0:
        raise ValueError(f"frekans > 0 olmalı: {param}")

    lim = ref_limit_mm
    a = abs(amp_mm)

    if name == "step":
        def raw(t: float) -> float:
            return offset_mm + amp_mm
    elif name == "ramp":
        def raw(t: float) -> float:
            return offset_mm + _clip(param * t, -a, a)
    elif name == "sine":
        def raw(t: float) -> float:
            return offset_mm + amp_mm * math.sin(2.0 * math.pi * (_cycles(param, t) % 1.0))
    else:
        def raw(t: float) -> float:
            first_half = (_cycles(param, t) % 1.0) < 0.5
            return offset_mm + (amp_mm if first_half else -amp_mm)

    def signal(t: float) -> float:
        return _clip(raw(t), -lim, lim)

    return signal
