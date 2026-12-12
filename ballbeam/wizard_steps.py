"""Sihirbaz adımları 1-4: bağlantı ve I2C, servo kurulumu (T15, T9), ham akış (T6), işaret zinciri (T10)."""

from ballbeam.protocol import Ack, Config, Status
from ballbeam.wizard_core import ADC_ZERO, Action, Field, Step, View, Window, valid_median

REPLY_TIMEOUT_MS = 3000
V_SERVO_MIN = 4.8            # T15
TILT_LIMIT_DEG = 0.2         # T9
WIRE_TOP_V, WIRE_BOTTOM_V, WIRE_TOL = 1.87, 1.43, 0.15      # T6, ±%15
WIRE_OHM = (5.7, 7.8)
CENTER_COUNTS = (4000, 10000)            # bilye ortada: sıfır noktasının üstünde
MIN_VALID_FRACTION = 0.9
TREND_COUNTS = 300                       # ≈ 10 mm: eğim işareti için en küçük fark
SIGN_TILT_DEG = 12.0
SAFE = [("SRV", 0.0), ("RAW", 0)]


def _ms(x: float | None) -> str:
    return "—" if x is None else f"{x:g}".replace(".", ",")


class ConnectStep(Step):
    key, title = "connect", "Bağlantı ve I2C"
    intro = ("1. Kartı USB ile bağlayın; üst çubukta \"Bağlı\" yazmalı.",
             "2. Başlat'a basın: kart yanıt verir, tel ve ToF sensörü aranır.")

    def begin(self):
        self.ack, self.seen, self.t0 = False, None, self.ctx.now
        self.progress = "Kart yanıtı bekleniyor…"
        return [("PING",)]

    def on_msg(self, msg):
        t = getattr(msg, "t_ms", None)
        if self.t0 is None and t is not None:
            self.t0 = t
        if isinstance(msg, Ack) and msg.cmd == "PING":
            self.ack = True
        elif isinstance(msg, Status):
            self.seen = msg
        if self.ack and self.seen:
            return self._evaluate(self.seen)
        if t is not None and self.t0 is not None and t - self.t0 > REPLY_TIMEOUT_MS:
            return self.finish("fail", "Kart yanıt vermedi. USB kablosunu ve doğru portu kontrol edip yeniden deneyin.")
        return []

    def _evaluate(self, st: Status):
        problems = []
        if not st.ads_ok:
            problems.append("Tel sensörü (ADS1115, 0x48) bulunamadı. ADDR ucunun GND'ye, SDA'nın GPIO21'e, "
                            "SCL'nin GPIO22'ye bağlı olduğunu kontrol edin.")
        if not st.tof_ok:
            problems.append("ToF sensörü bulunamadı (0x29). VIN 3V3, SDA GPIO21, SCL GPIO22 bağlantısını kontrol edin.")
        data = {"ads_ok": st.ads_ok, "tof_ok": st.tof_ok, "tof_mm": st.tof_mm}
        if problems:
            return self.finish("fail", " ".join(problems), data)
        return self.finish("pass", "Kart yanıt verdi. Tel sensörü (0x48) ve ToF sensörü (0x29) bulundu.", data)


class ServoStep(Step):
    key, title = "servo", "Servo kurulumu"
    intro = ("1. Servo kurulumu sayfasında servoyu 0°'ye getirin, trimi ayarlayıp Trimi kaydet'e basın.",
             "2. T15: aynı sayfada 10 dk süpürme yapın. Sürerken servo besleme ucundaki en düşük gerilimi "
             "multimetreyle okuyun.",
             "3. T9: kirişin açısını su terazisiyle ölçün (yukarı eğim +).",
             "4. Süpürme bitince servoya ve adaptöre dokunun; çok sıcak olmamalı.")
    FIELDS = (Field("v_min", "Süpürmede en düşük servo gerilimi (V)"),
              Field("angle", "Ölçülen kiriş açısı (°)"),
              Field("touchable", "Servo ve adaptör dokunulabilir sıcaklıkta", "check"))

    def begin(self):
        self.pending, self.hint = None, ""
        return [("CFG",)]

    def view(self):
        restarts = self.ctx.restarts()
        lines = self.intro + (f"Süpürmede cihaz yeniden başlama sayısı: {restarts} (sayfadan alındı).",)
        return View(lines, (Action("Servo kurulumunu aç", "goto:servo"), Action("Kontrolü bitir", "submit", True)),
                    self.FIELDS, self.hint)

    def act(self, name, **kw):
        if name != "submit":
            return []
        v_min, angle = kw.get("v_min"), kw.get("angle")
        if v_min is None or angle is None:
            self.hint = "Gerilim ve açı değerlerini girin."
            return []
        self.hint = ""
        self.pending = (float(v_min), float(angle), bool(kw.get("touchable")))
        self.running = True
        return [("CFG",)]               # trimin kaydedildiği cihazdan şimdi okunur

    def on_msg(self, msg):
        if not isinstance(msg, Config) or self.pending is None:
            return []
        (v_min, angle, touchable), self.pending = self.pending, None
        restarts = self.ctx.restarts()
        checks = [(v_min >= V_SERVO_MIN, f"En düşük servo gerilimi {_ms(v_min)} V; en az {_ms(V_SERVO_MIN)} V olmalı."),
                  (restarts == 0, f"Süpürmede kart {restarts} kez yeniden başladı; 0 olmalı. Servo gücünü kontrol edin."),
                  (touchable, "Servo ya da adaptör sıcak; süpürmeyi durdurup soğumasını bekleyin."),
                  (abs(angle) <= TILT_LIMIT_DEG, f"Kiriş açısı {_ms(angle)}°; ±{_ms(TILT_LIMIT_DEG)}° içinde olmalı. "
                                                 "Trimi değiştirip kaydedin."),
                  (msg.saved, "Trim karta kaydedilmemiş. Servo kurulumunda Trimi kaydet'e basın.")]
        data = {"v_servo_min": v_min, "restarts": restarts, "touchable": touchable, "angle_deg": angle,
                "trim_us": msg.trim_us, "trim_saved": msg.saved}
        failed = [text for ok, text in checks if not ok]
        if failed:
            return self.finish("fail", " ".join(failed), data)
        return self.finish("pass", f"Servo gücü, süpürme ve seviye uygun (açı {_ms(angle)}°, trim {_ms(msg.trim_us)} µs).", data)


class RawFlowStep(Step):
    key, title = "raw", "Ham akış (T6)"
    intro = ("1. Multimetreyle tel üst ucu ve alt ucu gerilimini ölçüp yazın (beklenen ≈ 1,87 V ve ≈ 1,43 V).",
             "2. İsterseniz tel direncini yazın (5,7–7,8 Ω).",
             "3. Bilyeyi rayın ortasına koyup \"Bilye ortada, ölç\"e basın (2 s).",
             "4. Bilyeyi kaldırıp \"Bilye kalktı, ölç\"e basın (1 s).")
    FIELDS = (Field("top_v", "Tel üst ucu (V)"), Field("bottom_v", "Tel alt ucu (V)"),
              Field("ohm", "Tel direnci (Ω, isteğe bağlı)", "optional"))

    def begin(self):
        self.parts: dict[str, bool | None] = {"meter": None, "ball": None, "empty": None}
        self.notes: dict[str, str] = {}
        self.data: dict = {}
        self.window: Window | None = None
        self.kind = ""
        self.hint = ""
        return []

    def view(self):
        busy = self.window is not None
        acts = () if busy else (Action("Gerilimleri kaydet", "meter"), Action("Bilye ortada, ölç", "ball"),
                                Action("Bilye kalktı, ölç", "empty"))
        done = [f"{self.notes[k]}" for k in ("meter", "ball", "empty") if k in self.notes]
        progress = "Ölçülüyor…" if busy else self.hint
        return View(self.intro + tuple(done), acts, self.FIELDS, progress)

    def act(self, name, **kw):
        if self.window is not None:
            return []
        self.running = True
        if name == "meter":
            return self._meter(kw.get("top_v"), kw.get("bottom_v"), kw.get("ohm"))
        if name in ("ball", "empty"):
            self.kind, self.window = name, Window(2000 if name == "ball" else 1000)
            return [("RAW", 1)]
        return []

    def _meter(self, top, bottom, ohm):
        if top is None or bottom is None:
            self.hint = "Üst ve alt uç gerilimini girin."
            return []
        self.hint = ""
        bad = []
        for name, got, ref in (("üst", top, WIRE_TOP_V), ("alt", bottom, WIRE_BOTTOM_V)):
            if abs(got - ref) > WIRE_TOL * ref:
                bad.append(f"Tel {name} ucu {_ms(got)} V; ≈ {_ms(ref)} V (±%15) olmalı.")
        if ohm is not None and not WIRE_OHM[0] <= ohm <= WIRE_OHM[1]:
            bad.append(f"Tel direnci {_ms(ohm)} Ω; {_ms(WIRE_OHM[0])}–{_ms(WIRE_OHM[1])} Ω olmalı.")
        self.data["meter"] = {"top_v": top, "bottom_v": bottom, "ohm": ohm}
        self.parts["meter"] = not bad
        self.notes["meter"] = " ".join(bad) or f"Gerilimler uygun ({_ms(top)} V, {_ms(bottom)} V)."
        return self._maybe_finish([])

    def on_msg(self, msg):
        if self.window is None or not self.window.feed(msg):
            return []
        w, self.window = self.window, None
        if self.kind == "ball":
            self._eval_ball(w)
        else:
            self._eval_empty(w)
        return self._maybe_finish([]) or [("RAW", 0)]

    def _eval_ball(self, w: Window):
        med = valid_median(w)
        frac = len(w.valid_adc) / max(1, len(w.raw))
        if med is None or frac < MIN_VALID_FRACTION:
            self.parts["ball"], self.notes["ball"] = False, (
                "Tel okuması geçersiz. Bilyenin rayın ortasında tele değdiğinden ve tel bağlantısından emin olun.")
        else:
            counts = med - ADC_ZERO
            ok = CENTER_COUNTS[0] <= counts <= CENTER_COUNTS[1]
            self.parts["ball"] = ok
            self.notes["ball"] = (f"Bilye ortada: sayım {med:.0f} (beklenen ≈ 39780)." if ok else
                                  f"Bilye ortada sayım {med:.0f}; {ADC_ZERO + CENTER_COUNTS[0]}–{ADC_ZERO + CENTER_COUNTS[1]} "
                                  "olmalı. Tel besleme gerilimini ve bilyenin yerini kontrol edin.")
            self.data["ball_median"] = med
        self.data["ball_samples"] = len(w.raw)
        self._raw = list(w.raw)

    def _eval_empty(self, w: Window):
        zeros = sum(1 for _, a in w.raw if a == 0) / max(1, len(w.raw))
        ok = bool(w.raw) and zeros >= 0.95
        self.parts["empty"] = ok
        self.notes["empty"] = ("Bilye yokken sayım 0: bilye algılanmıyor, doğru." if ok else
                               "Bilye kalkmış olmasına rağmen tel okuması var. Bilyeyi tamamen kaldırın ya da tel ucunu kontrol edin.")
        self.data["empty_zero_fraction"] = zeros

    def _maybe_finish(self, cmds):
        if any(v is None for v in self.parts.values()):
            return cmds
        ok = all(self.parts.values())
        text = " ".join(self.notes[k] for k in ("meter", "ball", "empty"))
        return cmds + self.finish("pass" if ok else "fail", text, dict(self.data),
                                  getattr(self, "_raw", []))

    def cleanup(self):
        self.window = None
        return [("RAW", 0)]


class SignChainStep(Step):
    key, title = "sign", "İşaret zinciri (T10)"
    intro = ("1. Bilyeyi kirişin ortasına koyup parmakla tutun.", "2. Tuttum'a basın: kiriş + yönüne yatar.",
             "3. Bilyeyi bırakıp Bıraktım'a basın; 3 s izlenir.", "4. Bilyenin hangi uca gittiğini yanıtlayın.")

    def begin(self):
        self.phase, self.hint, self.window = "hold", "", None
        self.offer_flip, self.flipped, self.rising, self.delta = False, False, None, 0.0
        self.direction = self.ctx.cfg.direction if self.ctx.cfg else 1
        return [("CFG",), ("RAW", 1), ("SRV", 0.0)]

    def view(self):
        if self.result:
            actions = (Action("Servo yönünü çevir", "flip", True),) if self.offer_flip else ()
            return View((self.result.message,), actions)
        if self.phase == "hold":
            return View(self.intro[:2], (Action("Tuttum", "hold", True),), (), self.hint)
        if self.phase == "armed":
            return View(("Kiriş yatırıldı. Bilyeyi bırakın.",), (Action("Bıraktım", "release", True),))
        if self.phase == "watch":
            return View(("Bilye izleniyor…",), (), (), "Bilye izleniyor…")
        return View(("Bilye servo tarafındaki uca mı gitti?",),
                    (Action("Evet, servo tarafındaki uca gitti", "answer_yes", True),
                     Action("Hayır, öbür uca gitti", "answer_no")))

    def act(self, name, **kw):
        if name == "hold" and self.phase == "hold":
            self.phase, self.running = "armed", True
            return [("SRV", SIGN_TILT_DEG)]
        if name == "release" and self.phase == "armed":
            self.phase, self.window = "watch", Window(3000)
            return []
        if name in ("answer_yes", "answer_no") and self.phase == "ask":
            return self._decide(name == "answer_yes")
        if name == "flip" and self.offer_flip:
            self.direction = -self.direction
            self.flipped, self.offer_flip, self.result = True, False, None
            self.phase, self.hint, self.running = "hold", "Servo yönü çevrildi ve kaydedildi. Bilyeyi ortaya koyup tekrar deneyin.", True
            return [("SDIR", self.direction), ("SAVE",), ("CFG",), ("SRV", 0.0), ("RAW", 1)]
        return []

    def on_msg(self, msg):
        if isinstance(msg, Config):
            self.direction = msg.direction          # cihazdaki gerçek yön
        if self.window is None or not self.window.feed(msg):
            return []
        w, self.window = self.window, None
        self._raw = list(w.raw)
        adc = w.valid_adc
        if len(adc) < 40:
            return self._retry("Tel okuması yok. Bilyenin tele değdiğinden emin olup tekrar deneyin.")
        n = max(5, len(adc) // 5)
        self.delta = sum(adc[-n:]) / n - sum(adc[:n]) / n
        if abs(self.delta) < TREND_COUNTS:
            return self._retry("Bilye hareket etmedi. Bilyenin serbest olduğundan emin olup tekrar deneyin.")
        self.rising, self.phase = self.delta > 0, "ask"
        return []

    def _retry(self, hint):
        self.phase, self.hint = "hold", hint
        return [("SRV", 0.0)]

    def _decide(self, toward_servo: bool):
        data = {"rising": self.rising, "toward_servo": toward_servo, "delta_counts": self.delta,
                "direction": self.direction, "direction_flipped": self.flipped}
        samples = getattr(self, "_raw", [])
        if toward_servo:
            fixed = " Servo yönü çevrilip kaydedildi." if self.flipped else ""
            note = "" if self.rising else " Tel uçları ters bağlı görünüyor; tampon kalibrasyonu bunu düzeltir."
            self.phase = "done"
            return self.finish("pass", "Bilye servo tarafına gitti." + note + fixed, data, samples)
        self.offer_flip, self.phase = True, "done"
        return self.finish("fail", "Servo yönü ters görünüyor: kiriş beklenenin tersine yattı. "
                                   "Servo yönünü çevir'e basıp adımı tekrar edin.", data, samples)

    def cleanup(self):
        self.window = None
        return list(SAFE)
