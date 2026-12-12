"""Pencere kabuğu: üst çubuk, kenar çubuğu, sayfa kaydı ve kalibrasyon-yok durumu (MainWindow karışımı).

Sayfalar isteğe bağlı kanca yöntemleri tanımlayabilir: `on_enter`, `on_leave`, `on_stop`,
`on_connected(bool)`, `handle(msg)` (cihazdan gelen her ileti; `add_listener` ile de eklenebilir).
"""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QButtonGroup, QFrame, QHBoxLayout, QStackedWidget, QVBoxLayout, QWidget

from ballbeam.controller import DEFAULT_GAINS
from ballbeam.gui_widgets import Badge, button
from ballbeam.protocol import Config, Err, Status

SIDEBAR_WIDTH = 208
NO_LINK_TIP = "Bağlantı yok: komut gönderilemez."
NO_CAL_TEXT = "Kalibrasyon yok. Test sihirbazında Kalibre et'e basın."
NO_CAL_TOF_TEXT = "ToF kalibrasyonu yok. Test sihirbazında Kalibre et'e basın."
TOF_BADGE_TEXT = "ToF modu (geçici)"


class ShellMixin:
    # --- sayfalar ---------------------------------------------------------------

    def add_page(self, key: str, title: str, widget: QWidget) -> None:
        """Kenar çubuğuna metinli öğe ve yığına sayfa ekler; ilk eklenen açılır."""
        btn = button(title, "navItem")
        btn.setCheckable(True)
        btn.setCursor(Qt.PointingHandCursor)
        btn.clicked.connect(lambda _=False, k=key: self.show_page(k))
        self._nav_group.addButton(btn)
        self._nav_lay.insertWidget(self._nav_lay.count() - 1, btn)
        self._nav[key] = btn
        self._pages[key] = widget
        self._stack.addWidget(widget)
        if len(self._pages) == 1:
            self.show_page(key)

    def show_page(self, key: str) -> None:
        old, new = self._stack.currentWidget(), self._pages[key]
        if old is not None and old is not new and hasattr(old, "on_leave"):
            old.on_leave()
        self._stack.setCurrentWidget(new)
        self._nav[key].setChecked(True)
        if old is not new and hasattr(new, "on_enter"):
            new.on_enter()

    def current_page(self) -> str:
        return next(k for k, w in self._pages.items() if w is self._stack.currentWidget())

    def add_listener(self, fn) -> None:
        self._listeners.append(fn)

    def _call_pages(self, hook: str, *args) -> None:
        for page in self._pages.values():
            if hasattr(page, hook):
                getattr(page, hook)(*args)

    def _dispatch(self, msg) -> None:
        """Cihazdan gelen her ileti (Telemetry, RawSample, Status, Config, Ack, Err) sayfalara gider."""
        self._track_cal(msg)
        self._call_pages("handle", msg)
        for fn in self._listeners:
            fn(msg)

    def open_calibration(self) -> None:
        self.show_page("wizard")
        if hasattr(self._pages["wizard"], "select_step"):
            self._pages["wizard"].select_step("cal")

    # --- komut gönderme (sayfalar için) ----------------------------------------

    def send_command(self, name: str, *args) -> bool:
        """Sayfa komutu: alan hatası göstermez; başarısızlıkta durum çubuğuna ileti yazar."""
        if not self._client.connected:
            self._notify("Bağlantı yok. Komut gönderilmedi; Yeniden bağlan'a basın.")
            return False
        try:
            self._client.send(name, *args)
        except ValueError as e:
            self._notify(f"Komut geçersiz: {e}")
            return False
        self._last_group = None
        return True

    # --- kalibrasyon yok ---------------------------------------------------------

    @property
    def no_cal(self) -> bool:
        return self._no_cal

    @property
    def source(self) -> int:
        """Cihazdaki ana sensör: 0 tel, 1 ToF (CFG ile okunur; okunana dek tel)."""
        return self._src or 0

    @property
    def no_cal_text(self) -> str:
        return NO_CAL_TOF_TEXT if self.source == 1 else NO_CAL_TEXT

    def set_source(self, src: int) -> None:
        """`SRC` + `SAVE` yollar; seçim cihazın `CFG` yanıtıyla doğrulanınca geçerli olur."""
        for cmd in (("SRC", src), ("SAVE",), ("CFG",)):
            if not self.send_command(*cmd):
                return

    def _track_cal(self, msg) -> None:
        if isinstance(msg, Config):
            self._set_src(msg.src)
        if isinstance(msg, (Status, Config)):
            self._set_no_cal(not msg.cal_ok)
        elif isinstance(msg, Err) and msg.reason == "no_cal":
            self._set_no_cal(True)

    def _set_src(self, src: int) -> None:
        prev, self._src = self._src, int(src)
        if prev == self._src:
            return
        self._src_badge.setVisible(self._src == 1)
        self._call_pages("on_source", self._src)
        first = prev is None
        # ilk CFG: tel modunda cihaz varsayılanı hâlâ geçerliyse (kullanıcı kazanç göndermediyse) uygulamanın tel kazançları gider
        if not first or self._src == 1 or (self._src == 0 and self._gains == DEFAULT_GAINS):
            note = self._message
            self._apply_source_gains()
            if first:
                self._notify(note)                # açılış/yeniden başlama iletisi kazanç iletisiyle ezilmesin
        self._refresh_no_cal()

    def _set_no_cal(self, flag: bool) -> None:
        if flag == self._no_cal:
            return
        self._no_cal = flag
        self._cal_badge.setVisible(flag)
        self._refresh_no_cal()

    def _refresh_no_cal(self) -> None:
        self._cal_badge.set_state(self.no_cal_text, "warn")
        self._refresh_send_state()
        self._set_field_error("run", self.no_cal_text if self._no_cal else "")

    def _refresh_send_state(self) -> None:
        connected = bool(self._connected)
        for w, tip in self._send_widgets:
            blocked = w is self.btn_run and self._no_cal
            w.setEnabled(connected and not blocked)
            w.setToolTip(self.no_cal_text if connected and blocked else tip if connected else NO_LINK_TIP)

    # --- kabuk kurulumu ---------------------------------------------------------

    def _build_top_bar(self) -> QWidget:
        bar = QFrame()
        bar.setObjectName("topbar")
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(24, 12, 24, 12)
        lay.setSpacing(12)
        self._conn_label, self._state_badge, self._cal_badge = Badge(), Badge(), Badge()
        self._src_badge = Badge()
        self._src_badge.set_state(TOF_BADGE_TEXT, "warn")
        self._src_badge.setVisible(False)
        self._cal_badge.set_state(NO_CAL_TEXT, "warn")
        self._cal_badge.setVisible(False)
        self.btn_reconnect = button("Yeniden bağlan")
        self.btn_reconnect.clicked.connect(self._do_reconnect)
        self.btn_calibrate = button("Kalibre et")
        self.btn_calibrate.setToolTip("Test sihirbazında kalibrasyon adımını açar")
        self.btn_calibrate.clicked.connect(self.open_calibration)
        self.btn_stop = button("Durdur", "btnStop")
        self.btn_stop.clicked.connect(self.send_stop)
        self._register_send(self.btn_stop, "Kontrolü durdurur, kirişi yataya getirir (Esc)")
        for w in (self._conn_label, self._state_badge, self._src_badge, self._cal_badge, self.btn_reconnect):
            lay.addWidget(w)
        lay.addStretch(1)
        lay.addWidget(self.btn_calibrate)
        lay.addWidget(self.btn_stop)
        return bar

    def _build_sidebar(self) -> QWidget:
        side = QFrame()
        side.setObjectName("sidebar")
        side.setFixedWidth(SIDEBAR_WIDTH)
        self._nav_lay = QVBoxLayout(side)
        self._nav_lay.setContentsMargins(12, 16, 12, 16)
        self._nav_lay.setSpacing(4)
        self._nav_lay.addStretch(1)
        self._nav_group = QButtonGroup(self)
        self._nav_group.setExclusive(True)
        return side

    def _build_body(self) -> QWidget:
        root = QWidget()
        root.setObjectName("root")
        col = QVBoxLayout(root)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(0)
        col.addWidget(self._build_top_bar())
        body = QHBoxLayout()
        body.setSpacing(0)
        body.addWidget(self._build_sidebar())
        self._stack = QStackedWidget()
        body.addWidget(self._stack, 1)
        col.addLayout(body, 1)
        return root
