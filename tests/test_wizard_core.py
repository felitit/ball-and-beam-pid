import json

import pytest

from ballbeam import fake_esp32
from ballbeam.client import DeviceClient
from ballbeam.fake_esp32 import FakeESP32
from ballbeam.link import LoopbackLink
from ballbeam.protocol import Ack
from ballbeam.wizard_core import STATUS_LABELS, WizardCore, load_settings, save_settings
from ballbeam.wizard_sensor import LATTICE_MM


class Rig:
    def __init__(self, tmp_path, **fake_kw):
        pc, dev = LoopbackLink.pair()
        self.fake = FakeESP32(dev, **fake_kw)
        self.client = DeviceClient(pc)
        self.core = WizardCore(tmp_path)
        self.tmp = tmp_path
        self.restarts = 0
        self.core.ctx.restarts = lambda: self.restarts

    def send(self, cmds):
        for c in cmds:
            self.client.send(*c)

    def pump(self, seconds=0.1):
        for _ in range(round(seconds / 0.01)):
            self.fake.tick()
            while batch := self.client.poll():
                for m in batch:
                    self.send(self.core.feed(m))
            if self.client.last_ack:
                ack, self.client.last_ack = self.client.last_ack, None
                self.send(self.core.feed(Ack(ack)))

    def start(self, key):
        self.send(self.core.start(key))

    def act(self, key, name, **kw):
        self.send(self.core.act(key, name, **kw))

    def run_until(self, key, seconds=30.0):
        for _ in range(round(seconds / 0.1)):
            self.pump(0.1)
            if self.core.step(key).result is not None:
                return self.core.step(key).result
        raise AssertionError(f"{key} bitmedi: {self.core.step(key).progress}")


@pytest.fixture
def rig(tmp_path):
    return Rig(tmp_path)


def test_connect_passes_with_both_sensors_and_saves_json(rig):
    rig.start("connect")
    res = rig.run_until("connect")
    assert res.verdict == "pass" and rig.core.label("connect") == "Geçti"
    path = rig.core.saved_paths["connect"]
    assert path.parent.parent.name == "tests" and path.name.endswith("_connect.json")
    body = json.loads(path.read_text(encoding="utf-8"))
    assert body["status"] == "Geçti" and body["data"]["tof_ok"] is True


def test_connect_reports_missing_tof_and_ads(tmp_path):
    r = Rig(tmp_path, tof_present=False)
    r.start("connect")
    res = r.run_until("connect")
    assert res.verdict == "fail" and res.message.startswith(
        "ToF sensörü bulunamadı (0x29). VIN 3V3, SDA GPIO21, SCL GPIO22")
    r2 = Rig(tmp_path, ads_present=False)
    r2.start("connect")
    msg = r2.run_until("connect").message
    assert "0x48" in msg and "ADDR" in msg


def test_status_labels_have_text():
    assert set(STATUS_LABELS.values()) == {"Bekliyor", "Sürüyor", "Geçti", "Kaldı", "Belirsiz", "Atlandı"}


def test_servo_step_checks_t15_t9_and_trim_saved(rig):
    rig.send([("TRIM", 0.0)])
    rig.start("servo")
    rig.pump(0.1)
    rig.act("servo", "submit", v_min=None, angle=0.0, touchable=True)
    assert "girin" in rig.core.step("servo").view().progress
    rig.act("servo", "submit", v_min=4.9, angle=0.1, touchable=True)
    rig.pump(0.2)
    assert rig.core.step("servo").result.verdict == "pass"
    rig.restarts = 1
    rig.act("servo", "submit", v_min=4.5, angle=0.5, touchable=False)
    rig.pump(0.2)
    res = rig.core.step("servo").result
    assert res.verdict == "fail"
    for part in ("4,5 V", "1 kez", "sıcak", "0,5°"):
        assert part in res.message


def test_servo_step_fails_when_trim_not_saved(rig):
    rig.start("servo")
    rig.send([("TRIM", 20.0)])
    rig.pump(0.1)
    rig.act("servo", "submit", v_min=5.0, angle=0.0, touchable=True)
    rig.pump(0.2)
    assert not rig.core.step("servo").result.data["trim_saved"]
    assert "kaydedilmemiş" in rig.core.step("servo").result.message


def test_raw_flow_pass_and_csv(rig):
    rig.start("raw")
    rig.act("raw", "meter", top_v=1.9, bottom_v=1.4, ohm=6.5)
    rig.act("raw", "ball")
    rig.pump(2.5)
    assert rig.core.step("raw").parts["ball"] is True and "39" in rig.core.step("raw").notes["ball"]
    rig.fake.remove_ball()
    rig.act("raw", "empty")
    rig.pump(1.5)
    res = rig.core.step("raw").result
    assert res.verdict == "pass" and rig.core.label("raw") == "Geçti"
    assert list(rig.tmp.rglob("*_raw.csv"))


def test_raw_flow_fails_on_wrong_meter_values_and_ball_not_removed(rig):
    rig.start("raw")
    rig.act("raw", "meter", top_v=2.6, bottom_v=1.4, ohm=9.0)
    rig.act("raw", "ball")
    rig.pump(2.5)
    rig.act("raw", "empty")                              # bilye kaldırılmadı
    rig.pump(1.5)
    res = rig.core.step("raw").result
    assert res.verdict == "fail" and "2,6 V" in res.message and "9 Ω" in res.message
    assert "tamamen kaldırın" in res.message


def _watch(rig):
    rig.start("sign")
    rig.pump(0.2)
    rig.act("sign", "hold")
    rig.pump(0.05)
    rig.fake.place_ball(0.0)
    rig.act("sign", "release")
    rig.pump(3.2)
    return rig.core.step("sign")


def test_sign_chain_pass_yes_rising(rig):
    step = _watch(rig)
    assert step.phase == "ask" and step.rising is True
    rig.act("sign", "answer_yes")
    assert step.result.verdict == "pass" and rig.core.label("sign") == "Geçti"


def test_sign_chain_reversed_servo_offers_flip_and_repeats(tmp_path):
    r = Rig(tmp_path, nvs={"trim_us": 0.0, "direction": -1, "cal": fake_esp32.default_cal()})
    step = _watch(r)
    assert step.rising is False
    r.act("sign", "answer_no")
    assert step.result.verdict == "fail" and step.offer_flip and r.core.label("sign") == "Kaldı"
    r.act("sign", "flip")                                # SDIR: mevcut yönün tersi (+1) + SAVE
    r.pump(0.3)
    assert r.fake.nvs["direction"] == 1 and step.phase == "hold"
    r.fake.place_ball(0.0)
    r.act("sign", "hold")
    r.pump(0.05)
    r.fake.place_ball(0.0)
    r.act("sign", "release")
    r.pump(3.2)
    r.act("sign", "answer_yes")
    assert step.result.verdict == "pass" and "çevrilip kaydedildi" in step.result.message


def test_sign_chain_yes_falling_passes_with_wire_note(rig):
    step = _watch(rig)
    step.rising = False                                  # tel uçları ters, servo doğru
    rig.act("sign", "answer_yes")
    assert step.result.verdict == "pass" and "ters bağlı" in step.result.message


def test_sign_chain_no_and_rising_also_offers_flip(rig):
    step = _watch(rig)
    rig.act("sign", "answer_no")
    assert step.result.verdict == "fail" and step.offer_flip


def test_sign_chain_no_motion_asks_to_retry(rig):
    rig.start("sign")
    rig.act("sign", "hold")
    rig.send([("SRV", 0.0)])                             # kiriş yatmıyor
    rig.act("sign", "release")
    rig.pump(3.2)
    assert rig.core.step("sign").phase == "hold" and "hareket etmedi" in rig.core.step("sign").hint


def test_calibration_step_runs_and_writes_json(tmp_path):
    r = Rig(tmp_path, nvs={})
    r.start("cal")
    assert "servo tarafına" in r.core.step("cal").progress
    res = r.run_until("cal", 40)
    assert res.verdict == "pass" and res.data["read_back_matches"]
    latest = json.loads((tmp_path / "calibration" / "latest.json").read_text(encoding="utf-8"))
    assert latest["tel_k"] == pytest.approx(1 / 28.03, rel=0.02)
    assert r.fake.nvs["cal"] is not None and r.core.label("cal") == "Geçti"


def test_calibration_failure_is_reported(tmp_path):
    r = Rig(tmp_path, nvs={})
    r.fake.remove_ball()
    r.start("cal")
    res = r.run_until("cal", 40)
    assert res.verdict == "fail" and "oturmadı" in res.message


def _sensor_run(tmp_path, **fake_kw):
    r = Rig(tmp_path, **{"tof_wall_mm": None, **fake_kw})   # sihirbaz tel-ToF tutarlılığı doğrusal ToF ister
    r.start("sensor")
    return r, r.run_until("sensor", 60)


def test_sensor_go_no_go_unsure_when_tof_noise_exceeds_criterion(tmp_path):
    r, res = _sensor_run(tmp_path)                       # sahte ToF std = 3 mm > 2 mm
    assert res.verdict == "unsure" and "Belirsiz: ToF gürültüsü ölçütten büyük" in res.message
    assert res.data["pp_mm_worst"] < 5.0 and res.data["longest_zero_run"] == 0
    assert r.core.label("sensor") == "Belirsiz" and res.data["rms_mm"] is not None


def test_sensor_pass_with_quiet_tof(tmp_path, monkeypatch):
    monkeypatch.setattr(fake_esp32, "TOF_NOISE_MM", 0.3)
    r, res = _sensor_run(tmp_path)
    assert res.verdict == "pass", res.message
    assert res.data["rms_mm"] < 2.0 and "Tel–ToF rms" in res.message


def test_sensor_contact_dropout_fails(tmp_path, monkeypatch):
    monkeypatch.setattr(fake_esp32, "TOF_NOISE_MM", 0.3)
    r = Rig(tmp_path)
    r.start("sensor")
    for _ in range(300):                                 # gürültü penceresine kopma sok
        r.pump(0.1)
        if r.core.step("sensor").phase == "noise_p":
            r.fake.drop_contact(5)
            break
    res = r.run_until("sensor", 60)
    assert res.verdict == "fail" and res.data["longest_zero_run"] >= 5 and "adc=0" in res.message


def test_sensor_requires_calibration(tmp_path):
    r = Rig(tmp_path, nvs={})
    r.start("sensor")
    res = r.run_until("sensor", 5)
    assert res.verdict == "fail" and "Önce Tampon kalibrasyonu" in res.message


def test_sensor_lattice_adds_rms_from_seven_points(tmp_path, monkeypatch):
    monkeypatch.setattr(fake_esp32, "TOF_NOISE_MM", 0.3)
    r, res = _sensor_run(tmp_path)
    for x in LATTICE_MM:
        r.fake.place_ball(x)
        r.act("sensor", "lattice", x=x)
        r.pump(5.3)
    res = r.core.step("sensor").result
    assert res.data["lattice_rms_mm"] < 2.0 and len(res.data["lattice"]) == 7
    assert "Kafes artığı" in res.message and res.verdict == "pass"


def test_skip_override_and_blockers(rig):
    rig.core.step("connect").finish("fail", "x")
    assert rig.core.blockers("servo") == ["Bağlantı ve I2C"] and rig.core.blockers("connect") == []
    rig.core.skip("servo")
    assert rig.core.label("servo") == "Atlandı"
    rig.start("servo")
    assert rig.core.label("servo") == "Sürüyor"


def test_cancel_returns_servo_to_safe_commands(rig):
    rig.start("sign")
    cmds = rig.core.cancel()
    assert ("SRV", 0.0) in cmds and ("RAW", 0) in cmds


def test_settings_roundtrip(tmp_path):
    assert load_settings(tmp_path) == {}
    save_settings(tmp_path, {"auto_calibrate": True})
    assert load_settings(tmp_path) == {"auto_calibrate": True}
    (tmp_path / "app_settings.json").write_text("{bozuk", encoding="utf-8")
    assert load_settings(tmp_path) == {}


@pytest.mark.parametrize("key", ["cal", "sensor"])
def test_steps_refuse_without_ads_and_do_not_move_beam(tmp_path, key):
    r = Rig(tmp_path, nvs={}, ads_present=False)
    r.pump(0.3)                                   # K,stat (ads_ok=0) gelsin
    r.start(key)
    res = r.core.step(key).result
    assert res is not None and res.verdict == "fail" and "ADS1115" in res.message
    r.pump(0.5)
    assert r.fake._mode != "SETUP"               # kiriş yatırılmadı


# --- tel_tof_rms: yalnız ToF görüş penceresindeki örnekler ---

def test_tel_tof_rms_ignores_tof_beyond_valid_window():
    from ballbeam.wizard_sensor import tel_tof_rms
    raw = [(10 * i, 1000) for i in range(80)]
    tof = [(10 * i, 50 if i % 2 else 114) for i in range(5, 65)]   # yarisi gorus penceresi disi (114 mm), yarisi 50 mm
    tel_cal, tof_cal = (0.0, 50.0), (1.0, 0.0)                      # tel her yerde 50 mm, ToF 50 -> gecerli orneklerde fark 0
    res = tel_tof_rms(raw, tof, tel_cal, tof_cal)
    assert res is not None and res[0] == pytest.approx(0.0, abs=1e-9)


def test_tel_tof_rms_none_when_all_tof_out_of_window():
    from ballbeam.wizard_sensor import tel_tof_rms
    raw = [(10 * i, 1000) for i in range(40)]
    tof = [(10 * i, 114) for i in range(5, 35)]
    assert tel_tof_rms(raw, tof, (0.0, 50.0), (1.0, 0.0)) is None


def test_tel_tof_rms_needs_min_valid_comparison_samples():
    from ballbeam.wizard_sensor import tel_tof_rms
    raw = [(10 * i, 1000) for i in range(40)]
    cal = ((0.0, 50.0), (1.0, 0.0))
    assert tel_tof_rms(raw, [(10 * i, 50) for i in range(5, 9)], *cal) is None       # 4 örnek
    assert tel_tof_rms(raw, [(10 * i, 50) for i in range(5, 10)], *cal) is not None  # 5 örnek
