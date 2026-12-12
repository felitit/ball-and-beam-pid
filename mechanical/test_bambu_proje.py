"""Bambu Studio proje uretici testleri (CLI gerektirmez).

Calistirma (mechanical/ icinde):
    .venv/Scripts/python.exe -m pytest test_bambu_proje.py -q
"""

import io
import json
import os
import re
import zipfile
import xml.etree.ElementTree as ET

import numpy as np
import pytest

import bambu_ayar as A
import bambu_yerlesim as Y
import bambu_3mf as M
import bambu_proje as B

HERE = os.path.dirname(os.path.abspath(__file__))
BASKI_LISTESI = os.path.join(HERE, "out", "baski_listesi.md")
DISLAMA_P1S = ((0.0, 0.0, 18.0, 28.0),)


# ---------------------------------------------------------------- plaka ofseti

@pytest.mark.parametrize("adet,sutun", [(1, 1), (2, 2), (3, 2), (4, 2), (5, 3), (9, 3), (10, 4)])
def test_plaka_sutun_sayisi_bambu_kurali(adet, sutun):
    assert Y.plaka_sutun_sayisi(adet) == sutun


def test_plaka_ofseti_iki_plakada_yan_yana():
    assert Y.plaka_ofset(0, 2) == (0.0, 0.0)
    x, y = Y.plaka_ofset(1, 2)
    assert x == pytest.approx(307.2) and y == pytest.approx(0.0)


def test_plaka_ofseti_dort_plakada_satir_alta_iner():
    # kaynak: sablon CYD 4 plaka: plaka3 y-307.2, plaka4 (x+307.2, y-307.2)
    assert Y.plaka_ofset(2, 4) == pytest.approx((0.0, -307.2))
    assert Y.plaka_ofset(3, 4) == pytest.approx((307.2, -307.2))


def test_plaka_ofseti_uc_plaka_iki_sutun():
    assert Y.plaka_ofset(2, 3) == pytest.approx((0.0, -307.2))


# ------------------------------------------------------------------- paketleme

def _ihlaller(yerler, dislama=DISLAMA_P1S):
    return Y.yerlesim_hatalari(yerler, dislama=dislama)


def test_paketle_sinir_cakisma_ve_dislama_yok():
    kutular = [Y.Kutu("a", 100, 76), Y.Kutu("b", 44, 129), Y.Kutu("c", 44, 129),
               Y.Kutu("d", 24, 15.6), Y.Kutu("e", 32, 13, brim=4), Y.Kutu("f", 32, 13, brim=4)]
    yerler = Y.paketle(kutular, dislama=DISLAMA_P1S)
    assert [y.kutu.ad for y in yerler] == [k.ad for k in kutular]
    assert _ihlaller(yerler) == []


def test_paketle_250mm_parca_x3_ve_y32den():
    kutular = [Y.Kutu("ray1", 250, 28.8), Y.Kutu("ray2", 250, 28.8), Y.Kutu("k", 22, 8.9)]
    yerler = {y.kutu.ad: y for y in Y.paketle(kutular, dislama=DISLAMA_P1S)}
    for ad in ("ray1", "ray2"):
        assert yerler[ad].x == pytest.approx(3.0)
        assert yerler[ad].y >= 32.0 - 1e-9
        assert yerler[ad].x + 250 <= 253.0 + 1e-9
    assert _ihlaller(list(yerler.values())) == []


def test_paketle_brimli_nesne_kenardan_brim_payi_kadar_iceride():
    yerler = Y.paketle([Y.Kutu("abs", 100, 76, brim=5)], dislama=DISLAMA_P1S)
    assert yerler[0].x >= 4 + 5 - 1e-9 and yerler[0].y >= 4 + 5 - 1e-9


def test_paketle_brimli_cift_arasi_en_az_12():
    yerler = Y.paketle([Y.Kutu("p", 32, 13, brim=4), Y.Kutu("q", 32, 13, brim=4)])
    assert Y.bosluk(yerler[0], yerler[1]) >= 12.0 - 1e-9


def test_paketle_dislama_alanina_girmez():
    # tek kucuk parca: dislama yoksa kosede (4,4), varsa 18x28 alanin disinda
    yerler = Y.paketle([Y.Kutu("k", 10, 10)], dislama=DISLAMA_P1S)
    y = yerler[0]
    assert y.x >= 18 or y.y >= 28
    assert _ihlaller(yerler) == []
    serbest = Y.paketle([Y.Kutu("k", 10, 10)], dislama=())
    assert (serbest[0].x, serbest[0].y) == pytest.approx((4.0, 4.0))


def test_paketle_deterministik():
    kutular = [Y.Kutu("a", 90, 62), Y.Kutu("b", 68.5, 28.8), Y.Kutu("c", 16, 16)]
    assert Y.paketle(kutular, dislama=DISLAMA_P1S) == Y.paketle(kutular, dislama=DISLAMA_P1S)


def test_paketle_sigmayan_yoksa_hata_verir():
    with pytest.raises(ValueError):
        Y.paketle([Y.Kutu("dev", 300, 10)], dislama=DISLAMA_P1S)
    with pytest.raises(ValueError):
        Y.paketle([Y.Kutu(f"b{i}", 200, 200) for i in range(3)], dislama=DISLAMA_P1S)


def test_yerlesim_hatalari_ihlali_yakalar():
    a = Y.Yer(Y.Kutu("a", 50, 50), 4.0, 40.0)
    b = Y.Yer(Y.Kutu("b", 50, 50), 50.0, 40.0)           # a ile cakisir
    assert any("cakisma" in h for h in Y.yerlesim_hatalari([a, b], dislama=()))
    c = Y.Yer(Y.Kutu("c", 20, 20), 2.0, 2.0)             # kenar + dislama
    hatalar = Y.yerlesim_hatalari([c], dislama=DISLAMA_P1S)
    assert any("kenar" in h for h in hatalar) and any("dislama" in h for h in hatalar)


# ------------------------------------------------------------------ 3MF yazici

def _kup(w=20.0, d=10.0, h=5.0):
    v = np.array([(0, 0, 0), (w, 0, 0), (w, d, 0), (0, d, 0),
                  (0, 0, h), (w, 0, h), (w, d, h), (0, d, h)], dtype=float)
    t = np.array([(0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4),
                  (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7)])
    return M.Mesh(v, t)


AYAR = {"from": "project", "name": "project_settings", "curr_bed_type": "Textured PEI Plate",
        "different_settings_to_system": ["", "", ""]}
AYAR_P1S_PLA_ABS = {"pla": AYAR, "abs": AYAR}
NS = {"c": "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"}


def _ornek_zip(tmp_path):
    nesneler = [
        M.Nesne("a", "kup", 10.0, 20.0, 0, (("layer_height", "0.16"), ("wall_loops", "3"))),
        M.Nesne("a_2", "kup", 50.0, 20.0, 0, (("brim_type", "no_brim"),)),
        M.Nesne("b", "kup", 10.0, 30.0, 1, (("brim_type", "outer_only"), ("brim_width", "5"))),
    ]
    yol = tmp_path / "ornek.3mf"
    M.proje_yaz(str(yol), {"kup": _kup()}, nesneler, ["Plaka bir", "Plaka iki"], AYAR)
    return yol, zipfile.ZipFile(yol)


def test_3mf_zorunlu_dosyalar_ve_gecerli_xml(tmp_path):
    _, z = _ornek_zip(tmp_path)
    ad = set(z.namelist())
    for gerekli in ("[Content_Types].xml", "_rels/.rels", "3D/3dmodel.model",
                    "3D/_rels/3dmodel.model.rels", "3D/Objects/object_1.model",
                    "Metadata/model_settings.config", "Metadata/project_settings.config"):
        assert gerekli in ad
    assert not any(n.endswith(".gcode") for n in ad)
    for n in ad:
        if n.endswith((".xml", ".rels", ".model", "model_settings.config")):
            ET.fromstring(z.read(n))
    assert json.loads(z.read("Metadata/project_settings.config"))["curr_bed_type"] == "Textured PEI Plate"


def test_3mf_nesne_sayisi_ve_plaka_atamasi(tmp_path):
    _, z = _ornek_zip(tmp_path)
    model = ET.fromstring(z.read("3D/3dmodel.model"))
    assert len(model.findall("c:resources/c:object", NS)) == 3
    assert len(model.findall("c:build/c:item", NS)) == 3
    ayar = ET.fromstring(z.read("Metadata/model_settings.config"))
    plakalar = ayar.findall("plate")
    adlar = [p.find("metadata[@key='plater_name']").get("value") for p in plakalar]
    assert adlar == ["Plaka bir", "Plaka iki"]
    sayilar = [len(p.findall("model_instance")) for p in plakalar]
    assert sayilar == [2, 1]


def test_3mf_build_donusumu_plaka_ofseti_ve_konum(tmp_path):
    _, z = _ornek_zip(tmp_path)
    model = ET.fromstring(z.read("3D/3dmodel.model"))
    ceviriler = []
    for item in model.findall("c:build/c:item", NS):
        t = [float(s) for s in item.get("transform").split()]
        assert t[:9] == [1, 0, 0, 0, 1, 0, 0, 0, 1]      # dondurme yok
        ceviriler.append(tuple(t[9:]))
    assert ceviriler[0] == pytest.approx((10.0, 20.0, 0.0))
    assert ceviriler[2] == pytest.approx((307.2 + 10.0, 30.0, 0.0))   # plaka 2 = x+307.2


def test_3mf_nesne_ayarlari_model_settings_icinde(tmp_path):
    _, z = _ornek_zip(tmp_path)
    ayar = ET.fromstring(z.read("Metadata/model_settings.config"))
    nesne = ayar.findall("object")
    assert len(nesne) == 3
    anahtarlar = {m.get("key"): m.get("value") for m in nesne[0].findall("metadata")}
    assert anahtarlar["layer_height"] == "0.16" and anahtarlar["wall_loops"] == "3"
    ids = {o.get("id") for o in nesne}
    inst = {m.get("value") for p in ayar.findall("plate")
            for mi in p.findall("model_instance") for m in mi.findall("metadata[@key='object_id']")}
    assert inst == ids


def test_3mf_uygulama_bambu_ve_kisisel_veri_yok(tmp_path):
    _, z = _ornek_zip(tmp_path)
    model = z.read("3D/3dmodel.model").decode()
    assert "BambuStudio-" in model
    assert re.search(r'name="DesignerUserId"></metadata>|name="DesignerUserId"/>', model)
    for n in z.namelist():
        icerik = z.read(n).decode("utf-8", "ignore")
        assert A.kisisel_tara(icerik) == [], n   # kullanici adi/hesap kimligi calisma aninda turetilir


def test_3mf_ayni_girdi_ayni_bayt(tmp_path):
    yol, z = _ornek_zip(tmp_path)
    z.close()
    ilk = yol.read_bytes()
    yol.unlink()
    _ornek_zip(tmp_path)
    assert yol.read_bytes() == ilk


def test_mesh_geri_okuma_ortak_kose_ve_taban_alani(tmp_path):
    yol = tmp_path / "m.3mf"
    M.proje_yaz(str(yol), {"kup": _kup(20, 10, 5)}, [M.Nesne("a", "kup", 0, 0, 0, ())], ["P"], AYAR)
    z = zipfile.ZipFile(yol)
    mesh = M.mesh_oku_xml(z.read("3D/Objects/object_1.model"))
    assert len(mesh.v) == 8 and len(mesh.t) == 12
    assert M.taban_alani(mesh) == pytest.approx(200.0)
    assert M.sinirlar(mesh)[1] == pytest.approx((20.0, 10.0, 5.0))


def test_mesh_oku_tekrarli_koseleri_birlestirir(tmp_path):
    # cadquery 3mf'i her yuz icin ayri kose yazar: 12 ucgen -> 36 kose
    xml = ET.Element("model", xmlns=NS["c"])
    res = ET.SubElement(xml, "resources")
    obj = ET.SubElement(res, "object", id="0")
    mesh = ET.SubElement(obj, "mesh")
    vs = ET.SubElement(mesh, "vertices")
    ts = ET.SubElement(mesh, "triangles")
    kup = _kup()
    for i, tri in enumerate(kup.t):
        for p in tri:
            x, y, z = kup.v[p]
            ET.SubElement(vs, "vertex", x=str(x), y=str(y), z=str(z))
        ET.SubElement(ts, "triangle", v1=str(3 * i), v2=str(3 * i + 1), v3=str(3 * i + 2))
    mesh2 = M.mesh_oku_xml(ET.tostring(xml))
    assert len(mesh2.v) == 8 and len(mesh2.t) == 12


# ----------------------------------------------------------------- proje plani

def _baski_listesi_adetleri():
    adet = {}
    for satir in open(BASKI_LISTESI, encoding="utf-8"):
        h = [s.strip() for s in satir.strip().strip("|").split("|")]
        if len(h) > 2 and re.fullmatch(r"[a-z]_[a-z0-9_]+", h[0]) and h[1].isdigit():
            adet[h[0]] = int(h[1])
    return adet


def test_proje_nesne_sayilari():
    sayilar = {p.dosya: sum(a for pl in p.plakalar for _, a in pl.parcalar) for p in B.PROJELER}
    assert sayilar == {"01_Kalibrasyon_PLA.3mf": 1, "02_ABS_Kupon_Tahrik.3mf": 4,
                       "03_Kiris_Ust_PLA.3mf": 9, "04_Alt_Yapi_PLA.3mf": 15,
                       "05_Elektronik_PLA.3mf": 8, "06_Kablo_Yollari_PLA.3mf": 24}


def test_proje_adetleri_baski_listesiyle_ayni():
    toplam = {}
    for p in B.PROJELER:
        for pl in p.plakalar:
            for ad, a in pl.parcalar:
                toplam[ad] = toplam.get(ad, 0) + a
    assert toplam == _baski_listesi_adetleri()


def test_plaka_etiketleri_aynen():
    etiketler = [pl.etiket for p in B.PROJELER for pl in p.plakalar]
    assert etiketler == [
        "01 Kupon PLA [HEMEN]",
        "01 Kupon ABS [HEMEN]", "02 Tahrik ABS [OLCUM SONRASI]",
        "01 Kafes + uc blok [KUPON SONRASI]", "02 Ray [KUPON + CITA OLCUSU SONRASI]",
        "03 Tunel [KUPON + CITA OLCUSU SONRASI]",
        "01 Mentese + limit [KUPON SONRASI]",
        "01 ESP32 + XH + ToF + bilezik [OLCUM SONRASI]",
        "01 Kablo klips + kanal + gromet [KUPON SONRASI]", "02 Taban ayaklari [KUPON SONRASI]"]


def test_filament_yalniz_02_abs():
    assert {p.dosya: p.filament for p in B.PROJELER} == {
        "01_Kalibrasyon_PLA.3mf": "pla", "02_ABS_Kupon_Tahrik.3mf": "abs",
        "03_Kiris_Ust_PLA.3mf": "pla", "04_Alt_Yapi_PLA.3mf": "pla",
        "05_Elektronik_PLA.3mf": "pla", "06_Kablo_Yollari_PLA.3mf": "pla"}


@pytest.mark.parametrize("ad,beklenen", [
    ("a_test_kuponu", {"layer_height": "0.16", "wall_loops": "3", "sparse_infill_density": "15%"}),
    ("e_ray_tasiyici", {"layer_height": "0.16", "wall_loops": "3", "sparse_infill_density": "20%",
                        "brim_type": "no_brim"}),
    ("g_limit_ayagi", {"layer_height": "0.2", "wall_loops": "4", "sparse_infill_density": "25%",
                       "brim_type": "outer_only", "brim_width": "4"}),
    ("g_tampon_pedi", {"layer_height": "0.2", "wall_loops": "3", "sparse_infill_density": "100%"}),
    ("g_uc_blok_tof", {"layer_height": "0.16", "wall_loops": "4", "enable_support": "0"}),
    ("g_tof_halka", {"layer_height": "0.2", "wall_loops": "2", "sparse_infill_density": "100%"}),
    ("c_servo_yatagi", {"layer_height": "0.2", "wall_loops": "4", "sparse_infill_density": "35%",
                        "brim_type": "outer_only", "brim_width": "5"}),
])
def test_parca_ayarlari(ad, beklenen):
    ayar = dict(B.nesne_ayarlari(ad))
    for k, v in beklenen.items():
        assert ayar[k] == v, (ad, k)


def test_her_parca_brim_tipi_acik_yazilir():
    assert len(B.PARCA_AYAR) == 30
    for ad in B.PARCA_AYAR:
        assert dict(B.nesne_ayarlari(ad))["brim_type"] in ("no_brim", "outer_only")


def test_olcu_bekleyen_parcalar_ayri_plakada_kritik_yol_sirasi():
    import bambu_rapor as R
    from test_takip_xlsx import _sahte_sirali
    sirali = _sahte_sirali()                       # R.sirali_plakalar gercek ciktisi
    plakalar = [pl for _, pl, _ in sirali]
    bekleyen = {ad for pl in plakalar for ad in B.olcu_bekleyenler(pl)}
    assert bekleyen == set(B.OLCU_BEKLEYEN)           # her bekleyen parca bir plakada
    kupon = [pl for pl in plakalar if "[HEMEN]" in pl.etiket]
    assert [pl for pl in plakalar[:len(kupon)]] == kupon          # kuponlar en basta
    for pl in plakalar:
        beklenen = 2 if B.olcu_bekleyenler(pl) else (0 if "[HEMEN]" in pl.etiket else 1)
        assert R.durum(pl)[0] == beklenen
    # her plaka kritik yol listesinde, sira listeyle birebir (yeni plaka listeye eklenmeden gecmez)
    sira_ad = [pl.etiket.split(" [")[0] for pl in plakalar]
    assert sira_ad == list(R.KRITIK_YOL)
    # sensor go/no-go parcalari (kafes, ray, tunel) kablo yollarindan once
    assert max(map(sira_ad.index, ("01 Kafes + uc blok", "02 Ray", "03 Tunel"))) \
        < sira_ad.index("01 Kablo klips + kanal + gromet")


def test_tof_plaka_adi_destek_notu_tasir():
    pl = B.PROJELER[4].plakalar[0]
    assert pl.etiket == "01 ESP32 + XH + ToF + bilezik [OLCUM SONRASI]"
    assert B.plaka_adi(pl).startswith(pl.etiket) and "destek" in B.plaka_adi(pl).lower()
    assert B.plaka_adi(B.PROJELER[0].plakalar[0]) == "01 Kupon PLA [HEMEN]"


MESH_VAR = os.path.isdir(os.path.join(HERE, "out", "3mf"))


@pytest.mark.skipif(not MESH_VAR, reason="out/3mf yok")
@pytest.mark.parametrize("proje", B.PROJELER, ids=lambda p: p.dosya)
def test_gercek_yerlesim_temiz_ve_plaka_ici(proje):
    meshler = B.meshleri_yukle()
    for pl in proje.plakalar:
        kutular = B.plaka_kutulari(pl, meshler)
        yerler = Y.paketle(kutular, dislama=Y.P1S_DISLAMA)
        assert Y.yerlesim_hatalari(yerler, dislama=Y.P1S_DISLAMA) == [], pl.etiket


@pytest.mark.skipif(not MESH_VAR, reason="out/3mf yok")
def test_uret_bes_dosya_ve_sayilar(tmp_path):
    sonuc = B.uret_hepsi(str(tmp_path), AYAR_P1S_PLA_ABS)
    assert sorted(os.path.basename(s) for s in sonuc) == sorted(p.dosya for p in B.PROJELER)
    beklenen = {"01": 1, "02": 4, "03": 9, "04": 15, "05": 8, "06": 24}
    for yol in sonuc:
        z = zipfile.ZipFile(yol)
        model = ET.fromstring(z.read("3D/3dmodel.model"))
        n = len(model.findall("c:build/c:item", NS))
        assert n == beklenen[os.path.basename(yol)[:2]]
        assert not any(x.endswith(".gcode") for x in z.namelist())


def test_3mf_farkli_mesh_dosyalari_benzersiz_nesne_kimligi_tasir(tmp_path):
    # Bambu yukleyicisi bilesen objectid'sini dosyadan bagimsiz cozer: kimlikler benzersiz olmali
    nesneler = [M.Nesne("a", "kup", 0, 0, 0, ()), M.Nesne("b", "uzun", 40, 0, 0, ())]
    yol = tmp_path / "iki.3mf"
    M.proje_yaz(str(yol), {"kup": _kup(), "uzun": _kup(60, 5, 5)}, nesneler, ["P"], AYAR)
    z = zipfile.ZipFile(yol)
    model = ET.fromstring(z.read("3D/3dmodel.model"))
    bilesenler = model.findall("c:resources/c:object/c:components/c:component", NS)
    yollar = [b.get("{http://schemas.microsoft.com/3dmanufacturing/production/2015/06}path") for b in bilesenler]
    kimlikler = [b.get("objectid") for b in bilesenler]
    assert len(set(kimlikler)) == 2 and len(set(yollar)) == 2
    for yol_, kim in zip(yollar, kimlikler):
        alt = ET.fromstring(z.read(yol_.lstrip("/")))
        assert [o.get("id") for o in alt.findall("c:resources/c:object", NS)] == [kim]
    ayar = ET.fromstring(z.read("Metadata/model_settings.config"))
    parcalar = [p.get("id") for p in ayar.findall("object/part")]
    assert parcalar == kimlikler


# ------------------------------------------------- dogrulama / ayar yardimcilari

def test_gcode_kanit_brim_ve_katman_adimlari(tmp_path):
    import bambu_dogrula as D
    g = tmp_path / "p.gcode"
    g.write_text("; FEATURE: Brim\n; Z_HEIGHT: 0.2\n; Z_HEIGHT: 0.36\n; Z_HEIGHT: 0.52\n", encoding="utf-8")
    kanit = D.gcode_kanit(str(g))
    assert kanit["brim"] is True and kanit["adimlar"] == [0.16] and kanit["katman_sayisi"] == 3
    g.write_text("; Z_HEIGHT: 0.2\n; Z_HEIGHT: 0.4\n", encoding="utf-8")
    assert D.gcode_kanit(str(g))["brim"] is False


def test_plaka_kontrolleri_dunya_koordinatini_plaka_yerele_cevirir():
    import bambu_dogrula as D
    plan = [M.Nesne("a", "kup", 30.0, 40.0, 1, ())]
    plaka = {"id": 2, "nesneler": [("a", 307.2 + 30.0, 40.0, 20.0, 10.0, 5.0)]}
    assert D.plaka_kontrolleri(plaka, plan, {}, 2, DISLAMA_P1S) == []
    kayik = {"id": 2, "nesneler": [("a", 307.2 + 31.0, 40.0, 20.0, 10.0, 5.0)]}
    assert any("plandan farkli" in h for h in D.plaka_kontrolleri(kayik, plan, {}, 2, DISLAMA_P1S))
    disarda = {"id": 2, "nesneler": [("a", 307.2 + 250.0, 40.0, 20.0, 10.0, 5.0)]}
    assert any("kenar" in h for h in D.plaka_kontrolleri(disarda, plan, {}, 2, DISLAMA_P1S))


def test_plaka_sonuclari_result_json_okur():
    import bambu_dogrula as D
    sonuc = {"sliced_plates": [{"id": 1, "total_predication": 600.0, "warning_message": "",
                                "filaments": [{"total_used_g": 3.5}],
                                "objects": [{"name": "a", "bbox": {"x": 1.0, "y": 2.0, "width": 3.0,
                                                                   "depth": 4.0, "height": 5.0}}]}]}
    p = D.plaka_sonuclari(sonuc)[0]
    assert p["saniye"] == 600.0 and p["gram"] == 3.5 and p["nesneler"] == [("a", 1.0, 2.0, 3.0, 4.0, 5.0)]


def test_preset_zinciri_duzlestirilir_cocuk_ustun(tmp_path):

    (tmp_path / "process").mkdir()
    (tmp_path / "process" / "taban.json").write_text(json.dumps({"a": "1", "b": "2"}), encoding="utf-8")
    (tmp_path / "process" / "cocuk.json").write_text(
        json.dumps({"inherits": "taban", "b": "3", "name": "cocuk"}), encoding="utf-8")
    d = A.duzlestir("process", "cocuk", str(tmp_path))
    assert d == {"a": "1", "b": "3", "name": "cocuk"}


def test_kisisel_tara_hesap_kimligi_ve_yol_yakalar():

    assert A.kisisel_tara('<metadata name="DesignerUserId">123456789</metadata>')
    assert A.kisisel_tara("dosya C:/Users/biri/x.step")
    assert A.kisisel_tara('<metadata name="DesignerUserId"></metadata>') == []


@pytest.mark.skipif(not MESH_VAR, reason="out/3mf yok")
def test_uretim_tekrarlanabilir_ayni_bayt(tmp_path):
    a = B.uret_hepsi(str(tmp_path / "a"), AYAR_P1S_PLA_ABS)
    b = B.uret_hepsi(str(tmp_path / "b"), AYAR_P1S_PLA_ABS)
    for x, y in zip(a, b):
        assert open(x, "rb").read() == open(y, "rb").read()
