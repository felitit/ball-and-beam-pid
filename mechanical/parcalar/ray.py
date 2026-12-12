"""(e) Ray tasiyici serit (2 adet x 250 mm, x yonunde simetrik, gecmeli).

Kiris cercevesinde (u, y, w) u = 0..250 araligi olarak uretilir; ikinci parca
mirror("YZ") ile (-250..0) yerlestirilir (parca x'te simetrik oldugu icin ayni STL).

Indeks delikleri: omuzda |y| = INDEKS_Y, 10 mm adimla (kafes pimleri girer).

Tasarim ilkesi (2026-12-01 tezgah bulgusu): bilye yalniz iki raya (cubuk + tel) degebilir; tasiyicinin
HICBIR yuzeyine degmez. Kucuk bir kure iki paralel raya her zaman ikisine birden oturur; bu yuzden tel
oluga gomulmez, bilyeye bakan egik bir SIRT yuzune yatar ve cubuk V yatakta konumlanir.

Kesit (y, w); w_rel = w - CUBUK_EKSEN_W:
  ray bolgesi : |y| < RAY_YAN_Y plato (w_rel = RAY_PLATO_REL, bilye tabaninin ~1 mm altinda); ortada oluk
  +y tarafi   : 3 mm cubuk 90 derece V yatakta (iki yan 45 derece teget, yuva yok, cubuk ustu tamamen acik)
  -y tarafi   : tel SIRTI: plato uzerinde dar bir kama; ustu bilye->tel dogrusuna DIK egik duz yuz
                (teli bilyenin ittigi yonde tasir; bilyeye en yakin plastik tel capi kadar uzakta, 0.32)
  uc         : +u ucunda kiris ucunun ardinda (u = 250..251.0) tel durdurucu duvar (bilye yazilim siniri 245'in ardinda)
  kenarlar    : kirisi saran etekler (kiris 21 mm, tasiyici 28.8 mm: etek 3.7 mm)
"""

import math

import params as P
from yardimci import kutu, prizma_yz, sil_x, sil_y, sil_z

PIN_Y = 7.6
PIN_DER = 8.0
ETEK_DELIK_U = (70.0, 180.0)

RAY_PLATO_REL = -0.5          # plato yuksekligi, cubuk eksenine gore (bilye tabani +0.5: 1.0 mm bosluk)
RAY_YAN_Y = 6.3               # plato dis siniri |y|; ileride omuz (pim delikleri / tunel oturur)
V_YARI_ACI = 45.0             # cubuk V yatagi yan yuz acisi (yataya gore)
SIRT_IC_S = 0.8               # sirt yuzu: tel temas noktasindan bilye tarafina (asagi-ic) uzunluk
SIRT_DIS_S = 0.22             # ... dis tarafa (yukari-dis): dis kenar tel ustunden > tel yaricapi asagida kalsin
#                               (kenar yuksekligi = temas + 0.555 s; 0.22 -> tel ortasinin 0.01 altinda)
TEL_DURDURUCU_U = (250.0, 251.0)   # tel durdurucu duvar: kiris ucunun (u = 250) ardinda 1.0 mm uzanti (ToF halkasi u = 251.24)
TEL_DURDURUCU_T = 0.8         # duvar kalinligi (2 nozul), telin dis yaninda
TEL_DURDURUCU_USTU = P.TEL_D / 2.0 + 0.2   # duvar ustu: tel ekseninin bu kadar ustunde (tel ustunden 0.2 yukarida)


def sirt_geometrisi():
    """Bilye->tel yonune dik sirt yuzu (nominal). Dondurur: (Q temas, t yuz yonu (ic-asagi), n bilyeye yonelik normal)."""
    cy, cw = P.bilye_merkezi()
    wy, ww = -P.RAY_ARALIK / 2.0, P.TEL_EKSEN_W
    d = math.hypot(cy - wy, cw - ww)
    n = ((cy - wy) / d, (cw - ww) / d)
    q = (wy - P.TEL_D / 2.0 * n[0], ww - P.TEL_D / 2.0 * n[1])
    return q, (n[1], -n[0]), n


def durdurucu_kutu():
    """Tel durdurucu duvari (u0, u1, y0, y1, w0, w1): kiris ucunun ardinda, telin dis yaninda, tasiyici govdesinin alt
    yuzunden (prizma, destek yok) tel ustunun 0.2 ustune kadar. Uc plakasi teli y = TEL_CIKIS_Y'ye cektigi icin tel,
    duvarin ic yuzune ve u = 251.0 ucuna yaslanarak kirilir; duvar bilye yazilim sinirinda (u = 245) bilyeden >= 4 mm uzak."""
    ty = -P.RAY_ARALIK / 2.0 - P.TEL_D / 2.0 - P.TEL_YATAK_PAY
    return (TEL_DURDURUCU_U[0], TEL_DURDURUCU_U[1], ty - TEL_DURDURUCU_T, ty,
            P.CUBUK_EKSEN_W - P.TASIYICI_TABAN, P.TEL_EKSEN_W + TEL_DURDURUCU_USTU)


def kesit(dv=(0.0, 0.0), dr=(0.0, 0.0)):
    """Tasiyici govdesinin (y, w) cokgeni (etekler dahil degil).
    dv / dr = (dy, dw): V yatak / tel sirti baski konumu kaymasi (yalniz tolerans taramasi icin)."""
    yg = P.TASIYICI_GEN / 2.0
    zb = P.CUBUK_EKSEN_W - P.TASIYICI_TABAN
    sh, fl = P.OMUZ_W, P.OLUK_TABAN_W
    zp = P.CUBUK_EKSEN_W + RAY_PLATO_REL
    ry = P.RAY_ARALIK / 2.0
    apex = P.CUBUK_D / 2.0 * math.sqrt(2.0)                 # V ucu cubuk merkezinin bu kadar altinda
    kot = 1.0 / math.tan(math.radians(V_YARI_ACI))
    vyari = (zp - (P.CUBUK_EKSEN_W - apex)) * kot            # V'nin plato seviyesindeki yari acikligi
    v0 = (ry + dv[0], P.CUBUK_EKSEN_W - apex + dv[1])
    q, t, _ = sirt_geometrisi()
    a = (q[0] + SIRT_IC_S * t[0] + dr[0], q[1] + SIRT_IC_S * t[1] + dr[1])
    b = (q[0] - SIRT_DIS_S * t[0] + dr[0], q[1] - SIRT_DIS_S * t[1] + dr[1])
    return [(-yg, zb), (yg, zb), (yg, sh), (RAY_YAN_Y, sh), (RAY_YAN_Y, zp),
            (v0[0] + vyari, zp), v0, (v0[0] - vyari, zp),
            (P.OLUK_YARI, zp), (P.OLUK_YARI, fl), (-P.OLUK_YARI, fl), (-P.OLUK_YARI, zp),
            (a[0], zp), a, b, (b[0], zp),
            (-RAY_YAN_Y, zp), (-RAY_YAN_Y, sh), (-yg, sh)]


def tasiyici():
    L = P.L_TASIYICI
    zb = P.CUBUK_EKSEN_W - P.TASIYICI_TABAN
    yg = P.TASIYICI_GEN / 2.0
    yi = P.ETEK_IC_Y
    s = prizma_yz(kesit(), 0.0, L)
    # etekler: kirisi sarar (kiris alt yuzune kadar)
    for sgn in (1, -1):
        y0, y1 = sorted((sgn * yi, sgn * yg))
        s = s.union(kutu(0, L, y0, y1, P.KIRIS_ALT_W, zb))
    # cubuk V yatagi ve tel sirti kesit() icinde; +u ucunda tel durdurucu tirnagi
    s = s.union(kutu(*durdurucu_kutu()))
    # etekten kirisa yatay M3 delikleri
    wm = (P.KIRIS_ALT_W + zb) / 2.0
    for u in ETEK_DELIK_U:
        for sgn in (1, -1):
            y0, y1 = sorted((sgn * (yi - 0.5), sgn * (yg + 0.5)))
            s = s.cut(sil_y(P.M3_DELIK, u, wm, y0, y1))
    # tunel vidalari icin dusey kilavuz delikleri (omuz + etek)
    for u in P.TUNEL_VIDA_U:
        for sgn in (1, -1):
            s = s.cut(sil_z(P.M3_KILAVUZ, u, sgn * P.TUNEL_VIDA_Y,
                            P.KIRIS_ALT_W + 2.0, P.OMUZ_W + 1))
    # indeks delikleri (kalibrasyon kafesi pimleri): x = -230..+230, 10 mm adim, iki yanda.
    # Parca u = 0..250 (x = u); u = 0'daki delik iki parcanin birlesiminde yarim kalir.
    n = int(round(P.INDEKS_DELIK_MAX / P.INDEKS_ADIM))
    for i in range(0, n + 1):
        u = i * P.INDEKS_ADIM
        for sgn in (1, -1):
            s = s.cut(sil_z(P.INDEKS_D, u, sgn * P.INDEKS_Y,
                            P.OMUZ_W - P.INDEKS_DER, P.OMUZ_W + 1))
    # iki ucta gecme pimi delikleri (3 mm cubuk/filament parcasi, 16 mm)
    wp = (zb + P.OMUZ_W) / 2.0
    for sgn in (1, -1):
        s = s.cut(sil_x(P.CUBUK_DELIK, sgn * PIN_Y, wp, -1, PIN_DER))
        s = s.cut(sil_x(P.CUBUK_DELIK, sgn * PIN_Y, wp, L - PIN_DER, L + 1))
    return s


def cubuk_stok(uzun=P.L_KIRIS):
    """Referans: 3 mm iletken cubuk (satin alinan stok), -uzun/2..uzun/2."""
    return sil_x(P.CUBUK_D, P.RAY_ARALIK / 2.0, P.CUBUK_EKSEN_W, -uzun / 2, uzun / 2)


def tel_stok(uzun=P.L_KIRIS):
    """Referans: 0.32 mm Ni80 tel (28 GA), tel ekseni cubuk ekseninin TEL_YUKSEKLIK (1.53) ustunde."""
    return sil_x(P.TEL_D, -P.RAY_ARALIK / 2.0, P.CUBUK_EKSEN_W + P.TEL_YUKSEKLIK,
                 -uzun / 2, uzun / 2)


def pim():
    """Gecme pimi: 3 mm x 16 mm (filament/cubuk parcasi) - referans."""
    return sil_x(3.0, 0, 0, 0, 16.0)
