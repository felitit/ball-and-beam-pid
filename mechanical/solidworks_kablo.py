"""Kablolari (out/gorsel/kablo/K##_ad.step) SolidWorks montajina sabit bilesen olarak ekler.

STEP -> .sldprt (out/gorsel/solidworks/kablo/) -> renk/doku -> AddComponent5 -> FixComponent. Mate YOK; mate
zincirinden SONRA eklenir. Kablolar statik dinlenme pozundadir (kirisa bagli uclar kiris egilince takip etmez).
"""

import json
import os
from dataclasses import dataclass

import solidworks_doku as D
import solidworks_montaj as M

KABLO_SRC = os.path.join(M.HERE, "out", "gorsel", "kablo")
KABLO_DST = os.path.join(M.DST, "kablo")
LISTE = os.path.join(KABLO_SRC, "kablo_listesi.json")
KONUM_TOLERANSI_MM = 0.05


@dataclass(frozen=True)
class Kablo:
    no: str
    ad: str
    rgb: tuple
    p2m: str | None
    step: str

    @property
    def sldprt_adi(self):
        return os.path.splitext(self.step)[0]


# ------------------------------------------------------------------ saf mantik
def kablo_oku(json_yol=LISTE):
    with open(json_yol, encoding="utf-8") as f:
        veri = json.load(f)
    return tuple(Kablo(no=k["no"], ad=k["ad"], rgb=tuple(k["rgb"]), p2m=k.get("p2m_oneri"), step=k["step"])
                 for k in veri["kablolar"])


def kablo_malzeme(kablo):
    """('p2m', goreli yol) kutuphanede varsa; yoksa ('rgb', (r, g, b)) -> color.p2m + duz renk."""
    return ("p2m", kablo.p2m) if kablo.p2m else ("rgb", kablo.rgb)


def gerekli_p2m(kablolar):
    return sorted({k.p2m for k in kablolar if k.p2m} | ({D.RENK_P2M} if any(not k.p2m for k in kablolar) else set()))


def beklenen_bilesen_sayisi(n_kablo, n_parca=len(M.PARCALAR)):
    return n_parca + n_kablo


# ------------------------------------------------------------------ COM
def mate_sayisi(asm):
    """Montaj agacindaki mate alt-ozellik sayisi (MateGroup altindakiler)."""
    n, f = 0, asm.FirstFeature
    while f:
        if f.GetTypeName2 == "MateGroup":
            sub = f.GetFirstSubFeature
            while sub:
                n, sub = n + 1, sub.GetNextSubFeature
        f = f.GetNextFeature
    return n


def sldprt_guncel(hedef, kaynak):
    """.sldprt var ve STEP'ten eski degil mi? (STEP yoksa mevcut .sldprt kullanilir.)"""
    if not os.path.exists(hedef):
        return False
    return not os.path.exists(kaynak) or os.path.getmtime(hedef) >= os.path.getmtime(kaynak)


def kablo_sldprt_uret(sw, kablolar, hizli=False):
    """STEP -> .sldprt (kablo/ klasorune); hizli ise STEP'ten eski olmayan mevcut dosyayi kullanir."""
    os.makedirs(KABLO_DST, exist_ok=True)
    for k in kablolar:
        hedef = os.path.join(KABLO_DST, k.sldprt_adi + ".sldprt")
        kaynak = os.path.join(KABLO_SRC, k.step)
        if hizli and sldprt_guncel(hedef, kaynak):
            continue
        M.step_donustur(sw, kaynak, hedef)


def kablo_belgeleri_ac(sw, kablolar):
    belge = {}
    for k in kablolar:
        e, w = M.i4(), M.i4()
        d = sw.OpenDoc6(os.path.join(KABLO_DST, k.sldprt_adi + ".sldprt"), 1, 1, "", e, w)
        if d is None:
            raise RuntimeError(f"kablo parcasi acilamadi: {k.sldprt_adi} (hata {e.value})")
        belge[k.no] = d
    return belge


def kablo_gorunum_uygula(sw, kablolar, belge, dizin):
    """Her kablo parcasina p2m dokusu ya da duz renk; geri okuma dogrular, kaydeder.
    Doner: {no: ('p2m' | 'rgb', rapor)}."""
    D.p2m_dogrula(dizin, gerekli_p2m(kablolar))
    sonuc = {}
    for k in kablolar:
        d = belge[k.no]
        govdeler = list(d.GetBodies2(0, False))
        tur, deger = kablo_malzeme(k)
        if tur == "p2m":
            D.p2m_ata(d.Extension, D.p2m_yolu(dizin, deger), govdeler)
        else:
            D.renk_ata(d.Extension, dizin, govdeler, deger)
        rapor = D.parca_rapor(d.Extension, len(govdeler))
        if rapor["sayac"] < 1 or rapor["atanan"] != len(govdeler):
            raise RuntimeError(f"{k.no}: render malzemesi dogrulanamadi {rapor}")
        if not d.Save3(1, M.i4(), M.i4()):
            raise RuntimeError(f"{k.no}: kablo parcasi kaydedilemedi")
        sonuc[k.no] = (tur, rapor)
        M.log(f"  {k.no} {k.ad:<14s} {tur:<4s} count2={rapor['sayac']} govde={rapor['atanan']}/{len(govdeler)} "
              f"{rapor['dosyalar']}")
    return sonuc


def kablolari_ekle(sw, asm, kablolar, belge):
    """Kablo bilesenlerini ekler ve sabitler (mate yok). Konumu parca kutusuyla dogrular. Doner: {no: bilesen}."""
    bilesenler = {}
    for k in kablolar:
        d = belge[k.no]
        bx = d.GetPartBox(True)
        mrk = [(bx[i] + bx[i + 3]) / 2.0 for i in range(3)]
        c = asm.AddComponent5(os.path.join(KABLO_DST, k.sldprt_adi + ".sldprt"), 0, "", False, "", *mrk)
        if c is None:
            raise RuntimeError("kablo bileseni eklenemedi: " + k.no)
        asm.ClearSelection2(True)
        c.Select4(False, asm.SelectionManager.CreateSelectData, False)
        M.ara(asm, "FixComponent")
        asm.ClearSelection2(True)
        sapma = max(abs(a - b) for a, b in zip(c.GetBox(False, False), bx)) / M.MM
        if not c.IsFixed or sapma > KONUM_TOLERANSI_MM:
            raise RuntimeError(f"{k.no}: sabit={c.IsFixed}, konum sapmasi {sapma:.3f} mm")
        bilesenler[k.no] = c
    M.log(f"kablo bilesenleri eklendi ve sabitlendi: {len(bilesenler)}")
    return bilesenler


def kablolari_kapat(sw, kablolar):
    """AddComponent5 icin actigimiz kablo parca pencerelerini kapatir (montaj bellekte tutar)."""
    for k in kablolar:
        sw.CloseDoc(os.path.join(KABLO_DST, k.sldprt_adi + ".sldprt"))


def bilesen_sayisi(asm):
    return len(asm.GetComponents(True) or ())
