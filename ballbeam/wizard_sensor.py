"""Sihirbaz adımları 5-6: tampon kalibrasyonu ve sensör go/no-go (T14b, T7)."""

import math
import statistics

from ballbeam import calib_store
from ballbeam.calib_store import BumperCalibration, SettleDetector
from ballbeam.observer import TOF_VALID_MAX_MM
from ballbeam.protocol import Config, RawSample, Status
from ballbeam.wizard_core import Action, Field, Step, View, Window, num

TILT_DEG = 20.0              # tamponlara yatırma (SETUP); r_b=200: ≈ 3° kiriş (8° sürtünmeyi yenmedi, tezgâh 2026-12-01)
ROLL_DEG = 8.0               # tel–ToF karşılaştırması için yavaş yuvarlanma
NOISE_WINDOW_MS = 5000
NOISE_LIMIT_MM = 5.0         # kiriş boyunun %1'i
RMS_LIMIT_MM = 2.0           # KULLANICI KARARI: tel–ToF rms
TOF_NOISE_LIMIT_MM = 2.0
MAX_ZERO_RUN = 2             # T7: ardışık adc = 0 en çok 2 örnek
SETTLE_MIN_MS, SETTLE_TIMEOUT_MS = 1000, 15000
ROLL_TIMEOUT_MS = 12000
MOVED_COUNTS = 300
MAX_LAG_SAMPLES = 5          # ToF gecikmesi 0-50 ms taranır
LATTICE_MM = (-230.0, -153.3, -76.7, 0.0, 76.7, 153.3, 230.0)
FILTER_WIDTH = 5
NO_ADS = ("Tel sensörü (ADS1115, 0x48) bulunamadı; bu adım onsuz yapılamaz. "
          "ADS1115'i güç kapalıyken bağlayıp 1. adımı yeniden çalıştırın.")


def refuse_without_ads(step) -> list:
    """ADS yoksa adımı kiriş hiç oynatılmadan (komut yollamadan) 'Kaldı' bitirir."""
    step.finish("fail", NO_ADS, {"error": "ads_missing"})
    return []


NO_TOF = ("ToF sensörü (0x29) bulunamadı. Bağlantıyı kontrol edip 1. adımı yeniden çalıştırın; "
          "kiriş oynatılmadı.")
TOF_SKIP = "ToF modunda bu adım tel sensörünü ölçer; tel düzelince çalıştırın."


def tof_missing(ctx) -> bool:
    """Cihaz durumu biliniyor ve ToF (VL53L0X) yanıt vermiyorsa True."""
    return ctx.status is not None and not ctx.status.tof_ok


def ads_missing(ctx) -> bool:
    """Cihaz durumu biliniyor ve ADS1115 yanıt vermiyorsa True."""
    return ctx.status is not None and not ctx.status.ads_ok


def median_filter(values: list[float], width: int = FILTER_WIDTH) -> list[float]:
    half = width // 2
    return [statistics.median(values[max(0, i - half):i + half + 1]) for i in range(len(values))]


def peak_to_peak(values: list[float]) -> float:
    return max(values) - min(values) if values else math.nan


TEL_TOF_MIN_SAMPLES = 5    # rms için en az karşılaştırma örneği (ToF yalnız kirişin ~100 mm'lik ucunu görür, ~30 Hz)


def tel_tof_rms(raw, tof, tel_cal, tof_cal) -> tuple[float, int] | None:
    """Süzülmüş tel konumu ile ToF konumu farkının rms'i (mm) ve ToF gecikmesi (ms).

    Yalnız görüş penceresindeki (<= TOF_VALID_MAX_MM) ToF örnekleri kullanılır; tünel zemini ~114 mm'de
    ToF görüş dışıdır. Yeterli örnek yoksa None.

    ToF ölçümü telden gecikmeli geldiği için 0-50 ms kaydırma taranır, en küçük rms alınır."""
    adc = [a for _, a in raw]
    pos = {t: tel_cal[0] * v + tel_cal[1] for (t, _), v in zip(raw, median_filter(adc))}
    best = None
    for lag in range(MAX_LAG_SAMPLES + 1):
        diffs = [tof_cal[0] * mm + tof_cal[1] - pos[t - 10 * lag] for t, mm in tof if mm <= TOF_VALID_MAX_MM and t - 10 * lag in pos]
        if len(diffs) >= TEL_TOF_MIN_SAMPLES:
            rms = math.sqrt(sum(d * d for d in diffs) / len(diffs))
            if best is None or rms < best[0]:
                best = (rms, lag * 10)
    return best


class CalStep(Step):
    key, title, start_label = "cal", "Tampon kalibrasyonu", "Kalibre et"
    intro = ("1. Bilyeyi rayın ortasına koyun.",
             "2. Kalibre et'e basın: kiriş önce servo tarafına, sonra öbür tarafa yatar (yaklaşık 15 sn).",
             "3. Sonuç yazısını görene kadar kirişe ve bilyeye dokunmayın.")
    PROGRESS = {"plus": "Kiriş servo tarafına yatırılıyor, bilye oturuyor…", "minus": "Kiriş öbür tarafa yatırılıyor, bilye oturuyor…",
                "verify": "Ayarlar karta yazıldı, geri okunuyor…"}

    def begin(self):
        tof = self.ctx.src == 1
        self.cal = BumperCalibration(clock=self.ctx.clock, source="tof" if tof else "tel",
                                     prev_tel_k=self._previous_tel_k())
        if tof and tof_missing(self.ctx):
            self.finish("fail", NO_TOF, {"error": "tof_missing"})
            return []
        if not tof and ads_missing(self.ctx):
            return refuse_without_ads(self)
        self.progress = self.PROGRESS["plus"]
        return self.cal.start()

    def _previous_tel_k(self) -> float | None:
        """Önceki geçerli tel eğimi: cihaz kalibreliyse ondan, yoksa son kayıttan; yoksa None."""
        cfg = self.ctx.cfg
        if cfg is not None and cfg.cal_ok and cfg.tel_k:
            return cfg.tel_k
        try:
            rec = calib_store.load_latest(self.ctx.data_dir / "calibration")
        except (OSError, ValueError, KeyError):
            return None
        return rec.tel_k if rec is not None and rec.tel_k else None

    def on_msg(self, msg):
        cmds = self.cal.feed(msg)
        self.progress = self.cal.progress if self.cal.wiggling else self.PROGRESS.get(self.cal.state, "")
        if self.cal.state == "failed":
            return cmds + self.finish("fail", f"Kalibrasyon başarısız: {self.cal.error}", {"error": self.cal.error})
        if self.cal.state == "done":
            return cmds + self._done(self.cal.result)
        return cmds

    def _done(self, rec):
        note = ""
        try:
            path = str(calib_store.save_record(rec, self.ctx.data_dir / "calibration"))
        except OSError as e:
            path, note = "", f" Dosya kaydedilemedi: {e}"
        if self.cal.source == "tof":
            tof = f"ToF: konum = {num(rec.tof_k, 3)}·okuma {num(rec.tof_b, 1, True)}"
            data = {**rec.to_dict(), "written_to_nvs": True, "read_back_matches": True, "json_path": path}
            return self.finish("pass", "Kalibrasyon tamam (ToF). Karta yazıldı.", data,
                               detail=f"{tof}. Geri okundu.{note}" + (f" Dosya: {path}" if path else ""))
        tof = (f"ToF: konum = {num(rec.tof_k, 3)}·okuma {num(rec.tof_b, 1, True)}" if rec.tof_k else "ToF kalibrasyonu yok")
        text = (f"Kalibrasyon tamam. Tel: konum = {num(rec.tel_k, 5)}·sayım {num(rec.tel_b, 1, True)}; {tof}. "
                f"Karta yazıldı ve geri okundu.{note}")
        data = {**rec.to_dict(), "written_to_nvs": True, "read_back_matches": True, "json_path": path}
        return self.finish("pass", text + (f" Dosya: {path}" if path else ""), data)

    def cleanup(self):
        return self.cal.cancel() if self.cal.state not in ("done", "failed") else []


class SensorStep(Step):
    key, title = "sensor", "Sensör go/no-go (T14b)"
    _INTRO = ("1. Bilyenin rayda olduğundan emin olun; tünel takılı kalabilir.",
             "2. Başlat'a basın: kiriş iki tampona yatar, her birinde 5 s gürültü ölçülür.",
             "3. Sonra kiriş küçük açıyla yatar, bilye bir tampondan ötekine yuvarlanır (tel–ToF karşılaştırması).",
             "4. Sonuç yazısını görene kadar kirişe dokunmayın.")
    @property
    def intro(self):
        return (TOF_SKIP, "Adımı atla'ya basabilirsiniz.") if self.ctx.src == 1 else self._INTRO

    @property
    def skip_suggested(self):
        return self.ctx.src == 1

    PROGRESS = {"cfg": "Cihaz ayarı okunuyor…", "settle_p": "Kiriş servo tarafına yatırılıyor, bilye oturuyor…",
                "noise_p": "Servo tarafındaki tamponda gürültü ölçülüyor (5 sn)…", "settle_m": "Kiriş öbür tarafa yatırılıyor, bilye oturuyor…",
                "noise_m": "Öbür tamponda gürültü ölçülüyor (5 sn)…", "roll": "Bilye yuvarlanıyor, tel ve ToF kaydediliyor…",
                "lat": "Kafes noktası ölçülüyor (5 s)…"}

    def __init__(self, ctx, roll_deg: float = ROLL_DEG):
        super().__init__(ctx)
        self.roll_deg = roll_deg
        self.lattice: list[tuple[float, float]] = []
        self.phase, self.noise, self.roll_raw = "", {}, []

    def begin(self):
        if self.skip_suggested:
            self.progress = TOF_SKIP
            return []
        if ads_missing(self.ctx):
            return refuse_without_ads(self)
        self.phase, self.lattice = "cfg", []
        self.noise, self.raw_all, self.roll_raw, self.roll_tof = {}, [], [], []
        self.zero_run = self.longest = 0
        self.drops0 = self.drops1 = None
        self.detector, self.window, self.t_phase = SettleDetector(), None, None
        self.moved = False
        self.progress = self.PROGRESS["cfg"]
        return [("CFG",)]

    def view(self):
        if self.state == "running" or not self._lattice_ready:
            return View(self.intro, (), (), self.progress)
        nxt = LATTICE_MM[len(self.lattice) % len(LATTICE_MM)]
        lines = ("Kafes doğrulaması (isteğe bağlı, tünel sökülür):",
                 "Bilyeyi gösterilen konuma koyup Bu konumu ölç'e basın (7 nokta: −230…+230 mm).",
                 f"Ölçülen nokta: {len(self.lattice)} / {len(LATTICE_MM)}")
        return View(lines, (Action("Bu konumu ölç", "lattice"),), (Field("x", "Bilye konumu (mm)", default=f"{nxt:g}"),))

    def act(self, name, **kw):
        if name != "lattice" or self.window is not None or not self._lattice_ready:
            return []
        x = kw.get("x")
        if x is None:
            return []
        self.lat_x, self.phase, self.window, self.running = float(x), "lat", Window(NOISE_WINDOW_MS), True
        self.progress = self.PROGRESS["lat"]
        return [("RAW", 1)]

    @property
    def _lattice_ready(self) -> bool:
        return self.result is not None and len(self.noise) == 2 and bool(self.roll_raw)

    # --- ileti akışı ---------------------------------------------------------------

    def on_msg(self, msg):
        if isinstance(msg, Status):
            self.drops0 = msg.drops if self.drops0 is None else self.drops0
            self.drops1 = msg.drops
        if isinstance(msg, RawSample) and self.phase != "lat":
            self._track_zero_run(msg.adc)
        handler = getattr(self, f"_on_{self.phase}", None)
        return handler(msg) if handler else []

    def _track_zero_run(self, adc: int) -> None:
        self.zero_run = self.zero_run + 1 if adc == 0 else 0
        self.longest = max(self.longest, self.zero_run)

    def _fail(self, text):
        return self.finish("fail", text)

    def _cal(self):
        c = self.ctx.cfg
        return (c.tel_k, c.tel_b), (c.tof_k, c.tof_b)

    def _on_cfg(self, msg):
        if not isinstance(msg, Config):
            return []
        if not msg.cal_ok or msg.tel_k == 0.0:
            return self._fail("Kalibrasyon yok. Önce Tampon kalibrasyonu adımında Kalibre et'e basın.")
        self._to_phase("settle_p", msg_t=self.ctx.now)
        return [("RAW", 1), ("SRV", TILT_DEG)]

    def _to_phase(self, phase, msg_t=None):
        self.phase, self.detector, self.t_phase = phase, SettleDetector(), msg_t
        self.window = Window(NOISE_WINDOW_MS) if phase.startswith("noise") else None
        self.progress = self.PROGRESS[phase]

    def _settle(self, msg, nxt):
        if not isinstance(msg, RawSample):
            return []
        if self.t_phase is None:
            self.t_phase = msg.t_ms
        elapsed = msg.t_ms - self.t_phase
        if elapsed > SETTLE_TIMEOUT_MS:
            side = "sağ" if self.phase.endswith("p") else "sol"
            return self._fail(f"Bilye {side} tamponda oturmadı. Bilyenin takılmadığını ve kirişin eğildiğini kontrol edin.")
        if self.detector.feed(msg.adc, valid=msg.adc > 0) is not None and elapsed >= SETTLE_MIN_MS:
            self._to_phase(nxt, msg.t_ms)
        return []

    def _on_settle_p(self, msg):
        return self._settle(msg, "noise_p")

    def _on_settle_m(self, msg):
        return self._settle(msg, "noise_m")

    def _on_noise_p(self, msg):
        if not self._noise(msg, "+"):
            return []
        self._to_phase("settle_m", msg.t_ms)
        return [("SRV", -TILT_DEG)]

    def _on_noise_m(self, msg):
        if not self._noise(msg, "−"):
            return []
        self.phase, self.t_phase, self.moved = "roll", msg.t_ms, False
        self.roll_start = self.window.raw[-1][1]
        self.window, self.progress = None, self.PROGRESS["roll"]
        self.detector = SettleDetector()
        return [("SRV", self.roll_deg)]

    def _noise(self, msg, side) -> bool:
        if isinstance(msg, RawSample):
            self.raw_all.append((msg.t_ms, msg.adc))
        if not self.window.feed(msg):
            return False
        (tel_k, _), (tof_k, _) = self._cal()
        adc = self.window.valid_adc
        pp_mm = peak_to_peak(median_filter(adc)) * abs(tel_k) if len(adc) >= FILTER_WIDTH else math.inf
        tof = [mm for _, mm in self.window.tof]
        tof_std = statistics.pstdev(tof) * (abs(tof_k) or 1.0) if len(tof) >= 5 else None
        self.noise[side] = {"pp_mm": pp_mm, "tof_std_mm": tof_std, "median_adc": statistics.median(adc) if adc else None}
        return True

    def _on_roll(self, msg):
        if isinstance(msg, RawSample):
            self.raw_all.append((msg.t_ms, msg.adc))
            self.roll_raw.append((msg.t_ms, msg.adc))
            self.moved = self.moved or (msg.adc > 0 and abs(msg.adc - self.roll_start) > MOVED_COUNTS)
            settled = self.detector.feed(msg.adc, valid=msg.adc > 0) is not None
            if self.moved and settled and msg.t_ms - self.t_phase >= SETTLE_MIN_MS:
                return self._build_result()
        elif isinstance(msg, Status) and msg.tof_ok and msg.tof_mm is not None:
            self.roll_tof.append((msg.t_ms, msg.tof_mm))
        if getattr(msg, "t_ms", 0) - self.t_phase > ROLL_TIMEOUT_MS:
            return self._fail("Bilye yuvarlanmadı. Bilyenin takılmadığını ve kirişin eğildiğini kontrol edin.")
        return []

    def _on_lat(self, msg):
        if not self.window.feed(msg):
            return []
        adc = self.window.valid_adc
        self.window = None
        if len(adc) < 10:
            self.result.message += " Kafes noktası ölçülemedi: tel okuması yok, bilyeyi konumuna koyup yeniden deneyin."
            self.phase, self.running = "done", False
            return [("RAW", 0)]
        tel_k, tel_b = self._cal()[0]
        self.lattice.append((self.lat_x, tel_k * statistics.mean(adc) + tel_b))
        self.phase = "done"
        return self._build_result() + [("RAW", 0)]

    # --- sonuç ---------------------------------------------------------------------

    def _build_result(self):
        tel, tof = self._cal()
        pp = [n["pp_mm"] for n in self.noise.values()]
        noise_ok = bool(pp) and max(pp) < NOISE_LIMIT_MM
        stds = [n["tof_std_mm"] for n in self.noise.values() if n["tof_std_mm"] is not None]
        tof_noise = max(stds) if stds else None
        drops = (self.drops1 or 0) - (self.drops0 or 0)
        contact_ok = self.longest <= MAX_ZERO_RUN
        cmp_ = tel_tof_rms(self.roll_raw, self.roll_tof, tel, tof) if tof[0] else None
        rms_state, rms_text = self._rms_state(cmp_, tof_noise)
        lat_rms = None
        if len(self.lattice) >= len(LATTICE_MM):
            lat_rms = math.sqrt(sum((p - x) ** 2 for x, p in self.lattice) / len(self.lattice))
            rms_state = "pass" if lat_rms < RMS_LIMIT_MM else "fail"
            rms_text = f"Kafes artığı rms {num(lat_rms, 2)} mm ({'< 2' if rms_state == 'pass' else '≥ 2'} mm ölçütü)."
        parts = [f"Gürültü: tepeden tepeye en çok {num(max(pp), 1)} mm ({'< 5' if noise_ok else '≥ 5'} mm ölçütü).",
                 rms_text,
                 f"Temas: en uzun adc=0 dizisi {self.longest} örnek, kopma sayısı {drops} "
                 f"({'≤ 2 örnek' if contact_ok else '> 2 örnek'} ölçütü)."]
        verdict = "fail" if not (noise_ok and contact_ok) or rms_state == "fail" else (
            "unsure" if rms_state in ("unsure", "na") else "pass")
        data = {"noise": self.noise, "pp_mm_worst": max(pp), "tof_noise_std_mm": tof_noise, "rms_mm": cmp_[0] if cmp_ else None,
                "tof_lag_ms": cmp_[1] if cmp_ else None, "rms_state": rms_state, "longest_zero_run": self.longest,
                "drops": drops, "lattice": self.lattice, "lattice_rms_mm": lat_rms, "roll_deg": self.roll_deg}
        self.phase = "done"
        return self.finish(verdict, "\n".join(parts), data, self.raw_all)

    def _rms_state(self, cmp_, tof_noise):
        if cmp_ is None:
            return "na", "Tel–ToF karşılaştırması yapılamadı: ToF kalibrasyonu ya da yeterli ToF örneği yok."
        rms, lag = cmp_
        if tof_noise is not None and tof_noise > TOF_NOISE_LIMIT_MM:
            return "unsure", (f"Belirsiz: ToF gürültüsü ölçütten büyük (ToF durağan std {num(tof_noise, 1)} mm > 2 mm); "
                              f"tel–ToF rms {num(rms, 2)} mm kayıtta.")
        ok = rms < RMS_LIMIT_MM
        return ("pass" if ok else "fail"), f"Tel–ToF rms {num(rms, 2)} mm ({'< 2' if ok else '≥ 2'} mm ölçütü, ToF gecikmesi {lag} ms)."

    def cleanup(self):
        self.window = None
        return [("SRV", 0.0), ("RAW", 0)]
