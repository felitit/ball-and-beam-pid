"""ToF / füzyon gözlemleyici sabitlerini üretir (scipy; cihazda matris tersi yok).

Çalıştırma (depo kökünden):  python tools/design_tof_observer.py
Yazar: ballbeam/observer_gains.py (TOF_OBSERVER, FUSION_OBSERVER) ve firmware/src/ObserverGains.h (aynı sayılar, float).
Gerekçe ve seçim tabloları: docs/arge/model.md "ToF modu / füzyon". Çıktı elle değiştirilmez.
"""

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ballbeam.observer import (  # noqa: E402
    INNOVATION_GATE_MM, WIRE_GATE_MM, WIRE_REACQUIRE_TICKS, design_fusion_gains, design_gain,
    plant_discrete_mm_deg,
)
from ballbeam.params import BeamParams  # noqa: E402

NOMINAL = BeamParams(k_s=0.15, tau=0.06)   # model varsayilani k_s, tezgah tau ~0,05-0,07
PERIOD_TICKS = 3        # ToF 33 ms butcesi ~ 3 tick (30 Hz)
DELAY_TICKS = 3         # ~1 ornek gecikme
SIGMA_TOF_MM = 2.5
SIGMA_WIRE_MM = 0.7     # tel +-1 mm (durağan): tasarim σ'si, gercek ~0,5
ACCEL_NOISE_TOF = 35.0  # mm/s^2*sqrt(s)
ACCEL_NOISE_FUSION = 5.0
FUSION_CONTACT = 0.7    # kazanc ortalamasinin alindigi temas orani ve ortalama kopma suresi (tick)
FUSION_MEAN_GAP = 10.0
OUT_PY = ROOT / "ballbeam" / "observer_gains.py"
OUT_H = ROOT / "firmware" / "src" / "ObserverGains.h"


def compute() -> dict:
    ad, bd = plant_discrete_mm_deg(NOMINAL)
    g_tof = design_gain(NOMINAL, PERIOD_TICKS, DELAY_TICKS, SIGMA_TOF_MM, ACCEL_NOISE_TOF)
    _, g_wire, g_both = design_fusion_gains(NOMINAL, PERIOD_TICKS, DELAY_TICKS, SIGMA_TOF_MM, SIGMA_WIRE_MM,
                                            ACCEL_NOISE_FUSION, FUSION_CONTACT, FUSION_MEAN_GAP)
    return {"ad": ad.flatten(), "bd": bd, "tof": g_tof, "wire": g_wire, "both": g_both}


def _tup(a) -> str:
    return "(" + ", ".join(repr(float(np.float32(v))) for v in a) + ")"


def emit_py(c: dict) -> str:
    return f'''"""OTOMATIK URETILDI: tools/design_tof_observer.py. Elle degistirmeyin (float32'ye yuvarlanmis sabitler)."""

from ballbeam.observer import ObserverModel

_AD = {_tup(c["ad"])}
_BD = {_tup(c["bd"])}
DELAY_TICKS = {DELAY_TICKS}

# yalniz ToF (SRC,1): 30 Hz, sigma {SIGMA_TOF_MM} mm, ivme gurultusu {ACCEL_NOISE_TOF}
TOF_OBSERVER = ObserverModel(_AD, _BD, DELAY_TICKS, {_tup(c["tof"])})

# fuzyon (SRC,2): ana olcum tel (sigma {SIGMA_WIRE_MM} mm), ToF yalniz gorus penceresinde; ivme gurultusu {ACCEL_NOISE_FUSION}
FUSION_OBSERVER = ObserverModel(
    _AD, _BD, DELAY_TICKS, {_tup(c["tof"])},
    gain_wire={_tup(c["wire"])},
    gain_both={_tup(c["both"])})
'''


def _c_arr(name: str, a) -> str:
    vals = ", ".join(f"{float(np.float32(v))!r}f" for v in a)
    return f"constexpr float {name}[{len(a)}] = {{{vals}}};"


def emit_h(c: dict) -> str:
    return "\n".join([
        "// OTOMATIK URETILDI: tools/design_tof_observer.py (ballbeam/observer_gains.py ile ayni sayilar). Elle degistirmeyin.",
        "#pragma once",
        "",
        "namespace bb {",
        f"constexpr int kObsDelayTicks = {DELAY_TICKS};",
        f"constexpr int kObsN = {3 + DELAY_TICKS};  // [x, v, phi, x(k-1) .. x(k-D)]",
        f"constexpr float kObsGateMm = {INNOVATION_GATE_MM!r}f;",
        f"constexpr float kWireGateMm = {WIRE_GATE_MM!r}f;",
        f"constexpr int kWireReacquireTicks = {WIRE_REACQUIRE_TICKS};",
        _c_arr("kObsAd", c["ad"]),
        _c_arr("kObsBd", c["bd"]),
        _c_arr("kTofGain", c["tof"]),
        _c_arr("kFusionGainWire", c["wire"]),
        _c_arr("kFusionGainBoth", c["both"]) + "  // once ToF sutunu (kObsN), sonra tel sutunu",
        "}  // namespace bb",
        "",
    ])


if __name__ == "__main__":
    consts = compute()
    OUT_PY.write_text(emit_py(consts), encoding="utf-8", newline="\n")
    OUT_H.write_text(emit_h(consts), encoding="utf-8", newline="\n")
    print(f"{OUT_PY.relative_to(ROOT)}, {OUT_H.relative_to(ROOT)} yazildi")
