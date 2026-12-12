"""Kapalı çevrim simülasyonu. mm<->m ve derece<->rad dönüşümleri yalnızca burada ve params.py'de."""

import math
from dataclasses import dataclass
from typing import Callable

import numpy as np

from ballbeam.controller import U_FILTER_TAU_S, Pid
from ballbeam.observer import TOF_VALID_MAX_MM, contact_sequence
from ballbeam.params import BeamParams, ball_gain, plant_ss_discrete


@dataclass
class SimResult:
    t: np.ndarray    # s
    ref: np.ndarray  # mm
    y: np.ndarray    # mm
    u: np.ndarray    # servo derecesi


class PlantSim:
    """Ayrık (ZOH) plant: giriş servo açısı [derece], çıkış top konumu [mm].

    Durum [x, v, phi]. Top kiriş uçlarında durur: konum ±L/2'ye (ya da `x_limit_mm`'ye,
    örn. tampondaki bilye merkezi) sınırlanır, hız sıfırlanır.
    """

    def __init__(self, p: BeamParams, ts: float, x0_mm: float = 0.0,
                 x_limit_mm: float | None = None, stiction_deg: tuple[float, float] = (0.0, 0.0)):
        """`stiction_deg` = (kalkış, kayma): bilyenin durağan sürtünmesinin ve kayma sürtünmesinin servo
        derecesi eşdeğeri (phi bu değerin altındaysa durağan bilye kıpırdamaz; hareketteyken hız bu eşdeğer
        ivmeyle düşer). Varsayılan (0, 0): sürtünmesiz."""
        self._ad, self._bd, _ = plant_ss_discrete(p, ts)
        self._x_max = p.L / 2.0 if x_limit_mm is None else x_limit_mm / 1000.0
        self._accel_per_rad = ball_gain(p) * p.k_s
        self._static_rad = math.radians(stiction_deg[0])
        self._kinetic_rad = math.radians(stiction_deg[1])
        self._ts = ts
        self.reset(x0_mm)

    @property
    def x_mm(self) -> float:
        return float(self._s[0]) * 1000.0

    def reset(self, x0_mm: float = 0.0) -> None:
        if not math.isfinite(x0_mm):
            raise ValueError(f"x0_mm sonlu olmalı: {x0_mm}")
        self._s = np.array([self._clamp(x0_mm / 1000.0), 0.0, 0.0])

    def _clamp(self, x_m: float) -> float:
        return max(-self._x_max, min(self._x_max, x_m))

    def step(self, u_deg: float) -> float:
        if not math.isfinite(u_deg):
            raise ValueError(f"u_deg sonlu olmalı: {u_deg}")
        old = self._s
        s = self._ad @ old + self._bd[:, 0] * math.radians(u_deg)
        if self._static_rad > 0.0 or self._kinetic_rad > 0.0:
            s = self._apply_friction(old, s)
        x = self._clamp(s[0])
        if x != s[0]:
            s[0], s[1] = x, 0.0
        self._s = s
        return self.x_mm


    def _apply_friction(self, old: np.ndarray, new: np.ndarray) -> np.ndarray:
        """Coulomb sürtünmesi: durağanken |phi| kalkış eşdeğerini aşana dek bilye durur; hareketteyken
        hız `accel_per_rad * kinetic * ts` kadar sıfıra doğru azalır (işaret değiştirirse durur)."""
        if abs(old[1]) < 1e-9 and abs(old[2]) <= self._static_rad:
            new[0], new[1] = old[0], 0.0
            return new
        drag = self._accel_per_rad * self._kinetic_rad * self._ts
        v = new[1]
        if v != 0.0:
            new[1] = math.copysign(max(0.0, abs(v) - drag), v)
        return new


class TofSensor:
    """VL53L0X benzeri ölçüm modeli (ToF modu): `period_s` aralıklı örnek-tut (varsayılan 33 ms),
    `delay_samples` örnek gecikme (~1) ve örnek başına gauss gürültü (σ mm). Her kontrol tick'inde
    bir kez `read(x_mm)`; aynı örnek (gürültü dahil) bir sonraki örneğe dek tutulur."""

    def __init__(self, ts: float, period_s: float = 0.033, delay_samples: int = 1,
                 sigma_mm: float = 2.5, seed: int = 0):
        if ts <= 0.0 or period_s <= 0.0 or delay_samples < 0 or sigma_mm < 0.0:
            raise ValueError("ts, period_s > 0; delay_samples, sigma_mm >= 0 olmalı")
        self._ts, self._period, self._delay, self._sigma = ts, period_s, delay_samples, sigma_mm
        self._rng = np.random.default_rng(seed)
        self._tick = 0
        self._next_t = 0.0
        self._history: list[float] = []
        self._held = 0.0
        self.fresh = False   # son read() yeni bir ornek getirdi mi (tamsayi/esit degerler de yeni sayilir)

    def read(self, x_mm: float) -> float:
        t = self._tick * self._ts
        self._tick += 1
        self.fresh = t >= self._next_t - 1e-12
        if self.fresh:
            self._history.append(x_mm)
            self._next_t += self._period
            delayed = self._history[max(0, len(self._history) - 1 - self._delay)]
            self._held = delayed + float(self._rng.normal(0.0, self._sigma))
            del self._history[:-(self._delay + 1)]
        return self._held


def simulate_closed_loop(p: BeamParams, gains: tuple[float, float, float],
                         ref_fn: Callable[[float], float], t_end: float,
                         ts: float = 0.01, x0_mm: float = 0.0,
                         sensor: "TofSensor | None" = None, band_mm: float | None = None) -> SimResult:
    """`band_mm`: PID tolerans bandı (None: controller.DEFAULT_BAND_MM)."""
    n = round(t_end / ts) + 1
    pid = Pid(*gains, ts, band_mm=band_mm)
    plant = PlantSim(p, ts, x0_mm)
    a_f = ts / (U_FILTER_TAU_S + ts)   # firmware RUN çıkış süzgeci
    u_f = 0.0
    t = np.arange(n) * ts
    ref = np.empty(n)
    y = np.empty(n)
    u = np.empty(n)
    for k in range(n):
        ref[k] = ref_fn(t[k])
        if not math.isfinite(ref[k]):
            raise ValueError(f"ref_fn sonlu olmalı (t={t[k]}): {ref[k]}")
        y[k] = plant.x_mm
        u_f += a_f * (pid.step(ref[k], y[k] if sensor is None else sensor.read(y[k])) - u_f)
        u[k] = u_f
        if k < n - 1:
            plant.step(u[k])
    return SimResult(t, ref, y, u)

TOF_OFFSET_MM = 278.0     # ham ToF = x + 278 (ToF ucu x = -250 civari; tezgah: x = -165 -> 113 mm)
TOF_WALL_MM = 115.0       # bilye uzaktayken tunel zemini okumasi


@dataclass
class ObserverSimResult(SimResult):
    xhat: np.ndarray     # mm, gözlemleyici konumu
    used: np.ndarray     # tick başına ölçüm maskesi (1 ToF, 2 tel)


def simulate_observer_loop(p: BeamParams, gains: tuple[float, float, float], model,
                           ref_fn: Callable[[float], float], t_end: float, sensor: TofSensor,
                           ts: float = 0.01, x0_mm: float = 0.0, wire_contact: float = 0.0, wire_gap_ticks: float = 10.0,
                           wire_sigma_mm: float = 0.5, seed: int = 0,
                           stiction_deg: tuple[float, float] = (0.0, 0.0),
                           level_offset_deg: float = 0.0, rate_deg_s: float = 300.0,
                           tof_wall: bool = False,
                           contact_mask: np.ndarray | None = None,
                           disturbance_deg: Callable[[float], float] | None = None,
                           band_mm: float | None = None) -> ObserverSimResult:
    """ToF gözlemleyicili kapalı çevrim: sahte cihazla aynı sıra (düzelt -> u = Kp(ref-x̂) - Kd v̂ -> ilerlet),
    servo hız sınırlı. `wire_contact` > 0: aralıklı tel (σ `wire_sigma_mm`) da gözlemleyiciye girer.
    `tof_wall`: gerçek VL53L0X tüneli (ham = x + 278; bilye ~100 mm'den uzaktaysa tünel zemini ~115 mm sabit okunur;
    ham okuma > TOF_VALID_MAX_MM olan örnek gözlemleyiciye verilmez). `band_mm`: PID tolerans bandı
    (None: controller.DEFAULT_BAND_MM)."""
    from ballbeam.observer import TofObserver  # noqa: PLC0415

    n = round(t_end / ts) + 1
    pid = Pid(*gains, ts, band_mm=band_mm)
    plant = PlantSim(p, ts, x0_mm, stiction_deg=stiction_deg)
    obs = TofObserver(model)
    contact = contact_sequence(n, wire_contact, wire_gap_ticks, seed=seed) if contact_mask is None else contact_mask
    rng = np.random.default_rng([seed, 3])
    t = np.arange(n) * ts
    ref, y, u, xhat = (np.empty(n) for _ in range(4))
    used = np.zeros(n, dtype=int)
    servo = 0.0
    step = rate_deg_s * ts
    for k in range(n):
        ref[k] = ref_fn(t[k])
        y[k] = plant.x_mm
        if tof_wall:
            reading = sensor.read(min(y[k], TOF_WALL_MM - TOF_OFFSET_MM))
            tof_ok = sensor.fresh and reading + TOF_OFFSET_MM <= TOF_VALID_MAX_MM
        else:
            reading = sensor.read(y[k])
            tof_ok = sensor.fresh
        wire = y[k] + float(rng.normal(0.0, wire_sigma_mm)) if contact[k] else None
        used[k] = obs.correct(reading if tof_ok else None, wire)
        xhat[k] = obs.x
        u[k] = pid.step_state(ref[k], obs.x, obs.v) if obs.initialized else 0.0
        obs.advance(u[k], step)
        servo += max(-step, min(step, max(-30.0, min(30.0, u[k])) - servo))
        if k < n - 1:
            plant.step(servo + level_offset_deg + (0.0 if disturbance_deg is None else disturbance_deg(t[k])))
    return ObserverSimResult(t, ref, y, u, xhat, used)
