"""Ayrık PID: hata mm, çıkış servo derecesi (kazançlar derece/mm, vb.).

Türev ölçüm üzerinden ve birinci derece süzgeçlidir (d_tau, varsayılan 0,05 s: daha küçük
d_tau sensör gürültüsünü servo komutuna büyütür, bkz. docs/arge/model.md bölüm 5). Integratör koşulludur:
çıkış doymuşken ve hata doymayı derinleştiriyorsa biriktirme durur.
"""

import math

from ballbeam.observer import TOF_VALID_MAX_MM
from ballbeam.observer_gains import FUSION_OBSERVER, TOF_OBSERVER  # noqa: F401

DEFAULT_GAINS = (0.5, 0.0, 0.3)
# RUN çıkış süzgeci (firmware kUFilterTauS ikizi): u birinci derece alçak geçiren süzgeçten geçer. Tezgâh 2026-12-02:
# sert yön değişiminde bilye sekiyordu. 0,05 s: k_s x2'ye kadar kararlı (aşım %3); 0,08 s x2'de %17, x2,5'te oturmaz.
U_FILTER_TAU_S = 0.05
# Gözlemleyicili modlar (SRC,1 ToF; SRC,2 füzyon; protokol v2.1/v2.2): u = Kp(ref - x̂) - Kd·v̂ (+ küçük Ki).
# Kp/Kd derece/mm ve derece/(mm/s); GAIN ile PC'den gider, firmware varsayılanı (DEFAULT_GAINS) değişmez.
# Gözlemleyici kazançları (L) tools/design_tof_observer.py ile üretilir (ballbeam/observer_gains.py).
# Gerekçe, seçim tabloları ve ölçütler: docs/arge/model.md "ToF modu / füzyon".
# Gözlemleyicili modda integratör yalnız |hata| <= INTEGRAL_BAND_MM iken birikir (büyük basamakta kuyruk yapmasın,
# yalnız durağan sürtünme kalıntısını silsin).
INTEGRAL_BAND_MM = 10.0
# Tolerans bandı (ölü bölge), mm: |hata| <= band iken orantı katkısı 0 ve integratör donar (sıfırlanmaz); dışında
# e_eff = e - işaret(e)*band (bant kenarında süreklilik). Türev/hız terimi bant içinde de çalışır (fren). 0 = bant yok.
# Kullanıcı kararı 2026-12-02: hedefin ±15 mm içi başarı; sert servo hareketi bilyeyi sektirip tel temasını koparıyordu.
# INTEGRAL_BAND_MM penceresi e_eff üzerinden uygulanır (|e_eff| <= 10, yani |e| <= band+10); yoksa band >= 10 iken
# gözlemleyicili modda integratör hiç birikmezdi.
DEFAULT_BAND_MM = 15.0
TOF_BUMPER_MM = 248.0       # ToF ucundaki tamponda bilye merkezi (kalibrasyon noktasi, ToF tarafi = - uc)
TOF_ZONE_MARGIN_MM = 10.0   # hedef, ToF bolgesi uclarindan bu kadar iceride


def tof_zone_ref_limits(tof_k: float, tof_b: float, ref_limit_mm: float) -> tuple[float, float]:
    """SRC,1 hedef araligi (kalibre mm): bolge = [tampon (ToF ucu), tof_k*TOF_VALID_MAX_MM + tof_b] (gecerlilik
    esiginin konum karsiligi), her iki uctan TOF_ZONE_MARGIN_MM ic, ayrica +-ref_limit_mm ile kesisir. Bolge o kadar
    darsa ki (hi < lo) aralik lo noktasina cokertilir. ToF - uctaysa (tof_k > 0) tampon -248, aksi halde +248."""
    a = -TOF_BUMPER_MM if tof_k > 0 else TOF_BUMPER_MM
    b = tof_k * TOF_VALID_MAX_MM + tof_b
    lo = max(min(a, b) + TOF_ZONE_MARGIN_MM, -ref_limit_mm)
    hi = min(max(a, b) - TOF_ZONE_MARGIN_MM, ref_limit_mm)
    return lo, max(lo, hi)
TOF_GAINS = (0.2, 0.02, 0.18)
FUSION_GAINS = (0.15, 0.0, 0.14)


def _check_band(band_mm: float) -> None:
    if not math.isfinite(band_mm) or band_mm < 0.0:
        raise ValueError(f"band_mm sonlu ve >= 0 olmalı: {band_mm}")


def _check_gains(kp: float, ki: float, kd: float) -> None:
    for g in (kp, ki, kd):
        if not math.isfinite(g) or g < 0.0:
            raise ValueError(f"kazanç sonlu ve >= 0 olmalı: {g}")


class Pid:
    def __init__(self, kp: float, ki: float, kd: float, ts: float,
                 u_limit_deg: float = 30.0, d_tau: float = 0.05,
                 band_mm: float | None = None):
        """band_mm None: DEFAULT_BAND_MM (çağrı anında okunur; testler varsayılanı 0'a çeker, bkz. conftest)."""
        if band_mm is None:
            band_mm = DEFAULT_BAND_MM
        _check_gains(kp, ki, kd)
        _check_band(band_mm)
        if not math.isfinite(ts) or ts <= 0.0:
            raise ValueError(f"ts > 0 olmalı: {ts}")
        if not math.isfinite(u_limit_deg) or u_limit_deg <= 0.0:
            raise ValueError(f"u_limit_deg > 0 olmalı: {u_limit_deg}")
        if not math.isfinite(d_tau) or d_tau < 0.0:
            raise ValueError(f"d_tau >= 0 olmalı: {d_tau}")
        self.kp, self.ki, self.kd = kp, ki, kd
        self.ts = ts
        self.u_limit = u_limit_deg
        self._alpha = ts / (d_tau + ts)
        self.band_mm = band_mm
        self.reset()

    def set_band(self, band_mm: float) -> None:
        _check_band(band_mm)
        self.band_mm = band_mm

    def set_u_limit(self, u_limit_deg: float) -> None:
        if not math.isfinite(u_limit_deg) or u_limit_deg <= 0.0:
            raise ValueError(f"u_limit_deg > 0 olmalı: {u_limit_deg}")
        self.u_limit = u_limit_deg

    def set_gains(self, kp: float, ki: float, kd: float) -> None:
        _check_gains(kp, ki, kd)
        self.kp, self.ki, self.kd = kp, ki, kd
        if ki == 0.0:
            # eski birikim sabit ofset olarak kalmasın, ki tekrar > 0 olunca geri sıçramasın
            self._integ = 0.0

    def reset(self) -> None:
        self._integ = 0.0
        self._y_f = 0.0
        self._first = True

    def step(self, ref_mm: float, y_mm: float) -> float:
        e = ref_mm - y_mm

        if self._first:
            self._y_f = y_mm
            d_meas = 0.0
            self._first = False
        else:
            y_prev = self._y_f
            self._y_f += self._alpha * (y_mm - self._y_f)
            d_meas = (self._y_f - y_prev) / self.ts

        return self._output(e, -self.kd * d_meas)

    def step_state(self, ref_mm: float, x_mm: float, v_mm_s: float) -> float:
        """Gözlemleyicili mod (ToF): konum ve hız tahmini hazır; türev süzgeci kullanılmaz.
        u = kp*e_eff - kd*v (+ koşullu integratör)."""
        e = ref_mm - x_mm
        return self._output(e, -self.kd * v_mm_s, INTEGRAL_BAND_MM)

    def _output(self, e: float, d_term: float, int_window_mm: float = math.inf) -> float:
        mag = abs(e) - self.band_mm
        e_eff = math.copysign(mag, e) if mag > 0.0 else 0.0
        p_d = self.kp * e_eff + d_term
        u_pre = p_d + self._integ
        pushing = (u_pre > self.u_limit and e_eff > 0.0) or (u_pre < -self.u_limit and e_eff < 0.0)
        if not pushing and abs(e_eff) <= int_window_mm:
            self._integ += self.ki * e_eff * self.ts   # bant içinde e_eff = 0: integratör donar

        return max(-self.u_limit, min(self.u_limit, p_d + self._integ))
