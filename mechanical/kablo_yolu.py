"""Kablo geometrisi (statik dinlenme pozu: theta = 0, phi = 0, r_b = 200): 3B yol + daire profil susurme.

Kullanim: python kablo_yolu.py   (SolidWorks'e dokunmaz; yalniz CadQuery)
Cikti (git'e girmez): out/gorsel/kablo/K##_ad.step, kablo_listesi.json, KABLO_LEJANT.md, kablo_lejant.png.

Kablolar eklenecekler() ve HAREKET dosyalarina GIRMEZ (bilinmeyen ad -> grup 02 + govde_esle hatasi).
Koordinat: taban cercevesi, mm, taban ustu z = 0. Renkler docs/mekanik/kablolama.md paragraf 4.
Kirisa bagli uclar kiris egilince takip ETMEZ (statik poz); kablolar kirisa dik 30 mm yaylarla
(paragraf 6.3) ve >= 30 mm yay payi ile yonlendirildi. Pin siralari, kablo cikislari, kutuplar,
klemens girisleri VARSAYIMDIR (PIN sozlugu): kartlari eline alinca kumpas/multimetre ile kontrol et.
"""

import functools
import math
import os
import sys
from dataclasses import dataclass

import cadquery as cq

import gorsel_montaj as G
import params as P
from montaj import kiris_grubu, kiris_yerlestir, sabit_grup
from parcalar.uc import U1

OUT_KABLO = os.path.join(G.OUT_DIR, "kablo")
R_B_STATIK = 200.0
DOGRULANMADI = "DOGRULANMADI"
R_ABS_MIN = 8.0            # bukum yaricapi hedefi: max(5 x cap, R_ABS_MIN)
ADIM = 2.54                # breadboard / baslik adimi
ADS_SATIR_N = 4            # ADS basliginin ic tarafindaki bos delik sayisi (ESP karti ADS'nin ustunde degil): 11.43, 8.89, 6.35, 3.81
YAY_PAYI_MIN = 30.0        # kirisa bagli uc icin yol - uc mesafesi (+-43 mm oynar)
SLOT_ADIM = 2.0            # demet icinde kablo merkezleri araligi (cap 1.2 + 0.8 pay); demet Ø <= KABLO_ICI_D (8) siniri
# servo / algilama demetleri: < 8 mm yakinlikta paralel giden toplam uzunluk siniri (mm). Kalan yakin paralel
# kisim breadboard'a inen dusey giris dikmeleri (komsu delikler 2.54 arayla); onlar olcume katilmaz
AYRI_DEMET_MESAFE, PARALEL_ESIK = 8.0, 30.0   # 30: G2a / G2b cikislari 20 mm arayla, ESP onunde K06 / K08 ~16-20 mm paralel (spec 3)
DIK_ACI_COS = 0.17         # servo x algilama kesisimi: |cos| < 0.17 (>= ~80 derece)
KESISIM_PAY = 3.0          # r1 + r2 + pay icinde yaklasan segmentler 'kesisiyor' sayilir
VERT = 4.0                 # kopru sonu dusey kisim (breadboard ustunden)
ADAPTOR_Y = -(P.TABAN_G / 2.0 + 15.0)   # adaptor kesik ucu: taban disinda (-y), etiketli
PC_Y = P.TABAN_G / 2.0 + 25.0           # USB-PC kesik ucu (+y), etiketli

# --------------------------------------------------------------------- RENK (tek yer)
# ad: (aciklama, RGB 0-1, p2m onerisi (SolidWorks malzeme yolu, plastic/... koke gore) ya da None)
SAT = "plastic/satin finish/"
KABLO_RENK = {
    "kirmizi": ("kirmizi", (0.80, 0.05, 0.05), SAT + "red satin finish plastic.p2m"),
    "siyah": ("siyah", (0.05, 0.05, 0.05), SAT + "black satin finish plastic.p2m"),
    "beyaz": ("beyaz", (0.95, 0.95, 0.95), SAT + "white satin finish plastic.p2m"),
    "yesil": ("yesil", (0.05, 0.60, 0.15), SAT + "green satin finish plastic.p2m"),
    "mavi": ("mavi", (0.10, 0.30, 0.85), SAT + "blue satin finish plastic.p2m"),
    "sari": ("sari", (0.95, 0.85, 0.05), SAT + "yellow satin finish plastic.p2m"),
    "gri": ("gri", (0.55, 0.55, 0.58), SAT + "light grey satin finish plastic.p2m"),
    "koyu_gri": ("koyu gri", (0.20, 0.20, 0.22), SAT + "dark grey satin finish plastic.p2m"),
    "turuncu": ("turuncu", (1.00, 0.50, 0.00), None),   # kutuphanede yok: duz RGB
    "mor": ("mor", (0.55, 0.20, 0.70), None),
    "pembe": ("pembe", (1.00, 0.45, 0.70), None),
}

# ----------------------------------------------------------------- PIN (tek sozluk)
PIN = {
    "ESP_ust": {"sira": ("5V", "CMD", "SD3", "SD2", "13", "GND", "12", "14", "27", "26", "25", "33",
                         "32", "35", "34", "VN", "VP", "EN", "3V3"), "durum": DOGRULANMADI},   # +y sirasi, USB'den
    "ESP_alt": {"sira": ("CLK", "SD0", "SD1", "15", "2", "0", "4", "16", "17", "5", "18", "19", "GND",
                         "21", "RX", "TX", "22", "23", "GND"), "durum": DOGRULANMADI},         # -y sirasi
    "ADS": {"sira": ("VDD", "GND", "SCL", "SDA", "ADDR", "ALRT", "A0", "A1", "A2", "A3"),
            "durum": DOGRULANMADI},                                                             # baslik x boyunca, -x'ten +x'e
    "TOF": {"sira": ("VIN", "GND", "SCL", "SDA"), "durum": DOGRULANMADI},                       # CJMCU-530 4 ped, y artan (pencereden bakana soldan saga)
    "SERVO": {"sira": {"GND": -1, "V+": 0, "sinyal": 1}, "durum": DOGRULANMADI},                # x yonunde
    "KOND": {"sira": {"+": 1, "-": -1}, "durum": DOGRULANMADI},                                 # +x bacak degil +y bacak (+)
    "KLEMENS": {"sira": {"tel": 1, "22ohm": -1}, "durum": DOGRULANMADI},                        # y yonunde
    # XH-M401 klemens blogu (xh_m401_klemens): IN -y yuzunde (adaptor 12 V), OUT +x yuzunde (5 V); kaynakta yok: OLCULECEK
    # (params.OLCULECEK XH_KLEMENS). IN: +, - x yonunde 5.08 arayla; OUT: -, + y yonunde (OUT+ = +y)
    "XH": {"IN": ("+", "-"), "OUT": ("-", "+"), "adim": 2 * ADIM, "durum": DOGRULANMADI},
}
XH_TERM_Z_PAY = 3.6        # klemens ust yuzunden tel girisi (OLCULECEK); XH plakasi ustunden >= 1.5 mm gecmesi icin ust yari


def _bbox(w):
    return cq.Compound.makeCompound(w.vals()).BoundingBox()


def _sira(tablo, ad, kacinci=0):
    return [i for i, a in enumerate(PIN[tablo]["sira"]) if a == ad][kacinci]


def uc_noktalari(r_b=R_B_STATIK):
    """Tum kablo ucu / delik noktalari {ad: (x, y, z)} (taban cercevesi, theta = 0)."""
    esp = G.esp_takimi()
    ust = _bbox(esp["breadboard"][0]).zmax
    bas, kart = _bbox(esp["esp32_basliklar"][0]), _bbox(esp["esp32_kart"][0])
    ads_k, ads_b = _bbox(esp["ads1115_kart"][0]), _bbox(esp["ads1115_baslik"][0])
    usb = _bbox(esp["esp32_USB"][0])
    n = {"bb_ust": (0.0, 0.0, ust)}
    xs = lambda i: bas.xmin + ADIM / 2.0 + i * ADIM
    y_ust, y_alt = bas.ymax - ADIM / 2.0, bas.ymin + ADIM / 2.0
    for k in range(4):                   # ayni seritteki ardisik delikler (disariya dogru)
        n[f"3V3_{k}"] = (xs(_sira("ESP_ust", "3V3")), y_ust + ADIM * (1 + k), ust)
        n[f"GND_ust_{k}"] = (xs(_sira("ESP_ust", "GND")), y_ust + ADIM * (1 + k), ust)
        for ad, gpio in (("GPIO18", "18"), ("GPIO19", "19"), ("GPIO21", "21"), ("GPIO22", "22")):
            n[f"{ad}_{k}"] = (xs(_sira("ESP_alt", gpio)), y_alt - ADIM * (1 + k), ust)
        n[f"GND_alt_{k}"] = (xs(_sira("ESP_alt", "GND")), y_alt - ADIM * (1 + k), ust)
        n[f"GND_alt2_{k}"] = (xs(_sira("ESP_alt", "GND", 1)), y_alt - ADIM * (1 + k), ust)
    for j, ad in enumerate(PIN["ADS"]["sira"]):   # ADS baslik x boyunca: kablo, ayni sutunda baslik satirinin ic komsu deligine
        for r in range(ADS_SATIR_N):          # ayni sutun = ayni net: ADS pini dagitim baradir (ESP pini basina tek bos delik)
            n[f"ADS_{ad}_{r}"] = (ads_b.xmin + ADIM / 2.0 + j * ADIM, ads_b.ymin - ADIM / 2.0 - r * ADIM, ust)
        n[f"ADS_{ad}"] = n[f"ADS_{ad}_0"]
    n.update(_tof_klemens_noktalari())
    n.update(_xh_noktalari())
    n["USB"] = (usb.xmin, (usb.ymin + usb.ymax) / 2.0, (usb.zmin + usb.zmax) / 2.0)
    n["PC"] = (n["USB"][0] - 24.0, PC_Y, n["USB"][2])
    n.update(_servo_kond_noktalari(r_b))
    return n


def _tof_klemens_noktalari():
    n = {}
    t = _bbox(kiris_yerlestir(G.tof_vl53l0x()["tof_VL53L0X_baslik"][0], 0.0))
    for k, ad in enumerate(PIN["TOF"]["sira"]):
        n[f"TOF_{ad}"] = (t.xmin, t.ymin + 0.6 + k * ADIM, (t.zmin + t.zmax) / 2.0)   # ped: y yonunde sira (+y = saga)
    kl = G.klemens()
    for isaret, yon in ((1, kl), (-1, kl.mirror("YZ"))):
        b = _bbox(kiris_yerlestir(yon, 0.0))
        x = b.xmax if isaret > 0 else b.xmin
        ym, zm = (b.ymin + b.ymax) / 2.0, (b.zmin + b.zmax) / 2.0
        for ad, s in PIN["KLEMENS"]["sira"].items():
            n[f"KL{'+' if isaret > 0 else '-'}_{ad}"] = (x, ym + s * ADIM, zm)
    c = _bbox(kiris_yerlestir(kiris_grubu()["cubuk"], 0.0))
    n["CUBUK_arti"] = (U1, (c.ymin + c.ymax) / 2.0, (c.zmin + c.zmax) / 2.0)   # blok dis yuzu
    return n


def _xh_noktalari():
    """XH-M401 klemens uclari (VARSAYIM, bkz. PIN['XH']): IN -y yuzunde, OUT +x yuzunde."""
    k = _bbox(G.xh_m401()["xh_m401_klemens"][0])
    xm, ym, z = (k.xmin + k.xmax) / 2.0, (k.ymin + k.ymax) / 2.0, k.zmax - XH_TERM_Z_PAY
    a = PIN["XH"]["adim"]
    n = {}
    for i, ad in enumerate(PIN["XH"]["IN"]):
        n[f"XH_IN_{ad}"] = (xm - 1.5 * a + i * a, k.ymin, z)
    for i, ad in enumerate(PIN["XH"]["OUT"]):
        n[f"XH_OUT_{ad}"] = (k.xmax, ym + (i - 0.5) * a, z)
    return n


def _servo_kond_noktalari(r_b):
    xe, y0, ze = G.servo_kablo_cikisi(r_b)
    kx, ky = G.kondansator_konumu(r_b)
    n = {}
    for ad, s in PIN["SERVO"]["sira"].items():
        n[f"SERVO_{ad}"] = (xe + s * G.SERVO_KABLO_ADIM, y0, ze)
    for ad, s in PIN["KOND"]["sira"].items():
        n[f"KOND_{ad}"] = (kx, ky + s * G.KOND_BACAK_ARALIK / 2.0, G.KOND_LEHIM_Z)
    return n


# ------------------------------------------------------------------- yuvarlama
def _fark(a, b):
    return tuple(p - q for p, q in zip(a, b))


def _norm(v):
    return math.sqrt(sum(c * c for c in v))


def _birim(v):
    d = _norm(v)
    return tuple(c / d for c in v)


def yuvarlat(noktalar, hedef, cap):
    """Koseli yolu cizgi + yay parcalarina cevirir. hedef: tek R ya da kose basina R listesi.
    Segment kisaysa R kuculur; 5 x cap altina inecekse ValueError (sessiz kuculme yok).
    Doner: (parcalar, gercek_yaricaplar). Parca: ("L", p0, p1) | ("A", p0, pm, p1, R, aci)."""
    p = [tuple(map(float, q)) for q in noktalar]
    n = len(p) - 2
    hedefler = list(hedef) if isinstance(hedef, (list, tuple)) else [hedef] * n
    yon = [_birim(_fark(p[i + 1], p[i])) for i in range(len(p) - 1)]
    boy = [_norm(_fark(p[i + 1], p[i])) for i in range(len(p) - 1)]
    aci = [math.acos(max(-1.0, min(1.0, sum(a * b for a, b in zip(yon[i], yon[i + 1])))))
           for i in range(n)]
    t = [hedefler[i] * math.tan(aci[i] / 2.0) if aci[i] > 1e-6 else 0.0 for i in range(n)]
    for s in range(len(boy)):                         # segment basina iki uc teget uzunlugu toplami <= boy
        kose = [i for i in (s - 1, s) if 0 <= i < n]
        top = sum(t[i] for i in kose)
        if top > boy[s]:
            f = boy[s] / top
            for i in kose:
                t[i] *= f
    r_gercek = [t[i] / math.tan(aci[i] / 2.0) if aci[i] > 1e-6 else 0.0 for i in range(n)]
    for i, r in enumerate(r_gercek):
        if aci[i] > 1e-6 and r < 5.0 * cap - 1e-6:
            raise ValueError(f"kose {i + 1}: R = {r:.2f} < 5 x cap ({5.0 * cap:.2f}), yol cok kisa")
    return _parcala(p, yon, t, aci, r_gercek), [r for i, r in enumerate(r_gercek) if aci[i] > 1e-6]


def _parcala(p, yon, t, aci, r):
    """Parca: ("L", p0, p1, teget0) | ("A", p0, pmerkezlik, p1, R, aci, teget0)."""
    parcalar, onceki, yon_o = [], p[0], yon[0]
    for i in range(len(p) - 2):
        if aci[i] <= 1e-6:
            continue
        a = tuple(q - t[i] * d for q, d in zip(p[i + 1], yon[i]))
        b = tuple(q + t[i] * d for q, d in zip(p[i + 1], yon[i + 1]))
        if _norm(_fark(a, onceki)) > 1e-9:
            parcalar.append(("L", onceki, a, yon[i]))
        dik = _birim(tuple(d1 - (sum(x * y for x, y in zip(yon[i + 1], yon[i]))) * d0
                           for d0, d1 in zip(yon[i], yon[i + 1])))     # donus tarafina dik birim
        merkez = tuple(q + r[i] * m for q, m in zip(a, dik))
        orta = _birim(tuple((q - c) + (w - c) for q, w, c in zip(a, b, merkez)))
        pm = tuple(c + r[i] * m for c, m in zip(merkez, orta))
        parcalar.append(("A", a, pm, b, r[i], aci[i], yon[i]))
        onceki = b
    parcalar.append(("L", onceki, p[-1], yon[-1]))
    return parcalar


def parca_uzunlugu(parca):
    if parca[0] == "L":
        return _norm(_fark(parca[2], parca[1]))
    if parca[0] == "S":
        return sum(_norm(_fark(b, a)) for a, b in zip(parca[3], parca[3][1:]))
    return parca[4] * parca[5]


# ---------------------------------------------------------------------- kablo
@dataclass(frozen=True)
class Kablo:
    no: str
    ad: str
    renk: str
    cap: float
    grup: str                  # servo | algi | usb
    demet: str                 # mentese | ""
    noktalar: tuple            # kose noktalari (yuvarlama oncesi)
    yaricaplar: tuple          # yuvarlamadan cikan gercek bukum yaricaplari
    parcalar: tuple
    uzunluk: float
    baglanti: tuple            # uclarin bagli oldugu parca adlari (modelde olanlar)
    kirisa_bagli: bool
    uclar: tuple               # (uc A aciklamasi, uc B aciklamasi)
    kanal: tuple = ()          # yolun icinden gectigi tutucu / kanal / gromet parcalari (kanal payi esigi: KANAL_PAYI)
    ayrilma: int = -1          # noktalar[ayrilma]: son klips halkasi cikisi (kirisla donen kismin sonu); -1: yay yok
    yay: tuple = ()            # (grup, dy, dz): iniş yayi (kubik Hermite) parametreleri (kablo_rota.yay_egrisi)


def _kablo(no, ad, renk, cap, grup, noktalar, hedef, baglanti, uclar, demet="", kiris=False, kanal=()):
    parcalar, radii = yuvarlat(noktalar, hedef, cap)
    boy = sum(parca_uzunlugu(q) for q in parcalar)
    return Kablo(no, ad, renk, cap, grup, demet, tuple(tuple(map(float, q)) for q in noktalar),
                 tuple(radii), tuple(parcalar), boy, tuple(baglanti), kiris, uclar, tuple(kanal))


def _kablo_yayli(no, ad, renk, cap, grup, on, on_hedef, yay_ornek, yay_bilgi, arka, arka_hedef, baglanti, uclar,
                 demet="", kanal=()):
    """Kirisla donen on kisim (son klips halkasi cikisina kadar) + serbest inis yayi (spline, kablo_rota.yay_egrisi) +
    sabit arka kisim (dikme kanali P1'den baslar). yay_ornek: theta = 0 yay ornekleri (P0 .. P1)."""
    p_on, r_on = yuvarlat(on, on_hedef, cap)
    p_arka, r_arka = yuvarlat(arka, arka_hedef, cap)
    t0 = _birim(_fark(on[-1], on[-2]))
    yay = ("S", tuple(yay_ornek[0]), tuple(yay_ornek[-1]), tuple(tuple(q) for q in yay_ornek), t0)
    parcalar = tuple(p_on) + (yay,) + tuple(p_arka)
    boy = sum(parca_uzunlugu(q) for q in parcalar)
    nok = tuple(tuple(map(float, q)) for q in list(on) + list(arka))
    return Kablo(no, ad, renk, cap, grup, demet, nok, tuple(r_on + r_arka), parcalar, boy, tuple(baglanti), True,
                 uclar, tuple(kanal), len(on) - 1, tuple(yay_bilgi))


def _tel(parca):
    if parca[0] == "L":
        return cq.Edge.makeLine(cq.Vector(*parca[1]), cq.Vector(*parca[2]))
    if parca[0] == "S":
        o = list(parca[3])
        seyrek = o[::2] + ([o[-1]] if (len(o) - 1) % 2 else [])   # 61 noktali spline susurmede bozuluyordu (K10)
        return cq.Edge.makeSpline([cq.Vector(*q) for q in seyrek])
    return cq.Edge.makeThreePointArc(cq.Vector(*parca[1]), cq.Vector(*parca[2]), cq.Vector(*parca[3]))


def _profil(parca, r):
    return cq.Wire.makeCircle(r, cq.Vector(*parca[1]), cq.Vector(*parca[-1]))


def _yay_merkez(p0, pm, p1):
    """Uc nokta (p0, pm, p1) dairesinin merkezi."""
    a, b, c = (cq.Vector(*q) for q in (p0, pm, p1))
    ab, ac = b - a, c - a
    n = ab.cross(ac)
    m = a + (ac * (ab.dot(ab)) - ab * (ac.dot(ac))).cross(n) * (1.0 / (2.0 * n.dot(n)))
    return (m.x, m.y, m.z)


def ornekle(parca, adim=1.0):
    """Parcanin merkez cizgisi ornekleri (baslangic dahil, bitis dahil)."""
    if parca[0] == "S":
        return [tuple(q) for q in parca[3]]
    p0 = parca[1]
    if parca[0] == "L":
        p1 = parca[2]
        n = max(1, int(math.ceil(_norm(_fark(p1, p0)) / adim)))
        return [tuple(a + (b - a) * i / n for a, b in zip(p0, p1)) for i in range(n + 1)]
    pm, p1 = parca[2], parca[3]
    m = _yay_merkez(p0, pm, p1)
    r0, r1, rm = _fark(p0, m), _fark(p1, m), _fark(pm, m)
    n = max(2, int(math.ceil(parca[4] * parca[5] / adim)))
    ang = parca[5]
    e1 = _birim(r0)
    ek = tuple(b - sum(x * y for x, y in zip(rm, e1)) * a for a, b in zip(e1, rm))
    e2 = _birim(ek)
    # p0'dan p1'e donus yonu: pm tarafindan
    rad = parca[4]
    return [tuple(mc + rad * (math.cos(ang * i / n) * a + math.sin(ang * i / n) * b)
                  for mc, a, b in zip(m, e1, e2)) for i in range(n + 1)]


def kablo_ornekleri(k, adim=1.0):
    """Kablonun tum merkez cizgisi ornekleri."""
    out = []
    for q in k.parcalar:
        out += ornekle(q, adim)
    return out


def kablo_uret(k):
    """Daire profili yol boyunca susurur (tek solid). Susurme basarisiz olursa parca parca + birlestirme."""
    r = k.cap / 2.0
    try:
        yol = cq.Wire.assembleEdges([_tel(q) for q in k.parcalar])
        s = cq.Solid.sweep(_profil(k.parcalar[0], r), [], yol, True, False, None, "right")
        if s.isValid() and len(s.Solids()) == 1:
            return s
        raise RuntimeError("susurme gecersiz")
    except Exception as e:                        # noqa: BLE001 - yedek yol, sonucu logla
        print(f"UYARI {k.no} {k.ad}: susurme basarisiz ({e}); parca parca yedegi", file=sys.stderr)
        return _yedek(k, r)


def _yedek(k, r):
    s = None
    for q in k.parcalar:
        if q[0] == "L":
            a, b = cq.Vector(*q[1]), cq.Vector(*q[2])
            g = cq.Solid.makeCylinder(r, (b - a).Length, a, (b - a).normalized())
        else:
            g = cq.Solid.sweep(_profil(q, r), [], cq.Wire.assembleEdges([_tel(q)]), True, False, None,
                               "right")
        s = g if s is None else s.fuse(g)
    s = s.clean()
    if len(s.Solids()) != 1:
        raise RuntimeError(f"{k.no}: yedek de tek solid degil")
    return s.Solids()[0]


# ------------------------------------------------------------ demet / olcumler
# Mentese demeti: kiris -y yan klipsleri (KY-/KY+) -> inis yayi (YAY-/YAY+) -> dikme kanali D1. Halka ekseni ve D1 ekseni
# params'tan (KABLO_YAN_Y / KABLO_YAN_W, DIKME_KANAL); halka_ekseni()/ESKI_HALKA kaldirildi (S2).
KANAL_PAYI = 0.2           # kablo ile KENDI tutucusu / kanali / gromet duvari arasi en az bosluk (mm)
YAY_PAY = 0.2              # inis yayi kablo-kablo (ayni demet) en az yuzey bosluğu


def halka_ekseni_kiris():
    """Kiris yan klips halkasi ekseni (taban cercevesi, theta = 0): (y, z); eksen x yonunde."""
    return -(P.KABLO_YAN_YUZ + P.KABLO_YAN_Y), P.H + P.KABLO_YAN_W


def d1_ekseni():
    """Dikme kanali ekseni (x, y); eksen z yonunde."""
    return P.DIKME_KANAL


def halka_kesiti(k):
    """Mentese kablosunun D1 kanalina girdigi nokta (inis yayi sonu P1) merkezi (x, y)."""
    p1 = k.noktalar[k.ayrilma + 1]
    return p1[0], p1[1]


def bundle_d(kablolar):
    """Mentese demetinin D1 kanalindaki (kanal ekseni civari) kesit capi: eksene gore en uzak kablo kenari x 2."""
    cx, cy = d1_ekseni()
    ucuk = [math.hypot(x - cx, y - cy) + k.cap / 2.0 for k in kablolar if k.demet == "mentese"
            for x, y in [halka_kesiti(k)]]
    if not ucuk:
        raise ValueError("mentese demeti bos")
    return 2.0 * max(ucuk)


@functools.lru_cache(maxsize=1)
def _bb_z():
    """Breadboard (alt, ust) z."""
    b = _bbox(G.esp_takimi()["breadboard"][0])
    return b.zmin, b.zmax


def yay_parcasi(k):
    return next(q for q in k.parcalar if q[0] == "S")


def yay_payi(k):
    """Inis yayi boyu - kiris limit acilarinda (kablo_rota.THETA_SUPURME) en uzun P0(theta) - P1 kordu: yay kordu asmadan
    verebilecegi pay (mm). Test: >= (YAY_L_ORAN - 1) x kord (spec: L0 >= 1.05 x kord)."""
    import kablo_rota as R
    return parca_uzunlugu(yay_parcasi(k)) - max(R.yay_kordu(k, t) for t in R.THETA_SUPURME)


def theta_kenarlar(k, theta_deg):
    """theta'da kablo yolu (cq.Edge listesi): ayrilmadan onceki parcalar kiris ile doner (kiris_yerlestir), yay yeniden
    hesaplanir (kablo_rota.yay_egrisi, uzunluk sabit), arka kisim sabit. Yalniz dogrulama icin (SolidWorks statik)."""
    from kablo_rota import yay_ornekleri
    ed, yay_gecti = [], False
    for q in k.parcalar:
        if q[0] == "S":
            ed.append(cq.Edge.makeSpline([cq.Vector(*p) for p in yay_ornekleri(k, theta_deg)]))
            yay_gecti = True
            continue
        e = _tel(q)
        ed.append(e if yay_gecti else e.rotate(cq.Vector(0, 0, P.H), cq.Vector(0, 1, P.H), -theta_deg))
    return ed


def _segmentler(k, dikme_haric):
    """Ham yolun (a, b, birim yon) segmentleri; dikme_haric: breadboard ustune inen dusey giris dikmeleri atlanir."""
    ust, cikti = _bb_z()[1], []
    for a, b in zip(k.noktalar, k.noktalar[1:]):
        d = _norm(_fark(b, a))
        if d < 1e-9:
            continue
        u = _birim(_fark(b, a))
        if dikme_haric and abs(u[2]) > 0.99 and min(a[2], b[2]) <= ust + 1e-6:
            continue
        cikti.append((a, b, u))
    return cikti


def _nokta_segment(p, a, b):
    ab = _fark(b, a)
    t = max(0.0, min(1.0, sum(x * y for x, y in zip(_fark(p, a), ab)) / sum(x * x for x in ab)))
    return _norm(_fark(p, tuple(q + t * d for q, d in zip(a, ab))))


def _segment_mesafe(s1, s2, adim=2.0):
    """Iki segment arasi en kisa mesafe (ornekleme, adim mm)."""
    (a, b, _), (c, d, _) = s1, s2
    n = max(2, int(_norm(_fark(b, a)) / adim))
    return min(_nokta_segment(tuple(q + (r - q) * i / n for q, r in zip(a, b)), c, d) for i in range(n + 1))


def paralel_yakin_uzunluk(grup_a, grup_b, uzak):
    """A grubu kablolarinin, B grubundan < uzak mesafede VE ona paralel (|cos| > 0.9) gittigi toplam uzunluk (mm);
    breadboard giris dikmeleri sayilmaz."""
    adim, toplam = 5.0, 0.0
    for ka in grup_a:
        for a, b, ua in _segmentler(ka, True):
            n = int(_norm(_fark(b, a)) / adim) + 1
            for i in range(n):
                p = tuple(q + (r - q) * i / n for q, r in zip(a, b))
                if any(abs(sum(x * y for x, y in zip(ua, ub))) > 0.9 and _nokta_segment(p, c, d) < uzak
                       for kb in grup_b for c, d, ub in _segmentler(kb, True)):
                    toplam += _norm(_fark(b, a)) / n
    return toplam


def egik_kesisimler(grup_a, grup_b):
    """Birbirine r1 + r2 + KESISIM_PAY icinde yaklasan, paralel olmayan ama dik de olmayan segment ciftleri:
    [(ad_a, ad_b, |cos|)]. Servo ve algilama demetleri 90 derece kesmeli (kablolama.md 6.1)."""
    hatalar = []
    for ka in grup_a:
        for kb in grup_b:
            for sa in _segmentler(ka, False):
                for sb in _segmentler(kb, False):
                    cos = abs(sum(x * y for x, y in zip(sa[2], sb[2])))
                    if DIK_ACI_COS <= cos <= 0.9 and _segment_mesafe(sa, sb) < (ka.cap + kb.cap) / 2.0 + KESISIM_PAY:
                        hatalar.append((ka.ad, kb.ad, round(cos, 2)))
    return hatalar


def kablolar(r_b=R_B_STATIK):
    """Tum kablolar (K01..K19 + K21/K22; K20 XSHUT yok, CJMCU-530 4 pinli)."""
    from kablo_rota import kablolari_uret
    return kablolari_uret(r_b)


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    ks = kablolar(R_B_STATIK)
    import kablo_cikti
    ozet = kablo_cikti.yaz(ks, OUT_KABLO, bundle_d(ks))
    print(f"{len(ks)} kablo, toplam {sum(k.uzunluk for k in ks) / 1000.0:.2f} m, mentese demeti Ø{bundle_d(ks):.1f} mm "
          f"(halka ic Ø{P.KABLO_ICI_D:g})")
    print(OUT_KABLO, ozet)


if __name__ == "__main__":
    main()
