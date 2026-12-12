"""M3 rotil islevsel modeli (satin + baski): topoloji, olcu, ic cakisma, tutma, salinim, baski pedi, arayuz."""

import math

import cadquery as cq
import pytest

import params as P
import rotil_uret as U
from montaj import biyel_parcalari
from parcalar import rotil as R

URETIMLER = [R.SATIN, R.BASKI]


@pytest.fixture(scope="module", params=URETIMLER, ids=lambda o: o.uretim)
def parca(request):
    o = request.param
    return o, R.govde_yerel(o), R.top_yerel(o)


def test_her_parca_gecerli_tekil_kati(parca):
    _, g, t = parca
    for s in (g, t):
        assert s.val().isValid()
        assert len(s.val().Solids()) == 1


def test_toplam_boy_19_5(parca):
    o, g, _ = parca
    assert o.a + o.gov_d / 2.0 == pytest.approx(19.5)
    assert U.sinir_dogru(g, 0, o.a, True) and U.sinir_dogru(g, 0, -o.gov_d / 2.0, False)


def test_top_alni_6_ve_govdeden_tasar(parca):
    o, g, t = parca
    b = o.top_b / 2.0
    assert o.top_b == pytest.approx(6.0)
    assert U.sinir_dogru(t, 1, b, True) and U.sinir_dogru(t, 1, -b, False)
    assert U.sinir_dogru(g, 1, o.gov_t / 2.0, True)
    assert o.gov_t < o.top_b


def test_mafsal_deligi(parca):
    o, _, t = parca
    b = o.top_b / 2.0
    assert U.delik_dogru(t, o.delik_d, (0, -b - 1, 0), (0, 1, 0), 2 * b + 2)


def test_delik_olculeri_uretime_gore():
    assert R.SATIN.delik_d == pytest.approx(3.0) and R.SATIN.dis_d == pytest.approx(3.0)
    assert R.BASKI.delik_d == pytest.approx(P.M3_DELIK) and R.BASKI.dis_d == pytest.approx(P.M3_KILAVUZ)


@pytest.mark.parametrize("aci", [0.0, 10.0, -10.0])
@pytest.mark.parametrize("eksen", list(R.SALINIM_EKSENLERI.values()))
def test_govde_top_kesismez(parca, aci, eksen):
    _, g, t = parca
    assert R.kesisim_hacmi(R.egik(g, eksen, aci), t) <= R.EPS_HACIM


def test_top_yuvadan_cikmaz(parca):
    o, _, _ = parca
    assert o.bogaz_r < o.kure_d / 2.0 < o.yuva_r


def test_genel_salinim_hedefi_karsilanir(parca):
    o, _, _ = parca
    assert min(R.salinim_siniri(o).values()) >= P.ROTIL_SALINIM_HEDEF


def test_baski_pedi_ayrik_ve_tek_bos_katman():
    o = R.BASKI
    p, g, t = R.ped_yerel(o), R.govde_yerel(o), R.top_yerel(o)
    assert p.val().isValid()
    assert p.val().distance(g.val()) == pytest.approx(o.ped_bosluk, abs=1e-6)
    assert p.val().distance(t.val()) >= 0.5
    bos = (o.top_b - o.gov_t) / 2.0 - o.ped_t       # ped ustu - govde alti
    assert P.ROTIL_BASKI_KATMAN - 1e-9 <= bos < 2 * P.ROTIL_BASKI_KATMAN


def test_satin_uretimde_ped_yok():
    with pytest.raises(ValueError):
        R.ped_yerel(R.SATIN)


def test_montaj_arayuzu_korunur():
    bs = biyel_parcalari(200.0, 0.0, 0.0)
    assert set(bs) == {"biyel", "rotil_kol", "rotil_ayar"}
    for k in ("rotil_kol", "rotil_ayar"):
        ys = [v.Y for v in bs[k].val().Vertices()]
        assert min(ys) == pytest.approx(P.KOL_T / 2.0, abs=1e-6)
        assert max(ys) == pytest.approx(P.KOL_T / 2.0 + P.ROTIL_GOV_B, abs=1e-6)
        assert len(bs[k].val().Solids()) == 2


@pytest.mark.parametrize("phi", [-30.0, 0.0, 30.0])
def test_biyel_cubugu_rotile_e_kadar_girer(phi):
    from kinematik import theta_kiris
    o = R.aktif()
    bs = biyel_parcalari(200.0, phi, theta_kiris(200.0, phi))
    boy = bs["biyel"].val().Volume() / (math.pi * (P.BIYEL_D / 2.0) ** 2)
    assert boy == pytest.approx(U.biyel_cubugu(o), abs=0.05)
    # cubuk yalniz dis/kilavuz deliginde govdeyle ortusur (dis acma payi), topa degmez
    pay = math.pi / 4.0 * (P.BIYEL_D ** 2 - o.dis_d ** 2) * P.ROTIL_CUBUK_E
    for k in ("rotil_kol", "rotil_ayar"):
        assert R.kesisim_hacmi(bs["biyel"], bs[k]) <= pay + 1e-3


def test_kesit_step_iki_kati(tmp_path):
    yol = str(tmp_path / "k.step")
    R.montaj("k", R.BASKI, R.kesit(R.govde_yerel(R.BASKI)), R.kesit(R.top_yerel(R.BASKI))).export(yol, "STEP")
    assert len(cq.importers.importStep(yol).solids().vals()) == 2
