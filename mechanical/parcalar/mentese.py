"""(b) Mentese: 2 kule (tabana vidali) ve 2 kiris-alti yatak blogu (623ZZ).

Kule taban cercevesindedir (x, y, z; z = 0 taban ust yuzu); ic yuzde 2 delikli ayak flansi, tabana
ustten ahsap vidasi 4x14. Mil M3 x 55 kule-bilezik-rulman-
rulman-bilezik-kule boyunca gecer (kuleler milin sabit ucu). Rulman dis halkalari kirisin
altina vidalanan yatak bloklarinda doner.
"""

import cadquery as cq

import params as P
from yardimci import kutu, prizma_xz, sil_y, sil_z


def kule():
    """+y kulesi (duvar y = KULE_Y_IC .. KULE_Y_IC + KULE_T, flans y = FLANS_Y0 .. KULE_Y_IC).
    -y kulesi: mirror (ayni parca)."""
    y0, y1 = P.KULE_Y_IC, P.KULE_Y_IC + P.KULE_T
    t = P.KULE_TABAN_YARI
    pts = [(-t, 0), (t, 0), (9.0, 70.0), (9.0, P.H), (-9.0, P.H), (-9.0, 70.0)]
    s = prizma_xz(pts, y0, y1)
    s = s.union(sil_y(P.KULE_BOSS_D, 0, P.H, y0, y1))
    s = s.cut(sil_y(P.M3_DELIK, 0, P.H, y0 - 1, y1 + 1))
    # ic yuze ayak flansi: tabana USTTEN ahsap vidasi 4x14 (MDF'ye dogrudan; flans sablon olur)
    s = s.union(kutu(-P.FLANS_X, P.FLANS_X, P.FLANS_Y0, y0, 0.0, P.AYAK_T))
    for x in P.FLANS_VIDA_X:
        s = s.cut(sil_z(P.M4_DELIK, x, P.FLANS_VIDA_Y, -1, P.AYAK_T + 1))
    return s


def yatak_blogu(isaret=1):
    """Kiris altina vidalanan 623ZZ yatak blogu, kiris cercevesinde (u, y, w).
    isaret=+1: y = +4..+10 ; isaret=-1: y = -10..-4 (aynasi)."""
    ra = P.RULMAN_YUVA / 2.0
    w_alt = -(ra + P.YATAK_DUVAR)
    h = P.YATAK_UZUN / 2.0
    s = kutu(-h, h, P.YATAK_Y0, P.YATAK_Y1, w_alt, P.KIRIS_ALT_W)
    # rulman yuvasi dis yuzden
    s = s.cut(sil_y(P.RULMAN_YUVA, 0, 0, P.YATAK_Y1 - P.RULMAN_YUVA_DER, P.YATAK_Y1 + 1))
    # mil deligi
    s = s.cut(sil_y(P.MIL_DELIK, 0, 0, P.YATAK_Y0 - 1, P.YATAK_Y1 + 1))
    # kirisa dusey M3 (alttan, bas cebi)
    ym = (P.YATAK_Y0 + P.YATAK_Y1) / 2.0
    for u in (-8.0, 8.0):
        s = s.cut(sil_z(P.M3_DELIK, u, ym, w_alt - 1, P.KIRIS_ALT_W + 1))
        s = s.cut(sil_z(6.2, u, ym, w_alt - 1, w_alt + 3.0))
    if isaret < 0:
        s = s.mirror("XZ")
    return s


def ara_bilezik():
    """Kule ic yuzu ile rulman dis yuzu arasi PLA distans: ic M3 mil, boy ARA_BILEZIK, z = 0'da dik."""
    return sil_z(P.ARA_BILEZIK_D_DIS, 0, 0, 0, P.ARA_BILEZIK).cut(
        sil_z(P.ARA_BILEZIK_D_IC, 0, 0, -1, P.ARA_BILEZIK + 1))
