"""BASKI_TAKIP.xlsx kullanıcı girdilerini koruma: okuma (başlık + anahtar), geri yazma, 'Eski Girdiler'.

Okunamayan dosyaya DOKUNULMAZ: yeniden adlandırılmaz, üzerine yazılmaz (OkunamadiHatasi).
"""

import sys

import openpyxl

import takip_sema as S
from takip_bicim import BASLIK_DOLGU, BASLIK_YAZI


class OkunamadiHatasi(Exception):
    """Mevcut dosya okunamadı: kullanıcı verisi olabilir, yazma yapılmaz."""


def uyari(mesaj: str) -> None:
    print(f"[takip] UYARI: {mesaj}", file=sys.stderr)


def _sayfa_girdileri(ws, spec: S.SayfaSpec) -> dict:
    """{anahtar: {girdi_basligi: (deger, veri_tipi)}} başlığa göre; sütun sırası değişse de çalışır."""
    basliklar = [c.value for c in ws[1]]
    if any(b not in basliklar for b in spec.anahtar):
        if ws.max_row > 1:   # veri var ama anahtar başlığı yok: sessizce atlama, girdi kaybolabilir
            raise OkunamadiHatasi(f"'{ws.title}' sayfasının 1. satırında anahtar başlığı bulunamadı "
                                  f"({', '.join(spec.anahtar)}); başlık satırı değiştirilmiş olabilir")
        return {}
    kolon = {b: basliklar.index(b) for b in basliklar if b is not None}
    eski_sema = spec.yeni_sema_basligi is not None and spec.yeni_sema_basligi not in basliklar
    sonuc = {}
    for satir in ws.iter_rows(min_row=2):
        anahtar = tuple(satir[kolon[b]].value for b in spec.anahtar)
        if anahtar[0] is None:
            continue
        girdi = {}
        for b in spec.girdi:
            if b not in kolon:
                continue
            h = satir[kolon[b]]
            varsayilan = S.VARSAYILAN_DEGERLER.get(b, ()) + (S.ESKI_SEMA_VARSAYILAN.get(b, ()) if eski_sema else ())
            if h.value is None or h.value in varsayilan:
                continue
            girdi[b] = (h.value, h.data_type)
        if girdi:
            sonuc[anahtar] = girdi
    return sonuc


def _uretici_varsayilani(satir) -> bool:
    """Eski Girdiler satırı (sayfa, anahtar, başlık, değer): değer üreticinin varsayılanıysa kullanıcı verisi değildir."""
    baslik, deger = satir[2], satir[3]
    return deger in S.VARSAYILAN_DEGERLER.get(baslik, ()) + S.ESKI_SEMA_VARSAYILAN.get(baslik, ())


def girdileri_oku(yol: str) -> dict:
    """{(sayfa, anahtar...): {girdi_basligi: (deger, tip)}}. Dosya yoksa {}; okunamazsa OkunamadiHatasi."""
    import os
    if not os.path.exists(yol):
        return {}
    try:
        wb = openpyxl.load_workbook(yol)
    except Exception as e:   # bozuk / yarım yazılmış dosya
        raise OkunamadiHatasi(f"{os.path.basename(yol)} okunamadı ({type(e).__name__})") from e
    eski = {}
    for spec in S.SPECS:
        for ad in (spec.ad,) + spec.eski_adlar:
            if ad in wb.sheetnames:
                for a, g in _sayfa_girdileri(wb[ad], spec).items():
                    eski.setdefault((spec.ad,) + a, g)
    if S.S_ESKI in wb.sheetnames:   # önceki turlarda taşınanlar yeniden üretimde de kalır
        eski[S.ESKI_SATIRLAR] = [r for r in wb[S.S_ESKI].iter_rows(min_row=2, values_only=True)
                                 if r[0] is not None and not _uretici_varsayilani(r)]
    return eski


def geri_yaz(ws, satir: int, basliklar, girdiler: dict | None) -> None:
    """Eski girdileri başlığa göre yaz. Metin olarak girilmiş '=...' değerleri formül olmaz."""
    if not girdiler:
        return
    for baslik, (deger, tip) in girdiler.items():
        if baslik not in basliklar:
            continue
        hucre = ws.cell(row=satir, column=basliklar.index(baslik) + 1)
        hucre.value = deger
        if tip == "s" and isinstance(deger, str) and deger.startswith("="):
            hucre.data_type = "s"


def al(eski: dict, kullanilan: set, anahtar: tuple):
    g = eski.get(anahtar)
    if g is not None:
        kullanilan.add(anahtar)
    return g


def eski_sayfasi(wb, eski: dict, kullanilan: set) -> int:
    """Yeni plan/parça/sabit ile eşleşmeyen eski girdiler kaybolmaz, burada listelenir."""
    artik = [(a, g) for a, g in eski.items() if isinstance(a, tuple) and a not in kullanilan]
    onceki = eski.get(S.ESKI_SATIRLAR, [])
    if not artik and not onceki:
        return 0
    ws = wb.create_sheet(S.S_ESKI)
    ws.append(["Sayfa", "Anahtar", "Girdi başlığı", "Değer"])
    for c in ws[1]:
        c.fill, c.font = BASLIK_DOLGU, BASLIK_YAZI
    for r in onceki:
        ws.append(list(r[:4]))
    for (sayfa, *anahtar), girdi in artik:
        for baslik, (deger, _tip) in girdi.items():
            ws.append([sayfa, " / ".join(str(x) for x in anahtar), baslik, str(deger)])
    for h, g in zip("ABCD", (16, 70, 26, 40)):
        ws.column_dimensions[h].width = g
    for satir in ws.iter_rows(min_row=2):      # '=' ile başlayan metin formül olmasın (DDE/formül enjeksiyonu)
        for c in satir:
            if isinstance(c.value, str) and c.value.startswith(("=", "+", "-", "@")):
                c.data_type = "s"
    if artik:
        uyari(f"{len(artik)} eski girdi yeni plan/parçalarla eşleşmedi (etiket/ad değişti); "
              f"'{S.S_ESKI}' sayfasına taşındı.")
    return len(artik)
