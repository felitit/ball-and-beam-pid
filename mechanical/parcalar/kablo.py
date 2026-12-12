"""(h) Kablo yollari: kiris yan klipsleri, kablo dikmesi, on oluk (+ kapak), gromet kovani, taban ayagi.

Kaynak: docs/mekanik/kablolama.md. Tum olculer params.py'de (KABLO_*, DIKME_*, ON_OLUK_*, GROMET_*, TAB_AYAK_*).
Parcalar kendi montaj cercevesinde uretilir: klipsler kiris cercevesinde (u, y, w; u = 0 plaka ortasi), dikme / oluk /
kapak taban cercevesinde (x, y, z), gromet ve ayak yerel eksende (montaj.py yerlestirir).
Baski: klips ("y", 90) halka ekseni dik; dikme, oluk, kapak, gromet yatik/dik; ayak plaka tablada. Destek gerekmez.
"""

import cadquery as cq

import params as P
from yardimci import kutu, prizma_xz, sil_x, sil_y, sil_z


# ------------------------------------------------------------------ kiris yan klipsi
def _klips(w0, w1, vida_w):
    """C klips: dik plaka (kiris yan yuzune yaslanir, y = -14.4 .. -16.8, tek M3 deligi) + halka (ekseni u, ic Ø9, ust
    acikligi 6; merkez y = -23.7, w = 21.5). Halka plaka dis yuzune teget; 8 mm genis dolgu (w) ikisini birlestirir."""
    h = P.KABLO_KLIPS_U / 2.0
    y_yuz = -P.KABLO_YAN_YUZ
    y_dis = y_yuz - P.KABLO_KLIPS_PLAKA_T
    yc, wc = -(P.KABLO_YAN_YUZ + P.KABLO_YAN_Y), P.KABLO_YAN_W
    r_i = P.KABLO_KLIPS_IC_D / 2.0
    r_d = r_i + P.KABLO_KLIPS_DUVAR
    s = kutu(-h, h, y_dis, y_yuz, w0, w1)
    s = s.union(sil_x(2 * r_d, yc, wc, -h, h))
    s = s.union(kutu(-h, h, yc, y_dis + 0.5 * P.KABLO_KLIPS_PLAKA_T, wc - 4.0, wc + 4.0))
    s = s.cut(sil_x(2 * r_i, yc, wc, -h - 1, h + 1))
    s = s.cut(kutu(-h - 1, h + 1, yc - P.KABLO_KLIPS_ACIKLIK / 2.0, yc + P.KABLO_KLIPS_ACIKLIK / 2.0, wc, wc + r_d + 1))
    return s.cut(sil_y(P.KABLO_M3_DELIK, 0.0, vida_w, y_dis - 1, y_yuz + 1))


def klips_a():
    """Etek vidasi klipsi (u = +-70, +-180: mevcut etek M3 vidasi +3 mm uzun), plaka w 9..30, delik w = 12."""
    return _klips(*P.KABLO_KLIPS_A_W, P.KABLO_KLIPS_A_VIDA_W)


def klips_b():
    """Uc blogu klipsi (u = +-260: blok yan yuzunde M3 x 8 kendinden kilavuzlu), plaka w 11..37, delik w = 34."""
    return _klips(*P.KABLO_KLIPS_B_W, P.KABLO_KLIPS_B_VIDA_W)


# ---------------------------------------------------------------------- kablo dikmesi
def kablo_dikme():
    """Taban plakasi (2 x ahsap vidasi 4x14) + kolon + dusey kanal (ic Ø9.4, +y yuzune 6 mm aciklik, ustte huni).
    Kolon alt kismi -x'e acik (demet z = 6'da G1'e doner); pencere tavani 45 derece (destek gerekmez)."""
    x0, x1 = P.DIKME_PLAKA_X
    y0, y1 = P.DIKME_PLAKA_Y
    kx0, kx1 = P.DIKME_KOLON_X
    ky0, ky1 = P.DIKME_KOLON_Y
    cx, cy = P.DIKME_KANAL
    z0, z1 = P.DIKME_KANAL_Z
    r = P.DIKME_KANAL_D / 2.0
    s = kutu(x0, x1, y0, y1, 0.0, P.DIKME_PLAKA_T).union(kutu(kx0, kx1, ky0, ky1, P.DIKME_PLAKA_T, P.DIKME_H))
    s = s.cut(sil_z(P.DIKME_KANAL_D, cx, cy, z0, z1))
    huni_h = P.DIKME_H - z1 + 0.2
    huni = cq.Workplane("XY").add(cq.Solid.makeCone(r, r + 0.45 * huni_h, huni_h, cq.Vector(cx, cy, z1),
                                                    cq.Vector(0, 0, 1)))
    s = s.cut(huni)
    s = s.cut(kutu(cx - P.KABLO_KLIPS_ACIKLIK / 2.0, cx + P.KABLO_KLIPS_ACIKLIK / 2.0, cy, ky1 + 1.0, z0, P.DIKME_H + 1.0))
    h_pen = 8.0
    pencere = [(kx0 - 1.0, z0), (cx, z0), (cx, z0 + h_pen + (cx - kx0)), (kx0, z0 + h_pen), (kx0 - 1.0, z0 + h_pen)]
    s = s.cut(prizma_xz(pencere, cy - r, ky1 + 1.0))
    for x, y in P.DIKME_VIDA:
        s = s.cut(sil_z(P.M4_DELIK, x, y, -1, P.DIKME_PLAKA_T + 1))
    return s


# ------------------------------------------------------------------------ on oluk
def _oluk(x0, x1, kapakli):
    """U profil: taban 2.0, duvar 2.4, ic 10 x 8, iki uca 8 mm kulak (3 mm, Ø4.4). kapakli: yan duvarlarda kayar kapak
    olugu (y 1.0 derin, z 7.2..9.0)."""
    y0, y1 = P.ON_OLUK_Y
    ym = (y0 + y1) / 2.0
    k, d = P.ON_OLUK_KULAK, P.ON_OLUK_DUVAR
    s = kutu(x0, x1, y0, y1, 0.0, P.ON_OLUK_TABAN)
    s = s.union(kutu(x0, x1, y0, y0 + d, 0.0, P.ON_OLUK_H)).union(kutu(x0, x1, y1 - d, y1, 0.0, P.ON_OLUK_H))
    for xa, xb in ((x0 - k, x0), (x1, x1 + k)):
        s = s.union(kutu(xa, xb, y0, y1, 0.0, P.ON_OLUK_KULAK_T))
        s = s.cut(sil_z(P.M4_DELIK, (xa + xb) / 2.0, ym, -1, P.ON_OLUK_KULAK_T + 1))
    if kapakli:
        der, z0, z1 = P.ON_OLUK_KAPAK_OLUK
        s = s.cut(kutu(x0 - 1, x1 + 1, y0 + d - der, y0 + d, z0, z1))
        s = s.cut(kutu(x0 - 1, x1 + 1, y1 - d, y1 - d + der, z0, z1))
    return s


def kablo_kanali_a():
    """XH cikisi -> servo tarafi: kapakli (ayri kapak kayar), gövde x -56..48, kulaklar -64..-56 / 48..56."""
    return _oluk(*P.ON_OLUK_A_X, True)


def kablo_kanali_b():
    """Servo yatagi onu: ustu acik, G3 (Ø8) tabaninda; K03/K06 oluktan taban altina iner."""
    x0, x1 = P.ON_OLUK_B_X
    gx, gy = P.GROMET_G3
    return _oluk(x0, x1, False).cut(sil_z(P.GROMET_KUCUK_D, gx, gy, -1, P.ON_OLUK_TABAN + 1))


def kablo_kanali_kapak():
    """Kayar kapak (a'nin gövdesi boyunca, olukta z 7.3..8.9) + 2 x 2 x 2 tutma cikintisi."""
    x0, x1 = P.ON_OLUK_A_X
    y0, y1 = P.ON_OLUK_Y
    ym = (y0 + y1) / 2.0
    gen = P.ON_OLUK_KAPAK[0] / 2.0
    z0, z1 = P.ON_OLUK_KAPAK_Z
    s = kutu(x0, x1, ym - gen, ym + gen, z0, z1)
    return s.union(kutu(x1 - 2.0, x1, ym - 1.0, ym + 1.0, z1, z1 + 2.0))


# ------------------------------------------------------------------- gromet, ayak
def kablo_gromet():
    """MDF 18 gromet kovani (Ø12 matkap deligine): flans Ø16 x 1.5 + tup Ø11.6 / ic Ø9 x 18; flans tablada, tup dik."""
    fd, ft = P.GROMET_FLANS
    s = sil_z(fd, 0, 0, 0, ft).union(sil_z(P.GROMET_TUP_D, 0, 0, ft, ft + P.TABAN_T))
    return s.cut(sil_z(P.KABLO_ICI_D, 0, 0, -1, ft + P.TABAN_T + 1))


def taban_ayagi():
    """Fincan ayak 40 x 28 x 20 (merkez x, y = 0; z 0..20): ust plaka 4 mm (2 x Ø4.4, +-12), duvar 2.4, alti acik.
    Montajda ust plaka MDF altina oturur (ayak z -38..-18)."""
    x, y, z = P.TAB_AYAK
    d, pt = P.TAB_AYAK_DUVAR, P.TAB_AYAK_PLAKA
    s = kutu(-x / 2.0, x / 2.0, -y / 2.0, y / 2.0, 0.0, z)
    s = s.cut(kutu(-x / 2.0 + d, x / 2.0 - d, -y / 2.0 + d, y / 2.0 - d, -1.0, z - pt))
    for dx in (-P.TAB_AYAK_VIDA_DX, P.TAB_AYAK_VIDA_DX):
        s = s.cut(sil_z(P.M4_DELIK, dx, 0.0, z - pt - 1, z + 1))
    return s
