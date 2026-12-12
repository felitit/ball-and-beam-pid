"""Servo kurulumu sayfası (sensörsüz, PID yok): konum, süpürme testi (T15) ve trim. Mantık setup_core'da."""

import math
import time

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QVBoxLayout, QWidget

from ballbeam import calib_store
from ballbeam.gui_widgets import GAP, PAGE_MARGIN, Badge, button, card, fmt_value, label, set_tone
from ballbeam.protocol import Config, Err
from ballbeam.setup_core import SRV_LIMIT_DEG, TRIM_LIMIT_US, ServoSetup, SweepRun, lever_warning, us_to_deg

LEVER_TEXT = "Kol takılıyken bu açıda kol limit ayağına yaklaşır. Dikkatle ilerleyin."
TRIM_HELP = "Kirişi su terazisiyle ölçün; tam yatay olana kadar ayarlayın."
SAVE_FAIL = "Kaydedilemedi. Kartın bağlı olduğunu kontrol edip yeniden deneyin."
JOG_STEPS = (("−2°", -2.0), ("−0,5°", -0.5), ("+0,5°", 0.5), ("+2°", 2.0))
TRIM_STEPS = (("−10 µs", -10.0), ("−1 µs", -1.0), ("+1 µs", 1.0), ("+10 µs", 10.0))
SWEEP_CHOICES = (("1 dk", 60.0), ("10 dk", 600.0))     # T15: varsayılan 10 dk
SWEEP_AMP_DEG, SWEEP_PERIOD_S = 10.0, 4.0              # ±10°, yavaş
SAVE_TIMEOUT_S = 3.0
TICK_MS = 100


def fmt_trim(us: float) -> str:
    """"+12 µs (≈ +1,1°)"; sıfırda işaretsiz."""
    def signed(v: float, decimals: int, unit: str) -> str:
        v = round(v, decimals) + 0.0
        sign = "" if v == 0 else "+" if v > 0 else "−"
        return f"{sign}{abs(v):.{decimals}f}{unit}".replace(".", ",")
    return f"{signed(us, 0, ' µs')} (≈ {signed(us_to_deg(us), 1, '°')})"


class ServoPage(QWidget):
    def __init__(self, win, clock=time.monotonic) -> None:
        super().__init__()
        self.setObjectName("page")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self._win, self._clock = win, clock
        self.setup = ServoSetup()
        self.restarts = 0
        self._sweep: SweepRun | None = None
        self._sweep_t0 = 0.0
        self._seg0 = 0
        self._saving_until: float | None = None
        self._await_cfg = False
        self._build()
        self._timer = QTimer(self)
        self._timer.timeout.connect(lambda: self.tick(self._clock()))
        self._timer.start(TICK_MS)
        self.refresh()

    # --- arayüz ---------------------------------------------------------------

    def _build(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(PAGE_MARGIN, PAGE_MARGIN, PAGE_MARGIN, PAGE_MARGIN)
        outer.setSpacing(GAP)
        outer.addWidget(label("Servo kurulumu", "pageTitle"))
        cols = QHBoxLayout()
        cols.setSpacing(GAP)
        left, right = QVBoxLayout(), QVBoxLayout()
        left.setSpacing(GAP)
        right.setSpacing(GAP)
        left.addWidget(self._card_position())
        left.addWidget(self._card_sweep())
        left.addStretch(1)
        right.addWidget(self._card_trim())
        right.addStretch(1)
        cols.addLayout(left, 1)
        cols.addLayout(right, 1)
        outer.addLayout(cols, 1)

    def _card_position(self) -> QWidget:
        box, lay = card("Servo konumu")
        self.angle_value = label("0,0°", "readoutValue")
        self.btn_zero = button("Servoyu 0°'ye getir", "btnRun")
        self.btn_zero.clicked.connect(self.go_zero)
        row = QHBoxLayout()
        row.setSpacing(8)
        self._jog_buttons = []
        for text, delta in JOG_STEPS:
            b = button(text)
            b.clicked.connect(lambda _=False, d=delta: self.jog(d))
            self._jog_buttons.append((b, delta))
            row.addWidget(b)
        self.lever_warn = label(LEVER_TEXT, "warnText")
        self.lever_warn.setWordWrap(True)
        lay.addWidget(label("Hedef açı", "caption"))
        for w in (self.angle_value, self.btn_zero):
            lay.addWidget(w)
        lay.addLayout(row)
        lay.addWidget(self.lever_warn)
        return box

    def _card_sweep(self) -> QWidget:
        box, lay = card("Süpürme testi (T15)")
        self.sweep_box = QComboBox()
        for text, secs in SWEEP_CHOICES:
            self.sweep_box.addItem(text, secs)
        self.sweep_box.setCurrentIndex(len(SWEEP_CHOICES) - 1)
        self.btn_sweep = button("Süpürmeyi başlat")
        self.btn_sweep.clicked.connect(self.toggle_sweep)
        self.sweep_info = label("Servo ±10° arasında yavaşça gidip gelir. Süre dolunca 0°'ye döner.", "caption")
        self.sweep_info.setWordWrap(True)
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(label("Süre", "caption"))
        row.addWidget(self.sweep_box)
        row.addWidget(self.btn_sweep, 1)
        lay.addLayout(row)
        lay.addWidget(self.sweep_info)
        return box

    def _card_trim(self) -> QWidget:
        box, lay = card("Orta nokta ince ayarı (trim)")
        self.trim_value = label(fmt_trim(0.0), "readoutValue")
        row = QHBoxLayout()
        row.setSpacing(8)
        self._trim_buttons = []
        for text, delta in TRIM_STEPS:
            b = button(text)
            b.clicked.connect(lambda _=False, d=delta: self.trim_by(d))
            self._trim_buttons.append((b, delta))
            row.addWidget(b)
        help_ = label(TRIM_HELP, "body")
        help_.setWordWrap(True)
        self.btn_save_trim = button("Trimi kaydet")
        self.btn_save_trim.clicked.connect(self.save_trim)
        self.save_badge = Badge()
        self.save_badge.setVisible(False)
        self.save_msg = label("", "warnText")
        self.save_msg.setWordWrap(True)
        self.save_msg.setVisible(False)
        lay.addWidget(label("Trim değeri", "caption"))
        lay.addWidget(self.trim_value)
        lay.addLayout(row)
        lay.addWidget(help_)
        lay.addWidget(self.btn_save_trim)
        lay.addWidget(self.save_badge, 0, Qt.AlignLeft)
        lay.addWidget(self.save_msg)
        return box

    # --- eylemler ---------------------------------------------------------------

    def _send_all(self, actions) -> bool:
        return all(self._win.send_command(name, *args) for name, *args in actions)

    def go_zero(self) -> None:
        self._send_all(self.setup.go_zero())
        self.refresh()

    def jog(self, delta: float) -> None:
        if abs(self.setup.angle + delta) > SRV_LIMIT_DEG + 1e-9:
            return
        self._send_all(self.setup.jog(delta))
        self.refresh()

    def trim_by(self, delta: float) -> None:
        target = self.setup.trim_us + delta
        if abs(target) > TRIM_LIMIT_US + 1e-9:
            return
        self._clear_save_state()
        self._send_all(self.setup.set_trim(target))
        self.refresh()

    @property
    def sweeping(self) -> bool:
        return self._sweep is not None

    def toggle_sweep(self) -> None:
        if self.sweeping:
            self.stop_sweep(to_zero=True)
        else:
            self.start_sweep(self.sweep_box.currentData())

    def start_sweep(self, duration_s: float) -> None:
        self._sweep = SweepRun(duration_s, SWEEP_AMP_DEG, SWEEP_PERIOD_S)
        self._sweep_t0 = self._clock()
        self._seg0 = self._win._client.segment
        self.restarts = 0
        self.tick(self._sweep_t0)
        self.refresh()

    def stop_sweep(self, to_zero: bool) -> None:
        """Süpürmeyi bitirir; `to_zero`: servo 0°'ye döner (STOP sonrası cihaz zaten döner)."""
        if self._sweep is None:
            return
        self._sweep = None
        if to_zero:
            self._send_all(self.setup.go_zero())
        else:
            self.setup.angle = 0.0
        self.sweep_info.setText(f"Süpürme bitti. Cihaz yeniden başlama sayısı: {self.restarts}.")
        self.refresh()

    def tick(self, now: float) -> None:
        if self._saving_until is not None and now >= self._saving_until:
            self._save_failed()
        if self._sweep is None:
            return
        elapsed = now - self._sweep_t0
        self.restarts = max(0, self._win._client.segment - self._seg0)
        if self._sweep.done(elapsed):
            return self.stop_sweep(to_zero=True)
        self._send_all(self.setup.sweep(elapsed, self._sweep.amp, self._sweep.period_s))
        left = math.ceil(self._sweep.remaining(elapsed))
        self.sweep_info.setText(f"Kalan süre: {left // 60:02d}:{left % 60:02d} · "
                                f"Cihaz yeniden başlama sayısı: {self.restarts}")
        self.angle_value.setText(fmt_value(self.setup.angle, "°"))

    # --- trim kaydı ---------------------------------------------------------------

    def save_trim(self) -> None:
        self._clear_save_state()
        if not self._send_all([("SAVE",), ("CFG",)]):
            return self._save_failed()
        self._saving_until = self._clock() + SAVE_TIMEOUT_S
        self.save_msg.setText("Kaydediliyor…")
        set_tone(self.save_msg, "muted")
        self.save_msg.setVisible(True)

    def _clear_save_state(self) -> None:
        self._saving_until = None
        self.save_badge.setVisible(False)
        self.save_msg.setVisible(False)

    def _save_failed(self) -> None:
        self._clear_save_state()
        self.save_msg.setText(SAVE_FAIL)
        set_tone(self.save_msg, "warn")
        self.save_msg.setVisible(True)

    def _save_done(self, cfg: Config) -> None:
        self._clear_save_state()
        self.save_badge.set_state("Kaydedildi", "ok")
        self.save_badge.setVisible(True)
        try:
            path = calib_store.save_record(
                calib_store.trim_record(cfg, self._win.data_dir / "calibration"), self._win.data_dir / "calibration")
        except OSError as e:
            self._win._notify(f"Trim karta yazıldı, dosya kaydedilemedi: {e}")
            return
        self._win._notify(f"Trim kaydedildi: {path}")

    def handle(self, msg) -> None:
        if isinstance(msg, Err) and self._saving_until is not None:
            self._save_failed()
        elif isinstance(msg, Config):
            if self._saving_until is not None:
                same = math.isclose(msg.trim_us, self.setup.trim_us, abs_tol=1e-6)
                self._save_done(msg) if same and msg.saved else self._save_failed()
            elif self._await_cfg:
                self._await_cfg = False
                self.setup.trim_us, self.setup.direction = msg.trim_us, msg.direction
                self.refresh()

    # --- sayfa kancaları ---------------------------------------------------------

    def on_enter(self) -> None:
        self._await_cfg = True
        self._win.send_command("CFG")

    def on_leave(self) -> None:
        self.stop_sweep(to_zero=False)
        self._clear_save_state()
        self.setup.angle = 0.0
        self._win.send_command("STOP")
        self.refresh()

    def on_stop(self) -> None:
        self.stop_sweep(to_zero=False)
        self.setup.angle = 0.0
        self.refresh()

    def on_connected(self, _connected: bool) -> None:
        self.refresh()

    def restyle(self, _scheme: str) -> None:
        self.save_badge.restyle(_scheme)

    def refresh(self) -> None:
        connected = bool(self._win._connected) and not self.sweeping
        self.angle_value.setText(fmt_value(self.setup.angle, "°"))
        self.lever_warn.setVisible(lever_warning(self.setup.angle))
        self.btn_zero.setEnabled(connected)
        for b, delta in self._jog_buttons:
            b.setEnabled(connected and abs(self.setup.angle + delta) <= SRV_LIMIT_DEG + 1e-9)
        self.trim_value.setText(fmt_trim(self.setup.trim_us))
        for b, delta in self._trim_buttons:
            b.setEnabled(connected and abs(self.setup.trim_us + delta) <= TRIM_LIMIT_US + 1e-9)
        self.btn_save_trim.setEnabled(connected)
        self.sweep_box.setEnabled(not self.sweeping)
        self.btn_sweep.setEnabled(bool(self._win._connected))
        self.btn_sweep.setText("Süpürmeyi durdur" if self.sweeping else "Süpürmeyi başlat")
