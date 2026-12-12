import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
# offscreen eklentisi sistem yazı tiplerini kendiliğinden bulmaz (Qt uyarısı + boş glifler)
if os.name == "nt" and os.path.isdir("C:/Windows/Fonts"):
    os.environ.setdefault("QT_QPA_FONTDIR", "C:/Windows/Fonts")

import pytest


@pytest.fixture(autouse=True)
def _isolated_data_dir(tmp_path, monkeypatch):
    """Testler gerçek data/ klasörünü (kullanıcı ayarları, kayıtlar) okumaz/yazmaz."""
    import ballbeam.gui as gui
    monkeypatch.setattr(gui, "DEFAULT_DATA_DIR", tmp_path / "data")


def pytest_configure(config):
    config.addinivalue_line("markers", "default_band: PID tolerans bandi varsayilani (15 mm) korunur")


@pytest.fixture(scope="session", autouse=True)
def _pid_band_zero_session():
    """Tolerans bandi (2026-12-02) oncesi yazilan tum testler band 0 (eski davranis) ile kosar: kontrolcu
    tasarim/oturma/parite testlerinin olctugu sey bantsiz cevaptir. Oturum kapsamli: modul kapsamli fikstürler
    (ör. test_validate `matched`) fonksiyon fikstüründen once kurulur. Bant davranisi `default_band` isaretli
    testlerde (varsayilan 15 mm) ve acik band_mm / TOL ile dogrulanir."""
    import ballbeam.controller as controller
    orig = controller.DEFAULT_BAND_MM
    controller.DEFAULT_BAND_MM = 0.0
    yield
    controller.DEFAULT_BAND_MM = orig


@pytest.fixture(autouse=True)
def _pid_band_default_marker(request, monkeypatch):
    if request.node.get_closest_marker("default_band"):
        import ballbeam.controller as controller
        monkeypatch.setattr(controller, "DEFAULT_BAND_MM", 15.0)
