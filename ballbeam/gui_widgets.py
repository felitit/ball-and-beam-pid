"""Ortak arayüz bileşenleri: kart, rozet, büyük sayı okuması, yer tutucu sayfa ve sayı biçimleme."""

import math

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget,
)

from ballbeam import gui_theme as theme

PAGE_MARGIN = 24
GAP = 16


def parse_number(text: str, label: str) -> float:
    """Giriş alanı: nokta ve virgül kabul edilir; sonlu sayı şart."""
    s = text.strip().replace(",", ".")
    try:
        v = float(s) if "_" not in s else math.nan
    except ValueError:
        v = math.nan
    if not math.isfinite(v):
        raise ValueError(f"{label}: sonlu bir sayı gerekli")
    return v


def fmt(v: float | None, pattern: str) -> str:
    if v is None or not math.isfinite(v):
        return "—"
    text, zero = pattern.format(v), pattern.format(0.0)
    return zero if text.lstrip("+-") == zero.lstrip("+-") else text    # "-0.00" gösterme


def fmt_display(v: float | None, pattern: str) -> str:
    """Gösterim: ondalık virgül."""
    return fmt(v, pattern).replace(".", ",")


def fmt_value(v: float, unit: str, decimals: int = 1) -> str:
    """Büyük okuma: "48,7 mm", "−3,2°". Gerçek eksi işareti, sıfır işaretsiz, derece bitişik."""
    v = round(v, decimals) + 0.0
    text = f"{v:.{decimals}f}".replace("-", "−").replace(".", ",")
    return text + (unit if unit == "°" else f" {unit}")


def label(text: str = "", name: str | None = None) -> QLabel:
    lab = QLabel(text)
    if name:
        lab.setObjectName(name)
    return lab


def button(text: str, name: str | None = None) -> QPushButton:
    b = QPushButton(text)
    if name:
        b.setObjectName(name)
    return b


def error_label() -> QLabel:
    lab = label(name="error")
    lab.setWordWrap(True)
    lab.setVisible(False)
    return lab


_TONES = {"ok": "okText", "warn": "warnText", "bad": "error", "muted": "caption"}


def set_tone(lab: QLabel, tone: str) -> None:
    """Satır içi ileti rengi: ok, warn, bad ya da muted (metinle birlikte; QSS belirteçlerinden)."""
    lab.setObjectName(_TONES[tone])
    lab.style().unpolish(lab)
    lab.style().polish(lab)


def card(title: str = "") -> tuple[QFrame, QVBoxLayout]:
    """Yuvarlak kart: dolgu 16, öğeler arası 8; başlık varsa alt başlık stilinde."""
    box = QFrame()
    box.setObjectName("card")
    lay = QVBoxLayout(box)
    lay.setContentsMargins(GAP, GAP, GAP, GAP)
    lay.setSpacing(8)
    if title:
        lay.addWidget(label(title, "cardTitle"))
    return box, lay


class Badge(QFrame):
    """Renkli nokta + metin; renk tek başına taşımaz. Tema değişince `restyle` ile yenilenir."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("badge")
        self._token = "mfg"
        self._dot = QLabel("●")
        self._text = QLabel()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 4, 12, 4)
        lay.setSpacing(6)
        lay.addWidget(self._dot)
        lay.addWidget(self._text)
        self.restyle(theme.active_scheme())

    def set_state(self, text: str, token: str) -> None:
        self._text.setText(text)
        self._token = token
        self.restyle(theme.active_scheme())

    def text(self) -> str:
        return self._text.text()

    def color(self) -> str:
        return theme.tokens(theme.active_scheme())[self._token]

    def restyle(self, scheme: str) -> None:
        self._dot.setStyleSheet(f"color: {theme.tokens(scheme)[self._token]}; font-size: 12px;")


class Readout(QFrame):
    """Büyük, sabit genişlikli sayı okuması (kart içinde): başlık + değer."""

    def __init__(self, caption: str, sample: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("card")
        self._sample = sample
        self.value = label("—", "readoutValue")
        self.value.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(GAP, 12, GAP, 12)
        lay.setSpacing(0)
        lay.addWidget(label(caption, "caption"))
        lay.addWidget(self.value)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def setText(self, text: str) -> None:
        self.value.setText(text)

    def showEvent(self, event) -> None:
        # Genişlik örnek metne göre sabitlenir: rakam sayısı değişince komşular kaymaz.
        self.value.setMinimumWidth(self.value.fontMetrics().horizontalAdvance(self._sample))
        super().showEvent(event)


class PlaceholderPage(QWidget):
    """Sonraki görevin dolduracağı sayfa: başlık + kısa açıklama."""

    def __init__(self, title: str, description: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("page")
        self.setAttribute(Qt.WA_StyledBackground, True)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(PAGE_MARGIN, PAGE_MARGIN, PAGE_MARGIN, PAGE_MARGIN)
        outer.setSpacing(GAP)
        outer.addWidget(label(title, "pageTitle"))
        box, lay = card()
        body = label(description, "body")
        body.setWordWrap(True)
        lay.addWidget(body)
        outer.addWidget(box)
        outer.addStretch(1)
