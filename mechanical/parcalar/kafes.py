"""(j) Bilye kafesi: kalibrasyon aparati (sensor go/no-go testi).

Tasiyiciya oturan kisa tunel modulu; tunel cikarilip yerine konur (ayni kesit, ayni tavan
yuksekligi). Iki yan duvari tasiyici omzuna oturur ve her yanda PIM_ADIMI aralikli iki
basili pim (PIM_D) omuzdaki indeks deliklerine girer; pimlerin ortasi kafes merkezidir, yani
bilye merkezi indeks x'inde +-0.15 mm (kafes ic boyu 15.3, bilye 15.0) durur. Uc duvarlari
rayin (cubuk, tel) ustunden gecer, bilyeyi 15.3 mm icinde tutar.
Kiris cercevesinde u = 0 merkezli uretilir; montajda u = x'e kaydirilir.
"""

import params as P
from yardimci import kutu, sil_z


def pim_ofsetleri():
    return (-P.PIM_ADIMI / 2.0, P.PIM_ADIMI / 2.0) if P.PIM_ADIMI > 0 else (0.0,)


def kafes():
    yi = P.TUNEL_IC_GEN / 2.0
    yd = P.TASIYICI_GEN / 2.0
    w0 = P.OMUZ_W
    w_ic = P.RAY_UST_W + P.TAVAN_ALT
    w_ust = w_ic + P.TUNEL_TAVAN_T
    h = P.KAFES_IC_BOY / 2.0 + P.KAFES_UC_DUVAR       # dis yari boy (9.65)
    # yan duvarlar + tavan
    s = kutu(-h, h, yi, yd, w0, w_ust)
    s = s.union(kutu(-h, h, -yd, -yi, w0, w_ust))
    s = s.union(kutu(-h, h, -yd, yd, w_ic, w_ust))
    # uc duvarlari (rayin ustunde, bilyeyi tutar)
    for sgn in (1, -1):
        u0, u1 = sorted((sgn * P.KAFES_IC_BOY / 2.0, sgn * h))
        s = s.union(kutu(u0, u1, -yi, yi, P.KAFES_DUVAR_ALT_W, w_ic))
    # ayaklar (kulak): pimlerin oturdugu duvar uzantilari
    pim = max(abs(o) for o in pim_ofsetleri()) + 3.0
    if pim > h:
        for sgn in (1, -1):
            u0, u1 = sorted((sgn * h, sgn * pim))
            s = s.union(kutu(u0, u1, yi, yd, w0, w0 + 4.0))
            s = s.union(kutu(u0, u1, -yd, -yi, w0, w0 + 4.0))
    # pimler
    for o in pim_ofsetleri():
        for sgn in (1, -1):
            s = s.union(sil_z(P.PIM_D, o, sgn * P.INDEKS_Y, w0 - P.PIM_BOY, w0 + 0.1))
    return s
