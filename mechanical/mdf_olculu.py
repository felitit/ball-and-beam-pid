"""MDF taban: okuması kolay ölçülü delik planı (A4 yatay, sayfa başına 2 panel).

Her panel tek bir parça grubunu gösterir: düz dikdörtgen MDF, o grubun delikleri ve her delik için EN YAKIN kenardan
ölçü oku ("soldan 334", "alttan 81" gibi). Diğer parçalar soluk gri. Geometri mdf_cizim.py ile aynıdır.

Kullanım: mdf_cizim.py çalışınca MDF_OLCULU.pdf de üretilir.
"""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt   # noqa: E402
from matplotlib.patches import Circle, FancyArrowPatch, Polygon, Rectangle   # noqa: E402

import params as P   # noqa: E402
import takip_veri_montaj as VM   # noqa: E402

A4 = (297.0, 210.0)
L, G = P.TABAN_L, P.TABAN_G
BX0, BX1 = 52.0, 245.0                   # panelde MDF'nin sayfa x aralığı
OLCEK = (BX1 - BX0) / L
KADEME = 5.2                             # ölçü çizgileri arası (mm)
KOYU, SOLUK = "#1a1a1a", "#c9c9c9"

# (başlık, görünüş, delik kodu önekleri, vurgulanan parça adı anahtarı, açıklama)
GRUPLAR = (
    ("1. Menteşe kuleleri (2 kule x 2 vida)", "ust", ("KULE",), ("kule",),
     "Kuleyi koy, flanş deliklerinden işaretle; sayılarla karşılaştır."),
    ("2. Servo yatağı vidası + limit ayağı (+y) + limit köprüsü", "ust", ("YATAK", "LIMIT+Y", "KOPRU"),
     ("servo", "limit ayağı", "limit köprüsü"), "Servo yatağı vidası sabittir; yatak yuvada kayar."),
    ("3. Limit çifti (ToF ucu, 4 vida)", "ust", ("LIMITCIFT",), ("limit çifti",), ""),
    ("4. ESP32 plakası (4 köşe)", "ust", ("ESP",), ("ESP32",), "Üst kenara yakın delikler: kenara 4,5 mm, yavaş vidala."),
    ("5. XH plakası + USB tutucu", "ust", ("XH", "USB"), ("XH", "USB"), ""),
    ("6. Kablo dikmesi + ön oluk a / b", "ust", ("DIKME", "OLUK"), ("dikme", "oluk"), ""),
    ("7. Gromet delikleri (MDF'yi DELİP GEÇER)", "ust", ("G1", "G2A", "G2B", "G3"), (),
     "G1 ve G2a Ø12, G2b ve G3 Ø8. Çıkış yüzüne artık tahta daya."),
    ("8. ALT YÜZ: taban ayakları (4 ayak x 2 vida)", "alt", ("AYAK",), ("ayağı",),
     "Tabanı ters çevir (uzun kenar ekseninde). Ölçüler bu ters çevrilmiş yüze göre."),
    ("9. ALT YÜZ: alt yol kablo tutucuları (3 x 2 vida)", "alt", ("ALT",), ("alt tutucu",),
     "Tabanı ters çevir. MDF'yi DELME: pilot en çok 12 mm."),
)


def _s(x: float, y: float, by0: float) -> tuple:
    return BX0 + x * OLCEK, by0 + y * OLCEK


def _ok(ax, a: tuple, b: tuple, metin: str, yatay: bool) -> None:
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="<|-|>", mutation_scale=5.5, lw=0.5, color=KOYU, zorder=8))
    mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
    if yatay:
        ax.text(mx, my + 0.6, metin, fontsize=7.2, ha="center", va="bottom", weight="bold", color=KOYU, zorder=9,
                bbox=dict(fc="white", ec="none", pad=0.4))
    else:
        ax.text(mx - 0.6, my, metin, fontsize=7.2, ha="right", va="center", weight="bold", color=KOYU, zorder=9,
                rotation=90, bbox=dict(fc="white", ec="none", pad=0.4))


def _cap(d) -> float:
    return float(d.vida.split()[0].lstrip("Ø").replace(",", ".")) if d.vida.startswith("Ø") else 3.0


def _panel(ax, grup: tuple, by0: float, parcalar_: list, delikler_: list, donustur) -> None:
    baslik, yuz, onekler, vurgu, aciklama = grup
    ust_y = by0 + G * OLCEK
    ax.text(14, ust_y + 13, baslik, fontsize=10, weight="bold", color=KOYU)
    if aciklama:
        ax.text(14, ust_y + 8.5, aciklama, fontsize=7, color="#444444")
    ax.add_patch(Rectangle(_s(0, 0, by0), L * OLCEK, G * OLCEK, fc="#f5ead6", ec=KOYU, lw=1.0, zorder=1))
    sol, sag = _s(0, 0, by0)[0], _s(L, 0, by0)[0]
    ax.text(sol, ust_y + 1, "SOL kenar (ToF ucu)", fontsize=5.5, color="#777777")
    ax.text(sag, ust_y + 1, "SAĞ kenar (servo ucu)", fontsize=5.5, color="#777777", ha="right")
    ust_ad, alt_ad = ("ARKA kenar (ESP)", "ÖN kenar") if yuz == "ust" else ("ÖN kenar", "ARKA kenar (ESP)")
    ax.text((sol + sag) / 2, ust_y - 1.2, ust_ad, fontsize=5.5, color="#888888", va="top", ha="center",
            style="italic", zorder=4)
    ax.text((sol + sag) / 2, by0 + 1.2, alt_ad, fontsize=5.5, color="#888888", ha="center", style="italic", zorder=4)
    for p in parcalar_:
        if p.stil == "kesik":
            continue
        pts = [_s(*donustur(q, yuz), by0) for q in p.poligon]
        sec = any(k in p.ad for k in vurgu)
        ax.add_patch(Polygon(pts, closed=True, fc="#fde59a" if sec else "#ececec", ec="#555555" if sec else SOLUK,
                             lw=0.6 if sec else 0.3, zorder=3 if sec else 2))
        if sec:
            cx = sum(q[0] for q in pts) / len(pts)
            cy = sum(q[1] for q in pts) / len(pts)
            ax.text(cx, cy, p.ad, fontsize=5.5, ha="center", va="center", color="#333333", zorder=4)
    secili = [d for d in delikler_ if d.id.startswith(onekler)]
    kademe = {"sol": 0, "sag": 0, "alt": 0}
    yapilan_x, yapilan_y = set(), set()
    for d in sorted(secili, key=lambda d: donustur((d.x, d.y), yuz)):
        x, y = (round(v, 1) for v in donustur((d.x, d.y), yuz))
        hx, hy = _s(x, y, by0)
        r = max(_cap(d) * OLCEK / 2, 0.8)
        ax.add_patch(Circle((hx, hy), r, fc="white", ec="#c0392b", lw=0.9, zorder=6))
        ax.plot([hx - r - 1.2, hx + r + 1.2], [hy, hy], lw=0.3, color="#c0392b", zorder=7)
        ax.plot([hx, hx], [hy - r - 1.2, hy + r + 1.2], lw=0.3, color="#c0392b", zorder=7)
        ax.text(hx + r + 0.8, hy + r + 0.4, f"Ø{_cap(d):g}", fontsize=5.2, color="#c0392b", zorder=7)
        # X: en yakın kısa kenardan, MDF'nin altında kademeli ölçü (aynı X bir kez)
        kenar = "sol" if x <= L / 2 else "sag"
        if x not in yapilan_x:
            yapilan_x.add(x)
            _x_olcu(ax, hx, hy, r, x, kenar, by0, sol, sag, kademe)
        if y not in yapilan_y:
            yapilan_y.add(y)
            _y_olcu(ax, hx, hy, y, kenar, by0, ust_y, sol, sag, kademe)
    for x in (sol, sag):                    # kenar uzatma çizgileri
        ax.plot([x, x], [by0, by0 - 6 - KADEME * max(kademe["alt"], 1)], lw=0.3, color="#888888")


def _sayi(v: float) -> str:
    return f"{v:.1f}".rstrip("0").rstrip(".").replace(".", ",")


def _x_olcu(ax, hx, hy, r, x, kenar, by0, sol, sag, kademe) -> None:
    yb = by0 - 6 - KADEME * kademe["alt"]
    kademe["alt"] += 1
    ax.plot([hx, hx], [hy - r, yb - 1.2], lw=0.3, color="#888888", ls=(0, (2, 1.5)), zorder=5)
    ex = sol if kenar == "sol" else sag
    deger = x if kenar == "sol" else L - x
    _ok(ax, (ex, yb), (hx, yb), f"{'soldan' if kenar == 'sol' else 'sağdan'} {_sayi(deger)}", True)


def _y_olcu(ax, hx, hy, y, kenar, by0, ust_y, sol, sag, kademe) -> None:
    alttan = y <= G / 2
    xs = (sol - 6 - KADEME * kademe[kenar]) if kenar == "sol" else (sag + 6 + KADEME * kademe[kenar])
    kademe[kenar] += 1
    ax.plot([hx, xs + (1.2 if kenar == "sol" else -1.2)], [hy, hy], lw=0.3, color="#888888", ls=(0, (2, 1.5)),
            zorder=5)
    deger = y if alttan else G - y
    _ok(ax, (xs, by0 if alttan else ust_y), (xs, hy), f"{'alttan' if alttan else 'üstten'} {_sayi(deger)}", False)


def ciz(parcalar_ust: list, parcalar_alt: list, delik_fonk, donustur, pdf_yol: str, png_kok: str) -> int:
    from matplotlib.backends.backend_pdf import PdfPages
    sayfa = (len(GRUPLAR) + 1) // 2
    with PdfPages(pdf_yol) as pdf:
        for i in range(0, len(GRUPLAR), 2):
            fig = plt.figure(figsize=(A4[0] / 25.4, A4[1] / 25.4))
            ax = fig.add_axes([0, 0, 1, 1])
            ax.set_xlim(0, A4[0])
            ax.set_ylim(0, A4[1])
            ax.set_aspect("equal")
            ax.axis("off")
            ax.add_patch(Rectangle((6, 6), A4[0] - 12, A4[1] - 12, fill=False, lw=0.8, ec=KOYU))
            ax.text(A4[0] - 10, 9, f"MDF {L:g} x {G:g} x {P.TABAN_T:g} mm  |  ölçüler mm, delik MERKEZİNE  |  "
                    f"pilot {VM.AHSAP_PILOT} mm, en çok {VM.PILOT_DERINLIK} mm derin  |  sayfa {i // 2 + 1} / {sayfa}",
                    fontsize=6, ha="right", color="#555555")
            for j, grup in enumerate(GRUPLAR[i:i + 2]):
                by0 = 140.0 - j * 95.0
                yuz = grup[1]
                _panel(ax, grup, by0, parcalar_ust if yuz == "ust" else parcalar_alt, delik_fonk(yuz), donustur)
            fig.savefig(f"{png_kok}_{i // 2 + 1}.png", dpi=170)
            pdf.savefig(fig)
            plt.close(fig)
    return sayfa
