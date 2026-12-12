"""firmware/test/test_device/vectors_device_v2.h uretici (protokol v2 cihaz paritesi).

ballbeam.fake_esp32.FakeESP32 senaryolari kosulur; her tick'te fake'in GORDUGU ham olcum (adc, tel gecerli, ToF) ve
fake'in yazdigi satirlarin tamami kaydedilir. C++ test (test_device.cpp) ayni komutlari ayni tick'lerde, ayni
olcumlerle Device'a verir (plant C++'da yok) ve cikisi karsilastirir.

Calistirma (depo kokunden):  python tools/gen_device_vectors.py
Cikti elle degistirilmez; fake degisirse yeniden uretilir. Eski vectors_device.h (v1, mm olcumlu) dokunulmaz.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ballbeam.fake_esp32 import ADC_ZERO, FakeESP32, default_cal  # noqa: E402
from ballbeam.link import LoopbackLink  # noqa: E402

OUT = ROOT / "firmware" / "test" / "test_device" / "vectors_device_v2.h"
JUNK_ADC = 4242  # gecersiz olcumde kasitli cop: Device kullanirsa test kirilir


class RecordingFake(FakeESP32):
    """Her tick'te _measure'a verilen (adc, tel_valid) degerlerini kaydeder."""

    last_measure = (0, False)
    last_tof = None  # (v2.1) tick icinde gorulen taze ToF okumasi (bayat/yok: None)
    last_tof_new = False  # (v2.2) bu tick'te yeni ToF ornegi geldi

    def _measure(self, adc, tel_valid):
        self.last_measure = (adc, tel_valid)
        self.last_tof = self._tof_mm if self._tof_fresh() else None
        self.last_tof_new = self._tof_present and self._tof_last_tick == self._tick_count
        return super()._measure(adc, tel_valid)


def cal_cmd() -> str:
    k, b, ok, ob = default_cal()
    return f"CAL,{k!r},{b!r},{ok!r},{ob!r}"


def run_scenario(name, n_ticks, cmds, events=None, first_tick=0, nvs_empty=False, cal=None, **kw):
    """cmds: [(tick, str)]; events: {tick: callable(fake)} (tick'ten once uygulanir)."""
    dev, pc = LoopbackLink.pair()
    nvs = {} if nvs_empty else ({"trim_us": 0.0, "direction": 1, "cal": cal} if cal else None)
    fake = RecordingFake(dev, nvs=nvs, **kw)
    fake._tick_count = first_tick
    init = None if nvs_empty else (cal or default_cal())
    events = events or {}
    meas, exp = [], []
    for k in range(n_ticks):
        for tick, line in cmds:
            if tick == k:
                pc.write(line + "\n")
        if k in events:
            events[k](fake)
        fake.tick()
        adc, tel_valid = fake.last_measure
        tof = fake.last_tof  # (v2.1) bayat ToF = gecersiz
        meas.append((adc if tel_valid else JUNK_ADC, int(tel_valid), int(tof is not None), tof or 0,
                     int(fake.last_tof_new)))
        exp.extend(pc.read_lines())
    return {"name": name, "first_tick": first_tick, "meas": meas, "cmds": cmds, "exp": exp, "cal": init,
            "ads_ok": int(kw.get("ads_present", True)), "tof_ok": int(kw.get("tof_present", True))}


def scenarios():
    out = []
    out.append(run_scenario(
        "session", 170,
        [(0, "PING"), (0, "GAIN,0.5,0.0,0.3"), (0, "SIG,step,20.0,0.0,0.0"), (3, "RUN"), (40, "ANG,25"),
         (45, "RAW,1"), (60, "RAW,0"), (70, "ANG,5"), (80, "RUN"), (100, "REF,10"), (130, "STOP"),
         (138, "RUN"), (160, "STOP")]))
    out.append(run_scenario(
        "setup", 70,
        [(2, "RUN"), (3, "CFG"), (5, "SRV,10"), (8, "TRIM,20"), (10, "SDIR,-1"), (12, cal_cmd()), (14, "CFG"),
         (16, "SAVE"), (19, "SRV,-30"), (24, "SRV,31"), (25, "RUN"), (30, "TRIM,5"), (30, "SDIR,1"),
         (31, "SAVE"), (32, "CFG"), (40, "STOP"), (44, "ANG,3"), (46, "TRIM,1"), (50, "STOP"), (52, "SAVE"),
         (54, "CFG"), (56, "TRIM,101"), (57, "SDIR,2"), (58, "CAL,1,2,3,4"), (59, "CAL,0.0001,0,0,0")],
        events={18: lambda f: f.place_ball(248.0), 21: lambda f: f.place_ball(-248.0),
                24: lambda f: f.place_ball(0.0)},
        nvs_empty=True, noise_mm=0.4, seed=3))
    out.append(run_scenario(
        "bridge", 200,
        [(0, "REF,60"), (0, "RUN")],
        events={40: lambda f: f.drop_contact(4), 80: lambda f: f.drop_contact(20), 140: lambda f: f.drop_contact(40)},
        seed=5))
    out.append(run_scenario(
        "noball", 100,
        [(0, "GAIN,1,20,0.6"), (0, "REF,20"), (0, "RUN"), (25, "RAW,1"), (45, "RAW,0"), (52, "STOP"), (60, "RUN")],
        events={15: lambda f: f.remove_ball(), 30: lambda f: f.place_ball(19.5), 50: lambda f: f.remove_ball(),
                55: lambda f: f.place_ball(9.7), 70: lambda f: f.remove_ball(), 71: lambda f: f.place_ball(15.1)},
        seed=7))

    forced = {}
    for k in range(5, 20):
        forced[k] = lambda f: f.place_ball(246.0)
    for k in range(20, 35):
        forced[k] = lambda f: f.place_ball(235.0)  # histerezis bandi: mandal tutar
    for k in range(35, 70):
        forced[k] = lambda f: f.place_ball(200.0)
    out.append(run_scenario("end_hyst", 70, [(0, "RUN")], events=forced, noise_mm=0.0))

    out.append(run_scenario(
        "tms_wrap", 14, [(0, "SIG,sine,30,1,0"), (0, "RUN"), (2, "RAW,1"), (9, "RAW,0")],
        first_tick=429496727, seed=2))
    # (v2.1) ToF bolgesi modu (SRC,1), ADS1115 yok: ToF kalibrasyonu + SRC,1; REF kirpmasi; ToF kesintisi (30 tick
    # tahmin, 31. NOBALL); bilye yok (ToF ~540: pencere disi -> NOBALL); bolge disi (duvar) -> NOBALL
    out.append(run_scenario(
        "tofmode", 330,
        [(0, "CAL,0,0,1.0,-278.0"), (0, "SRC,1"), (1, "GAIN,0.2,0.02,0.18"), (1, "REF,-200"), (2, "RUN"),
         (30, "SRC,0"), (40, "CFG"), (60, "RAW,1"), (80, "RAW,0"), (150, "REF,0"), (170, "SIG,step,-30.0,0.0,0.0"),
         (250, "STOP"), (251, "SAVE"), (252, "CFG"), (255, "SRC,0"), (256, "RUN"), (257, "SRC,1"), (258, "RUN")],
        events={100: lambda f: f.drop_tof(60), 280: lambda f: f.remove_ball(), 300: lambda f: f.place_ball(-210.0)},
        nvs_empty=True, ads_present=False, seed=11, x0_mm=-210.0))
    # (v2.1) ADS var ama kaynak ToF: tel/ToF 50 mm ayrik (mismatch kapali), tel kopmasi koprusuz, CAL/SRC komut sirasi
    out.append(run_scenario(
        "tofsrc_ads", 130,
        [(0, "CAL,0.0356,-1413.2,1.0,-228.0"), (0, "SRC,1"), (1, "GAIN,0.2,0.02,0.18"), (2, "RUN"),
         (90, "STOP"), (92, "SRC,0"), (93, "CFG"), (95, "RUN")],
        events={40: lambda f: f.drop_contact(40)}, seed=13, x0_mm=-210.0))
    # (v2.2) fuzyon (SRC,2) + LOG: tel + ToF penceresi; tel kopmasi (tahmin); bolge disi (yalniz tel); LOG kapat/ac; SRC,2 CFG
    out.append(run_scenario(
        "fusion", 360,
        [(0, "SRC,2"), (0, "LOG,1"), (1, "GAIN,0.3,0.02,0.25"), (1, "REF,-210"), (2, "RUN"), (20, "CFG"),
         (150, "REF,-100"), (230, "LOG,0"), (250, "LOG,1"), (320, "STOP"), (321, "SRC,0"), (322, "CFG")],
        events={60: lambda f: f.drop_contact(20), 100: lambda f: f.drop_contact(35),
                190: lambda f: f.place_ball(-100.0)},
        seed=17, x0_mm=-210.0))
    # (v2.4) SLEW/ULIM: fuzyon gozlemleyici servo hiz sinirini kullanir; RUN cikisi ULIM ile kirpilir; ANG/SRV etkilenmez;
    # SETUP hizi sabit; aralik disi / hatali argumanlar
    out.append(run_scenario(
        "slew_ulim", 300,
        [(0, "SRC,2"), (1, "GAIN,0.3,0.02,0.25"), (1, "REF,-150"), (1, "SLEW,40"), (1, "ULIM,5"), (2, "RUN"),
         (100, "SLEW,9"), (101, "ULIM,31"), (102, "SLEW,x"), (103, "ULIM"), (120, "ULIM,10"), (140, "ANG,8"),
         (160, "SRV,20"), (180, "STOP"), (181, "SLEW,300"), (182, "ULIM,30"), (183, "RUN")],
        events={}, seed=19, x0_mm=-210.0))

    # (v2.5) SRC,2 kopru 100 tick: 60 tick kuru kosu (ariza yok, uyandirma dither +-1 yavas bilyede dry>=20'de), sonra
    # 105 tick kuru kosu (101. tick FAULT_NOBALL, gozlemleyici sifirlanir, tele yeniden kurulur); ToF penceresi disi (x0 = 0)
    out.append(run_scenario(
        "fusion_bridge100", 340,
        [(0, "SRC,2"), (1, "REF,0"), (2, "RUN")],
        events={40: lambda f: f.drop_contact(60), 150: lambda f: f.drop_contact(105)},
        noise_mm=0.0, seed=23, x0_mm=0.0))
    # (v2.5) hizli bilyede uyandirma dither'i kapali (|v| >= 30 mm/s): bilye 0 mm den +200 mm ye hizlanirken tel 30 tick kopar
    out.append(run_scenario(
        "wake_fast", 160,
        [(0, "SRC,2"), (1, "GAIN,0.3,0.02,0.25"), (1, "REF,200"), (2, "RUN")],
        events={60: lambda f: f.drop_contact(30)},
        noise_mm=0.0, seed=29, x0_mm=0.0))
    # (v2.5) SRC,1 (yalniz ToF) kopru siniri 30 kalir: 50 tick ToF guncellemesi yok -> 31. gecersiz tick FAULT_NOBALL
    out.append(run_scenario(
        "src1_bridge30", 200,
        [(0, "SRC,1"), (1, "GAIN,0.2,0.02,0.18"), (1, "REF,-210"), (2, "RUN")],
        events={60: lambda f: f.drop_tof(50)}, seed=31, x0_mm=-210.0))
    # (v2.5) asimetrik tel yenilik kapisi (+50 / -8 mm): tek tick tel sicramalari -9 (red), -7 (kabul), +49 (kabul), +51 (red)
    out.append(run_scenario(
        "wire_gate", 160,
        [(0, "SRC,2"), (1, "REF,0"), (2, "RUN")],
        events={60: lambda f: f.wire_spike(-9.0), 80: lambda f: f.wire_spike(-7.0),
                100: lambda f: f.wire_spike(49.0), 120: lambda f: f.wire_spike(51.0)},
        noise_mm=0.0, seed=37, x0_mm=0.0))
    # (v2.5) tel_k < 0 (ters bagli tel, pos = -x): kapi ADC yonunde; ADC yonunda -9 (red), -7, +49 (kabul), +51 (red)
    k, _, _, _ = default_cal()
    out.append(run_scenario(
        "wire_gate_inv", 160,
        [(0, "SRC,2"), (1, "REF,0"), (2, "RUN")],
        events={60: lambda f: f.wire_spike(-9.0), 80: lambda f: f.wire_spike(-7.0),
                100: lambda f: f.wire_spike(49.0), 120: lambda f: f.wire_spike(51.0)},
        cal=(-k, 250.0 + k * ADC_ZERO, 0.0, 0.0), tof_present=False, noise_mm=0.0, seed=37, x0_mm=0.0))

    return out


def c_str(s: str) -> str:
    esc = []
    for ch in s:
        o = ord(ch)
        if ch in '\\"':
            esc.append("\\" + ch)
        elif 32 <= o < 127:
            esc.append(ch)
        else:
            esc.append("\\%03o" % o)
    return '"' + "".join(esc) + '"'


def emit(scs) -> str:
    L = [
        "// OTOMATIK URETILDI: tools/gen_device_vectors.py (ballbeam/fake_esp32.py FakeESP32 kosularindan). Elle degistirmeyin.",
        "// Senaryo = komutlar (tick, bayt dizisi, uzunluk) + fake'in her tick'te gordugu HAM olcum (adc, tel gecerli,",
        "// ToF gecerli, ToF mm, yeni ToF ornegi) + fake'in yazdigi satirlarin tamami (A/E/T/R/K). Gecersiz telde adc kasitli cop (4242).",
        "// Baslangic ayari: has_cal ise fake'in varsayilan kalibrasyonu (kalici bellekte kayitli), degilse bos bellek.",
        "#pragma once",
        "#include <stddef.h>",
        "#include <stdint.h>",
        '#include "vectors_device.h"  // DevCmd',
        "",
        "struct DevMeasV2 { uint16_t adc; uint8_t valid; uint8_t tof_valid; uint16_t tof_mm; uint8_t tof_new; };",
        "struct DevScenarioV2 {",
        "    const char* name; uint32_t first_tick; size_t n_ticks; const DevMeasV2* meas;",
        "    size_t n_cmds; const DevCmd* cmds; size_t n_exp; const char* const* exp;",
        "    uint8_t has_cal; double tel_k, tel_b, tof_k, tof_b; uint8_t ads_ok, tof_ok;",
        "};",
        "",
    ]
    for sc in scs:
        n = sc["name"]
        L.append(f"static const DevMeasV2 v2_{n}_meas[] = {{")
        row = []
        for i, (adc, v, tv, tm, tn) in enumerate(sc["meas"]):
            row.append(f"{{{adc},{v},{tv},{tm},{tn}}}")
            if len(row) == 10 or i == len(sc["meas"]) - 1:
                L.append("    " + ", ".join(row) + ",")
                row = []
        L.append("};")
        L.append(f"static const DevCmd v2_{n}_cmds[] = {{")
        L.append("    " + ", ".join(f"{{{t}u,{c_str(c)},{len(c)}u}}" for t, c in sc["cmds"]) + ",")
        L.append("};")
        L.append(f"static const char* const v2_{n}_exp[] = {{")
        for ln in sc["exp"]:
            L.append(f"    {c_str(ln)},")
        L.append("};")
        L.append("")
    L.append("static const DevScenarioV2 kScenariosV2[] = {")
    for sc in scs:
        n = sc["name"]
        cal = sc["cal"] or (0.0, 0.0, 0.0, 0.0)
        L.append(f'    {{"{n}", {sc["first_tick"]}u, {len(sc["meas"])}, v2_{n}_meas, {len(sc["cmds"])}, v2_{n}_cmds, '
                 f'{len(sc["exp"])}, v2_{n}_exp, {int(sc["cal"] is not None)}, '
                 f'{cal[0]!r}, {cal[1]!r}, {cal[2]!r}, {cal[3]!r}, {sc["ads_ok"]}, {sc["tof_ok"]}}},')
    L.append("};")
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    scs = scenarios()
    OUT.write_text(emit(scs), encoding="utf-8", newline="\n")
    print(f"{OUT.relative_to(ROOT)}: {len(scs)} senaryo, {sum(len(s['exp']) for s in scs)} satir")
