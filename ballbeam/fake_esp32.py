"""Sahte ESP32: gerçek kartla aynı seri protokol ve güvenlik davranışı, saf yazılım.

Plant bilerek model varsayılanından farklıdır (GUI'de model-plant farkı görünsün).
Durum makinesi kuralları: docs/protocol.md "Cihaz durum makinesi" (v2 dahil). Gerçek
yazılım (Task 12) bu davranışla eşleşmelidir.
"""

import math

import numpy as np

from ballbeam.controller import DEFAULT_GAINS, U_FILTER_TAU_S, FUSION_OBSERVER, TOF_OBSERVER, Pid, tof_zone_ref_limits
from ballbeam.link import Link
from ballbeam.observer import RATE_LIMIT_DEG_S, TOF_VALID_MAX_MM, TofObserver
from ballbeam.params import BeamParams
from ballbeam.protocol import MAX_LINE, _float
from ballbeam.signals import make_signal
from ballbeam.sim import PlantSim

TS = 0.01
ANG_LIMIT_DEG = 20.0
U_LIMIT_DEG = 30.0
SLEW_MIN_DEG_S, SLEW_MAX_DEG_S = 10.0, 300.0   # SLEW,<°/s> aralığı (firmware kSlewMin/MaxDegS ikizi)
ULIM_MIN_DEG, ULIM_MAX_DEG = 1.0, 30.0         # ULIM,<°> aralığı (firmware kUlimMin/MaxDeg ikizi)
TOL_MAX_MM = 100.0     # TOL,<mm> üst sınırı (firmware kTolMaxMm ikizi)
# Tampon bilye merkezini en çok 248,0 mm'ye (14 mm bilye) kadar bırakır, konum gürültüsü
# p-p 5 mm: tamponda en düşük okuma 245,5 > 240 (5,5 mm pay). Hedef sınırı ±230 tetikten 10 mm uzak.
END_MARGIN_MM = 10.0        # |pos| > L/2 - 10 (240): FAULT_END
END_CLEAR_MM = 20.0         # |pos| < L/2 - 20 (230): FAULT_END temizlenir (histerezis 10 mm = 2x gürültü p-p)
REF_MARGIN_MM = 20.0
BUMPER_INSET_MM = 2.0       # bilye merkezi tamponda L/2 - 2 = 248,0 mm'de durur
FAULT_HOLD_TICKS = 10       # arıza bu kadar ardışık tick yokken mod geri gelir

# --- v2: ADS1115 benzeri ham sayım, ToF, servo/NVS sabitleri (docs/protocol.md) ---
DRY_TICKS_MAX = 65535          # firmware dry_ticks_ uint16 doyurmasi
ADC_ZERO = 32768
ADC_MAX = 65535
COUNTS_PER_MM = 28.03       # sayım/mm (ADS1115 + 500 mm tel)
RAIL_HALF_MM = 250.0        # sayım modelinde x = -250 mm -> ADC_ZERO
TOF_OFFSET_MM = 278.0       # tof_mm = x + 278
TOF_NOISE_MM = 3.0
TOF_FAR_MM = 540            # bilye yokken karşı tampon
TOF_PERIOD_TICKS = 3        # ~30 Hz
STAT_PERIOD_TICKS = 10      # K,stat 10 Hz
SETUP_RATE_DEG_S = 60.0
SRV_LIMIT_DEG = 30.0
TRIM_LIMIT_US = 100.0
US_PER_DEG = 2000.0 / 180.0
BRIDGE_TEL_TICKS = 15       # temas kopması: son konum + hız tahmini (150 ms; tezgâh: kopma koşuları 1-15 tick)
WIRE_RANGE_MARGIN_MM = 15.0  # tel konumu |x| > L/2 + bu kadar ise tick TEMAS YOK (dirençli temas A0'ı aşağı çeker)
BRIDGE_TOF_TICKS = 30       # SRC,1 (yalniz ToF) olcumsuz koprusu
BRIDGE_FUSION_TICKS = 100   # SRC,2 (fuzyon): tezgah 2026-12-02 yuvarlanirken kuru temas kosulari 42-66 tick surdu
# (v2.2) Temas uyandırma (SRC,2, RUN istenmişken, FAULT_END hariç): tel WAKE_AFTER_TICKS ardışık tick temassızsa ve bilye
# neredeyse duruyorsa (gözlemleyici kurulmamış ya da |v̂| < WAKE_MAX_SPEED_MM_S) u'ya
# ±WAKE_AMP_DEG kare dalga eklenir (WAKE_HALF_TICKS'te yön değişir). Tezgâh 2026-12-02: 11 g bilye durunca µA ölçüm
# akımında temas kurulmuyor (kuru temas); ±1° titreşim teması geri getirdi.
# Uçtan kurtarma (RUN istenmişken FAULT_END): servo düz durmak yerine kirişi merkeze doğru END_RECOVER_DEG (ULIM'i aşmaz)
# eğer; bilye tampondan ayrılınca normal kontrol döner. Tezgâh 2026-12-02: bilye uçta durunca sistem sonsuza dek bekliyordu.
END_RECOVER_DEG = 15.0
# Yumuşak Coulomb sürtünme telafisi (SRC,2 RUN, arıza yok; çıkış süzgeci SONRASI, uyandırma ÖNCESİ): servoya giden açı
# u_lin + FRICTION_COMP_DEG*tanh(u_lin/FRICTION_WIDTH_DEG), ULIM'e kırpılır. Gözlemleyici yalnız u_lin (+ uyandırma) görür.
# Tezgâh 2026-12-03: MG996R ölü bandı + ~6° ray sürtünmesi ±1° çıkışı yenemiyor, bilye merkezde "uykuya yatıyor".
FRICTION_COMP_DEG = 6.0
FRICTION_WIDTH_DEG = 2.0
WAKE_AFTER_TICKS = 20
WAKE_MAX_SPEED_MM_S = 30.0   # hızlı bilyede titreşim yok (yuvarlanırken zaten temas kopmaları kısa)
WAKE_HALF_TICKS = 10
WAKE_AMP_DEG = 1.0       # ToF kalibreliyse ToF konumuyla (300 ms)
MISMATCH_MM = 30.0
VEL_ALPHA = 0.3             # temas kopması köprüsü için hız süzgeci
TOF_FRESH_TICKS = 15        # (v2.1) ToF okuması bu kadar tick'ten eskiyse geçersiz (150 ms)
TOF_WALL_MM = 114.0         # (v2.1) bilye ToF görüş alanı dışındayken tünel zemini okuması
TOF_DELAY_TICKS = 2         # ToF ölçüm gecikmesi (tezgâh tahmini); gözlemleyici 3 varsayar
TOF_SRC, FUSION_SRC = 1, 2


def default_cal() -> tuple[float, float, float, float]:
    """Sahte cihazın ham sayım modeline uyan (tel_k, tel_b, tof_k, tof_b)."""
    tel_k = 1.0 / COUNTS_PER_MM
    return (tel_k, -ADC_ZERO * tel_k - RAIL_HALF_MM, 1.0, -TOF_OFFSET_MM)


class FakeESP32:
    def __init__(self, link: Link,
                 true_params: BeamParams = BeamParams(m=0.0113, r=0.007, k_s=0.14, tau=0.06),
                 noise_mm: float = 0.4, rate_limit_deg_s: float = RATE_LIMIT_DEG_S,
                 x0_mm: float = 0.0, seed: int = 0, nvs: dict | None = None,
                 level_offset_deg: float = 0.0, ads_present: bool = True,
                 tof_present: bool = True, tof_noise_mm: float | None = None,
                 tof_wall_mm: float | None = TOF_WALL_MM, tof_delay_ticks: int = TOF_DELAY_TICKS,
                 friction_comp: bool = True):
        """`nvs`: paylaşılabilir sahte kalıcı bellek. None: bu modele uyan kalibrasyon hazır;
        `{}`: kalibrasyonsuz açılış. `level_offset_deg`: kirişin seviye hatası (servo derecesi)."""
        self._link = link
        self._friction_comp = friction_comp
        self._half_mm = true_params.L / 2.0 * 1000.0
        self._plant = PlantSim(true_params, TS, x0_mm, x_limit_mm=self._half_mm - BUMPER_INSET_MM)
        self._ref_limit = self._half_mm - REF_MARGIN_MM
        self._noise_mm = noise_mm
        self._default_step_deg = rate_limit_deg_s * TS
        self._max_step_deg = self._default_step_deg
        self._setup_step_deg = SETUP_RATE_DEG_S * TS
        self._level_offset_deg = level_offset_deg
        self._ads_present = ads_present
        self._tof_present = tof_present
        self._tof_wall_mm = tof_wall_mm    # None: eski doğrusal ToF (duvar yok; yalnız eski testler)
        self._tof_delay_ticks = int(tof_delay_ticks)
        self._x_hist: list[float] = []     # ToF gecikmesi için plant konum geçmişi
        self._tof_noise_mm = tof_noise_mm  # None: modül sabiti TOF_NOISE_MM (testler değiştirebilir)
        self._rng = np.random.default_rng(seed)
        self._tof_rng = np.random.default_rng([seed, 1])  # ana gürültü akışını bozmasın
        self.store_fails = False   # test yardımcısı: SAVE -> E,store
        self._nvs = {"trim_us": 0.0, "direction": 1, "cal": default_cal()} if nvs is None else nvs

        self._servo_deg = 0.0          # servonun gerçek (hız sınırlı) fiziksel açısı
        self._ball = True
        self._last_pos = self._plant.x_mm
        self._contact_drop = 0
        self._tof_mm: int | None = None
        self._tof_drop = 0             # test yardımcısı: bu kadar tick ToF güncellemesi yok
        self._reset_runtime()

        self._commands = {
            "REF": self._cmd_ref, "SIG": self._cmd_sig, "GAIN": self._cmd_gain,
            "RUN": self._cmd_run, "STOP": self._cmd_stop, "ANG": self._cmd_ang,
            "RAW": self._cmd_raw, "PING": lambda args: None if not args else "bad_args",
            "SRV": self._cmd_srv, "TRIM": self._cmd_trim, "SDIR": self._cmd_sdir,
            "CAL": self._cmd_cal, "SAVE": self._cmd_save, "CFG": self._cmd_cfg,
            "SRC": self._cmd_src, "LOG": self._cmd_log, "TOL": self._cmd_tol,
            "SLEW": self._cmd_slew, "ULIM": self._cmd_ulim,
        }

    def _reset_runtime(self) -> None:
        """Açılış durumu: ayarlar NVS'ten, kontrolcü ve sayaçlar sıfır (fiziksel durum hariç)."""
        self._trim_us = float(self._nvs.get("trim_us", 0.0))
        self._dir = int(self._nvs.get("direction", 1))
        self._cal = self._nvs.get("cal")
        self._src = int(self._nvs.get("src", 0))    # (v2.1) 0 tel, 1 ToF, (v2.2) 2 füzyon
        self._log = False                           # (v2.2) F satırları
        self._dry_ticks = 0                         # (v2.2) ardışık temassız tick (temas uyandırma)
        self._u_f = 0.0                             # RUN çıkış süzgeci durumu (son çıkış)
        self._used = 0
        self._fault_pos = self._last_pos
        self._tof_pos_held = self._last_pos
        self._wire_valid, self._wire_adc = False, 0
        self._obs_sample_tick = False
        self._f_pos = self._f_vel = 0.0
        self._obs = TofObserver(self._observer_model())
        self._tof_last_tick: int | None = None      # son ToF güncellemesinin tick'i
        self._tof_invalid_run = 0
        self._pid = Pid(*DEFAULT_GAINS, TS, u_limit_deg=U_LIMIT_DEG)
        self._max_step_deg = self._default_step_deg   # SLEW/ULIM açılışta varsayılana döner (NVS yok)
        self._tick_count = 0
        self._mode = "IDLE"            # istenen mod: IDLE | RUN | OPEN | SETUP
        self._raw = False
        self._ref = 0.0
        self._signal = None
        self._signal_start = 0
        self._ang = 0.0
        self._srv = 0.0
        self._fault: str | None = None
        self._end_latched = False
        self._fault_free_ticks = 0
        self._drops = 0
        self._invalid_run = 0
        self._prev_valid = self._ads_present and self._ball
        self._vel_mm_s = 0.0
        self._est_pos = self._last_pos
        self._mismatch = False

    # --- dış API ---------------------------------------------------------

    @property
    def nvs(self) -> dict:
        return self._nvs

    @property
    def servo_deg(self) -> float:
        """Servonun gerçek fiziksel açısı (test yardımcısı; protokolde raporlanmaz)."""
        return self._servo_deg

    def remove_ball(self) -> None:
        self._ball = False

    def place_ball(self, x_mm: float) -> None:
        self._plant.reset(x_mm)
        self._ball = True

    def drop_tof(self, ticks: int) -> None:
        """Test yardımcısı: `ticks` tick boyunca ToF güncellemesi yok (okuma bayatlar, sonra geçersiz)."""
        self._tof_drop = max(0, int(ticks))

    def drop_contact(self, ticks: int) -> None:
        """Test yardımcısı: bilye yerinde ama tel teması `ticks` tick kopuk."""
        self._contact_drop = max(0, int(ticks))

    def wire_spike(self, x_mm: float, ticks: int = 1) -> None:
        """Test yardımcısı: `ticks` tick boyunca tel `x_mm` okur (dirençli temas sıçraması; bilye yerinde)."""
        self._spike = (float(x_mm), max(0, int(ticks)))

    def reboot(self) -> None:
        """Test yardımcısı: güç döngüsü. Tick sayacı 0, durum IDLE, ayarlar NVS'ten."""
        self._reset_runtime()

    def run_for(self, seconds: float) -> None:
        for _ in range(round(seconds / TS)):
            self.tick()

    def tick(self) -> None:
        for line in self._link.read_lines():
            self._link.write(self._execute(line) + "\n")

        t_ms = (10 * self._tick_count) % 2**32
        ref = self._reference()

        noise = float(self._rng.normal(0.0, self._noise_mm))
        self._x_hist.append(self._plant.x_mm)
        del self._x_hist[:-(self._tof_delay_ticks + 1)]
        self._update_tof()
        tel_valid = self._ads_present and self._ball and self._contact_drop == 0
        if self._contact_drop > 0:
            self._contact_drop -= 1
        adc = self._adc(self._plant.x_mm + noise) if tel_valid else 0
        spike_x, spike_n = getattr(self, "_spike", (0.0, 0))
        if spike_n > 0:
            adc, self._spike = (self._adc(spike_x) if tel_valid else adc), (spike_x, spike_n - 1)
        if tel_valid and self._tel_cal_ok() and abs(self._counts_to_mm(adc)) > self._half_mm + WIRE_RANGE_MARGIN_MM:
            tel_valid, adc = False, 0  # tel aralık kapısı: kiriş dışı okuma = temas yok (dirençli temas A0'ı aşağı çeker)
        if self._prev_valid and not tel_valid:
            self._drops += 1
        self._prev_valid = tel_valid
        self._dry_ticks = 0 if tel_valid else min(self._dry_ticks + 1, DRY_TICKS_MAX)
        pos, measured = self._measure(adc, tel_valid)
        self._obs_sample_tick = self._tof_present and self._tof_last_tick == self._tick_count
        self._f_pos, self._f_vel = self._obs.x, self._obs.v
        self._mismatch = self._src == 0 and self._tel_tof_mismatch(adc, tel_valid)

        self._update_faults(self._fault_pos if self._src else pos, measured)
        if self._active_fault:
            state, u = self._fault, 0.0
            if self._fault == "FAULT_END" and self._mode == "RUN":   # uçtan kurtarma: merkeze doğru hafif eğim
                p = self._fault_pos if self._src else pos
                u = -math.copysign(min(END_RECOVER_DEG, self._pid.u_limit), p)
        elif self._mode == "RUN":
            state, u = "RUN", self._control(ref, pos)
            u = self._u_f + TS / (U_FILTER_TAU_S + TS) * (u - self._u_f)   # çıkış süzgeci (arıza/IDLE'dan 0'dan başlar)
        elif self._mode == "OPEN":
            state, u = "OPEN", self._ang
        elif self._mode == "SETUP":
            state, u = "SETUP", self._srv
        else:
            state, u = "IDLE", 0.0
        self._u_f = u
        if self._friction_comp and self._src == FUSION_SRC and state == "RUN":   # arıza yolunda state RUN değildir
            u = max(-self._pid.u_limit, min(self._pid.u_limit, u + FRICTION_COMP_DEG * math.tanh(u / FRICTION_WIDTH_DEG)))
        wake = self._wake_dither()
        u += wake

        # telemetri komut edilen açıyı bildirir; servo fiziksel hedefe hız sınırıyla yaklaşır
        target = max(-U_LIMIT_DEG, min(U_LIMIT_DEG, self._dir * u + self._trim_us / US_PER_DEG))
        step = self._setup_step_deg if self._mode == "SETUP" else self._max_step_deg
        self._servo_deg += max(-step, min(step, target - self._servo_deg))
        self._plant.step(self._servo_deg + self._level_offset_deg)
        if self._src:
            self._obs.advance(self._u_f + wake, step)

        if self._raw:
            self._link.write(f"R,{t_ms},{adc}\n")
        else:
            self._link.write(f"T,{t_ms},{ref!r},{pos!r},{u!r},{state}\n")
        if self._log and self._src and self._obs_sample_tick and self._obs.initialized:
            tof = self._tof_mm if self._tof_mm is not None else -1
            self._link.write(f"F,{t_ms},{adc},{tof},{self._f_pos!r},{self._f_vel!r},{u!r},{self._used}\n")
        if self._tick_count % STAT_PERIOD_TICKS == 0:
            self._link.write(self._status_line(t_ms))
        self._tick_count += 1

    # --- iç mantık -------------------------------------------------------

    @property
    def _active_fault(self) -> bool:
        return self._fault is not None and self._mode in ("RUN", "OPEN")

    def _observer_model(self):
        return FUSION_OBSERVER if self._src == FUSION_SRC else TOF_OBSERVER

    def _reference(self) -> float:
        ref = self._ref if self._signal is None else float(
            self._signal((self._tick_count - self._signal_start) * TS))
        if self._src == TOF_SRC and self._tof_cal_ok():   # ToF bölgesi: hedef kalibrasyondan türeyen bölgeden çıkmasın
            lo, hi = tof_zone_ref_limits(self._cal[2], self._cal[3], self._ref_limit)
            return max(lo, min(hi, ref))
        return ref

    def _wake_dither(self) -> float:
        """(v2.2) Temas uyandırma kare dalgası (bkz. WAKE_*); koşul yoksa 0."""
        if (self._src != FUSION_SRC or self._mode != "RUN" or self._dry_ticks < WAKE_AFTER_TICKS
                or (self._active_fault and self._fault == "FAULT_END")):
            return 0.0
        if self._obs.initialized and abs(self._obs.v) >= WAKE_MAX_SPEED_MM_S:
            return 0.0
        return WAKE_AMP_DEG if ((self._dry_ticks - WAKE_AFTER_TICKS) // WAKE_HALF_TICKS) % 2 == 0 else -WAKE_AMP_DEG

    def _control(self, ref: float, pos: float) -> float:
        if self._src:   # gözlemleyicili mod: kurulmadan bayat konumla sürme, kirişi düz tut (tezgâh 2026-12-02)
            return self._pid.step_state(ref, self._obs.x, self._obs.v) if self._obs.initialized else 0.0
        return self._pid.step(ref, pos)

    @staticmethod
    def _adc(x_mm: float) -> int:
        adc = round(ADC_ZERO + COUNTS_PER_MM * (x_mm + RAIL_HALF_MM))
        return max(0, min(ADC_MAX, adc))

    def _tel_cal_ok(self) -> bool:
        return self._cal is not None and (self._cal[0], self._cal[1]) != (0.0, 0.0)

    def _tof_cal_ok(self) -> bool:
        return self._cal is not None and (self._cal[2], self._cal[3]) != (0.0, 0.0)

    def _cal_ok(self) -> bool:
        """(v2.1) Etkin kaynağın kalibrasyonu var mı: RUN kapısı, K,stat ve K,cfg `cal_ok`."""
        if self._src == FUSION_SRC:   # tel ya da ToF yeter (tezgâh: ToF bilyeyi görmüyor, tel + gözlemleyici)
            return self._tof_cal_ok() or self._tel_cal_ok()
        return self._tof_cal_ok() if self._src == TOF_SRC else self._tel_cal_ok()

    def _counts_to_mm(self, adc: int) -> float:
        if not self._tel_cal_ok():
            return 0.0
        return self._cal[0] * adc + self._cal[1]

    def _update_tof(self) -> None:
        dropped = self._tof_drop > 0
        if dropped:
            self._tof_drop -= 1
        if not self._tof_present or dropped or self._tick_count % TOF_PERIOD_TICKS != 0:
            return
        if self._ball:
            x_seen = self._x_hist[0] if self._x_hist else self._plant.x_mm   # gecikmeli konum
            base = x_seen + TOF_OFFSET_MM
            if self._tof_wall_mm is not None:
                base = min(base, self._tof_wall_mm)
        else:
            base = TOF_FAR_MM
        noise = float(self._tof_rng.normal(0.0, TOF_NOISE_MM if self._tof_noise_mm is None else self._tof_noise_mm))
        self._tof_mm = max(0, round(base + noise))
        self._tof_last_tick = self._tick_count

    def _tof_fresh(self) -> bool:
        """ToF okuması var ve en çok 150 ms eski."""
        return (self._tof_present and self._tof_mm is not None and self._tof_last_tick is not None
                and self._tick_count - self._tof_last_tick <= TOF_FRESH_TICKS)

    def _tof_in_window(self) -> bool:
        """(v2.1) ToF okuması taze, kalibreli ve görüş penceresinde (ham <= TOF_VALID_MAX_MM): ölçüm olabilir."""
        return self._tof_fresh() and self._tof_cal_ok() and self._tof_mm <= TOF_VALID_MAX_MM

    def _tof_position(self) -> float | None:
        """Taze ToF'tan konum (mm); ToF yok/bayat ya da kalibrasyonsuz ise None."""
        if not self._tof_cal_ok() or not self._tof_fresh():
            return None
        return self._cal[2] * self._tof_mm + self._cal[3]

    def _tel_tof_mismatch(self, adc: int, tel_valid: bool) -> bool:
        tof_pos = self._tof_position()
        if not tel_valid or tof_pos is None or not self._tel_cal_ok():
            return False
        return abs(self._counts_to_mm(adc) - tof_pos) > MISMATCH_MM

    def _measure(self, adc: int, tel_valid: bool) -> tuple[float, bool]:
        """(konum, ölçüm var mı). Temas kopmasında kalibreliyse köprü: <= 5 tick tahmin,
        sonra ToF ile <= 30 tick. (v2.1) ToF modunda konum ToF'tan gelir."""
        self._wire_valid, self._wire_adc = tel_valid, adc
        if self._src in (TOF_SRC, FUSION_SRC):
            return self._measure_tof()
        if tel_valid:
            pos = self._counts_to_mm(adc)
            if self._invalid_run == 0:
                self._vel_mm_s += VEL_ALPHA * ((pos - self._last_pos) / TS - self._vel_mm_s)
            self._invalid_run = 0
            self._last_pos = self._est_pos = pos
            return pos, True
        self._invalid_run += 1
        if self._mode in ("RUN", "OPEN") and self._tel_cal_ok():
            if self._invalid_run <= BRIDGE_TEL_TICKS:
                self._est_pos += self._vel_mm_s * TS
                return self._est_pos, True
            tof_pos = self._tof_position()
            if (self._invalid_run <= BRIDGE_TOF_TICKS and tof_pos is not None
                    and abs(tof_pos) <= self._half_mm):
                self._est_pos = tof_pos
                return tof_pos, True
        return self._last_pos, False  # topsuz: son geçerli ölçüm

    def _measure_tof(self) -> tuple[float, bool]:
        """(v2.1/v2.2) Gözlemleyicili mod (SRC,1 ToF bölgesi; SRC,2 füzyon). Geçerli ToF (pencere içi, taze) ve
        (SRC,2) kalibreli tel temasında düzeltme; ölçüm yokken model tahmini. Ölçümsüz tick n: n <= 30 (SRC,2: 100) sürer,
        n = 31 (SRC,2: 101) FAULT_NOBALL (gözlemleyici sıfırlanır). `_fault_pos`: arıza denetimi için ham konum."""
        tof_ok = self._tof_in_window()
        y_tof = None
        if tof_ok:
            self._tof_pos_held = self._cal[2] * self._tof_mm + self._cal[3]
            if self._tof_last_tick == self._tick_count:
                y_tof = self._tof_pos_held
        wire_ok = self._src == FUSION_SRC and self._wire_valid and self._tel_cal_ok()
        bridge = BRIDGE_FUSION_TICKS if self._src == FUSION_SRC else BRIDGE_TOF_TICKS
        y_wire = self._counts_to_mm(self._wire_adc) if wire_ok else None
        if tof_ok or wire_ok:
            self._tof_invalid_run = 0
        else:
            self._tof_invalid_run += 1
            if self._tof_invalid_run == bridge + 1:
                self._obs.reset()
        self._used = self._obs.correct(y_tof, y_wire, self._tel_cal_ok() and self._cal[0] < 0.0) if self._tof_invalid_run <= bridge else 0
        pos = self._obs.x if self._obs.initialized else self._last_pos
        self._last_pos = self._est_pos = pos
        if y_wire is not None:   # tel varken uç denetimi x̂ ile: dirençli tek örnek (ör. -250) FAULT_END açmasın
            self._fault_pos = pos
        elif tof_ok:
            self._fault_pos = self._tof_pos_held
        else:
            self._fault_pos = pos
        return pos, self._tof_invalid_run <= bridge

    def _status_line(self, t_ms: int) -> str:
        tof = self._tof_mm if self._tof_fresh() else -1
        flags = ",".join(str(int(b)) for b in
                         (self._ads_present, self._tof_present, self._cal_ok()))
        return f"K,stat,{t_ms},{flags},{tof},{self._drops % 2**32},{int(self._mismatch)}\n"

    def _saved(self) -> bool:
        stored = (float(self._nvs.get("trim_us", 0.0)), int(self._nvs.get("direction", 1)),
                  self._nvs.get("cal"), int(self._nvs.get("src", 0)))
        return (self._trim_us, self._dir, self._cal, self._src) == stored

    def _update_faults(self, pos: float, measured: bool) -> None:
        if self._mode not in ("RUN", "OPEN"):
            return
        if measured:  # histerezis yalnızca geçerli okumayla güncellenir
            # ToF bölgesi (SRC=1): ToF ucundaki tampon fiziksel durdurucu, o yanda uç arızası yok
            tof_zone = self._src == TOF_SRC and self._tof_cal_ok()
            a = pos if tof_zone else abs(pos)
            if a > self._half_mm - END_MARGIN_MM:
                self._end_latched = True
            elif a < self._half_mm - END_CLEAR_MM:
                self._end_latched = False
        if not measured:
            self._fault, self._fault_free_ticks = "FAULT_NOBALL", 0
        elif self._end_latched:
            self._fault, self._fault_free_ticks = "FAULT_END", 0
        elif self._fault is not None:
            self._fault_free_ticks += 1
            if self._fault_free_ticks >= FAULT_HOLD_TICKS:
                self._fault = None
                self._pid.reset()

    def _clear_faults(self) -> None:
        self._fault, self._end_latched, self._fault_free_ticks = None, False, 0

    # --- komutlar: hata nedeni (str) ya da başarıda None döndürür ---------

    def _execute(self, line: str) -> str:
        line = line.removesuffix("\r")
        if len(line) > MAX_LINE or not line.isascii():
            return "E,unknown"
        name, *args = line.split(",")
        handler = self._commands.get(name)
        if handler is None:
            return "E,unknown"
        reason = handler(args)
        return f"E,{reason}" if reason else f"A,{name}"

    @staticmethod
    def _numbers(args: list[str], n: int) -> list[float] | None:
        if len(args) != n:
            return None
        vals = [_float(a) for a in args]
        return None if any(v is None for v in vals) else vals

    def _cmd_ref(self, args):
        v = self._numbers(args, 1)
        if v is None:
            return "bad_args"
        self._signal = None
        self._ref = max(-self._ref_limit, min(self._ref_limit, v[0]))

    def _cmd_sig(self, args):
        v = self._numbers(args[1:], 3) if args else None
        if v is None:
            return "bad_args"
        try:
            sig = make_signal(args[0], v[0], v[1], v[2], self._ref_limit)
        except ValueError:
            return "bad_args"
        self._signal, self._signal_start = sig, self._tick_count

    def _cmd_gain(self, args):
        v = self._numbers(args, 3)
        if v is None:
            return "bad_args"
        try:
            self._pid.set_gains(*v)
        except ValueError:
            return "bad_args"

    def _cmd_run(self, args):
        if args:
            return "bad_args"
        if not self._cal_ok():
            return "no_cal"
        if self._mode != "RUN":
            self._pid.reset()
        self._mode = "RUN"

    def _cmd_stop(self, args):
        if args:
            return "bad_args"
        self._mode, self._signal = "IDLE", None
        self._pid.reset()
        self._clear_faults()

    def _cmd_ang(self, args):
        v = self._numbers(args, 1)
        if v is None:
            return "bad_args"
        if abs(v[0]) > ANG_LIMIT_DEG:
            return "range"
        self._mode, self._ang = "OPEN", v[0]

    def _cmd_raw(self, args):
        v = self._numbers(args, 1)
        if v is None:
            return "bad_args"
        if v[0] not in (0.0, 1.0):
            return "range"
        self._raw = v[0] == 1.0

    # --- v2 komutları ----------------------------------------------------

    def _settings_writable(self) -> bool:
        return self._mode in ("IDLE", "SETUP")

    def _cmd_srv(self, args):
        v = self._numbers(args, 1)
        if v is None:
            return "bad_args"
        if abs(v[0]) > SRV_LIMIT_DEG:
            return "range"
        self._mode, self._srv = "SETUP", v[0]
        self._pid.reset()
        self._clear_faults()

    def _cmd_trim(self, args):
        v = self._numbers(args, 1)
        if v is None:
            return "bad_args"
        if abs(v[0]) > TRIM_LIMIT_US:
            return "range"
        if not self._settings_writable():
            return "busy"
        self._trim_us = v[0]

    def _cmd_sdir(self, args):
        v = self._numbers(args, 1)
        if v is None:
            return "bad_args"
        if v[0] not in (1.0, -1.0):
            return "range"
        if not self._settings_writable():
            return "busy"
        self._dir = int(v[0])

    def _cmd_cal(self, args):
        v = self._numbers(args, 4)
        if v is None:
            return "bad_args"
        tel_k, tel_b, tof_k, tof_b = v
        tel_off = tel_k == 0.0 and tel_b == 0.0     # (v2.1) tel kalibrasyonu yok
        tof_off = tof_k == 0.0 and tof_b == 0.0
        if (tel_off and tof_off) or not (tel_off or 0.001 <= abs(tel_k) <= 1.0) \
                or not (tof_off or 0.5 <= abs(tof_k) <= 2.0):
            return "range"
        if not self._settings_writable():
            return "busy"
        self._cal = tuple(v)

    def _cmd_src(self, args):
        v = self._numbers(args, 1)
        if v is None:
            return "bad_args"
        if v[0] not in (0.0, 1.0, 2.0):
            return "range"
        if not self._settings_writable():
            return "busy"
        self._src = int(v[0])
        self._invalid_run = self._tof_invalid_run = 0
        self._est_pos, self._vel_mm_s = self._last_pos, 0.0
        self._obs = TofObserver(self._observer_model())

    def _cmd_save(self, args):
        if args:
            return "bad_args"
        if not self._settings_writable():
            return "busy"
        if self.store_fails:
            return "store"
        self._nvs["trim_us"], self._nvs["direction"] = self._trim_us, self._dir
        self._nvs["src"] = self._src
        if self._cal is None:
            self._nvs.pop("cal", None)
        else:
            self._nvs["cal"] = self._cal

    def _cmd_cfg(self, args):
        if args:
            return "bad_args"
        cal = self._cal if self._cal is not None else (0.0, 0.0, 0.0, 0.0)
        coeffs = ",".join(repr(float(c)) for c in cal)
        self._link.write(f"K,cfg,{self._trim_us!r},{self._dir},{int(self._cal_ok())},"
                         f"{coeffs},{int(self._saved())},{self._src}\n")

    def _cmd_log(self, args):
        v = self._numbers(args, 1)
        if v is None:
            return "bad_args"
        if v[0] not in (0.0, 1.0):
            return "range"
        self._log = v[0] == 1.0

    def _cmd_slew(self, args):
        v = self._numbers(args, 1)
        if v is None:
            return "bad_args"
        if not SLEW_MIN_DEG_S <= v[0] <= SLEW_MAX_DEG_S:
            return "range"
        self._max_step_deg = v[0] * TS

    def _cmd_ulim(self, args):
        v = self._numbers(args, 1)
        if v is None:
            return "bad_args"
        if not ULIM_MIN_DEG <= v[0] <= ULIM_MAX_DEG:
            return "range"
        self._pid.set_u_limit(v[0])

    def _cmd_tol(self, args):
        v = self._numbers(args, 1)
        if v is None:
            return "bad_args"
        if not 0.0 <= v[0] <= TOL_MAX_MM:
            return "range"
        self._pid.set_band(v[0])
