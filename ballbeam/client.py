"""Cihaz istemcisi: Link üzerinden komut yollar, satırları ayrıştırıp örnek listesi verir.

t_ms geriye giderse (cihaz reset/uint32 sarma) yeni segment başlar; poll() her çağrıda
yalnızca TEK segmentin örneklerini döndürür, kalanı sıradaki çağrılara bırakır.
"""

from collections import deque

from ballbeam.link import Link
from ballbeam.protocol import (
    Ack,
    Config,
    Err,
    FusionSample,
    RawSample,
    Status,
    Telemetry,
    encode_command,
    parse_line,
)

MAX_PENDING = 20000  # tüketici durursa bellek büyümesin; aşılınca en eski örnekler atılır


class DeviceClient:
    def __init__(self, link: Link):
        self._link = link
        self._pending: deque[tuple[int, Telemetry | RawSample | Status | Config | FusionSample]] = deque(maxlen=MAX_PENDING)
        self._parse_segment = 0  # ayrıştırılan son örneğin segmenti
        self._last_t: int | None = None
        self.bad_lines = 0
        self.last_error: str | None = None
        self.last_ack: str | None = None
        self.last_status: Status | None = None  # v2: son K,stat
        self.last_config: Config | None = None  # v2: son K,cfg (CFG yanıtı)
        self.last_fusion: FusionSample | None = None  # v2.2: son F (LOG,1)
        self.segment = 0  # son poll() ile dönen grubun segmenti

    @property
    def connected(self) -> bool:
        return self._link.connected

    def send(self, name: str, *args: int | float | str) -> None:
        """Komutu yollar; geçersiz ad/argümanda ValueError (hiçbir şey yazılmaz)."""
        self._link.write(encode_command(name, *args))

    def poll(self, include_status: bool = True) -> list:
        """Örnek grubu: Telemetry/RawSample ve (v2) Status/Config, (v2.2) FusionSample, geliş sırasıyla.

        `include_status=False` yalnız Telemetry/RawSample döndürür (eski davranış). Tüketici
        `isinstance` ile süzmelidir (GUI yalnız Telemetry'yi işler).
        `last_status`/`last_config` bu bayraktan bağımsız güncellenir.
        """
        for line in self._link.read_lines():
            msg = parse_line(line)
            if msg is None:
                self.bad_lines += 1
            elif isinstance(msg, Ack):
                self.last_ack = msg.cmd
            elif isinstance(msg, Err):
                self.last_error = msg.reason
            else:
                self._accept(msg, include_status)

        if not self._pending:
            return []
        seg = self._pending[0][0]
        batch = []
        while self._pending and self._pending[0][0] == seg:
            batch.append(self._pending.popleft()[1])
        self.segment = seg
        return batch

    def _accept(self, msg, include_status: bool) -> None:
        if isinstance(msg, Config):  # zaman damgası yok: segment izlemeye girmez
            self.last_config = msg
            if include_status:
                self._pending.append((self._parse_segment, msg))
            return
        if self._last_t is not None and msg.t_ms < self._last_t:
            self._parse_segment += 1
        self._last_t = msg.t_ms
        if isinstance(msg, Status):
            self.last_status = msg
            if not include_status:
                return
        elif isinstance(msg, FusionSample):
            self.last_fusion = msg
            if not include_status:
                return
        self._pending.append((self._parse_segment, msg))
