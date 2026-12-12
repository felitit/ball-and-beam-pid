"""Satır tabanlı bağlantı soyutlaması ve bellek içi (loopback) uygulaması.

SerialLink (pyserial) aynı Link arayüzünü gerçek/sanal seri porta uygular.
"""

import threading
from typing import Protocol

import serial


class Link(Protocol):
    def read_lines(self) -> list[str]:
        """Tam satırları döndürür (satır sonu soyulmuş); yarım satır sonraki çağrıya kalır. Bloklamaz."""
        ...

    def write(self, text: str) -> None: ...

    def close(self) -> None: ...

    @property
    def connected(self) -> bool: ...


class LoopbackLink:
    """Bellek içi uç: bir ucun yazdığını diğer uç okur. İş parçacığı güvenlidir.

    Kapatılmış bağlantıya yazmak istisna fırlatmaz, veri sessizce atılır (kopmuş
    seri port gibi). Kapatmadan önce gelmiş tam satırlar kapanıştan sonra da okunabilir.
    """

    def __init__(self, lock: threading.Lock, state: dict):
        self._lock = lock
        self._state = state  # iki ucun paylaştığı {"closed": bool}
        self._rx = ""
        self._peer: "LoopbackLink"

    @classmethod
    def pair(cls) -> "tuple[LoopbackLink, LoopbackLink]":
        lock = threading.Lock()
        state = {"closed": False}
        a, b = cls(lock, state), cls(lock, state)
        a._peer, b._peer = b, a
        return a, b

    @property
    def connected(self) -> bool:
        return not self._state["closed"]

    def write(self, text: str) -> None:
        with self._lock:
            if not self._state["closed"]:
                self._peer._rx += text

    def read_lines(self) -> list[str]:
        with self._lock:
            head, sep, tail = self._rx.rpartition("\n")
            if not sep:
                return []
            self._rx = tail
        return [line.removesuffix("\r") for line in head.split("\n")]

    def close(self) -> None:
        with self._lock:
            self._state["closed"] = True


class SerialLink:
    """pyserial üzerinden Link. `COMx` veya test için `loop://` URL'si.

    Açılış hatası `serial.SerialException` olarak çağırana yayılır (GUI gösterir).
    Okuma/yazma sırasında port koparsa istisna fırlatılmaz: `connected` False olur,
    `read_lines()` boş döner, `write()` etkisizdir.
    """

    MAX_PARTIAL = 4096  # yeni satır gelmeden biriken en fazla karakter

    def __init__(self, port: str, baud: int = 230400):
        self._ser = serial.serial_for_url(port, baudrate=baud, timeout=0, write_timeout=0.5)
        self._ok = True
        self._partial = ""

    @property
    def connected(self) -> bool:
        return self._ok and self._ser.is_open

    def read_lines(self) -> list[str]:
        if not self.connected:
            return []
        try:
            data = self._ser.read(self._ser.in_waiting)
        except (serial.SerialException, OSError):
            self._ok = False
            return []
        if not data:
            return []
        text = self._partial + data.decode("ascii", errors="replace")
        *lines, self._partial = text.split("\n")
        if len(self._partial) > self.MAX_PARTIAL:
            self._partial = ""
        return [line.removesuffix("\r") for line in lines]

    def write(self, text: str) -> None:
        if not self.connected:
            return
        data = text.encode("ascii")
        try:
            self._ser.write(data)
        except (serial.SerialException, OSError):
            self._ok = False

    def close(self) -> None:
        self._ok = False
        try:
            self._ser.close()
        except (serial.SerialException, OSError):
            pass
