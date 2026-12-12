"""Baskı iş takibi ve montaj rehberi: out/bambu/BASKI_TAKIP.xlsx (openpyxl).

`bambu_proje.py --dogrula` her çalıştığında yeniden yazılır (takip_yaz). Kullanıcının girdiği (sarı) sütunlar
sütun BAŞLIĞINA ve satır anahtarına göre korunur (takip_girdi.py). Güvenlik:
- Yazım geçici dosyaya yapılıp `os.replace` ile değiştirilir; yedek/eski kopya TUTULMAZ (tek dosya).
- Okunamayan mevcut dosyaya dokunulmaz (yeniden adlandırma, üzerine yazma yok): uyarı verilir, None döner.
- Dosya Excel'de açıkken (kilit) yazım atlanır, uyarı verilir; doğrulama sonucu etkilenmez.
- Eşleşmeyen eski girdiler 'Eski Girdiler' sayfasına taşınır.

Sayfa içerikleri: takip_veri_kal.py (kalibrasyon/revize/sorun), takip_veri_montaj.py (montaj/MDF/alınacaklar),
takip_sayfalar.py (rehber sayfaları), takip_sema.py (başlıklar, girdi tanımları).
"""

import os
import re
from datetime import date, datetime

import openpyxl
from openpyxl.styles import Font

import bambu_proje as B
import takip_girdi as G
import takip_kayit as KY
import takip_sayfalar as SY
import takip_sema as S
import takip_veri_kal as VK
import takip_veri_montaj as VM
from takip_bicim import (GRI_DOLGU, KIRMIZI, MAVI, SARILI, TURUNCU, YESIL, baslik_yaz, girdi_sutun, harf, kural,
                         sar, yazdirma)
from takip_girdi import OkunamadiHatasi, uyari   # noqa: F401  (test ve çağıranlar için dışa açık)

S_OZET, S_SIRA, S_PARCA, S_OLCU, S_ESKI = S.S_OZET, S.S_SIRA, S.S_PARCA, S.S_OLCUM, S.S_ESKI


def _durum(plaka: B.Plaka) -> str:
    import bambu_rapor as R
    return R.durum(plaka)[1]


def kilit_idleri(proje: B.Proje, plaka: B.Plaka) -> tuple:
    """Plakayı basmadan önce Kalibrasyon'da kapanması gereken maddeler (HEMEN plakalar kilitsiz)."""
    if "[HEMEN]" in plaka.etiket:
        return ()
    idler = list(VK.KUPON_SABITLERI)
    if proje.filament == "abs":
        idler.append(VK.ABS_KUPON)
    for ad in B.olcu_bekleyenler(plaka):
        idler += [i for i in VK.OLCU_KILIDI.get(ad, ()) if i not in idler]
    return tuple(idler)


def _on_kosul_metni(proje: B.Proje, plaka: B.Plaka) -> str:
    if "[HEMEN]" in plaka.etiket:
        return "Yok: ilk basılacak kupon. Bas, sonra Kalibrasyon sayfasındaki kupon maddelerini ölç."
    metin = ["Kupon basıldı ve dört delik payı ölçüldü (" + ", ".join(VK.KUPON_SABITLERI) + ")"]
    if proje.filament == "abs":
        metin.append(f"ABS kuponu ölçüldü ({VK.ABS_KUPON})")
    metin += [f"{ad}: {B.OLCU_BEKLEYEN[ad]} ({', '.join(VK.OLCU_KILIDI.get(ad, ()))})"
              for ad in B.olcu_bekleyenler(plaka)]
    return "\n".join(metin)


def _sonra_kontrol(plaka: B.Plaka) -> str:
    return "\n".join(f"{ad}: {VM.PARCA_KONTROL.get(ad, SY.YOK_METNI)}" for ad, _ in plaka.parcalar)


def _eksik_formul(ctx: SY.Baglam, idler: tuple):
    if not idler:
        return 0
    a = ctx.aralik(S.S_KAL, harf(S.KAL_BASLIK, "Sabit (params.py)"))
    q = ctx.aralik(S.S_KAL, harf(S.KAL_BASLIK, "Durum"))
    return "=" + "+".join(f'COUNTIFS({a},"{i}",{q},"<>İŞLENDİ",{q},"<>DEĞİŞİKLİK YOK")' for i in idler)


# ------------------------------------------------------------------------------ Baskı Sırası
def _sira_sayfasi(wb, ctx: SY.Baglam) -> None:
    ws = wb.create_sheet(S_SIRA)
    baslik_yaz(ws, S.SIRA_BASLIK, [6, 18, 24, 38, 40, 9, 8, 10, 8, 48, 10, 13, 13, 14, 14, 10, 28, 15, 56, 30, 8, 8],
               "E2")
    h = lambda ad: harf(S.SIRA_BASLIK, ad)   # noqa: E731
    for sira, (proje, plaka, ps) in enumerate(ctx.sirali, 1):
        dk = int(round(ps["saniye"] / 60.0))
        ws.append([sira, _durum(plaka), proje.dosya, plaka.etiket,
                   ", ".join(f"{ad} x{adet}" for ad, adet in plaka.parcalar),
                   "ABS" if proje.filament == "abs" else "PLA", dk, f"{dk // 60} sa {dk % 60:02d} dk",
                   round(ps["gram"], 1), _on_kosul_metni(proje, plaka), None, "Otomatik",
                   "Bekliyor", None, None, None, None, None, _sonra_kontrol(plaka), f"{proje.dosya} / {plaka.etiket}",
                   None, None])
        r = ws.max_row
        ws[f"{h('Eksik ölçü (otomatik)')}{r}"] = _eksik_formul(ctx, kilit_idleri(proje, plaka))
        k, l_, m = h("Eksik ölçü (otomatik)"), h("Ön koşul tamam mı?"), h("Baskı durumu")
        ws[f"{h('Basılabilir mi?')}{r}"] = (
            f'=IF({m}{r}="Basıldı","BASILDI",IF({m}{r}="Basılıyor","BASILIYOR",IF({l_}{r}="Hayır","BEKLİYOR",'
            f'IF(OR({l_}{r}="Evet",{l_}{r}="Gerekmez",{k}{r}=0),"BASILABİLİR","BEKLİYOR"))))')
        ws[f"{h('Bekleyen sıra')}{r}"] = f'=IF({m}{r}<>"Basıldı",A{r},"")'
        ws[f"{h('Basılabilir sıra')}{r}"] = f'=IF({h("Basılabilir mi?")}{r}="BASILABİLİR",A{r},"")'
        G.geri_yaz(ws, r, S.SIRA_BASLIK, G.al(ctx.eski, ctx.kullanilan, (S.S_SIRA, proje.dosya, plaka.etiket)))
    son = ws.max_row
    ctx.kapat(S.S_SIRA, son)
    sar(ws, "ABCDEFGHIJKRS", son)
    girdi_sutun(ws, h("Ön koşul tamam mı?"), son, S.ON_KOSUL)
    girdi_sutun(ws, h("Baskı durumu"), son, S.DURUMLAR)
    for ad in ("Başlangıç", "Bitiş"):
        girdi_sutun(ws, h(ad), son, bicim="dd.mm.yyyy hh:mm")
    for ad in ("Gerçek gram", "Not"):
        girdi_sutun(ws, h(ad), son)
    durum = h("Baskı durumu")
    for etiket, renk in (("Basıldı", YESIL), ("Basılıyor", MAVI), ("Hatalı", KIRMIZI)):
        kural(ws, f"A2:S{son}", f'${durum}2="{etiket}"', renk)
    bm, ek = h("Basılabilir mi?"), h("Eksik ölçü (otomatik)")
    kural(ws, f"{bm}2:{bm}{son}", f'${bm}2="BASILABİLİR"', YESIL, True)
    kural(ws, f"{ek}2:{ek}{son}", f"${ek}2>0", TURUNCU, True)
    ws.auto_filter.ref = f"A1:{h('Basılabilir sıra')}{son}"
    for ad in ("Bekleyen sıra", "Basılabilir sıra"):
        ws.column_dimensions[h(ad)].hidden = True
    yazdirma(ws)


# ------------------------------------------------------------------------------ Parça Takibi
def _flagli_parcalar() -> set:
    return {p for kayit in KY.ISLENEN.values() for p in kayit.get("yeniden_bas", ())}


def _parca_sayfasi(wb, ctx: SY.Baglam) -> None:
    ws = wb.create_sheet(S_PARCA)
    baslik_yaz(ws, S.PARCA_BASLIK, [26, 10, 52, 7, 9, 44, 11, 15, 28, 11, 8, 14, 12], "B2")
    sira_anahtar = ctx.aralik(S.S_SIRA, harf(S.SIRA_BASLIK, "Anahtar"))
    sira_durum = ctx.aralik(S.S_SIRA, harf(S.SIRA_BASLIK, "Baskı durumu"))
    flagli = _flagli_parcalar()
    h = lambda ad: harf(S.PARCA_BASLIK, ad)   # noqa: E731
    c_yer, c_adet, c_bas, c_yed = h("Proje / plaka"), h("Adet"), h("Basılan adet"), h("Yedek / yeniden basılan")
    c_top, c_kalan, c_dur, c_yen = h("Toplam basılan"), h("Kalan"), h("Durum"), h("Yeniden bas?")
    for sira, (proje, plaka, _ps) in enumerate(ctx.sirali, 1):
        for ad, adet in plaka.parcalar:
            yer = f"{proje.dosya} / {plaka.etiket}"
            ws.append([ad, sira, yer, adet, "ABS" if proje.filament == "abs" else "PLA", B.OLCU_BEKLEYEN.get(ad, "-"),
                       None, None, None, None, None, None, None])
            r = ws.max_row
            basildi = f'INDEX({sira_durum},MATCH({c_yer}{r},{sira_anahtar},0))="Basıldı"'
            ws[f"{c_bas}{r}"] = f"=IFERROR(IF({basildi},{c_adet}{r},0),0)"
            if ad in flagli:
                ws[f"{c_yen}{r}"] = f'=IFERROR(IF({basildi},"EVET","henüz basılmadı"),"")'
            ws[f"{c_top}{r}"] = f"={c_bas}{r}+N({c_yed}{r})"
            ws[f"{c_kalan}{r}"] = (f'=IF({c_yen}{r}="EVET",MAX(0,{c_adet}{r}-N({c_yed}{r})),'
                                   f'MAX(0,{c_adet}{r}-{c_top}{r}))')
            ws[f"{c_dur}{r}"] = (f'=IF({c_kalan}{r}=0,"TAMAM",IF({c_yen}{r}="EVET","YENİDEN BAS",'
                                 f'IF({c_top}{r}>0,"KISMEN","BEKLİYOR")))')
            G.geri_yaz(ws, r, S.PARCA_BASLIK, G.al(ctx.eski, ctx.kullanilan, (S.S_PARCA, ad, yer)))
    son = ws.max_row
    ctx.kapat(S.S_PARCA, son)
    sar(ws, "".join(h(a) for a in S.PARCA_BASLIK if a not in S.PARCA_GIRDI), son)
    for a in S.PARCA_GIRDI:
        girdi_sutun(ws, h(a), son)
    kural(ws, f"A2:{c_yen}{son}", f'${c_dur}2="TAMAM"', YESIL)
    kural(ws, f"A2:{c_yen}{son}", f'${c_dur}2="YENİDEN BAS"', TURUNCU, True)
    ws.auto_filter.ref = f"A1:{c_yen}{son}"
    yazdirma(ws)


# ------------------------------------------------------------------------------ Kalibrasyon
def _sayi_formul(r: int, k_harf: str) -> str:
    k = f"{k_harf}{r}"
    # MID(1/2,2,1) = bilgisayarın ondalık ayracı (TR: virgül): "10,2" ve "10.2" metinleri iki dilde de okunur
    v = f'VALUE(SUBSTITUTE(SUBSTITUTE({k},",",MID(1/2,2,1)),".",MID(1/2,2,1)))'
    return f'=IF({k}="","",IF(ISNUMBER({k}),IF({k}<1000,{k},""),IFERROR(IF({v}<1000,{v},""),"")))'


def _kal_satiri(o: VK.Olcu) -> list:
    deger = getattr(VK.P, o.id, None)
    kayit = KY.ISLENEN.get(o.id)
    isl = f"{kayit['tarih']} {kayit['commit']} -> {kayit['deger']}" if kayit else ""
    isl_tarih = date.fromisoformat(kayit["tarih"]) if kayit else None
    return {"Sabit (params.py)": o.id, "Grup": o.grup, "Ne ölçülür / neyi kalibre eder": o.ne,
            "Nasıl ölçülür (adım adım)": o.nasil, "Kabul / ret": o.kabul, "Kim ne yapar": o.kim,
            "Etkilenen parçalar": o.etki, "Ölçü sonrası ne yeniden basılır": o.sonra,
            "Şimdiki değer (params)": deger if isinstance(deger, (int, float)) else (
                None if deger is None else str(deger)),
            "Birim": o.birim, "Alındı mı?": "Hayır", "İşlendi (kayıt)": isl, "İşlendi tarihi": isl_tarih}


def _kal_formuller(ws, r: int, o: VK.Olcu) -> None:
    h = lambda ad: harf(S.KAL_BASLIK, ad)   # noqa: E731
    k_, n_, o_, p_, q_ = h("Ölçülen değer"), h("Alındı mı?"), h("Sayı (otomatik)"), h("Aralık kontrolü"), h("Durum")
    i_, r_, b_, t_, s_ = h("Şimdiki değer (params)"), h("İşlendi (kayıt)"), h("Grup"), h("Tarih"), h("İşlendi tarihi")
    ws[f"{o_}{r}"] = _sayi_formul(r, k_)
    if o.kmin is not None and o.kmax is not None:
        ws[f"{p_}{r}"] = (f'=IF({o_}{r}="","",IF(AND({o_}{r}>={o.kmin},{o_}{r}<={o.kmax}),"ARALIKTA",'
                          '"ARALIK DIŞI: mentora yaz"))')
    ws[f"{q_}{r}"] = (f'=IF({n_}{r}<>"Evet","ÖLÇÜ BEKLİYOR",IF({r_}{r}<>"",'
                      f'IF(AND(ISNUMBER({t_}{r}),ISNUMBER({s_}{r})),IF({t_}{r}>{s_}{r},"İŞLENMEYİ BEKLİYOR","İŞLENDİ"),'
                      f'"İŞLENDİ"),IF({b_}{r}="Mentora","MENTORA YAZ",'
                      f'IF(AND(ISNUMBER({o_}{r}),ISNUMBER({i_}{r})),IF(ABS({o_}{r}-{i_}{r})<0.00001,'
                      f'"DEĞİŞİKLİK YOK","İŞLENMEYİ BEKLİYOR"),"İŞLENMEYİ BEKLİYOR"))))')


def _kal_sayfasi(wb, ctx: SY.Baglam) -> None:
    ws = wb.create_sheet(S.S_KAL)
    baslik_yaz(ws, S.KAL_BASLIK, [20, 14, 40, 70, 46, 36, 34, 30, 12, 7, 13, 22, 12, 11, 9, 16, 20, 22, 12], "B2")
    h = lambda ad: harf(S.KAL_BASLIK, ad)   # noqa: E731
    for o in VK.OLCULER:
        satir = _kal_satiri(o)
        ws.append([satir.get(b) for b in S.KAL_BASLIK])
        r = ws.max_row
        _kal_formuller(ws, r, o)
        G.geri_yaz(ws, r, S.KAL_BASLIK, G.al(ctx.eski, ctx.kullanilan, (S.S_KAL, o.id)))
    son = ws.max_row
    ctx.kapat(S.S_KAL, son)
    girdiler = ("Ölçülen değer", "Birim / not", "Tarih", "Alındı mı?")
    sar(ws, "".join(h(a) for a in S.KAL_BASLIK if a not in girdiler), son)
    girdi_sutun(ws, h("Ölçülen değer"), son)   # Genel biçim: "3,2" metin girişi de okunur (Sayı sütunu)
    girdi_sutun(ws, h("Birim / not"), son)
    girdi_sutun(ws, h("Tarih"), son, bicim="dd.mm.yyyy")
    girdi_sutun(ws, h("Alındı mı?"), son, S.EVET_HAYIR)
    for r in range(2, son + 1):
        ws[f"{h('İşlendi tarihi')}{r}"].number_format = "dd.mm.yyyy"
    q, p = h("Durum"), h("Aralık kontrolü")
    for etiket, renk in (("İŞLENDİ", YESIL), ("DEĞİŞİKLİK YOK", YESIL), ("İŞLENMEYİ BEKLİYOR", TURUNCU),
                         ("MENTORA YAZ", TURUNCU)):
        kural(ws, f"{q}2:{q}{son}", f'${q}2="{etiket}"', renk, True)
    kural(ws, f"{p}2:{p}{son}", f'LEFT(${p}2,11)="ARALIK DIŞI"', KIRMIZI, True)
    kural(ws, f"{p}2:{p}{son}", f'${p}2="ARALIKTA"', YESIL)
    ws.auto_filter.ref = f"A1:{h('İşlendi tarihi')}{son}"
    yazdirma(ws)


def _olcum_sayfasi(wb, ctx: SY.Baglam) -> None:
    """Kalibrasyon'daki girdilerin otomatik özeti (girdi yok; kaynak: Kalibrasyon)."""
    ws = wb.create_sheet(S.S_OLCUM)
    baslik_yaz(ws, S.OLCUM_BASLIK, [22, 14, 14, 13, 14, 22, 24], "B2")
    kal = f"'{S.S_KAL}'!"
    kh = lambda ad: harf(S.KAL_BASLIK, ad)   # noqa: E731
    for i, _o in enumerate(VK.OLCULER, 2):
        alindi = f'{kal}{kh("Alındı mı?")}{i}="Evet"'
        ws.append([f"={kal}A{i}", f"={kal}B{i}", f'=IF({alindi},{kal}{kh("Ölçülen değer")}{i},"")',
                   f'=IF({alindi},{kal}{kh("Tarih")}{i},"")', f'={kal}{kh("Şimdiki değer (params)")}{i}',
                   f'={kal}{kh("Durum")}{i}', f'={kal}{kh("İşlendi (kayıt)")}{i}'])
        ws[f"D{ws.max_row}"].number_format = "dd.mm.yyyy"
    son = ws.max_row
    sar(ws, "ABCDEFG", son)
    for etiket, renk in (("İŞLENDİ", YESIL), ("DEĞİŞİKLİK YOK", YESIL), ("İŞLENMEYİ BEKLİYOR", TURUNCU),
                         ("MENTORA YAZ", TURUNCU)):
        kural(ws, f"A2:G{son}", f'$F2="{etiket}"', renk)
    ws.auto_filter.ref = f"A1:G{son}"
    yazdirma(ws)


# ------------------------------------------------------------------------------ Özet
def _ozet_sayfasi(wb, ctx: SY.Baglam) -> None:
    ws = wb[S_OZET]
    sira = lambda ad: ctx.aralik(S.S_SIRA, harf(S.SIRA_BASLIK, ad))      # noqa: E731
    pt = lambda ad: ctx.aralik(S.S_PARCA, harf(S.PARCA_BASLIK, ad))      # noqa: E731
    kal = lambda ad: ctx.aralik(S.S_KAL, harf(S.KAL_BASLIK, ad))         # noqa: E731
    mon = ctx.aralik(S.S_MONTAJ, harf(S.MONTAJ_BASLIK, "Yapıldı mı?"))
    durum = sira("Baskı durumu")
    isl, bek = kal("Durum"), kal("Durum")
    ws.append(["Özet (otomatik)", None])
    ws["A1"].font = Font(bold=True, size=14)
    satirlar = [
        ("Toplam plaka", f"=COUNTA({sira('Sıra')})"),
        ("Basıldı", f'=COUNTIF({durum},"Basıldı")'),
        ("Basılıyor", f'=COUNTIF({durum},"Basılıyor")'),
        ("Hatalı", f'=COUNTIF({durum},"Hatalı")'),
        ("Şimdi basılabilir (ön koşul tamam, basılmadı)", f'=COUNTIF({sira("Basılabilir mi?")},"BASILABİLİR")'),
        ("İlerleme (plaka)", "=B{Basıldı}/B{Toplam plaka}"),
        ("Kalan süre (saat)", f'=ROUND(SUMIFS({sira("Süre (dk)")},{durum},"<>Basıldı")/60,1)'),
        ("Kalan filament (g)", f'=ROUND(SUMIFS({sira("Gram")},{durum},"<>Basıldı"),1)'),
        ("Toplam parça adedi", f"=SUM({pt('Adet')})"),
        ("Basılan parça adedi", f"=SUM({pt('Basılan adet')})"),
        ("İlerleme (parça)", "=B{Basılan parça adedi}/B{Toplam parça adedi}"),
        ("Ölçü maddesi (alındı / toplam)",
         f'=COUNTIF({kal("Alındı mı?")},"Evet")&" / "&COUNTA({kal("Sabit (params.py)")})'),
        ("params.py'ye işlenen / işlenecek",
         f'=COUNTIF({isl},"İŞLENDİ")&" / "&(COUNTIF({bek},"İŞLENMEYİ BEKLİYOR")+COUNTIF({bek},"MENTORA YAZ"))'),
        ("Yeniden basılacak parça satırı", f'=COUNTIF({pt("Durum")},"YENİDEN BAS")'),
        ("Montaj adımı (yapıldı / toplam)", f'=COUNTIF({mon},"Evet")&" / "&COUNTA({mon})'),
    ]
    satir_no = {ad: i for i, (ad, _f) in enumerate(satirlar, 2)}
    for ad, f in satirlar:
        ws.append([ad, re.sub(r"\{([^}]+)\}", lambda m: str(satir_no[m.group(1)]), f)])
    for ad in ("İlerleme (plaka)", "İlerleme (parça)"):
        ws[f"B{satir_no[ad]}"].number_format = "0%"
    ws.append([])
    ws.append([f"Süre/gram: Bambu Studio CLI dilimlemesi, son üretim {datetime.now():%d.%m.%Y %H:%M}. "
               "Kullanım için BAŞLA sayfasına bak."])
    ws.column_dimensions["A"].width = 52
    ws.column_dimensions["B"].width = 20
    for r in range(2, len(satirlar) + 2):
        ws[f"A{r}"].fill = ws[f"B{r}"].fill = GRI_DOLGU
        ws[f"A{r}"].alignment = ws[f"B{r}"].alignment = SARILI
    yazdirma(ws, dikey=True)
    ws.print_title_rows = None


# ------------------------------------------------------------------------------ ana giriş
def kur(sirali: list, eski: dict) -> tuple:
    """Çalışma kitabını kur: (wb, ctx)."""
    ctx = SY.Baglam(sirali=sirali, eski=eski)
    SY.sonlari_hesapla(ctx)
    wb = openpyxl.Workbook()
    ws0 = wb.active
    ws0.title = S.S_BASLA
    wb.create_sheet(S_OZET)
    _sira_sayfasi(wb, ctx)
    _kal_sayfasi(wb, ctx)
    _olcum_sayfasi(wb, ctx)
    SY.yeniden(wb.create_sheet(S.S_YENIDEN), ctx)
    SY.revize(wb.create_sheet(S.S_REVIZE), ctx)
    SY.montaj(wb.create_sheet(S.S_MONTAJ), ctx)
    SY.mdf(wb.create_sheet(S.S_MDF), ctx)
    SY.katalog(wb.create_sheet(S.S_KATALOG), ctx)
    _parca_sayfasi(wb, ctx)
    SY.alinacaklar(wb.create_sheet(S.S_ALIN), ctx)
    SY.sorun(wb.create_sheet(S.S_SORUN), ctx)
    SY.basla(ws0, ctx)
    _ozet_sayfasi(wb, ctx)
    G.eski_sayfasi(wb, eski, ctx.kullanilan)
    return wb, ctx


def takip_yaz(yol: str, sirali: list) -> str | None:
    """sirali: [(proje, plaka, plaka_sonucu)] önerilen baskı sırasında. Yazılamazsa None (uyarı verir)."""
    try:
        eski = G.girdileri_oku(yol)
    except OkunamadiHatasi as e:
        uyari(f"{e}. Dosyaya dokunulmadı, yeni dosya YAZILMADI. Kopyasını alıp dosyayı onarın ya da "
              "elle silin; sonra `bambu_proje.py --dogrula`'yı yeniden çalıştırın.")
        return None
    wb, _ctx = kur(sirali, eski)
    gecici = yol + ".tmp"
    try:
        wb.save(gecici)
        os.replace(gecici, yol)
    except OSError as e:   # PermissionError (Excel kilidi), disk dolu, klasör yok ...
        neden = "Excel'de açık olabilir" if isinstance(e, PermissionError) else type(e).__name__
        uyari(f"{os.path.basename(yol)} yazılamadı ({neden}). Sorunu giderip "
              "`bambu_proje.py --dogrula`'yı yeniden çalıştırın; girdileriniz değişmedi.")
        return None
    finally:
        if os.path.exists(gecici):
            os.remove(gecici)
    return yol
