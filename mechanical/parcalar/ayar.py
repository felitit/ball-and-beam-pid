"""(d) Ayar kolu: kiris altina vidalanan dikey serit, delik sirasi r_b.

Kiris cercevesi (u, y, w). Delikler u = r_b, w = AYAR_DELIK_W (mentese ekseninin 10 mm altinda),
y yonunde gecer (M3 rotil civatasi). Ust flans kirisin altina 4 adet M3 ile vidalanir; flans
u = 205'te biter (uc blogunun kollari icin yer birakir), serit kiris ucunun otesine uzar.
"""

import params as P
from yardimci import kutu, sil_y, sil_z

U0 = 74.0                 # serit baslangici (ilk delik r_b = 86'dan 12 mm once)
FLANS_U = (76.0, 205.0)
FLANS_VIDA_U = (95.0, 130.0, 165.0, 195.0)
SERIT_T = 4.0
FLANS_G = 16.0            # flans y genisligi (+-8)
FLANS_T = 3.0


def ayar_kolu():
    u1 = P.R_B[-1] + 9.0
    w_alt = P.AYAR_DELIK_W - 7.5
    ust = P.KIRIS_ALT_W
    s = kutu(U0, u1, -SERIT_T / 2, SERIT_T / 2, w_alt, ust)
    s = s.union(kutu(FLANS_U[0], FLANS_U[1], -FLANS_G / 2, FLANS_G / 2, ust - FLANS_T, ust))
    for r in P.R_B:
        s = s.cut(sil_y(P.M3_DELIK, r, P.AYAR_DELIK_W, -SERIT_T, SERIT_T))
    for u in FLANS_VIDA_U:
        for sgn in (1, -1):
            s = s.cut(sil_z(P.M3_DELIK, u, sgn * 5.5, ust - FLANS_T - 1, ust + 1))
            s = s.cut(sil_z(6.2, u, sgn * 5.5, ust - FLANS_T - 1, ust - FLANS_T + 1.6))
    return s
