"""Ray tasiyici kesiti: bilye - plastik bosluk taramasi (saf matematik, CadQuery gerektirmez).

Kural: bilye YALNIZ cubuga ve tele degmeli; tasiyici plastigine hicbir konumda (baski toleransi dahil) degmemeli.
Tolerans modeli: cubuk V yatakta oturur -> cubuk konumu = V yatagin kaymasi (dv); tel sirt yuzune oturur ->
tel konumu = sirt kaymasi (dr). Bilye merkezi cubuk + tel teget cozumudur (params.bilye_merkezi).
Tel, sirt yuzu uzerinde nominal noktadan +-SIRT_KAYMA (yuz boyunca) kayabilir (bilye iter, tel sirt yuzunde serbest).
"""

import itertools
import math

import params as P
from parcalar import ray as R

TOL = 0.3                          # baski konumu toleransi (mm), her eksende +-
TEL_CAPLARI = (0.30, 0.32, 0.35)
SIRT_KAYMA = (-0.2, 0.0, 0.3)      # telin sirt yuzu boyunca nominal noktadan kaymasi (mm; dis kenar -0.22, ic kenar +0.8)
ESIK = 0.28                        # tarama en dusuk bilye - plastik bosluk (mm); fizik siniri tel capi (0.30-0.35)


def nokta_poligon_mesafe(p, poly):
    """p noktasinin cokgen kenarlarina en kisa mesafesi (cokgen disi kabul)."""
    en = 1e9
    for i, a in enumerate(poly):
        b = poly[(i + 1) % len(poly)]
        dy, dw = b[0] - a[0], b[1] - a[1]
        h = dy * dy + dw * dw
        t = 0.0 if h == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dy + (p[1] - a[1]) * dw) / h))
        en = min(en, math.hypot(p[0] - a[0] - t * dy, p[1] - a[1] - t * dw))
    return en


def ic_mi(p, poly):
    c = False
    for i, a in enumerate(poly):
        b = poly[(i + 1) % len(poly)]
        if (a[1] > p[1]) != (b[1] > p[1]) and p[0] < a[0] + (p[1] - a[1]) * (b[0] - a[0]) / (b[1] - a[1]):
            c = not c
    return c


def vaka(dv, dr, d, s, br=P.BILYE_R):
    """Tek tolerans kosesi: (bilye merkezi, plastik bosluk, tel merkezi, cubuk merkezi)."""
    q, t, n = R.sirt_geometrisi()
    r = d / 2.0
    tel = (q[0] + dr[0] + s * t[0] + r * n[0], q[1] + dr[1] + s * t[1] + r * n[1], r)
    cubuk = (P.RAY_ARALIK / 2.0 + dv[0], P.CUBUK_EKSEN_W + dv[1], P.CUBUK_D / 2.0)
    c = P.bilye_merkezi(cubuk, tel, br)
    poly = R.kesit(dv, dr)
    mes = nokta_poligon_mesafe(c, poly)
    bos = -mes if ic_mi(c, poly) else mes
    return c, bos - br, tel, cubuk


def kaymalar():
    return [(0.0, 0.0)] + [k for k in itertools.product((-TOL, 0.0, TOL), repeat=2) if k != (0.0, 0.0)]


def tarama():
    """Tum koseler. Dondurur dict: nominal, en_kotu (bosluk, aciklama), merkez_w (min, max), merkez_y (min, max)."""
    nom = vaka((0.0, 0.0), (0.0, 0.0), P.TEL_D, 0.0)
    en = (9.0, "")
    wmin, wmax, ymin, ymax = 99.0, -99.0, 99.0, -99.0
    for dv in kaymalar():
        for dr in kaymalar():
            for d in TEL_CAPLARI:
                for s in SIRT_KAYMA:
                    c, bos, _, _ = vaka(dv, dr, d, s)
                    wmin, wmax = min(wmin, c[1]), max(wmax, c[1])
                    ymin, ymax = min(ymin, c[0]), max(ymax, c[0])
                    if bos < en[0]:
                        en = (bos, f"V{dv} sirt{dr} d{d:.2f} s{s:+.1f}")
    return {"nominal": nom[1], "en_kotu": en, "merkez_w": (wmin, wmax), "merkez_y": (ymin, ymax),
            "merkez_nominal": nom[0]}


def kutu_mesafe(p, k):
    """3B nokta - eksen hizali kutu mesafesi; k = (x0, x1, y0, y1, z0, z1)."""
    d = [max(k[0] - p[0], 0.0, p[0] - k[1]), max(k[2] - p[1], 0.0, p[1] - k[3]), max(k[4] - p[2], 0.0, p[2] - k[5])]
    return math.sqrt(sum(x * x for x in d))


def durdurucu_bosluk(merkez_u=P.BILYE_YAZILIM_SINIRI, u_pay=0.3):
    """Tel durdurucu duvari ile bilye (merkez u = merkez_u + u_pay, yani yazilim siniri + 0.3) arasi en kucuk bosluk;
    tum tolerans koseleri (duvar tasiyiciyla birlikte kayar: dr)."""
    k = R.durdurucu_kutu()
    en = 9.0
    for dv, dr in itertools.product(kaymalar(), kaymalar()):
        for d in TEL_CAPLARI:
            c, _, _, _ = vaka(dv, dr, d, 0.0)
            kk = (k[0], k[1], k[2] + dr[0], k[3] + dr[0], k[4], k[5] + dr[1])
            en = min(en, kutu_mesafe((merkez_u + u_pay, c[0], c[1]), kk) - P.BILYE_R)
    return en


if __name__ == "__main__":
    t = tarama()
    print(t)
    print("durdurucu", durdurucu_bosluk())
