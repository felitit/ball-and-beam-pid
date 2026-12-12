"""(c) Servo yatagi (uzun yuvali ayak) ve servo kolu adaptoru (a = 30 mm).

Servo yatagi (MG996, kullanici cizimi; yukseklikler params.py) taban cercevesinde, mil x = 0'da uretilir; montajda x = r_b - a'ya
kaydirilir. Servo mili +y yonune bakar (menteşe eksenine paralel), ayar kolu ve
kol duzlemi y = 0'dadir; servo gövdesi -y tarafinda, plakaya kulaklarindan vidalanir.
"""

import cadquery as cq

import params as P
from yardimci import hex_prizma_y, kutu, prizma_xz, sil_y, sil_z


def servo_y():
    """Servo gövdesinin y konumlari (kol duzlemi y = 0)."""
    kasa_tepe = -P.KOL_T / 2.0 - P.BOYNUZ_T - P.SERVO_KASA_BOSLUK
    alt = kasa_tepe - (P.SERVO_H - P.SERVO_MIL_H)
    kulak_alt = alt + P.SERVO_KULAK_ALT
    return {"kasa_tepe": kasa_tepe, "alt": alt, "kulak_alt": kulak_alt,
            "kulak_ust": kulak_alt + P.SERVO_KULAK_T,
            "mil_ucu": kasa_tepe + P.SERVO_MIL_H}


def servo_x():
    """Gövde x araligi ve kulak delik x konumlari (mil x = 0)."""
    x0 = -P.SERVO_MIL_OFS
    x1 = x0 + P.SERVO_L
    xc = (x0 + x1) / 2.0
    return x0, x1, (xc - P.SERVO_KULAK_ARALIK / 2.0, xc + P.SERVO_KULAK_ARALIK / 2.0)


def yuva_araligi():
    """Yuva ucu yerel x konumlari: tabandaki sabit vida mil x = 56..220 icin."""
    s_min = P.TABAN_VIDA_X - (P.R_B[-1] - P.A_KOL)
    s_max = P.TABAN_VIDA_X - (P.R_B[0] - P.A_KOL)
    return s_min - P.M4_DELIK / 2.0, s_max + P.M4_DELIK / 2.0


def servo_yatagi():
    sy = servo_y()
    x0, x1, (hx0, hx1) = servo_x()
    p_y1 = sy["kulak_alt"]                    # plaka +y yuzu = kulak alt yuzu
    p_y0 = p_y1 - P.YATAK_SERVO_PLAKA_T
    ya, yb = yuva_araligi()
    fa, fb = ya - 5.0, yb + 5.0
    # ayak: yuvali serit + servo bolgesi blogu
    s = kutu(fa, fb, P.AYAK_Y0, P.AYAK_SERIT_Y1, 0, P.AYAK_T)
    s = s.union(kutu(P.YATAK_SERVO_X0, P.YATAK_SERVO_X1, P.AYAK_Y0, P.AYAK_Y1, 0, P.AYAK_T))
    # dik plaka
    s = s.union(kutu(P.YATAK_SERVO_X0, P.YATAK_SERVO_X1, p_y0, p_y1, 0, P.YATAK_SERVO_UST))
    # servo penceresi
    pw = P.SERVO_PAY
    zc, zh = P.SERVO_Z, P.SERVO_G / 2.0
    s = s.cut(kutu(x0 - pw, x1 + pw, p_y0 - 1, p_y1 + 1, zc - zh - pw, zc + zh + pw))
    # kulak delikleri (M4) ve -y yuzunde somun cepleri
    for hx in (hx0, hx1):
        for dz in (-P.SERVO_KULAK_DZ / 2.0, P.SERVO_KULAK_DZ / 2.0):
            s = s.cut(sil_y(P.M4_DELIK, hx, zc + dz, p_y0 - 1, p_y1 + 1))
            s = s.cut(hex_prizma_y(P.M4_ADAM, hx, zc + dz, p_y0 - 1, p_y0 + 3.4))
    # taban vidalari icin uzun yuvalar
    xm, ln = (ya + yb) / 2.0, yb - ya
    for y in P.YUVA_Y:
        yuva = (cq.Workplane("XY").workplane(offset=-1).center(xm, y)
                .slot2D(ln, P.M4_DELIK, 0).extrude(P.AYAK_T + 2))
        s = s.cut(yuva)
    return s


def kol_adaptoru():
    """Stok boynuz (2.0 mm) uzerine vidalanan kol plakasi: baski duzleminde (x, y), z = -2..2.
    Mil (0, 0), rotil deligi (a, 0)."""
    t = P.KOL_T
    r_g = max(P.KOL_GOBEK_R + 1.5, P.KOL_VIDA_PCD_MAX / 2.0 + P.KOL_VIDA_D / 2.0 + 1.0)   # yuva ucunda >= 1 mm et
    pts = [(0, -8.0), (P.A_KOL, -P.KOL_UC_R), (P.A_KOL, P.KOL_UC_R), (0, 8.0)]
    s = (cq.Workplane("XY").workplane(offset=-t / 2.0).polyline(pts).close().extrude(t))
    s = s.union(cq.Workplane("XY").workplane(offset=-t / 2.0).circle(r_g).extrude(t))
    s = s.union(cq.Workplane("XY").workplane(offset=-t / 2.0).center(P.A_KOL, 0)
                .circle(P.KOL_UC_R).extrude(t))
    s = s.cut(sil_z(P.KOL_MERKEZ_DELIK, 0, 0, -t, t))
    s = s.cut(sil_z(P.BIYEL_DELIK_D, P.A_KOL, 0, -t, t))
    # boynuz vidalari: radyal ark yuvasi, daire capi KOL_VIDA_PCD_MIN..MAX araligini tolere eder
    r0, r1 = P.KOL_VIDA_PCD_MIN / 2.0, P.KOL_VIDA_PCD_MAX / 2.0
    for k in range(P.KOL_VIDA_N):
        a = 360.0 * k / P.KOL_VIDA_N
        yuva = (cq.Workplane("XY").workplane(offset=-t).center((r0 + r1) / 2.0, 0)
                .slot2D(r1 - r0 + P.KOL_VIDA_D, P.KOL_VIDA_D, 0).extrude(2 * t))
        s = s.cut(yuva.rotate((0, 0, 0), (0, 0, 1), a))
    return s


def servo_modeli(x_mil=0.0):
    """Referans gövde (basilmaz): gövde + kulaklar + mil govdesi, mil x = x_mil."""
    sy = servo_y()
    x0, x1, _ = servo_x()
    zc, zh = P.SERVO_Z, P.SERVO_G / 2.0
    gov = kutu(x0, x1, sy["alt"], sy["kasa_tepe"], zc - zh, zc + zh)
    kx0 = (x0 + x1) / 2.0 - P.SERVO_KULAK_L / 2.0
    gov = gov.union(kutu(kx0, kx0 + P.SERVO_KULAK_L, sy["kulak_alt"], sy["kulak_ust"],
                         zc - zh, zc + zh))
    gov = gov.union(sil_y(6.0, 0, zc, sy["kasa_tepe"], sy["mil_ucu"]))
    return gov.translate((x_mil, 0, 0))
