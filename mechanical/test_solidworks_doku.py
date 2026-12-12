"""SolidWorks doku/kablo/onizleme saf mantik testleri (SolidWorks'e dokunmaz).

Calistirma: mechanical/.venv/Scripts/python.exe -m pytest mechanical/test_solidworks_doku.py -q
"""

import json
import os

import numpy as np
import pytest

import solidworks_doku as D
import solidworks_kablo as KB
import solidworks_montaj as M
import solidworks_onizleme as O


# ------------------------------------------------------------------ p2m yol dogrulama
def test_p2m_eksikleri_var_olmayan_yollari_listeler():
    var = {os.path.join("kok", "a", "x.p2m")}
    eksik = D.p2m_eksikleri("kok", ["a/x.p2m", "b/y.p2m"], var_mi=lambda p: p in var)
    assert eksik == ["b/y.p2m"]


def test_p2m_dogrula_eksik_varsa_hata_verir_ve_hepsini_yazar():
    with pytest.raises(RuntimeError, match="b/y.p2m") as e:
        D.p2m_dogrula("kok", ["a/x.p2m", "b/y.p2m", "c/z.p2m"], var_mi=lambda p: p.endswith("x.p2m"))
    assert "c/z.p2m" in str(e.value)


def test_p2m_dogrula_hepsi_varsa_sessiz():
    D.p2m_dogrula("kok", ["a/x.p2m"], var_mi=lambda p: True)


def test_tum_gerekli_p2m_listesi_wood_organic_oneki_kullanir():
    gerekenler = D.gerekli_p2m()
    assert "organic/wood/pine/unfinished pine 2d.p2m" in gerekenler
    assert "organic/wood/birch/unfinished birch 2d.p2m" in gerekenler
    assert all(not g.startswith("wood/") for g in gerekenler)


def test_p2m_eslemesi_tum_renk_anahtarlarini_kapsar():
    renkler = {"kiris", "mdf", "celik", "tel", "pirinc", "pla_beyaz", "pla_gri", "petg_koyu", "servo",
               "boynuz", "tpu", "pcb_yesil", "pcb_mavi", "siyah", "metal_kutu", "breadboard", "klemens",
               "kondansator"}
    assert renkler <= set(D.P2M)
    assert D.P2M["tel"] == "metal/nickel/satin finish nickel.p2m"
    assert D.P2M["breadboard"].endswith("cream satin finish plastic.p2m")


def test_parca_p2m_ada_gore_ozel_rulman_bilye_cilali_celik():
    assert D.parca_p2m("bilye", "celik") == "metal/steel/polished steel.p2m"
    assert D.parca_p2m("herhangi", "celik") == "metal/steel/satin finish stainless steel.p2m"


def test_parca_p2m_bilinmeyen_renk_hata():
    with pytest.raises(KeyError):
        D.parca_p2m("x", "yok_renk")


# ------------------------------------------------------------------ malzeme dizini
def test_malzeme_dizini_oncelik_arg_sonra_env_sonra_exe(tmp_path):
    a, b, c = (tmp_path / n / "data" / "graphics" / "Materials" for n in "abc")
    for p in (a, b, c):
        p.mkdir(parents=True)
    assert D.malzeme_dizini(str(tmp_path / "c"), ortam={"SW_MALZEME_DIZINI": str(b)}, arg=str(a)) == str(a)
    assert D.malzeme_dizini(str(tmp_path / "c"), ortam={"SW_MALZEME_DIZINI": str(b)}) == str(b)
    assert D.malzeme_dizini(str(tmp_path / "c"), ortam={}) == str(c)


def test_malzeme_dizini_bulunamazsa_hata(tmp_path):
    with pytest.raises(RuntimeError):
        D.malzeme_dizini(str(tmp_path / "yok"), ortam={})


# ------------------------------------------------------------------ kablo eslemesi
def _json(tmp_path, kablolar):
    p = tmp_path / "kablo_listesi.json"
    p.write_text(json.dumps({"kablolar": kablolar}), encoding="utf-8")
    return str(p)


def _kayit(no, ad, rgb, p2m, step):
    return dict(no=no, ad=ad, renk="x", rgb=rgb, p2m_oneri=p2m, step=step)


def test_kablo_oku_p2m_varsa_p2m_yoksa_rgb(tmp_path):
    yol = _json(tmp_path, [
        _kayit("K01", "servo_5V", [0.8, 0.05, 0.05], "plastic/satin finish/red satin finish plastic.p2m", "K01.step"),
        _kayit("K07", "3V3_ADS", [1.0, 0.5, 0.0], None, "K07.step"),
    ])
    k = KB.kablo_oku(yol)
    assert [x.no for x in k] == ["K01", "K07"]
    assert KB.kablo_malzeme(k[0]) == ("p2m", "plastic/satin finish/red satin finish plastic.p2m")
    assert KB.kablo_malzeme(k[1]) == ("rgb", (1.0, 0.5, 0.0))


def test_kablo_sldprt_adi_step_adindan_turetilir(tmp_path):
    k = KB.kablo_oku(_json(tmp_path, [_kayit("K01", "a", [0, 0, 0], None, "K01_a.step")]))[0]
    assert k.sldprt_adi == "K01_a"


def test_beklenen_bilesen_sayisi():
    assert KB.beklenen_bilesen_sayisi(19) == 25


def test_kablo_listesi_gercek_dosya_21_kablo_ve_p2m_gerekenleri_var():
    gercek = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "gorsel", "kablo",
                          "kablo_listesi.json")
    if not os.path.exists(gercek):
        pytest.skip("kablo_listesi.json uretilmemis")
    k = KB.kablo_oku(gercek)
    assert len(k) == 21   # K01..K19 + K21/K22 (K20 yok)
    rgb_olanlar = [x.no for x in k if KB.kablo_malzeme(x)[0] == "rgb"]
    assert rgb_olanlar == ["K07", "K08", "K10"]  # turuncu x2, mor
    g = KB.gerekli_p2m(k)
    assert D.RENK_P2M in g and all(x.endswith(".p2m") for x in g)


# ------------------------------------------------------------------ piksel analizi
def _duz(w, h, rgb):
    return np.full((h, w, 3), rgb, dtype=np.uint8)


def test_hue_kutulari_temel_renkler_dogru_kovaya_girer():
    sahne = _duz(10, 10, (255, 0, 0))
    for ad, rgb in (("sari", (240, 220, 10)), ("yesil", (10, 150, 40)), ("mavi", (25, 75, 215)),
                    ("turuncu", (255, 128, 0)), ("mor", (140, 51, 178)), ("siyah", (12, 12, 12))):
        k = O.hue_kutulari(_duz(5, 5, rgb))
        assert k[ad] == 25, (ad, k)
    assert O.hue_kutulari(sahne)["kirmizi"] == 100


def test_hue_kutulari_gri_ve_beyaz_renkli_sayilmaz():
    k = O.hue_kutulari(_duz(4, 4, (200, 200, 200)))
    assert sum(v for ad, v in k.items() if ad not in ("siyah",)) == 0


def test_piksel_analizi_tek_renk_goruntuyu_yakalar():
    a = O.piksel_analizi(_duz(64, 32, (240, 240, 240)))
    assert a["boyut"] == (64, 32)
    assert a["tek_renk"] is True


def test_piksel_analizi_dokulu_goruntu_tek_renk_degil():
    rng = np.random.default_rng(1)
    img = rng.integers(0, 255, (32, 64, 3), dtype=np.uint8)
    a = O.piksel_analizi(img)
    assert a["tek_renk"] is False
    assert a["std"] > 20


def test_yerel_varyans_dokulu_bolge_duzden_buyuk():
    rng = np.random.default_rng(2)
    doku = rng.integers(100, 140, (40, 40, 3), dtype=np.uint8)
    assert O.yerel_varyans(doku) > 10 * O.yerel_varyans(_duz(40, 40, (120, 120, 120))) + 1.0


def test_yerel_varyans_yumusak_gradyan_duz_sayilir():
    degrade = np.tile(np.linspace(100, 110, 40, dtype=np.uint8), (40, 1))
    img = np.stack([degrade] * 3, axis=-1)
    rng = np.random.default_rng(3)
    gurultu = rng.integers(95, 115, (40, 40, 3), dtype=np.uint8)
    assert O.yerel_varyans(img) < O.yerel_varyans(gurultu) / 5


def test_cozunurluk_kademeleri_azalan_ve_istenen_ustten_baslar():
    assert O.cozunurluk_kademeleri(3840) == [(3840, 2160), (1920, 1080)]
    assert O.cozunurluk_kademeleri(7680)[0] == (7680, 4320)
    assert O.cozunurluk_kademeleri(1920) == [(1920, 1080)]


def test_kablo_renk_raporu_beklenen_renkler_esigin_altindaysa_eksik_listeler():
    sayim = {"kirmizi": 500, "mavi": 3, "sari": 0, "yesil": 100, "turuncu": 200, "mor": 80, "siyah": 900}
    assert O.eksik_renkler(sayim, ["kirmizi", "mavi", "sari", "mor"], esik=50) == ["mavi", "sari"]


def _gradyan_zemin(w, h):
    x = np.linspace(180, 235, w, dtype=np.float64)
    return np.stack([np.tile(x, (h, 1))] * 3, axis=-1).astype(np.uint8)


def test_icerik_kutusu_gradyan_zeminde_kutuyu_bulur():
    img = _gradyan_zemin(200, 100)
    img[30:60, 50:120] = (60, 60, 60)
    x0, y0, x1, y1 = O.icerik_kutusu(img)
    assert (abs(x0 - 50), abs(y0 - 30), abs(x1 - 119), abs(y1 - 59)) <= (1, 1, 1, 1)


def test_icerik_kutusu_yalniz_zemin_ise_none():
    assert O.icerik_kutusu(_gradyan_zemin(200, 100)) is None


def test_kadraj_duzeltmesi_merkezi_ve_olcegi_hesaplar():
    # kutu (100, 50)-(300, 150) / goruntu 1000x500: merkez (200, 100); hedef merkez (500, 250)
    f, dx, dy = O.kadraj_duzeltmesi((100, 50, 300, 150), (1000, 500), oran=0.8)
    assert dx == 300 and dy == 150
    assert f == pytest.approx(min(0.8 * 1000 / 200, 0.8 * 500 / 100))


# ------------------------------------------------------------------ montaj: saf mantik (denetim duzeltmeleri)
class _Belge:
    def __init__(self, yol, kirli=False, baslik="b", sonraki=None, tur=1, kaydet_kodu=0):
        self.GetPathName, self.GetSaveFlag, self.GetTitle = yol, kirli, baslik
        self.GetNext, self.GetType, self._kod = sonraki, tur, kaydet_kodu

    def SaveAs3(self, hedef, surum, secenek):
        return self._kod


class _SW:
    def __init__(self, *belgeler):
        for onceki, sonraki in zip(belgeler, belgeler[1:]):
            onceki.GetNext = sonraki
        self.GetFirstDocument = belgeler[0] if belgeler else None
        self.kapatilan = []

    def CloseDoc(self, yol):
        self.kapatilan.append(yol)


def test_bizim_yalniz_dst_altindaki_belge_bizimdir():
    kok = os.path.join("x", "out", "gorsel", "solidworks")
    assert M._bizim(os.path.join(kok, "a.sldprt"), kok)
    assert M._bizim(os.path.join(kok, "kablo", "K01.sldprt"), kok)


def test_bizim_yedek_klasoru_ve_onekli_kardes_bizim_degildir():
    kok = os.path.join("x", "out", "gorsel", "solidworks")
    assert not M._bizim(os.path.join(kok + "_yedek_20260101", "a.sldprt"), kok)
    assert not M._bizim(os.path.join("x", "out", "gorsel", "baska", "a.sldprt"), kok)
    assert not M._bizim("", kok)


def test_bizim_buyuk_kucuk_harf_ve_nokta_nokta_normallesir():
    kok = os.path.join("x", "out", "gorsel", "solidworks")
    assert M._bizim(os.path.join("X", "out", "gorsel", "solidworks", "k", "..", "a.sldprt"), kok) == (os.name == "nt")
    assert not M._bizim(os.path.join(kok, "..", "solidworks_yedek_1", "a.sldprt"), kok)


def test_kaydedilmemis_bizim_belge_varsa_islem_durur_ve_hicbir_sey_kapanmaz():
    temiz = _Belge(os.path.join(M.DST, "a.sldprt"), kirli=False, baslik="a")
    kirli = _Belge(os.path.join(M.DST, "b.sldprt"), kirli=True, baslik="b.sldprt")
    sw = _SW(temiz, kirli)
    with pytest.raises(RuntimeError, match="b.sldprt"):
        M.kapat_ve_uyar(sw)
    assert sw.kapatilan == []


def test_baska_klasordeki_kirli_belge_isleme_engel_degil():
    yabanci = _Belge(os.path.join("C:\\", "baska", "x.sldprt"), kirli=True)
    sw = _SW(yabanci)
    M.kapat_ve_uyar(sw)
    assert sw.kapatilan == []


def test_kaydet_sifir_donusu_basarili_sifirdan_farkli_hata():
    M.kaydet(_Belge("", kaydet_kodu=0), "hedef.sldprt")
    with pytest.raises(RuntimeError, match="hedef.sldprt") as e:
        M.kaydet(_Belge("", kaydet_kodu=2), "hedef.sldprt")
    assert "2" in str(e.value)


@pytest.mark.parametrize("deger,beklenen", [(None, 7680), ("1920", 1920), ("3840", 3840), ("7680", 7680)])
def test_genislik_gecerli_degerler(deger, beklenen):
    assert M.genislik_oku(deger) == beklenen


@pytest.mark.parametrize("deger", ["", "abc", "1919", "7681", "0", "-3840", "38.4"])
def test_genislik_gecersiz_degerler_net_hata(deger):
    with pytest.raises(RuntimeError, match="--genislik"):
        M.genislik_oku(deger)


def test_malzeme_dizini_arg_verildi_ama_dizin_degilse_sessiz_yedege_dusmez(tmp_path):
    gecerli = tmp_path / "data" / "graphics" / "Materials"
    gecerli.mkdir(parents=True)
    with pytest.raises(RuntimeError, match="--malzeme-dizini"):
        D.malzeme_dizini(str(tmp_path), ortam={}, arg=str(tmp_path / "yok"))
    with pytest.raises(RuntimeError, match="--malzeme-dizini"):
        D.malzeme_dizini(str(tmp_path), ortam={}, arg="")


def test_kablo_sldprt_guncel_stepten_eskiyse_yeniden_uretilir(tmp_path):
    step, sldprt = tmp_path / "K01.step", tmp_path / "K01.sldprt"
    step.write_text("s")
    assert not KB.sldprt_guncel(str(sldprt), str(step))  # sldprt yok
    sldprt.write_text("p")
    os.utime(step, (2000, 2000))
    os.utime(sldprt, (1000, 1000))
    assert not KB.sldprt_guncel(str(sldprt), str(step))  # eski
    os.utime(sldprt, (3000, 3000))
    assert KB.sldprt_guncel(str(sldprt), str(step))  # yeni
    step.unlink()
    assert KB.sldprt_guncel(str(sldprt), str(step))  # kaynak yok: mevcut kullanilir


# ------------------------------------------------------------------ --hizli guvenligi (STEP mtime)
def _dosya(yol, mtime):
    yol.write_text("x")
    os.utime(yol, (mtime, mtime))


def test_eskiyen_parcalar_step_daha_yeniyse_listeler(tmp_path):
    src, dst = tmp_path / "step", tmp_path / "prt"
    src.mkdir(), dst.mkdir()
    for ad, t_step, t_prt in (("a", 200, 100), ("b", 100, 200), ("c", 100, 100)):
        _dosya(src / f"{ad}.step", t_step)
        _dosya(dst / f"{ad}.sldprt", t_prt)
    assert M.eskiyen_parcalar(str(src), str(dst), ["a", "b", "c"]) == ["a"]   # esit mtime guncel sayilir


def test_eskiyen_parcalar_sldprt_yoksa_yeniden_donusturur(tmp_path):
    src, dst = tmp_path / "step", tmp_path / "prt"
    src.mkdir(), dst.mkdir()
    _dosya(src / "a.step", 100)
    assert M.eskiyen_parcalar(str(src), str(dst), ["a"]) == ["a"]


def test_eskiyen_parcalar_step_yoksa_hata(tmp_path):
    src, dst = tmp_path / "step", tmp_path / "prt"
    src.mkdir(), dst.mkdir()
    _dosya(dst / "a.sldprt", 100)
    with pytest.raises(RuntimeError, match="STEP yok"):
        M.eskiyen_parcalar(str(src), str(dst), ["a"])
