import time

import numpy as np
import pytest

from ballbeam.app_core import DataBuffer, ModelOverlay, load_csv, save_csv
from ballbeam.params import BeamParams
from ballbeam.protocol import Telemetry
from ballbeam.sim import SimResult, simulate_closed_loop

HEADER = b"t_s,ref_mm,pos_mm,u_deg,model_mm\n"


def tel(t_ms, ref=10.0, pos=1.0, u=0.5, state="RUN"):
    return Telemetry(t_ms, ref, pos, u, state)


def filled(n=5, t0=1000, step=10):
    buf = DataBuffer()
    for i in range(n):
        buf.append(tel(t0 + i * step, ref=float(i), pos=i * 0.1 + 0.05, u=-i / 3), 0)
    return buf


def test_bounded_memory():
    buf = DataBuffer(maxlen=100)
    for i in range(100_000):
        buf.append(tel(i), 0)
    assert len(buf) <= 100
    a = buf.arrays()
    assert all(len(v) == len(buf) for v in a.values())
    assert a["t_s"][-1] == pytest.approx(99.999)
    assert np.all(np.diff(a["t_s"]) > 0)


def test_default_maxlen_and_invalid():
    buf = DataBuffer()
    for i in range(7000):
        buf.append(tel(i), 0)
    assert len(buf) == 6000
    with pytest.raises(ValueError):
        DataBuffer(maxlen=0)


def test_segment_change_clears_and_restarts_time():
    buf = DataBuffer()
    buf.append(tel(5000), 3)
    buf.append(tel(5100), 3)
    assert buf.reset_count == 0
    buf.append(tel(9000), 4)
    assert buf.reset_count == 1
    assert len(buf) == 1
    assert buf.arrays()["t_s"][0] == 0.0
    buf.append(tel(9250), 4)
    assert buf.arrays()["t_s"][-1] == 0.25


def test_backwards_time_is_new_segment():
    buf = DataBuffer()
    buf.append(tel(5000), 0)
    buf.append(tel(5100), 0)
    buf.append(tel(4000), 0)
    assert buf.reset_count == 1
    assert len(buf) == 1
    assert buf.arrays()["t_s"][0] == 0.0


def test_t_s_relative_to_first_sample_and_last():
    buf = filled(4, t0=1234, step=10)
    np.testing.assert_array_equal(buf.arrays()["t_s"], (np.arange(4) * 10) / 1000)
    assert buf.last.t_ms == 1234 + 30
    assert DataBuffer().last is None


def test_arrays_keys_and_dtypes():
    a = filled().arrays()
    assert list(a) == ["t_s", "ref", "pos", "u"]
    assert all(v.dtype == np.float64 and v.shape == (5,) for v in a.values())
    assert DataBuffer().arrays()["t_s"].shape == (0,)


def test_clear():
    buf = filled()
    buf.clear()
    assert len(buf) == 0
    assert buf.last is None
    buf.append(tel(50), 0)
    assert buf.arrays()["t_s"][0] == 0.0


def test_arrays_timing_smoke():
    buf = DataBuffer(6000)
    for i in range(6000):
        buf.append(tel(i * 10), 0)
    buf.arrays()
    t0 = time.perf_counter()
    buf.arrays()
    assert time.perf_counter() - t0 < 0.05


def step_signal(t):
    return 20.0 if t >= 0.1 else 0.0


def test_predict_equals_simulate_closed_loop():
    p = BeamParams()
    gains = (0.05, 0.01, 0.02)
    got = ModelOverlay(p).predict(step_signal, gains, 5.0, 2.0)
    want = simulate_closed_loop(p, gains, step_signal, 2.0, 0.01, 5.0)
    for f in ("t", "ref", "y", "u"):
        np.testing.assert_array_equal(getattr(got, f), getattr(want, f))


@pytest.mark.parametrize("x0,t_end", [(float("nan"), 1.0), (0.0, float("nan")),
                                      (0.0, float("inf")), (float("inf"), 1.0), (0.0, -1.0)])
def test_predict_rejects_bad_inputs(x0, t_end):
    with pytest.raises(ValueError):
        ModelOverlay(BeamParams()).predict(step_signal, (1.0, 0.0, 0.0), x0, t_end)


@pytest.mark.parametrize("ts", [0.0, -0.01, float("nan")])
def test_overlay_rejects_bad_ts(ts):
    with pytest.raises(ValueError):
        ModelOverlay(BeamParams(), ts=ts)


def test_csv_round_trip_with_partial_model(tmp_path):
    buf = filled(6, t0=0, step=10)  # t_s 0 .. 0.05
    model = SimResult(t=np.array([0.01, 0.02, 0.03]), ref=np.zeros(3),
                      y=np.array([1.0 / 3.0, 2.0 / 3.0, 1.1]), u=np.zeros(3))
    path = tmp_path / "run.csv"
    save_csv(path, buf, model)
    assert path.read_bytes().startswith(HEADER)
    assert b"\r" not in path.read_bytes()
    d = load_csv(path)
    a = buf.arrays()
    assert list(d) == ["t_s", "ref_mm", "pos_mm", "u_deg", "model_mm"]
    np.testing.assert_array_equal(d["t_s"], a["t_s"])
    np.testing.assert_array_equal(d["ref_mm"], a["ref"])
    np.testing.assert_array_equal(d["pos_mm"], a["pos"])
    np.testing.assert_array_equal(d["u_deg"], a["u"])
    expect = np.interp(a["t_s"], model.t, model.y)
    outside = (a["t_s"] < 0.01) | (a["t_s"] > 0.03)
    assert np.all(np.isnan(d["model_mm"][outside]))
    assert outside.sum() == 3
    np.testing.assert_array_equal(d["model_mm"][~outside], expect[~outside])
    assert b",\n" in path.read_bytes()  # blank trailing model cell


def test_csv_without_model(tmp_path):
    path = tmp_path / "a.csv"
    save_csv(path, filled(3), None)
    assert np.all(np.isnan(load_csv(path)["model_mm"]))
    assert len(load_csv(path)["t_s"]) == 3


def test_csv_empty_buffer(tmp_path):
    path = tmp_path / "e.csv"
    save_csv(path, DataBuffer(), None)
    assert path.read_bytes() == HEADER
    d = load_csv(path)
    assert all(len(v) == 0 for v in d.values())


def test_load_csv_rejects_wrong_header(tmp_path):
    path = tmp_path / "h.csv"
    path.write_bytes(b"t,ref,pos,u,model\n0,0,0,0,\n")
    with pytest.raises(ValueError):
        load_csv(path)
    path.write_bytes(b"")
    with pytest.raises(ValueError):
        load_csv(path)


@pytest.mark.parametrize("row", [b"0,1,abc,3,\n", b"0,1,2\n", b"0,1,2,3,4,5\n", b"0,,2,3,\n"])
def test_load_csv_rejects_malformed_row(tmp_path, row):
    path = tmp_path / "m.csv"
    path.write_bytes(HEADER + b"0,1,2,3,\n" + row)
    with pytest.raises(ValueError):
        load_csv(path)


def test_failed_write_leaves_nothing(tmp_path):
    path = tmp_path / "nodir" / "x.csv"
    with pytest.raises(OSError):
        save_csv(path, filled(), None)
    assert not path.exists()
    assert not (tmp_path / "nodir").exists()


def test_failed_write_keeps_old_file_and_no_tmp(tmp_path):
    path = tmp_path / "x.csv"
    save_csv(path, filled(2), None)
    old = path.read_bytes()
    bad = DataBuffer()
    bad.append(tel(0), 0)
    # a model whose y cannot be interpolated -> exception mid-write
    broken = SimResult(t=np.array([0.0, 1.0]), ref=np.zeros(2), y=np.array([1.0]), u=np.zeros(2))
    with pytest.raises(ValueError):
        save_csv(path, bad, broken)
    assert path.read_bytes() == old
    assert not (tmp_path / "x.csv.tmp").exists()


def _assert_clean_failure(path, old_bytes):
    assert not (path.parent / (path.name + ".tmp")).exists()
    if old_bytes is None:
        assert not path.exists()
    else:
        assert path.read_bytes() == old_bytes


@pytest.mark.parametrize("preexisting", [False, True])
def test_replace_failure_removes_tmp_and_keeps_target(tmp_path, monkeypatch, preexisting):
    import ballbeam.app_core as core
    path = tmp_path / "x.csv"
    old = None
    if preexisting:
        save_csv(path, filled(2), None)
        old = path.read_bytes()

    def boom(src, dst):
        assert (tmp_path / "x.csv.tmp").exists()  # the failure really happens after the tmp is written
        raise OSError("replace failed")

    monkeypatch.setattr(core.os, "replace", boom)
    with pytest.raises(OSError, match="replace failed"):
        save_csv(path, filled(3), None)
    _assert_clean_failure(path, old)


@pytest.mark.parametrize("preexisting", [False, True])
def test_midway_write_failure_removes_tmp_and_keeps_target(tmp_path, monkeypatch, preexisting):
    import ballbeam.app_core as core
    path = tmp_path / "x.csv"
    old = None
    if preexisting:
        save_csv(path, filled(2), None)
        old = path.read_bytes()
    real_writer = core.csv.writer

    class FailingWriter:
        def __init__(self, f, **kw):
            self._w = real_writer(f, **kw)
            self._n = 0

        def writerow(self, row):
            self._n += 1
            if self._n > 2:
                raise OSError("disk full")
            self._w.writerow(row)

    monkeypatch.setattr(core.csv, "writer", FailingWriter)
    with pytest.raises(OSError, match="disk full"):
        save_csv(path, filled(5), None)
    _assert_clean_failure(path, old)


def test_nonfinite_model_values_written_blank(tmp_path):
    buf = filled(5, t0=0, step=10)  # t_s 0 .. 0.04
    model = SimResult(t=np.array([0.0, 0.01, 0.02, 0.03, 0.04]), ref=np.zeros(5),
                      y=np.array([1.0 / 3.0, np.nan, 2.0, np.inf, 5.0]), u=np.zeros(5))
    path = tmp_path / "n.csv"
    save_csv(path, buf, model)
    assert b"nan" not in path.read_bytes() and b"inf" not in path.read_bytes()
    d = load_csv(path)
    assert d["model_mm"][0] == 1.0 / 3.0
    assert d["model_mm"][2] == 2.0
    assert d["model_mm"][4] == 5.0
    assert np.isnan(d["model_mm"][1]) and np.isnan(d["model_mm"][3])
    np.testing.assert_array_equal(d["pos_mm"], buf.arrays()["pos"])
