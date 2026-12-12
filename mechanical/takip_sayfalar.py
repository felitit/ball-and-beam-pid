"""BASKI_TAKIP.xlsx rehber sayfaları: BAŞLA, Revize, Montaj, MDF Taban, Parça Kataloğu, Alınacaklar,
Sorun Giderme, Yeniden Bas. Baskı Sırası / Parça Takibi / Kalibrasyon / Özet: bambu_takip.py.
"""

from dataclasses import dataclass, field

from openpyxl.styles import Font

import bambu_proje as B
import takip_girdi as G
import takip_kayit as KY
import takip_sema as S
import takip_veri_kal as VK
import takip_veri_montaj as VM
from takip_bicim import (BASLIK_DOLGU, BASLIK_YAZI, GRI_DOLGU, KALIN, MAVI, SARILI, TURUNCU, YESIL, baslik_yaz,
                         girdi_sutun, harf, kural, metin_sayfasi, sar, yazdirma)

PARCA_YON = {
    "a_test_kuponu": "modelleme yönü (düz)", "b_mentese_kule": "x -90: duvar yatık, flanş üstte",
    "b_ara_bilezik": "modelleme yönü (dik halka)", "b_yatak_blogu_arti": "x +90: rulman yuvası yukarı",
    "b_yatak_blogu_eksi": "x -90: rulman yuvası yukarı", "c_servo_yatagi": "modelleme yönü",
    "c_servo_kolu_adaptoru": "modelleme yönü (düz yatık)", "d_ayar_kolu": "x +180: flanş tablada, şerit dik",
    "e_ray_tasiyici": "modelleme yönü (düz)", "e_tel_kelepce": "y -90: klemens cebi yukarı",
    "f_tavan_tuneli": "x +180: tavan tablada (ters)", "g_uc_blok_tampon": "modelleme yönü: kollar tablada",
    "g_uc_blok_tof": "modelleme yönü: kollar tablada", "g_limit_ayagi": "modelleme yönü: sütun dik",
    "g_limit_kopru": "modelleme yönü: ayak tablada, sütun dik", "g_limit_cifti": "modelleme yönü: ayak tablada",
    "g_tampon_pedi": "modelleme yönü", "g_tof_halka": "modelleme yönü",
    "j_bilye_kafesi": "x +180: tavan tablada, pimler yukarı", "h_esp32_plaka": "modelleme yönü",
    "h_xh_plaka": "modelleme yönü", "h_kablo_tutucu": "modelleme yönü: plaka tablada",
    "h_kiris_kablo_klipsi_a": "y +90: halka ekseni dik", "h_kiris_kablo_klipsi_b": "y +90: halka ekseni dik",
    "h_kablo_dikme": "modelleme yönü: dik (destek açık)", "h_kablo_kanali_a": "modelleme yönü: yatık",
    "h_kablo_kanali_b": "modelleme yönü: yatık", "h_kablo_kanali_kapak": "modelleme yönü: yatık",
    "h_kablo_gromet": "modelleme yönü: flanş tablada, tüp dik", "h_taban_ayagi": "x +180: üst plaka tablada",
}
YOK_METNI = "(rehberde tanımı yok: Geliştirici güncelleyecek)"
YON_NOTU = "3MF/STL zaten baskı yönünde hazır: Bambu Studio'da döndürme, yüzeye yatırma, ölçek değiştirme."
DURUMLAR_ALIN = "Alınacak,Sipariş verildi,Elde,Geldi"


@dataclass
class Baglam:
    sirali: list
    eski: dict
    kullanilan: set = field(default_factory=set)
    son: dict = field(default_factory=dict)   # sayfa adı -> son veri satırı

    def aralik(self, sayfa: str, sutun_harf: str) -> str:
        return f"'{sayfa}'!${sutun_harf}$2:${sutun_harf}${self.son[sayfa]}"

    def kapat(self, sayfa: str, son: int) -> None:
        """Sayfa kurulunca gerçek son satır, önceden hesaplanan (formüllerde kullanılan) ile aynı olmalı."""
        assert self.son[sayfa] == son, f"{sayfa}: önceden hesaplanan son satır {self.son[sayfa]}, gerçek {son}"


def _parca_sirasi(ctx: Baglam) -> list:
    """(parça, adet toplamı, malzeme, [proje / plaka], filament) ilk görülme sırasıyla."""
    sonuc: dict = {}
    for _sira, (proje, plaka, _ps) in enumerate(ctx.sirali, 1):
        for ad, adet in plaka.parcalar:
            k = sonuc.setdefault(ad, {"adet": 0, "yer": [], "fil": proje.filament})
            k["adet"] += adet
            k["yer"].append(f"{proje.dosya} / {plaka.etiket}")
    return [(ad, v["adet"], "ABS" if v["fil"] == "abs" else "PLA", v["yer"]) for ad, v in sonuc.items()]


def sonlari_hesapla(ctx: Baglam) -> None:
    """Sayfalar arası formüller için her sayfanın son veri satırı (sayfalar kurulmadan önce)."""
    ctx.son.update({
        S.S_SIRA: len(ctx.sirali) + 1,
        S.S_PARCA: sum(len(p.parcalar) for _pr, p, _ps in ctx.sirali) + 1,
        S.S_KAL: len(VK.OLCULER) + 1,
        S.S_MONTAJ: len(VM.MONTAJ) + 1,
        S.S_MDF: len(VM.mdf_delikleri()) + 1,
        S.S_KATALOG: len(_parca_sirasi(ctx)) + 1,
        S.S_ALIN: len(VM.ALINACAKLAR) + 1,
    })


def _montaj_adimlari(parca: str) -> str:
    return ", ".join(a.id for a in VM.MONTAJ if parca in a.parcalar) or "-"


# ------------------------------------------------------------------------------ BAŞLA
def _canli_formuller(ctx: Baglam) -> list:
    """BAŞLA'daki 'şimdi ne yapmalıyım' satırları: (etiket, formül; {r} = kendi satır numarası)."""
    sira = lambda ad: ctx.aralik(S.S_SIRA, harf(S.SIRA_BASLIK, ad))      # noqa: E731
    kal = lambda ad: ctx.aralik(S.S_KAL, harf(S.KAL_BASLIK, ad))         # noqa: E731
    mon = lambda ad: ctx.aralik(S.S_MONTAJ, harf(S.MONTAJ_BASLIK, ad))  # noqa: E731
    bas, bek = sira("Basılabilir sıra"), sira("Bekleyen sıra")
    pt_durum = ctx.aralik(S.S_PARCA, harf(S.PARCA_BASLIK, "Durum"))
    ilk = f"MATCH(MIN({bas}),{bas},0)"
    return [
        ("Sıradaki basılabilir plaka", f'=IFERROR(INDEX({sira("Plaka")},{ilk}),'
                                      '"Şu an basılabilir plaka yok (alttaki satıra bak)")'),
        ("Tahmini süre / gram", f'=IFERROR(INDEX({sira("Süre")},{ilk})&" / "&INDEX({sira("Gram")},{ilk})&" g","")'),
        ("Sıradaki plaka neyi bekliyor", f'=IFERROR(INDEX({sira("Basmadan önce gerekenler")},'
                                         f'MATCH(MIN({bek}),{bek},0)),"Tüm plakalar basıldı")'),
        ("Ölçülecek madde (alınmadı)", f'=COUNTIF({kal("Durum")},"ÖLÇÜ BEKLİYOR")'),
        ("geliştiriciye bildirilecek / işlenecek ölçü", f'=COUNTIF({kal("Durum")},"İŞLENMEYİ BEKLİYOR")+'
                                                   f'COUNTIF({kal("Durum")},"MENTORA YAZ")'),
        ("Yeniden basılacak parça satırı", f'=COUNTIF({pt_durum},"YENİDEN BAS")'),
        ("Sıradaki montaj adımı", f'=IFERROR(INDEX({mon("Adım")},C{{r}})&" - "&INDEX({mon("İş")},C{{r}}),'
                                  '"Montaj tamam")'),
    ]


def _rehber_metni(ctx: Baglam) -> list:
    sayfalar = [
        (S.S_SIRA, f"{len(ctx.sirali)} plakanın baskı sırası, süre/gram, neyi beklediği, bastıktan sonra kontrol. "
                   "Baskı durumunu buraya yaz."),
        (S.S_KAL, "EN ÖNEMLİ: kupon ve parça ölçümleri; nasıl ölçüleceği, kabul değeri, ölçü kutusu."),
        (S.S_OLCUM, "Yazdığın ölçülerin özeti ve params.py'ye işlenme durumu (otomatik)."),
        (S.S_YENIDEN, "Ölçü sonrası değişen ve yeniden basılacak parçalar (Geliştirici yazar)."),
        (S.S_REVIZE, "Ölçü gelince ne olur: geliştiricinin izlediği adımlar."),
        (S.S_MONTAJ, "Parça parça montaj: nereye, hangi vida, hangi alet, kabul ölçüsü, test."),
        (S.S_MDF, "MDF tabana delik/vida/gromet konumları (sol-alt köşeden mm)."),
        (S.S_KATALOG, "Tüm parçalar: ne işe yarar, malzeme, baskı ayarı, dosya adı."),
        (S.S_PARCA, "Parça x plaka takibi: basılan/yedek/yeniden basım."),
        (S.S_ALIN, "Alınacaklar, vida/cıvata listesi, eldekiler."),
        (S.S_SORUN, "Baskı ve montajda sık sorunlar."),
    ]
    return [
        ("Renkler", None),
        ("SARI hücre", "Senin yazacağın yer (ölçü, durum, tarih, not). Yenilemede korunur."),
        ("Gri hücre", "Otomatik (formül ya da üretici). Elle değiştirme."),
        ("Yeşil / mavi / turuncu / kırmızı", "Yeşil = tamam, mavi = sırada, turuncu = dikkat/bekliyor, "
         "kırmızı = sorun/ret."),
        ("Sayfalar", None),
    ] + sayfalar + [
        ("Ölçü yazma kuralları", None),
        ("Ondalık", "Virgül kullan (3,2). Sayıyı yaz, birimi 'Birim / not' kutusuna yaz. Nokta (3.2) Excel'de "
         "tarihe dönebilir."),
        ("Kaydet ve kapat", "Dosya Excel'de açıkken Geliştirici yenileyemez (uyarı verir, girdilerin değişmez). "
         "Ölçü yazıp kaydet, Excel'i kapat, sonra geliştiriciye haber ver."),
        ("Kendi sütunun", "Yenilemede dosya yeniden kurulur: kendi eklediğin sütun/sayfa kalmaz. Notlarını SARI "
         "'Not' kutularına yaz."),
        ("geliştiriciye ne zaman ne yaz (şablonlar)", None),
    ] + [(ad, cumle) for ad, cumle in VK.SABLONLAR] + [
        ("Takıldığında", "Geliştirici ölçü aralık dışındaysa, kontrol.py FAIL verirse, parça tasarımı gerekiyorsa ya "
         "da belgeler çelişiyorsa mekanik/tasarım oturumlarına danışır ve cevabı bekler. 'Mentor' = baskı-kalite "
         "sorumlusu (bu rehberin sahibi): kritik yol sırasını, params.py işlemeyi ve yeniden basım kararını o verir."),
    ]


def basla(ws, ctx: Baglam) -> None:
    metin_sayfasi(ws, [
        ("Ball-and-beam: baskı, kalibrasyon ve montaj rehberi", None),
        ("Bu dosya ne için", "Tek dosya: baskı sırası, kalibrasyon ölçümleri, revize, montaj ve alışveriş listesi. "
         "İlk kez montaj yapıyorsan sayfaları soldan sağa izle. Bu dosya Geliştirici tarafından yenilenir; SARI "
         "hücreler senindir ve yenilemede korunur."),
        ("ŞİMDİ NE YAPMALIYIM? (otomatik)", None),
    ])
    mon_yapildi = ctx.aralik(S.S_MONTAJ, harf(S.MONTAJ_BASLIK, "Yapıldı mı?"))
    for etiket, formul in _canli_formuller(ctx):
        ws.append([etiket, None])
        r = ws.max_row
        ws[f"B{r}"] = formul.replace("{r}", str(r))
        if etiket.startswith("Sıradaki montaj"):
            ws[f"C{r}"] = f'=IFERROR(MATCH(TRUE,INDEX({mon_yapildi}<>"Evet",0),0),"")'
            ws[f"C{r}"].font = Font(color="808080", size=9)
        ws[f"A{r}"].font = KALIN
        ws[f"B{r}"].fill = ws[f"A{r}"].fill = GRI_DOLGU
        ws[f"A{r}"].alignment = ws[f"B{r}"].alignment = SARILI
    metin_sayfasi(ws, _rehber_metni(ctx))
    ws.freeze_panes = "A2"
    yazdirma(ws, dikey=True)
    ws.print_title_rows = None


# ------------------------------------------------------------------------------ REVİZE / SORUN
def revize(ws, ctx: Baglam) -> None:
    baslik_yaz(ws, S.REVIZE_BASLIK, [8, 12, 120], "A2")
    for a, kim, ne in VK.REVIZE_ADIMLARI:
        ws.append([a, kim, ne])
    ws.append([])
    ws.append(["Not", "", VK.REVIZE_NOT])
    ws.append(["Örnek", "", "Çıtayı 21,1 mm ölçtün: Kalibrasyon'da KIRIS_G kutusuna 21,1 yaz, 'Alındı mı?' Evet, "
               "kaydet, kapat. Geliştirici KIRIS_G = 21.1 yapar, ray ve tünel yeniden üretilir, kontrol.py PASS "
               "olmalı. 21'den büyük olduğu için tünel etek uyarısı çıkabilir: bu durumda Geliştirici durur ve "
               "danışmana sorar. Sonuç: e_ray_tasiyici ve f_tavan_tuneli 'Yeniden Bas' listesine girer."])
    sar(ws, "ABC", ws.max_row)
    yazdirma(ws)


def sorun(ws, ctx: Baglam) -> None:
    baslik_yaz(ws, S.SORUN_BASLIK, [38, 36, 80, 30], "B2")
    for satir in VK.SORUNLAR:
        ws.append(list(satir))
    son = ws.max_row
    sar(ws, "ABCD", son)
    ws.auto_filter.ref = f"A1:D{son}"
    yazdirma(ws)


# ------------------------------------------------------------------------------ MDF TABAN
def mdf(ws, ctx: Baglam) -> None:
    baslik_yaz(ws, S.MDF_BASLIK, [24, 34, 14, 14, 12, 12, 30, 52, 12, 14, 26], "C2")
    for d in VM.mdf_delikleri():
        satir = G.al(ctx.eski, ctx.kullanilan, (S.S_MDF, d.id))
        ws.append([d.id, d.parca, d.mdf_x, d.mdf_y, d.x, d.y, d.vida, d.not_, "Hayır", "Hayır", None])
        G.geri_yaz(ws, ws.max_row, S.MDF_BASLIK, satir)
    son = ws.max_row
    ctx.kapat(S.S_MDF, son)
    h = lambda ad: harf(S.MDF_BASLIK, ad)   # noqa: E731
    sar(ws, "".join(h(a) for a in S.MDF_BASLIK[:8]), son)
    delindi, vida, son_k = h("Delindi mi?"), h("Vidalandı mı?"), h("Not")
    girdi_sutun(ws, delindi, son, S.EVET_HAYIR)
    girdi_sutun(ws, vida, son, S.EVET_HAYIR)
    girdi_sutun(ws, son_k, son)
    kural(ws, f"A2:{son_k}{son}", f'${vida}2="Evet"', YESIL)
    kural(ws, f"A2:{son_k}{son}", f'${delindi}2="Evet"', MAVI)
    notlar = [
        "KURALLAR: MDF'yi üstten bak; uzun kenar yatay; ToF ucu (-x) SOL, servo/limit köprüsü (+x) SAĞ; ESP (+y) "
        "kenarı ÜST. X ve Y, MDF'nin sol-alt köşesinden ölçülür (taban çerçevesi: merkez + 350 / + 70).",
        f"Pilot delik {VM.AHSAP_PILOT} mm, derinlik en çok {VM.PILOT_DERINLIK} mm (MDF 18; vida 4x14 kavraması "
        "9-11 mm). Parçayı tahtaya koyup deliklerinden işaretleyerek sayıyla karşılaştır.",
        "ÇİZİM: out/bambu/mdf/ klasöründe MDF_OLCULU.pdf (her grup ayrı, kenardan mm), MDF_MARANGOZ.pdf (MARANGOZA VERİLECEK: tek A köşesinden, matkap ve derinlikle), MDF_CIZIM.pdf (üst ve alt görünüş, numaralı delikler + tablo), "
        "MDF_UST.dxf ve MDF_ALT.dxf (CAD). Yeniden üretmek için: python mdf_cizim.py.",
        "Kablo kanalı gromet delikleri (Ø12 ve Ø8) ve klips/dikme/ayak vida konumları: kablo kanalı parçaları "
        "kesinleşince eklenecek (şimdilik yok).",
    ]
    ws.append([])
    for n in notlar:
        ws.append([None, n])
        ws[f"B{ws.max_row}"].alignment = SARILI
    ws.auto_filter.ref = f"A1:{son_k}{son}"
    yazdirma(ws)


# ------------------------------------------------------------------------------ MONTAJ
def _hazir_formul(adim: VM.Adim, ctx: Baglam) -> str:
    if not adim.parcalar:
        return "-"
    ad_a = ctx.aralik(S.S_KATALOG, harf(S.KATALOG_BASLIK, "Parça"))
    du_a = ctx.aralik(S.S_KATALOG, harf(S.KATALOG_BASLIK, "Durum"))
    sart = ",".join(f'COUNTIFS({ad_a},"{p}",{du_a},"TAMAM")>0' for p in dict.fromkeys(adim.parcalar))
    return f'=IF(AND({sart}),"HAZIR","BASILACAK")'


def montaj(ws, ctx: Baglam) -> None:
    baslik_yaz(ws, S.MONTAJ_BASLIK, [7, 22, 34, 24, 34, 40, 30, 80, 46, 10, 13, 11, 12, 28], "D2")
    for a in VM.MONTAJ:
        ws.append([a.id, a.asama, a.is_, ", ".join(a.parcalar) or "-", a.birlesir, a.eleman, a.alet, a.nasil,
                   a.kontrol, a.test, None, "Hayır", None, None])
        r = ws.max_row
        ws[f"{harf(S.MONTAJ_BASLIK, 'Parçalar hazır mı?')}{r}"] = _hazir_formul(a, ctx)
        G.geri_yaz(ws, r, S.MONTAJ_BASLIK, G.al(ctx.eski, ctx.kullanilan, (S.S_MONTAJ, a.id)))
    son = ws.max_row
    ctx.kapat(S.S_MONTAJ, son)
    h = lambda ad: harf(S.MONTAJ_BASLIK, ad)   # noqa: E731
    sar(ws, "".join(h(a) for a in S.MONTAJ_BASLIK[:11]), son)
    yap, tar, notu, hazir = h("Yapıldı mı?"), h("Tarih"), h("Not"), h("Parçalar hazır mı?")
    girdi_sutun(ws, yap, son, S.EVET_HAYIR)
    girdi_sutun(ws, tar, son, bicim="dd.mm.yyyy")
    girdi_sutun(ws, notu, son)
    kural(ws, f"A2:{notu}{son}", f'${yap}2="Evet"', YESIL)
    kural(ws, f"{hazir}2:{hazir}{son}", f'${hazir}2="BASILACAK"', TURUNCU, True)
    kural(ws, f"B2:B{son}", 'LEFT($B2,1)="8"', TURUNCU)
    ws.auto_filter.ref = f"A1:{notu}{son}"
    yazdirma(ws)


# ------------------------------------------------------------------------------ PARÇA KATALOĞU
def _ayar_metni(ad: str) -> str:
    a = B.PARCA_AYAR[ad]
    t = f"{a.katman:g} mm katman, {a.duvar} duvar, %{a.dolgu} dolgu"
    if a.brim:
        t += f", brim {a.brim:g} mm"
    return t + (", destek YOK" if a.destek is False else "")


def katalog(ws, ctx: Baglam) -> None:
    baslik_yaz(ws, S.KATALOG_BASLIK, [26, 46, 7, 9, 34, 30, 52, 30, 52, 30, 30, 14, 9, 8, 13, 26], "B2")
    pt = lambda ad: ctx.aralik(S.S_PARCA, harf(S.PARCA_BASLIK, ad))   # noqa: E731
    for ad, adet, malz, yerler in _parca_sirasi(ctx):
        ws.append([ad, VM.PARCA_NE_ISE.get(ad, YOK_METNI), adet, malz, _ayar_metni(ad),
                   PARCA_YON.get(ad, YOK_METNI), "\n".join(yerler),
                   B.OLCU_BEKLEYEN.get(ad, "-"), VM.PARCA_KONTROL.get(ad, YOK_METNI),
                   f"out/stl/{ad}.stl", f"out/3mf/{ad}.3mf",
                   _montaj_adimlari(ad), None, None, None, None])
        r = ws.max_row
        ba, ka, du = harf(S.KATALOG_BASLIK, "Basılan"), harf(S.KATALOG_BASLIK, "Kalan"), harf(S.KATALOG_BASLIK, "Durum")
        ws[f"{ba}{r}"] = f"=SUMIF({pt('Parça')},A{r},{pt('Toplam basılan')})"
        ws[f"{ka}{r}"] = f"=SUMIF({pt('Parça')},A{r},{pt('Kalan')})"
        ws[f"{du}{r}"] = (f'=IF(COUNTIFS({pt("Parça")},A{r},{pt("Durum")},"YENİDEN BAS")>0,"YENİDEN BAS",'
                          f'IF({ka}{r}=0,"TAMAM",IF({ba}{r}>0,"KISMEN","BASILACAK")))')
        G.geri_yaz(ws, r, S.KATALOG_BASLIK, G.al(ctx.eski, ctx.kullanilan, (S.S_KATALOG, ad)))
    son = ws.max_row
    ctx.kapat(S.S_KATALOG, son)
    h = lambda ad: harf(S.KATALOG_BASLIK, ad)   # noqa: E731
    sar(ws, "".join(h(a) for a in S.KATALOG_BASLIK[:-1]), son)
    girdi_sutun(ws, h("Not"), son)
    kural(ws, f"A2:{h('Not')}{son}", f'${h("Durum")}2="TAMAM"', YESIL)
    kural(ws, f"A2:{h('Not')}{son}", f'${h("Durum")}2="YENİDEN BAS"', TURUNCU, True)
    ws.append([])
    ws.append([None, YON_NOTU + " Plaka ve süre bilgisi: Baskı Sırası."])
    ws[f"B{ws.max_row}"].alignment = SARILI
    ws.auto_filter.ref = f"A1:{h('Not')}{son}"
    yazdirma(ws)


# ------------------------------------------------------------------------------ ALINACAKLAR
def alinacaklar(ws, ctx: Baglam) -> None:
    baslik_yaz(ws, S.ALIN_BASLIK, [34, 38, 42, 16, 16, 18, 24, 44, 14, 24], "B2")
    for k in VM.ALINACAKLAR:
        ws.append([k.ad, k.spec, k.nerede, k.docs_adet, k.kod_adet, k.grup, k.kaynak, k.not_, None, None])
        r = ws.max_row
        G.geri_yaz(ws, r, S.ALIN_BASLIK, G.al(ctx.eski, ctx.kullanilan, (S.S_ALIN, k.ad)))
        if k.not_.startswith("ÇELİŞKİ"):
            ws[f"{harf(S.ALIN_BASLIK, 'Açıklama')}{r}"].font = Font(bold=True, color="C00000")
    son = ws.max_row
    ctx.kapat(S.S_ALIN, son)
    h = lambda ad: harf(S.ALIN_BASLIK, ad)   # noqa: E731
    sar(ws, "".join(h(a) for a in S.ALIN_BASLIK[:8]), son)
    durum, grup = h("Durum"), h("Grup")
    girdi_sutun(ws, durum, son, DURUMLAR_ALIN)
    girdi_sutun(ws, h("Not"), son)
    kural(ws, f"A2:{h('Not')}{son}", f'OR(${grup}2="Elde",${grup}2="Basılır",${durum}2="Elde",${durum}2="Geldi")', YESIL)
    ws.auto_filter.ref = f"A1:{h('Not')}{son}"
    yazdirma(ws)


# ------------------------------------------------------------------------------ YENİDEN BAS
def yeniden(ws, ctx: Baglam) -> None:
    baslik_yaz(ws, S.YENIDEN_BASLIK, [28, 22, 14, 14, 12, 24], "A2")
    pt_a = ctx.aralik(S.S_PARCA, harf(S.PARCA_BASLIK, "Parça"))
    pt_d = ctx.aralik(S.S_PARCA, harf(S.PARCA_BASLIK, "Durum"))
    for sabit, kayit in KY.ISLENEN.items():
        for parca in kayit.get("yeniden_bas", ()):
            ws.append([parca, sabit, kayit.get("deger"), kayit.get("tarih"), kayit.get("commit"), None])
            r = ws.max_row
            ws[f"F{r}"] = f'=IFERROR(INDEX({pt_d},MATCH(A{r},{pt_a},0)),"")'
    if ws.max_row == 1:
        ws.append(["(şu an yeniden basılacak parça yok)", None, None, None, None, None])
    sar(ws, "ABCDEF", ws.max_row)
    yazdirma(ws)
