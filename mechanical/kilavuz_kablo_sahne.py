"""Montaj kılavuzu kablolama: adım adım resimli panellerin SVG sahneleri (kilavuz_kablo.py kullanır).

Her sahne aynı çizimi verir; `vurgu` kümesindeki elemanlar parlak (sarı hale + numaralı uç işaretleri), `bitti`
kümesindekiler soluk, ikisinde de olmayan kablolar çizilmez. Parça yerleşimi tipiktir (pin sırası CAD'deki
kablo_yolu.PIN tablosundan, durum: DOĞRULANMADI): metinde her zaman "kartın üstündeki yazıya bak" denir.
"""

import html
import math

e = html.escape

KIRMIZI_RAY, MAVI_RAY = "#d0302b", "#2a5bd7"
TEL_NI80 = "#8c8c8c"
HALE = "#ffd400"
ISARET = "#e8262a"


# ------------------------------------------------------------------------------------------ temel çizim
def svg(gen: float, yuk: float, govde: str, stil: str = "", kirp=None) -> str:
    vb = " ".join(f"{v:g}" for v in kirp) if kirp else f"0 0 {gen} {yuk}"
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}" style="{stil}" '
            f'font-family="Segoe UI, DejaVu Sans, Arial">{govde}</svg>')


def t(x, y, metin, boy=3.0, kalin=False, renk="#151515", hiza="start", don=0) -> str:
    w = ' font-weight="700"' if kalin else ""
    r = f' transform="rotate({don} {x:.2f} {y:.2f})"' if don else ""
    return (f'<text x="{x:.2f}" y="{y:.2f}" font-size="{boy}"{w} fill="{renk}" text-anchor="{hiza}"{r}>'
            f'{e(metin)}</text>')


def kutu(x, y, w, h, baslik="", dolgu="#f5f5f5", cizgi="#151515", r=1.5, yazi="#151515", boy=3.2) -> str:
    s = (f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" rx="{r}" fill="{dolgu}" '
         f'stroke="{cizgi}" stroke-width="0.4"/>')
    return s + (t(x + 2, y + boy + 1, baslik, boy, True, yazi) if baslik else "")


def isaret(x, y, no, r=2.1) -> str:
    """Kırmızı numaralı uç işareti (panel metnindeki ①, ② ile aynı)."""
    return (f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r}" fill="{ISARET}" stroke="#fff" stroke-width="0.45"/>'
            + t(x, y + r * 0.48, str(no), r * 1.35, True, "#fff", "middle"))


def egri(p0, p1, bukum=0.16) -> str:
    """İki nokta arası hafif kavisli yol (jumper görünümü)."""
    (x0, y0), (x1, y1) = p0, p1
    dx, dy = x1 - x0, y1 - y0
    mx, my = (x0 + x1) / 2 - dy * bukum, (y0 + y1) / 2 + dx * bukum
    return f"M{x0:.2f},{y0:.2f} Q{mx:.2f},{my:.2f} {x1:.2f},{y1:.2f}"


def kirik(noktalar) -> str:
    return "M" + " L".join(f"{x:.2f},{y:.2f}" for x, y in noktalar)


def kablo(d: str, renk: str, durum: str, kalin=0.85) -> str:
    """durum: 'aktif' (hale + tam renk), 'bitti' (soluk), 'duz' (tam renk, halesiz), başka: çizilmez."""
    if durum not in ("aktif", "bitti", "duz"):
        return ""
    acik = renk.lower() in ("#f2f2f2", "#f0d80a", "#ffd400", "#e6e6e6")
    s = ""
    if durum == "aktif":
        s += (f'<path d="{d}" fill="none" stroke="{HALE}" stroke-width="{kalin + 2.6}" stroke-opacity="0.75" '
              f'stroke-linecap="round" stroke-linejoin="round"/>')
    op = "0.3" if durum == "bitti" else "1"
    if acik:
        s += (f'<path d="{d}" fill="none" stroke="#151515" stroke-width="{kalin + 0.45}" stroke-opacity="{op}" '
              f'stroke-linecap="round" stroke-linejoin="round"/>')
    s += (f'<path d="{d}" fill="none" stroke="{renk}" stroke-width="{kalin}" stroke-opacity="{op}" '
          f'stroke-linecap="round" stroke-linejoin="round"/>')
    return s


def uc(x, y, durum) -> str:
    """Kablonun deliğe giren ucu (küçük koyu fiş)."""
    if durum not in ("aktif", "bitti"):
        return ""
    op = "1" if durum == "aktif" else "0.35"
    return (f'<rect x="{x - 0.75:.2f}" y="{y - 0.75:.2f}" width="1.5" height="1.5" fill="#2b2b2b" '
            f'fill-opacity="{op}"/>')


def hale_kutu(x, y, w, h, r=1.5) -> str:
    return (f'<rect x="{x - 1:.2f}" y="{y - 1:.2f}" width="{w + 2:.2f}" height="{h + 2:.2f}" rx="{r + 1}" '
            f'fill="none" stroke="{HALE}" stroke-width="1.6" stroke-opacity="0.85"/>')


def multimetre(x, y, ekran: str, pa, pb, mod="V⎓") -> str:
    """Küçük multimetre: kırmızı prob pa'ya, siyah prob pb'ye."""
    s = kutu(x, y, 22, 15, "", "#f4c20d", "#151515", 2)
    s += (f'<rect x="{x + 2:.2f}" y="{y + 2:.2f}" width="18" height="6" rx="0.8" fill="#cfe3c8" '
          f'stroke="#151515" stroke-width="0.3"/>')
    s += t(x + 11, y + 6.6, ekran, 3.4, True, "#151515", "middle")
    s += t(x + 11, y + 12.6, mod, 2.6, True, "#151515", "middle")
    for (px, py), renk, dx in ((pa, "#d0302b", 7), (pb, "#151515", 15)):
        s += (f'<path d="M{x + dx:.2f},{y + 15:.2f} Q{(x + dx + px) / 2:.2f},{min(y - 4, py - 6):.2f} '
              f'{px:.2f},{py:.2f}" fill="none" stroke="{renk}" stroke-width="0.7"/>')
        s += f'<circle cx="{px:.2f}" cy="{py:.2f}" r="1.1" fill="{renk}" stroke="#fff" stroke-width="0.35"/>'
    return s


def durum_al(anahtar: str, vurgu, bitti) -> str:
    return "aktif" if anahtar in vurgu else "bitti" if anahtar in bitti else ""


def _seramik(p0, p1, durum, etiket="100 nF") -> str:
    if not durum:
        return ""
    op = "1" if durum == "aktif" else "0.35"
    (x0, y0), (x1, y1) = p0, p1
    dx, dy = x1 - x0, y1 - y0
    n = math.hypot(dx, dy) or 1.0
    mx, my = (x0 + x1) / 2 - dy / n * 2.2, (y0 + y1) / 2 + dx / n * 2.2
    s = ""
    if durum == "aktif":
        s += f'<circle cx="{mx:.2f}" cy="{my:.2f}" r="2.6" fill="none" stroke="{HALE}" stroke-width="1.4"/>'
    s += (f'<path d="M{x0:.2f},{y0:.2f} L{mx:.2f},{my:.2f} L{x1:.2f},{y1:.2f}" fill="none" stroke="#777" '
          f'stroke-width="0.35" stroke-opacity="{op}"/>'
          f'<circle cx="{mx:.2f}" cy="{my:.2f}" r="1.5" fill="#e6a23c" stroke="#151515" stroke-width="0.25" '
          f'fill-opacity="{op}" stroke-opacity="{op}"/>')
    if durum == "aktif" and etiket:
        s += t(mx + 2.6, my + 0.7, etiket, 1.9, True)
    return s + uc(x0, y0, durum) + uc(x1, y1, durum)


def _direnc(p0, p1, durum, etiket) -> str:
    if not durum:
        return ""
    op = "1" if durum == "aktif" else "0.35"
    (x0, y0), (x1, y1) = p0, p1
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2
    aci = math.degrees(math.atan2(y1 - y0, x1 - x0))
    s = ""
    if durum == "aktif":
        s += kablo(f"M{x0:.2f},{y0:.2f} L{x1:.2f},{y1:.2f}", "#777", "aktif", 0.3)
    s += (f'<line x1="{x0:.2f}" y1="{y0:.2f}" x2="{x1:.2f}" y2="{y1:.2f}" stroke="#777" stroke-width="0.35" '
          f'stroke-opacity="{op}"/>'
          f'<rect x="{mx - 2.6:.2f}" y="{my - 0.9:.2f}" width="5.2" height="1.8" rx="0.8" fill="#e8d1a3" '
          f'stroke="#151515" stroke-width="0.25" fill-opacity="{op}" stroke-opacity="{op}" '
          f'transform="rotate({aci:.1f} {mx:.2f} {my:.2f})"/>')
    if durum == "aktif":
        s += t(mx + 3.0, my - 1.6, etiket, 1.9, True)
    return s + uc(x0, y0, durum) + uc(x1, y1, durum)


# ------------------------------------------------------------------------------------------ breadboard sahnesi
P = 2.54
SATIR = {"a": 11.0, "b": 13.54, "c": 16.08, "d": 18.62, "e": 21.16,
         "f": 26.24, "g": 28.78, "h": 31.32, "i": 33.86, "j": 36.4}
RAY = {"-": 41.6, "+": 44.14}
UST_RAY = (4.2, 6.74)
SUTUN_N = 47
ESP_SUTUN0 = 2                 # ESP32 pinleri 2. sütundan başlar (USB solda)
ADS_SUTUN0 = 28
BB_GEN, BB_YUK = 140.0, 64.0
BB_KIRP = (2.0, 7.6, 127.0, 55.4)     # panelde gösterilen bölge (x0, y0, w, h)
ALT_Y = 61.0                   # tahtadan çıkan kabloların serbest ucu


def sx(c: float) -> float:
    return 6.0 + c * P


def delik(c, r):
    return sx(c), SATIR[r]


def ray(c, isaret_):
    return sx(c), RAY[isaret_]


def _pinler():
    from kablo_yolu import PIN     # tek kaynak: CAD pin tablosu
    return PIN["ESP_ust"]["sira"], PIN["ESP_alt"]["sira"], PIN["ADS"]["sira"]


def esp_sutun(sira: str, ad: str, kacinci: int = 0) -> int:
    ust, alt, _ = _pinler()
    dizi = ust if sira == "ust" else alt
    return ESP_SUTUN0 + [i for i, p in enumerate(dizi) if p == ad][kacinci]


def ads_sutun(ad: str) -> int:
    return ADS_SUTUN0 + _pinler()[2].index(ad)


def _tahta() -> str:
    sag = sx(SUTUN_N) + 3.0
    g = [kutu(3, 1.2, sag - 3, 47.2, "", "#f3f0e6", "#b9b39c", 2.5)]
    d = '<rect x="{:.2f}" y="{:.2f}" width="1.1" height="1.1" fill="#fff" stroke="#a9a390" stroke-width="0.15"/>'
    for c in range(1, SUTUN_N + 1):
        for r in SATIR.values():
            g.append(d.format(sx(c) - 0.55, r - 0.55))
        if c % 6:
            for y in (*RAY.values(), *UST_RAY):
                g.append(d.format(sx(c) - 0.55, y - 0.55))
    g.append(f'<rect x="4" y="{(SATIR["e"] + SATIR["f"]) / 2 - 0.9:.2f}" width="{sag - 5:.2f}" height="1.8" fill="#ddd7c4"/>')
    for y, renk, op in ((UST_RAY[0] - 1.6, KIRMIZI_RAY, 0.35), (UST_RAY[1] + 1.6, MAVI_RAY, 0.35),
                        (RAY["-"] - 1.6, MAVI_RAY, 1), (RAY["+"] + 1.6, KIRMIZI_RAY, 1)):
        g.append(f'<line x1="6" y1="{y:.2f}" x2="{sag - 2:.2f}" y2="{y:.2f}" stroke="{renk}" stroke-width="0.45" '
                 f'stroke-opacity="{op}"/>')
    g.append(t(4.0, RAY["-"] + 0.9, "−", 2.6, True, MAVI_RAY))
    g.append(t(4.0, RAY["+"] + 0.9, "+", 2.6, True, KIRMIZI_RAY))
    g.append(t(70, UST_RAY[1] + 0.8, "üst raylar: bu projede boş", 1.8, renk="#9a9480", hiza="middle"))
    return "".join(g)


def _esp(vurgulu: bool, isaretli: tuple) -> str:
    ust, alt, _ = _pinler()
    x0, x1 = sx(ESP_SUTUN0) - 3.0, sx(ESP_SUTUN0 + len(ust) - 1) + 7.5
    y0, y1 = SATIR["b"] - 1.3, SATIR["i"] + 1.3
    g = [hale_kutu(x0 - 4.5, y0, x1 - x0 + 4.5, y1 - y0)] if vurgulu else []
    g.append(f'<rect x="{x0 - 4.5:.2f}" y="{(y0 + y1) / 2 - 2.6:.2f}" width="5" height="5.2" rx="0.6" '
             f'fill="#b5b5b5" stroke="#151515" stroke-width="0.3"/>')
    g.append(kutu(x0, y0, x1 - x0, y1 - y0, "", "#1d1d1f", "#151515", 1))
    g.append(t(x0 + 1.2, (y0 + y1) / 2 + 0.7, "USB", 1.7, True, "#bbb"))
    g.append(f'<rect x="{x1 - 16:.2f}" y="{y0 + 5.2:.2f}" width="13" height="{y1 - y0 - 10.4:.2f}" rx="0.5" '
             f'fill="#c9c9c9" stroke="#555" stroke-width="0.25"/>')
    g.append(t(x1 - 9.5, (y0 + y1) / 2 + 0.8, "ESP32", 2.2, True, "#333", "middle"))
    for sira, dizi, ry, ly, hz in (("ust", ust, SATIR["b"], SATIR["b"] + 1.6, "end"),
                                   ("alt", alt, SATIR["i"], SATIR["i"] - 1.6, "start")):
        for i, ad in enumerate(dizi):
            x = sx(ESP_SUTUN0 + i)
            v = (sira, i) in isaretli
            g.append(f'<rect x="{x - 0.65:.2f}" y="{ry - 0.65:.2f}" width="1.3" height="1.3" fill="#d4af37"/>')
            g.append(t(x + 0.5, ly, ad, 1.55 if v else 1.25, v, HALE if v else "#e8e8e8", hz, -90))
    return "".join(g)


def _ads(vurgulu: bool, isaretli: tuple) -> str:
    _, _, ads = _pinler()
    x0, x1 = sx(ADS_SUTUN0 - 0.5), sx(ADS_SUTUN0 + len(ads) - 0.5)
    y0, y1 = SATIR["a"] - 0.6, SATIR["f"] + 1.3
    g = [hale_kutu(x0, y0, x1 - x0, y1 - y0)] if vurgulu else []
    g.append(kutu(x0, y0, x1 - x0, y1 - y0, "", "#244fae", "#151515", 0.8))
    g.append(t((x0 + x1) / 2, y0 + 3.0, "ADS1115", 2.1, True, "#fff", "middle"))
    for i, ad in enumerate(ads):
        x = sx(ADS_SUTUN0 + i)
        v = i in isaretli
        g.append(f'<rect x="{x - 0.65:.2f}" y="{SATIR["f"] - 0.65:.2f}" width="1.3" height="1.3" fill="#d4af37"/>')
        g.append(t(x + 0.5, SATIR["f"] - 1.6, ad, 1.55 if v else 1.3, v, HALE if v else "#fff", "start", -90))
    return "".join(g)


def bb_uclari() -> dict:
    """Her breadboard elemanının iki ucu {anahtar: (p0, p1)}; y = ALT_Y olan uç tahta dışındadır."""
    v = lambda c: delik(ads_sutun(c), "j")
    return {
        "J1": (v("VDD"), ray(ads_sutun("VDD"), "+")),
        "J2": (v("GND"), ray(ads_sutun("GND"), "-")),
        "J3": (v("ADDR"), ray(ads_sutun("ADDR"), "-")),
        "C_ESP": (ray(4, "+"), ray(4, "-")),
        "C_ADS": (ray(39, "+"), ray(39, "-")),
        "R1M": (v("A0"), ray(38, "-")),
        "K07": (delik(esp_sutun("ust", "3V3"), "a"), ray(25, "+")),
        "K17": (delik(esp_sutun("alt", "GND", 0), "j"), ray(esp_sutun("alt", "GND", 0) + 1, "-")),
        "K13": (delik(esp_sutun("alt", "21"), "j"), delik(ads_sutun("SDA"), "g")),
        "K15": (delik(esp_sutun("alt", "22"), "j"), delik(ads_sutun("SCL"), "g")),
        "K03": (delik(esp_sutun("alt", "18"), "j"), (sx(esp_sutun("alt", "18")) - 3, ALT_Y)),
        "K06": (delik(esp_sutun("alt", "GND", 1), "j"), (sx(esp_sutun("alt", "GND", 1)) + 2, ALT_Y)),
        "K08": ((101.0, ALT_Y), ray(40, "+")),
        "K18": ((108.5, ALT_Y), ray(43, "-")),
        "K09": ((111.5, ALT_Y), ray(45, "+")),
        "K11": ((119.0, ALT_Y), ray(47, "-")),
        "K14": ((84.0, ALT_Y), delik(ads_sutun("SDA"), "h")),
        "K16": ((80.5, ALT_Y), delik(ads_sutun("SCL"), "h")),
        "K12": ((92.5, ALT_Y), delik(ads_sutun("A0"), "h")),
        "K10": ((96.0, ALT_Y), delik(ads_sutun("A1"), "h")),
    }


BB_KABLOLAR = ("J1", "J2", "J3", "K07", "K17", "K13", "K15", "K03", "K06",
               "K08", "K18", "K09", "K11", "K14", "K16", "K12", "K10")
JUMPER_RENK = {"J1": KIRMIZI_RAY, "J2": MAVI_RAY, "J3": MAVI_RAY}
_ESP_PIN = {"K07": ("ust", "3V3", 0), "K17": ("alt", "GND", 0), "K13": ("alt", "21", 0),
            "K15": ("alt", "22", 0), "K03": ("alt", "18", 0), "K06": ("alt", "GND", 1)}
_ADS_PIN = {"J1": "VDD", "J2": "GND", "J3": "ADDR", "R1M": "A0", "K13": "SDA", "K15": "SCL",
            "K14": "SDA", "K16": "SCL", "K12": "A0", "K10": "A1"}


def _uc_adi(kod: str, j: int) -> str:
    """Aktif kablonun j. ucundaki pin/ray adı (kabarcıkta iri yazılır)."""
    if j == 0 and kod in _ESP_PIN:
        return "ESP " + _ESP_PIN[kod][1]
    if kod in _ADS_PIN and (j == 1 or kod.startswith("J") or kod == "R1M"):
        if kod.startswith("J") and j == 1:
            return ""
        return "ADS " + _ADS_PIN[kod]
    return ""


def _ort_x(uclar) -> float:
    return (uclar[0][0] + uclar[1][0]) / 2.0


def kabarcik(x, y, metin: str, boy=2.4, sola=False) -> str:
    w = len(metin) * boy * 0.58 + 1.6
    x = x - w if sola else x
    return (f'<rect x="{x:.2f}" y="{y - boy * 0.75:.2f}" width="{w:.2f}" height="{boy * 1.35:.2f}" rx="0.6" '
            f'fill="#fff" stroke="#151515" stroke-width="0.25"/>' + t(x + 0.8, y + boy * 0.33, metin, boy, True))


def sahne_breadboard(renk_of, vurgu, bitti, olcum=None) -> tuple:
    """(svg gövdesi, işaretlenen kablo sırası). renk_of(kod) -> hex. olcum: (pa, pb, ekran, mod)."""
    U = bb_uclari()
    esp_i = tuple((s, esp_sutun(s, a, k) - ESP_SUTUN0) for kod, (s, a, k) in _ESP_PIN.items() if kod in vurgu)
    ads_i = tuple(ads_sutun(a) - ADS_SUTUN0 for kod, a in _ADS_PIN.items() if kod in vurgu)
    g = [_tahta(), _esp("ESP" in vurgu, esp_i), _ads("ADS" in vurgu, ads_i)]
    g.append(_seramik(*U["C_ESP"], durum_al("C_ESP", vurgu, bitti)))
    g.append(_seramik(*U["C_ADS"], durum_al("C_ADS", vurgu, bitti)))
    g.append(_direnc(*U["R1M"], durum_al("R1M", vurgu, bitti), "1 MΩ"))
    ust_katman, no, sira = [], 1, []
    n_aktif = sum(1 for k in BB_KABLOLAR if k in vurgu)
    min_x = min((_ort_x(U[k]) for k in BB_KABLOLAR if k in vurgu), default=0.0)
    for kod in BB_KABLOLAR:
        d = durum_al(kod, vurgu, bitti)
        if not d:
            continue
        p0, p1 = U[kod]
        disari = p0[1] == ALT_Y or p1[1] == ALT_Y
        hx = JUMPER_RENK.get(kod) or renk_of(kod)
        g.append(kablo(egri(p0, p1, 0.0 if disari else 0.16), hx, d))
        g.append((uc(*p0, d) if p0[1] != ALT_Y else "") + (uc(*p1, d) if p1[1] != ALT_Y else ""))
        if d == "aktif":
            yan = 1 if n_aktif == 1 or _ort_x(U[kod]) > min_x else -1   # soldaki kablo solda, öbürü sağda işaretlenir
            for j, p in enumerate((p0, p1)):
                my = min(p[1] - 2.0, ALT_Y - 2.5)
                ust_katman.append(isaret(p[0] + yan * 2.0, my, no))
                ad = _uc_adi(kod, j)
                if ad:
                    ust_katman.append(kabarcik(p[0] + yan * 4.4, my, ad, sola=yan < 0))
                no += 1
            sira.append(kod)
    if any(U[k][0][1] == ALT_Y for k in vurgu if k in U):
        g.append(t(110, 54.5, "↓ kirişten", 2.0, True, "#555", "middle"))
    if any(k in vurgu for k in ("K03", "K06")):
        g.append(t(sx(14), 54.5, "↓ servo / kondansatöre", 2.0, True, "#555", "middle"))
    g += ust_katman
    if olcum:
        pa, pb, ekran, mod = olcum
        g.append(multimetre(104, 46.5, ekran, pa, pb, mod))
    return "".join(g), sira


# ------------------------------------------------------------------------------------------ güç sahnesi
GUC_GEN, GUC_YUK = 140.0, 66.0
_GUC = {
    "ad_arti": (36.0, 22.0), "ad_eksi": (36.0, 30.0),
    "in_arti": (50.0, 22.0), "in_eksi": (50.0, 30.0),
    "out_arti": (80.0, 22.0), "out_eksi": (80.0, 30.0),
    "k_arti": (95.0, 47.0), "k_eksi": (101.0, 47.0),
    "s_gnd": (112.0, 50.0), "s_v": (117.0, 50.0), "s_sin": (122.0, 50.0),
    "e_18": (22.0, 52.0), "e_gnd": (32.0, 52.0),
}
GUC_KABLOLAR = {
    "K04": ("ad_arti", "in_arti"), "K05": ("ad_eksi", "in_eksi"),
    "K21": ("out_arti", "k_arti"), "K22": ("out_eksi", "k_eksi"),
    "K01": ("s_v", "k_arti"), "K02": ("s_gnd", "k_eksi"),
    "K03": ("s_sin", "e_18"), "K06": ("k_eksi", "e_gnd"),
}
_GUC_YOL = {   # ara noktalar (okunaklı kırık çizgi)
    "K21": ((86.0, 22.0), (86.0, 52.0), (95.0, 52.0)),
    "K22": ((83.0, 30.0), (83.0, 55.0), (101.0, 55.0)),
    "K01": ((117.0, 57.5), (95.0, 57.5)),
    "K02": ((112.0, 54.0), (101.0, 54.0)),
    "K03": ((122.0, 63.5), (22.0, 63.5)),
    "K06": ((101.0, 61.0), (32.0, 61.0)),
}


_GUC_SOL = {("K02", 0), ("K05", 0), ("K05", 1)}   # numara işareti noktanın soluna (komşusuyla çakışmasın)


def sahne_guc(renk_of, vurgu, bitti, olcum=None) -> tuple:
    N = _GUC
    g = [kutu(3, 16, 20, 20, "", "#2b2b2b", "#151515", 2),
         t(13, 25, "12 V", 3.2, True, "#fff", "middle"), t(13, 29.5, "adaptör", 2.3, False, "#ddd", "middle"),
         '<path d="M23,26 L31,26" stroke="#2b2b2b" stroke-width="1.8" fill="none"/>']
    for (x, y) in (N["ad_arti"], N["ad_eksi"]):
        g.append(f'<path d="M31,26 Q33,{y} {x - 0.5},{y}" stroke="#555" stroke-width="0.8" fill="none"/>')
    g.append(t(31, 37, "kesik uç", 2.0, hiza="middle"))
    if "XH" in vurgu:
        g.append(hale_kutu(50, 13, 30, 26))
    g.append(kutu(50, 13, 30, 26, "", "#2b6cb5", "#151515", 1.2))
    g.append(t(65, 37, "XH-M401", 2.5, True, "#fff", "middle"))
    g.append('<rect x="60" y="15" width="6" height="6" rx="0.6" fill="#1f50a5" stroke="#fff" stroke-width="0.3"/>'
             '<circle cx="63" cy="18" r="1.6" fill="#d9d9d9" stroke="#151515" stroke-width="0.25"/>'
             '<line x1="61.8" y1="18" x2="64.2" y2="18" stroke="#151515" stroke-width="0.4"/>')
    g.append(t(67.5, 18.8, "ayar vidası", 1.8, False, "#fff"))
    for ad, (x, y), hz in (("IN+", N["in_arti"], "start"), ("IN−", N["in_eksi"], "start"),
                           ("OUT+", N["out_arti"], "end"), ("OUT−", N["out_eksi"], "end")):
        g.append(f'<rect x="{x - 2:.2f}" y="{y - 2:.2f}" width="4" height="4" fill="#1d8a3a" stroke="#151515" '
                 f'stroke-width="0.25"/><circle cx="{x:.2f}" cy="{y:.2f}" r="1.1" fill="#ddd" stroke="#151515" '
                 f'stroke-width="0.2"/>')
        g.append(t(x + (2.8 if hz == "start" else -2.8), y + 0.8, ad, 2.1, True, "#fff", hz))
    if "KOND" in vurgu:
        g.append(hale_kutu(92, 18, 12, 24, 2))
    g.append('<rect x="92" y="18" width="12" height="24" rx="2.5" fill="#1a2a6c" stroke="#151515" stroke-width="0.35"/>'
             '<rect x="100" y="18" width="4" height="24" fill="#b9c3e6"/>')
    for yy in (23, 29, 35):
        g.append(t(102, yy, "−", 2.6, True, "#1a2a6c", "middle"))
    g.append(t(96, 28, "1000", 2.0, True, "#fff", "middle"))
    g.append(t(96, 31, "µF", 2.0, True, "#fff", "middle"))
    for (x, y), ad in ((N["k_arti"], "+"), (N["k_eksi"], "−")):
        g.append(f'<line x1="{x}" y1="42" x2="{x}" y2="{y}" stroke="#999" stroke-width="0.6"/>')
        g.append(t(x - 1.6 if ad == "+" else x + 1.4, 45, ad, 2.8, True, "#b23", "end" if ad == "+" else "start"))
    if "SERVO" in vurgu:
        g.append(hale_kutu(108, 10, 28, 24))
    g.append(kutu(108, 10, 28, 24, "", "#232323", "#151515", 1.5))
    g.append('<circle cx="128" cy="22" r="4.5" fill="#f2f2f2" stroke="#151515" stroke-width="0.3"/>')
    g.append(t(116, 24, "SERVO", 2.4, True, "#fff", "middle"))
    for (x, y), c in ((N["s_gnd"], "#6b3b16"), (N["s_v"], "#cc1111"), (N["s_sin"], "#ff7f00")):
        g.append(f'<line x1="{x}" y1="34" x2="{x}" y2="{y - 2}" stroke="{c}" stroke-width="0.9"/>')
    g.append('<rect x="110" y="46" width="14" height="3.5" rx="0.4" fill="#111"/>')
    g.append(t(125.5, 48.6, "ara kablo", 1.9))
    for (x, _), ad in ((N["s_gnd"], "GND"), (N["s_v"], "V+"), (N["s_sin"], "sinyal")):
        g.append(t(x, 44.8, ad, 1.7, True, "#333", "middle"))
    g.append(kutu(14, 50, 26, 7, "", "#1d1d1f", "#151515", 0.8))
    for (x, y), ad in ((N["e_18"], "18"), (N["e_gnd"], "GND")):
        g.append(f'<rect x="{x - 0.7}" y="{y - 0.7}" width="1.4" height="1.4" fill="#d4af37"/>')
        g.append(t(x, y + 3.6, ad, 1.9, True, "#fff", "middle"))
    g.append(t(4, 55, "ESP32", 2.2, True, "#555"))
    ust_katman, no, sira = [], 1, []
    for kod, (a, b) in GUC_KABLOLAR.items():
        d = durum_al(kod, vurgu, bitti)
        if not d:
            continue
        p0, p1 = N[a], N[b]
        g.append(kablo(kirik([p0, *_GUC_YOL.get(kod, ()), p1]), renk_of(kod), d,
                       1.1 if kod not in ("K03", "K06") else 0.8))
        if d == "aktif":
            for j, p in enumerate((p0, p1)):
                dx = -2.2 if (kod, j) in _GUC_SOL else 2.0
                ust_katman.append(isaret(p[0] + dx, p[1] - 2.4, no))
                no += 1
            sira.append(kod)
    g += ust_katman
    if olcum:
        pa, pb, ekran, mod = olcum
        g.append(multimetre(56, 41.5, ekran, N.get(pa, pa), N.get(pb, pb), mod))
    return "".join(g), sira


# ------------------------------------------------------------------------------------------ kiriş uçları
def _klemens(x, y, yuva_etiket=True) -> str:
    s = kutu(x, y, 22, 12, "", "#2f6fd0", "#151515", 1)
    for i in range(2):
        cx = x + 5.5 + i * 11
        s += (f'<circle cx="{cx}" cy="{y + 4.5}" r="2.4" fill="#ddd" stroke="#151515" stroke-width="0.3"/>'
              f'<line x1="{cx - 1.6}" y1="{y + 4.5}" x2="{cx + 1.6}" y2="{y + 4.5}" stroke="#151515" '
              f'stroke-width="0.45"/>')
        if yuva_etiket:
            s += t(cx, y + 10.6, f"{i + 1}. yuva", 2.0, True, "#fff", "middle")
    return s


KLEMENS_GEN, KLEMENS_YUK = 130.0, 56.0


def sahne_klemens(taraf: str, renk_of, vurgu, bitti) -> tuple:
    """taraf 'sol' (−x): 1. yuva tel + K10 + 22 Ω, 2. yuva 22 Ω + K11. 'sag' (+x): 1. yuva tel + 22 Ω, 2. yuva 22 Ω + K09."""
    g = [t(4, 6, "SOL uç – ToF tarafı" if taraf == "sol" else "SAĞ uç – tampon tarafı", 3.0, True)]
    kx, ky = 40, 14
    g.append(_klemens(kx, ky))
    y1, y2 = kx + 5.5, kx + 16.5
    g.append(t(kx + 11, ky - 2, "klemens (vidalar üstte)", 2.2, False, "#333", "middle"))
    g.append(kablo(f"M4,{ky + 4.5} L{y1 - 1},{ky + 4.5}", TEL_NI80, durum_al("TEL", vurgu, bitti) or "bitti", 0.5))
    g.append(t(5, ky + 2.6, "Ni80 direnç teli", 2.2))
    rd = durum_al("R22", vurgu, bitti)
    if rd:
        yol = f"M{y1},{ky + 9} L{y1},{ky + 26} L{y2},{ky + 26} L{y2},{ky + 9}"
        op = "1" if rd == "aktif" else "0.35"
        if rd == "aktif":
            g.append(kablo(yol, "#777", "aktif", 0.3))
        g.append(f'<path d="{yol}" fill="none" stroke="#777" stroke-width="0.4" stroke-opacity="{op}"/>'
                 f'<rect x="{(y1 + y2) / 2 - 4}" y="{ky + 24.6}" width="8" height="2.8" rx="1.2" fill="#e8d1a3" '
                 f'stroke="#151515" stroke-width="0.3" fill-opacity="{op}"/>')
        g.append(t((y1 + y2) / 2, ky + 31.5, "22 Ω (0,5 W): iki bacağı iki yuvaya", 2.2, True, "#151515", "middle"))
    no, ust, sira = 1, [], []
    kablolar = (("K10", y1, 0), ("K11", y2, 10)) if taraf == "sol" else (("K09", y2, 10),)
    for kod, x, dy in kablolar:
        d = durum_al(kod, vurgu, bitti)
        if not d:
            continue
        yy = ky + 16 + dy
        g.append(kablo(f"M{x},{ky + 9} L{x + 3},{ky + 16} L{x + 30},{yy} L112,{yy}", renk_of(kod), d))
        g.append(t(114, yy + 0.9, kod, 2.4, True))
        if d == "aktif":
            ust += [isaret(x - 3.0, ky + 13, no), isaret(108, yy - 2.6, no + 1)]
            no += 2
            sira.append(kod)
    g.append(t(126, ky + 40, "→ tabana (demet)", 2.2, False, "#555", "end"))
    return "".join(g + ust), sira


TOF_GEN, TOF_YUK = 140.0, 74.0


def _tof_kart(x0, y0, arka: bool, S=4.0):
    w, h = 10.5 * S, 13.3 * S
    s = kutu(x0, y0, w, h, "", "#5b2a86", "#151515", 1.5)
    hx = x0 + (w - 2.0 * S if arka else 2.0 * S)                       # montaj deliği: ön yüzde sol üst
    s += (f'<circle cx="{hx:.2f}" cy="{y0 + 2.0 * S:.2f}" r="{1.5 * S:.2f}" fill="#fff" stroke="#151515" '
          f'stroke-width="0.3"/>')
    for i in range(2):                                                  # 2 boş ped: ön yüzde sağ üst
        px = x0 + (1.6 * S + i * 2.54 * S if arka else w - 1.6 * S - i * 2.54 * S)
        s += (f'<circle cx="{px:.2f}" cy="{y0 + 1.6 * S:.2f}" r="{0.55 * S:.2f}" fill="#d9c27a" '
              f'stroke="#151515" stroke-width="0.25"/>')
    s += t(x0 + (2.0 * S if arka else w - 3.0 * S), y0 + 4.2 * S, "boş", 2.2, True, "#fff", "middle")
    if not arka:
        cx_, cy_ = x0 + w / 2 + 2.6 * S, y0 + h / 2 - 2.8 * S
        s += (f'<rect x="{cx_ - 1.2 * S:.2f}" y="{cy_ - 1.0 * S:.2f}" width="{2.4 * S:.2f}" '
              f'height="{2.0 * S:.2f}" fill="#111" stroke="#666" stroke-width="0.3"/>')
        s += t(cx_, cy_ + 1.0 * S + 3.0, "sensör", 2.2, True, "#fff", "middle")
    adlar = ("VIN", "GND", "SCL", "SDA")[::-1] if arka else ("VIN", "GND", "SCL", "SDA")
    konum = {}
    for i, ad in enumerate(adlar):
        px, py = x0 + w / 2 + (i - 1.5) * 2.54 * S, y0 + h - 1.6 * S
        s += (f'<circle cx="{px:.2f}" cy="{py:.2f}" r="{0.65 * S:.2f}" fill="#d9c27a" stroke="#151515" '
              f'stroke-width="0.3"/>')
        s += t(px, py - 3.6, ad, 2.6, True, "#fff", "middle")
        konum[ad] = (px, py)
    return s, konum


def sahne_tof_yuzler() -> tuple:
    s1, _ = _tof_kart(10, 10, False)
    s2, _ = _tof_kart(86, 10, True)
    g = [t(31, 7, "ÖN yüz (yazılı, sensör görünür)", 2.6, True, hiza="middle"), s1,
         t(107, 7, "ARKA yüz (yazısız): kablolar buraya", 2.6, True, hiza="middle"), s2,
         t(31, 70, "pinler soldan: VIN GND SCL SDA", 2.5, True, "#151515", "middle"),
         t(107, 70, "arkadan soldan: SDA SCL GND VIN (TERS!)", 2.5, True, "#b23", "middle"),
         t(69, 34, "çevir", 3.0, True, "#555", "middle"),
         '<path d="M60,37 Q69,42 78,37" fill="none" stroke="#555" stroke-width="0.6"/>'
         '<path d="M76,35.5 L78,37 L75.6,38" fill="none" stroke="#555" stroke-width="0.6"/>']
    return "".join(g), []


def sahne_tof(renk_of, vurgu, bitti) -> tuple:
    s2, k = _tof_kart(10, 8, True)
    g = [t(31, 5.5, "ARKA yüz (yazısız)", 2.6, True, hiza="middle"), s2]
    sira, no, ust = [], 1, []
    for j, (kod, ad) in enumerate((("K14", "SDA"), ("K16", "SCL"), ("K18", "GND"), ("K08", "VIN"))):
        d = durum_al(kod, vurgu, bitti)
        if not d:
            continue
        px, py = k[ad]
        yy = py + 7 + j * 2.6
        g.append(kablo(f"M{px:.2f},{py:.2f} L{px:.2f},{yy:.2f} L118,{yy:.2f}", renk_of(kod), d))
        g.append(t(120, yy + 0.9, kod, 2.4, True))
        if d == "aktif":
            ust.append(isaret(px - 2.8, py + 3.2, no))
            no += 1
            sira.append(kod)
    cd = durum_al("C_TOF", vurgu, bitti)
    if cd:
        g.append(_seramik(k["GND"], k["VIN"], cd))
    g.append(t(64, 14, "Kart cebe DIŞARIDAN itilir, pinler AŞAĞIDA;", 2.4, False, "#333"))
    g.append(t(64, 18, "arka yüz ve kablolar açıkta kalır.", 2.4, False, "#333"))
    return "".join(g + ust), sira


CUBUK_GEN, CUBUK_YUK = 136.0, 64.0


def sahne_cubuk(renk_of, vurgu, bitti) -> tuple:
    g = [t(4, 6, "Pirinç çubuğun SAĞ ucu (üstten bakış, büyütülmüş)", 3.0, True),
         '<rect x="4" y="24" width="96" height="7" rx="3.5" fill="#d9ad3a" stroke="#151515" stroke-width="0.35"/>',
         t(30, 29, "pirinç çubuk Ø3", 2.5, True),
         '<rect x="106" y="12" width="6" height="34" fill="#f3c6d0" stroke="#151515" stroke-width="0.35"/>',
         t(109, 50, "uç plakası", 2.2, hiza="middle"),
         t(103, 22, "6 mm", 2.0, hiza="middle"),
         '<line x1="100" y1="23" x2="106" y2="23" stroke="#555" stroke-width="0.25"/>',
         '<line x1="90" y1="19" x2="100" y2="19" stroke="#b23" stroke-width="0.35"/>'
         '<line x1="90" y1="17.5" x2="90" y2="20.5" stroke="#b23" stroke-width="0.35"/>'
         '<line x1="100" y1="17.5" x2="100" y2="20.5" stroke="#b23" stroke-width="0.35"/>',
         t(95, 16.5, "son 2,5 mm", 2.2, True, "#b23", "middle")]
    d = durum_al("K12", vurgu, bitti)
    sira, ust = [], []
    if d:
        for i in range(7):
            x = 90.8 + i * 1.3
            g.append(f'<line x1="{x:.2f}" y1="23.2" x2="{x + 0.7:.2f}" y2="31.8" stroke="#b87333" stroke-width="0.8"/>')
        g.append(kablo("M99,31.5 L103,33 L104,52 L104,58 L128,58", renk_of("K12"), d, 1.0))
        g.append(t(130, 58.9, "K12", 2.4, True))
        if d == "aktif":
            ust += [isaret(95, 37.5, 1), isaret(124, 54.5, 2)]
            sira.append("K12")
    g += [t(4, 42, "Bakır teller TEK KAT, üst üste binmeden sarılır.", 2.4),
          t(4, 46, "Kablo 6 mm aralıkta çubuk seviyesinde, plakaya", 2.4),
          t(4, 50, "yaslı arkaya çıkar. Delik açmak YOK.", 2.4)]
    return "".join(g + ust), sira


# ------------------------------------------------------------------------------------------ temel bilgi çizimleri
TAM = "width:100%;height:auto;display:block"


def temel_breadboard() -> str:
    g = [kutu(2, 9, 96, 34, "", "#f3f0e6", "#b9b39c", 2.5)]
    ys = (13, 16, 19, 22, 25, 30, 33, 36, 39, 42)
    for c in range(14):
        x = 8 + c * 6.2
        for y in ys:
            g.append(f'<rect x="{x - 0.8}" y="{y - 0.8}" width="1.6" height="1.6" fill="#fff" stroke="#a9a390" '
                     f'stroke-width="0.2"/>')
    g.append('<rect x="4" y="26.6" width="92" height="2" fill="#ddd7c4"/>')
    x = 8 + 3 * 6.2
    g.append(f'<rect x="{x - 1.8}" y="11" width="3.6" height="16" rx="1.6" fill="none" stroke="#1a9a4a" '
             f'stroke-width="0.9"/>')
    g.append(f'<rect x="{x + 6.2 * 5 - 1.8}" y="28.2" width="3.6" height="16" rx="1.6" fill="none" '
             f'stroke="#e08a00" stroke-width="0.9"/>')
    g.append(t(4, 6, "Dikine 5 delik İÇTEN BİRBİRİNE BAĞLI (yeşil).", 2.7, True, "#1a9a4a"))
    g.append(t(4, 49, "Kanalın altındaki 5 delik ayrı bir grup (turuncu).", 2.7, True, "#e08a00"))
    g.append(t(70, 28.3, "orta kanal", 2.3, True, "#555"))
    return svg(100, 51, "".join(g), TAM)


def temel_ray() -> str:
    g = [kutu(2, 2, 96, 20, "", "#f3f0e6", "#b9b39c", 2.5)]
    for y, c in ((8, MAVI_RAY), (15, KIRMIZI_RAY)):
        for k in range(14):
            if k % 6 != 5:
                g.append(f'<rect x="{8 + k * 6.2 - 0.8}" y="{y - 0.8}" width="1.6" height="1.6" fill="#fff" '
                         f'stroke="#a9a390" stroke-width="0.2"/>')
        g.append(f'<rect x="6" y="{y - 2}" width="86" height="4" rx="1.8" fill="none" stroke="{c}" '
                 f'stroke-width="0.8"/>')
    g.append(t(4.0, 9.0, "−", 2.6, True, MAVI_RAY))
    g.append(t(4.0, 16.0, "+", 2.6, True, KIRMIZI_RAY))
    g.append(t(50, 26.5, "Kenardaki uzun sıralar (ray) BOYDAN BOYA bağlı.", 2.7, True, "#151515", "middle"))
    return svg(100, 28, "".join(g), TAM)


def temel_soyma() -> str:
    g = ['<rect x="4" y="9" width="60" height="5" rx="2.5" fill="#e07a10" stroke="#151515" stroke-width="0.3"/>',
         '<path d="M64,10.2 L78,10.6 M64,11.5 L78,11.5 M64,12.8 L78,12.4" stroke="#c0c0c0" stroke-width="0.9"/>',
         '<line x1="64" y1="18" x2="78" y2="18" stroke="#b23" stroke-width="0.4"/>',
         '<line x1="64" y1="16.5" x2="64" y2="19.5" stroke="#b23" stroke-width="0.4"/>',
         '<line x1="78" y1="16.5" x2="78" y2="19.5" stroke="#b23" stroke-width="0.4"/>',
         t(71, 22.5, "5 mm", 2.8, True, "#b23", "middle"),
         t(4, 6, "1) Ucu 5 mm soy, telleri parmakla bük.", 2.7, True),
         '<rect x="4" y="31" width="60" height="5" rx="2.5" fill="#e07a10" stroke="#151515" stroke-width="0.3"/>',
         '<rect x="64" y="32.2" width="14" height="2.6" rx="1.2" fill="#bdbdbd" stroke="#555" stroke-width="0.3"/>',
         t(4, 28, "2) Havyayla az lehim sür (kalayla): uç tek parça olur.", 2.7, True),
         t(71, 41, "kalaylı uç", 2.6, True, "#555", "middle")]
    return svg(100, 43, "".join(g), TAM)


def temel_klemens() -> str:
    g = [_klemens(36, 8, False),
         '<path d="M4,12.5 L37,12.5" stroke="#e07a10" stroke-width="1.4"/>',
         '<path d="M36,12.5 L43,12.5" stroke="#bdbdbd" stroke-width="1.0"/>',
         t(4, 5, "Vidayı 2 tur gevşet → kalaylı ucu yuvaya sok → sık.", 2.6, True),
         t(4, 26, "Sonra kabloyu hafifçe çek: ÇIKMAMALI.", 2.7, True, "#0a6b2d"),
         t(4, 30.5, "Renkli yalıtım vidanın altına girmesin.", 2.5)]
    return svg(100, 32, "".join(g), TAM)


def temel_multimetre() -> str:
    g = [kutu(4, 4, 34, 46, "", "#f4c20d", "#151515", 3),
         '<rect x="8" y="8" width="26" height="9" rx="1" fill="#cfe3c8" stroke="#151515" stroke-width="0.3"/>',
         t(21, 14.6, "3.30", 5, True, "#151515", "middle"),
         '<circle cx="21" cy="33" r="8" fill="#333" stroke="#151515" stroke-width="0.3"/>',
         '<line x1="21" y1="33" x2="21" y2="26" stroke="#fff" stroke-width="1.2"/>']
    for ad, aci in (("V⎓", -90), ("Ω", -10), ("bip", 60), ("V~", -170)):
        r = math.radians(aci)
        g.append(t(21 + 12 * math.cos(r), 33 + 12 * math.sin(r) + 1, ad, 2.4, True, "#151515", "middle"))
    satir = (("V⎓ (20 V)", "Voltaj: adaptör, 5 V, 3,3 V ölçümü"), ("Ω (200)", "Direnç: 22 Ω, tel"),
             ("bip (•)))", "Bağlantı var mı? Ötüyorsa bağlı."), ("Problar", "Kırmızı: + uca, siyah: − (GND) uca"))
    for i, (a, b) in enumerate(satir):
        g.append(t(43, 11 + i * 10, a, 2.9, True))
        g.append(t(43, 15.2 + i * 10, b, 2.6))
    return svg(100, 52, "".join(g), TAM)
