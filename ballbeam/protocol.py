"""ESP32 <-> PC seri protokolü (satır tabanlı ASCII). Tek kaynak: docs/protocol.md.

parse_line asla istisna fırlatmaz; bozuk satır için None döner.
"""

import math
import re
from dataclasses import dataclass

STATES = ("IDLE", "RUN", "OPEN", "FAULT_END", "FAULT_NOBALL", "SETUP")
COMMANDS = ("REF", "SIG", "GAIN", "RUN", "STOP", "ANG", "RAW", "PING",
            "SRV", "TRIM", "SDIR", "CAL", "SAVE", "CFG", "SRC", "LOG", "TOL", "SLEW", "ULIM")
MAX_LINE = 200
MAX_ADC = 65535
MAX_T_MS = 2**32 - 1  # cihaz ms'yi uint32 sayar
MAX_UINT32 = 2**32 - 1

_FLOAT = re.compile(r"[+-]?(?:[0-9]+\.?[0-9]*|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")
_UINT = re.compile(r"[0-9]+")
_FLAG = {"0": False, "1": True}
_TOKEN = re.compile(r"[A-Za-z0-9_]+")
_STR_ARG = re.compile(r"[a-z0-9_]+")


@dataclass(frozen=True)
class Telemetry:
    t_ms: int
    ref_mm: float
    pos_mm: float
    u_deg: float
    state: str


@dataclass(frozen=True)
class RawSample:
    t_ms: int
    adc: int


@dataclass(frozen=True)
class Status:
    """`K,stat` (v2): 10 Hz sensör/kalibrasyon durumu."""
    t_ms: int
    ads_ok: bool
    tof_ok: bool
    cal_ok: bool
    tof_mm: int | None
    drops: int
    mismatch: bool


@dataclass(frozen=True)
class Config:
    """`K,cfg` (v2, v2.1): `CFG` yanıtı, cihazdaki ayarlar. `src`: ana sensör, 0 tel / 1 ToF / (v2.2) 2 füzyon."""
    trim_us: float
    direction: int
    cal_ok: bool
    tel_k: float
    tel_b: float
    tof_k: float
    tof_b: float
    saved: bool
    src: int = 0


@dataclass(frozen=True)
class FusionSample:
    """`F` (v2.2): `LOG,1` iken her yeni ToF örneğinde gözlemleyici kaydı. `adc`: tel temasi yoksa 0;
    `tof_mm`: ToF örneği (yoksa None); `used`: bu tick'te kestirime giren ölçümler (1 ToF, 2 tel, bit maskesi)."""
    t_ms: int
    adc: int
    tof_mm: int | None
    x_hat: float
    v_hat: float
    u_deg: float
    used: int


@dataclass(frozen=True)
class Ack:
    cmd: str


@dataclass(frozen=True)
class Err:
    reason: str


def encode_command(name: str, *args: int | float | str) -> str:
    """Yukarı akış komutunu '\\n' ile biten satıra çevirir; geçersizse ValueError."""
    if name not in COMMANDS:
        raise ValueError(f"bilinmeyen komut: {name!r}")
    parts = [name]
    for a in args:
        if isinstance(a, bool):
            raise ValueError("bool argüman kabul edilmez")
        if isinstance(a, int):
            parts.append(str(int(a)))
        elif isinstance(a, float):
            if not math.isfinite(a):
                raise ValueError(f"sonlu olmayan argüman: {a!r}")
            parts.append(repr(float(a)))
        elif isinstance(a, str):
            if not _STR_ARG.fullmatch(a):
                raise ValueError(f"geçersiz metin argüman: {a!r}")
            parts.append(a)
        else:
            raise ValueError(f"desteklenmeyen argüman türü: {type(a).__name__}")
    return ",".join(parts) + "\n"


def _float(s: str) -> float | None:
    if not _FLOAT.fullmatch(s):
        return None
    v = float(s)
    return v if math.isfinite(v) else None


def _uint(s: str, max_value: int | None = None) -> int | None:
    if not _UINT.fullmatch(s):
        return None
    v = int(s)
    return v if max_value is None or v <= max_value else None


def _parse_status(f: list[str]) -> Status | None:
    if len(f) != 9:
        return None
    t_ms = _uint(f[2], MAX_T_MS)
    ads, tof, cal, mismatch = (_FLAG.get(f[i]) for i in (3, 4, 5, 8))
    drops = _uint(f[7], MAX_UINT32)
    if f[6] == "-1":
        tof_mm = None
    else:
        tof_mm = _uint(f[6], MAX_UINT32)
        if tof_mm is None:
            return None
    if None in (t_ms, ads, tof, cal, mismatch, drops):
        return None
    return Status(t_ms, ads, tof, cal, tof_mm, drops, mismatch)


def _parse_config(f: list[str]) -> Config | None:
    if len(f) != 11:
        return None
    nums = [_float(f[i]) for i in (2, 5, 6, 7, 8)]
    cal, saved = _FLAG.get(f[4]), _FLAG.get(f[9])
    direction = {"1": 1, "-1": -1}.get(f[3])
    src = {"0": 0, "1": 1, "2": 2}.get(f[10])
    if None in nums or cal is None or saved is None or direction is None or src is None:
        return None
    trim, tel_k, tel_b, tof_k, tof_b = nums
    return Config(trim, direction, cal, tel_k, tel_b, tof_k, tof_b, saved, src)


def _parse_fusion(f: list[str]) -> FusionSample | None:
    if len(f) != 8:
        return None
    t_ms, adc = _uint(f[1], MAX_T_MS), _uint(f[2], MAX_ADC)
    if f[3] == "-1":
        tof_mm = None
    else:
        tof_mm = _uint(f[3], MAX_UINT32)
        if tof_mm is None:
            return None
    x_hat, v_hat, u = _float(f[4]), _float(f[5]), _float(f[6])
    used = {"0": 0, "1": 1, "2": 2, "3": 3}.get(f[7])
    if None in (t_ms, adc, x_hat, v_hat, u, used):
        return None
    return FusionSample(t_ms, adc, tof_mm, x_hat, v_hat, u, used)


def parse_line(line: str) -> Telemetry | RawSample | Status | Config | FusionSample | Ack | Err | None:
    """Cihaz satırını ayrıştırır; bozuk satır için None."""
    if not isinstance(line, str):
        return None
    if line.endswith("\r\n"):
        line = line[:-2]
    elif line.endswith("\n"):
        line = line[:-1]
    if not line or len(line) > MAX_LINE:
        return None
    f = line.split(",")
    kind = f[0]
    if kind == "T" and len(f) == 6:
        t_ms = _uint(f[1], MAX_T_MS)
        ref, pos, u = _float(f[2]), _float(f[3]), _float(f[4])
        if t_ms is None or ref is None or pos is None or u is None or f[5] not in STATES:
            return None
        return Telemetry(t_ms, ref, pos, u, f[5])
    if kind == "R" and len(f) == 3:
        t_ms, adc = _uint(f[1], MAX_T_MS), _uint(f[2])
        if t_ms is None or adc is None or adc > MAX_ADC:
            return None
        return RawSample(t_ms, adc)
    if kind == "F":
        return _parse_fusion(f)
    if kind == "K" and len(f) >= 2:
        if f[1] == "stat":
            return _parse_status(f)
        if f[1] == "cfg":
            return _parse_config(f)
        return None
    if kind in ("A", "E") and len(f) == 2 and _TOKEN.fullmatch(f[1]):
        return Ack(f[1]) if kind == "A" else Err(f[1])
    return None
