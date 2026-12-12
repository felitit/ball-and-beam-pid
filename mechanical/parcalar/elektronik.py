"""(h) ESP32 + breadboard plakasi, XH-M401 plakasi (taban uzerinde) ve kablo tutucu.

Breadboard 164 x 55.7 x 8.5 ve XH-M401 61 x 41 x 27 VIDASIZ tutulur (arka yapiskan / kablo bagi);
plakalar tabana yalniz ahsap vidasi 4x14 ile baglanir. Kablo capi YAKLASIKTIR (params.py OLCULECEK).
"""

import cadquery as cq

import params as P
from yardimci import kutu, sil_y, sil_z

AYAK_YARI = 8.0   # ayak merkezinin breadboard kenarindan icerisi (>= ESP_AYAK_D / 2)


def _bb_ayaklari():
    """Breadboard altindaki 6 dolu ayak merkezleri (x: uc + orta, y: iki yan), plaka cercevesinde."""
    lx, ly, _ = P.ESP_PLAKA
    x0, x1 = P.ESP_PLAKA_PAY_X + AYAK_YARI, lx - P.ESP_PLAKA_PAY_X - AYAK_YARI
    y0, y1 = P.ESP_PLAKA_PAY_Y + AYAK_YARI, ly - P.ESP_PLAKA_PAY_Y - AYAK_YARI
    return [(x, y) for x in (x0, (x0 + x1) / 2.0, x1) for y in (y0, y1)]


def esp_plaka():
    """Taban cercevesinde, sol alt kose (0, 0): plaka (breadboard + 2 x 9 / 2 x 3.5) + 6 dolu ayak +
    4 kose ahsap vidasi deligi (breadboard disinda) + kablo bagi yuvalari. ESP/breadboard vidasi YOK."""
    lx, ly, t = P.ESP_PLAKA
    s = kutu(0, lx, 0, ly, 0, t)
    for x, y in _bb_ayaklari():
        s = s.union(sil_z(P.ESP_AYAK_D, x, y, t, t + P.ESP_AYAK_H))
    kose = P.ESP_PLAKA_PAY_X / 2.0
    for x in (kose, lx - kose):
        for y in (kose, ly - kose):
            s = s.cut(sil_z(P.M4_DELIK, x, y, -1, t + 1))
    # kablo bagi yuvalari: breadboard disinda (x payi), uc basina iki
    for x in (kose, lx - kose):
        for y in (ly / 2.0 - 12.0, ly / 2.0 + 12.0):
            s = s.cut(cq.Workplane("XY").workplane(offset=-1).center(x, y)
                      .rect(3.0, 10.0).extrude(t + 2))
    return s


def _kutu_sirali(xa, xb, ya, yb, z0, z1):
    """kutu(): uc sirasi onemsiz."""
    return kutu(min(xa, xb), max(xa, xb), min(ya, yb), max(ya, yb), z0, z1)


def xh_plaka():
    """XH-M401 plakasi, plaka sol alt kosesi (0, 0): 61 x 41 modul cebi (4 kose dayanagi), modul yanlarinda
    kablo bagi yuvalari (3 x 10), x uclarinda 2 ahsap vidasi deligi. Modul vidasiz: cep konumdan bagimsiz."""
    lx = P.XH_L + 2 * P.XH_PAY_X
    ly = P.XH_G + 2 * P.XH_PAY_Y
    t = P.XH_PLAKA_T
    s = kutu(0, lx, 0, ly, 0, t)
    x0, x1 = P.XH_PAY_X - P.XH_CEP_PAY, P.XH_PAY_X + P.XH_L + P.XH_CEP_PAY
    y0, y1 = P.XH_PAY_Y - P.XH_CEP_PAY, P.XH_PAY_Y + P.XH_G + P.XH_CEP_PAY
    d, h, kol = P.XH_DAYANAK_T, P.XH_DAYANAK_H, P.XH_DAYANAK_KOL
    for xs, ix in ((x0, 1), (x1, -1)):          # ix, iy: modul merkezine dogru yon
        for ys, iy in ((y0, 1), (y1, -1)):
            s = s.union(_kutu_sirali(xs - ix * d, xs + ix * kol, ys - iy * d, ys, t, t + h))
            s = s.union(_kutu_sirali(xs - ix * d, xs, ys - iy * d, ys + iy * kol, t, t + h))
    bx, by = P.XH_BAG_YUVA
    for dx in (-P.XH_BAG_DX, P.XH_BAG_DX):
        for ys in (P.XH_PAY_Y / 2.0, ly - P.XH_PAY_Y / 2.0):
            s = s.cut(kutu(lx / 2.0 + dx - bx / 2.0, lx / 2.0 + dx + bx / 2.0,
                           ys - by / 2.0, ys + by / 2.0, -1, t + 1))
    for x in (P.XH_PAY_X / 2.0, lx - P.XH_PAY_X / 2.0):
        s = s.cut(sil_z(P.M4_DELIK, x, ly / 2.0, -1, t + 1))
    return s


def kablo_tutucu():
    """Kablo demeti icin klips: taban plakasi (2 x ahsap vidasi 4x14, Ø4.4) + C halka (ic cap KABLO_ICI_D = 9, dis 15,
    ustte 5 mm aralik: kablo itilerek girer). Halka ekseni y. Plaka 31 x 14 (eski 24 x 14 + M3 Ø3.2: MDF'ye tutmazdi):
    vida basi (Ø8) halka dis yaricapindan (7.5) disarida kalir. Halka tabanin altina inmez (z >= 0): plaka tabladadir,
    havada kalan kanat yok (destek gerekmez). Ust (USB) ya da alt (taban altinda, halka asagi) yol icin."""
    lx, ly, t = P.TUTUCU_PLAKA
    r_i = P.KABLO_ICI_D / 2.0
    r_d = r_i + 3.0
    zc = r_d - 1.0
    s = kutu(-lx / 2.0, lx / 2.0, -ly / 2.0, ly / 2.0, 0.0, t)
    s = s.union(sil_y(2 * r_d, 0, zc, -ly / 2.0, ly / 2.0))
    s = s.cut(sil_y(2 * r_i, 0, zc, -ly / 2.0 - 1, ly / 2.0 + 1))
    s = s.cut(kutu(-2.5, 2.5, -ly / 2.0 - 1, ly / 2.0 + 1, zc, zc + r_d + 1))
    s = s.cut(kutu(-lx / 2.0 - 1, lx / 2.0 + 1, -ly / 2.0 - 1, ly / 2.0 + 1, -3.0, 0.0))
    for x in (-P.TUTUCU_VIDA_DX, P.TUTUCU_VIDA_DX):
        s = s.cut(sil_z(P.M4_DELIK, x, 0, -1, t + 1))
    return s
