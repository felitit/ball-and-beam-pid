"""MDF taban delik planı: A3 teknik resim paftası (gerçek ölçek 1:2), üst ve alt görünüş.

mdf_cizim.py'nin geometrisini (parçalar, delikler) kullanır; burada yalnız sayfa düzeni var: ordinat ölçülendirme,
etiketli parça izleri, delik balonları, lejant, notlar, antet, delik tablosu ve (varsa) 3B görsel. Çizim sayfa mm'sindedir.
"""

import os
from datetime import date

import matplotlib

matplotlib.use("Agg")
import matplotlib.image as mpimg   # noqa: E402
import matplotlib.pyplot as plt   # noqa: E402
from matplotlib.patches import Circle, FancyArrowPatch, Polygon, Rectangle   # noqa: E402

import params as P   # noqa: E402
import takip_veri_montaj as VM   # noqa: E402

A3 = (420.0, 297.0)
OLCEK = 0.5                       # 1:2
KX, KY = 38.0, 168.0             # MDF sol-alt köşesinin sayfadaki yeri (mm)
YAZI = "#1a1a1a"
INCE, ORTA, KALIN = 0.25, 0.5, 0.9
DELIK_RENK = {"ust": "#c0392b", "alt": "#7d3c98", "gromet": "#1f618d"}
GRUP_RENK = (("kule", "#aec7e8"), ("ESP", "#b9e3b0"), ("XH", "#b9e3b0"), ("limit", "#f7c59f"), ("oluk", "#fde59a"),
             ("dikme", "#fde59a"), ("tutucu", "#fde59a"), ("ayağı", "#d5d8dc"))


def _s(x: float, y: float) -> tuple:
    """MDF koordinatı (mm, sol-alt köşe) -> sayfa mm."""
    return KX + x * OLCEK, KY + y * OLCEK


def _renk(ad: str) -> str:
    return next((r for k, r in GRUP_RENK if k in ad), "#dddddd")


def _delik_turu(d, yuz: str) -> str:
    if d.vida.startswith("Ø"):
        return "gromet"
    return "alt" if yuz == "alt" else "ust"


# ------------------------------------------------------------------------------ çerçeve, antet, lejant
def _cerceve(ax, baslik: str, gorunus: str, sayfa: str, olcek: str = "1:2 (A3)  |  birim mm") -> None:
    w, h = A3
    ax.add_patch(Rectangle((8, 8), w - 16, h - 16, fill=False, lw=KALIN, ec=YAZI))
    ax.text(14, h - 18, baslik, fontsize=13, weight="bold", color=YAZI, va="center")
    ax.text(14, h - 25, gorunus, fontsize=8, color="#444444", va="center")
    x0, y0, tw = w - 8 - 130, 8, 130          # antet (sağ alt)
    satirlar = [("Proje", "Ball-and-beam (kontrol projesi)"), ("Pafta", "MDF taban delik planı"),
                ("Görünüş", gorunus.split(":")[0]),
                ("Malzeme", f"MDF {P.TABAN_T:g} mm ham, {P.TABAN_L:g} x {P.TABAN_G:g}"),
                ("Ölçek", olcek), ("Kaynak", "params.py + takip_veri_montaj.py"),
                ("Tarih / sayfa", f"{date.today():%d.%m.%Y}  |  {sayfa}")]
    rh = 6.0
    for i, (k, v) in enumerate(reversed(satirlar)):
        y = y0 + i * rh
        ax.add_patch(Rectangle((x0, y), tw, rh, fill=False, lw=INCE, ec=YAZI))
        ax.plot([x0 + 28, x0 + 28], [y, y + rh], lw=INCE, color=YAZI)
        ax.text(x0 + 2, y + rh / 2, k, fontsize=6, color="#555555", va="center")
        ax.text(x0 + 30, y + rh / 2, v, fontsize=6.6, color=YAZI, va="center", weight="bold" if k == "Pafta" else None)


def _lejant(ax, x0: float, y0: float, alt: bool) -> None:
    ax.text(x0, y0, "LEJANT", fontsize=7, weight="bold", color=YAZI)
    y = y0 - 6
    turler = [("alt" if alt else "ust", ("Ahşap vidası pilotu, ALT yüzden (MDF'yi delme)" if alt else
                                         f"Ahşap vidası pilotu {VM.AHSAP_PILOT} mm, en çok {VM.PILOT_DERINLIK} mm derin")),
              ("gromet", "Gromet deliği: MDF'yi delip geçer (Ø12 / Ø8)")]
    for tur, metin in turler:
        _delik_sembol(ax, x0 + 3, y + 1, 2.4 if tur == "gromet" else 1.2, DELIK_RENK[tur])
        ax.text(x0 + 8, y + 1, metin, fontsize=6, va="center", color=YAZI)
        y -= 6
    kutular = ((("Taban ayakları (MDF altında)", "#d5d8dc"), ("Alt yol kablo tutucuları", "#fde59a")) if alt else
               (("Menteşe kuleleri", "#aec7e8"), ("ESP32 / XH plakaları", "#b9e3b0"), ("Limit ayakları", "#f7c59f"),
                ("Kablo yolu parçaları", "#fde59a")))
    for ad, renk in kutular:
        ax.add_patch(Rectangle((x0 + 0.5, y - 1.2), 5, 4, fc=renk, ec="#555555", lw=INCE))
        ax.text(x0 + 8, y + 1, ad, fontsize=6, va="center", color=YAZI)
        y -= 6
    if not alt:
        ax.add_patch(Rectangle((x0 + 0.5, y - 1.2), 5, 4, fc="none", ec="#555555", lw=INCE, hatch="////", ls="--"))
        ax.text(x0 + 8, y + 1, "Servo yatağı kayma alanı (yuva r_b 86..250; kullanılan 86..200, referans 200); vida x = 174'te sabit", fontsize=6,
                va="center", color=YAZI)


def _notlar(ax, x0: float, y0: float, alt: bool) -> None:
    notlar = [
        "Ölçüler MDF'nin SOL-ALT köşesinden (0; 0). X uzun kenar, Y kısa kenar.",
        "Önce bütün delik yerlerini kalemle işaretle; parçayı koyup deliğinden kontrol et.",
        f"Pilot: {VM.AHSAP_PILOT} mm matkap, ucuna {VM.PILOT_DERINLIK} mm'de bant sar; vida 4x14.",
        "Gromet deliğinde çıkış yüzüne artık tahta daya (MDF patlamasın), kenarı zımparala.",
    ]
    if alt:
        notlar.insert(1, "BU YÜZ: tabanı uzun kenar ekseninde ters çevirince görülen yüz (Y' = 140 - Y).")
        notlar.append("Alt vida ile üst vida arası en az 15 mm (kontrol.py doğrular).")
    else:
        notlar.append("ESP köşe delikleri (+y kenarı) MDF kenarına 4,5 mm: pilot şart, yavaş vidala.")
    ax.text(x0, y0, "NOTLAR", fontsize=7, weight="bold", color=YAZI)
    for i, n in enumerate(notlar, 1):
        ax.text(x0, y0 - 5.0 * i, f"{i}. {n}", fontsize=5.6, color=YAZI, va="center")


# ------------------------------------------------------------------------------ çizim gövdesi
def _delik_sembol(ax, x: float, y: float, r: float, renk: str) -> None:
    ax.add_patch(Circle((x, y), r, fc="white", ec=renk, lw=ORTA, zorder=6))
    e = r + 1.2
    ax.plot([x - e, x + e], [y, y], lw=INCE, color=renk, zorder=7)
    ax.plot([x, x], [y - e, y + e], lw=INCE, color=renk, zorder=7)


def _mdf(ax, yuz: str) -> None:
    x0, y0 = _s(0, 0)
    x1, y1 = _s(P.TABAN_L, P.TABAN_G)
    ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc="#f5ead6", ec=YAZI, lw=KALIN, zorder=1))
    ax.text(x0 + 1.5, (y0 + y1) / 2, "ToF ucu (-x)", fontsize=5.2, color="#888888", rotation=90, va="center")
    ax.text(x1 - 1.5, (y0 + y1) / 2, "servo / köprü (+x)", fontsize=5.2, color="#888888", rotation=90,
            va="center", ha="right")
    kenar_ust, kenar_alt = "ARKA kenar (+y, ESP tarafı)", "ÖN kenar (-y, ön oluk tarafı)"
    if yuz == "alt":
        kenar_ust, kenar_alt = kenar_alt, kenar_ust
    ax.text(x1 - 2, y1 - 2.5, kenar_ust, fontsize=5, color="#888888", ha="right", style="italic")
    ax.text(x1 - 2, y0 + 1.2, kenar_alt, fontsize=5, color="#888888", ha="right", style="italic")


def _parcalar(ax, parcalar_: list, donustur, yuz: str) -> None:
    etiketler = []
    for p in parcalar_:
        pts = [_s(*donustur(q, yuz)) for q in p.poligon]
        if p.stil == "kesik":
            ax.add_patch(Polygon(pts, closed=True, fc="none", ec="#7f7f7f", lw=ORTA, ls="--", hatch="////",
                                 zorder=2, alpha=0.55))
        else:
            ax.add_patch(Polygon(pts, closed=True, fc=_renk(p.ad), ec="#4d4d4d", lw=ORTA, zorder=3))
        cx = sum(q[0] for q in pts) / len(pts)
        ust = max(q[1] for q in pts)
        etiketler.append((cx, ust, p.ad))
    _etiket_yerlestir(ax, etiketler)


def _etiket_yerlestir(ax, etiketler: list) -> None:
    """Parça adlarını MDF'nin üstüne sıralara, çakışmadan dizer; ince çizgiyle parçaya bağlar."""
    tavan = _s(0, P.TABAN_G)[1]
    son_x: dict = {}
    for cx, ust, ad in sorted(etiketler):
        genis = 1.25 * len(ad)
        sira = next(s for s in range(6) if cx - genis / 2 > son_x.get(s, -1e9) + 3)
        x = cx
        son_x[sira] = x + genis / 2
        y = tavan + 6 + 6 * sira
        ax.annotate(ad, xy=(cx, min(ust, tavan)), xytext=(x, y), fontsize=5.6, color=YAZI, ha="center",
                    va="bottom", zorder=8, arrowprops=dict(arrowstyle="-", lw=INCE, color="#666666",
                                                           shrinkA=0, shrinkB=0))


def _delikler(ax, delikler_: list, donustur, yuz: str) -> list:
    satir = []
    for n, d in enumerate(delikler_, 1):
        x, y = donustur((d.x, d.y), yuz)
        cap = float(d.vida.split()[0].lstrip("Ø").replace(",", ".")) if d.vida.startswith("Ø") else 3.0
        sx, sy = _s(x, y)
        tur = _delik_turu(d, yuz)
        _delik_sembol(ax, sx, sy, max(cap * OLCEK / 2, 0.9), DELIK_RENK[tur])
        bx, by = sx + 2.4, sy + 2.4
        ax.add_patch(Circle((bx, by), 1.5, fc="white", ec=DELIK_RENK[tur], lw=INCE, zorder=9))
        ax.text(bx, by, str(n), fontsize=4, ha="center", va="center", color=DELIK_RENK[tur], zorder=10,
                weight="bold")
        satir.append((n, d, x, y, cap, tur))
    return satir


def _ordinat_x(ax, xs: list) -> None:
    """Alt kenarda ordinat ölçüler: her farklı X için çentik + dik yazı (çakışanlar yana kayar)."""
    y0 = _s(0, 0)[1]
    yer: list = []
    for x in sorted(set(round(v, 1) for v in xs) | {0.0, P.TABAN_L}):
        sx = _s(x, 0)[0]
        tx = max(sx, yer[-1] + 2.4) if yer else sx
        yer.append(tx)
        ax.plot([sx, sx, tx, tx], [y0, y0 - 2.0, y0 - 4.0, y0 - 5.0], lw=INCE, color="#444444")
        ax.text(tx, y0 - 5.6, f"{x:g}", fontsize=4.8, rotation=90, ha="center", va="top", color=YAZI)
    ax.text(_s(0, 0)[0] - 3, y0 - 6, "X", fontsize=6, weight="bold", ha="right", va="top")


def _ordinat_y(ax, ys: list) -> None:
    x0 = _s(0, 0)[0]
    yer: list = []
    for y in sorted(set(round(v, 1) for v in ys) | {0.0, P.TABAN_G}):
        sy = _s(0, y)[1]
        ty = max(sy, yer[-1] + 2.3) if yer else sy
        yer.append(ty)
        ax.plot([x0, x0 - 2.0, x0 - 4.0, x0 - 5.0], [sy, sy, ty, ty], lw=INCE, color="#444444")
        ax.text(x0 - 5.6, ty, f"{y:g}", fontsize=4.8, ha="right", va="center", color=YAZI)
    ax.text(x0 - 6, max(yer) + 4, "Y", fontsize=6, weight="bold", ha="right")


def _toplam_olcu(ax) -> None:
    x0, y0 = _s(0, 0)
    x1, y1 = _s(P.TABAN_L, P.TABAN_G)
    yb = y0 - 24
    ax.add_patch(FancyArrowPatch((x0, yb), (x1, yb), arrowstyle="<|-|>", mutation_scale=6, lw=INCE, color=YAZI))
    for x in (x0, x1):
        ax.plot([x, x], [y0 - 21, yb - 1.5], lw=INCE, color="#777777")
    ax.text((x0 + x1) / 2, yb + 0.8, f"{P.TABAN_L:g}", fontsize=7, ha="center", va="bottom", weight="bold")
    xb = x1 + 8
    ax.add_patch(FancyArrowPatch((xb, y0), (xb, y1), arrowstyle="<|-|>", mutation_scale=6, lw=INCE, color=YAZI))
    for y in (y0, y1):
        ax.plot([x1 + 1, xb + 1.5], [y, y], lw=INCE, color="#777777")
    ax.text(xb + 1.2, (y0 + y1) / 2, f"{P.TABAN_G:g}", fontsize=7, rotation=90, va="center", weight="bold")


# ------------------------------------------------------------------------------ delik tablosu
def _tablo(ax, satirlar: list, x0: float, y_ust: float, y_alt: float) -> None:
    kol = [("No", 7), ("Kod", 23), ("Parça", 50), ("X", 12), ("Y", 12), ("Delik", 11)]
    genis = sum(w for _, w in kol)
    rh = 3.6
    en_cok = int((y_ust - y_alt) / rh) - 1
    blok_say = -(-len(satirlar) // en_cok)
    sigan = -(-len(satirlar) // blok_say)          # bloklar eşit dolsun
    bloklar = [satirlar[i:i + sigan] for i in range(0, len(satirlar), sigan)]
    ax.text(x0, y_ust + 2, "DELİK TABLOSU (balon numaraları)", fontsize=7, weight="bold", color=YAZI)
    for b, blok in enumerate(bloklar):
        bx = x0 + b * (genis + 4)
        ax.add_patch(Rectangle((bx, y_ust - rh), genis, rh, fc="#1f3864", ec="#1f3864", lw=INCE))
        cx = bx
        for ad, w in kol:
            ax.text(cx + 1.2, y_ust - rh / 2, ad, fontsize=5.6, color="white", va="center", weight="bold")
            cx += w
        for i, (n, d, x, y, cap, tur) in enumerate(blok, 1):
            yy = y_ust - rh * (i + 1)
            if i % 2 == 0:
                ax.add_patch(Rectangle((bx, yy), genis, rh, fc="#eef2f7", ec="none"))
            degerler = (str(n), d.id, d.parca[:31], f"{x:.1f}", f"{y:.1f}", f"Ø{cap:g}")
            cx = bx
            for (ad, w), v in zip(kol, degerler):
                ax.text(cx + 1.2, yy + rh / 2, v, fontsize=5.2, va="center",
                        color=DELIK_RENK[tur] if ad == "No" else YAZI, weight="bold" if ad == "No" else None)
                cx += w
        ax.add_patch(Rectangle((bx, y_ust - rh * (len(blok) + 1)), genis, rh * (len(blok) + 1), fill=False,
                               lw=INCE, ec=YAZI))


def _gorsel(ax, yol: str | None, kutu: tuple, aciklama: str) -> None:
    """3B montaj görseli (varsa) kutuya sığdırılır; yoksa hiçbir şey çizilmez."""
    if not yol or not os.path.exists(yol):
        return
    x0, y0, w, h = kutu
    img = mpimg.imread(yol)
    ih, iw = img.shape[:2]
    olcek = min(w / iw, h / ih)
    gw, gh = iw * olcek, ih * olcek
    gx, gy = x0 + (w - gw) / 2, y0 + (h - gh) / 2
    ax.imshow(img, extent=(gx, gx + gw, gy, gy + gh), zorder=1)
    ax.add_patch(Rectangle((x0, y0), w, h, fill=False, lw=INCE, ec="#888888"))
    ax.text(x0, y0 + h + 1.5, aciklama, fontsize=6, weight="bold", color=YAZI)


# ------------------------------------------------------------------------------ sayfa
def pafta(yuz: str, parcalar_: list, delikler_: list, donustur, sayfa: str, gorsel: str | None = None):
    fig = plt.figure(figsize=(A3[0] / 25.4, A3[1] / 25.4))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, A3[0])
    ax.set_ylim(0, A3[1])
    ax.set_aspect("equal")
    ax.axis("off")
    if yuz == "ust":
        baslik, gorunus = ("MDF TABAN DELİK PLANI - ÜSTTEN GÖRÜNÜŞ",
                           "ÜST: vidalı parçaların yeri, servo yatağı kayma alanı, gromet delikleri")
    else:
        baslik, gorunus = ("MDF TABAN DELİK PLANI - ALTTAN GÖRÜNÜŞ",
                           "ALT: taban ayakları ve alt yol kablo tutucuları (tabanı uzun kenarda ters çevir)")
    _cerceve(ax, baslik, gorunus, sayfa)
    _mdf(ax, yuz)
    _parcalar(ax, parcalar_, donustur, yuz)
    satirlar = _delikler(ax, delikler_, donustur, yuz)
    _ordinat_x(ax, [s[2] for s in satirlar])
    _ordinat_y(ax, [s[3] for s in satirlar])
    _toplam_olcu(ax)
    _tablo(ax, satirlar, 14, 128, 14)
    _lejant(ax, 290, 128, yuz == "alt")
    _notlar(ax, 290, 82, yuz == "alt")
    return fig


def gorsel_paftasi(gorseller: list):
    """3B montaj görselleri sayfası: [(yol, açıklama)] en çok 4 görsel, 2 x 2."""
    fig = plt.figure(figsize=(A3[0] / 25.4, A3[1] / 25.4))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, A3[0])
    ax.set_ylim(0, A3[1])
    ax.set_aspect("equal")
    ax.axis("off")
    _cerceve(ax, "MDF TABAN - 3B MONTAJ GÖRÜNÜŞLERİ (referans)",
             "3B: SolidWorks montaj görselleri (SolidWorks adımının çıktısı; yerleşimi gözle eşleştirmek için)", "3 / 3",
             "ölçeksiz (referans görsel)")
    kutular = [(16, 152, 190, 110), (214, 152, 190, 110), (16, 58, 190, 86), (214, 58, 190, 86)]
    for (yol, aciklama), kutu in zip(gorseller[:4], kutular):
        _gorsel(ax, yol, kutu, aciklama)
    return fig
