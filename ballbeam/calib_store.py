"""Kalibrasyon kaydı (tarihli JSON) ve tampon kalibrasyonu (Qt'siz).

Tampon kalibrasyonu: kiriş bir yana yatırılır, bilye tampona dayanır (merkez ±248,0 mm);
tel (ADS sayımı) ve ToF okunur, iki noktadan doğrusal eğri cihaza `CAL`+`SAVE` ile yazılır.
ADS1115 yokken (v2.1) `source="tof"`: yalnız ToF tarafı tamponu (x = −248, tek nokta, eğim nominal 1,0) ile
ToF kalibrasyonu, `SRC,1` ile kayıt. ToF tünelde kirişin yalnız ToF ucundaki ~70 mm'sini görür (karşı tampon
tünel zemini olarak ~114 mm okunur); bu yüzden tel kalibrasyonunda da ToF katsayıları yalnız − tampondan alınır.
Komut sözleşmesi: docs/protocol.md (v2, v2.1). Zaman, cihaz `t_ms` değerinden okunur
(PC saatine bağlı değil); örnek akışı dışarıdan `feed` ile verilir.
"""

import json
import math
import statistics
from collections import deque
from collections.abc import Callable
from dataclasses import asdict, dataclass, field, fields
from datetime import datetime
from pathlib import Path

from ballbeam.observer import TOF_VALID_MAX_MM
from ballbeam.protocol import Config, RawSample, Status

X_BUMPER_MM = 248.0          # bilye merkezi tamponda (14 mm bilye, BILYE_14MM.md)
SAMPLE_MS = 10               # ham örnek aralığı (100 Hz)
SETTLE_SPREAD_MM = 2.5       # oturma: pencerede tepeden tepeye en çok ~2,5 mm
COUNTS_PER_MM_NOMINAL = 28.03
CAL_MIN_SEPARATION_MM = 250.0   # iki tampon okuması en az bu kadar (nominal eğimle) ayrık olmalı
TOF_SLOPE_NOMINAL = 1.0      # ToF mm / konum mm (tek nokta: eğim nominal)
TOF_SETTLE_WINDOW = 12       # ToF kaynağı: K,stat ~10 Hz örnek, 12 örnek ≈ 1,2 s
TOF_SETTLE_SPREAD_MM = 15.0  # sensör gürültüsü σ≈3 mm: 12 örnekte tepeden tepeye ≈ 10 mm, yuvarlanan top > 15
VERIFY_TIMEOUT_MS = 5000
# Tel temas sallaması: tamponda bilye temassız kalırsa kiriş 3° geri alınıp yeniden yatırılır.
WIGGLE_AFTER_S = 3.0         # bu kadar süre geçerli tel örneği yoksa sallama başlar
WIGGLE_DEG = 3.0             # geri alma miktarı (tampon açısından)
WIGGLE_HOLD_S = 0.35         # her adımın bekleme süresi (4 adım: geri, yat, geri, yat)
WIGGLE_MAX = 3               # aşama başına en çok sallama
CFG_REL_TOL = 1e-4


# --- kayıt -------------------------------------------------------------

@dataclass(frozen=True)
class CalibRecord:
    date: str                 # ISO 8601, yerel saat
    trim_us: float
    direction: int
    tel_k: float
    tel_b: float
    tof_k: float
    tof_b: float
    points: dict = field(default_factory=dict)   # kaynak noktalar: medyan sayımlar, ToF medyanları
    notes: str = ""

    def __post_init__(self):
        try:
            datetime.fromisoformat(self.date)
        except (TypeError, ValueError) as e:
            raise ValueError(f"date ISO 8601 olmalı: {self.date!r}") from e
        if self.direction not in (1, -1):
            raise ValueError(f"direction 1 ya da -1 olmalı: {self.direction!r}")
        for name in ("trim_us", "tel_k", "tel_b", "tof_k", "tof_b"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError(f"{name} sonlu sayı olmalı: {value!r}")

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "CalibRecord":
        if not isinstance(data, dict):
            raise ValueError("kalibrasyon kaydı bir JSON nesnesi olmalı")
        required = [f.name for f in fields(cls) if f.name not in ("points", "notes")]
        missing = [k for k in required if k not in data]
        if missing:
            raise ValueError(f"kalibrasyon kaydında eksik alan: {', '.join(missing)}")
        return cls(**{k: data[k] for k in required},
                   points=dict(data.get("points", {})), notes=str(data.get("notes", "")))


def save_record(record: CalibRecord, directory: str | Path) -> Path:
    """`calib_YYYYMMDD_HHMMSS.json` ve `latest.json` yazar; tarihli dosya yolunu döndürür."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    stamp = datetime.fromisoformat(record.date).strftime("calib_%Y%m%d_%H%M%S")
    path = directory / f"{stamp}.json"
    n = 1
    while path.exists():  # aynı saniyede ikinci kayıt eskisini ezmesin
        path = directory / f"{stamp}_{n}.json"
        n += 1
    text = json.dumps(record.to_dict(), indent=2, ensure_ascii=False)
    path.write_text(text, encoding="utf-8")
    (directory / "latest.json").write_text(text, encoding="utf-8")
    return path


def load_record(path: str | Path) -> CalibRecord:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise ValueError(f"bozuk kalibrasyon dosyası {path}: {e}") from e
    return CalibRecord.from_dict(data)


def load_latest(directory: str | Path) -> CalibRecord | None:
    path = Path(directory) / "latest.json"
    return load_record(path) if path.exists() else None


def trim_record(cfg: Config, directory: str | Path, clock: Callable[[], datetime] = datetime.now) -> CalibRecord:
    """Cihazın `K,cfg` ayarlarından kayıt: kalibrasyon alanları cihazdan (yoksa son kayıttan, yoksa 0),
    `points` ve `notes` son kayıttan korunur."""
    base = load_latest(directory)
    if cfg.cal_ok:
        coeffs = (cfg.tel_k, cfg.tel_b, cfg.tof_k, cfg.tof_b)
    elif base is not None:
        coeffs = (base.tel_k, base.tel_b, base.tof_k, base.tof_b)
    else:
        coeffs = (0.0, 0.0, 0.0, 0.0)
    return CalibRecord(
        date=clock().isoformat(timespec="seconds"), trim_us=cfg.trim_us, direction=cfg.direction,
        tel_k=coeffs[0], tel_b=coeffs[1], tof_k=coeffs[2], tof_b=coeffs[3],
        points=dict(base.points) if base else {}, notes=base.notes if base else "")


# --- iki nokta uydurma -------------------------------------------------

def _two_point(c_minus: float, c_plus: float, x: float) -> tuple[float, float]:
    if c_plus == c_minus:
        raise ValueError("iki tampon okuması aynı: eğim hesaplanamaz")
    k = 2.0 * x / (c_plus - c_minus)
    return k, -x - k * c_minus


def bumper_fit(adc_minus: float, adc_plus: float, tof_minus: float | None,
               tof_plus: float | None = None, x_bumper: float = X_BUMPER_MM
               ) -> tuple[float, float, float, float]:
    """(tel_k, tel_b, tof_k, tof_b): konum_mm = k·okuma + b, tamponlar ∓x_bumper. ToF yalnız − tampondan
    (tek nokta) alınır: tof_k = 1 (nominal), tof_b = −x_bumper − tof_minus. `tof_plus` yok sayılır (ToF
    karşı tamponu görmez). ToF okuması yoksa ya da görüş penceresi dışındaysa (> TOF_VALID_MAX_MM)
    tof_k = tof_b = 0 ("ToF kalibrasyonu yok")."""
    tel_k, tel_b = _two_point(adc_minus, adc_plus, x_bumper)
    if tof_minus is None or tof_minus > TOF_VALID_MAX_MM:
        return tel_k, tel_b, 0.0, 0.0
    return tel_k, tel_b, TOF_SLOPE_NOMINAL, -x_bumper - tof_minus


# --- oturma tespiti ----------------------------------------------------

# Tel modu: dirençli temas yalnız AŞAĞI (düşük adc) bozuk örnek üretir; oturma ve çıktı üst dilimden.
TEL_SETTLE_MIN_VALID_FRAC = 0.70
TEL_SETTLE_BAND = (60, 90)   # persentil aralığı: yayılım = p90 - p60
TEL_SETTLE_OUT_PCT = 75      # çıktı: geçerli örneklerin %75 persentili
TEL_SETTLE_RECENT = 10       # yenilik şartı: en yeni bu kadar geçerli örnek (bkz. _settled_tel)


def _percentile(sorted_values: list[float], pct: float) -> float:
    """Doğrusal enterpolasyonlu persentil (numpy.percentile 'linear' ile aynı), deterministik."""
    pos = (len(sorted_values) - 1) * pct / 100.0
    lo = int(pos)
    hi = min(lo + 1, len(sorted_values) - 1)
    return sorted_values[lo] + (sorted_values[hi] - sorted_values[lo]) * (pos - lo)


class SettleDetector:
    """Oturma tespiti. `mode="strict"` (varsayılan, ToF yolu): son `window` örneğin hepsi geçerli ve
    tepeden tepeye `max_spread_counts` altındaysa medyanı döndürür (≈ 2,5 mm). `mode="tel"`: pencere
    dolu, en az %70 geçerli; yayılım ve çıktı yalnız geçerli örneklerin üst diliminden (bkz. TEL_*)."""

    def __init__(self, window: int = 50, max_spread_counts: float = SETTLE_SPREAD_MM * COUNTS_PER_MM_NOMINAL,
                 mode: str = "strict"):
        if mode not in ("strict", "tel"):
            raise ValueError(f"mode 'strict' ya da 'tel' olmalı: {mode!r}")
        self.window = window
        self.max_spread_counts = max_spread_counts
        self.mode = mode
        self._samples: deque[tuple[float, bool]] = deque(maxlen=window)

    def feed(self, adc: float, valid: bool = True) -> float | None:
        self._samples.append((adc, valid))
        if len(self._samples) < self.window:
            return None
        return self._settled_tel() if self.mode == "tel" else self._settled_strict()

    def _settled_strict(self) -> float | None:
        if not all(v for _, v in self._samples):
            return None
        values = [a for a, _ in self._samples]
        if max(values) - min(values) > self.max_spread_counts:
            return None
        return float(statistics.median(values))

    def _settled_tel(self) -> float | None:
        values = sorted(a for a, v in self._samples if v and a > 0)
        if len(values) < TEL_SETTLE_MIN_VALID_FRAC * self.window:
            return None
        lo, hi = TEL_SETTLE_BAND
        if _percentile(values, hi) - _percentile(values, lo) > self.max_spread_counts:
            return None
        out = _percentile(values, TEL_SETTLE_OUT_PCT)
        # Yenilik: dirençli temas yalnız aşağı çeker; oturmuş bilyede en yeni geçerli örneklerin en büyüğü
        # gerçek değerdedir. Bilye düşük adc'ye gidiyorsa hepsi eski üst dilimin altında kalır (yukarı
        # hareket zaten p60..p90 yayılımını büyütür). Yön ve tel eğimi işaretinden bağımsız.
        recent = [a for a, v in reversed(self._samples) if v and a > 0][:TEL_SETTLE_RECENT]
        if len(recent) < TEL_SETTLE_RECENT or out - max(recent) > self.max_spread_counts:
            return None
        return float(out)


# --- tampon kalibrasyonu durum makinesi --------------------------------

Command = tuple


class BumperCalibration:
    """Adımlar: RAW,1 + SRV,+α → otur → oku → SRV,−α → otur → oku → SRV,0, CAL, SAVE, RAW,0, CFG
    → CFG yanıtıyla doğrula. +α eğimi bilyeyi +x (servo) tamponuna götürür (SDIR NVS'ten
    cihazda uygulanır). `state`: idle | plus | minus | verify | done | failed."""

    def __init__(self, alpha: float = 20.0, timeout_s: float = 15.0, min_phase_s: float = 1.0,
                 x_bumper: float = X_BUMPER_MM, clock: Callable[[], datetime] = datetime.now,
                 settle_factory: Callable[[], SettleDetector] | None = None, source: str = "tel",
                 prev_tel_k: float | None = None):
        if source not in ("tel", "tof"):
            raise ValueError(f"source 'tel' ya da 'tof' olmalı: {source!r}")
        if settle_factory is None:
            settle_factory = (lambda: SettleDetector(mode="tel")) if source == "tel" else (
                lambda: SettleDetector(TOF_SETTLE_WINDOW, TOF_SETTLE_SPREAD_MM))
        self.source = source
        self.prev_tel_k = prev_tel_k
        self.alpha = alpha
        self.timeout_ms = timeout_s * 1000.0
        self.min_phase_ms = min_phase_s * 1000.0
        self.x_bumper = x_bumper
        self._clock = clock
        self._settle_factory = settle_factory
        self.state = "idle"
        self.error: str | None = None
        self.result: CalibRecord | None = None
        self._detector = settle_factory()
        self._last_t: int | None = None
        self._phase_t0: int | None = None
        self._tofs: list[tuple[int, int]] = []
        self._plus: tuple[float | None, float | None] | None = None
        self._expected: tuple[float, float, float, float] | None = None
        self._minus: tuple[float | None, float | None] | None = None
        self._verify_t0: int | None = None
        self._reset_wiggle()

    def _reset_wiggle(self) -> None:
        self._last_dry_ref: int | None = None      # son geçerli tel örneği ya da sallama bitişi (ms)
        self._wiggle_steps: list[tuple[int, float]] = []   # bekleyen (zaman_ms, açı)
        self._wiggle_end: int | None = None
        self._wiggle_count = 0

    @property
    def wiggling(self) -> bool:
        return self._wiggle_end is not None

    @property
    def progress(self) -> str:
        if self.wiggling:
            return "Bilye tele oturmadı, kiriş sallanıyor…"
        return {
            "idle": "Hazır", "plus": "+ tampona yatırılıyor, bilye oturması bekleniyor",
            "minus": "− tampona (ToF ucu) yatırılıyor, bilye oturması bekleniyor",
            "verify": "Cihaza yazıldı, doğrulanıyor", "done": "Kalibrasyon tamam",
            "failed": f"Başarısız: {self.error}",
        }[self.state]

    def start(self) -> list[Command]:
        if self.state != "idle":
            raise RuntimeError("kalibrasyon zaten başlatıldı")
        if self.source == "tof":          # yalnız ToF tarafı tamponu: tek nokta, öbür yana yatırma yok
            self.state = "minus"
            return [("SRV", -self.alpha)]
        self.state = "plus"
        return [("RAW", 1), ("SRV", self.alpha)]

    def cancel(self) -> list[Command]:
        return self._fail("Kalibrasyon iptal edildi.") if self.state not in ("done", "failed") else []

    def feed(self, msg) -> list[Command]:
        if self.state in ("idle", "done", "failed"):
            return []
        if isinstance(msg, Config):
            return self._on_config(msg)
        t = getattr(msg, "t_ms", None)
        if t is not None:
            if self._last_t is not None and t < self._last_t:
                return self._fail("Cihaz yeniden başladı (zaman geriye gitti); kalibrasyon yarıda kaldı.")
            self._last_t = t
            if self._phase_t0 is None:
                self._phase_t0 = t
        wiggle_cmds = self._advance_wiggle(t)
        if self.state == "verify":
            return self._check_verify_timeout(t)
        if isinstance(msg, Status):
            if msg.tof_ok and msg.tof_mm is not None:
                self._tofs.append((msg.t_ms, msg.tof_mm))
            if self.source == "tof":
                # bilye ToF'un görüş penceresinin dışındaysa (tünel zemini ~114 mm sabit okunur) "oturdu" sayılmaz
                settled = self._detector.feed(float(msg.tof_mm or 0),
                                              valid=msg.tof_ok and msg.tof_mm is not None
                                              and msg.tof_mm <= TOF_VALID_MAX_MM)
                if settled is not None and msg.t_ms - self._phase_t0 >= self.min_phase_ms:
                    return self._on_settled(settled, msg.t_ms)
        elif isinstance(msg, RawSample) and self.source == "tel" and not self.wiggling:
            if msg.adc > 0:
                self._last_dry_ref = msg.t_ms
            settled = self._detector.feed(msg.adc, valid=msg.adc > 0)
            if settled is not None and msg.t_ms - self._phase_t0 >= self.min_phase_ms:
                return wiggle_cmds + self._on_settled(settled, msg.t_ms)
            wiggle_cmds += self._maybe_start_wiggle(msg.t_ms)
        if t is not None and t - self._phase_t0 > self.timeout_ms + self._wiggle_extra_ms():
            side = "+" if self.state == "plus" else "−"
            tail = f" ({self._wiggle_count} kez sallandı)" if self._wiggle_count else ""
            return self._fail(f"{side} tamponda bilye {self.timeout_ms / 1000:.0f} s içinde oturmadı "
                              f"(bilye takılmış, kiriş eğilmiyor ya da tel teması yok).{tail}")
        return wiggle_cmds

    # --- iç adımlar ---

    def _tof_median(self, t_now: int) -> float | None:
        recent = [v for t, v in self._tofs if t >= t_now - self._detector.window * SAMPLE_MS]
        return float(statistics.median(recent)) if recent else None

    # --- tel temas sallaması (bloklamaz: adımlar mesaj zamanına göre üretilir) ---

    def _wiggle_extra_ms(self) -> float:
        """Her sallama 4 adım + yeniden 3 s kuru bekleme süresi kadar zaman aşımını uzatır;
        böylece WIGGLE_MAX sallama ve sonrasındaki oturma şansı bütçeye sığar."""
        return self._wiggle_count * (4 * WIGGLE_HOLD_S + WIGGLE_AFTER_S) * 1000.0

    def _maybe_start_wiggle(self, t: int) -> list[Command]:
        if self._wiggle_count >= WIGGLE_MAX or t - self._phase_t0 < self.min_phase_ms:
            return []
        ref = max(self._phase_t0, self._last_dry_ref or 0)
        if t - ref < WIGGLE_AFTER_S * 1000:
            return []
        sign = 1.0 if self.state == "plus" else -1.0
        back, hold = sign * (self.alpha - WIGGLE_DEG), WIGGLE_HOLD_S * 1000
        full = sign * self.alpha
        self._wiggle_count += 1
        self._wiggle_steps = [(t + int(hold * i), a) for i, a in ((1, full), (2, back), (3, full))]
        self._wiggle_end = t + int(hold * 4)
        self._detector = self._settle_factory()
        return [("SRV", back)]

    def _advance_wiggle(self, t: int | None) -> list[Command]:
        if not self.wiggling or t is None:
            return []
        cmds = []
        while self._wiggle_steps and t >= self._wiggle_steps[0][0]:
            cmds.append(("SRV", self._wiggle_steps.pop(0)[1]))
        if t >= self._wiggle_end:
            self._wiggle_end = None
            self._last_dry_ref = t                      # kuru sayaç yeniden başlar
            self._detector = self._settle_factory()
        return cmds

    def _begin_phase(self, t_now: int) -> None:
        self._reset_wiggle()
        self._detector = self._settle_factory()
        self._phase_t0 = t_now
        self._tofs = []

    def _on_settled(self, median: float, t_now: int) -> list[Command]:
        """`median`: tel kaynağında ADS sayımı, ToF kaynağında ToF mm (dedektör örnekleri)."""
        reading = (median, self._tof_median(t_now)) if self.source == "tel" else (None, median)
        if self.state == "plus":
            self._plus = reading
            self.state = "minus"
            self._begin_phase(t_now)
            return [("SRV", -self.alpha)]
        self._minus = reading
        return self._finish_fit(t_now)

    def _finish_tof_fit(self, t_now: int) -> list[Command]:
        _, tof_m = self._minus
        if tof_m > TOF_VALID_MAX_MM:
            return self._fail(f"ToF okuması {tof_m:.0f} mm: ToF tamponunda değil (görüş penceresi ≤ "
                              f"{TOF_VALID_MAX_MM:.0f} mm); bilye ToF ucundaki tampona varmamış ya da ToF bağlı değil.")
        _, _, tof_k, tof_b = bumper_fit(0.0, 1.0, tof_m, None, self.x_bumper)
        self._expected = (0.0, 0.0, tof_k, tof_b)
        self.state = "verify"
        self._verify_t0 = t_now
        return [("SRV", 0.0), ("CAL", 0.0, 0.0, tof_k, tof_b), ("SRC", 1), ("SAVE",), ("CFG",)]

    def _finish_fit(self, t_now: int) -> list[Command]:
        if self.source == "tof":
            return self._finish_tof_fit(t_now)
        (adc_p, tof_p), (adc_m, tof_m) = self._plus, self._minus
        if adc_p == adc_m:
            return self._fail("Tel okuması iki tamponda aynı: bilye hareket etmedi ya da tel bağlı değil.")
        tel_k, tel_b, tof_k, tof_b = bumper_fit(adc_m, adc_p, tof_m, tof_p, self.x_bumper)
        separation_mm = abs(adc_p - adc_m) / COUNTS_PER_MM_NOMINAL
        if separation_mm < CAL_MIN_SEPARATION_MM:
            return self._fail(f"İki tampon arasındaki tel farkı yalnız {separation_mm:.0f} mm (en az "
                              f"{CAL_MIN_SEPARATION_MM:.0f} mm gerekir): bilye bir tampona varmamış ya da takılmış.")
        if not 0.001 <= abs(tel_k) <= 1.0:
            return self._fail(f"Tel eğimi makul değil ({tel_k:.5f} mm/sayım).")
        if self.prev_tel_k and tel_k * self.prev_tel_k < 0:
            return self._fail("Eğim işareti önceki kalibrasyonun tersi: tel bağlantısı değişmediyse "
                              "bilye tampona varmamış.")
        self._expected = (tel_k, tel_b, tof_k, tof_b)
        self.state = "verify"
        self._verify_t0 = t_now
        return [("SRV", 0.0), ("CAL", tel_k, tel_b, tof_k, tof_b), ("SAVE",), ("RAW", 0), ("CFG",)]

    def _check_verify_timeout(self, t: int | None) -> list[Command]:
        if t is not None and t - self._verify_t0 > VERIFY_TIMEOUT_MS:
            return self._fail("Cihaz CFG yanıtı vermedi; ayarlar doğrulanamadı.")
        return []

    def _on_config(self, cfg: Config) -> list[Command]:
        if self.state != "verify":
            return []
        if self.source == "tof" and cfg.src != 1:
            return self._fail("Cihaz ana sensörü ToF'a geçirmedi (SRC reddedilmiş olabilir); doğrulanamadı.")
        got = (cfg.tel_k, cfg.tel_b, cfg.tof_k, cfg.tof_b)
        same = cfg.cal_ok and all(
            math.isclose(g, e, rel_tol=CFG_REL_TOL, abs_tol=1e-6) for g, e in zip(got, self._expected))
        if not same:
            return self._fail("Cihazdaki kalibrasyon gönderilenle uyuşmuyor; doğrulanamadı "
                              "(CAL reddedilmiş olabilir).")
        if not cfg.saved:
            return self._fail("Kalibrasyon cihaza kaydedilemedi (NVS); kapanınca kaybolur.")
        tel_k, tel_b, tof_k, tof_b = self._expected
        plus = self._plus or (None, None)      # ToF kaynağında + tampon yok
        self.result = CalibRecord(
            date=self._clock().isoformat(timespec="seconds"), trim_us=cfg.trim_us,
            direction=cfg.direction, tel_k=tel_k, tel_b=tel_b, tof_k=tof_k, tof_b=tof_b,
            points={"adc_plus": plus[0], "adc_minus": self._minus[0],
                    "tof_plus": plus[1], "tof_minus": self._minus[1],
                    "x_bumper_mm": self.x_bumper, "alpha_deg": self.alpha},
            notes=f"Tampon kalibrasyonu{' (yalnız ToF)' if self.source == 'tof' else ''}, "
                  f"±{self.x_bumper} mm, α = {self.alpha}°")
        self.state = "done"
        return []

    def _fail(self, reason: str) -> list[Command]:
        self.state, self.error = "failed", reason
        return [("SRV", 0.0), ("RAW", 0)] if self.source == "tel" else [("SRV", 0.0)]
