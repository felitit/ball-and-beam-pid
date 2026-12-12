"""Giriş noktası: python app.py [--port COM3 | --fake | --fake-nocal | --fake-tof]"""

import argparse
import sys
import threading
import time

from PySide6.QtWidgets import QApplication, QInputDialog, QMessageBox

from ballbeam.app_core import ModelOverlay
from ballbeam.client import DeviceClient
from ballbeam.fake_esp32 import TS, FakeESP32
from ballbeam.gui import MainWindow
from ballbeam.link import LoopbackLink, SerialLink
from ballbeam.params import BeamParams

FAKE_CHOICE = "Sahte cihaz (--fake)"


def run_realtime(fake: FakeESP32, stop: threading.Event) -> None:
    """Sahte cihazı gerçek zamanda her TS'de bir tick'ler; monotonic takvimle kaymaz."""
    next_t = time.monotonic()
    while not stop.is_set():
        fake.tick()
        next_t += TS
        delay = next_t - time.monotonic()
        if delay > 0:
            stop.wait(delay)
        elif delay < -0.5:                      # uzun duraksamadan sonra yetişmeye çalışma
            next_t = time.monotonic()


def start_fake(nvs: dict | None = None, ads_present: bool = True) -> tuple[LoopbackLink, threading.Event, threading.Thread]:
    pc_end, device_end = LoopbackLink.pair()
    stop = threading.Event()
    thread = threading.Thread(target=run_realtime, args=(FakeESP32(device_end, nvs=nvs, ads_present=ads_present), stop),
                              name="fake-esp32", daemon=True)
    thread.start()
    return pc_end, stop, thread


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Top ve Kiriş kontrol paneli")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--port", help="seri port, örn. COM3")
    g.add_argument("--fake", action="store_true", help="sahte ESP32 ile çalış")
    g.add_argument("--fake-nocal", action="store_true",
                   help="sahte ESP32, kalibrasyonsuz açılış (ilk kurulum akışını göstermek için)")
    g.add_argument("--fake-tof", action="store_true",
                   help="sahte ESP32, kalibrasyonsuz ve ADS1115 yok (ToF ilk kurulum akışı)")
    return p.parse_args(argv)


def _choose_port() -> str | None:
    from serial.tools import list_ports
    items = [p.device for p in list_ports.comports()] + [FAKE_CHOICE]
    item, ok = QInputDialog.getItem(None, "Bağlantı", "Port seçin:", items, 0, False)
    return item if ok else None


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    app = QApplication.instance() or QApplication(sys.argv[:1])
    port = args.port
    fake = args.fake or args.fake_nocal or args.fake_tof
    if not fake and port is None:
        port = _choose_port()
        if port is None:
            return 0
        fake = port == FAKE_CHOICE

    stop: threading.Event | None = None
    thread: threading.Thread | None = None
    reconnect = None
    try:
        if fake:
            link, stop, thread = start_fake({} if args.fake_nocal or args.fake_tof else None, ads_present=not args.fake_tof)
        else:
            link = SerialLink(port)
            links = [link]

            def reconnect() -> DeviceClient:
                links[0].close()                # Windows'ta COM portu tek sahiplidir
                links[0] = SerialLink(port)
                return DeviceClient(links[0])
        client = DeviceClient(link)
    except Exception as e:                      # port açılamadı
        QMessageBox.critical(None, "Bağlantı hatası", f"{port}: {e}")
        return 1

    window = MainWindow(client, ModelOverlay(BeamParams()), reconnect)
    window.show()
    code = app.exec()
    if stop is not None:
        stop.set()
        thread.join(timeout=1.0)
    else:
        links[0].close()
    return code


if __name__ == "__main__":
    sys.exit(main())
