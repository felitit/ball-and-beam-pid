"""Ana pencere: üst çubuk, kenar çubuğu ve sayfa yığını. Hesap mantığı app_core, metrics, signals, gui_analysis.

Tek iş parçacığı sözleşmesi: pencere, DeviceClient ve DataBuffer yalnızca GUI iş parçacığında kullanılır.
Testlerin eriştiği düğmeler herkese açıktır: btn_run, btn_stop, btn_apply, btn_signal, btn_reconnect, btn_save.
Sayfa kaydı: `add_page(key, title, widget)`; sayfalar kenar çubuğunda eklenme sırasıyla görünür.
"""

import dataclasses
import math
import os
from dataclasses import asdict
from pathlib import Path

import numpy as np
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QGuiApplication, QKeySequence, QShortcut
from PySide6.QtWidgets import QFileDialog, QMainWindow, QWidget

from pyqtgraph.exporters import ImageExporter

from ballbeam import gui_theme as theme
from ballbeam.app_core import (
    SLEW_DEFAULT_DEG_S, SLEW_MAX_DEG_S, SLEW_MIN_DEG_S, TOL_DEFAULT_MM, TOL_MAX_MM, ULIM_DEFAULT_DEG, ULIM_MAX_DEG,
    ULIM_MIN_DEG, BandTracker, DataBuffer, ModelOverlay, save_csv,
)
from ballbeam.client import DeviceClient
from ballbeam.controller import DEFAULT_GAINS, FUSION_GAINS, TOF_GAINS
from ballbeam.gui_analysis import BAND_MM, AnalysisMixin
from ballbeam.gui_control import PARAM_LABELS, REF_LIMIT_MM, ControlPage
from ballbeam.gui_setup import ServoPage
from ballbeam.gui_shell import NO_LINK_TIP, ShellMixin
from ballbeam.gui_widgets import error_label, fmt, fmt_value, label, parse_number
from ballbeam.gui_wizard import WizardPage
from ballbeam.metrics import step_metrics
from ballbeam.protocol import Ack, Err, Telemetry
from ballbeam.signals import NAMES, make_signal

_parse_number, _fmt = parse_number, fmt          # eski ad: testler ve dış kullanım
# Tel modu (src 0) için uygulamanın gönderdiği kazanç (Kp, Ki, Kd); tezgâh 2026-12-02 taraması (ağır Kd, bilye sekmez).
# controller.DEFAULT_GAINS cihaz varsayılanıdır ve tasarım testleri ona bağlıdır: değişmez.
WIRE_GAINS = (0.5, 0.0, 0.2)
DEFAULT_DATA_DIR = Path(__file__).resolve().parent.parent / "data"
# Kontrol sayfası öğelerinin pencerede kısa adı (testler ve mantık bu adlarla erişir).
_ALIASES = {
    "_slider": "slider", "_ref_edit": "ref_edit", "_signal_box": "signal_box", "_amp_edit": "amp_edit",
    "_param_edit": "param_edit", "_offset_edit": "offset_edit", "_param_caption": "param_caption",
    "_gain_edits": "gain_edits", "_tol_edit": "tol_edit", "_slew_edit": "slew_edit", "_ulim_edit": "ulim_edit", "_readouts": "readouts", "_glw": "glw", "_plot_pos": "plot_pos",
    "_plot_u": "plot_u", "_c_ref": "c_ref", "_c_pos": "c_pos", "_c_model": "c_model", "_c_u": "c_u",
    "_pause_btn": "pause_btn", "_window_box": "window_box", "_metric_cells": "metric_cells",
    "_dist_label": "dist_label", "btn_run": "btn_run", "btn_apply": "btn_apply",
    "btn_signal": "btn_signal", "btn_save": "btn_save",
}


class MainWindow(ShellMixin, AnalysisMixin, QMainWindow):
    def __init__(self, client: DeviceClient, overlay: ModelOverlay, reconnect=None, parent=None,
                 data_dir: Path | None = None):
        super().__init__(parent)
        self._client = client
        self._overlay = overlay
        self._reconnect = reconnect
        self._buf = DataBuffer()
        self._gains = DEFAULT_GAINS            # cihaza son gönderilen (açılışta cihaz varsayılanı)
        self._arrays = self._buf.arrays()
        self._dirty = True
        self._paused = False
        self._connected: bool | None = None
        self._message = ""
        self._last_error: str | None = None
        self._last_group: str | None = None
        self._pages: dict[str, QWidget] = {}
        self._nav: dict[str, QWidget] = {}
        self._listeners: list = []
        self._no_cal = False
        self._tol_mm = TOL_DEFAULT_MM
        self._slew_deg_s = SLEW_DEFAULT_DEG_S
        self._ulim_deg = ULIM_DEFAULT_DEG
        self._quiet_pending = 0                # yanıtı gelmemiş TOL/SLEW/ULIM sayısı ("E,unknown" sessizce yutulur)
        self._band = BandTracker()
        self._src: int | None = None           # CFG gelene dek bilinmiyor
        self.data_dir = Path(data_dir) if data_dir is not None else DEFAULT_DATA_DIR
        self._reset_analysis()
        self._build_ui()
        theme.apply_theme(self, theme.current_scheme())
        QGuiApplication.styleHints().colorSchemeChanged.connect(self._on_system_scheme)
        self._set_connected(client.connected)
        self._refresh_readout()
        self._refresh_metrics_view()
        self._refresh_status()

        QShortcut(QKeySequence(Qt.Key_Escape), self, activated=self.send_stop)
        QShortcut(QKeySequence.StandardKey.Save, self, activated=self._save_dialog)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.update_from_device)
        self._timer.start(30)

    # --- tema ----------------------------------------------------------------------

    def restyle(self, scheme: str) -> None:
        """Tema değişti: grafik, rozetler ve bozucu işaretleri yeniden renklenir (QSS apply_theme'de)."""
        self._call_pages("restyle", scheme)
        for badge in (self._conn_label, self._state_badge, self._src_badge, self._cal_badge):
            badge.restyle(scheme)
        self._refresh_disturbance_view()

    def _on_system_scheme(self, _scheme=None) -> None:
        theme.apply_theme(self, theme.current_scheme())

    # --- dış API ---------------------------------------------------------------

    def start_signal(self, name: str, amp_mm: float, param: float, offset_mm: float) -> None:
        g = "signal"
        try:
            amp, par, off = float(amp_mm), float(param), float(offset_mm)
        except (TypeError, ValueError):
            return self._fail(g, "Sinyal parametreleri sayı olmalı")
        if name not in NAMES:
            return self._fail(g, f"Geçersiz sinyal: {name!r}")
        if not all(math.isfinite(v) for v in (amp, par, off)):
            return self._fail(g, "Geçersiz sinyal parametresi: sonlu sayı gerekli")
        if name in ("sine", "square") and par <= 0.0:
            return self._fail(g, "Geçersiz frekans: 0'dan büyük olmalı")
        signal = make_signal(name, amp, par, off, REF_LIMIT_MM)
        if not self._send(g, "SIG", name, amp, par, off):
            return
        last = self._buf.last
        if last is None or last.state != "RUN":
            self._send_tol()
            self._send(g, "RUN")
        self._set_field_error(g, "")
        self._reset_analysis()
        t0 = float(self._arrays["t_s"][-1]) if len(self._arrays["t_s"]) else 0.0
        x0 = last.pos_mm if last is not None else 0.0
        horizon = float(self._window_s())
        try:
            res = self._overlay.predict(signal, self._gains, x0, horizon)
        except ValueError as e:
            self._notify(f"Model tahmini yapılamadı: {e}")
            return
        self._model = dataclasses.replace(res, t=res.t + t0)
        final = max(-REF_LIMIT_MM, min(REF_LIMIT_MM, off + amp))
        if name == "step" and final != x0:
            self._model_metrics = step_metrics(res.t, res.y, x0, final, BAND_MM)
            self._step = (t0, x0, final, horizon)
            self.last_metrics["model"] = asdict(self._model_metrics)
        self._notify(f"Sinyal başlatıldı: {name}")
        self._dirty = True
        self._refresh_metrics_view()

    def set_gains(self, kp: float, ki: float, kd: float) -> None:
        g = "gains"
        try:
            vals = tuple(float(v) for v in (kp, ki, kd))
        except (TypeError, ValueError):
            return self._fail(g, "Kazançlar sayı olmalı")
        if not all(math.isfinite(v) and v >= 0.0 for v in vals):
            return self._fail(g, "Geçersiz kazanç: sonlu ve negatif olmayan sayı gerekli")
        if self._send(g, "GAIN", *vals):
            self._gains = vals
            self._set_field_error(g, "")
            self._notify("Kazançlar gönderildi: Kp={:g} Ki={:g} Kd={:g}".format(*vals))

    def set_ref(self, mm: float) -> None:
        g = "ref"
        try:
            v = float(mm)
        except (TypeError, ValueError):
            return self._fail(g, "Hedef sayı olmalı")
        if not math.isfinite(v) or abs(v) > REF_LIMIT_MM:
            return self._fail(g, f"Geçersiz hedef: ±{REF_LIMIT_MM:g} mm içinde olmalı")
        if self._send(g, "REF", v):
            self._set_field_error(g, "")
            self._slider.blockSignals(True)
            self._slider.setValue(round(v * 10))
            self._slider.blockSignals(False)
            self._ref_edit.setText(f"{v:.1f}")
            self._notify(f"Hedef: {v:.1f} mm")

    def set_tol(self, mm: float) -> None:
        g = "tol"
        try:
            v = float(mm)
        except (TypeError, ValueError):
            return self._fail(g, "Tolerans sayı olmalı")
        if not math.isfinite(v) or not 0.0 <= v <= TOL_MAX_MM:
            return self._fail(g, f"Geçersiz tolerans: 0 ile {TOL_MAX_MM:g} mm arasında olmalı")
        self._tol_mm = v
        self._set_field_error(g, "")
        self._tol_edit.setText(f"{v:g}")
        self._send_quiet("TOL", self._tol_mm)
        self._dirty = True

    def set_slew(self, deg_s: float) -> None:
        v = self._checked_value("slew", deg_s, "Servo hızı", SLEW_MIN_DEG_S, SLEW_MAX_DEG_S, "°/s")
        if v is None:
            return
        self._slew_deg_s = v
        self._slew_edit.setText(f"{v:g}")
        self._send_quiet("SLEW", v)

    def set_ulim(self, deg: float) -> None:
        v = self._checked_value("ulim", deg, "Servo açı sınırı", ULIM_MIN_DEG, ULIM_MAX_DEG, "°")
        if v is None:
            return
        self._ulim_deg = v
        self._ulim_edit.setText(f"{v:g}")
        self._send_quiet("ULIM", v)

    def _checked_value(self, group: str, raw, name: str, lo: float, hi: float, unit: str) -> float | None:
        try:
            v = float(raw)
        except (TypeError, ValueError):
            self._fail(group, f"{name} sayı olmalı")
            return None
        if not math.isfinite(v) or not lo <= v <= hi:
            self._fail(group, f"Geçersiz {name.lower()}: {lo:g} ile {hi:g} {unit} arasında olmalı")
            return None
        self._set_field_error(group, "")
        return v

    def _send_quiet(self, name: str, value: float) -> None:
        """TOL/SLEW/ULIM GAIN gibi gider; eski yazılım bilmeyebilir: hata gösterilmez."""
        if not self._client.connected:
            return
        try:
            self._client.send(name, value)
        except ValueError:                      # protokol henüz bu komutu tanımıyor
            return
        self._quiet_pending += 1

    def _send_tol(self) -> None:
        """Cihazın RUN davranışını belirleyen üç ayar (bant, servo hızı, açı sınırı) birlikte gider."""
        self._send_quiet("TOL", self._tol_mm)
        self._send_quiet("SLEW", self._slew_deg_s)
        self._send_quiet("ULIM", self._ulim_deg)

    def send_run(self) -> None:
        self._send_tol()
        if self._send("run", "RUN"):
            self._notify("Başlat gönderildi")

    def send_stop(self) -> None:
        self._call_pages("on_stop")
        if self._send("run", "STOP"):
            self._notify("Durdur gönderildi")

    def update_from_device(self) -> None:
        c = self._client
        while batch := c.poll():
            for tel in batch:
                self._dispatch(tel)
                if not isinstance(tel, Telemetry):
                    continue
                before = self._buf.reset_count
                self._buf.append(tel, c.segment)
                if self._buf.reset_count != before:
                    self._band.reset()
                self._band.add(tel.t_ms / 1000.0, tel.ref_mm, tel.pos_mm, tel.state)
                if self._buf.reset_count != before:
                    self._reset_analysis()
                    self._reset_gains()
                    self._send_tol()
                    self.send_command("CFG")        # kaynak kazançları CFG yanıtıyla yeniden gider
                    self._notify(f"Cihaz yeniden başladı (oturum {c.segment}): kazançlar varsayılana döndü")
                self._dirty = True
        if c.last_ack:
            ack, c.last_ack = c.last_ack, None
            if ack in ("TOL", "SLEW", "ULIM"):
                self._quiet_pending = max(0, self._quiet_pending - 1)
            self._dispatch(Ack(ack))
        if c.last_error:
            self._last_error, c.last_error = c.last_error, None
            self._dispatch(Err(self._last_error))
            if self._last_error == "unknown" and self._quiet_pending:
                self._quiet_pending -= 1        # eski cihaz TOL/SLEW/ULIM bilmiyor: sessiz
                self._last_error = None
            elif self._last_error == "no_cal":
                self._notify(self.no_cal_text)
            else:
                if self._last_group:
                    self._set_field_error(self._last_group, f"Cihaz reddetti: {self._last_error}")
                self._notify(f"Cihaz hatası: {self._last_error}")
        self._set_connected(c.connected)
        if self._dirty:
            self._arrays = self._buf.arrays()
            self._refresh_readout()
            self._analyze()
            if not self._paused:
                self._draw()
                self._dirty = False
        self._refresh_status()

    def plot_data(self) -> dict[str, np.ndarray]:
        a, m = self._arrays, self._model
        empty = np.empty(0)
        return {"t": a["t_s"], "ref": a["ref"], "pos": a["pos"], "u": a["u"],
                "model_t": m.t if m else empty, "model": m.y if m else empty}

    def status_text(self) -> str:
        parts = [self._message] if self._message else []
        parts += [f"Son hata: {self._last_error or '—'}", f"Bozuk satır: {self._client.bad_lines}",
                  f"Oturum: {self._client.segment}"]
        return " · ".join(parts)

    def save_to(self, path: str) -> None:
        png = os.path.splitext(path)[0] + ".png"
        try:
            save_csv(path, self._buf, self._model)
            ImageExporter(self._glw.ci).export(png)
        except (OSError, ValueError) as e:
            self._notify(f"Kaydedilemedi: {e}")
            return
        self._notify(f"Kaydedildi: {path} ve {png}")
        self._refresh_status()

    def closeEvent(self, event) -> None:
        self._timer.stop()
        super().closeEvent(event)

    # --- gönderme ve doğrulama ---------------------------------------------------

    def _send(self, group: str, name: str, *args) -> bool:
        if not self._client.connected:
            self._fail(group, "Bağlantı yok. Komut gönderilmedi; Yeniden bağlan'a basın.")
            return False
        try:
            self._client.send(name, *args)
        except ValueError as e:
            self._fail(group, f"Komut geçersiz: {e}")
            return False
        self._last_group = group
        return True

    def _fail(self, group: str, text: str) -> None:
        self._set_field_error(group, text)
        self._notify(text)

    def _set_field_error(self, group: str, text: str) -> None:
        lab = self._errors[group]
        lab.setText(text)
        lab.setVisible(bool(text))

    def _notify(self, text: str) -> None:
        self._message = text
        self._refresh_status()

    def _window_s(self) -> int:
        return int(self._window_box.currentData())

    def _reset_gains(self) -> None:
        """Yeniden başlayan cihaz DEFAULT_GAINS ile açılır: model ve alanlar da buna dönsün."""
        self._gains = DEFAULT_GAINS
        self._src = None
        for edit, g in zip(self._gain_edits, DEFAULT_GAINS):
            edit.setText(f"{g:g}")

    def _apply_source_gains(self) -> None:
        """Kaynak değişince kutulara ve cihaza o kaynağın kazançları yazılır (sonra elle değişebilir)."""
        gains = {1: TOF_GAINS, 2: FUSION_GAINS}.get(self._src, WIRE_GAINS)
        for edit, g in zip(self._gain_edits, gains):
            edit.setText(f"{g:g}")
        self.set_gains(*gains)

    # --- görünüm güncelleme --------------------------------------------------------

    def _set_connected(self, connected: bool) -> None:
        if connected == self._connected:
            return
        self._connected = connected
        self._conn_label.set_state("Bağlı" if connected else "Bağlantı koptu", "ok" if connected else "warn")
        self.btn_reconnect.setVisible(not connected and self._reconnect is not None)
        self._refresh_send_state()
        self._call_pages("on_connected", connected)
        if connected:
            self._send_tol()
            self.send_command("CFG")            # ana sensör ve kalibrasyon durumu açılışta okunur

    def _refresh_status(self) -> None:
        self._status_label.setText(self.status_text())

    def _refresh_readout(self) -> None:
        last = self._buf.last
        if last is None:
            for v in self._readouts.values():
                v.setText("—")
            self._state_badge.set_state("Cihazdan veri yok", "mfg")
            return
        self._readouts["ref"].setText(fmt_value(last.ref_mm, "mm"))
        self._readouts["pos"].setText(fmt_value(last.pos_mm, "mm"))
        self._readouts["u"].setText(fmt_value(last.u_deg, "°"))
        pct = self._band.percent(self._tol_mm)
        self._readouts["band"].setText("—" if pct is None else f"%{round(pct)}")
        self._state_badge.set_state(theme.STATE_LABELS.get(last.state, last.state),
                                    theme.STATE_TOKENS.get(last.state, "mfg"))

    # --- olay işleyicileri -------------------------------------------------------------

    def _on_slider_value(self, v: int) -> None:
        self._ref_edit.setText(f"{v / 10:.1f}")
        if not self._slider.isSliderDown():
            self.set_ref(v / 10)

    def _on_ref_entered(self) -> None:
        try:
            v = parse_number(self._ref_edit.text(), "Hedef")
        except ValueError as e:
            return self._fail("ref", f"Geçersiz giriş. {e}")
        self.set_ref(v)

    def _on_tol_entered(self) -> None:
        try:
            v = parse_number(self._tol_edit.text(), "Tolerans")
        except ValueError as e:
            return self._fail("tol", f"Geçersiz giriş. {e}")
        if v != self._tol_mm:
            self.set_tol(v)

    def _on_slew_entered(self) -> None:
        try:
            v = parse_number(self._slew_edit.text(), "Servo hızı")
        except ValueError as e:
            return self._fail("slew", f"Geçersiz giriş. {e}")
        if v != self._slew_deg_s:
            self.set_slew(v)

    def _on_ulim_entered(self) -> None:
        try:
            v = parse_number(self._ulim_edit.text(), "Servo açı sınırı")
        except ValueError as e:
            return self._fail("ulim", f"Geçersiz giriş. {e}")
        if v != self._ulim_deg:
            self.set_ulim(v)

    def _on_apply(self) -> None:
        try:
            vals = [parse_number(e.text(), n) for e, n in zip(self._gain_edits, ("Kp", "Ki", "Kd"))]
        except ValueError as e:
            return self._fail("gains", f"Geçersiz giriş. {e}")
        self.set_gains(*vals)

    def _on_start_signal(self) -> None:
        name = self._signal_box.currentData()
        try:
            amp = parse_number(self._amp_edit.text(), "Genlik")
            off = parse_number(self._offset_edit.text(), "Ofset")
            par = parse_number(self._param_edit.text(), "Parametre") if name in PARAM_LABELS else 0.0
        except ValueError as e:
            return self._fail("signal", f"Geçersiz giriş. {e}")
        self.start_signal(name, amp, par, off)

    def _on_pause(self, paused: bool) -> None:
        self._paused = paused
        self._pause_btn.setText("Devam" if paused else "Duraklat")
        if not paused:
            self._dirty = True

    def _on_window_changed(self) -> None:
        self._dirty = True
        if not self._paused:
            self._draw()

    def _do_reconnect(self) -> None:
        if self._reconnect is None:
            return
        try:
            new = self._reconnect()
        except Exception as e:                  # seri açma hataları türlü olabilir
            self._notify(f"Yeniden bağlanılamadı: {e}. Kabloyu kontrol edip yeniden deneyin.")
            return
        self._client = new
        self._buf = DataBuffer()
        self._arrays = self._buf.arrays()
        self._connected = None
        self._last_error = None
        self._reset_analysis()
        self._reset_gains()
        self._set_connected(new.connected)
        self._refresh_readout()
        self._draw()
        self._notify("Yeniden bağlandı: kazançlar varsayılana döndü")

    def _save_dialog(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Kaydet", "ballbeam.csv", "CSV (*.csv)")
        if path:
            self.save_to(path)

    # --- arayüz kurulumu -----------------------------------------------------------

    def _register_send(self, widget: QWidget, tip: str = "") -> None:
        widget.setToolTip(tip)
        self._send_widgets.append((widget, tip))

    def _build_ui(self) -> None:
        self.setWindowTitle("Bilye ve Kiriş Kontrol Paneli")
        self.setMinimumSize(1120, 680)
        self.resize(1280, 800)
        self._errors = {g: error_label() for g in ("ref", "signal", "gains", "run", "tol", "slew", "ulim")}
        self._send_widgets: list[tuple[QWidget, str]] = []
        self._dist_lines = []
        self.setCentralWidget(self._build_body())
        self._status_label = label(name="caption")
        self._status_label.setContentsMargins(24, 0, 0, 0)
        self.statusBar().addWidget(self._status_label, 1)
        self._control = ControlPage(self)
        for alias, attr in _ALIASES.items():
            setattr(self, alias, getattr(self._control, attr))
        self.add_page("control", "Kontrol", self._control)
        self.add_page("servo", "Servo kurulumu", ServoPage(self))
        self.add_page("wizard", "Test sihirbazı", WizardPage(self, self.data_dir))
