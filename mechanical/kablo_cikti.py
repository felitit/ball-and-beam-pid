"""Kablo ciktilari: kablo basina STEP, kablo_listesi.json, KABLO_LEJANT.md, kablo_lejant.png (git'e girmez)."""

import glob
import json
import os

import cadquery as cq

import kablo_yolu as K


def _kayit(k, solid):
    aciklama, rgb, p2m = K.KABLO_RENK[k.renk]
    return {"no": k.no, "ad": k.ad, "renk": k.renk, "renk_aciklama": aciklama, "rgb": list(rgb), "cap_mm": k.cap,
            "uclar": list(k.uclar), "uzunluk_mm": round(k.uzunluk, 1), "grup": k.grup,
            "demet": k.demet or None, "kirisa_bagli": k.kirisa_bagli, "baglanti_parcalari": list(k.baglanti),
            "min_bukum_yaricapi_mm": (round(min(k.yaricaplar), 2) if k.yaricaplar else None), "hacim_mm3": round(solid.Volume(), 1),
            "p2m_oneri": p2m, "p2m_not": None if p2m else "kutuphanede yok: duz RGB (MaterialPropertyValues2)",
            "step": f"{k.no}_{k.ad}.step"}


def _md(kayitlar, demet_d):
    s = ["# Kablo lejanti (statik dinlenme pozu: theta = 0, phi = 0, r_b = 200)", "",
         "Otomatik uretilir: `python kablo_yolu.py`. Renkler `docs/mekanik/kablolama.md` paragraf 4. Cap = "
         "params (`KABLO_D_INCE` 1.2, `SERVO_KABLO_D` 2.4: kaynakta yok, olculecek), uclar / pin siralari "
         "`kablo_yolu.PIN` (hepsi DOGRULANMADI: kartlari eline alinca kumpas / multimetre ile kontrol et). "
         "ToF karti CJMCU-530 4 pinli (VIN, GND, SCL, SDA), XSHUT kablosu yok. Adaptor ve PC (USB) ucu modelde yok: kesik uc + etiket. "
         "22 ohm, 100 kohm / 1 Mohm, 100 nF, ADDR bagi, seri direnc modelde YOK. Kirisa bagli uclar kiris "
         "egilince takip etmez (statik poz).", "",
         f"Mentese demeti (6 kablo) kesit capi: {demet_d:.1f} mm (kablo_tutucu halka ic cap {K.P.KABLO_ICI_D:g} mm).", "",
         "| # | ad | renk | Ø mm | uclar | uzunluk mm | grup | not |", "|---|---|---|---|---|---|---|---|"]
    for r in kayitlar:
        not_ = ("mentese demeti" if r["demet"] else "") + (", kirisa bagli" if r["kirisa_bagli"] else "")
        s.append(f"| {r['no']} | {r['ad']} | {r['renk_aciklama']} | {r['cap_mm']:g} | {r['uclar'][0]} -> "
                 f"{r['uclar'][1]} | {r['uzunluk_mm']:.0f} | {r['grup']} | {not_.strip(', ')} |")
    s.append("")
    s.append(f"Toplam {len(kayitlar)} kablo, {sum(r['uzunluk_mm'] for r in kayitlar) / 1000.0:.2f} m.")
    return "\n".join(s) + "\n"


def _png_matplotlib(kayitlar, yol):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(13, 0.42 * len(kayitlar) + 1.2))
    ax.axis("off")
    ax.set_title("Kablo lejanti (renk: kablolama.md paragraf 4)", loc="left")
    hucre = [[r["no"], r["ad"], "", f"{r['cap_mm']:g}", f"{r['uclar'][0]} -> {r['uclar'][1]}",
              f"{r['uzunluk_mm']:.0f}"] for r in kayitlar]
    tablo = ax.table(cellText=hucre, colLabels=["#", "ad", "renk", "Ø mm", "uclar", "uzunluk mm"], loc="center",
                     cellLoc="left", colWidths=[0.05, 0.16, 0.07, 0.06, 0.54, 0.1])
    tablo.auto_set_font_size(False)
    tablo.set_fontsize(9)
    tablo.scale(1, 1.35)
    for i, r in enumerate(kayitlar, start=1):
        tablo[(i, 2)].set_facecolor(r["rgb"])
    fig.savefig(yol, dpi=130, bbox_inches="tight")
    plt.close(fig)


def _png_pillow(kayitlar, yol):
    from PIL import Image, ImageDraw
    sat = 26
    img = Image.new("RGB", (1500, sat * (len(kayitlar) + 2)), "white")
    d = ImageDraw.Draw(img)
    d.text((8, 6), "Kablo lejanti (renk: kablolama.md paragraf 4)", fill="black")
    for i, r in enumerate(kayitlar, start=1):
        y = i * sat + 10
        d.rectangle([8, y, 48, y + 16], fill=tuple(int(c * 255) for c in r["rgb"]), outline="black")
        d.text((60, y), f"{r['no']}  {r['ad']}  Ø{r['cap_mm']:g}  {r['uclar'][0]} -> {r['uclar'][1]}  "
                        f"{r['uzunluk_mm']:.0f} mm", fill="black")
    img.save(yol)


def yaz(kablolar, klasor, demet_d):
    """STEP + JSON + MD + PNG yazar; doner: {'png': yontem ya da 'yok'}."""
    os.makedirs(klasor, exist_ok=True)
    for eski in glob.glob(os.path.join(klasor, "K[0-9][0-9]_*.step")):
        os.remove(eski)                                  # ayni klasorde onceki uretimin artiklari
    kayitlar = []
    for k in kablolar:
        s = K.kablo_uret(k)
        cq.exporters.export(cq.Workplane("XY").add(s), os.path.join(klasor, f"{k.no}_{k.ad}.step"))
        kayitlar.append(_kayit(k, s))
    with open(os.path.join(klasor, "kablo_listesi.json"), "w", encoding="utf-8") as f:
        json.dump({"poz": "statik dinlenme (theta = 0, phi = 0, r_b = 200)", "mentese_demeti_cap_mm": round(demet_d, 2),
                   "pin_durumu": K.DOGRULANMADI, "kablolar": kayitlar}, f, ensure_ascii=False, indent=1)
    with open(os.path.join(klasor, "KABLO_LEJANT.md"), "w", encoding="utf-8") as f:
        f.write(_md(kayitlar, demet_d))
    png = os.path.join(klasor, "kablo_lejant.png")
    for ad, fn in (("matplotlib", _png_matplotlib), ("pillow", _png_pillow)):
        try:
            fn(kayitlar, png)
            return {"png": ad}
        except ImportError:
            continue
    print("UYARI: matplotlib ve Pillow yok; yalniz KABLO_LEJANT.md yazildi (png yok)")
    return {"png": "yok"}
