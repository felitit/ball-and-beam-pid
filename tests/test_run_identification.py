"""tools/run_identification.py: FakeESP32 ile uçtan uca (donanım yok)."""
import csv
import json

import pytest

from ballbeam.rig import DeviceFault, Rig, open_rig
from tools import run_identification as ri

FAKE_K_S = 0.14   # FakeESP32 varsayılan gerçek plantı


def test_end_to_end_fake_recovers_k_s_within_10_percent(tmp_path):
    rig = open_rig(fake=True)
    result = ri.run_identification(rig, amps=(3.0, 6.0), out_dir=tmp_path)
    assert result["k_s"] == pytest.approx(FAKE_K_S, rel=0.10)
    assert result["tau_s"] == pytest.approx(0.09, rel=0.35)  # servo hız sınırı 120°/s (2026-12-02; 300°/s'de ~0,06)
    assert result["warnings"] == []
    assert result["segments_used"] == 4
    csv_path = tmp_path / result["csv"]
    json_path = tmp_path / result["json"]
    assert json.loads(json_path.read_text(encoding="utf-8"))["k_s"] == result["k_s"]
    with open(csv_path, encoding="utf-8", newline="") as f:
        rows = list(csv.reader(f))
    assert rows[0] == ["t_s", "ang_deg", "pos_mm", "state", "segment"]
    assert {r[3] for r in rows[1:]} == {"OPEN"}
    assert {r[4] for r in rows[1:]} == {"1", "2", "3", "4"}
    assert {float(r[1]) for r in rows[1:]} == {0.0, 3.0, -3.0, 6.0, -6.0}
    rig.advance(0.1)
    assert rig.advance(0.1)[-1].state == "IDLE"        # iş bitince cihaz durdurulmuş


def test_summary_is_turkish_and_compares_with_model(tmp_path):
    rig = open_rig(fake=True)
    result = ri.run_identification(rig, amps=(3.0,), out_dir=tmp_path)
    text = ri.summary_text(result)
    assert "6,15" in text and "0,15" in text           # model K_b ve geometrik k_s
    assert "k_s" in text and "tau" in text
    assert len(text.splitlines()) <= 10


def test_missing_calibration_stops_before_any_motion(tmp_path):
    rig = open_rig(fake=True, nvs={})
    with pytest.raises(ri.CalibrationMissing, match="[Kk]alibrasyon"):
        ri.run_identification(rig, amps=(3.0,), out_dir=tmp_path)
    assert rig.advance(0.1)[-1].state == "IDLE"
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("amps", [(), (0.0,), (21.0,), (float("nan"),)])
def test_bad_amplitudes_rejected(tmp_path, amps):
    with pytest.raises(ValueError):
        ri.run_identification(open_rig(fake=True), amps=amps, out_dir=tmp_path)


def test_parse_amps():
    assert ri.parse_amps("3,6") == (3.0, 6.0)
    with pytest.raises(ValueError):
        ri.parse_amps("3,abc")


class _DropAfterStep(Rig):
    """ANG,+a gönderilince tel teması uzun süre kopar: segment ortasında FAULT_NOBALL."""

    def send(self, name, *args):
        super().send(name, *args)
        if name == "ANG" and args and args[0] != 0.0 and self.fake is not None:
            self.fake.drop_contact(500)


def test_fault_inside_segment_stops_and_discards_segment():
    rig = open_rig(fake=True, tof_wall_mm=None)   # tel kopma köprüsü doğrusal ToF kullanır
    rig.__class__ = _DropAfterStep
    assert ri.run_segment(rig, 3.0) is None
    assert rig.advance(0.1)[-1].state == "IDLE"


def test_fault_while_balancing_aborts_with_stop():
    rig = open_rig(fake=True)
    rig.fake.drop_contact(1000)
    with pytest.raises(DeviceFault):
        ri.run_segment(rig, 3.0)
    assert rig.advance(0.1)[-1].state == "IDLE"


def test_segment_starts_balanced_and_returns_ang_command_samples():
    rig = open_rig(fake=True)
    seg = ri.run_segment(rig, 6.0)
    assert seg is not None
    assert abs(seg.pos_mm[0]) < 5.0
    assert seg.ang_deg[0] == 0.0 and seg.ang_deg.max() == 6.0 and seg.ang_deg.min() == -6.0
    assert seg.pos_mm.max() > 100.0          # bilye gerçekten yürüdü (hız sınırı ±6'da da)


def test_angle_limit_is_20_degrees():
    assert ri.ANG_LIMIT_DEG == 20.0
    ri._check_amps((10.0, 14.0))
    with pytest.raises(ValueError):
        ri._check_amps((21.0,))


def test_parse_gains_validates_three_finite_numbers():
    assert ri.parse_gains("0.15,0,0.14") == (0.15, 0.0, 0.14)
    for bad in ("1,2", "1,2,x", "1,nan,3", "1,2,3,4"):
        with pytest.raises(ValueError):
            ri.parse_gains(bad)


@pytest.mark.parametrize("argv", [["--gains", "1,2"], ["--gains", "a,b,c"], ["--amps", "x"]])
def test_main_rejects_bad_options_with_exit_2(argv, tmp_path):
    assert ri.main(["--fake", "--out", str(tmp_path), *argv]) == 2


def test_run_identification_configures_device_before_experiment(tmp_path):
    rig = open_rig(fake=True)
    ri.run_identification(rig, amps=(3.0,), out_dir=tmp_path, src=2, gains=(0.15, 0.0, 0.14),
                          slew=45.0, ulim=13.0, tol=0.0)
    f = rig.fake
    assert f._src == 2 and f._pid.u_limit == 13.0 and f._pid.kd == 0.14


def test_manual_center_prompts_before_each_segment_and_skips_balance(tmp_path):
    rig = open_rig(fake=True)
    prompts, sent = [], []
    orig = rig.send
    rig.send = lambda name, *a: (sent.append(name), orig(name, *a))[1]
    ri.run_identification(rig, amps=(3.0,), out_dir=tmp_path, manual_center=True,
                          prompt=lambda msg: (prompts.append(msg), rig.fake.place_ball(0.0)))  # kullanıcı ortalar
    assert len(prompts) == 2 and "Enter" in prompts[0]
    assert "REF" not in sent and "RUN" not in sent
    assert sent.count("ANG") >= 4


def test_balance_options_reach_balance(tmp_path, monkeypatch):
    rig = open_rig(fake=True)
    calls = []
    orig = rig.balance
    rig.balance = lambda ref=0.0, **kw: (calls.append(kw), orig(ref, **kw))[1]
    ri.run_segment(rig, 3.0, balance_tol=12.0, balance_hold=0.5)
    assert calls == [{"tol_mm": 12.0, "hold_s": 0.5}]


def test_rejected_ang_discards_segment_with_clear_message():
    rig = open_rig(fake=True)
    logs: list[str] = []
    assert ri.run_segment(rig, 25.0, logs.append) is None     # fake ±20 dışını E,range ile reddeder
    assert any("ANG,25" in m and "reddetti" in m and "range" in m for m in logs)
    assert rig.advance(0.1)[-1].state == "IDLE"               # STOP gönderildi


def _stale_then_centered_prompt(rig, stale_mm=170.0, fix_on=2):
    """Bilye ilk Enter'da hâlâ uçta (bayat/yanlış); `fix_on`. Enter'da ortada."""
    rig.fake.place_ball(stale_mm)
    prompts: list[str] = []

    def prompt(msg):
        prompts.append(msg)
        if len(prompts) == fix_on:
            rig.fake.place_ball(0.0)
    return prompts, prompt


def test_manual_center_reprompts_when_position_is_not_centered():
    rig = open_rig(fake=True, noise_mm=0.0)
    prompts, prompt = _stale_then_centered_prompt(rig)
    ri.manual_center(rig, prompt)
    assert len(prompts) == 2
    assert "Konum" in prompts[1] and "170" in prompts[1] and "mm" in prompts[1]


def test_manual_center_gives_up_after_five_attempts():
    rig = open_rig(fake=True, noise_mm=0.0)
    prompts, prompt = _stale_then_centered_prompt(rig, fix_on=99)
    with pytest.raises(DeviceFault, match="ortalanamadı"):
        ri.manual_center(rig, prompt)
    assert len(prompts) == ri.CENTER_MAX_TRIES == 5


def test_diagnostics_in_json_without_fusion_log(tmp_path):
    rig = open_rig(fake=True)
    result = ri.run_identification(rig, amps=(3.0,), out_dir=tmp_path)
    diag = json.loads((tmp_path / result["json"]).read_text(encoding="utf-8"))["segments_diag"]
    assert len(diag) == 2
    assert all(d["samples"] > 50 and d["jumps_50mm"] == 0 for d in diag)
    assert all(d["wire_accept_ratio"] is None and d["adc_valid_ratio"] is None for d in diag)
    assert "sıçrama" in ri.summary_text(result)


def test_fusion_log_writes_csv_per_segment_and_closes_with_log_0(tmp_path):
    rig = open_rig(fake=True)
    sent = []
    orig = rig.send
    rig.send = lambda name, *a: (sent.append((name, *a)), orig(name, *a))[1]
    result = ri.run_identification(rig, amps=(3.0,), out_dir=tmp_path, src=2, fusion_log=True)
    assert sent.index(("LOG", 1)) < sent.index(("LOG", 0))
    with open(tmp_path / result["fusion_csv"], encoding="utf-8", newline="") as f:
        rows = list(csv.reader(f))
    assert rows[0] == ["segment", "t_ms", "adc", "tof_mm", "x_hat", "v_hat", "u_deg", "used"]
    assert {r[0] for r in rows[1:]} == {"1", "2"}
    assert result["segments_diag"][0]["wire_accept_ratio"] is not None
    assert 0.0 <= result["segments_diag"][0]["adc_valid_ratio"] <= 1.0


def test_finally_sends_log_0_even_if_stop_raises(tmp_path):
    rig = open_rig(fake=True, noise_mm=0.0)
    sent = []
    orig = rig.send

    def send(name, *a):
        sent.append(name)
        if name == "STOP" and "LOG" in sent:
            raise OSError("port koptu")
        orig(name, *a)

    rig.send = send
    try:
        ri.run_identification(rig, (4.0,), tmp_path, fusion_log=True, log=lambda m: None)
    except DeviceFault:
        pass                       # segment sayısı yetmeyebilir; önemli olan kapanış
    assert sent.count("LOG") == 2 and sent[-1] == "LOG"
