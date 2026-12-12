"""Test sihirbazı çekirdeği (Qt'siz): adım temeli, örnek penceresi, sonuç kaydı ve adım sıralayıcı.

Zaman cihazdan gelen `t_ms` ile ilerler (PC saatine bağlı değil); iletiler `WizardCore.feed` ile
verilir, dönen komutlar `("SRV", 6.0)` gibi demetlerdir ve arayüz `send_command` ile yollar.
Her adım sonucu `<data_dir>/tests/<YYYY-MM-DD>/<HHMMSS>_<adım>.json` (+ ham örnek varsa `.csv`).
"""

import csv
import json
import statistics
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from ballbeam.protocol import Config, RawSample, Status

Command = tuple

STATUS_LABELS = {"idle": "Bekliyor", "running": "Sürüyor", "pass": "Geçti", "fail": "Kaldı",
                 "unsure": "Belirsiz", "skipped": "Atlandı"}
STATUS_TONES = {"idle": "muted", "running": "muted", "pass": "ok", "fail": "bad", "unsure": "warn",
                "skipped": "muted"}
ADC_ZERO = 32768
SETTINGS_FILE = "app_settings.json"


def num(v: float, decimals: int = 1, signed: bool = False) -> str:
    """Gösterim sayısı: ondalık virgül, gerçek eksi işareti ("−1418,9"); `signed` artıya "+" ekler."""
    text = f"{v:+.{decimals}f}" if signed else f"{v:.{decimals}f}"
    return text.replace("-", "−").replace(".", ",")


@dataclass(frozen=True)
class Action:
    label: str
    name: str                    # `goto:<sayfa>` arayüzde sayfa değiştirir; öteki adıma gider
    primary: bool = False


@dataclass(frozen=True)
class Field:
    key: str
    label: str
    kind: str = "number"         # number | optional | check
    default: str = ""


@dataclass(frozen=True)
class View:
    lines: tuple[str, ...]
    actions: tuple[Action, ...] = ()
    fields: tuple[Field, ...] = ()
    progress: str = ""


@dataclass
class StepResult:
    verdict: str                 # pass | fail | unsure
    message: str
    data: dict = field(default_factory=dict)
    samples: list = field(default_factory=list)
    header: tuple = ("t_ms", "adc")
    detail: str = ""             # teknik ayrıntı: arayüzde küçük ikincil satır


@dataclass
class Context:
    data_dir: Path
    clock: Callable[[], datetime] = datetime.now
    restarts: Callable[[], int] = lambda: 0
    status: Status | None = None
    cfg: Config | None = None
    now: int | None = None

    @property
    def src(self) -> int:
        """Cihazın ana sensörü (CFG'den; henüz okunmadıysa tel): 0 tel, 1 ToF."""
        return self.cfg.src if self.cfg is not None else 0


class Window:
    """Belirli süre (cihaz ms) boyunca RawSample ve Status(ToF, drops) toplar."""

    def __init__(self, ms: float) -> None:
        self.ms, self.t0 = ms, None
        self.raw: list[tuple[int, int]] = []
        self.tof: list[tuple[int, int]] = []
        self.drops: list[int] = []

    def feed(self, msg) -> bool:
        t = getattr(msg, "t_ms", None)
        if t is None:
            return False
        if self.t0 is None:
            self.t0 = t
        if isinstance(msg, RawSample):
            self.raw.append((msg.t_ms, msg.adc))
        elif isinstance(msg, Status):
            self.drops.append(msg.drops)
            if msg.tof_ok and msg.tof_mm is not None:
                self.tof.append((msg.t_ms, msg.tof_mm))
        return t - self.t0 >= self.ms

    @property
    def valid_adc(self) -> list[int]:
        return [a for _, a in self.raw if a > 0]


def valid_median(window: Window) -> float | None:
    values = window.valid_adc
    return float(statistics.median(values)) if values else None


class Step:
    key = ""
    title = ""
    start_label = "Başlat"
    intro: tuple[str, ...] = ()
    skip_suggested = False

    def __init__(self, ctx: Context) -> None:
        self.ctx = ctx
        self.running = False
        self.result: StepResult | None = None
        self.version = 0
        self.progress = ""

    # --- alt sınıfların yazdığı --------------------------------------------------
    def begin(self) -> list[Command]:
        return []

    def on_msg(self, msg) -> list[Command]:
        return []

    def act(self, name: str, **kw) -> list[Command]:
        return []

    def cleanup(self) -> list[Command]:
        return []

    def view(self) -> View:
        return View(self.intro)

    # --- ortak ---------------------------------------------------------------------
    def start(self) -> list[Command]:
        self.result, self.progress, self.running = None, "", True
        return self.begin()

    def feed(self, msg) -> list[Command]:
        return self.on_msg(msg) if self.running else []

    def cancel(self) -> list[Command]:
        was, self.running = self.running, False
        return self.cleanup() if was else []

    def finish(self, verdict: str, message: str, data: dict | None = None, samples=(),
               header=("t_ms", "adc"), detail: str = "") -> list[Command]:
        self.result = StepResult(verdict, message, data or {}, list(samples), header, detail)
        self.running = False
        self.progress = ""
        self.version += 1
        return self.cleanup()

    @property
    def state(self) -> str:
        if self.running:
            return "running"
        return self.result.verdict if self.result else "idle"


# --- ayarlar ---------------------------------------------------------------------

def load_settings(data_dir: Path) -> dict:
    try:
        data = json.loads((Path(data_dir) / SETTINGS_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def save_settings(data_dir: Path, settings: dict) -> None:
    Path(data_dir).mkdir(parents=True, exist_ok=True)
    (Path(data_dir) / SETTINGS_FILE).write_text(json.dumps(settings, indent=2), encoding="utf-8")


# --- sıralayıcı ----------------------------------------------------------------------

class WizardCore:
    def __init__(self, data_dir: Path, clock: Callable[[], datetime] = datetime.now,
                 restarts: Callable[[], int] = lambda: 0) -> None:
        from ballbeam.wizard_sensor import CalStep, SensorStep
        from ballbeam.wizard_steps import ConnectStep, RawFlowStep, ServoStep, SignChainStep
        self.ctx = Context(Path(data_dir), clock, restarts)
        self.steps: list[Step] = [cls(self.ctx) for cls in (
            ConnectStep, ServoStep, RawFlowStep, SignChainStep, CalStep, SensorStep)]
        self.skipped: set[str] = set()
        self.override: set[str] = set()
        self.saved_paths: dict[str, Path] = {}
        self._seen = {s.key: 0 for s in self.steps}

    def step(self, key: str) -> Step:
        return next(s for s in self.steps if s.key == key)

    def index(self, key: str) -> int:
        return self.steps.index(self.step(key))

    def state(self, key: str) -> str:
        s = self.step(key)
        return "skipped" if key in self.skipped and s.state == "idle" else s.state

    def label(self, key: str) -> str:
        return STATUS_LABELS[self.state(key)]

    def blockers(self, key: str) -> list[str]:
        """Önceki adımlardan "Kaldı" olanların başlıkları (uyarı verilir, ilerlemek engellenmez)."""
        return [s.title for s in self.steps[:self.index(key)] if self.state(s.key) == "fail"]

    def start(self, key: str) -> list[Command]:
        cmds = self.cancel()
        self.skipped.discard(key)
        step = self.step(key)
        cmds += self._after(step.start())
        if step.skip_suggested:              # adım bu kaynakla ölçülemez: "Atlandı", "Kaldı" değil
            step.running = False
            self.skipped.add(key)
        return cmds

    def act(self, key: str, name: str, **kw) -> list[Command]:
        return self._after(self.step(key).act(name, **kw))

    def feed(self, msg) -> list[Command]:
        if isinstance(msg, Status):
            self.ctx.status = msg
        elif isinstance(msg, Config):
            self.ctx.cfg = msg
        t = getattr(msg, "t_ms", None)
        if t is not None:
            self.ctx.now = t
        cmds: list[Command] = []
        for s in self.steps:
            cmds += s.feed(msg)
        return self._after(cmds)

    def cancel(self) -> list[Command]:
        cmds: list[Command] = []
        for s in self.steps:
            cmds += s.cancel()
        return cmds

    def skip(self, key: str) -> list[Command]:
        cmds = self.step(key).cancel()
        self.step(key).result = None
        self.skipped.add(key)
        return cmds

    def _after(self, cmds: list[Command]) -> list[Command]:
        for s in self.steps:
            if s.version != self._seen[s.key] and s.result is not None:
                self._seen[s.key] = s.version
                self.saved_paths[s.key] = self._persist(s)
        return cmds

    def _persist(self, step: Step) -> Path:
        now = self.ctx.clock()
        folder = self.ctx.data_dir / "tests" / now.strftime("%Y-%m-%d")
        folder.mkdir(parents=True, exist_ok=True)
        stem, n = f"{now:%H%M%S}_{step.key}", 0
        while (folder / f"{stem}.json").exists() or (folder / f"{stem}.csv").exists():
            n += 1
            stem = f"{now:%H%M%S}_{step.key}_{n}"
        r = step.result
        body = {"step": step.key, "title": step.title, "date": now.isoformat(timespec="seconds"),
                "verdict": r.verdict, "status": STATUS_LABELS[r.verdict], "message": r.message,
                "detail": r.detail, "data": r.data}
        (folder / f"{stem}.json").write_text(
            json.dumps(body, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
        if r.samples:
            with (folder / f"{stem}.csv").open("w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow(r.header)
                w.writerows(r.samples)
        return folder / f"{stem}.json"
