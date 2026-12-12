"""GUI'siz cihaz sürücüsü: gerçek seri port ya da FakeESP32, aynı arayüz (tools/ araçları için).

`advance(s)` cihazı `s` saniye çalıştırır (sahte cihazda sanal zaman, gerçekte duvar saati) ve
bu sürede gelen telemetriyi döndürür.
"""

import csv
import time
from pathlib import Path

import numpy as np

from ballbeam.client import DeviceClient
from ballbeam.fake_esp32 import TS, FakeESP32
from ballbeam.link import Link, LoopbackLink, SerialLink
from ballbeam.protocol import Config, FusionSample, Telemetry

BALANCE_TOL_MM = 5.0
BALANCE_HOLD_S = 2.0
BALANCE_TIMEOUT_S = 30.0
END_RECOVER_WAIT_S = 3.0      # dengelemede FAULT_END'in cihazın uçtan kurtarmasıyla kapanması için tanınan süre
STEP_S = 0.05                 # advance() adım uzunluğu (araçların döngüleri)
_POLL_SLEEP_S = 0.005
_CONFIG_WAIT_S = 0.05         # her ayar komutundan sonra E,... yanıtı için bekleme
_BOOT_S = 2.0                 # port açılınca ESP32 yeniden başlayabilir
_GRID_TOL_MS = 3.0            # t_ms jitter toleransı (düzgün ızgaraya göre)
_PERIOD_RANGE_S = (0.005, 0.02)
JUMP_MM = 50.0                # ardışık iki T örneği arasında bu kadar fark = sıçrama (tanı)
WIRE_USED_BIT = 2             # FusionSample.used: tel ölçümü kestirime girdi
FUSION_CSV_FIELDS = ["t_ms", "adc", "tof_mm", "x_hat", "v_hat", "u_deg", "used"]


_FAULT_HINTS = {"FAULT_NOBALL": "bilye algılanmıyor: tel/ToF teması koptu ya da bilye düştü",
                "FAULT_END": "bilye kirişin ucuna ulaştı"}


class DeviceFault(RuntimeError):
    """Cihaz FAULT_* durumuna girdi (STOP gönderildi) ya da telemetri kesildi."""


class Rig:
    def __init__(self, link: Link, fake: FakeESP32 | None = None):
        self._link = link
        self.client = DeviceClient(link)
        self.fake = fake
        self.collect_fusion = False          # True iken F satırları `fusion`a eklenir (advance dönüşü değişmez)
        self.fusion: list[FusionSample] = []
        self._backlog: list[Telemetry] = []   # send_checked beklerken gelen T: sıradaki advance'e verilir

    def send(self, name: str, *args: int | float | str) -> None:
        self.client.send(name, *args)

    def send_checked(self, name: str, *args: int | float | str) -> None:
        """Komutu yollar; cihaz `E,<neden>` dönerse DeviceFault (komut metniyle)."""
        self.client.last_error = None
        self.send(name, *args)
        waited = self.advance(_CONFIG_WAIT_S)
        self._backlog = waited
        if self.client.last_error is not None:
            text = ",".join([name, *(f"{a:g}" if isinstance(a, float) else str(a) for a in args)])
            raise DeviceFault(f"cihaz {text} komutunu reddetti: {self.client.last_error}")

    def _drain(self) -> list[Telemetry]:
        out: list[Telemetry] = []
        while batch := self.client.poll(include_status=self.collect_fusion):
            for m in batch:
                if isinstance(m, Telemetry):
                    out.append(m)
                elif isinstance(m, FusionSample):
                    self.fusion.append(m)
        return out

    def advance(self, seconds: float) -> list[Telemetry]:
        out, self._backlog = self._backlog, []
        if self.fake is not None:
            self.fake.run_for(seconds)
            return out + self._drain()
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            time.sleep(_POLL_SLEEP_S)
            out.extend(self._drain())
        return out

    def cfg(self, timeout_s: float = 2.0) -> Config | None:
        """CFG yanıtı (K,cfg); gelmezse None."""
        self.client.last_config = None
        self.send("CFG")
        waited = 0.0
        while self.client.last_config is None and waited < timeout_s:
            self.advance(0.05)
            waited += 0.05
        return self.client.last_config

    def balance(self, ref_mm: float = 0.0, tol_mm: float = BALANCE_TOL_MM,
                hold_s: float = BALANCE_HOLD_S, timeout_s: float = BALANCE_TIMEOUT_S) -> None:
        """REF + RUN: bilye `ref_mm` civarında (|hata| < `tol_mm`) `hold_s` boyunca kalana dek bekler.

        FAULT_* görülürse STOP gönderir ve DeviceFault fırlatır (FAULT_END hariç: cihaz `RUN` istenmişken
        uçtan kurtarır, END_RECOVER_WAIT_S içinde kapanmazsa arıza); `timeout_s` dolarsa da.
        """
        self.send("REF", float(ref_mm))
        self.send("RUN")
        self.settle(ref_mm, tol_mm, hold_s, timeout_s)

    def settle(self, ref_mm: float = 0.0, tol_mm: float = BALANCE_TOL_MM,
               hold_s: float = BALANCE_HOLD_S, timeout_s: float = BALANCE_TIMEOUT_S) -> None:
        """REF/RUN zaten gönderilmiş: `balance`'ın bekleme kısmı (aynı arıza ve zaman aşımı kuralları)."""
        streak_start: int | None = None
        end_since: int | None = None
        for _ in range(round(timeout_s / STEP_S)):
            for tel in self.advance(STEP_S):
                end_since = (tel.t_ms if end_since is None else end_since) if tel.state == "FAULT_END" else None
                if end_since is not None and tel.t_ms - end_since <= END_RECOVER_WAIT_S * 1000:
                    streak_start = None      # cihaz uçtan kurtarıyor (RUN istenmiş): bekle, süre dolarsa arıza
                    continue
                self.check_fault(tel)
                if tel.state == "RUN" and abs(tel.pos_mm - ref_mm) < tol_mm:
                    streak_start = tel.t_ms if streak_start is None else streak_start
                    if tel.t_ms - streak_start >= hold_s * 1000:
                        return
                else:
                    streak_start = None
        self.send("STOP")
        raise DeviceFault(f"bilye {timeout_s:g} s içinde dengelenemedi")

    def configure(self, gains: tuple[float, float, float] | None = None, slew: float | None = None,
                  ulim: float | None = None, tol: float | None = None, src: int | None = None) -> None:
        """Verilenleri sırayla yollar: SRC (önce STOP: cihaz yalnız IDLE/SETUP'ta kabul eder), GAIN,
        SLEW, ULIM, TOL. Cihaz `E,<neden>` dönerse DeviceFault."""
        steps: list[tuple[str, tuple]] = []
        if src is not None:
            steps.append(("STOP", ()))
            steps.append(("SRC", (int(src),)))
        if gains is not None:
            steps.append(("GAIN", tuple(float(g) for g in gains)))
        for name, value in (("SLEW", slew), ("ULIM", ulim), ("TOL", tol)):
            if value is not None:
                steps.append((name, (float(value),)))
        for name, args in steps:
            self.send_checked(name, *args)
        self.advance(0.1)

    def start_fusion_log(self) -> None:
        """`LOG,1` ve F satırı toplama (önceki kayıt silinir)."""
        self.fusion = []
        self.send_checked("LOG", 1)
        self.collect_fusion = True

    def stop_fusion_log(self) -> None:
        self.send("LOG", 0)
        self.advance(_CONFIG_WAIT_S)
        self.collect_fusion = False

    def shutdown(self, fusion_log: bool = False, log=print) -> None:
        """Deney sonu: STOP ve (açıksa) LOG,0 ayrı ayrı denenir; biri fırlatsa da diğeri çalışır, hata bildirilir."""
        try:
            self.send("STOP")
        except Exception as e:  # noqa: BLE001 - bağlantı hatası LOG,0'ı engellemesin
            log(f"STOP gönderilemedi: {e}")
        if fusion_log:
            try:
                self.stop_fusion_log()
            except Exception as e:  # noqa: BLE001
                log(f"LOG,0 gönderilemedi: {e}")
        self.advance(0.1)

    def check_fault(self, tel: Telemetry) -> None:
        if tel.state.startswith("FAULT"):
            self.send("STOP")
            hint = _FAULT_HINTS.get(tel.state)
            raise DeviceFault(f"cihaz arıza durumunda: {tel.state}" + (f" ({hint})" if hint else ""))

    def close(self) -> None:
        self._link.close()


def open_rig(port: str | None = None, fake: bool = False, **fake_kwargs) -> Rig:
    """Tam olarak biri: `port` (örn. COM8) ya da `fake=True` (FakeESP32; kwargs ona geçer)."""
    if fake == (port is not None):
        raise ValueError("port ve fake'ten tam olarak biri verilmeli")
    if fake:
        dev, pc = LoopbackLink.pair()
        return Rig(pc, FakeESP32(dev, **fake_kwargs))
    rig = Rig(SerialLink(port))
    rig.advance(_BOOT_S)
    return rig


def count_jumps(pos_mm, threshold_mm: float = JUMP_MM) -> int:
    """Ardışık |Δpos| > eşik olan örnek çifti sayısı (tel temas sıçraması tanısı)."""
    return int(np.sum(np.abs(np.diff(np.asarray(pos_mm, dtype=float))) > threshold_mm))


def fusion_ratios(samples) -> tuple[float | None, float | None]:
    """(tel kabul oranı: used & 2, geçerli adc oranı: adc > 0); örnek yoksa (None, None)."""
    if not samples:
        return None, None
    n = len(samples)
    return (sum(1 for f in samples if f.used & WIRE_USED_BIT) / n, sum(1 for f in samples if f.adc > 0) / n)


def write_fusion_csv(path: Path, label_name: str, groups) -> None:
    """`groups`: (etiket, [FusionSample]) çiftleri; her satır etiketle başlar."""
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow([label_name, *FUSION_CSV_FIELDS])
        for label, samples in groups:
            for m in samples:
                w.writerow([label, m.t_ms, m.adc, "" if m.tof_mm is None else m.tof_mm,
                            repr(m.x_hat), repr(m.v_hat), repr(m.u_deg), m.used])


def regularize_time(t_ms) -> np.ndarray | None:
    """t_ms jitterini düzgün ızgaraya oturtur (saniye); örnek kaybı/yanlış periyotta None.

    ident.fit_plant segment içinde düzgün ornekleme ister; cihaz ms tamsayı damgası ±1 ms oynar.
    """
    t = np.asarray(t_ms, dtype=float)
    if len(t) < 3:
        return None
    ts = float(np.median(np.diff(t))) / 1000.0
    if not _PERIOD_RANGE_S[0] <= ts <= _PERIOD_RANGE_S[1]:
        return None
    grid = t[0] + np.arange(len(t)) * ts * 1000.0
    if np.max(np.abs(t - grid)) > _GRID_TOL_MS:
        return None
    return grid / 1000.0


__all__ = ["Rig", "open_rig", "regularize_time", "count_jumps", "fusion_ratios", "write_fusion_csv", "TS"]
