"""Servo kurulum mantığı (Qt'siz): mutlak açı hedefi, jog, trim, tarama.

Her eylem, arayüzün `DeviceClient.send(komut, *args)` ile yollayacağı `(komut, arg)`
listesi döndürür. Komutlar: docs/protocol.md (v2) `SRV`, `TRIM`, `SDIR`.
"""

import math

SRV_LIMIT_DEG = 30.0
TRIM_LIMIT_US = 100.0
US_PER_DEG = 2000.0 / 180.0   # 0° = 1500 µs; 1° = 2000/180 µs
LEVER_WARN_DEG = 20.0         # bu açının üstünde kol/servo mekanik zorlanır

Action = tuple[str, float | int]


def us_to_deg(us: float) -> float:
    return us / US_PER_DEG


def deg_to_us(deg: float) -> float:
    return deg * US_PER_DEG


def lever_warning(angle_deg: float) -> bool:
    """|açı| > 20°: kol bağlantısı zorlanabilir, arayüz uyarı göstermeli."""
    return abs(angle_deg) > LEVER_WARN_DEG


def sweep_angle(t_s: float, amp: float = 10.0, period_s: float = 2.0) -> float:
    """Servo tarama testi: genlik `amp` derece sinüs, `period_s` periyot."""
    if not math.isfinite(amp) or abs(amp) > SRV_LIMIT_DEG:
        raise ValueError(f"amp ±{SRV_LIMIT_DEG} derece içinde olmalı: {amp}")
    if not math.isfinite(period_s) or period_s <= 0.0:
        raise ValueError(f"period_s > 0 olmalı: {period_s}")
    return amp * math.sin(2.0 * math.pi * t_s / period_s)


class SweepRun:
    """Süpürme testi zaman çizelgesi: geçen süreden hedef açıyı verir (saat dışarıdan, testte atlanabilir)."""

    def __init__(self, duration_s: float, amp: float = 10.0, period_s: float = 4.0) -> None:
        self.duration_s, self.amp, self.period_s = duration_s, amp, period_s
        sweep_angle(0.0, amp, period_s)          # parametreleri baştan doğrula

    def done(self, elapsed_s: float) -> bool:
        return elapsed_s >= self.duration_s

    def remaining(self, elapsed_s: float) -> float:
        return max(0.0, self.duration_s - elapsed_s)


def _finite(value: float, name: str) -> float:
    if not math.isfinite(value):
        raise ValueError(f"{name} sonlu olmalı: {value}")
    return float(value)


class ServoSetup:
    """Kurulum modunda servonun hedef açısını (mutlak) ve ayarlarını tutar."""

    def __init__(self) -> None:
        self.angle = 0.0
        self.trim_us = 0.0
        self.direction = 1

    def go_zero(self) -> list[Action]:
        return self._target(0.0)

    def jog(self, delta_deg: float) -> list[Action]:
        """Hedefi `delta_deg` kaydırır; ±30° sınırında kırpar."""
        return self._target(self.angle + _finite(delta_deg, "delta_deg"))

    def sweep(self, t_s: float, amp: float = 10.0, period_s: float = 2.0) -> list[Action]:
        return self._target(sweep_angle(t_s, amp, period_s))

    def set_trim(self, us: float) -> list[Action]:
        self.trim_us = max(-TRIM_LIMIT_US, min(TRIM_LIMIT_US, _finite(us, "us")))
        return [("TRIM", self.trim_us)]

    def set_direction(self, direction: int) -> list[Action]:
        if direction not in (1, -1) or isinstance(direction, bool) or isinstance(direction, float):
            raise ValueError(f"yön 1 ya da -1 olmalı: {direction!r}")
        self.direction = direction
        return [("SDIR", direction)]

    def _target(self, angle: float) -> list[Action]:
        self.angle = max(-SRV_LIMIT_DEG, min(SRV_LIMIT_DEG, angle))
        return [("SRV", self.angle)]
