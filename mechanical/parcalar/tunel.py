"""(f) Tavan tuneli (2 adet x 250 mm, yalitkan, cikarilabilir).

Kiris cercevesinde u = 0..250. Ic genislik TUNEL_IC_GEN (bilye 14 + yan basina 0.6), alt yuz (tavan) ray ust duzleminin
TAVAN_ALT (15.7) ustunde. Duvarlar tasiyici omzuna oturur, her duvarda 3 adet M3 x 25 vida
(tasiyici etegindeki kilavuz deliklerine) ile tutulur; vidalar sokulerek tunel cikarilir.
Vida ekseni P.TUNEL_VIDA_Y, etek ic yuzu (P.ETEK_IC_Y = KIRIS_G / 2 + TASIYICI_PAY) ile birlikte KIRIS_G'den turetilir.
"""

import params as P
from yardimci import kutu, prizma_yz, sil_z



def tunel():
    L = P.L_TASIYICI
    yi = P.TUNEL_IC_GEN / 2.0
    yd = P.TASIYICI_GEN / 2.0
    w0 = P.OMUZ_W
    w_ic = P.RAY_UST_W + P.TAVAN_ALT          # tavan alt yuzu
    w_ust = w_ic + P.TUNEL_TAVAN_T
    pts = [(-yd, w0), (-yi, w0), (-yi, w_ic), (yi, w_ic), (yi, w0), (yd, w0),
           (yd, w_ust), (-yd, w_ust)]
    s = prizma_yz(pts, 0.0, L)
    if P.TUNEL_YARIK > 0:     # tavanda boydan boya gorus yarigi (bilye disaridan gorunur)
        # iki yan duvar tavan kopruleriyle bagli kalsin: uclarda ve ortada 8 mm'lik kopru
        for u0, u1 in ((8.0, L / 2.0 - 4.0), (L / 2.0 + 4.0, L - 8.0)):
            s = s.cut(kutu(u0, u1, -P.TUNEL_YARIK / 2.0, P.TUNEL_YARIK / 2.0, w_ic - 1.0, w_ust + 1.0))
    for u in P.TUNEL_VIDA_U:
        for sgn in (1, -1):
            s = s.cut(sil_z(P.TUNEL_M3_DELIK, u, sgn * P.TUNEL_VIDA_Y, w0 - 1, w_ust + 1))
            s = s.cut(sil_z(6.4, u, sgn * P.TUNEL_VIDA_Y, w_ust - 2.5, w_ust + 1))
    return s
