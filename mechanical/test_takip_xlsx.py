"""BASKI_TAKIP.xlsx üretici testleri (bambu_takip.py ve takip_*.py; CLI/Excel gerektirmez).

Çalıştırma (mechanical/ içinde):
    .venv/Scripts/python.exe -m pytest test_takip_xlsx.py -q
"""

import re

import openpyxl

import bambu_proje as B
import bambu_rapor as R
import bambu_takip as T
import params as P
import takip_kayit as KY
import takip_sema as S
import takip_veri_kal as VK
import takip_veri_montaj as VM


def _sahte_sirali():
    sonuclar = [{"proje": p, "plakalar": [{"saniye": 3600.0 * (i + 1), "gram": 10.0 * (i + 1)}
                                          for i, _ in enumerate(p.plakalar)]} for p in B.PROJELER]
    return R.sirali_plakalar(sonuclar)


def _kol(ws, baslik: str) -> int:
    return [c.value for c in ws[1]].index(baslik) + 1


def _bul(ws, baslik: str, deger) -> int:
    k = _kol(ws, baslik)
    return next(r for r in range(2, ws.max_row + 1) if ws.cell(row=r, column=k).value == deger)


def _yaz(ws, r: int, baslik: str, deger) -> None:
    ws.cell(row=r, column=_kol(ws, baslik)).value = deger


def _oku(ws, r: int, baslik: str):
    return ws.cell(row=r, column=_kol(ws, baslik)).value


# ------------------------------------------------------------------------- yapı ve koruma

def test_sayfalar_ve_kullanici_girdileri_yenilemede_korunur(tmp_path):
    yol = str(tmp_path / "takip.xlsx")
    sirali = _sahte_sirali()
    assert T.takip_yaz(yol, sirali) == yol
    wb = openpyxl.load_workbook(yol)
    assert wb.sheetnames == [S.S_BASLA, S.S_OZET, S.S_SIRA, S.S_KAL, S.S_OLCUM, S.S_YENIDEN, S.S_REVIZE,
                             S.S_MONTAJ, S.S_MDF, S.S_KATALOG, S.S_PARCA, S.S_ALIN, S.S_SORUN]
    sira, parca = wb[S.S_SIRA], wb[S.S_PARCA]
    assert sira.max_row == 1 + sum(len(p.plakalar) for p in B.PROJELER)
    assert [_oku(sira, r, "Durum") for r in (2, 3)] == ["HEMEN", "HEMEN"]
    assert sum(_oku(parca, r, "Adet") for r in range(2, parca.max_row + 1)) == sum(
        adet for p in B.PROJELER for pl in p.plakalar for _ad, adet in pl.parcalar)
    assert "MATCH(C2" in _oku(parca, 2, "Basılan adet")          # plaka anahtarla bulunur, konumla değil
    anahtar_sira = _oku(sira, 4, "Plaka")
    _yaz(sira, 4, "Baskı durumu", "Basıldı")
    _yaz(sira, 4, "Not", "ilk deneme")
    _yaz(sira, 4, "Ön koşul tamam mı?", "Evet")
    _yaz(parca, 3, "Yedek / yeniden basılan", 2)
    parca_adi, yer = _oku(parca, 3, "Parça"), _oku(parca, 3, "Proje / plaka")
    kal = wb[S.S_KAL]
    r = _bul(kal, "Sabit (params.py)", "KIRIS_G")
    _yaz(kal, r, "Ölçülen değer", "21,1")
    _yaz(kal, r, "Alındı mı?", "Evet")
    mon, mdf, alin, kat = wb[S.S_MONTAJ], wb[S.S_MDF], wb[S.S_ALIN], wb[S.S_KATALOG]
    _yaz(mon, _bul(mon, "Adım", "M05"), "Yapıldı mı?", "Evet")
    _yaz(mdf, 2, "Delindi mi?", "Evet")
    kod = _oku(mdf, 2, "Kod")
    _yaz(alin, 2, "Durum", "Geldi")
    kalem = _oku(alin, 2, "Kalem")
    _yaz(kat, 2, "Not", "benim notum")
    wb.save(yol)
    assert T.takip_yaz(yol, sirali) == yol
    wb2 = openpyxl.load_workbook(yol)
    s2 = wb2[S.S_SIRA]
    r = _bul(s2, "Plaka", anahtar_sira)
    assert (_oku(s2, r, "Baskı durumu"), _oku(s2, r, "Not"), _oku(s2, r, "Ön koşul tamam mı?")) == (
        "Basıldı", "ilk deneme", "Evet")
    p2 = wb2[S.S_PARCA]
    r = next(i for i in range(2, p2.max_row + 1)
             if (_oku(p2, i, "Parça"), _oku(p2, i, "Proje / plaka")) == (parca_adi, yer))
    assert _oku(p2, r, "Yedek / yeniden basılan") == 2
    k2 = wb2[S.S_KAL]
    r = _bul(k2, "Sabit (params.py)", "KIRIS_G")
    assert (_oku(k2, r, "Ölçülen değer"), _oku(k2, r, "Alındı mı?")) == ("21,1", "Evet")
    assert _oku(wb2[S.S_MONTAJ], _bul(wb2[S.S_MONTAJ], "Adım", "M05"), "Yapıldı mı?") == "Evet"
    assert _oku(wb2[S.S_MDF], _bul(wb2[S.S_MDF], "Kod", kod), "Delindi mi?") == "Evet"
    assert _oku(wb2[S.S_ALIN], _bul(wb2[S.S_ALIN], "Kalem", kalem), "Durum") == "Geldi"
    assert _oku(wb2[S.S_KATALOG], 2, "Not") == "benim notum"
    assert S.S_ESKI not in wb2.sheetnames
    assert sorted(f.name for f in tmp_path.iterdir()) == ["takip.xlsx"]      # tek dosya: yedek/artık yok


def test_plaka_sirasi_degisince_girdiler_dogru_satira_gider(tmp_path):
    yol = str(tmp_path / "takip.xlsx")
    sirali = _sahte_sirali()
    T.takip_yaz(yol, sirali)
    wb = openpyxl.load_workbook(yol)
    ad = _oku(wb[S.S_SIRA], 4, "Plaka")
    _yaz(wb[S.S_SIRA], 4, "Not", "benim notum")
    wb.save(yol)
    T.takip_yaz(yol, list(reversed(sirali)))
    s2 = openpyxl.load_workbook(yol)[S.S_SIRA]
    assert _oku(s2, _bul(s2, "Plaka", ad), "Not") == "benim notum"


def test_metin_formul_degeri_formul_olmaz(tmp_path):
    yol = str(tmp_path / "takip.xlsx")
    sirali = _sahte_sirali()
    T.takip_yaz(yol, sirali)
    wb = openpyxl.load_workbook(yol)
    kol = _kol(wb[S.S_SIRA], "Not")
    c = wb[S.S_SIRA].cell(row=2, column=kol)
    c.value, c.data_type = "=cmd|' /C calc'!A0", "s"
    wb.save(yol)
    T.takip_yaz(yol, sirali)
    c2 = openpyxl.load_workbook(yol)[S.S_SIRA].cell(row=2, column=kol)
    assert c2.value == "=cmd|' /C calc'!A0" and c2.data_type == "s"


def test_varsayilan_degerler_girdi_sayilmaz_ve_tasinmaz(tmp_path):
    import takip_girdi as G
    yol = str(tmp_path / "takip.xlsx")
    T.takip_yaz(yol, _sahte_sirali())
    assert not [k for k in G.girdileri_oku(yol) if isinstance(k, tuple)]


def test_bozuk_dosyaya_dokunulmaz_uyari_verilir(tmp_path, capsys):
    yol = tmp_path / "takip.xlsx"
    yol.write_bytes(b"bozuk dosya, zip degil")
    assert T.takip_yaz(str(yol), _sahte_sirali()) is None
    assert yol.read_bytes() == b"bozuk dosya, zip degil"
    assert [f.name for f in tmp_path.iterdir()] == ["takip.xlsx"]
    assert "okunamadı" in capsys.readouterr().err


def test_kilitli_dosyada_cokmez_uyarir(tmp_path, monkeypatch, capsys):
    import openpyxl.workbook.workbook as W

    def kilitli(self, *_a, **_k):
        raise PermissionError("kilit")
    monkeypatch.setattr(W.Workbook, "save", kilitli)
    assert T.takip_yaz(str(tmp_path / "takip.xlsx"), _sahte_sirali()) is None
    assert "Excel" in capsys.readouterr().err
    assert list(tmp_path.iterdir()) == []


def test_eslesmeyen_eski_girdi_eski_girdiler_sayfasina_tasinir(tmp_path, capsys):
    yol = str(tmp_path / "takip.xlsx")
    sirali = _sahte_sirali()
    T.takip_yaz(yol, sirali)
    wb = openpyxl.load_workbook(yol)
    _yaz(wb[S.S_SIRA], 4, "Plaka", "ESKI ETIKET [yeniden adlandirildi]")     # anahtar artık eşleşmez
    _yaz(wb[S.S_SIRA], 4, "Not", "kaybolmasin")
    wb.save(yol)
    T.takip_yaz(yol, sirali)
    wb2 = openpyxl.load_workbook(yol)
    assert S.S_ESKI in wb2.sheetnames
    degerler = [c.value for row in wb2[S.S_ESKI].iter_rows(min_row=2) for c in row]
    assert "kaybolmasin" in degerler and any("ESKI ETIKET" in str(v) for v in degerler)
    assert "eşleşmedi" in capsys.readouterr().err
    T.takip_yaz(yol, sirali)                                                   # 3. turda da korunur
    assert "kaybolmasin" in [c.value for row in openpyxl.load_workbook(yol)[S.S_ESKI].iter_rows(min_row=2)
                             for c in row]


def test_onceki_surum_dosyasindan_girdiler_tasinir(tmp_path):
    """Önceki üretici şeması (Ölçü Takibi sayfası, eski başlıklar): kullanıcı girdileri yeni şemaya taşınır."""
    yol = str(tmp_path / "takip.xlsx")
    sirali = _sahte_sirali()
    proje, plaka, _ps = sirali[3]
    eski = openpyxl.Workbook()
    eski.active.title = "Özet"
    ws = eski.create_sheet("Baskı Sırası")
    ws.append(["Sıra", "Durum", "Proje", "Plaka", "Parçalar", "Malzeme", "Süre (dk)", "Süre", "Gram", "Ön koşul",
               "Ön koşul tamam mı?", "Baskı durumu", "Başlangıç", "Bitiş", "Gerçek gram", "Not",
               "Basılabilir mi?", "Anahtar"])
    ws.append([4, "HAZIR", proje.dosya, plaka.etiket, "", "PLA", 1, "", 1, "", "Hayır", "Basıldı", None, None,
               26.9, "eski not", "", ""])
    pt = eski.create_sheet("Parça Takibi")
    pt.append(["Parça", "Plaka sırası", "Proje / plaka", "Adet", "Malzeme", "Ölçü şartı", "Basılan adet",
               "Yedek / yeniden basılan", "Not", "Toplam basılan", "Kalan", "Durum"])
    ad, adet = plaka.parcalar[0]
    pt.append([ad, 4, f"{proje.dosya} / {plaka.etiket}", adet, "PLA", "-", 0, 3, "yedek", 0, 0, ""])
    ot = eski.create_sheet("Ölçü Takibi")
    ot.append(["Sabit (params.py)", "Ne ölçülecek", "Etkilediği parça", "Ölçülen değer", "Birim / not", "Tarih",
               "Alındı mı?", "Şimdiki değer"])
    ot.append(["KIRIS_G", "çıta", "ray", 21.1, "mm", None, "Evet", 21])
    ot.append(["ESKI_SABIT", "yok artık", "-", 5, "", None, "Evet", 1])
    eski.save(yol)
    assert T.takip_yaz(yol, sirali) == yol
    wb = openpyxl.load_workbook(yol)
    s = wb[S.S_SIRA]
    r = _bul(s, "Plaka", plaka.etiket)
    assert (_oku(s, r, "Baskı durumu"), _oku(s, r, "Gerçek gram"), _oku(s, r, "Not")) == ("Basıldı", 26.9, "eski not")
    assert _oku(s, r, "Ön koşul tamam mı?") != "Hayır"                     # eski varsayılan girdi sayılmadı
    p = wb[S.S_PARCA]
    rp = next(i for i in range(2, p.max_row + 1) if _oku(p, i, "Parça") == ad)
    assert (_oku(p, rp, "Yedek / yeniden basılan"), _oku(p, rp, "Not")) == (3, "yedek")
    k = wb[S.S_KAL]
    rk = _bul(k, "Sabit (params.py)", "KIRIS_G")
    assert (_oku(k, rk, "Ölçülen değer"), _oku(k, rk, "Alındı mı?")) == (21.1, "Evet")
    assert S.S_ESKI in wb.sheetnames                                       # ESKI_SABIT kaybolmadı
    assert any("ESKI_SABIT" in str(c.value) for row in wb[S.S_ESKI].iter_rows() for c in row)


# ------------------------------------------------------------------------- formül ve görünüm

def _formuller(wb):
    for ws in wb:
        for row in ws.iter_rows():
            for c in row:
                if c.data_type == "f":
                    yield ws.title, c.coordinate, c.value


def test_formuller_eski_excel_uyumlu_ve_sayfa_adlari_gecerli(tmp_path):
    yol = str(tmp_path / "takip.xlsx")
    T.takip_yaz(yol, _sahte_sirali())
    wb = openpyxl.load_workbook(yol)
    yasak = re.compile(r"\b(FILTER|XLOOKUP|TEXTJOIN|LET|IFS|MAXIFS|MINIFS|CONCAT|SWITCH|SORT|UNIQUE)\(")
    sayfalar = set(wb.sheetnames)
    n = 0
    for sayfa, hucre, f in _formuller(wb):
        n += 1
        assert not yasak.search(f), (sayfa, hucre, f)
        assert "_xlfn" not in f
        assert len(f) < 8000
        for ad in re.findall(r"'([^']+)'!", f):
            assert ad in sayfalar, (sayfa, hucre, ad)
    assert n > 300
    for ws in wb:
        for dv in ws.data_validations.dataValidation:
            assert len(dv.formula1) < 255


def test_formul_aralik_sonlari_sayfa_son_satirina_esit(tmp_path):
    yol = str(tmp_path / "takip.xlsx")
    T.takip_yaz(yol, _sahte_sirali())
    wb = openpyxl.load_workbook(yol)
    for sayfa, hucre, f in _formuller(wb):
        for ad, son in re.findall(r"'([^']+)'!\$[A-Z]+\$2:\$[A-Z]+\$(\d+)", f):
            assert int(son) == wb[ad].max_row or ad == S.S_KATALOG, (sayfa, hucre, ad, son)


def test_yazdirma_ve_donuk_baslik(tmp_path):
    yol = str(tmp_path / "takip.xlsx")
    T.takip_yaz(yol, _sahte_sirali())
    wb = openpyxl.load_workbook(yol)
    for ad in (S.S_SIRA, S.S_KAL, S.S_MONTAJ, S.S_KATALOG, S.S_PARCA, S.S_ALIN, S.S_SORUN, S.S_MDF):
        ws = wb[ad]
        assert ws.page_setup.orientation == "landscape" and ws.freeze_panes and ws.auto_filter.ref
        assert ws.sheet_properties.pageSetUpPr.fitToPage


# ------------------------------------------------------------------------- içerik kapsamı

def test_her_parca_katalogda_ve_montajda_var():
    import takip_sayfalar as SY
    parcalar = set(B.PARCA_AYAR)
    assert parcalar == set(VM.PARCA_NE_ISE) == set(VM.PARCA_KONTROL) == set(SY.PARCA_YON)
    montajdakiler = {p for a in VM.MONTAJ for p in a.parcalar}
    assert parcalar <= montajdakiler, parcalar - montajdakiler


def test_her_olculecek_sabit_kalibrasyonda_tam_satir():
    idler = [o.id for o in VK.OLCULER]
    assert len(idler) == len(set(idler))
    assert set(P.OLCULECEK) <= set(idler)
    assert {"KIRIS_G", "BB_L", "XH_L", "XH_G", "CUBUK_DELIK", "RULMAN_YUVA", "M3_DELIK", "M4_DELIK"} <= set(idler)
    for o in VK.OLCULER:
        assert o.ne and o.nasil and o.kabul and o.kim and o.etki and o.sonra, o.id
        assert o.grup in ("Kupon", "Parça ölçüsü", "Montaj / kablo", "Mentora"), o.id
    for ad in B.OLCU_BEKLEYEN:
        assert ad in VK.OLCU_KILIDI, ad
    for ad, ids in VK.OLCU_KILIDI.items():
        assert set(ids) <= set(idler), ad


def test_plaka_kilitleri_ve_on_kosul_metni():
    kilit = {plaka.etiket: T.kilit_idleri(proje, plaka) for proje in B.PROJELER for plaka in proje.plakalar}
    assert all(not v for e, v in kilit.items() if "[HEMEN]" in e)
    ray = next(v for e, v in kilit.items() if "Ray" in e)
    assert set(VK.KUPON_SABITLERI) <= set(ray) and "KIRIS_G" in ray
    abs2 = next(v for e, v in kilit.items() if "Tahrik" in e)
    assert VK.ABS_KUPON in abs2 and "KOL_VIDA_D" in abs2
    for proje in B.PROJELER:
        for plaka in proje.plakalar:
            assert T._on_kosul_metni(proje, plaka) and T._sonra_kontrol(plaka)


def test_mdf_delikleri_taban_icinde_ve_sayim():
    delikler = VM.mdf_delikleri()
    assert len({d.id for d in delikler}) == len(delikler)
    assert VM.vida_4x14_adedi() == sum(d.vida.startswith("ahşap vidası 4x14") for d in delikler) >= 40
    for d in delikler:
        assert 4.0 <= d.mdf_x <= P.TABAN_L - 4.0 and 4.0 <= d.mdf_y <= P.TABAN_G - 4.0, d
    ahsap = next(k for k in VM.ALINACAKLAR if k.ad.startswith("Ahşap vidası Ø4"))
    assert ahsap.kod_adet == str(VM.vida_4x14_adedi())


# ------------------------------------------------------------------------- işleme kaydı

def test_islenen_olcu_durum_ve_yeniden_bas_listesi(tmp_path, monkeypatch):
    monkeypatch.setattr(KY, "ISLENEN", {"KIRIS_G": {"deger": 21.1, "tarih": "2026-11-24", "commit": "abc1234",
                                                    "yeniden_bas": ("e_ray_tasiyici", "f_tavan_tuneli")}})
    yol = str(tmp_path / "takip.xlsx")
    T.takip_yaz(yol, _sahte_sirali())
    wb = openpyxl.load_workbook(yol)
    k = wb[S.S_KAL]
    isl = _oku(k, _bul(k, "Sabit (params.py)", "KIRIS_G"), "İşlendi (kayıt)")
    assert "abc1234" in isl and "21.1" in isl
    y = wb[S.S_YENIDEN]
    assert [_oku(y, r, "Parça") for r in range(2, y.max_row + 1)] == ["e_ray_tasiyici", "f_tavan_tuneli"]
    p = wb[S.S_PARCA]
    r = _bul(p, "Parça", "e_ray_tasiyici")
    assert _oku(p, r, "Yeniden bas?").startswith("=")


def test_rehberde_tanimi_olmayan_parca_uretimi_bozmaz(tmp_path, monkeypatch):
    """Yeni parça PARCA_AYAR'a eklenip rehber verisi eksikse bambu_proje --dogrula çökmez; katalogda uyarı çıkar."""
    ad = "j_bilye_kafesi"
    monkeypatch.setattr(VM, "PARCA_NE_ISE", {k: v for k, v in VM.PARCA_NE_ISE.items() if k != ad})
    monkeypatch.setattr(VM, "PARCA_KONTROL", {k: v for k, v in VM.PARCA_KONTROL.items() if k != ad})
    yol = str(tmp_path / "takip.xlsx")
    assert T.takip_yaz(yol, _sahte_sirali()) == yol
    kat = openpyxl.load_workbook(yol)[S.S_KATALOG]
    assert "tanımı yok" in _oku(kat, _bul(kat, "Parça", ad), "Ne işe yarar")


def test_yeni_semada_hayir_ve_gerekmez_kullanici_secimi_olarak_korunur(tmp_path):
    yol = str(tmp_path / "takip.xlsx")
    sirali = _sahte_sirali()
    T.takip_yaz(yol, sirali)
    wb = openpyxl.load_workbook(yol)
    s = wb[S.S_SIRA]
    r = _bul(s, "Durum", "HAZIR (kupon sonrasi)")
    ad = _oku(s, r, "Plaka")
    _yaz(s, r, "Ön koşul tamam mı?", "Hayır")
    wb.save(yol)
    T.takip_yaz(yol, sirali)
    s2 = openpyxl.load_workbook(yol)[S.S_SIRA]
    assert _oku(s2, _bul(s2, "Plaka", ad), "Ön koşul tamam mı?") == "Hayır"


# ------------------------------------------------------------------------- denetim bulguları

def test_eski_girdiler_sayfasinda_formul_metni_formul_olmaz(tmp_path):
    yol = str(tmp_path / "takip.xlsx")
    sirali = _sahte_sirali()
    T.takip_yaz(yol, sirali)
    wb = openpyxl.load_workbook(yol)
    c = wb[S.S_SIRA].cell(row=4, column=_kol(wb[S.S_SIRA], "Not"))
    c.value, c.data_type = "=cmd|' /C calc'!A0", "s"
    _yaz(wb[S.S_SIRA], 4, "Plaka", "ESKI ETIKET")           # eşleşmez -> Eski Girdiler
    wb.save(yol)
    for _tur in range(2):                                    # 2. ve 3. turda da metin kalmalı
        T.takip_yaz(yol, sirali)
        ws = openpyxl.load_workbook(yol)[S.S_ESKI]
        hucre = [c for row in ws.iter_rows(min_row=2) for c in row if c.value and "cmd|" in str(c.value)]
        assert hucre and all(c.data_type == "s" for c in hucre)


def test_anahtar_basligi_silinmisse_veri_kaybedilmez(tmp_path, capsys):
    yol = str(tmp_path / "takip.xlsx")
    T.takip_yaz(yol, _sahte_sirali())
    wb = openpyxl.load_workbook(yol)
    wb[S.S_SIRA].cell(row=1, column=_kol(wb[S.S_SIRA], "Plaka")).value = "bozuk baslik"
    wb.save(yol)
    oncesi = open(yol, "rb").read()
    assert T.takip_yaz(yol, _sahte_sirali()) is None
    assert open(yol, "rb").read() == oncesi and "anahtar başlığı" in capsys.readouterr().err


def test_yazma_hatasinda_tmp_kalmaz(tmp_path, monkeypatch, capsys):
    import openpyxl.workbook.workbook as W

    def disk_dolu(self, yol, *_a, **_k):
        open(yol, "wb").write(b"yarim")
        raise OSError("disk dolu")
    monkeypatch.setattr(W.Workbook, "save", disk_dolu)
    assert T.takip_yaz(str(tmp_path / "takip.xlsx"), _sahte_sirali()) is None
    assert list(tmp_path.iterdir()) == [] and "OSError" in capsys.readouterr().err


def test_basiliyor_plaka_basilabilir_sayilmaz_ve_harfler_basliktan(tmp_path):
    yol = str(tmp_path / "takip.xlsx")
    T.takip_yaz(yol, _sahte_sirali())
    wb = openpyxl.load_workbook(yol)
    s = wb[S.S_SIRA]
    assert "BASILIYOR" in _oku(s, 2, "Basılabilir mi?")
    kal = wb[S.S_KAL]
    from takip_bicim import harf
    for r in range(2, kal.max_row + 1):
        sayi = _oku(kal, r, "Sayı (otomatik)")
        assert f"{harf(S.KAL_BASLIK, 'Ölçülen değer')}{r}" in sayi
        durum = _oku(kal, r, "Durum")
        assert f"{harf(S.KAL_BASLIK, 'Alındı mı?')}{r}" in durum and f"{harf(S.KAL_BASLIK, 'İşlendi tarihi')}{r}" in durum
    parca = wb[S.S_PARCA]
    assert harf(S.PARCA_BASLIK, "Yedek / yeniden basılan") in _oku(parca, 2, "Toplam basılan")


def test_yeniden_olculen_sabit_islendi_kalmaz(tmp_path, monkeypatch):
    monkeypatch.setattr(KY, "ISLENEN", {"KIRIS_G": {"deger": 21.1, "tarih": "2026-11-24", "commit": "abc1234",
                                                    "yeniden_bas": ()}})
    yol = str(tmp_path / "takip.xlsx")
    T.takip_yaz(yol, _sahte_sirali())
    k = openpyxl.load_workbook(yol)[S.S_KAL]
    r = _bul(k, "Sabit (params.py)", "KIRIS_G")
    assert _oku(k, r, "İşlendi tarihi").year == 2026 and "İŞLENMEYİ BEKLİYOR" in _oku(k, r, "Durum")
