"""MDF taban MARANGOZ FÖYÜ: marangozun doğrudan uygulayacağı delik planı (A4 yatay, 2 sayfa).

Kural: tek referans köşe "A" = ToF ucu (sol) + ÖN kenar köşesi. Her delik iki sayıyla verilir:
  "A'dan UZUN kenar boyunca"  (ToF ucundan, 0..700)
  "A'dan KISA kenar boyunca"  (ön kenardan, 0..140)
Alt yüz delikleri de AYNI A köşesinden ve AYNI kenarlardan ölçülür (ters çevirme hesabı yok). Her delikte matkap
çapı ve derinlik açık yazılır. Geometri mdf_cizim.py / takip_veri_montaj.mdf_delikleri() ile aynıdır.
"""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt   # noqa: E402
from matplotlib.patches import Circle, FancyArrowPatch, Polygon, Rectangle   # noqa: E402

import params as P   # noqa: E402
import takip_veri_montaj as VM   # noqa: E402

A4 = (297.0, 210.0)
L, G, T = P.TABAN_L, P.TABAN_G, P.TABAN_T
BX0, BX1 = 26.0, 271.0
OLCEK = (BX1 - BX0) / L
KOYU = "#111111"
TUR_RENK = {"kor": "#c0392b", "boydan12": "#1f4e9a", "boydan8": "#1f8a9a"}
NE_ICIN = (("KULE", "menteşe kulesi vidası"), ("YATAK", "servo yatağı vidası"), ("ESP", "ESP plakası vidası"),
           ("XH", "XH plakası vidası"), ("LIMITCIFT", "limit çifti vidası"), ("LIMIT", "limit ayağı vidası"),
           ("KOPRU", "limit köprüsü vidası"), ("DIKME", "kablo dikmesi vidası"), ("OLUK", "ön oluk vidası"),
           ("USB", "USB kablo tutucu vidası"), ("AYAK", "taban ayağı vidası"), ("ALT", "alt kablo tutucu vidası"),
           ("G", "kablo geçiş deliği"))


def _ne_icin(kod: str) -> str:
    return next(m for k, m in NE_ICIN if kod.startswith(k))


def _tur(d) -> tuple:
    """(tür anahtarı, matkap metni, derinlik metni)."""
    if d.vida.startswith("Ø"):
        cap = float(d.vida.split()[0].lstrip("Ø"))
        return ("boydan12" if cap >= 10 else "boydan8"), f"Ø{cap:g} mm", "BOYDAN BOYA"
    return "kor", "Ø3 mm", f"{VM.PILOT_DERINLIK} mm KÖR"


def _a_koord(d) -> tuple:
    """A köşesinden (uzun kenar, kısa kenar) mm; taban merkez çerçevesinden, alt yüz için de aynı."""
    return round(d.x + L / 2.0, 1), round(d.y + G / 2.0, 1)


def _sayi(v: float) -> str:
    return f"{v:.1f}".rstrip("0").rstrip(".").replace(".", ",")


def liste(yuz: str) -> list:
    """[(no, delik, uzun, kisa, tür, matkap, derinlik)] soldan sağa (A'dan uzaklık) sıralı."""
    alt = ("ALT", "AYAK")
    secili = [d for d in VM.mdf_delikleri() if d.id.startswith(alt) == (yuz == "alt")]
    secili.sort(key=lambda d: _a_koord(d))
    on = "Ü" if yuz == "ust" else "A"
    return [(f"{on}{i}", d, *_a_koord(d), *_tur(d)) for i, d in enumerate(secili, 1)]


# ------------------------------------------------------------------------------ çizim
def _tahta(ax, by0: float, yuz: str, satirlar: list) -> None:
    x0, x1, y0, y1 = BX0, BX1, by0, by0 + G * OLCEK
    ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc="#f3e6cc", ec=KOYU, lw=1.2))
    # ALT yüz: tahta uzun kenar ekseninde çevrilince ön kenar ÜSTE gelir; A köşesi sol-üstte görünür.
    ust = yuz == "ust"
    a_y = y0 if ust else y1
    yon = 1 if ust else -1
    ax.add_patch(Polygon([(x0, a_y), (x0 + 9, a_y), (x0, a_y + yon * 9)], closed=True, fc="#e74c3c", ec="none",
                         zorder=5))
    ax.text(x0 - 2.5, a_y, "A", fontsize=16, weight="bold", color="#e74c3c", ha="right",
            va="top" if ust else "bottom")
    arka_y = y1 if ust else y0
    ax.text((x0 + x1) / 2, a_y - yon * 2, "ÖN KENAR (A kenarı)", fontsize=7, weight="bold", ha="center",
            va="top" if ust else "bottom", color="#444444")
    ax.text((x0 + x1) / 2, arka_y + yon * 2, "arka kenar", fontsize=7, ha="center", va="bottom" if ust else "top",
            color="#777777")
    ax.text(x0 + 1.5, (y0 + y1) / 2, "SOL UÇ\n(A ucu)", fontsize=6, color="#444444", va="center", weight="bold")
    ax.text(x1 - 1.5, (y0 + y1) / 2, "sağ uç", fontsize=6, color="#777777", va="center", ha="right")
    oy = a_y - yon * 9
    ax.add_patch(FancyArrowPatch((x0, oy), (x0 + 60, oy), arrowstyle="-|>", mutation_scale=9, lw=1.0, color="#e74c3c"))
    ax.text(x0 + 62, oy, "1. sayı: A'dan UZUN kenar boyunca", fontsize=7, va="center", color="#e74c3c", weight="bold")
    ax.add_patch(FancyArrowPatch((x0 - 6, a_y), (x0 - 6, a_y + yon * 32), arrowstyle="-|>", mutation_scale=9,
                                 lw=1.0, color="#e74c3c"))
    ax.text(x0 - 9.5, a_y + yon * 16, "2. sayı: A'dan KISA kenar", fontsize=6, ha="center", va="center",
            color="#e74c3c", weight="bold", rotation=90)
    son_etiket: list = []
    for no, d, u, k, tur, _m, _dr in satirlar:
        sx = x0 + u * OLCEK
        sy = (y0 + k * OLCEK) if ust else (y1 - k * OLCEK)
        cap = 12 if tur == "boydan12" else 8 if tur == "boydan8" else 3
        r = max(cap * OLCEK / 2, 0.9)
        ax.add_patch(Circle((sx, sy), r, fc="white" if tur == "kor" else TUR_RENK[tur], ec=TUR_RENK[tur], lw=1.0,
                            zorder=6))
        cakisan = any(abs(sx - ex) < 6.0 and abs(sy - ey) < 5.5 and eu for ex, ey, eu in son_etiket)
        ust_mu = not cakisan
        ax.text(sx, sy + (r + 0.6 if ust_mu else -(r + 0.6)), no, fontsize=5.8, ha="center",
                va="bottom" if ust_mu else "top", color=TUR_RENK[tur], weight="bold", zorder=7)
        son_etiket.append((sx, sy, ust_mu))


def _ozet(ax, x: float, y: float, satirlar: list) -> None:
    sayi = {t: sum(1 for s in satirlar if s[4] == t) for t in TUR_RENK}
    ax.text(x, y, "MATKAP ÖZETİ (bu yüz)", fontsize=8, weight="bold", color=KOYU)
    satir = [("kor", f"Ø3 mm matkap, {VM.PILOT_DERINLIK} mm KÖR (ucuna {VM.PILOT_DERINLIK} mm'de bant sar): "
                     f"{sayi['kor']} delik  -  vida pilotu, MDF'yi DELME")]
    if sayi["boydan12"]:
        satir.append(("boydan12", f"Ø12 mm matkap, BOYDAN BOYA: {sayi['boydan12']} delik  -  kablo geçişi "
                                  "(çıkış yüzüne artık tahta daya)"))
    if sayi["boydan8"]:
        satir.append(("boydan8", f"Ø8 mm matkap, BOYDAN BOYA: {sayi['boydan8']} delik  -  kablo geçişi, kenarı zımparala"))
    for i, (tur, metin) in enumerate(satir, 1):
        renk = TUR_RENK[tur]
        ax.add_patch(Circle((x + 2, y - 5.2 * i + 1.2), 1.4, fc="white" if tur == "kor" else renk, ec=renk, lw=1.0))
        ax.text(x + 5, y - 5.2 * i, metin, fontsize=7, va="bottom", color=KOYU)


def _tablo(ax, satirlar: list, x0: float, y_ust: float, sutun_say: int) -> None:
    sabit = [("No", 9), ("A'dan uzun", 17), ("A'dan kısa", 17), ("Matkap", 13), ("Derinlik", 21)]
    genis = (BX1 + 10 - x0 - 4 * (sutun_say - 1)) / sutun_say
    kol = sabit + [("Ne için", genis - sum(w for _, w in sabit))]
    rh = 4.3
    adet = -(-len(satirlar) // sutun_say)
    for b in range(sutun_say):
        blok = satirlar[b * adet:(b + 1) * adet]
        bx = x0 + b * (genis + 4)
        ax.add_patch(Rectangle((bx, y_ust - rh), genis, rh, fc="#1f3864", ec="#1f3864"))
        cx = bx
        for ad, w in kol:
            ax.text(cx + 1, y_ust - rh / 2, ad, fontsize=6.5, color="white", va="center", weight="bold")
            cx += w
        for i, (no, d, u, k, tur, matkap, derinlik) in enumerate(blok, 1):
            yy = y_ust - rh * (i + 1)
            if i % 2 == 0:
                ax.add_patch(Rectangle((bx, yy), genis, rh, fc="#eef2f7", ec="none"))
            cx = bx
            for (ad, w), v in zip(kol, (no, _sayi(u), _sayi(k), matkap, derinlik, _ne_icin(d.id))):
                kalin = ad in ("No", "A'dan uzun", "A'dan kısa")
                ax.text(cx + 1, yy + rh / 2, v, fontsize=7 if kalin else 6.3, va="center",
                        color=TUR_RENK[tur] if ad in ("No", "Derinlik") else KOYU, weight="bold" if kalin else None)
                cx += w
        ax.add_patch(Rectangle((bx, y_ust - rh * (len(blok) + 1)), genis, rh * (len(blok) + 1), fill=False, lw=0.4,
                               ec=KOYU))


def _sayfa(yuz: str, satirlar: list, sayfa_no: str):
    fig = plt.figure(figsize=(A4[0] / 25.4, A4[1] / 25.4))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, A4[0])
    ax.set_ylim(0, A4[1])
    ax.set_aspect("equal")
    ax.axis("off")
    ax.add_patch(Rectangle((5, 5), A4[0] - 10, A4[1] - 10, fill=False, lw=0.8, ec=KOYU))
    if yuz == "ust":
        baslik = "MARANGOZ FÖYÜ 1/2 - ÜST YÜZ"
        alt = [f"Kesim: MDF {L:g} x {G:g} x {T:g} mm, kenarlar dik. Kestikten sonra bir köşeye kalemle büyük 'A', "
               "yüzüne 'ÜST' yaz.", "A = sol uç ile ön kenarın köşesi. Bütün ölçüler A köşesinden, delik MERKEZİNE (mm)."]
    else:
        baslik = "MARANGOZ FÖYÜ 2/2 - ALT YÜZ"
        alt = ["Tahtayı uzun kenarı üzerinde ters çevir. Ölçüler YİNE AYNI A köşesinden ve AYNI kenarlardan:",
               "A ucundan uzun kenar boyunca, ön kenardan kısa kenar boyunca. Bu yüzdeki delikler MDF'yi DELMEZ (kör)."]
    ax.text(12, 197, baslik, fontsize=14, weight="bold", color=KOYU)
    for i, s in enumerate(alt):
        ax.text(12, 190 - 4.5 * i, s, fontsize=7.4, color="#333333")
    if yuz == "ust":
        _tahta(ax, 135.0, yuz, satirlar)
        _ozet(ax, 12, 117, satirlar)
        _tablo(ax, satirlar, 12, 97, 2)
    else:
        _tahta(ax, 105.0, yuz, satirlar)
        _ozet(ax, 12, 88, satirlar)
        _tablo(ax, satirlar, 12, 74, 2)
    ax.text(A4[0] - 9, 8, f"Ball-and-beam  |  ölçüler mm  |  delik merkezine  |  sayfa {sayfa_no}", fontsize=6,
            ha="right", color="#666666")
    return fig


def ciz(pdf_yol: str, png_kok: str) -> None:
    from matplotlib.backends.backend_pdf import PdfPages
    with PdfPages(pdf_yol) as pdf:
        for i, yuz in enumerate(("ust", "alt"), 1):
            fig = _sayfa(yuz, liste(yuz), f"{i} / 2")
            fig.savefig(f"{png_kok}_{i}.png", dpi=170)
            pdf.savefig(fig)
            plt.close(fig)
