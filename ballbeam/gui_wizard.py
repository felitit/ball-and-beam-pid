"""Test sihirbazı sayfası: solda adım listesi (durum metinli), sağda seçili adımın kartı. Mantık wizard_core'da."""

from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QButtonGroup, QCheckBox, QFormLayout, QHBoxLayout, QLineEdit, QScrollArea, QVBoxLayout, QWidget,
)

from ballbeam.gui_widgets import GAP, PAGE_MARGIN, button, card, label, parse_number, set_tone
from ballbeam.protocol import Status
from ballbeam.wizard_core import STATUS_TONES, View, WizardCore, load_settings, save_settings

LIST_WIDTH = 330
REFRESH_MS = 100
AUTO_KEY = "auto_calibrate"
SOURCE_NAMES = ("Tel", "ToF")
SOURCE_HINT = "ToF modunda kalibrasyon yalnız ToF sensörünü ölçer; ADS1115 gerekmez. Seçim karta kaydedilir."
AUTO_WAIT_MS = 3000   # açılışta ADS1115 için en çok bu kadar beklenir (cihaz ms)


class WizardPage(QWidget):
    def __init__(self, win, data_dir: Path, core: WizardCore | None = None) -> None:
        super().__init__()
        self.setObjectName("page")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self._win, self._data_dir = win, Path(data_dir)
        self.core = core or WizardCore(self._data_dir, restarts=self._servo_restarts)
        self.selected = 0
        self._sig = None
        self._fields: dict[str, QWidget] = {}
        self._auto_pending = False
        self._build()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh)
        self._timer.start(REFRESH_MS)
        self.refresh()

    def _servo_restarts(self) -> int:
        return getattr(self._win._pages.get("servo"), "restarts", 0)

    # --- arayüz ---------------------------------------------------------------

    def _build(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(PAGE_MARGIN, PAGE_MARGIN, PAGE_MARGIN, PAGE_MARGIN)
        outer.setSpacing(GAP)
        outer.addWidget(label("Test sihirbazı", "pageTitle"))
        row = QHBoxLayout()
        row.setSpacing(GAP)
        row.addWidget(self._build_list())
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        scroll.setWidget(self._build_detail())
        row.addWidget(scroll, 1)
        outer.addLayout(row, 1)

    def _build_list(self) -> QWidget:
        box, lay = card("Adımlar")
        box.setFixedWidth(LIST_WIDTH)
        self.step_buttons, self.status_labels = [], []
        group = QButtonGroup(self)
        for i, step in enumerate(self.core.steps):
            line = QHBoxLayout()
            b = button(f"{i + 1}. {step.title}", "navItem")
            b.setCheckable(True)
            b.clicked.connect(lambda _=False, k=i: self.select_index(k))
            group.addButton(b)
            status = label("Bekliyor", "caption")
            status.setMinimumWidth(64)
            status.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            line.addWidget(b, 1)
            line.addWidget(status)
            lay.addLayout(line)
            self.step_buttons.append(b)
            self.status_labels.append(status)
        lay.addStretch(1)
        return box

    def _build_detail(self) -> QWidget:
        box, lay = card()
        self.title = label("", "cardTitle")
        self.lines = label("", "body")
        self.lines.setWordWrap(True)
        self.warn = label("", "warnText")
        self.warn.setWordWrap(True)
        self.btn_override = button("Yine de devam et")
        self.btn_override.clicked.connect(self._override)
        self.progress = label("", "caption")
        self.progress.setWordWrap(True)
        self.form = QFormLayout()
        self.form.setSpacing(8)
        self.actions = QHBoxLayout()
        self.actions.setSpacing(8)
        self.btn_start = button("Başlat", "btnRun")
        self.btn_start.clicked.connect(self._on_start)
        self.btn_cancel = button("Vazgeç")
        self.btn_cancel.clicked.connect(self._on_cancel)
        self.btn_skip = button("Adımı atla")
        self.btn_skip.clicked.connect(self._on_skip)
        self.chk_auto = QCheckBox("Açılışta otomatik kalibre et")
        self.chk_auto.setChecked(bool(load_settings(self._data_dir).get(AUTO_KEY)))
        self.chk_auto.toggled.connect(self._on_auto_toggled)
        self.verdict = label("", "caption")
        self.message = label("", "body")
        self.message.setWordWrap(True)
        self.message.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.detail = label("", "caption")
        self.detail.setWordWrap(True)
        self.detail.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.source_row = self._build_source_row()
        common = QHBoxLayout()
        common.setSpacing(8)
        for w in (self.btn_start, self.btn_cancel, self.btn_skip):
            common.addWidget(w)
        common.addStretch(1)
        for w in (self.title, self.verdict, self.message, self.detail, self.lines, self.warn, self.btn_override):
            lay.addWidget(w)
        lay.addWidget(self.source_row)
        lay.addLayout(self.form)
        lay.addLayout(self.actions)
        lay.addWidget(self.progress)
        lay.addLayout(common)
        lay.addWidget(self.chk_auto)
        lay.addStretch(1)
        return box

    def _build_source_row(self) -> QWidget:
        """Ana sensör: Tel / ToF. Seçim cihaza gider (SRC + SAVE); düğme durumu CFG yanıtından gelir."""
        row = QWidget()
        lay = QVBoxLayout(row)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        line = QHBoxLayout()
        line.setSpacing(8)
        line.addWidget(label("Ana sensör", "caption"))
        group = QButtonGroup(self)
        self.source_buttons = []
        for src, text in enumerate(SOURCE_NAMES):
            b = button(text, "navItem")
            b.setCheckable(True)
            b.setMinimumWidth(72)
            b.clicked.connect(lambda _=False, k=src: self._win.set_source(k))
            group.addButton(b)
            line.addWidget(b)
            self.source_buttons.append(b)
        line.addStretch(1)
        lay.addLayout(line)
        hint = label(SOURCE_HINT, "caption")
        hint.setWordWrap(True)
        lay.addWidget(hint)
        return row

    # --- seçim ve eylemler ----------------------------------------------------------

    @property
    def step(self):
        return self.core.steps[self.selected]

    def select_index(self, i: int) -> None:
        self.selected = i
        self.refresh()

    def select_step(self, key: str) -> None:
        self.select_index(self.core.index(key))

    def _send(self, cmds) -> None:
        for cmd in cmds:
            self._win.send_command(*cmd)

    def start_step(self, key: str) -> None:
        self.selected = self.core.index(key)
        self._send(self.core.start(key))
        self.refresh()

    def field_values(self) -> dict:
        out = {}
        for key, w in self._fields.items():
            if isinstance(w, QCheckBox):
                out[key] = w.isChecked()
                continue
            try:
                out[key] = parse_number(w.text(), key)
            except ValueError:
                out[key] = None
        return out

    def do_action(self, name: str) -> None:
        if name.startswith("goto:"):
            return self._win.show_page(name.split(":", 1)[1])
        self._send(self.core.act(self.step.key, name, **self.field_values()))
        self.refresh()

    def _on_start(self) -> None:
        self.start_step(self.step.key)

    def _on_cancel(self) -> None:
        self._send(self.core.cancel())
        self.refresh()

    def _on_skip(self) -> None:
        self._send(self.core.skip(self.step.key))
        self.refresh()

    def _override(self) -> None:
        self.core.override.add(self.step.key)
        self.refresh()

    def _on_auto_toggled(self, on: bool) -> None:
        settings = load_settings(self._data_dir)
        settings[AUTO_KEY] = bool(on)
        try:
            save_settings(self._data_dir, settings)
        except OSError as e:
            self._win._notify(f"Ayar kaydedilemedi: {e}")

    # --- cihaz iletileri ve kancalar -------------------------------------------------

    def handle(self, msg) -> None:
        self._send(self.core.feed(msg))
        if self._auto_pending and isinstance(msg, Status):
            ready = msg.tof_ok if self._win.source == 1 else msg.ads_ok
            if ready:                            # ana sensör hazır olunca başla
                self._auto_pending = False
                self.start_step("cal")
                self._win._notify("Açılışta otomatik kalibrasyon başladı.")
            elif msg.t_ms >= AUTO_WAIT_MS:       # ADS hiç gelmedi: kiriş oynatılmaz
                self._auto_pending = False
                self._win._notify("Otomatik kalibrasyon yapılmadı: ToF sensörü (0x29) bulunamadı."
                                  if self._win.source == 1 else
                                  "Otomatik kalibrasyon yapılmadı: tel sensörü (ADS1115) bulunamadı.")

    def on_connected(self, connected: bool) -> None:
        if connected and load_settings(self._data_dir).get(AUTO_KEY):
            self._auto_pending = True
        self.refresh()

    def on_source(self, _src: int) -> None:
        self._sig = None                         # kaynağa bağlı adım metinleri yeniden kurulur
        self.refresh()

    def on_stop(self) -> None:
        self._send(self.core.cancel())
        self.refresh()

    def restyle(self, _scheme: str) -> None:
        self.refresh(force=True)

    # --- görünüm ---------------------------------------------------------------------

    def refresh(self, force: bool = False) -> None:
        for i, step in enumerate(self.core.steps):
            self.step_buttons[i].setChecked(i == self.selected)
            self.status_labels[i].setText(self.core.label(step.key))
            tone = STATUS_TONES[self.core.state(step.key)]
            if self.status_labels[i].property("tone") != tone or force:
                self.status_labels[i].setProperty("tone", tone)
                set_tone(self.status_labels[i], tone)
        step = self.step
        view = step.view() if step.state == "running" or step.result else View(step.intro)
        sig = (step.key, step.state, tuple((a.name, a.label) for a in view.actions),
               tuple(f.key for f in view.fields))
        if sig != self._sig:
            self._sig = sig
            self._rebuild(view)
        self.title.setText(f"{self.selected + 1}. {step.title}")
        self.lines.setText("\n".join(view.lines))
        self.progress.setText(view.progress or step.progress)
        self._refresh_flow(step)
        self._refresh_result(step)

    def _rebuild(self, view: View) -> None:
        while self.form.rowCount():
            self.form.removeRow(0)
        self._fields = {}
        for f in view.fields:
            w = QCheckBox() if f.kind == "check" else QLineEdit(f.default)
            if f.kind == "optional":
                w.setPlaceholderText("boş bırakılabilir")
            self._fields[f.key] = w
            self.form.addRow(label(f.label, "caption"), w)
        while self.actions.count():
            item = self.actions.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        for a in view.actions:
            b = button(a.label, "btnRun" if a.primary else None)
            b.clicked.connect(lambda _=False, n=a.name: self.do_action(n))
            self.actions.addWidget(b)
        self.actions.addStretch(1)

    def _refresh_flow(self, step) -> None:
        blockers = [] if step.key in self.core.override else self.core.blockers(step.key)
        self.warn.setVisible(bool(blockers) and not step.running)
        self.btn_override.setVisible(self.warn.isVisible())
        if blockers:
            self.warn.setText(f"Önceki adım kaldı: {', '.join(blockers)}. Yine de devam edebilirsiniz.")
        running = step.running
        connected = bool(self._win._connected)
        self.btn_start.setText(step.start_label if step.result is None else "Yeniden çalıştır")
        self.btn_start.setVisible(not running)
        self.btn_start.setEnabled(connected and not blockers)
        self.btn_start.setToolTip("" if connected else "Bağlantı yok: komut gönderilemez.")
        self.btn_cancel.setVisible(running)
        self.btn_skip.setVisible(not running and self.core.state(step.key) != "skipped")
        self.chk_auto.setVisible(step.key == "cal")
        self.source_row.setVisible(step.key == "cal")
        idle = not any(s.running for s in self.core.steps)
        for i, b in enumerate(self.source_buttons):
            b.setChecked(i == self._win.source)
            b.setEnabled(connected and idle)

    def _refresh_result(self, step) -> None:
        shown = step.result is not None and not step.running
        self.verdict.setVisible(shown)
        self.message.setVisible(shown)
        self.detail.setVisible(shown and bool(step.result.detail))
        if shown:
            self.detail.setText(step.result.detail)
            self.verdict.setText(self.core.label(step.key))
            set_tone(self.verdict, STATUS_TONES[step.result.verdict])
            self.message.setText(step.result.message)
