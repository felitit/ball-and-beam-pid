"""Arayüzsüz uygulama çekirdeği: telemetri tamponu, model katmanı, CSV kaydı/okuma. Qt yok."""

import csv
import math
import os
from collections import deque
from pathlib import Path
from typing import Callable

import numpy as np

from ballbeam.params import BeamParams
from ballbeam.protocol import Telemetry
from ballbeam.sim import SimResult, simulate_closed_loop

CSV_HEADER = ("t_s", "ref_mm", "pos_mm", "u_deg", "model_mm")


class DataBuffer:
    """Sınırlı bellekli telemetri tamponu; segment değişince (ya da zaman geri giderse) sıfırlanır."""

    def __init__(self, maxlen: int = 6000):
        if maxlen < 1:
            raise ValueError(f"maxlen >= 1 olmalı: {maxlen}")
        self._rows: deque[tuple[float, float, float, float]] = deque(maxlen=maxlen)
        self._segment: int | None = None
        self._t0_ms = 0
        self._last: Telemetry | None = None
        self._reset_count = 0

    def __len__(self) -> int:
        return len(self._rows)

    @property
    def last(self) -> Telemetry | None:
        return self._last

    @property
    def reset_count(self) -> int:
        return self._reset_count

    def clear(self) -> None:
        self._rows.clear()
        self._last = None

    def append(self, tel: Telemetry, segment: int) -> None:
        if self._segment is None:
            self._segment = segment
        elif segment != self._segment or (self._last is not None and tel.t_ms < self._last.t_ms):
            self.clear()
            self._segment = segment
            self._reset_count += 1
        if self._last is None:
            self._t0_ms = tel.t_ms
        self._rows.append(((tel.t_ms - self._t0_ms) / 1000.0, tel.ref_mm, tel.pos_mm, tel.u_deg))
        self._last = tel

    def arrays(self) -> dict[str, np.ndarray]:
        a = np.array(self._rows, dtype=np.float64).reshape(-1, 4)
        return {"t_s": a[:, 0].copy(), "ref": a[:, 1].copy(),
                "pos": a[:, 2].copy(), "u": a[:, 3].copy()}


class ModelOverlay:
    """Modelin tahmini; simülasyon simulate_closed_loop üzerinden yapılır."""

    def __init__(self, params: BeamParams, ts: float = 0.01):
        if not math.isfinite(ts) or ts <= 0:
            raise ValueError(f"ts sonlu ve > 0 olmalı: {ts}")
        self._params = params
        self._ts = ts

    def predict(self, signal: Callable[[float], float], gains: tuple[float, float, float],
                x0_mm: float, t_end: float) -> SimResult:
        if not math.isfinite(x0_mm):
            raise ValueError(f"x0_mm sonlu olmalı: {x0_mm}")
        if not math.isfinite(t_end) or t_end < 0:
            raise ValueError(f"t_end sonlu ve >= 0 olmalı: {t_end}")
        return simulate_closed_loop(self._params, gains, signal, t_end, self._ts, x0_mm)


def save_csv(path: str | os.PathLike, buf: DataBuffer, model: SimResult | None) -> None:
    """Tamponu CSV'ye yazar; model_mm, modelin y değerinin t_s'te doğrusal ara değeridir.

    Model zaman aralığı dışındaki satırlarda model_mm boştur. Yazım atomiktir (.tmp + os.replace).
    """
    a = buf.arrays()
    n = len(a["t_s"])
    model_cells = [""] * n
    if model is not None and len(model.t) > 0:
        t = np.asarray(model.t, dtype=np.float64)
        y = np.interp(a["t_s"], t, np.asarray(model.y, dtype=np.float64))
        inside = (a["t_s"] >= t[0]) & (a["t_s"] <= t[-1]) & np.isfinite(y)
        model_cells = [repr(float(v)) if ok else "" for v, ok in zip(y, inside)]
    path = os.fspath(path)
    tmp = path + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(CSV_HEADER)
            for i in range(n):
                w.writerow([repr(float(a["t_s"][i])), repr(float(a["ref"][i])),
                            repr(float(a["pos"][i])), repr(float(a["u"][i])), model_cells[i]])
        os.replace(tmp, path)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def _cell(s: str, line: int, name: str, allow_blank: bool) -> float:
    if s == "":
        if allow_blank:
            return math.nan
        raise ValueError(f"satır {line}: {name} boş")
    try:
        v = float(s)
    except ValueError:
        raise ValueError(f"satır {line}: {name} sayı değil: {s!r}") from None
    if not math.isfinite(v):
        raise ValueError(f"satır {line}: {name} sonlu değil: {s!r}")
    return v


def load_csv(path: str | os.PathLike) -> dict[str, np.ndarray]:
    """save_csv çıktısını okur; başlık ya da satır bozuksa ValueError (kısmi veri dönmez)."""
    cols: list[list[float]] = [[] for _ in CSV_HEADER]
    with open(Path(path), encoding="utf-8-sig", newline="") as f:
        r = csv.reader(f)
        if next(r, None) != list(CSV_HEADER):
            raise ValueError(f"CSV başlığı beklenen değil: {','.join(CSV_HEADER)}")
        for row in r:
            line = r.line_num
            if len(row) != len(CSV_HEADER):
                raise ValueError(f"satır {line}: {len(CSV_HEADER)} alan beklenir, {len(row)} var")
            for i, name in enumerate(CSV_HEADER):
                cols[i].append(_cell(row[i], line, name, allow_blank=(name == "model_mm")))
    return {name: np.array(c, dtype=np.float64) for name, c in zip(CSV_HEADER, cols)}


TOL_DEFAULT_MM = 0.0   # tezgah 2026-12-03: bant merkezde PID cikisini 0 yapip bilyeyi uyutuyordu (firmware acilisi 15)
TOL_MAX_MM = 100.0
# Servo yumuşatma (protokol v2.4 SLEW/ULIM): tezgâh 2026-12-02, servo hızlanınca bilye sekip tel ölçümü bozuluyordu;
# benzetimde 40 °/s ve ±10 ° ile ±15 mm bantta kalma %84 (120 °/s, ±30 ° ile aynı), servo çok daha yumuşak.
SLEW_DEFAULT_DEG_S, SLEW_MIN_DEG_S, SLEW_MAX_DEG_S = 45.0, 10.0, 300.0
ULIM_DEFAULT_DEG, ULIM_MIN_DEG, ULIM_MAX_DEG = 13.0, 1.0, 30.0
BAND_WINDOW_S = 10.0


class BandTracker:
    """Son `window_s` saniyedeki RUN tick'lerinin kaçı |pos - ref| <= tol (Qt'siz).

    Tick'ler ref ile birlikte saklanır; tol sorgu anında verilir, ref değişimi ve tol ayarı geriye dönük doğru kalır.
    """

    def __init__(self, window_s: float = BAND_WINDOW_S):
        self._window_s = window_s
        self._ticks: deque[tuple[float, float, float]] = deque()    # yalnız RUN: (t_s, ref, pos)
        self._last_t = -math.inf
        self._running = False

    def reset(self) -> None:
        self._ticks.clear()
        self._last_t = -math.inf
        self._running = False

    def add(self, t_s: float, ref_mm: float, pos_mm: float, state: str) -> None:
        if t_s < self._last_t:                     # zaman geri gitti: cihaz yeniden başladı
            self.reset()
        self._last_t = t_s
        self._running = state == "RUN"
        if self._running:
            self._ticks.append((t_s, ref_mm, pos_mm))
        while self._ticks and self._ticks[0][0] < t_s - self._window_s:
            self._ticks.popleft()

    def percent(self, tol_mm: float) -> float | None:
        """0..100; RUN değilse ya da pencerede RUN tick'i yoksa None."""
        if not self._running or not self._ticks:
            return None
        inside = sum(abs(p - r) <= tol_mm for _, r, p in self._ticks)
        return 100.0 * inside / len(self._ticks)
