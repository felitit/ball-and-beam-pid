"""MDF taban çizimi: üstten ve alttan görünüş (DXF + PDF/PNG). Hangi parça nereye gelir, hangi delik nereye açılır.

Kullanım (mechanical/ içinde):
    .venv/Scripts/python.exe mdf_cizim.py            # out/bambu/mdf/ altına yazar

Koordinat: MDF'nin sol-alt köşesi (0, 0); X uzun kenar boyunca (0..700), Y kısa kenar (0..140). ÜST görünüşte ToF ucu
(-x) SOL, servo/limit köprüsü (+x) SAĞ, ESP (+y) kenarı ÜST. ALT görünüş: tabanı uzun kenar ekseninde ters çevirmiş
bakış (X aynı, Y' = 140 - Y). Delik listesi takip_veri_montaj.mdf_delikleri() ile aynıdır (BASKI_TAKIP.xlsx MDF Taban).
"""

import math
import os
import sys
from dataclasses import dataclass

import ezdxf

import params as P   # noqa: E402
import takip_veri_montaj as VM   # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
CIKTI = os.path.join(HERE, "out", "bambu", "mdf")
OX, OY = P.TABAN_L / 2.0, P.TABAN_G / 2.0    # taban merkezi -> sol-alt köşe
PILOT_D = 3.0


@dataclass(frozen=True)
class Parca:
    ad: str
    poligon: tuple      # taban çerçevesi (x, y) köşeleri
    yuz: str            # "ust" | "alt"
    stil: str = "dolu"  # "dolu" | "kesik" (kayma/izin alanı)
    renk: str = "#9dc3e6"


def _kutu(x0, x1, y0, y1) -> tuple:
    return ((x0, y0), (x1, y0), (x1, y1), (x0, y1))


def _donuk_kutu(cx, cy, boy, en, aci) -> tuple:
    c, s = math.cos(math.radians(aci)), math.sin(math.radians(aci))
    return tuple((cx + dx * c - dy * s, cy + dx * s + dy * c)
                 for dx, dy in ((-boy / 2, -en / 2), (boy / 2, -en / 2), (boy / 2, en / 2), (-boy / 2, en / 2)))


def _servo_kayma() -> tuple:
    """Servo yatağı kayma alanı (r_b = 86..250): şerit ve ayak bloğu birleşimi."""
    r0, r1 = P.R_B[0], P.R_B[-1]
    s_min = P.TABAN_VIDA_X - (r1 - P.A_KOL)
    s_max = P.TABAN_VIDA_X - (r0 - P.A_KOL)
    fa, fb = s_min - P.M4_DELIK / 2.0 - 5.0, s_max + P.M4_DELIK / 2.0 + 5.0
    serit = _kutu((r0 - P.A_KOL) + fa, (r1 - P.A_KOL) + fb, P.AYAK_Y0, P.AYAK_SERIT_Y1)
    blok = _kutu((r0 - P.A_KOL) + P.YATAK_SERVO_X0, (r1 - P.A_KOL) + P.YATAK_SERVO_X1, P.AYAK_Y0, P.AYAK_Y1)
    return serit, blok


def parcalar() -> tuple:
    serit, blok = _servo_kayma()
    xlx, xly = P.XH_L + 2 * P.XH_PAY_X, P.XH_G + 2 * P.XH_PAY_Y
    xox, xoy = P.XH_X0 - P.XH_PAY_X, P.XH_Y0 - P.XH_PAY_Y
    elx, ely, _ = P.ESP_PLAKA
    k = P.ON_OLUK_KULAK
    ust = [
        Parca("kule +y", _kutu(-P.FLANS_X, P.FLANS_X, P.FLANS_Y0, P.KULE_Y_IC + P.KULE_T), "ust"),
        Parca("kule -y", _kutu(-P.FLANS_X, P.FLANS_X, -(P.KULE_Y_IC + P.KULE_T), -P.FLANS_Y0), "ust"),
        Parca("ESP32 plakası", _kutu(P.ESP_X0, P.ESP_X0 + elx, P.ESP_Y0, P.ESP_Y0 + ely), "ust", renk="#c5e0b4"),
        Parca("XH plakası", _kutu(xox, xox + xlx, xoy, xoy + xly), "ust", renk="#c5e0b4"),
        Parca("limit ayağı +y", _kutu(P.LIMIT_POST_X - 16, P.LIMIT_POST_X + 16, -1.0, 12.0), "ust", renk="#f4b183"),
        Parca("limit çifti", _kutu(-P.LIMIT_POST_X - 16, -P.LIMIT_POST_X + 16, -12.0, 12.0), "ust", renk="#f4b183"),
        Parca("limit köprüsü", _kutu(P.LIMIT_KOPRU_X0, P.LIMIT_KOPRU_AYAK_X1, P.LIMIT_KOPRU_Y0, P.LIMIT_KOPRU_AYAK_Y1),
              "ust", renk="#f4b183"),
        Parca("kablo dikmesi", _kutu(*P.DIKME_PLAKA_X, *P.DIKME_PLAKA_Y), "ust", renk="#ffe699"),
        Parca("ön oluk a (kapaklı)", _kutu(P.ON_OLUK_A_X[0] - k, P.ON_OLUK_A_X[1] + k, *P.ON_OLUK_Y), "ust",
              renk="#ffe699"),
        Parca("ön oluk b", _kutu(P.ON_OLUK_B_X[0] - k, P.ON_OLUK_B_X[1] + k, *P.ON_OLUK_Y), "ust", renk="#ffe699"),
        Parca("USB tutucu", _donuk_kutu(*P.TUTUCU_USB, P.TUTUCU_PLAKA[0], P.TUTUCU_PLAKA[1], 0), "ust", renk="#ffe699"),
        Parca("servo yatağı şeridi: KAYAR (referans r_b 200)", serit, "ust", "kesik"),
        Parca("servo yatağı bloğu (kayma alanı)", blok, "ust", "kesik"),
    ]
    alt = [Parca(f"taban ayağı {i}", _donuk_kutu(x, y, P.TAB_AYAK[0], P.TAB_AYAK[1], 0), "alt", renk="#d9d9d9")
           for i, (x, y) in enumerate(P.TAB_AYAK_XY, 1)]
    alt += [Parca(f"alt tutucu {i}", _donuk_kutu(x, y, P.TUTUCU_PLAKA[0], P.TUTUCU_PLAKA[1], a), "alt", renk="#ffe699")
            for i, (x, y, a) in enumerate(P.KABLO_ALT_TUTUCU, 1)]
    return ust, alt


def _donustur(xy, yuz: str) -> tuple:
    """Taban çerçevesi -> MDF sol-alt köşesi; ALT görünüşte Y ayna (Y' = 140 - Y)."""
    x, y = xy[0] + OX, xy[1] + OY
    return (x, P.TABAN_G - y) if yuz == "alt" else (x, y)


def _delik_yuzu(d: VM.Delik) -> tuple:
    """Delik hangi görünüşte: ALT* / AYAK* alt yüzden; gromet iki yüzde; diğerleri üstten."""
    if d.id.startswith(("ALT", "AYAK")):
        return ("alt",)
    if d.id.startswith("G") and d.vida.startswith("Ø"):
        return ("ust", "alt")
    return ("ust",)


def _delik_capi(d: VM.Delik) -> float:
    return float(d.vida.split()[0].lstrip("Ø").replace(",", ".")) if d.vida.startswith("Ø") else PILOT_D


def delikler(yuz: str) -> list:
    return [d for d in VM.mdf_delikleri() if yuz in _delik_yuzu(d)]


def _merkez(pts) -> tuple:
    return sum(q[0] for q in pts) / len(pts), sum(q[1] for q in pts) / len(pts)


# ------------------------------------------------------------------------------ DXF
def dxf_yaz(yuz: str, parcalar_: list, yol: str) -> None:
    doc = ezdxf.new("R2010", setup=True)
    doc.units = ezdxf.units.MM
    for ad, renk in (("MDF", 7), ("PARCA", 5), ("KAYMA", 8), ("DELIK", 1), ("GROMET", 3), ("YAZI", 2)):
        doc.layers.add(ad, color=renk)
    msp = doc.modelspace()
    orta = ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER
    msp.add_lwpolyline(_kutu(0, P.TABAN_L, 0, P.TABAN_G), close=True, dxfattribs={"layer": "MDF"})
    for p in parcalar_:
        pts = [_donustur(q, yuz) for q in p.poligon]
        msp.add_lwpolyline(pts, close=True, dxfattribs={"layer": "KAYMA" if p.stil == "kesik" else "PARCA",
                                                         "linetype": "DASHED" if p.stil == "kesik" else "Continuous"})
        msp.add_text(p.ad, dxfattribs={"layer": "YAZI", "height": 3.5}).set_placement(_merkez(pts), align=orta)
    for n, d in enumerate(delikler(yuz), 1):
        x, y = _donustur((d.x, d.y), yuz)
        cap = _delik_capi(d)
        msp.add_circle((x, y), cap / 2.0, dxfattribs={"layer": "GROMET" if d.id.startswith("G") else "DELIK"})
        msp.add_text(f"{n}", dxfattribs={"layer": "YAZI", "height": 3.0}).set_placement(
            (x + cap / 2.0 + 1.0, y + cap / 2.0 + 1.0))
        msp.add_text(f"({x:.1f}; {y:.1f})", dxfattribs={"layer": "YAZI", "height": 2.0}).set_placement(
            (x + cap / 2.0 + 1.0, y - cap / 2.0 - 3.0))
    for x in range(0, int(P.TABAN_L) + 1, 50):          # kenar ölçü işaretleri
        msp.add_text(f"{x}", dxfattribs={"layer": "YAZI", "height": 3.0}).set_placement((x, -8.0))
    for y in range(0, int(P.TABAN_G) + 1, 20):
        msp.add_text(f"{y}", dxfattribs={"layer": "YAZI", "height": 3.0}).set_placement((-14.0, y))
    baslik = "ÜSTTEN görünüş" if yuz == "ust" else "ALTTAN görünüş (uzun kenarda ters çevrilmiş; Y' = 140 - Y)"
    msp.add_text(f"MDF {P.TABAN_L:g} x {P.TABAN_G:g} x {P.TABAN_T:g} - {baslik}",
                 dxfattribs={"layer": "YAZI", "height": 6.0}).set_placement((0, P.TABAN_G + 12.0))
    doc.saveas(yol)


# ------------------------------------------------------------------------------ PDF / PNG (A3 pafta)
GORSEL_DIZIN = os.path.join(HERE, "out", "gorsel", "solidworks", "onizleme")   # SolidWorks adımının çıktısı (salt okunur)
GORSELLER = (("izometrik.png", "İzometrik (montaj)"), ("ust.png", "Üstten (montaj)"),
             ("on.png", "Önden (montaj)"), ("yakin.png", "Yakın (menteşe / kablo)"))


def gorsel_hazirla(hedef: str) -> list:
    """SolidWorks önizlemelerini kenar boşluğundan kırpıp küçültür (hedef/_3b_*.jpg). Yoksa boş liste."""
    from PIL import Image, ImageChops
    sonuc = []
    for ad, aciklama in GORSELLER:
        kaynak = os.path.join(GORSEL_DIZIN, ad)
        if not os.path.exists(kaynak):
            continue
        img = Image.open(kaynak).convert("RGB")
        arka = Image.new("RGB", img.size, img.getpixel((5, 5)))
        fark = ImageChops.difference(img, arka).convert("L").point(lambda v: 255 if v > 18 else 0)
        kutu = fark.getbbox() or (0, 0, *img.size)
        pay = int(0.02 * img.size[0])
        kutu = (max(0, kutu[0] - pay), max(0, kutu[1] - pay), min(img.size[0], kutu[2] + pay),
                min(img.size[1], kutu[3] + pay))
        img = img.crop(kutu)
        img.thumbnail((1800, 1800))
        yol = os.path.join(hedef, "_3b_" + ad.replace(".png", ".jpg"))
        img.save(yol, quality=88)
        sonuc.append((yol, aciklama))
    return sonuc


def pdf_yaz(ust: list, alt: list, yol: str, png_dizin: str) -> None:
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages

    import mdf_pafta as PF
    gorseller = gorsel_hazirla(png_dizin)
    sayfalar = [("UST", PF.pafta("ust", ust, delikler("ust"), _donustur, "1 / 3" if gorseller else "1 / 2")),
                ("ALT", PF.pafta("alt", alt, delikler("alt"), _donustur, "2 / 3" if gorseller else "2 / 2"))]
    if gorseller:
        sayfalar.append(("3B", PF.gorsel_paftasi(gorseller)))
    with PdfPages(yol) as pdf:
        for ad, fig in sayfalar:
            fig.savefig(os.path.join(png_dizin, f"MDF_{ad}.png"), dpi=160)
            pdf.savefig(fig)
            plt.close(fig)


def main() -> int:
    os.makedirs(CIKTI, exist_ok=True)
    ust, alt = parcalar()
    dxf_yaz("ust", ust, os.path.join(CIKTI, "MDF_UST.dxf"))
    dxf_yaz("alt", alt, os.path.join(CIKTI, "MDF_ALT.dxf"))
    pdf_yaz(ust, alt, os.path.join(CIKTI, "MDF_CIZIM.pdf"), CIKTI)
    import mdf_marangoz
    mdf_marangoz.ciz(os.path.join(CIKTI, "MDF_MARANGOZ.pdf"), os.path.join(CIKTI, "MDF_MARANGOZ"))
    import mdf_olculu
    mdf_olculu.ciz(ust, alt, delikler, _donustur, os.path.join(CIKTI, "MDF_OLCULU.pdf"),
                   os.path.join(CIKTI, "MDF_OLCULU"))
    for ad in sorted(os.listdir(CIKTI)):
        print("yazildi:", os.path.relpath(os.path.join(CIKTI, ad), HERE))
    print(f"ust delik: {len(delikler('ust'))}, alt delik: {len(delikler('alt'))}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
