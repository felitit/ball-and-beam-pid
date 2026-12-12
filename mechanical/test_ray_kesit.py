"""Ray tasiyici kesiti: bilye yalniz tele + cubuga degmeli (tolerans taramasi). Calistirma: pytest test_ray_kesit.py"""

import math

import pytest

import params as P
import ray_tarama as T
from parcalar import ray as R


@pytest.fixture(autouse=True)
def _tol():
    eski = T.TOL
    yield
    T.TOL = eski


def test_nominal_bilye_tele_ve_cubuga_teget_plastik_tel_capi_kadar_uzakta():
    c, bos, tel, cubuk = T.vaka((0.0, 0.0), (0.0, 0.0), P.TEL_D, 0.0)
    assert math.hypot(c[0] - cubuk[0], c[1] - cubuk[1]) == pytest.approx(P.BILYE_R + cubuk[2], abs=1e-9)
    assert math.hypot(c[0] - tel[0], c[1] - tel[1]) == pytest.approx(P.BILYE_R + tel[2], abs=1e-9)
    assert bos == pytest.approx(P.TEL_D, abs=1e-6)


def test_bilye_merkezi_yuksekligi_eski_tasarimla_ayni():
    c = T.vaka((0.0, 0.0), (0.0, 0.0), P.TEL_D, 0.0)[0]
    assert c[1] - P.CUBUK_EKSEN_W == pytest.approx(7.486, abs=0.01)   # tunel / uc bloklar buna gore basildi
    assert abs(c[0]) < 0.05


@pytest.mark.parametrize("tol,esik", [(0.15, 0.25), (0.3, 0.2)])
def test_tolerans_taramasi_plastik_bilyeye_degmez(tol, esik):
    T.TOL = tol
    assert T.tarama()["en_kotu"][0] >= esik


def test_tel_durdurucu_bilye_yazilim_sinirinda_uzak():
    T.TOL = 0.3
    assert T.durdurucu_bosluk() >= 1.0


def test_sirt_yuzu_normali_bilye_tel_dogrultusunda():
    q, t, n = R.sirt_geometrisi()
    c = T.vaka((0.0, 0.0), (0.0, 0.0), P.TEL_D, 0.0)[0]
    tel = (q[0] + P.TEL_D / 2 * n[0], q[1] + P.TEL_D / 2 * n[1])
    d = math.hypot(c[0] - tel[0], c[1] - tel[1])
    assert ((c[0] - tel[0]) / d, (c[1] - tel[1]) / d) == pytest.approx(n, abs=1e-9)
    assert abs(n[0] * t[0] + n[1] * t[1]) < 1e-12


def test_katida_cubuk_ve_tel_teget_ve_cakisma_yok():
    s = R.tasiyici()
    assert s.val().isValid() and len(s.solids().vals()) == 1
    cubuk = R.cubuk_stok(250.0).translate((125.0, 0, 0))
    tel = R.tel_stok(250.0).translate((125.0, 0, 0))
    for g in (cubuk, tel):
        assert s.intersect(g).val().Volume() < 1e-3 if s.intersect(g).vals() else True
        assert s.val().distance(g.val()) <= 0.01


def test_sirt_dis_kenari_tel_ustunden_yaricap_kadar_asagida_dusey():
    kenarlar = R.kesit()[12:16]
    assert P.TEL_EKSEN_W + P.TEL_D / 2.0 - max(p[1] for p in kenarlar) >= P.TEL_D / 2.0 - 1e-6
