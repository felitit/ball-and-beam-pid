"""Model doğrulama (T16b): kimlik tespitinde kullanılmamış kapalı çevrim deneyleri.

Üç deney: basamak (SIG step 50), rampa (20 mm/s, 60 mm), sinüs (40 mm, 0,2 Hz). Her deneyden önce
bilye REF 0 + RUN ile ortada dengelenir. Gerçek kayıt ve aynı girişle simüle edilen model CSV'ye
(app_core.save_csv biçimi), PNG ve JSON'a yazılır. Basamak raporu report.build_report ile üretilir.
Gerçek - model farkı modelin %20'sinden büyükse özette "model iyileştirme gerekli" işareti çıkar
(docs/arge/model.md bölüm 8). Küçük sayısal farklar işaret üretmesin diye metrik başına mutlak fark tabanı var.

Çalıştırma (depo kökünden):
    python tools/validate.py --port COM8 --params data/ident/ident_<tarih>.json --out data/validate/
    python tools/validate.py --port COM8 --src 2 --gains 0.15,0,0.14 --slew 45 --ulim 13 --tol 0
    python tools/validate.py --port COM8 --manual-center     # bilyeyi her deneyden önce elle ortala
    python tools/validate.py --port COM8 --src 2 --fusion-log   # F satırlarını da kaydet
    python tools/validate.py --fake
Kalibrasyon yoksa hiç hareket etmeden çıkar. FAULT_* -> STOP ve o deney atlanır.
"""

import argparse
import json
import math
import sys
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path

import numpy as np
from matplotlib.figure import Figure

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ballbeam.app_core import (  # noqa: E402
    SLEW_DEFAULT_DEG_S, TOL_DEFAULT_MM, ULIM_DEFAULT_DEG, DataBuffer, ModelOverlay, load_csv, save_csv)
from ballbeam.controller import DEFAULT_GAINS, FUSION_GAINS, TOF_GAINS  # noqa: E402
from ballbeam.metrics import StepMetrics  # noqa: E402
from ballbeam.params import BeamParams  # noqa: E402
from ballbeam.report import build_report  # noqa: E402
from ballbeam.rig import (  # noqa: E402
    BALANCE_HOLD_S, BALANCE_TOL_MM, JUMP_MM, STEP_S, DeviceFault, Rig, count_jumps, fusion_ratios, open_rig,
    write_fusion_csv)
from ballbeam.signals import make_signal  # noqa: E402
from tools.run_identification import CalibrationMissing, parse_gains  # noqa: E402
from tools.run_identification import manual_center as center_by_hand  # noqa: E402

REL_TOL = 0.20
# Mutlak fark tabanları: model değeri ~0 iken (örn. %0 aşım) ölçüm gürültüsü işaret üretmesin;
# eşik = max(%20·|model|, taban).
FLOORS = {"overshoot_pct": 1.0, "rise_time_s": 0.05, "settling_time_s": 0.1,
          "steady_state_error_mm": 0.5}
TRACK_FLOOR_MM = 1.0
JUMP_KEY = f"jumps_{JUMP_MM:g}mm"
MANUAL_SETTLE_HOLD_S = 1.0  # --manual-center: bilye bırakıldıktan sonra RUN altında yerleşme süresi
REF_MARGIN_MM = 20.0        # fake_esp32.REF_MARGIN_MM ile aynı hedef sınırı


@dataclass(frozen=True)
class Experiment:
    name: str
    sig: tuple          # (ad, genlik mm, param, ofset mm)
    duration_s: float


EXPERIMENTS = (
    Experiment("step", ("step", 50.0, 0.0, 0.0), 8.0),
    Experiment("ramp", ("ramp", 60.0, 20.0, 0.0), 8.0),
    Experiment("sine", ("sine", 40.0, 0.2, 0.0), 10.0),
)


def flagged_metrics(model: StepMetrics, real: StepMetrics) -> list[str]:
    """|gerçek - model| > %20·|model| (tabanlı) olan metrik adları; tek taraflı nan işaretlenir."""
    out = []
    for name, floor in FLOORS.items():
        m, r = getattr(model, name), getattr(real, name)
        if math.isnan(m) and math.isnan(r):
            continue
        if math.isnan(m) or math.isnan(r) or abs(r - m) > max(REL_TOL * abs(m), floor):
            out.append(name)
    return out


def tracking_flag(model_rms: float, real_rms: float) -> bool:
    return abs(real_rms - model_rms) > max(REL_TOL * model_rms, TRACK_FLOOR_MM)


def load_params(path) -> BeamParams:
    """run_identification JSON'undan (k_s, tau_s) model parametreleri."""
    try:
        doc = json.loads(Path(path).read_text(encoding="utf-8"))
        return replace(BeamParams(), k_s=float(doc["k_s"]), tau=float(doc["tau_s"]))
    except (OSError, KeyError, TypeError, ValueError) as e:
        raise ValueError(f"kimlik tespiti JSON'u okunamadı ({path}): {e}") from None


def _record(rig: Rig, duration_s: float) -> DataBuffer:
    buf = DataBuffer(maxlen=int(duration_s * 200) + 100)
    t0: int | None = None
    for _ in range(round(duration_s / STEP_S) * 3 + 40):
        for tel in rig.advance(STEP_S):
            rig.check_fault(tel)
            if tel.state != "RUN":
                continue
            t0 = tel.t_ms if t0 is None else t0
            buf.append(tel, 0)
        if t0 is not None and buf.last is not None and buf.last.t_ms - t0 >= duration_s * 1000:
            return buf
    raise DeviceFault("telemetri kesildi")


def _metrics_from_json(d: dict) -> StepMetrics:
    return StepMetrics(*(math.nan if d[k] is None else d[k] for k in FLOORS))


def _tracking_report(csv_path: Path, out_dir: Path, exp: Experiment) -> dict:
    d = load_csv(csv_path)
    ref, pos, model = d["ref_mm"], d["pos_mm"], d["model_mm"]
    rms_real = float(np.sqrt(np.mean((pos - ref) ** 2)))
    rms_model = float(np.sqrt(np.mean((model - ref) ** 2)))
    stem = csv_path.stem + "_report"
    fig = Figure(figsize=(9, 5), dpi=100)
    ax = fig.add_subplot()
    ax.plot(d["t_s"], ref, color="0.5", linestyle="--", label="Hedef")
    ax.plot(d["t_s"], pos, color="tab:blue", label="Gerçek")
    ax.plot(d["t_s"], model, color="tab:orange", label="Model")
    ax.set_xlabel("Zaman (s)")
    ax.set_ylabel("Konum (mm)")
    ax.set_title(f"Gerçek ve model: {exp.name}")
    ax.grid(True, alpha=0.3)
    ax.legend(loc="best")
    fig.tight_layout()
    fig.savefig(out_dir / f"{stem}.png")
    doc = {"experiment": exp.name, "rms_error_real_mm": rms_real, "rms_error_model_mm": rms_model}
    (out_dir / f"{stem}.json").write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    return {"png": f"{stem}.png", "json": f"{stem}.json", "rms_real_mm": rms_real,
            "rms_model_mm": rms_model, "flag": tracking_flag(rms_model, rms_real)}


def _step_report(csv_path: Path, out_dir: Path, params: BeamParams, gains) -> dict:
    build_report(str(csv_path), params, gains, str(out_dir))
    stem = csv_path.stem + "_report"
    doc = json.loads((out_dir / f"{stem}.json").read_text(encoding="utf-8"))
    real, model = _metrics_from_json(doc["real"]), _metrics_from_json(doc["model"])
    flagged = flagged_metrics(model, real)
    return {"png": f"{stem}.png", "json": f"{stem}.json", "real": doc["real"],
            "model": doc["model"], "flagged": flagged, "flag": bool(flagged)}


def default_gains_for_src(src: int) -> tuple[float, float, float]:
    """Cihazın konum kaynağına uygun uygulama kazançları (2 füzyon, 1 ToF, 0 tel)."""
    return {2: FUSION_GAINS, 1: TOF_GAINS}.get(src, DEFAULT_GAINS)


def _run_one(rig: Rig, exp: Experiment, out_dir: Path, stem: str, params, gains, *,
             balance_tol: float = BALANCE_TOL_MM, balance_hold: float = BALANCE_HOLD_S,
             manual_center: bool = False, prompt=input) -> dict:
    if manual_center:
        center_by_hand(rig, prompt)
        rig.send_checked("REF", 0.0)
        rig.send_checked("RUN")
        rig.settle(0.0, tol_mm=balance_tol,
                   hold_s=MANUAL_SETTLE_HOLD_S if balance_hold == BALANCE_HOLD_S else balance_hold)
    else:
        rig.balance(0.0, tol_mm=balance_tol, hold_s=balance_hold)
    rig.send_checked("SIG", *exp.sig)
    buf = _record(rig, exp.duration_s)
    rig.send("STOP")
    name, amp, param, offset = exp.sig
    limit = params.L / 2.0 * 1000.0 - REF_MARGIN_MM
    a = buf.arrays()
    model = ModelOverlay(params).predict(make_signal(name, amp, param, offset, limit), gains,
                                         float(a["pos"][0]), float(a["t_s"][-1]))
    csv_path = out_dir / f"{stem}.csv"
    save_csv(csv_path, buf, model)
    report = (_step_report(csv_path, out_dir, params, gains) if exp.name == "step"
              else _tracking_report(csv_path, out_dir, exp))
    return {"csv": csv_path.name, "failed": False, JUMP_KEY: count_jumps(a["pos"]), **report}


def summary_text(result: dict) -> str:
    lines = ["Doğrulama (gerçek - model):"]
    for name, e in result["experiments"].items():
        if e["failed"]:
            lines.append(f"  {name}: ATLANDI ({e['reason']})")
        elif name == "step":
            r = e["real"]
            lines.append(f"  step: aşım %{_n(r['overshoot_pct'], 1)}, yerleşme {_n(r['settling_time_s'], 2)} s"
                         + (f"  [fark: {', '.join(e['flagged'])}]" if e["flag"] else ""))
        else:
            lines.append(f"  {name}: izleme rms gerçek {_n(e['rms_real_mm'], 1)} mm, "
                         f"model {_n(e['rms_model_mm'], 1)} mm" + ("  [fark büyük]" if e["flag"] else ""))
    diag = [f"{n} sıçrama {e[JUMP_KEY]}" + (f", tel kabul %{_n(e['wire_accept_ratio'] * 100, 0)}"
                                           if e.get("wire_accept_ratio") is not None else "")
            for n, e in result["experiments"].items() if not e["failed"]]
    lines.append(f"Tanı (>{JUMP_MM:g} mm sıçrama): " + "; ".join(diag))
    lines.append("SONUÇ: model iyileştirme gerekli (fark > %20)." if result["model_improvement_needed"]
                 else "SONUÇ: model, doğrulama deneylerinde %20 içinde.")
    return "\n".join(lines)


def _n(x, digits: int) -> str:
    return "—" if x is None else f"{x:.{digits}f}".replace(".", ",")


def run_validation(rig: Rig, out_dir, params: BeamParams | None = None,
                   gains: tuple[float, float, float] | None = None, log=print, *,
                   slew: float | None = None, ulim: float | None = None,
                   tol: float | None = None, src: int | None = None,
                   balance_tol: float = BALANCE_TOL_MM, balance_hold: float = BALANCE_HOLD_S,
                   manual_center: bool = False, prompt=input, fusion_log: bool = False) -> dict:
    """`gains=None`: cihazın (ya da `src`'nin) kaynağına göre uygulama kazançları. Cihaza giden
    gains/slew/ulim/tol/src ile modele verilen gains aynıdır; özet JSON'a yazılır. `slew/ulim/tol/src`
    None ise cihaza gönderilmez (CLI varsayılanları uygulama değerleridir)."""
    params = params or BeamParams()
    cfg = rig.cfg()
    if cfg is None:
        raise DeviceFault("cihaz CFG yanıtı vermedi (bağlantı/firmware v2 kontrol edin)")
    if not cfg.cal_ok:
        raise CalibrationMissing(
            "Kalibrasyon yok: cihazda kalibrasyon kayıtlı değil. Önce tampon kalibrasyonunu "
            "yapıp kaydedin; sonra tekrar çalıştırın.")
    gains = tuple(gains) if gains is not None else default_gains_for_src(cfg.src if src is None else src)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    results: dict[str, dict] = {}
    fusion_groups: list[tuple[str, list]] = []
    try:
        rig.configure(gains=gains, slew=slew, ulim=ulim, tol=tol, src=src)
        if fusion_log:
            rig.start_fusion_log()
        for exp in EXPERIMENTS:
            log(f"Deney: {exp.name} ...")
            fusion_start = len(rig.fusion)
            try:
                results[exp.name] = _run_one(rig, exp, out, f"validate_{stamp}_{exp.name}", params, gains,
                                           balance_tol=balance_tol, balance_hold=balance_hold,
                                           manual_center=manual_center, prompt=prompt)
                fusion = rig.fusion[fusion_start:]
                fusion_groups.append((exp.name, fusion))
                results[exp.name]["wire_accept_ratio"], results[exp.name]["adc_valid_ratio"] = fusion_ratios(fusion)
            except DeviceFault as e:
                log(f"  atlandı: {e}")
                rig.send("STOP")
                results[exp.name] = {"failed": True, "flag": False, "reason": str(e)}
    finally:
        rig.shutdown(fusion_log)
    if all(e["failed"] for e in results.values()):
        raise DeviceFault("hiçbir deney tamamlanamadı")
    result = {"experiments": results, "params": {"k_s": params.k_s, "tau_s": params.tau},
              "gains": list(gains), "slew": slew, "ulim": ulim, "tol": tol,
              "src": cfg.src if src is None else src, "model_improvement_needed": any(e["flag"] for e in results.values()),
              "summary_json": f"validate_{stamp}_summary.json"}
    if fusion_log:
        result["fusion_csv"] = f"validate_{stamp}_fusion.csv"
        write_fusion_csv(out / result["fusion_csv"], "experiment", fusion_groups)
    (out / result["summary_json"]).write_text(
        json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
    return result


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    target = ap.add_mutually_exclusive_group(required=True)
    target.add_argument("--port", help="seri port, örn. COM8")
    target.add_argument("--fake", action="store_true", help="FakeESP32 ile koş")
    ap.add_argument("--out", default="data/validate/", help="çıktı klasörü")
    ap.add_argument("--params", help="run_identification JSON'u (model k_s, tau); yoksa model varsayılanı")
    ap.add_argument("--src", type=int, choices=(0, 1, 2), help="konum kaynağı (SRC); verilmezse cihazda kalan")
    ap.add_argument("--gains", help="PID kazançları kp,ki,kd; verilmezse kaynağa göre (2 füzyon, 1 ToF, 0 tel)")
    ap.add_argument("--slew", type=float, default=SLEW_DEFAULT_DEG_S, help="servo hız sınırı [°/s]")
    ap.add_argument("--ulim", type=float, default=ULIM_DEFAULT_DEG, help="PID çıkış sınırı [°]")
    ap.add_argument("--tol", type=float, default=TOL_DEFAULT_MM, help="ölü bant [mm]")
    ap.add_argument("--balance-tol", type=float, default=BALANCE_TOL_MM, help="dengeleme hata eşiği [mm]")
    ap.add_argument("--balance-hold", type=float, default=BALANCE_HOLD_S, help="dengede kalma süresi [s]")
    ap.add_argument("--manual-center", action="store_true",
                    help="otomatik dengeleme yerine her deneyden önce bilyeyi elle ortala (Enter)")
    ap.add_argument("--fusion-log", action="store_true",
                    help="koşu boyunca LOG,1: F satırları validate_<damga>_fusion.csv'ye (deney adıyla)")
    args = ap.parse_args(argv)
    try:
        gains = parse_gains(args.gains) if args.gains else None
        params = load_params(args.params) if args.params else BeamParams()
        rig = open_rig(port=args.port, fake=args.fake)
    except (ValueError, OSError) as e:
        print(f"Hata: {e}")
        return 2
    try:
        result = run_validation(
            rig, args.out, params, gains=gains, slew=args.slew, ulim=args.ulim, tol=args.tol, src=args.src,
            balance_tol=args.balance_tol, balance_hold=args.balance_hold, manual_center=args.manual_center,
            fusion_log=args.fusion_log)
    except CalibrationMissing as e:
        print(e)
        return 2
    except DeviceFault as e:
        print(f"Cihaz hatası: {e}")
        return 3
    except KeyboardInterrupt:
        rig.send("STOP")
        print("Durduruldu (Ctrl+C): STOP gönderildi.")
        return 130
    finally:
        rig.close()
    print(summary_text(result))
    print(f"Özet: {Path(args.out) / result['summary_json']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
