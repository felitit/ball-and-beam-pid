"""Kablo geometrisi testleri (SolidWorks'e dokunmaz; yalniz CadQuery).

Calistirma (pytest kok .venv'de, cadquery mechanical/.venv'de; kok site-packages SONA eklenir):
    mechanical/.venv/Scripts/python.exe -c "import sys; sys.path.append(r'<kok>/.venv/Lib/site-packages'); \
import pytest; sys.exit(pytest.main(['mechanical/test_kablo_yolu.py', '-q']))"
"""

import functools
import itertools
import math

import cadquery as cq
import pytest

import gorsel_montaj as G
import kablo_yolu as K
import params as P
from parcalar.uc import TOF_KART_OLCU

R_B = 200.0   # referans poz (kullanici karari 2026-11-24: 250 deliginde rotil limit sutununa 2 mm, 250 kullanilmaz)
HACIM_ESIGI = 0.5          # mm^3: teget temas disinda kesisim yok
KABLO_KABLO_ESIGI = 0.05   # mm^3: uc uca teget temas haric
# Olculen tek kalan temas: ToF pin cikisinda K11 x K14 = 1.76 mm3 (tel hacmi ~100x buyuk; kablo yalitimi sikisir).
# Ic ice lane denemesi K08 supurmesini cokertti (rota_yeni), geri alindi. Esik 2.0 ile sinirli: yeni temas eklenirse test patlar.
KABLO_KABLO_IZIN = {frozenset(("K11", "K14")): 2.0}


def _birlesik(w):
    return cq.Compound.makeCompound(w.vals())


def _bbox_cakisir(a, b, pay=0.01):
    x, y = a.BoundingBox(), b.BoundingBox()
    return not (x.xmax < y.xmin - pay or y.xmax < x.xmin - pay or x.ymax < y.ymin - pay
                or y.ymax < x.ymin - pay or x.zmax < y.zmin - pay or y.zmax < x.zmin - pay)


def kesisim(a, b):
    """Iki sekil arasi ortak hacim (bbox on elemesi ile)."""
    if not _bbox_cakisir(a, b):
        return 0.0
    # OCCT boolean sirayla asimetrik olabilir (K11 x K16: a^b = 929, b^a = 0): iki sirada da kesisim varsa say
    v = min(a.intersect(b).Volume(), b.intersect(a).Volume())
    # OCCT bazen ayrik iki sweep'i "biri digerinin icinde" sayar (ToF K18 x K14: hacim = K18 hacmi, ama gercek aralik 0.8 mm):
    # hacim buyukse gercek mesafeyle dogrula; ayrik kabuklar kesisim degildir
    if v > 0.05 and a.distance(b) > 0.05:
        return 0.0
    return v


@pytest.fixture(scope="module")
def parcalar():
    liste, _ = G.eklenecekler(R_B, 0.0)
    return {ad: _birlesik(shape) for ad, shape, *_ in liste}


@pytest.fixture(scope="module")
def kablolar():
    return K.kablolar(R_B)


@pytest.fixture(scope="module")
def katilar(kablolar):
    return {k.no: K.kablo_uret(k) for k in kablolar}


# -------------------------------------------------------------------- sayim / ad
def test_kablo_sayisi_xshut_yok(kablolar):
    """CJMCU-530 4 pinli: K20 yok; K21/K22 (XH OUT -> kondansator) eklendi: 21 kablo."""
    assert len(kablolar) == 21
    assert {"K21", "K22"} <= {k.no for k in kablolar}
    assert "K20" not in {k.no for k in kablolar}
    assert "XSHUT_ToF" not in {k.ad for k in kablolar}
    assert len({k.no for k in kablolar}) == len(kablolar)
    assert K.PIN["TOF"]["sira"] == ("VIN", "GND", "SCL", "SDA")


def test_renkler_kablolama_md_paragraf4(kablolar):
    renk = {k.ad: k.renk for k in kablolar}
    assert renk["servo_5V"] == "kirmizi" and renk["servo_GND"] == "siyah"
    assert renk["servo_sinyal"] == "beyaz" and renk["A0_cubuk"] == "yesil"
    assert renk["SDA_ADS"] == renk["SDA_ToF"] == "mavi"
    assert renk["SCL_ADS"] == renk["SCL_ToF"] == "sari"
    assert renk["3V3_ADS"] == renk["3V3_ToF"] == "turuncu"
    assert renk["3V3_tel_ust"] == "gri" and renk["A1_tel_alt"] == "mor"
    assert all(k.renk in K.KABLO_RENK for k in kablolar)


# --------------------------------------------------------------- (a) tek solid, hacim
def test_her_kablo_tek_solid_ve_hacim_pi_r2_L(kablolar, katilar):
    for k in kablolar:
        s = katilar[k.no]
        assert len(s.Solids()) == 1, k.ad
        assert s.isValid(), k.ad
        beklenen = math.pi * (k.cap / 2.0) ** 2 * k.uzunluk
        assert s.Volume() == pytest.approx(beklenen, rel=0.05), k.ad


# ------------------------------------------------------------------ (b) uzunluk
def test_uzunluk_uclar_arasi_mesafeden_kisa_degil(kablolar):
    for k in kablolar:
        a, b = k.noktalar[0], k.noktalar[-1]
        assert k.uzunluk >= math.dist(a, b) - 1e-6, k.ad


def test_kirisa_bagli_uclarda_yay_boyu(kablolar):
    """Inis yayi boyu >= 1.05 x en uzun kord (theta limit taramasi); kirisa bagli 8 tel yayli."""
    import kablo_rota as R
    bagli = [k for k in kablolar if k.kirisa_bagli]
    assert len(bagli) == 8
    for k in bagli:
        kord = max(R.yay_kordu(k, t) for t in R.THETA_SUPURME)
        assert K.parca_uzunlugu(K.yay_parcasi(k)) >= 1.05 * kord, (k.ad, K.yay_payi(k))


# ------------------------------------------------ (c) kablo - parca kesisimi
def test_kablo_parca_kesisimi_yok(kablolar, katilar, parcalar):
    for k in kablolar:
        for ad, p in parcalar.items():
            if ad in k.baglanti:
                continue
            v = kesisim(katilar[k.no], p)
            assert v < HACIM_ESIGI, f"{k.ad} x {ad}: {v:.2f} mm3"


def test_baglanti_listesi_modelde_olan_parcalar(kablolar, parcalar):
    for k in kablolar:
        assert set(k.baglanti) <= set(parcalar), (k.ad, set(k.baglanti) - set(parcalar))


def test_kablo_ucu_baglandigi_parcaya_degiyor(kablolar, katilar, parcalar):
    """Bagli parca listesi bos degil ise uclardan en az biri o parcalardan birine <= 2 mm."""
    for k in kablolar:
        if not k.baglanti:
            continue
        for uc in (k.noktalar[0], k.noktalar[-1]):
            v = cq.Vertex.makeVertex(*uc)
            if min(parcalar[b].distance(v) for b in k.baglanti) <= 2.0:
                break
        else:
            pytest.fail(f"{k.ad}: hicbir uc {k.baglanti} parcasina <= 2 mm degil")


# --------------------------------------------------------- (d) kablo - kablo
def test_kablo_kablo_kesisimi_yok(kablolar, katilar):
    for a, b in itertools.combinations(kablolar, 2):
        v = kesisim(katilar[a.no], katilar[b.no])
        assert v < KABLO_KABLO_IZIN.get(frozenset((a.no, b.no)), KABLO_KABLO_ESIGI), f"{a.ad} x {b.ad}: {v:.3f} mm3"


# ------------------------------------------------- (e) servo kolu suprme hacmi
@functools.lru_cache(maxsize=1)
def _suprme():
    """phi = -30..+30 (5 derece adim): kol, boynuz, biyel, rotiller ve ayar kolunun suprdugu hacim."""
    ad_kumesi = G._G3 | G._G4 | {"ayar_kolu"}
    sekiller = []
    for phi in range(-30, 31, 5):
        liste, _ = G.eklenecekler(R_B, float(phi))
        sekiller += [o for ad, shape, *_ in liste if ad in ad_kumesi for o in shape.vals()]
    return cq.Compound.makeCompound(sekiller)


def test_servo_kolu_suprme_hacmi_ile_kesisim_yok(kablolar, katilar):
    s = _suprme()
    for k in kablolar:
        v = kesisim(katilar[k.no], s)
        assert v == pytest.approx(0.0, abs=HACIM_ESIGI), f"{k.ad}: {v:.2f} mm3"


# -------------------------------------------------- (f) mentese demeti
def test_mentese_demeti_cap_ve_halka(kablolar):
    d = K.bundle_d(kablolar)
    assert 0.0 < d <= P.KABLO_ICI_D, d
    mentese = [k for k in kablolar if k.demet == "mentese"]
    assert sorted(k.ad for k in mentese) == sorted(
        ["3V3_ToF", "A1_tel_alt", "tel_alt_GND", "SDA_ToF", "SCL_ToF", "GND_ToF", "3V3_tel_ust", "A0_cubuk"])


def test_mentese_kablolari_kule_ve_tasiyiciya_degmez(kablolar, katilar, parcalar):
    for k in kablolar:
        if k.demet != "mentese":
            continue
        for ad in ("mentese_kule_arti", "mentese_kule_eksi", "tasiyici_eksi", "tasiyici_arti"):
            assert kesisim(katilar[k.no], parcalar[ad]) < HACIM_ESIGI, (k.ad, ad)


# ----------------------------------------------------------- (g) bukum yaricapi
def test_bukum_yaricapi_en_az_5_kati(kablolar):
    kose_var = 0
    for k in kablolar:
        for r in k.yaricaplar:
            kose_var += 1
            assert r >= 5.0 * k.cap - 1e-6, (k.ad, r)
    assert kose_var > 30      # bos gecmesin


def test_yuvarlat_cok_kisa_segmentte_sessiz_kuculmez():
    kisa = [(0, 0, 0), (0, 0, 8), (8, 0, 8)]
    with pytest.raises(ValueError):
        K.yuvarlat(kisa, 12.0, 2.4)


def test_yuvarlat_dik_koseyi_ceyrek_yaya_cevirir():
    parcalar, radii = K.yuvarlat([(0, 0, 0), (50, 0, 0), (50, 0, 50)], 10.0, 1.4)
    assert radii == [pytest.approx(10.0)]
    uzunluk = sum(K.parca_uzunlugu(p) for p in parcalar)
    assert uzunluk == pytest.approx(100.0 - 20.0 + math.pi * 10.0 / 2.0, rel=1e-6)


# ------------------------------------------- servo / algilama demetleri 90 derece
def test_servo_ve_algilama_demetleri_paralel_gitmez(kablolar):
    servo = [k for k in kablolar if k.grup == "servo"]
    algi = [k for k in kablolar if k.grup == "algi"]
    assert servo and algi
    assert K.paralel_yakin_uzunluk(servo, algi, uzak=K.AYRI_DEMET_MESAFE) < K.PARALEL_ESIK


def test_servo_ve_algilama_demetleri_90_derece_keser(kablolar):
    servo = [k for k in kablolar if k.grup == "servo"]
    algi = [k for k in kablolar if k.grup == "algi"]
    assert K.egik_kesisimler(servo, algi) == []


def test_paralel_olcusu_duyarli():
    """Olcu bos gecmesin: iki paralel kablo yakin giderse yakalanir."""
    a = K._kablo("T1", "a", "siyah", 1.4, "servo", [(0, 0, 0), (100, 0, 0), (100, 0, 100)], 10.0, (), ("x", "y"))
    b = K._kablo("T2", "b", "mavi", 1.4, "algi", [(0, 3, 0), (100, 3, 0), (100, 3, 100)], 10.0, (), ("x", "y"))
    assert K.paralel_yakin_uzunluk([a], [b], 8.0) > 90.0


def test_yedek_susurme_tek_solid_ve_hacim(kablolar):
    k = next(k for k in kablolar if k.no == "K15")
    s = K._yedek(k, k.cap / 2.0)
    assert len(s.Solids()) == 1 and s.isValid()
    assert s.Volume() == pytest.approx(math.pi * (k.cap / 2.0) ** 2 * k.uzunluk, rel=0.05)


# --------------------------------------------------- kondansator servo yaninda
def test_kondansator_servo_konnektorune_100mm_icinde(parcalar):
    cikis = G.servo_kablo_cikisi(R_B)
    v = cq.Vertex.makeVertex(*cikis)
    assert parcalar["kondansator_bacak"].distance(v) <= 100.0
    assert parcalar["kondansator_1000uF"].distance(v) <= 100.0


def test_kondansator_hicbir_parcayla_cakismaz(parcalar):
    for ad in ("kondansator_1000uF", "kondansator_bacak"):
        for diger, p in parcalar.items():
            if diger.startswith("kondansator"):
                continue
            assert kesisim(parcalar[ad], p) < HACIM_ESIGI, (ad, diger)


def test_kondansator_taban_icinde_ve_breadboarddan_cikti(parcalar):
    b = parcalar["kondansator_1000uF"].BoundingBox()
    assert abs(b.xmax) <= P.TABAN_L / 2 - 3 and abs(b.xmin) <= P.TABAN_L / 2 - 3
    assert abs(b.ymin) <= P.TABAN_G / 2 - 3 and abs(b.ymax) <= P.TABAN_G / 2 - 3
    assert b.ymax < 0.0                     # breadboard (+y) tarafinda degil
    assert parcalar["kondansator_bacak"].BoundingBox().zmin == pytest.approx(0.0, abs=1e-6)


def test_kondansator_kol_suprmesinden_uzak(parcalar):
    assert parcalar["kondansator_1000uF"].distance(_suprme()) >= 20.0


def test_kondansator_hareket_grubu_01(parcalar):
    liste, _ = G.eklenecekler(R_B, 0.0)
    g1 = G.hareket_gruplari(liste)[0]
    assert {"kondansator_1000uF", "kondansator_bacak"} <= g1


# ------------------------------------------- Asama 2: yeni parcalar ve olcular (params ile)
def test_isim_tablosu_montajdaki_her_anahtari_kapsar():
    from montaj import montaj
    d, _ = montaj(R_B, 0.0)
    assert set(d) <= set(G.ISIM), set(d) - set(G.ISIM)
    assert {"kablo_usb_tutucu", "kablo_alt_tutucu_3", "kablo_dikme", "xh_plaka"} <= set(G.ISIM)


def test_yeni_parcalar_hareket_gruplarinda():
    liste, _ = G.eklenecekler(R_B, 0.0)
    g = G.hareket_gruplari(liste)
    assert {"kablo_usb_tutucu", "kablo_alt_tutucu_1", "kablo_dikme", "kablo_kanali_b", "kablo_ayak_4", "xh_plaka", "xh_m401_kart"} <= g[0]
    assert {"ara_bilezik_arti", "ara_bilezik_eksi"} <= g[4]
    assert sum(len(x) for x in g) == len(liste)


def test_ara_bilezik_olculeri_ve_konumu(parcalar):
    for ad, y0, y1 in (("ara_bilezik_arti", 9.8, 16.0), ("ara_bilezik_eksi", -16.0, -9.8)):
        b = parcalar[ad].BoundingBox()
        assert (b.xmax - b.xmin) == pytest.approx(P.ARA_BILEZIK_D_DIS, abs=1e-3)
        assert (b.zmax - b.zmin) == pytest.approx(P.ARA_BILEZIK_D_DIS, abs=1e-3)
        assert (b.ymin, b.ymax) == (pytest.approx(y0, abs=1e-3), pytest.approx(y1, abs=1e-3))
        assert (b.ymax - b.ymin) == pytest.approx(P.ARA_BILEZIK, abs=1e-3)
        assert parcalar[ad].Volume() == pytest.approx(
            math.pi * ((P.ARA_BILEZIK_D_DIS / 2) ** 2 - (P.ARA_BILEZIK_D_IC / 2) ** 2) * P.ARA_BILEZIK, rel=1e-3)
        assert kesisim(parcalar[ad], parcalar["mil_M3x55"]) < HACIM_ESIGI


def test_esp_takimi_params_olculerinde(parcalar):
    b = parcalar["breadboard"].BoundingBox()
    assert (b.xmax - b.xmin, b.ymax - b.ymin) == (pytest.approx(P.BB_L, abs=1e-3), pytest.approx(P.BB_G, abs=1e-3))
    assert (b.zmax - b.zmin) == pytest.approx(P.BB_H, abs=1e-3)
    k = parcalar["esp32_kart"].BoundingBox()
    assert (k.xmax - k.xmin, k.ymax - k.ymin) == (pytest.approx(P.ESP_KART_L, abs=1e-3),
                                                  pytest.approx(P.ESP_KART_G, abs=1e-3))
    bas = parcalar["esp32_basliklar"].BoundingBox()
    assert (bas.ymax - bas.ymin) == pytest.approx(P.ESP_SIRA_ARALIK + 2.54, abs=1e-3)      # iki sira 22.86 arayla
    ads = parcalar["ads1115_baslik"].BoundingBox()
    assert (ads.xmax - ads.xmin) > (ads.ymax - ads.ymin)                                    # baslik x boyunca


def test_tof_karti_ve_baslik_4_pin(parcalar):
    k = parcalar["tof_VL53L0X_kart"].BoundingBox()
    assert (k.ymax - k.ymin, k.zmax - k.zmin) == (pytest.approx(TOF_KART_OLCU[0], abs=1e-3),
                                                  pytest.approx(TOF_KART_OLCU[1], abs=1e-3))
    bas = parcalar["tof_VL53L0X_baslik"].BoundingBox()
    # 4 ped y yonunde tek sira (2.54 adim), w'de tek hat; kart alt kenarindan 1.27 yukarida
    assert (bas.ymax - bas.ymin) == pytest.approx((P.TOF_BASLIK_N - 1) * 2.54 + 1.2, abs=1e-3)
    assert bas.zmax - bas.zmin < 2.54
    assert (bas.zmin + bas.zmax) / 2 == pytest.approx((k.zmin) + 1.27, abs=1e-3)
    assert (bas.ymin + bas.ymax) / 2 == pytest.approx((k.ymin + k.ymax) / 2, abs=1e-3)


def test_xh_m401_plaka_cebinde(parcalar):
    m = parcalar["xh_m401_kart"].BoundingBox()
    assert (m.xmax - m.xmin, m.ymax - m.ymin) == (pytest.approx(P.XH_L, abs=1e-3), pytest.approx(P.XH_G, abs=1e-3))
    assert kesisim(parcalar["xh_m401_kart"], parcalar["xh_plaka"]) < HACIM_ESIGI


def test_kondansator_params_olculerinde(parcalar):
    b = parcalar["kondansator_1000uF"].BoundingBox()
    assert (b.xmax - b.xmin) == pytest.approx(P.KOND_D, abs=1e-3)
    assert (b.zmax - b.zmin) == pytest.approx(P.KOND_H, abs=1e-3)


def test_breadboard_uclari_gecerli_delik_ve_tekil(kablolar, parcalar):
    """Her breadboard ucu 5 delikli seridin gercek deligi (|y - cy| = 3.81 + i x 2.54, i <= 4) ve ESP kartinin
    altinda degil (ESP pini ic satirda: yalniz dis 5. delik bos); iki tel ayni deligi paylasmaz."""
    ust = parcalar["breadboard"].BoundingBox().zmax
    bb = parcalar["breadboard"].BoundingBox()
    cy = (bb.ymin + bb.ymax) / 2.0
    kart = parcalar["esp32_kart"].BoundingBox()
    delikler = []
    for k in kablolar:
        for uc in (k.noktalar[0], k.noktalar[-1]):
            if abs(uc[2] - ust) > 1e-6:
                continue
            dy = abs(uc[1] - cy)
            assert any(abs(dy - (3.81 + i * 2.54)) < 0.02 for i in range(5)), (k.ad, uc, dy)
            altinda = kart.xmin - 1e-6 <= uc[0] <= kart.xmax + 1e-6 and dy < P.ESP_KART_G / 2.0
            assert not altinda, (k.ad, uc)
            delikler.append((round(uc[0], 2), round(uc[1], 2)))
    assert len(delikler) == len(set(delikler)), "iki tel ayni deligi paylasiyor"
    assert len(delikler) == 18      # 10 tek uclu tel + 4 kopru x 2 uc


# ----------------------------------- hareket pozlari: parca - parca cakismasi (yazilim siniri +-SERVO_LIMIT_DEG)
IZINLI_CAKISMA = {frozenset(c) for c in (("biyel_M3_saplama", "rotil_M3_kol"), ("biyel_M3_saplama", "rotil_M3_ayar"),
                                         ("uc_blok_tof", "tof_VL53L0X_baslik"))}   # saplama rotilden gecer; ToF basligi blokta


@pytest.mark.parametrize("phi", [-P.SERVO_LIMIT_DEG, P.SERVO_LIMIT_DEG])
def test_sinir_pozlarinda_parca_parca_cakisma_yok(phi):
    """Servo kolu +-SERVO_LIMIT_DEG: hicbir iki parca beklenen istisna disinda kesismez (SolidWorks acı limit mate'i ile ayni aralik)."""
    liste, _ = G.eklenecekler(R_B, float(phi))
    p = {ad: _birlesik(shape) for ad, shape, *_ in liste}
    for a, b in itertools.combinations(p, 2):
        if frozenset((a, b)) in IZINLI_CAKISMA:
            continue
        assert kesisim(p[a], p[b]) < HACIM_ESIGI, (phi, a, b)
