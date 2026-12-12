"""tools/validate.py: kapalı çevrim doğrulama (basamak, rampa, sinüs), FakeESP32 ile uçtan uca."""
import json
import math

import pytest

from ballbeam.app_core import CSV_HEADER
from ballbeam.metrics import StepMetrics
from ballbeam.params import BeamParams
from ballbeam.rig import DeviceFault, open_rig
from tools import validate as va

NAN = float("nan")


def test_flagged_metrics_uses_20_percent_of_model_with_floors():
    model = StepMetrics(10.0, 1.0, 3.0, 0.5)
    ok = StepMetrics(11.9, 1.19, 3.5, 0.55)          # hepsi %20 içinde
    assert va.flagged_metrics(model, ok) == []
    bad = StepMetrics(10.0, 1.3, 3.0, 0.5)
    assert va.flagged_metrics(model, bad) == ["rise_time_s"]


def test_flagged_metrics_floors_keep_zero_overshoot_from_flagging_noise():
    model = StepMetrics(0.0, 0.8, 1.5, 0.1)
    real = StepMetrics(0.4, 0.8, 1.5, 0.3)
    assert va.flagged_metrics(model, real) == []
    assert va.flagged_metrics(model, StepMetrics(5.0, 0.8, 1.5, 0.1)) == ["overshoot_pct"]


def test_flagged_metrics_one_sided_nan_is_flagged_both_nan_is_not():
    model = StepMetrics(0.0, 0.8, 1.5, 0.1)
    assert va.flagged_metrics(model, StepMetrics(0.0, 0.8, NAN, 0.1)) == ["settling_time_s"]
    both = StepMetrics(0.0, NAN, NAN, 0.1)
    assert va.flagged_metrics(both, both) == []


def test_tracking_flag_compares_rms_error_with_floor():
    assert va.tracking_flag(model_rms=10.0, real_rms=11.5) is False
    assert va.tracking_flag(model_rms=10.0, real_rms=13.0) is True
    assert va.tracking_flag(model_rms=0.2, real_rms=0.9) is False       # 1 mm tabanı


@pytest.fixture(scope="module")
def matched(tmp_path_factory):
    out = tmp_path_factory.mktemp("val_matched")
    rig = open_rig(fake=True, true_params=BeamParams(), noise_mm=0.0)
    return out, va.run_validation(rig, out)


def test_end_to_end_outputs_per_experiment(matched):
    out, res = matched
    assert set(res["experiments"]) == {"step", "ramp", "sine"}
    for name, exp in res["experiments"].items():
        csv_path = out / exp["csv"]
        assert csv_path.read_text(encoding="utf-8").splitlines()[0] == ",".join(CSV_HEADER)
        assert (out / exp["png"]).stat().st_size > 1000
        assert json.loads((out / exp["json"]).read_text(encoding="utf-8"))
    assert (out / res["summary_json"]).exists()


def test_matched_plant_is_not_flagged(matched):
    _, res = matched
    assert res["model_improvement_needed"] is False
    assert "model iyileştirme gerekli" not in va.summary_text(res)


def test_mismatched_plant_is_flagged_in_summary(tmp_path):
    rig = open_rig(fake=True, true_params=BeamParams(k_s=0.06, tau=0.15), noise_mm=0.0)
    res = va.run_validation(rig, tmp_path)
    assert res["model_improvement_needed"] is True
    text = va.summary_text(res)
    assert "model iyileştirme gerekli" in text
    assert len(text.splitlines()) <= 10


def test_step_experiment_reaches_target_on_fake(matched):
    _, res = matched
    step = res["experiments"]["step"]
    assert step["real"]["steady_state_error_mm"] < 2.0
    assert math.isfinite(step["real"]["settling_time_s"])


def test_missing_calibration_refuses(tmp_path):
    with pytest.raises(va.CalibrationMissing):
        va.run_validation(open_rig(fake=True, nvs={}), tmp_path)


def test_fault_during_experiment_stops_and_skips_it(tmp_path):
    rig = open_rig(fake=True, noise_mm=0.0)
    orig_send = rig.send

    def send(name, *args):
        orig_send(name, *args)
        if name == "SIG" and args[0] == "ramp":
            rig.fake.drop_contact(500)

    rig.send = send
    res = va.run_validation(rig, tmp_path)
    assert res["experiments"]["ramp"]["failed"] is True
    assert "step" in res["experiments"] and "csv" in res["experiments"]["step"]
    assert rig.advance(0.1)[-1].state == "IDLE"


def test_params_file_overrides_model(tmp_path):
    f = tmp_path / "ident.json"
    f.write_text(json.dumps({"k_s": 0.11, "tau_s": 0.08}), encoding="utf-8")
    p = va.load_params(f)
    assert p.k_s == 0.11 and p.tau == 0.08 and p.m == BeamParams().m
    with pytest.raises(ValueError):
        va.load_params(tmp_path / "yok.json")


def test_unreachable_device_raises(tmp_path):
    rig = open_rig(fake=True)
    rig.cfg = lambda timeout_s=2.0: None
    with pytest.raises(DeviceFault):
        va.run_validation(rig, tmp_path)


def test_default_gains_follow_device_source():
    from ballbeam.controller import DEFAULT_GAINS, FUSION_GAINS, TOF_GAINS
    assert va.default_gains_for_src(2) == FUSION_GAINS
    assert va.default_gains_for_src(1) == TOF_GAINS
    assert va.default_gains_for_src(0) == DEFAULT_GAINS


def test_device_gains_equal_reported_model_gains(tmp_path):
    rig = open_rig(fake=True, noise_mm=0.0)
    res = va.run_validation(rig, tmp_path, gains=(0.4, 0.0, 0.25), slew=60.0, ulim=15.0, tol=1.0)
    f = rig.fake
    assert (f._pid.kp, f._pid.ki, f._pid.kd) == (0.4, 0.0, 0.25)
    assert f._pid.u_limit == 15.0 and f._pid.band_mm == 1.0
    summary = json.loads((tmp_path / res["summary_json"]).read_text(encoding="utf-8"))
    assert summary["gains"] == [0.4, 0.0, 0.25]
    assert (summary["slew"], summary["ulim"], summary["tol"]) == (60.0, 15.0, 1.0)


def test_gains_default_from_cfg_src(tmp_path):
    from ballbeam.controller import FUSION_GAINS
    rig = open_rig(fake=True, noise_mm=0.0)
    rig.send("SRC", 2)
    rig.advance(0.1)
    res = va.run_validation(rig, tmp_path, gains=None)
    assert tuple(res["gains"]) == FUSION_GAINS
    assert rig.fake._pid.kd == FUSION_GAINS[2]


def test_cli_defaults_send_app_values(tmp_path, monkeypatch):
    from ballbeam.app_core import SLEW_DEFAULT_DEG_S, TOL_DEFAULT_MM, ULIM_DEFAULT_DEG
    seen = {}

    def fake_run(rig, out, params, **kw):
        seen.update(kw)
        return {"experiments": {}, "model_improvement_needed": False, "summary_json": "x"}

    monkeypatch.setattr(va, "run_validation", fake_run)
    monkeypatch.setattr(va, "summary_text", lambda r: "")
    assert va.main(["--fake", "--out", str(tmp_path)]) == 0
    assert (seen["slew"], seen["ulim"], seen["tol"]) == (SLEW_DEFAULT_DEG_S, ULIM_DEFAULT_DEG, TOL_DEFAULT_MM)
    assert seen["gains"] is None and seen["src"] is None and seen["manual_center"] is False


def test_manual_center_prompts_once_per_experiment(tmp_path):
    rig = open_rig(fake=True, noise_mm=0.0)
    prompts, sent = [], []
    orig = rig.send
    rig.send = lambda name, *a: (sent.append(name), orig(name, *a))[1]
    va.run_validation(rig, tmp_path, manual_center=True,
                      prompt=lambda m: (prompts.append(m), rig.fake.place_ball(0.0)))   # kullanıcı ortalar
    assert len(prompts) == 3 and "Enter" in prompts[0]
    assert sent.count("RUN") == 3 and sent.count("REF") == 3


@pytest.mark.parametrize("argv", [["--gains", "1,2"], ["--gains", "a,b,c"], ["--gains", "1,inf,3"]])
def test_main_rejects_bad_gains_with_exit_2(argv, tmp_path):
    assert va.main(["--fake", "--out", str(tmp_path), *argv]) == 2


def test_manual_center_reprompts_on_stale_position(tmp_path):
    rig = open_rig(fake=True, noise_mm=0.0)
    rig.fake.place_ball(170.0)
    prompts = []

    def prompt(msg):
        prompts.append(msg)
        if len(prompts) == 2:
            rig.fake.place_ball(0.0)
    va.run_validation(rig, tmp_path, manual_center=True, prompt=prompt)
    assert "Konum" in prompts[1]


def test_validation_diagnostics_and_fusion_log(tmp_path):
    rig = open_rig(fake=True)
    sent = []
    orig = rig.send
    rig.send = lambda name, *a: (sent.append((name, *a)), orig(name, *a))[1]
    result = va.run_validation(rig, tmp_path, src=2, fusion_log=True)
    assert sent.index(("LOG", 1)) < sent.index(("LOG", 0))
    doc = json.loads((tmp_path / result["summary_json"]).read_text(encoding="utf-8"))
    for e in doc["experiments"].values():
        assert e["jumps_50mm"] == 0 and 0.0 <= e["wire_accept_ratio"] <= 1.0
    import csv
    with open(tmp_path / doc["fusion_csv"], encoding="utf-8", newline="") as f:
        rows = list(csv.reader(f))
    assert rows[0][0] == "experiment" and {r[0] for r in rows[1:]} == {"step", "ramp", "sine"}


def test_manual_center_rejected_run_skips_experiment_with_message(tmp_path):
    rig = open_rig(fake=True, noise_mm=0.0)
    rig.fake._commands["RUN"] = lambda args: "busy"
    logs = []
    with pytest.raises(DeviceFault, match="hiçbir deney"):
        va.run_validation(rig, tmp_path, manual_center=True, log=logs.append,
                          prompt=lambda m: rig.fake.place_ball(0.0))
    assert any("atlandı" in m and "RUN" in m and "busy" in m for m in logs)


def test_manual_center_settles_under_run_before_sig(tmp_path):
    rig = open_rig(fake=True, noise_mm=0.0)
    sent = []
    orig = rig.send
    rig.send = lambda name, *a: (sent.append(name), orig(name, *a))[1]
    va.run_validation(rig, tmp_path, manual_center=True, prompt=lambda m: rig.fake.place_ball(0.0))
    assert sent.count("RUN") == 3 and sent.count("SIG") == 3
    assert va.MANUAL_SETTLE_HOLD_S == 1.0
