"""ToF modu durum gözlemleyicisi (protokol v2.1, docs/arge/model.md "ToF modu").

Durumlar [x (mm), v (mm/s), phi (derece)]: phi = servo gerçek açısının plantta gördüğü birinci derece
gecikmeli hali; girişi servo hız sınırlı komuttur (hız sınırı gözlemleyicinin içinde `advance` ile
yürütülür, firmware ve sahte cihazla aynı). ToF ölçümü ~`delay_ticks` tick gecikmelidir: gözlemleyici
son `delay_ticks` konumu da durum olarak taşır (genişletilmiş durum) ve örnek geldiği tick'te
`y - x(k - delay)` yeniliğini sabit L ile dağıtır (periyodik kararlı durum Kalman, çevrimdışı hesaplanır,
matris tersi cihazda yok). Tüm sabitler `TOF_OBSERVER`'dadır; firmware aynı değerleri float olarak taşır.
"""

import math
from dataclasses import dataclass

import numpy as np
from scipy import signal
from scipy.linalg import expm

from ballbeam.params import BeamParams, ball_gain

TS = 0.01
TOF_VALID_MAX_MM = 100.0   # ham ToF okumasi bundan buyukse bilye ToF'un gorus alaninda degil (tunel zemini ~112-118 mm)
MM_PER_M = 1000.0
RATE_LIMIT_DEG_S = 120.0     # servo hız sınırı (docs/protocol.md; tezgâh 2026-12-02: 300 sert, bilye sekiyor)
U_LIMIT_DEG = 30.0
WIRE_GATE_MM = 50.0          # tel yenilik kapisi, YUKARI yon: iw = y_wire - x_hat <= +50 (yari temas / yuksek temas direnci sicramalari)
# ASAGI yon: iw >= -8. Direncli temas A0'i yalniz asagi ceker; -8 mm altindaki cokmus bozuk ornekler v_hat'i bozuyordu.
# Kapi ADC yonunde uygulanir: tel_k >= 0 ise iw = y_wire - x_hat, tel_k < 0 ise (wire_inv) iw = x_hat - y_wire; "asagi" = dusuk ADC.
WIRE_GATE_DOWN_MM = 8.0
WIRE_REACQUIRE_TICKS = 10   # tel bu kadar tick ust uste kapiya takilirsa (gercek kayma) yeniden kurulur
# Tele kurulma (ilk / yeniden) tek ornekle degil uzlasiyla: son WIRE_HIST tel orneginden (en cok WIRE_CONSENSUS_WINDOW
# correct() cagrisi icindekiler) EN BUYUK WIRE_CONSENSUS_N tanesinin yayilimi <= WIRE_CONSENSUS_MM ise medyanlarina.
# Fizik (tezgah 2026-12-02): direncli temas A0'i yalniz GND'ye ceker, hatali ornek gercegin ALTINDA kalir; en buyukler gercegi
# tasir. Bu yuzden tahminin USTUNDE tutarli uclu = kesin kanit, hemen yeniden kurulur; altindaki icin WIRE_REACQUIRE red beklenir.
WIRE_HIST = 15
WIRE_CONSENSUS_N = 2
WIRE_CONSENSUS_MM = 25.0
WIRE_CONSENSUS_WINDOW = 50   # 500 ms (10 ms tick)
INNOVATION_GATE_MM = 80.0    # |y - x(k-D)| bunu aşarsa gözlemleyici ölçüme yeniden kurulur (bilye yerleşti/alındı)


@dataclass(frozen=True)
class ObserverModel:
    """Cihaza giden sabitler. `ad` satır sıralı 3x3, `bd` 3 (giriş: servo derecesi), `gain` (3 + delay_ticks)."""
    ad: tuple[float, ...]
    bd: tuple[float, ...]
    delay_ticks: int
    gain: tuple[float, ...]              # yalniz ToF ornegi geldiyse (3 + delay_ticks)
    gain_wire: tuple[float, ...] = ()    # (fuzyon) yalniz tel olcumu geldiyse; bos: tel kullanilmaz
    gain_both: tuple[float, ...] = ()    # (fuzyon) ikisi birden: once ToF sutunu (n), sonra tel sutunu (n)
    gate_mm: float = INNOVATION_GATE_MM          # ToF: yenilik bunu asarsa olcume yeniden kurulur
    wire_gate_mm: float = WIRE_GATE_MM           # tel: yenilik bunu asarsa (yari temas sicramasi) reddedilir
    wire_gate_down_mm: float = WIRE_GATE_DOWN_MM  # tel: yenilik -bu degerin altindaysa (direncli temas cokmesi) reddedilir
    wire_reacquire: int = WIRE_REACQUIRE_TICKS   # bu kadar ardisik red sonrasi tele yeniden kurulur


def plant_discrete_mm_deg(p: BeamParams, ts: float = TS) -> tuple[np.ndarray, np.ndarray]:
    """[x mm, v mm/s, phi derece], giriş servo derecesi: ZOH (Ad, Bd)."""
    a = ball_gain(p) * p.k_s * math.pi / 180.0 * MM_PER_M
    ac = np.array([[0.0, 1.0, 0.0], [0.0, 0.0, a], [0.0, 0.0, -1.0 / p.tau]])
    bc = np.array([[0.0], [0.0], [1.0 / p.tau]])
    ad, bd, _, _, _ = signal.cont2discrete((ac, bc, np.eye(3), np.zeros((3, 1))), ts, method="zoh")
    return ad, bd[:, 0]


def _augmented(ad: np.ndarray, delay: int) -> np.ndarray:
    n = 3 + delay
    f = np.zeros((n, n))
    f[:3, :3] = ad
    if delay:
        f[3, 0] = 1.0
        for j in range(4, n):
            f[j, j - 1] = 1.0
    return f


def _model_matrices(p: BeamParams, ts: float):
    ad, bd = plant_discrete_mm_deg(p, ts)
    a = ball_gain(p) * p.k_s * math.pi / 180.0 * MM_PER_M
    ac = np.array([[0.0, 1.0, 0.0], [0.0, 0.0, a], [0.0, 0.0, -1.0 / p.tau]])
    return ad, bd, ac


def _process_noise(ac: np.ndarray, accel_noise: float, phi_noise: float, ts: float) -> np.ndarray:
    """Van Loan: sürekli beyaz gürültü (v ve phi'ye) -> ayrık Q (3x3)."""
    w = np.diag([0.0, accel_noise**2, phi_noise**2])
    m = np.zeros((6, 6))
    m[:3, :3], m[:3, 3:], m[3:, 3:] = -ac, w, ac.T
    e = expm(m * ts)
    return e[3:, 3:].T @ e[:3, 3:]


def design_gain(p: BeamParams, period_ticks: int, delay_ticks: int, sigma_mm: float,
                accel_noise: float, phi_noise: float = 0.0, ts: float = TS) -> np.ndarray:
    """Yalniz ToF: periyodik kararli durum Kalman kazanci (ornek geldigi tick'te, `3 + delay_ticks` boyutlu).

    `accel_noise` (mm/s²·√s): ivme/bozucu (surtunme, seviye hatasi) surec gurultusu yogunlugu;
    `phi_noise` (derece·√s): servo acisi belirsizligi. Olcum σ'si `sigma_mm`."""
    ad, _, ac = _model_matrices(p, ts)
    n = 3 + delay_ticks
    f = _augmented(ad, delay_ticks)
    q = np.zeros((n, n))
    q[:3, :3] = _process_noise(ac, accel_noise, phi_noise, ts)
    h = np.zeros(n)
    h[-1] = 1.0 if delay_ticks else 0.0
    if not delay_ticks:
        h[0] = 1.0
    pcov = np.eye(n) * 100.0
    gain = np.zeros(n)
    for k in range(4000 * period_ticks):
        pcov = f @ pcov @ f.T + q
        if k % period_ticks == period_ticks - 1:
            s = h @ pcov @ h + sigma_mm**2
            gain = pcov @ h / s
            pcov = pcov - np.outer(gain, h @ pcov)
    return gain


def contact_sequence(n: int, fraction: float, mean_gap: float = 10.0, seed: int = 0) -> np.ndarray:
    """Aralıklı tel teması: kalıcı oranı `fraction` (0..1), ortalama kopma süresi `mean_gap` tick olan
    iki durumlu Markov dizisi (kopmalar burst'tür; 10 tick = 100 ms)."""
    if fraction >= 1.0:
        return np.ones(n, dtype=bool)
    if fraction <= 0.0:
        return np.zeros(n, dtype=bool)
    rng = np.random.default_rng([seed, 7])
    p_on = 1.0 / mean_gap
    p_off = p_on * (1.0 - fraction) / fraction
    out = np.empty(n, dtype=bool)
    state = rng.random() < fraction
    for k in range(n):
        out[k] = state
        state = (rng.random() >= p_off) if state else (rng.random() < p_on)
    return out


def design_fusion_gains(p: BeamParams, period_ticks: int, delay_ticks: int, sigma_tof_mm: float,
                        sigma_wire_mm: float, accel_noise: float, contact: float = 0.7, mean_gap: float = 10.0,
                        phi_noise: float = 0.0, ts: float = TS, ticks: int = 60000, seed: int = 0):
    """Fuzyon: ToF (her `period_ticks` tick, `delay_ticks` gecikmeli) + araliklu tel (her tick, `contact`
    olasiligiyla). Kovaryans, rastgele temas dizisi uzerinde yuruyup her tick turunun (yalniz ToF / yalniz tel /
    ikisi) Kalman kazanci o turdeki tum tick'lerin ortalamasi alinarak sabitlenir.
    Doner: (gain_tof (n), gain_wire (n), gain_both (2n: ToF sutunu, tel sutunu))."""
    ad, _, ac = _model_matrices(p, ts)
    n = 3 + delay_ticks
    f = _augmented(ad, delay_ticks)
    q = np.zeros((n, n))
    q[:3, :3] = _process_noise(ac, accel_noise, phi_noise, ts)
    ht = np.zeros(n)
    ht[-1] = 1.0 if delay_ticks else 0.0
    if not delay_ticks:
        ht[0] = 1.0
    hw = np.zeros(n)
    hw[0] = 1.0
    wire_seq = contact_sequence(ticks, contact, mean_gap, seed=seed)
    acc = {"t": [], "w": [], "b": []}
    pcov = np.eye(n) * 100.0
    for k in range(ticks):
        pcov = f @ pcov @ f.T + q
        has_t = k % period_ticks == period_ticks - 1
        has_w = bool(wire_seq[k])
        if not (has_t or has_w):
            continue
        rows = [r for r, on in ((ht, has_t), (hw, has_w)) if on]
        h = np.array(rows)
        r = np.diag([sigma_tof_mm**2 if on_t else sigma_wire_mm**2
                     for on_t in ([True] if has_t else []) + ([False] if has_w else [])])
        gain = pcov @ h.T @ np.linalg.inv(h @ pcov @ h.T + r)
        pcov = pcov - gain @ h @ pcov
        if k > ticks // 4:
            kind = "b" if has_t and has_w else ("t" if has_t else "w")
            acc[kind].append(gain)
    mean = {key: np.mean(v, axis=0) for key, v in acc.items()}
    return mean["t"][:, 0], mean["w"][:, 0], np.concatenate([mean["b"][:, 0], mean["b"][:, 1]])


TOF_USED = 1
WIRE_USED = 2


class TofObserver:
    """Çalışma zamanı gözlemleyici (firmware `Observer.h`'in ikizi). Her tick sırası:
    `correct(...)` (yalnız yeni ölçüm varsa) -> x/v okunur -> kontrol -> `advance(u)`."""

    def __init__(self, model: ObserverModel):
        self._m = model
        self._ad = model.ad
        self._bd = model.bd
        self._d = model.delay_ticks
        self.reset()

    def reset(self) -> None:
        self._z = [0.0] * (3 + self._d)
        self._servo = 0.0
        self._wire_rej = 0
        self._calls = 0
        self._wire_hist: list[tuple[int, float]] = []   # (correct sayaci, tel ornegi)
        self.initialized = False

    def _wire_consensus(self, wire_inv: bool = False) -> float | None:
        """Penceredeki son tel orneklerinin ADC yonunde en yuksek WIRE_CONSENSUS_N tanesi (wire_inv: en kucuk mm'ler)
        tutarliysa medyanlari, degilse None."""
        ys = sorted((y for c, y in self._wire_hist if self._calls - c < WIRE_CONSENSUS_WINDOW), reverse=not wire_inv)
        top = ys[:WIRE_CONSENSUS_N]
        if len(top) < WIRE_CONSENSUS_N or abs(top[0] - top[-1]) > WIRE_CONSENSUS_MM:
            return None
        return top[len(top) // 2]

    @property
    def x(self) -> float:
        return self._z[0]

    @property
    def v(self) -> float:
        return self._z[1]

    @property
    def phi(self) -> float:
        return self._z[2]

    def _init_at(self, y: float) -> None:
        self._z = [y, 0.0, self._servo] + [y] * self._d
        self.initialized = True

    def correct(self, y_tof: float | None = None, y_wire: float | None = None, wire_inv: bool = False) -> int:
        """Yeni ölçümleri işler; kullanılanların maskesini döndürür (1 ToF, 2 tel). `wire_inv` (tel_k < 0): tel kapısı
        ve uzlaşısı ADC yönünde (iw = x̂ - y_wire) uygulanır.
        ToF yeniliği kapıyı aşarsa (bilye yerleşti/alındı) ya da henüz başlamadıysa gözlemleyici ölçüme kurulur."""
        m = self._m
        self._calls += 1
        if y_wire is not None and m.gain_wire:
            self._wire_hist = (self._wire_hist + [(self._calls, y_wire)])[-WIRE_HIST:]
        if y_tof is not None and (not self.initialized or abs(y_tof - self._z[-1]) > m.gate_mm):
            self._init_at(y_tof)
            return TOF_USED
        if not self.initialized:
            if y_wire is None or not m.gain_wire:
                return 0
            yc = self._wire_consensus(wire_inv)
            if yc is None:
                return 0
            self._init_at(yc)
            return WIRE_USED
        use_t = y_tof is not None
        use_w = False
        if y_wire is not None and m.gain_wire:
            iw = self._z[0] - y_wire if wire_inv else y_wire - self._z[0]   # ADC yonunde yenilik
            if -m.wire_gate_down_mm <= iw <= m.wire_gate_mm:
                use_w, self._wire_rej = True, 0
            else:
                self._wire_rej += 1
                yc = self._wire_consensus(wire_inv)
                above = yc is not None and ((yc < self._z[0] - m.wire_gate_mm) if wire_inv
                                            else (yc > self._z[0] + m.wire_gate_mm))   # ADC yonunde ustte tutarli: kesin kanit
                if yc is not None and (above or self._wire_rej >= m.wire_reacquire):   # tele yeniden kur
                    self._wire_rej = 0
                    self._z = [yc, 0.0, self._servo] + [yc] * self._d
                    return WIRE_USED
        else:
            self._wire_rej = 0
        z = self._z
        if use_t and use_w:
            it, iw = y_tof - z[-1], y_wire - z[0]   # kazanc mm yeniligine uygulanir (isaretli), kapi ADC yonunde
            n = 3 + self._d
            self._z = [zi + m.gain_both[i] * it + m.gain_both[n + i] * iw for i, zi in enumerate(z)]
        elif use_t:
            it = y_tof - z[-1]
            self._z = [zi + li * it for zi, li in zip(z, m.gain)]
        elif use_w:
            iw = y_wire - z[0]
            self._z = [zi + li * iw for zi, li in zip(z, m.gain_wire)]
        return (TOF_USED if use_t else 0) | (WIRE_USED if use_w else 0)

    def advance(self, u_deg: float, max_step_deg: float = RATE_LIMIT_DEG_S * TS) -> None:
        """Komut `u_deg` (±30° kırpılır) servoya hız sınırıyla uygulanır; durum bir tick ilerler."""
        if not self.initialized:
            return
        target = max(-U_LIMIT_DEG, min(U_LIMIT_DEG, u_deg))
        self._servo += max(-max_step_deg, min(max_step_deg, target - self._servo))
        z, ad, bd = self._z, self._ad, self._bd
        new = [ad[3 * i] * z[0] + ad[3 * i + 1] * z[1] + ad[3 * i + 2] * z[2] + bd[i] * self._servo
               for i in range(3)]
        if self._d:
            new.append(z[0])
            new.extend(z[3:3 + self._d - 1])
        self._z = new
