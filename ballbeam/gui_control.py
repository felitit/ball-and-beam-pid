"""Kontrol sayfası: yalnızca görünüm. Olaylar ve hesap MainWindow'da (gui.py), buraya `win` ile bağlanır."""

import pyqtgraph as pg
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox, QFormLayout, QFrame, QGridLayout, QHBoxLayout, QLineEdit, QScrollArea, QSlider,
    QVBoxLayout, QWidget,
)

from ballbeam import gui_theme as theme
from ballbeam.app_core import SLEW_DEFAULT_DEG_S, TOL_DEFAULT_MM, ULIM_DEFAULT_DEG
from ballbeam.controller import DEFAULT_GAINS
from ballbeam.gui_widgets import GAP, PAGE_MARGIN, Readout, button, card, label

REF_LIMIT_MM = 230.0
WINDOWS_S = (10, 30, 60)
SIGNAL_CHOICES = (("Basamak", "step"), ("Rampa", "ramp"), ("Sinüs", "sine"), ("Kare", "square"))
PARAM_LABELS = {"ramp": "Hız (mm/s)", "sine": "Frekans (Hz)", "square": "Frekans (Hz)"}
METRIC_ROWS = (("overshoot_pct", "Aşım (%)", "{:.1f}"), ("rise_time_s", "Yükselme (s)", "{:.2f}"),
               ("settling_time_s", "Yerleşme (s)", "{:.2f}"),
               ("steady_state_error_mm", "Kalıcı hata (mm)", "{:.2f}"))
DISTURBANCE_TIP = "Hedef değiştikten sonraki 3 sn içinde bozucu işaretlenmez."
LEFT_WIDTH = 296
READOUT_SAMPLE = "−230,0 mm"
BAND_SAMPLE = "%100"


class ControlPage(QWidget):
    """Sol sütun: hedef, test sinyali, kontrolcü, Başlat. Sağ: büyük okumalar, grafik, metrikler."""

    def __init__(self, win) -> None:
        super().__init__()
        self.setObjectName("page")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self._win = win
        row = QHBoxLayout(self)
        row.setContentsMargins(PAGE_MARGIN, PAGE_MARGIN, PAGE_MARGIN, PAGE_MARGIN)
        row.setSpacing(GAP)
        row.addWidget(self._build_left())
        row.addLayout(self._build_main(), 1)

    # --- sol sütun --------------------------------------------------------------

    def _build_left(self) -> QWidget:
        outer = QWidget()
        outer.setFixedWidth(LEFT_WIDTH)
        lay = QVBoxLayout(outer)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(GAP)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        inner = QWidget()
        il = QVBoxLayout(inner)
        il.setContentsMargins(0, 0, 8, 0)
        il.setSpacing(GAP)
        for group in (self._card_ref(), self._card_signal(), self._card_gains()):
            il.addWidget(group)
        il.addStretch(1)
        scroll.setWidget(inner)
        lay.addWidget(scroll, 1)
        self.btn_run = button("Başlat", "btnRun")
        self.btn_run.clicked.connect(self._win.send_run)
        self._win._register_send(self.btn_run, "Kapalı çevrim kontrolü başlatır")
        lay.addWidget(self.btn_run)
        lay.addWidget(self._win._errors["run"])
        return outer

    def _card_ref(self) -> QWidget:
        box, lay = card("Hedef")
        limit = round(REF_LIMIT_MM * 10)
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(-limit, limit)
        self.slider.valueChanged.connect(self._win._on_slider_value)
        self.slider.sliderReleased.connect(lambda: self._win.set_ref(self.slider.value() / 10))
        self.ref_edit = QLineEdit("0.0")
        self.ref_edit.returnPressed.connect(self._win._on_ref_entered)
        self._win._register_send(self.slider, "Bırakınca hedef gönderilir")
        self._win._register_send(self.ref_edit, "Enter ile hedef gönderilir")
        self.tol_edit = QLineEdit(f"{TOL_DEFAULT_MM:g}")
        self.tol_edit.editingFinished.connect(self._win._on_tol_entered)    # Enter da tetikler
        self._win._register_send(self.tol_edit, "Başarı bandı yarı genişliği (0-100 mm); Enter ile gönderilir")
        self.slew_edit = QLineEdit(f"{SLEW_DEFAULT_DEG_S:g}")
        self.slew_edit.editingFinished.connect(self._win._on_slew_entered)
        self._win._register_send(self.slew_edit, "Servo hız sınırı (10-300 °/s); Enter ile gönderilir. Düşük değer yumuşak servo")
        self.ulim_edit = QLineEdit(f"{ULIM_DEFAULT_DEG:g}")
        self.ulim_edit.editingFinished.connect(self._win._on_ulim_entered)
        self._win._register_send(self.ulim_edit, "Kontrol çıkışının servo açı sınırı (1-30 °); Enter ile gönderilir")
        for w in (self.slider, label("Hedef konum (mm)", "caption"), self.ref_edit,
                  self._win._errors["ref"], label("Tolerans bandı (± mm)", "caption"), self.tol_edit,
                  self._win._errors["tol"], label("Servo hızı (°/s)", "caption"), self.slew_edit,
                  self._win._errors["slew"], label("Servo açı sınırı (± °)", "caption"), self.ulim_edit,
                  self._win._errors["ulim"]):
            lay.addWidget(w)
        return box

    def _card_signal(self) -> QWidget:
        box, lay = card("Test sinyali")
        self.signal_box = QComboBox()
        for text, name in SIGNAL_CHOICES:
            self.signal_box.addItem(text, name)
        self.amp_edit, self.param_edit, self.offset_edit = QLineEdit("50"), QLineEdit("0.2"), QLineEdit("0")
        self.param_caption = label(name="caption")
        self.signal_form = QFormLayout()
        self.signal_form.setSpacing(8)
        self.signal_form.addRow(label("Sinyal", "caption"), self.signal_box)
        self.signal_form.addRow(label("Genlik (mm)", "caption"), self.amp_edit)
        self.signal_form.addRow(self.param_caption, self.param_edit)
        self.signal_form.addRow(label("Ofset (mm)", "caption"), self.offset_edit)
        self.signal_box.currentIndexChanged.connect(self._on_signal_changed)
        self._on_signal_changed()
        self.btn_signal = button("Sinyali başlat")
        self.btn_signal.clicked.connect(self._win._on_start_signal)
        self._win._register_send(self.btn_signal, "Sinyali gönderir; kontrol çalışmıyorsa başlatır")
        lay.addLayout(self.signal_form)
        lay.addWidget(self.btn_signal)
        lay.addWidget(self._win._errors["signal"])
        return box

    def _on_signal_changed(self) -> None:
        name = self.signal_box.currentData()
        self.signal_form.setRowVisible(self.param_edit, name in PARAM_LABELS)
        self.param_caption.setText(PARAM_LABELS.get(name, ""))

    def _card_gains(self) -> QWidget:
        box, lay = card("Kontrolcü")
        grid = QGridLayout()
        grid.setSpacing(8)
        self.gain_edits = [QLineEdit(f"{g:g}") for g in DEFAULT_GAINS]
        for i, (name, edit) in enumerate(zip(("Kp", "Ki", "Kd"), self.gain_edits)):
            grid.addWidget(label(name, "caption"), 0, i)
            grid.addWidget(edit, 1, i)
            edit.returnPressed.connect(self._win._on_apply)
        self.btn_apply = button("Uygula")
        self.btn_apply.clicked.connect(self._win._on_apply)
        self._win._register_send(self.btn_apply, "Kazançları cihaza gönderir")
        lay.addLayout(grid)
        lay.addWidget(self.btn_apply)
        lay.addWidget(self._win._errors["gains"])
        return box

    # --- sağ sütun --------------------------------------------------------------

    def _build_main(self) -> QVBoxLayout:
        col = QVBoxLayout()
        col.setSpacing(GAP)
        row = QHBoxLayout()
        row.setSpacing(GAP)
        self.readouts = {}
        for key, caption in (("ref", "Hedef"), ("pos", "Bilye konumu"), ("u", "Servo açısı")):
            self.readouts[key] = Readout(caption, READOUT_SAMPLE)
            row.addWidget(self.readouts[key])
        self.readouts["band"] = Readout("Bantta · son 10 sn", BAND_SAMPLE)
        row.addWidget(self.readouts["band"])
        col.addLayout(row)
        col.addWidget(self._card_plot(), 1)
        bottom = QHBoxLayout()
        bottom.setSpacing(GAP)
        bottom.addWidget(self._card_metrics(), 3)
        bottom.addWidget(self._card_disturbances(), 2)
        col.addLayout(bottom)
        return col

    def _card_plot(self) -> QWidget:
        box, lay = card()
        lay.setContentsMargins(GAP, 8, GAP, 12)
        t = theme.tokens(theme.active_scheme())
        self.glw = pg.GraphicsLayoutWidget()
        self.glw.setBackground(t["card"])
        self.plot_pos = self.glw.addPlot(row=0, col=0)
        self.plot_u = self.glw.addPlot(row=1, col=0)
        self.glw.ci.layout.setRowStretchFactor(0, 3)
        self.glw.ci.layout.setRowStretchFactor(1, 2)
        self.plot_pos.setYRange(-250, 250, padding=0)
        self.plot_u.setYRange(-32, 32, padding=0)
        self.plot_u.setXLink(self.plot_pos)
        self.legend = self.plot_pos.addLegend(offset=(-10, 10))
        pens = theme.series_pens(theme.active_scheme())
        self.c_ref = self.plot_pos.plot(pen=pens["ref"], name="Hedef")
        self.c_pos = self.plot_pos.plot(pen=pens["pos"], name="Bilye konumu")
        self.c_model = self.plot_pos.plot(pen=pens["model"], name="Model")
        self.c_u = self.plot_u.plot(pen=pens["u"])
        self.c_band_hi, self.c_band_lo = pg.PlotCurveItem(), pg.PlotCurveItem()
        self.band_fill = pg.FillBetweenItem(self.c_band_hi, self.c_band_lo)
        self.band_fill.setZValue(-10)
        self.plot_pos.addItem(self.band_fill)
        self.plot_pos.setXRange(0, 30, padding=0)
        self.restyle(theme.active_scheme())
        lay.addWidget(self.glw, 1)

        ctl = QHBoxLayout()
        ctl.setSpacing(8)
        self.pause_btn = button("Duraklat")
        self.pause_btn.setCheckable(True)
        self.pause_btn.toggled.connect(self._win._on_pause)
        self.window_box = QComboBox()
        for s in WINDOWS_S:
            self.window_box.addItem(f"{s} sn", s)
        self.window_box.setCurrentIndex(WINDOWS_S.index(30))
        self.window_box.currentIndexChanged.connect(self._win._on_window_changed)
        self.btn_save = button("Kaydet")
        self.btn_save.setToolTip("CSV ve grafik görüntüsünü kaydeder (Ctrl+S)")
        self.btn_save.clicked.connect(self._win._save_dialog)
        for w in (self.pause_btn, label("Pencere", "caption"), self.window_box):
            ctl.addWidget(w)
        ctl.addStretch(1)
        ctl.addWidget(self.btn_save)
        lay.addLayout(ctl)
        return box

    def _card_metrics(self) -> QWidget:
        box, lay = card("Metrikler")
        grid = QGridLayout()
        grid.setSpacing(4)
        grid.setColumnStretch(0, 1)
        for col, head in enumerate(("Model", "Gerçek", "Fark"), start=1):
            cap = label(head, "caption")
            cap.setMinimumWidth(64)
            cap.setAlignment(Qt.AlignRight)
            grid.addWidget(cap, 0, col, Qt.AlignRight)
        self.metric_cells = []
        for row, (_, caption, _) in enumerate(METRIC_ROWS, start=1):
            grid.addWidget(label(caption), row, 0)
            cells = [label("—", "metricValue") for _ in range(3)]
            for col, cell in enumerate(cells, start=1):
                cell.setMinimumWidth(64)
                cell.setAlignment(Qt.AlignRight)
                grid.addWidget(cell, row, col, Qt.AlignRight)
            self.metric_cells.append(cells)
        lay.addLayout(grid)
        lay.addWidget(label("Yalnızca basamak sinyalinde dolu.", "caption"))
        return box

    def _card_disturbances(self) -> QWidget:
        box, lay = card("Bozucular")
        box.setToolTip(DISTURBANCE_TIP)
        self.dist_label = label("Bozucu yok")
        self.dist_label.setWordWrap(True)
        self.dist_label.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        lay.addWidget(self.dist_label)
        tip = label(DISTURBANCE_TIP, "caption")
        tip.setWordWrap(True)
        lay.addWidget(tip)
        lay.addStretch(1)
        return box

    # --- tema ----------------------------------------------------------------------

    def restyle(self, scheme: str) -> None:
        """Grafik zemini, eksenler, kalemler ve gösterge; tema değişince yeniden uygulanır."""
        self.glw.setBackground(theme.tokens(scheme)["card"])
        theme.style_plot(self.plot_pos, "Konum (mm)", None, scheme)
        theme.style_plot(self.plot_u, "Servo açısı (°)", "Zaman (s)", scheme)
        theme.style_legend(self.legend, scheme)
        self.band_fill.setBrush(theme.band_brush(scheme))
        pens = theme.series_pens(scheme)
        for curve, key in ((self.c_ref, "ref"), (self.c_pos, "pos"), (self.c_model, "model"),
                           (self.c_u, "u")):
            curve.setPen(pens[key])
