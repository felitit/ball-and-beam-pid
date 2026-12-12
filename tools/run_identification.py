"""Kimlik tespiti deneyi (T15b): ANG açık çevrim basamaklarından k_s, tau, ang0 uydurur.

Cihazla protokol v2 üzerinden konuşur. Her segment: bilye REF 0 + RUN ile ortada dengelenir,
ANG 0 kolu, ANG +a basamağı (bilye |pos| > 150 mm olunca ya da 1,5 s sonra) ve ANG -a geri dönüş;
sonra bir sonraki segmentin dengelemesi bilyeyi tekrar merkeze getirir. Her basamağa 0'dan
yaklaşılır (servo boşluğu aynı yönden). Genlikler ±a olarak (dengeli tasarım) sırayla koşulur.

Çalıştırma (depo kökünden):
    python tools/run_identification.py --port COM8 --amps 3,6 --out data/ident/
    python tools/run_identification.py --port COM8 --src 2 --gains 0.15,0,0.14 --slew 45 --ulim 13 --tol 0 --amps 6,10,14
    python tools/run_identification.py --port COM8 --manual-center     # bilyeyi her segmentten önce elle ortala
    python tools/run_identification.py --port COM8 --src 2 --fusion-log  # F satırlarını da kaydet
    python tools/run_identification.py --fake
Kalibrasyon yoksa (CFG cal_ok=0) hiçbir hareket yapılmadan çıkar. FAULT_* -> STOP ve segment atılır.
"""

import argparse
import csv
import json
import math
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ballbeam.app_core import TOL_DEFAULT_MM  # noqa: E402
from ballbeam.ident import fit_plant  # noqa: E402
from ballbeam.params import BeamParams, ball_gain  # noqa: E402
from ballbeam.protocol import FusionSample, Telemetry  # noqa: E402
from ballbeam.rig import (  # noqa: E402
    BALANCE_HOLD_S, BALANCE_TOL_MM, JUMP_MM, STEP_S, DeviceFault, Rig, count_jumps, fusion_ratios, open_rig,
    regularize_time, write_fusion_csv)

ANG_LIMIT_DEG = 20.0        # gerçek kirişte MG996R ölü bandı + sürtünme ~6-8°: 10, 14 genlikleri gerekli
ARM_S = 0.5                 # ANG 0 kolu
SKIP_S = 0.2                # kolun servo yerleşmesi için atılan başı
PLUS_MAX_S = 1.5
STOP_POS_MM = 150.0         # basamakta geri dönüş eşiği
RETURN_GUARD_MM = 200.0     # geri dönüşte bu aşılırsa erken bitir
MIN_SEGMENTS = 2
JUMP_KEY = f"jumps_{JUMP_MM:g}mm"
CSV_HEADER = ["t_s", "ang_deg", "pos_mm", "state", "segment"]
CENTER_TOL_MM = 30.0        # elle ortalama: bu bandın içinde sayılır
CENTER_HOLD_S = 0.3         # ... art arda bu kadar süre taze T örneğiyle
CENTER_WATCH_S = 3.0        # IDLE'da en çok bu kadar izlenir
CENTER_MAX_TRIES = 5
GEOM_K_S = 0.15             # r_b = 200 mm referans (model.md)


class CalibrationMissing(RuntimeError):
    pass


@dataclass(frozen=True)
class Segment:
    amp_deg: float
    t_s: np.ndarray
    ang_deg: np.ndarray
    pos_mm: np.ndarray
    fusion: tuple[FusionSample, ...] = ()


def parse_amps(text: str) -> tuple[float, ...]:
    try:
        return tuple(float(a) for a in text.split(","))
    except ValueError:
        raise ValueError(f"--amps sayı listesi olmalı (örn. 3,6): {text!r}") from None


def parse_gains(text: str) -> tuple[float, float, float]:
    try:
        g = tuple(float(x) for x in text.split(","))
    except ValueError:
        raise ValueError(f"--gains üç sayı olmalı (örn. 0.15,0,0.14): {text!r}") from None
    if len(g) != 3 or not all(math.isfinite(x) for x in g):
        raise ValueError(f"--gains üç sonlu sayı olmalı (örn. 0.15,0,0.14): {text!r}")
    return g


MANUAL_CENTER_MSG = "Bilyeyi ortaya koy, durunca Enter: "
_CENTER_RETRY_MSG = ("Konum {pos:.0f} mm okunuyor (tel teması yok olabilir): "
                     "bilyeyi hafifçe oynatıp ortaya koy, Enter: ")
_CENTER_NO_DATA_MSG = "Konum okunamıyor (telemetri yok): bilyeyi ortaya koy, Enter: "


def _watch_center(rig: Rig) -> tuple[bool, float | None]:
    """IDLE'da en çok CENTER_WATCH_S taze T izler; |pos| < CENTER_TOL_MM art arda CENTER_HOLD_S
    sağlanırsa (True, pos). Aksi halde (False, son okunan konum ya da None)."""
    rig.advance(0.1)                  # prompt süresince biriken eski satırları at
    last: float | None = None
    streak_start: int | None = None
    for _ in range(round(CENTER_WATCH_S / STEP_S)):
        for tel in rig.advance(STEP_S):
            rig.check_fault(tel)
            last = tel.pos_mm
            if abs(tel.pos_mm) >= CENTER_TOL_MM:
                streak_start = None
                continue
            streak_start = tel.t_ms if streak_start is None else streak_start
            if tel.t_ms - streak_start >= CENTER_HOLD_S * 1000:
                return True, last
    return False, last


def manual_center(rig: Rig, prompt) -> None:
    """STOP + kullanıcı bilyeyi elle ortalayana dek bekle (balance çağrılmaz). Enter'dan sonra
    konum taze ve ortada değilse (bayat x̂, tel teması yok) yeniden sorar; CENTER_MAX_TRIES sonra DeviceFault."""
    rig.send("STOP")
    rig.advance(0.1)
    msg = MANUAL_CENTER_MSG
    for _ in range(CENTER_MAX_TRIES):
        prompt(msg)
        ok, pos = _watch_center(rig)
        if ok:
            return
        msg = _CENTER_NO_DATA_MSG if pos is None else _CENTER_RETRY_MSG.format(pos=pos)
    raise DeviceFault(f"bilye {CENTER_MAX_TRIES} denemede ortalanamadı (son konum "
                      f"{'yok' if pos is None else f'{pos:.0f} mm'})")


def _check_amps(amps) -> None:
    if not amps:
        raise ValueError("en az bir genlik gerekli")
    for a in amps:
        if not (math.isfinite(a) and 0.0 < abs(a) <= ANG_LIMIT_DEG):
            raise ValueError(f"genlik 0 < |a| <= {ANG_LIMIT_DEG:g} derece olmalı: {a}")


def _phase(rig: Rig, duration_s: float, until=None) -> tuple[list[Telemetry], float]:
    """`duration_s` ya da `until(tel)` sağlanana dek telemetri toplar; (örnekler, geçen s)."""
    samples: list[Telemetry] = []
    t0: int | None = None
    for _ in range(round(duration_s / STEP_S) * 3 + 40):
        elapsed_ms, done = 0, False
        batch = rig.advance(STEP_S)
        for tel in batch:      # grup bütün alınır: bir sonraki faz kesintisiz örnek görür
            rig.check_fault(tel)
            t0 = tel.t_ms if t0 is None else t0
            elapsed_ms = tel.t_ms - t0
            if not done and (elapsed_ms >= duration_s * 1000 or (until is not None and until(tel))):
                done, hit_ms = True, elapsed_ms
        samples.extend(batch)
        if done:
            return samples, hit_ms / 1000.0
    raise DeviceFault("telemetri kesildi")


def run_segment(rig: Rig, amp_deg: float, log=print, *, balance_tol: float = BALANCE_TOL_MM,
                balance_hold: float = BALANCE_HOLD_S, manual: bool = False, prompt=input) -> Segment | None:
    """Bir segment; arıza/örnek kaybında None (STOP gönderilmiş), dengelenemezse DeviceFault.

    `manual`: balance yerine STOP + kullanıcıdan elle ortalama (`prompt`)."""
    if manual:
        manual_center(rig, prompt)
    else:
        rig.balance(0.0, tol_mm=balance_tol, hold_s=balance_hold)
    fusion_start = len(rig.fusion)
    try:
        rig.send_checked("ANG", 0.0)
        arm, _ = _phase(rig, ARM_S)
        rig.send_checked("ANG", float(amp_deg))
        plus, t_plus = _phase(rig, PLUS_MAX_S, until=lambda tel: abs(tel.pos_mm) > STOP_POS_MM)
        rig.send_checked("ANG", -float(amp_deg))
        back, _ = _phase(rig, max(t_plus, STEP_S),
                         until=lambda tel: abs(tel.pos_mm) > RETURN_GUARD_MM)
    except DeviceFault as e:
        log(f"  segment atıldı ({amp_deg:+g}°): {e}")
        rig.send("STOP")
        return None
    rows = [m for m in arm + plus + back if m.state == "OPEN"]
    rows = [m for m in rows if m.t_ms - rows[0].t_ms >= SKIP_S * 1000] if rows else rows
    t = regularize_time([m.t_ms for m in rows])
    if t is None:
        log(f"  segment atıldı ({amp_deg:+g}°): örnekleme düzensiz ya da örnek kaybı")
        return None
    return Segment(float(amp_deg), t, np.array([m.u_deg for m in rows]),
                   np.array([m.pos_mm for m in rows]), tuple(rig.fusion[fusion_start:]))


def _segment_diag(seg: Segment) -> dict:
    wire, adc = fusion_ratios(seg.fusion)
    return {"amp_deg": seg.amp_deg, "samples": len(seg.pos_mm),
            f"jumps_{JUMP_MM:g}mm": count_jumps(seg.pos_mm),
            "wire_accept_ratio": wire, "adc_valid_ratio": adc}


def _fmt(x: float, n: int = 3) -> str:
    return f"{x:.{n}f}".replace(".", ",")


def summary_text(result: dict) -> str:
    m = result["model"]
    lines = [
        f"Kimlik tespiti: {result['segments_used']} segment, kalıntı rms {_fmt(result['rms_mm'], 2)} mm",
        f"k_s = {_fmt(result['k_s'])} (geometrik {_fmt(m['k_s_geom'], 2)}; fark %{_fmt(result['k_s_vs_geom_pct'], 1)})",
        f"Etkin K = k_s·K_b = {_fmt(result['k_eff'])} m/s²/rad "
        f"(model: K_b = {_fmt(m['K_b'], 2)} · {_fmt(m['k_s_geom'], 2)} = {_fmt(m['K_geom'])})",
        f"tau = {_fmt(result['tau_s'])} s (model varsayılanı {_fmt(m['tau'], 2)} s)",
        f"Servo ofseti ang0 = {_fmt(result['ang0_deg'], 2)}°",
    ]
    diag = result["segments_diag"]
    line = (f"Tanı: örnek {'/'.join(str(d['samples']) for d in diag)}; "
            f"sıçrama (>{JUMP_MM:g} mm) {'/'.join(str(d[JUMP_KEY]) for d in diag)}")
    if diag and diag[0]["wire_accept_ratio"] is not None:
        wire = [d["wire_accept_ratio"] * 100 for d in diag]
        line += f"; tel kabul %{_fmt(min(wire), 0)}-{_fmt(max(wire), 0)}"
    lines.append(line)
    lines += [f"UYARI: {w}" for w in result["warnings"]]
    return "\n".join(lines)


def _write_outputs(out_dir: Path, segments: list[Segment], result: dict, fusion_log: bool = False) -> None:
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_dir.mkdir(parents=True, exist_ok=True)
    result["csv"], result["json"] = f"ident_{stamp}.csv", f"ident_{stamp}.json"
    if fusion_log:
        result["fusion_csv"] = f"ident_{stamp}_fusion.csv"
        write_fusion_csv(out_dir / result["fusion_csv"], "segment",
                         [(i, s.fusion) for i, s in enumerate(segments, 1)])
    with open(out_dir / result["csv"], "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(CSV_HEADER)
        for i, s in enumerate(segments, 1):
            for t, a, p in zip(s.t_s, s.ang_deg, s.pos_mm):
                w.writerow([repr(float(t)), repr(float(a)), repr(float(p)), "OPEN", i])
    (out_dir / result["json"]).write_text(
        json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")


def _fit(segments: list[Segment]) -> dict:
    p0 = BeamParams()
    t = np.concatenate([s.t_s for s in segments])
    ang = np.concatenate([s.ang_deg for s in segments])
    y = np.concatenate([s.pos_mm for s in segments])
    bounds, pos = [], 0
    for s in segments:
        bounds.append(slice(pos, pos + len(s.t_s)))
        pos += len(s.t_s)
    f = fit_plant(t, ang, y, p0, bounds)
    k_b = ball_gain(p0)
    return {
        "k_s": f.params.k_s, "tau_s": f.params.tau, "ang0_deg": f.ang0_deg,
        "rms_mm": f.rms_mm, "warnings": list(f.warnings),
        "k_eff": f.params.k_s * k_b,
        "k_s_vs_geom_pct": (f.params.k_s / GEOM_K_S - 1.0) * 100.0,
        "segments_used": len(segments),
        "amps_deg": [s.amp_deg for s in segments],
        "segments_diag": [_segment_diag(s) for s in segments],
        "model": {"K_b": k_b, "k_s_geom": GEOM_K_S, "K_geom": k_b * GEOM_K_S, "tau": p0.tau},
    }


def run_identification(rig: Rig, amps, out_dir, log=print, *, gains=None, slew=None, ulim=None,
                       tol=None, src=None, balance_tol: float = BALANCE_TOL_MM,
                       balance_hold: float = BALANCE_HOLD_S, manual_center: bool = False,
                       prompt=input, fusion_log: bool = False) -> dict:
    """Tüm deney + uydurma + dosyalar; sonuç sözlüğü (JSON ile aynı). İş bitince/bozulunca STOP."""
    _check_amps(amps)
    cfg = rig.cfg()
    if cfg is None:
        raise DeviceFault("cihaz CFG yanıtı vermedi (bağlantı/firmware v2 kontrol edin)")
    if not cfg.cal_ok:
        raise CalibrationMissing(
            "Kalibrasyon yok: cihazda kalibrasyon kayıtlı değil. Önce Test sihirbazı ya da "
            "Kalibrasyon sayfasından tampon kalibrasyonunu yapıp kaydedin; sonra tekrar çalıştırın.")
    segments: list[Segment] = []
    try:
        rig.configure(gains=gains, slew=slew, ulim=ulim, tol=tol, src=src)
        if fusion_log:
            rig.start_fusion_log()
        for a in amps:
            for amp in (abs(a), -abs(a)):
                log(f"Segment {amp:+g}° ...")
                seg = run_segment(rig, amp, log, balance_tol=balance_tol, balance_hold=balance_hold,
                                  manual=manual_center, prompt=prompt)
                if seg is not None:
                    segments.append(seg)
    finally:
        rig.shutdown(fusion_log)
    if len(segments) < MIN_SEGMENTS:
        raise DeviceFault(f"yeterli segment yok: {len(segments)} < {MIN_SEGMENTS}")
    result = _fit(segments)
    _write_outputs(Path(out_dir), segments, result, fusion_log)
    return result


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    target = ap.add_mutually_exclusive_group(required=True)
    target.add_argument("--port", help="seri port, örn. COM8")
    target.add_argument("--fake", action="store_true", help="FakeESP32 ile koş")
    ap.add_argument("--amps", default="3,6", type=str, help="genlikler [derece], örn. 3,6")
    ap.add_argument("--out", default="data/ident/", help="çıktı klasörü")
    ap.add_argument("--src", type=int, choices=(0, 1, 2), help="konum kaynağı (SRC); verilmezse cihazda kalan")
    ap.add_argument("--gains", help="PID kazançları kp,ki,kd (örn. 0.15,0,0.14)")
    ap.add_argument("--slew", type=float, help="servo hız sınırı [°/s] (SLEW)")
    ap.add_argument("--ulim", type=float, help="PID çıkış sınırı [°] (ULIM)")
    ap.add_argument("--tol", type=float, default=TOL_DEFAULT_MM,
                    help="ölü bant [mm] (TOL); varsayılan 0: cihaz açılışı 15 mm bantta dengeleme takılır")
    ap.add_argument("--balance-tol", type=float, default=BALANCE_TOL_MM, help="dengeleme hata eşiği [mm]")
    ap.add_argument("--balance-hold", type=float, default=BALANCE_HOLD_S, help="dengede kalma süresi [s]")
    ap.add_argument("--manual-center", action="store_true",
                    help="otomatik dengeleme yerine her segmentten önce bilyeyi elle ortala (Enter)")
    ap.add_argument("--fusion-log", action="store_true",
                    help="koşu boyunca LOG,1: F satırları ident_<damga>_fusion.csv'ye (segment numarasıyla)")
    args = ap.parse_args(argv)
    try:
        amps = parse_amps(args.amps)
        gains = parse_gains(args.gains) if args.gains else None
        rig = open_rig(port=args.port, fake=args.fake)
    except (ValueError, OSError) as e:
        print(f"Hata: {e}")
        return 2
    try:
        result = run_identification(
            rig, amps, args.out, gains=gains, slew=args.slew, ulim=args.ulim, tol=args.tol,
            src=args.src, balance_tol=args.balance_tol, balance_hold=args.balance_hold,
            manual_center=args.manual_center, fusion_log=args.fusion_log)
    except CalibrationMissing as e:
        print(e)
        return 2
    except DeviceFault as e:
        print(f"Cihaz hatası: {e}")
        return 3
    except ValueError as e:
        print(f"Hata: {e}")
        return 2
    except KeyboardInterrupt:
        rig.send("STOP")
        print("Durduruldu (Ctrl+C): STOP gönderildi.")
        return 130
    finally:
        rig.close()
    print(summary_text(result))
    print(f"Dosyalar: {Path(args.out) / result['csv']}, {Path(args.out) / result['json']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
