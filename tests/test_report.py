import json
import math

import numpy as np
import pytest

from ballbeam.app_core import DataBuffer, ModelOverlay, save_csv
from ballbeam.controller import DEFAULT_GAINS
from ballbeam.fake_esp32 import FakeESP32
from ballbeam.link import LoopbackLink
from ballbeam.metrics import step_metrics
from ballbeam.params import BeamParams, band_mm
from ballbeam.protocol import Telemetry, parse_line
from ballbeam.report import build_report
from ballbeam.sim import simulate_closed_loop

MODEL = BeamParams()
KEYS = {"overshoot_pct", "rise_time_s", "settling_time_s", "steady_state_error_mm"}
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


def record_step(ref_mm=50.0, seconds=8.0, seed=0, noise_mm=0.4) -> DataBuffer:
    """Sahte cihazda RUN + REF basamağı; telemetri DataBuffer'a kaydedilir."""
    dev, pc = LoopbackLink.pair()
    fake = FakeESP32(dev, seed=seed, noise_mm=noise_mm)
    pc.write(f"REF,{ref_mm}\nRUN\n")
    fake.run_for(seconds)
    buf = DataBuffer()
    for m in map(parse_line, pc.read_lines()):
        if isinstance(m, Telemetry):
            buf.append(m, 0)
    return buf


@pytest.fixture(scope="module")
def step_buf():
    return record_step()


@pytest.fixture
def csv_no_model(tmp_path, step_buf):
    path = tmp_path / "step.csv"
    save_csv(path, step_buf, None)
    return path


def test_report_writes_png_and_json(tmp_path, csv_no_model):
    out = tmp_path / "out"
    res = build_report(str(csv_no_model), MODEL, DEFAULT_GAINS, str(out))
    assert set(res) == KEYS
    assert all(isinstance(v, float) for v in res.values())
    pngs, jsons = list(out.glob("*.png")), list(out.glob("*.json"))
    assert len(pngs) == 1 and len(jsons) == 1


def test_png_is_real_image(tmp_path, csv_no_model):
    out = tmp_path / "out"
    build_report(str(csv_no_model), MODEL, DEFAULT_GAINS, str(out))
    data = next(out.glob("*.png")).read_bytes()
    assert data.startswith(PNG_MAGIC)
    assert len(data) > 1024
    assert data[12:16] == b"IHDR"
    assert (int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")) == (900, 500)


def test_json_consistent_with_return(tmp_path, csv_no_model):
    out = tmp_path / "out"
    res = build_report(str(csv_no_model), MODEL, DEFAULT_GAINS, str(out))
    doc = json.loads(next(out.glob("*.json")).read_text(encoding="utf-8"))
    assert set(doc["model"]) == KEYS and set(doc["real"]) == KEYS and set(doc["diff"]) == KEYS
    for k in KEYS:
        assert doc["diff"][k] == pytest.approx(res[k])
        assert doc["diff"][k] == pytest.approx(doc["real"][k] - doc["model"][k])
    assert doc["band_mm"] == pytest.approx(10.0)  # kiriş boyunun %2'si (500 mm)
    assert doc["initial_mm"] == pytest.approx(0.0, abs=2.0)
    assert doc["final_mm"] == pytest.approx(50.0)
    assert list(doc["gains"]) == list(DEFAULT_GAINS)


def test_values_are_plausible(csv_no_model, tmp_path):
    """Sahte cihazın gerçek plantı modelden farklı, ama ikisi de yakınsar: fark sonlu."""
    res = build_report(str(csv_no_model), MODEL, DEFAULT_GAINS, str(tmp_path))
    for k in ("overshoot_pct", "steady_state_error_mm"):
        assert math.isfinite(res[k])
    assert abs(res["steady_state_error_mm"]) < 5.0


def test_creates_missing_out_dir(tmp_path, csv_no_model):
    out = tmp_path / "a" / "b" / "c"
    assert not out.exists()
    build_report(str(csv_no_model), MODEL, DEFAULT_GAINS, str(out))
    assert out.is_dir() and any(out.glob("*.png"))


def test_uses_model_column_when_present(tmp_path, step_buf):
    """CSV'de model_mm doluysa o eğri kullanılır (burada modelin kazançları bilerek farklı)."""
    other = (2.0, 0.0, 0.3)
    sim = ModelOverlay(MODEL).predict(lambda t: 50.0, other, 0.0, 8.0)
    path = tmp_path / "with_model.csv"
    save_csv(path, step_buf, sim)
    from_csv = build_report(str(path), MODEL, DEFAULT_GAINS, str(tmp_path / "o1"))
    plain = tmp_path / "plain.csv"
    save_csv(plain, step_buf, None)
    resimulated = build_report(str(plain), MODEL, DEFAULT_GAINS, str(tmp_path / "o2"))
    assert from_csv != resimulated
    doc = json.loads((tmp_path / "o1" / "with_model_report.json").read_text(encoding="utf-8"))
    assert doc["model_source"] == "csv"
    assert doc["gains"] is None          # model bu kazançlarla üretilmedi: yanıltıcı değer yazılmaz
    doc2 = json.loads((tmp_path / "o2" / "plain_report.json").read_text(encoding="utf-8"))
    assert doc2["model_source"] == "simulation" and doc2["gains"] == list(DEFAULT_GAINS)


def test_model_resimulated_from_csv_ref(tmp_path, step_buf):
    """model_mm boşsa model, CSV'deki hedef ve verilen kazançlarla üretilir."""
    path = tmp_path / "step.csv"
    save_csv(path, step_buf, None)
    sim = ModelOverlay(MODEL).predict(lambda t: 50.0, DEFAULT_GAINS, 0.0, 8.0)
    path2 = tmp_path / "with_model.csv"
    save_csv(path2, step_buf, sim)
    a = build_report(str(path), MODEL, DEFAULT_GAINS, str(tmp_path / "o1"))
    b = build_report(str(path2), MODEL, DEFAULT_GAINS, str(tmp_path / "o2"))
    # x0 = ilk ölçüm (gürültülü) olduğundan eşleşme yaklaşık
    for k in KEYS:
        if math.isfinite(a[k]) and math.isfinite(b[k]):
            assert a[k] == pytest.approx(b[k], abs=1.0, rel=0.1)


def test_empty_csv_raises_value_error(tmp_path):
    p = tmp_path / "empty.csv"
    p.write_text("", encoding="utf-8")
    with pytest.raises(ValueError):
        build_report(str(p), MODEL, DEFAULT_GAINS, str(tmp_path / "o"))


def test_header_only_csv_raises_value_error(tmp_path):
    p = tmp_path / "hdr.csv"
    p.write_text("t_s,ref_mm,pos_mm,u_deg,model_mm\n", encoding="utf-8")
    with pytest.raises(ValueError, match="örnek"):
        build_report(str(p), MODEL, DEFAULT_GAINS, str(tmp_path / "o"))


def test_corrupt_csv_raises_value_error(tmp_path):
    p = tmp_path / "bad.csv"
    p.write_text("t_s,ref_mm,pos_mm,u_deg,model_mm\n0.0,1.0,abc,0.0,\n", encoding="utf-8")
    with pytest.raises(ValueError):
        build_report(str(p), MODEL, DEFAULT_GAINS, str(tmp_path / "o"))


def record_padded_step(idle_s=2.0, ref_mm=50.0, seconds=8.0) -> DataBuffer:
    """GUI gibi: bağlanınca telemetri akar (IDLE, hedef 0), basamak ortada gelir."""
    dev, pc = LoopbackLink.pair()
    fake = FakeESP32(dev, noise_mm=0.0)
    fake.run_for(idle_s)
    pc.write(f"REF,{ref_mm}\nRUN\n")
    fake.run_for(seconds)
    buf = DataBuffer()
    for m in map(parse_line, pc.read_lines()):
        if isinstance(m, Telemetry):
            buf.append(m, 0)
    return buf


def test_pre_step_idle_data_is_trimmed(tmp_path):
    """Basamaktan önceki bekleme verisi süreleri şişirmemeli (yerleşme süresi basamaktan ölçülür)."""
    plain, padded = tmp_path / "plain.csv", tmp_path / "padded.csv"
    save_csv(plain, record_padded_step(idle_s=0.0), None)
    save_csv(padded, record_padded_step(idle_s=2.0), None)
    build_report(str(plain), MODEL, DEFAULT_GAINS, str(tmp_path / "o1"))
    build_report(str(padded), MODEL, DEFAULT_GAINS, str(tmp_path / "o2"))
    d1 = json.loads((tmp_path / "o1" / "plain_report.json").read_text(encoding="utf-8"))
    d2 = json.loads((tmp_path / "o2" / "padded_report.json").read_text(encoding="utf-8"))
    assert d2["t_step_s"] == pytest.approx(2.0, abs=1e-9)   # tam basamak örneği (off-by-one yok)
    assert d2["initial_mm"] == pytest.approx(0.0, abs=0.5)
    for who in ("model", "real"):
        assert d2[who]["settling_time_s"] == pytest.approx(d1[who]["settling_time_s"], abs=0.1)
        assert d2[who]["rise_time_s"] == pytest.approx(d1[who]["rise_time_s"], abs=0.1)


def record_cmds(cmds: str, seconds: float, noise_mm=0.4, seed=0) -> DataBuffer:
    dev, pc = LoopbackLink.pair()
    fake = FakeESP32(dev, seed=seed, noise_mm=noise_mm)
    pc.write(cmds)
    fake.run_for(seconds)
    buf = DataBuffer()
    for m in map(parse_line, pc.read_lines()):
        if isinstance(m, Telemetry):
            buf.append(m, 0)
    return buf


@pytest.mark.parametrize("name, cmds, noise", [
    ("flat_noisy", "REF,0\nRUN\n", 0.4),               # basamak yok, yalnız gürültü
    ("flat_clean", "REF,0\nRUN\n", 0.0),
    ("small_jump", "REF,3\nRUN\n", 0.4),               # bant içinde kalan sıçrama
    ("ramp", "SIG,ramp,50,10,0\nRUN\n", 0.4),
    ("sine", "SIG,sine,50,0.5,0\nRUN\n", 0.4),
])
def test_non_step_records_rejected_without_files(tmp_path, name, cmds, noise):
    p = tmp_path / f"{name}.csv"
    save_csv(p, record_cmds(cmds, 8.0, noise_mm=noise), None)
    out = tmp_path / "o"
    with pytest.raises(ValueError):
        build_report(str(p), MODEL, DEFAULT_GAINS, str(out))
    assert not out.exists() or not any(out.iterdir())


def test_multi_step_uses_last_jump(tmp_path):
    """50 -> -30: basamak son sıçramadır, başlangıç 50 civarı, t_step_s tam örnek anı."""
    dev, pc = LoopbackLink.pair()
    fake = FakeESP32(dev, noise_mm=0.4)
    pc.write("REF,50\nRUN\n")
    fake.run_for(6.0)
    pc.write("REF,-30\n")
    fake.run_for(8.0)
    buf = DataBuffer()
    for m in map(parse_line, pc.read_lines()):
        if isinstance(m, Telemetry):
            buf.append(m, 0)
    p = tmp_path / "multi.csv"
    save_csv(p, buf, None)
    res = build_report(str(p), MODEL, DEFAULT_GAINS, str(tmp_path / "o"))
    doc = json.loads((tmp_path / "o" / "multi_report.json").read_text(encoding="utf-8"))
    assert doc["t_step_s"] == pytest.approx(6.0, abs=1e-9)
    assert doc["initial_mm"] == pytest.approx(50.0, abs=1.5)
    assert doc["final_mm"] == pytest.approx(-30.0)
    assert math.isfinite(res["overshoot_pct"])


def write_first_order_csv(path, tau=0.5, final=50.0, seconds=10.0, pre_s=0.0, dt=0.01):
    """Bilinen birinci derece yanıt: y = final (1 - exp(-t/tau)); önünde pre_s kadar bekleme."""
    n_pre, n = round(pre_s / dt), round(seconds / dt) + 1
    rows = ["t_s,ref_mm,pos_mm,u_deg,model_mm"]
    for i in range(n_pre):
        rows.append(f"{i * dt!r},0.0,0.0,0.0,")
    for i in range(n):
        t = i * dt
        rows.append(f"{(n_pre + i) * dt!r},{final!r},{final * (1.0 - math.exp(-t / tau))!r},0.0,")
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")


@pytest.mark.parametrize("pre_s", [0.0, 1.5])
def test_real_metrics_match_analytic_first_order(tmp_path, pre_s):
    """Analitik: yükselme tau*ln 9, yerleşme (bant 10 mm, hedef 50) tau*ln 5, aşım 0, kalıcı hata ~0."""
    tau = 0.5
    p = tmp_path / "fo.csv"
    write_first_order_csv(p, tau=tau, pre_s=pre_s)
    build_report(str(p), MODEL, DEFAULT_GAINS, str(tmp_path / "o"))
    doc = json.loads((tmp_path / "o" / "fo_report.json").read_text(encoding="utf-8"))
    real = doc["real"]
    assert real["rise_time_s"] == pytest.approx(tau * math.log(9.0), abs=0.01)
    assert real["settling_time_s"] == pytest.approx(tau * math.log(5.0), abs=0.02)
    assert real["overshoot_pct"] == pytest.approx(0.0, abs=1e-9)
    assert real["steady_state_error_mm"] == pytest.approx(0.0, abs=0.01)
    assert doc["band_mm"] == pytest.approx(10.0)
    assert doc["initial_mm"] == pytest.approx(0.0, abs=1e-9)
    assert doc["final_mm"] == pytest.approx(50.0)
    assert doc["t_step_s"] == pytest.approx(pre_s, abs=1e-9)


def test_unsettled_record_gives_nan_in_return_and_null_in_json(tmp_path):
    """0.3 s'lik kayıt hedefin %90'ına ulaşmaz: yükselme/yerleşme NaN, JSON'da null."""
    p = tmp_path / "short.csv"
    write_first_order_csv(p, tau=0.5, seconds=0.3)
    res = build_report(str(p), MODEL, DEFAULT_GAINS, str(tmp_path / "o"))
    text = (tmp_path / "o" / "short_report.json").read_text(encoding="utf-8")
    assert "NaN" not in text and "Infinity" not in text
    doc = json.loads(text)
    assert doc["real"]["rise_time_s"] is None
    assert doc["real"]["settling_time_s"] is None
    assert doc["diff"]["rise_time_s"] is None
    assert math.isnan(res["rise_time_s"]) and math.isnan(res["settling_time_s"])
    assert math.isfinite(res["overshoot_pct"])


def test_non_default_params_drive_band_and_model(tmp_path, step_buf):
    """L=0.8 -> bant 16 mm; model verilen params (k_s=0.2) ile simüle edilir."""
    p = tmp_path / "step.csv"
    save_csv(p, step_buf, None)
    params = BeamParams(L=0.8, k_s=0.2)
    build_report(str(p), params, DEFAULT_GAINS, str(tmp_path / "o"))
    doc = json.loads((tmp_path / "o" / "step_report.json").read_text(encoding="utf-8"))
    assert doc["band_mm"] == pytest.approx(band_mm(params)) == pytest.approx(16.0)
    assert doc["params"]["L"] == 0.8 and doc["params"]["k_s"] == 0.2
    x0 = doc["initial_mm"]
    sim = simulate_closed_loop(params, DEFAULT_GAINS, lambda t: 50.0, 7.99, 0.01, x0)
    expected = step_metrics(sim.t, sim.y, x0, 50.0, 16.0)
    for k in KEYS:
        assert doc["model"][k] == pytest.approx(getattr(expected, k), abs=1e-6)
    build_report(str(p), MODEL, DEFAULT_GAINS, str(tmp_path / "o_default"))
    default_doc = json.loads((tmp_path / "o_default" / "step_report.json").read_text(encoding="utf-8"))
    assert default_doc["model"]["rise_time_s"] != doc["model"]["rise_time_s"]
