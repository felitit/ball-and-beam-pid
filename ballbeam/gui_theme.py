"""Arayüz görsel belirteçleri (docs/gui-design.md) ve tek QSS metni. Ham renk yalnızca burada.

Her belirteç açık ve koyu değerle tanımlıdır; `current_scheme()` sistemi izler, `apply_theme()` uygular.
"""

from string import Template

from PySide6.QtCore import Qt  # pyqtgraph'tan önce: bağlama PySide6 olsun
from PySide6.QtGui import QColor, QFont, QGuiApplication
import pyqtgraph as pg

LIGHT, DARK = "light", "dark"

TOKENS = {
    LIGHT: {
        "bg": "#F5F5F7", "card": "#FFFFFF", "secondary": "#F2F2F7", "separator": "#D1D1D6",
        "fg": "#1D1D1F", "mfg": "#6E6E73", "accent": "#007AFF", "selected": "#DCEBFF",
        "ok": "#34C759", "warn": "#FF9500", "bad": "#FF3B30", "setup": "#AF52DE",
        "ok_text": "#1B7A34", "warn_text": "#A34700",
        "on_fill": "#FFFFFF", "accent_fill": "#0062CC", "bad_fill": "#D70015", "bad_text": "#D70015",
    },
    DARK: {
        "bg": "#1C1C1E", "card": "#2C2C2E", "secondary": "#3A3A3C", "separator": "#48484A",
        "fg": "#F5F5F7", "mfg": "#98989D", "accent": "#0A84FF", "selected": "#1E3A5F",
        "ok": "#30D158", "warn": "#FF9F0A", "bad": "#FF453A", "setup": "#BF5AF2",
        "ok_text": "#30D158", "warn_text": "#FF9F0A",
        "on_fill": "#FFFFFF", "accent_fill": "#0A6FE0", "bad_fill": "#D92D20", "bad_text": "#FF6B63",
    },
}

# Cihaz durumu: görünen metin ve renk belirteci (renk tek başına taşımaz, metin her zaman yanında).
STATE_LABELS = {
    "IDLE": "Boşta", "RUN": "Çalışıyor", "OPEN": "Açık çevrim", "SETUP": "Kurulum",
    "FAULT_END": "Bilye kiriş ucunda", "FAULT_NOBALL": "Bilye algılanmıyor",
}
STATE_TOKENS = {"IDLE": "mfg", "RUN": "ok", "OPEN": "accent", "SETUP": "setup",
                "FAULT_END": "bad", "FAULT_NOBALL": "bad"}
STATE_COLORS = {s: {sc: TOKENS[sc][t] for sc in TOKENS} for s, t in STATE_TOKENS.items()}

RADIUS_CARD = 12
RADIUS_CONTROL = 8
UI_FONT = '"Segoe UI Variable", "Segoe UI", sans-serif'
MONO_FONT = '"Cascadia Mono", "Consolas", monospace'
MONO_FAMILIES = ["Cascadia Mono", "Consolas", "monospace"]

_active = LIGHT

_QSS = Template("""
QMainWindow, QDialog, QWidget#page, QWidget#root { background: $bg; }
QWidget { color: $fg; font-family: $ui; font-size: 14px; }
QLabel { background: transparent; }
QLabel#caption { color: $mfg; font-size: 12px; }
QLabel#error { color: $badtext; font-size: 12px; }
QLabel#okText { color: $oktext; font-size: 12px; font-weight: 600; }
QLabel#warnText { color: $warntext; font-size: 12px; font-weight: 600; }
QLabel#pageTitle { font-size: 28px; font-weight: 700; }
QLabel#cardTitle { font-size: 15px; font-weight: 600; }
QLabel#body { color: $mfg; }
QLabel#readoutValue { font-family: $mono; font-size: 36px; font-weight: 600; }
QLabel#metricValue { font-family: $mono; }
QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; border: none; }
QFrame#card { background: $card; border-radius: ${rc}px; }
QFrame#topbar, QFrame#sidebar { background: $card; }
QFrame#badge { background: $secondary; border-radius: 14px; }
QFrame#badge QLabel { font-weight: 600; }
QLineEdit, QComboBox { background: $secondary; border: 2px solid transparent; border-radius: ${r}px;
    min-height: 32px; padding: 0 8px; }
QLineEdit { font-family: $mono; selection-background-color: $accent; selection-color: $onfill; }
QComboBox QAbstractItemView { background: $card; color: $fg; selection-background-color: $selected;
    selection-color: $fg; border: 1px solid $sep; outline: none; }
QLineEdit:focus, QComboBox:focus { border: 2px solid $accent; }
QLineEdit:disabled, QComboBox:disabled { color: $mfg; }
QPushButton { background: $secondary; border: 2px solid transparent; border-radius: ${r}px;
    min-height: 32px; padding: 0 16px; }
QPushButton:hover { background: $sep; }
QPushButton:pressed { background: $mfg; color: $onfill; }
QPushButton:checked { background: $selected; }
QPushButton:focus { border: 2px solid $accent; }
QPushButton:disabled { color: $mfg; background: $secondary; }
QPushButton#btnRun { background: $accentfill; color: $onfill; font-weight: 600; min-height: 36px; }
QPushButton#btnRun:pressed { background: $accent; }
QPushButton#btnStop { background: $badfill; color: $onfill; font-size: 17px; font-weight: 700;
    min-height: 44px; min-width: 120px; }
QPushButton#btnStop:pressed { background: $bad; }
QPushButton#btnRun:focus, QPushButton#btnStop:focus { border: 2px solid $fg; }
QPushButton#btnRun:disabled, QPushButton#btnStop:disabled { background: $secondary; color: $mfg; }
QPushButton#navItem { background: transparent; text-align: left; padding: 0 12px; min-height: 40px;
    font-weight: 500; }
QPushButton#navItem:hover { background: $secondary; }
QPushButton#navItem:checked { background: $selected; font-weight: 600; }
QPushButton#navItem:focus { border: 2px solid $accent; }
QCheckBox { spacing: 8px; }
QCheckBox::indicator { width: 18px; height: 18px; border: 2px solid $mfg; border-radius: 5px; background: $card; }
QCheckBox::indicator:checked { background: $accentfill; border-color: $accentfill; }
QCheckBox::indicator:focus { border-color: $accent; }
QSlider::groove:horizontal { height: 4px; background: $sep; border-radius: 2px; }
QSlider::sub-page:horizontal { background: $accent; border-radius: 2px; }
QSlider::handle:horizontal { background: $card; border: 2px solid $accent; width: 16px; height: 16px;
    margin: -8px 0; border-radius: 10px; }
QSlider::handle:horizontal:focus { background: $accent; }
QSlider::handle:horizontal:disabled { border-color: $sep; }
QScrollBar:vertical { background: transparent; width: 8px; }
QScrollBar::handle:vertical { background: $sep; border-radius: 4px; min-height: 24px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QStatusBar { background: $bg; color: $mfg; }
QToolTip { background: $card; color: $fg; border: 1px solid $sep; padding: 4px; }
""")


def tokens(scheme: str) -> dict[str, str]:
    return TOKENS[scheme]


def current_scheme() -> str:
    """Sistem temasını okur; belirsizse (Unknown) açık."""
    try:
        dark = QGuiApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark
    except (AttributeError, RuntimeError):
        dark = False
    return DARK if dark else LIGHT


def active_scheme() -> str:
    return _active


def stylesheet(scheme: str) -> str:
    t = TOKENS[scheme]
    return _QSS.substitute(
        bg=t["bg"], card=t["card"], secondary=t["secondary"], sep=t["separator"], fg=t["fg"],
        mfg=t["mfg"], accent=t["accent"], selected=t["selected"], bad=t["bad"], badtext=t["bad_text"], oktext=t["ok_text"], warntext=t["warn_text"], onfill=t["on_fill"],
        accentfill=t["accent_fill"], badfill=t["bad_fill"], rc=RADIUS_CARD, r=RADIUS_CONTROL,
        ui=UI_FONT, mono=MONO_FONT)


def apply_theme(target, scheme: str) -> None:
    """QApplication ya da pencereye stili uygular; hedefte `restyle(scheme)` varsa onu da çağırır."""
    global _active
    _active = scheme
    target.setStyleSheet(stylesheet(scheme))
    if hasattr(target, "restyle"):
        target.restyle(scheme)


def series_pens(scheme: str) -> dict[str, "pg.mkPen"]:
    t = TOKENS[scheme]
    return {
        "ref": pg.mkPen(color=t["warn"], width=2, style=Qt.DashLine),
        "pos": pg.mkPen(color=t["accent"], width=2),
        "model": pg.mkPen(color=t["setup"], width=2, style=Qt.DashDotLine),
        "u": pg.mkPen(color=t["ok"], width=1.5),
        "disturbance": pg.mkPen(color=t["bad"], width=1),
    }


def band_brush(scheme: str) -> "pg.mkBrush":
    """Tolerans bandı: başarı rengi, yarı saydam (iki temada ızgara ve eğrilerin arkasında okunur)."""
    c = QColor(TOKENS[scheme]["ok"])
    c.setAlpha(55)
    return pg.mkBrush(c)


def style_plot(plot: pg.PlotItem, left_label: str, bottom_label: str | None, scheme: str) -> None:
    """Kart zemini, ince ızgara (%40), sabit genişlikli tik yazıları; fare etkileşimi kapalı."""
    t = TOKENS[scheme]
    plot.setMenuEnabled(False)
    plot.setMouseEnabled(x=False, y=False)
    plot.hideButtons()
    plot.showGrid(x=True, y=True, alpha=0.4)
    plot.getViewBox().setBackgroundColor(t["card"])
    tick_font = QFont(MONO_FAMILIES[0])
    tick_font.setPixelSize(12)
    for name in ("left", "bottom"):
        axis = plot.getAxis(name)
        axis.setPen(pg.mkPen(t["separator"]))
        axis.setTextPen(pg.mkPen(t["mfg"]))
        axis.setTickFont(tick_font)
        axis.enableAutoSIPrefix(False)
    plot.getAxis("left").setWidth(64)
    plot.setLabel("left", left_label, color=t["mfg"])
    if bottom_label:
        plot.setLabel("bottom", bottom_label, color=t["mfg"])


def style_legend(legend, scheme: str) -> None:
    t = TOKENS[scheme]
    legend.setLabelTextColor(t["fg"])
    legend.setBrush(pg.mkBrush(t["card"]))
    legend.setPen(pg.mkPen(t["separator"]))
