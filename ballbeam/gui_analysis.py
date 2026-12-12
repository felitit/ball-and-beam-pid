"""MainWindow'un analiz ve çizim yarısı: metrik, bozucu işareti, eğri güncelleme (GUI iş parçacığı)."""

import math
from dataclasses import asdict

import numpy as np
import pyqtgraph as pg

from ballbeam import gui_theme as theme
from ballbeam.gui_control import METRIC_ROWS
from ballbeam.gui_widgets import fmt_display
from ballbeam.metrics import Disturbance, compare_metrics, detect_disturbances, step_metrics
from ballbeam.params import BeamParams, band_mm

BAND_MM = band_mm(BeamParams())  # kiriş uzunluğunun %2'si (500 mm: 10 mm)
ANALYSIS_PERIOD_S = 1.0          # metrik/bozucu hesabı: veri zamanında en fazla saniyede bir


def empty_metrics() -> dict[str, dict[str, float]]:
    return {"model": {}, "real": {}, "diff": {}}


class AnalysisMixin:
    def _reset_analysis(self) -> None:
        self._model = None
        self._model_metrics = None
        self._step = None                       # (t0, initial, final, horizon)
        self._step_done = False                 # son hesap yapıldı ya da başlangıç tampondan düştü
        self.last_metrics = empty_metrics()
        self.disturbances: list[Disturbance] = []
        self._last_analysis_t = -math.inf
        if hasattr(self, "_errors"):
            self._refresh_metrics_view()
            self._refresh_disturbance_view()

    def _analyze(self) -> None:
        t = self._arrays["t_s"]
        if len(t) < 3 or t[-1] - self._last_analysis_t < ANALYSIS_PERIOD_S:
            return
        self._last_analysis_t = float(t[-1])
        pos = self._arrays["pos"]
        try:
            self.disturbances = detect_disturbances(t, self._arrays["ref"], pos)
        except ValueError:
            pass                                # t kesin artmıyor vb.: önceki sonuç kalır
        if self._step is not None and not self._step_done:
            t0, initial, final, horizon = self._step
            if t[0] > t0:                       # yanıtın başı tampondan düştü: son iyi değerler kalır
                self._step_done = True
            else:
                sel = (t >= t0) & (t <= t0 + horizon)
                if sel.sum() >= 3:
                    try:
                        real = step_metrics(t[sel], pos[sel], initial, final, BAND_MM)
                        self.last_metrics["real"] = asdict(real)
                        self.last_metrics["diff"] = compare_metrics(self._model_metrics, real)
                    except ValueError:
                        pass
                self._step_done = t[-1] >= t0 + horizon     # ufuk doldu: son hesap, sonra dondur
        self._refresh_metrics_view()
        self._refresh_disturbance_view()

    def _refresh_metrics_view(self) -> None:
        for col, key in enumerate(("model", "real", "diff")):
            for row, (field, _, pattern) in enumerate(METRIC_ROWS):
                value = self.last_metrics[key].get(field)
                text = fmt_display(value, "{:+.2f}" if key == "diff" else pattern)
                self._metric_cells[row][col].setText(text)

    def _refresh_disturbance_view(self) -> None:
        pens = theme.series_pens(theme.active_scheme())
        color = theme.tokens(theme.active_scheme())["bad"]
        for line in self._dist_lines:
            self._plot_pos.removeItem(line)
        self._dist_lines = []
        rows = []
        for d in self.disturbances:
            text = f"Bozucu {d.peak_dev_mm:.0f} mm"
            self._dist_lines.append(pg.InfiniteLine(
                pos=d.t_start, angle=90, pen=pens["disturbance"], label=text,
                labelOpts={"position": 0.92, "color": color, "movable": False}))
            rec = fmt_display(d.recovery_s, "{:.1f} s")
            rows.append(f"t={d.t_start:.1f} s · {d.peak_dev_mm:.0f} mm · toparlanma {rec}")
        for line in self._dist_lines:
            self._plot_pos.addItem(line)
        self._dist_label.setText("\n".join(rows) if rows else "Bozucu yok")

    def _draw(self) -> None:
        a, m = self._arrays, self._model
        t = a["t_s"]
        self._c_ref.setData(t, a["ref"])
        self._c_pos.setData(t, a["pos"])
        self._c_u.setData(t, a["u"])
        self._control.c_band_hi.setData(t, a["ref"] + self._tol_mm)
        self._control.c_band_lo.setData(t, a["ref"] - self._tol_mm)
        self._c_model.setData(*((m.t, m.y) if m else (np.empty(0), np.empty(0))))
        win = self._window_s()
        hi = max(float(win), float(t[-1])) if len(t) else float(win)
        self._plot_pos.setXRange(hi - win, hi, padding=0)
