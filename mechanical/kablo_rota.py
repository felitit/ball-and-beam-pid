"""Kablo rotalari (S2 paketi): kiris yan klipsleri -> inis yayi -> dikme kanali D1 -> taban alti -> ESP; on oluk; USB.

kablo_yolu.kablolar() buradan cagirir. Her koordinat kablo_yolu.uc_noktalari() / params / gorsel_montaj'dan turetilir; yalniz
ROTA serit yuksekligi / hat y'leri burada adlandirilmis sabittir (spec: docs/mekanik/kablolama.md par. 2, 8).

Topoloji (par. 8 kanal esleme):
  K08 K14 K16 K18   ToF pin -> KY- (b -260, a -180, a -70) -> YAY- (R 48) -> D1 -> G1 -> U1 -> G2a -> ADS_*_1
  K10 K11           klemens (-x) -> u = -280'de -y -> KY- ... -> ADS_A1_2 / ADS_GND_2
  K09 K12           +x ucu: U donusu (K12 u = 282, K09 u = 286) -> KY+ (b +260, a +180, a +70) -> YAY+ (R 78) -> D1 -> ... ADS_VDD_3 / ADS_A0
  K03 K06           servo -> ON-B -> G3 -> U2 -> G2b -> ESP GPIO18 / GND
  K21 K22 (yeni)    XH OUT -> ON-A (kapakli) -> ON-B -> kondansator (+/-)
  K04 K05           adaptor 12 V kesik uc -> XH IN (taban kenarindan, dogru)
  K19 USB           ESP USB -> PC kesik uc (halka USIL: bkz. _usb)

Tasarim kararlari (gerekce):
  * Demet kesiti 3x3 ve SLOT_ADIM = 2.0 (spec 2.4); slot (u, v) -> D1'de (x, y) = (DX + v SL, DY - u SL). -x grubu halkada
    (dy, dz) = (-u SL, +v SL); +x grubu D1'de ayni slotta olsun diye (dy, dz) = (-u SL, -v SL) (egri donus yonu ters).
  * Inis yayi: kubik Hermite (uzunluk sabit, teget buyuklugu cozulur), demet ekseni egrisinin ofset egrileri; P0(theta) kiris ile
    doner, P1 = (-15, -33.7, DIKME_H) T1 = -z. SolidWorks'te statik (theta = 0), theta yalniz dogrulamada.
  * Yay boyu L0 = max(nominal(R x pi/2 + dusey), YAY_L_ORAN x en buyuk kord): R_eff >= 30 (kablolama.md 6.3).
  * K10/K11 klemens ciktisi u = 280'de -y'ye doner (ToF arka plaka u 286.5..290.5 disinda), z >= ZH + 2 (kaburga w <= 20.2 uzak).
  * Alt yol z = ALT_Z (tutucu halka ekseni); G1/G2a/G3/G2b dusey; her kablo kendi D1 / halka slotunda (kesisme yok).
  * ADS kopruleri: dusey -> +y -> +x -> asagi; ZT kablo basina farkli (3 mm adim), +x kosusu hedef sutun sirasina gore artar.
"""

import math

import gorsel_montaj as G
import kablo_yolu as K
import params as P

CAP_INCE = P.KABLO_D_INCE
D = P.SERVO_KABLO_D
SL = K.SLOT_ADIM
YH, ZH = K.halka_ekseni_kiris()                 # kiris yan klips halkasi ekseni (y, z), theta = 0
DX, DY = P.DIKME_KANAL
THETA_SUPURME = (-11.5, -10.15, -5.0, -3.4, 0.0, 3.4, 5.0, 10.15, 11.5)
R_BUKUM = 9.0              # taban alti / dikme demeti kose R0 (slot ofseti dahil >= 5 x cap)
R_OLUK = 8.6               # G3 deligine inis: ok z = ZO'dan baslar, taban (z 2.0) ustunde >= 0.4 kalir; K03 (Ø1.6) icin >= 8 + ofset
YAY_L_ORAN = 1.08          # L0 >= 1.05 x kord (spec 4); bir miktar pay
ALT_Z = -(P.TABAN_T + 6.5)   # alt tutucu halka ekseni (z = -18 - 6.5 = -24.5)
D1_ZT = 10.0               # D1 alt hizasi: demet -x'e burada doner (pencere z 6..14, demet Ø6.9)
ZE = 4.0                   # G2a / G2b ustunde demet bitis z (flans ustu)
ZO = 4.6                   # on oluk icinde kablo z (oluk tabani 2.0, kapak alti 7.3: Ø2.4 icin 1.2 pay)
ADAPTOR_Y = K.ADAPTOR_Y
K06_Z = G.KOND_LEHIM_Z + D / 2.0 + 0.2 + CAP_INCE / 2.0   # K22 (Ø2.4) kablosunun hemen ustu
LANE = {"K22": -63.5, "K06": -61.45, "K03": -59.8, "K21": -57.55}   # on oluk icinde y seritleri (ic -65.1..-55.1; G3 deligi
# -64.1..-56.1: K03/K06 dusey iner, K21/K22 ustten gecer)
YON_KY = ((-1.0, 0.0, 0.0), (0.0, 0.0, 1.0))     # -y kosusu kesit cercevesi: u -> -x, v -> +z (halkada u -> -y)
YON_D1 = ((0.0, -1.0, 0.0), (1.0, 0.0, 0.0))     # D1 (-z yonu): u -> -y, v -> +x

# D1 slot tablosu (spec 2.4): ad -> (u, v)
# Spec haritasindan sapma (iki gerekce): (1) K09 / K11 klemens pini y = -12.49: U donusu (iki R >= 6 = 12 mm) icin klips hucresi
# y <= -25.7 gerekir -> ikisi de u = +1 seridi; (2) iki yarinin yaylari D1'e zit yonden gelir, ayni seritte (ayni u) -x kablolari
# sol (kucuk x = kucuk v), +x kablolari sag (v = +1) hucreyi almali, yoksa yaylar kesisir (K10 / K12 -0.9 mm cakisma bulundu).
SLOT = {"K09": (1, 1), "K11": (1, 0), "K16": (1, -1), "K10": (0, 1), "K18": (0, -1), "K14": (0, 0),
        "K12": (-1, 1), "K08": (-1, -1)}
GRUP = {"K08": "-x", "K14": "-x", "K16": "-x", "K18": "-x", "K10": "-x", "K11": "-x", "K09": "+x", "K12": "+x"}
GRUP_G = {"-x": 1.0, "+x": -1.0}
# ADS / ESP koprulerinde z tepe (kablo basina farkli): kesisme kontrolu test_kablo_yolu'nda
ZT = {"K15": 31.9, "K13": 33.8, "K17": 30.0, "K07": 28.0,
      "K08": 38.0, "K18": 41.0, "K12": 44.0, "K16": 47.0, "K11": 50.0, "K14": 53.0, "K10": 56.0, "K09": 59.0,
      "K03": 30.0, "K06": 33.0}
KANAL_ALT = ("kablo_dikme", "kablo_gromet_g1", "kablo_alt_tutucu_1", "kablo_alt_tutucu_2", "kablo_gromet_g2a", "taban")
KANAL_EKSI = ("kablo_klips_b_1", "kablo_klips_a_1", "kablo_klips_a_2") + KANAL_ALT
KANAL_ARTI = ("kablo_klips_b_2", "kablo_klips_a_4", "kablo_klips_a_3") + KANAL_ALT


# ------------------------------------------------------------------- vektor
def _topla(a, b):
    return tuple(p + q for p, q in zip(a, b))


def _carp(a, s):
    return tuple(p * s for p in a)


def _nok(a, b):
    return sum(p * q for p, q in zip(a, b))


def _capraz(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _birim(a):
    return _carp(a, 1.0 / K._norm(a))


def _doner(f, c, aci):
    """f vektorunu c ekseni (birim) etrafinda aci kadar dondur (Rodrigues)."""
    ca, sa = math.cos(aci), math.sin(aci)
    return _topla(_topla(_carp(f, ca), _carp(_capraz(c, f), sa)), _carp(c, _nok(c, f) * (1.0 - ca)))


def demet_hatti(spine, slot, yon0=None):
    """Iskelet yolunun slot (u, v) ofsetli paralel yolu ve kose basina dR (R_k = R0 + dR). Kose acisi herhangi (genel
    Rodrigues + gonye kesisimi): kose noktasi = S + o_in - q tan(a/2) a, q = o_in . n_a (n_a: kose merkezine dik);
    yaylar es merkezli kalir. yon0: baslangic kesit cercevesi (f1, f2)."""
    u, v = slot
    f1, f2 = yon0 or YON_KY
    ofs = lambda g1, g2: _topla(_carp(g1, u), _carp(g2, v))
    pts, dr = [_topla(spine[0], ofs(f1, f2))], []
    for i in range(1, len(spine) - 1):
        a, b = _birim(K._fark(spine[i], spine[i - 1])), _birim(K._fark(spine[i + 1], spine[i]))
        c = _capraz(a, b)
        sn = K._norm(c)
        if sn < 1e-9:                                   # dogrusal gecis
            pts.append(_topla(spine[i], ofs(f1, f2)))
            dr.append(0.0)
            continue
        c = _carp(c, 1.0 / sn)
        aci = math.atan2(sn, _nok(a, b))
        n_a = _capraz(c, a)
        o_in = ofs(f1, f2)
        q = _nok(o_in, n_a)
        pts.append(_topla(spine[i], _topla(o_in, _carp(a, -q * math.tan(aci / 2.0)))))
        dr.append(-q)
        f1, f2 = _doner(f1, c, aci), _doner(f2, c, aci)
    pts.append(_topla(spine[-1], ofs(f1, f2)))
    return pts, dr


def r_hedef(cap):
    return max(5.0 * cap, K.R_ABS_MIN)


def _kopru(a, b, zt, via=()):
    """a (breadboard deligi) -> yukari -> yatay (via: (x, y) ara noktalari) -> b (ustten)."""
    return [a, (a[0], a[1], zt)] + [(x, y, zt) for x, y in via] + [(b[0], b[1], zt), b]


# ============================================================ inis yayi (kubik Hermite)
def _dondur_kiris(p, theta_deg, vektor=False):
    """Taban cercevesi noktasi / vektoru: kiris_yerlestir ile ayni (theta kadar mentese ekseni etrafinda)."""
    a = math.radians(-theta_deg)
    x, y, z = p
    if not vektor:
        z -= P.H
    xr, zr = x * math.cos(a) + z * math.sin(a), -x * math.sin(a) + z * math.cos(a)
    return (xr, y, zr if vektor else zr + P.H)


def _yay_uclari(grup, theta_deg):
    """Merkez egrisi uclari: (P0, T0, P1, T1). P0 = son klips halkasi cikisi (theta ile doner)."""
    isaret = -1.0 if grup == "-x" else 1.0           # -x grubu: x = -(u_son - yarim klips)
    xs = isaret * (abs(P.KABLO_KLIPS_A_U[1]) - P.KABLO_KLIPS_U / 2.0)
    p0 = _dondur_kiris((xs, YH, ZH), theta_deg)
    t0 = _dondur_kiris((-isaret, 0.0, 0.0), theta_deg, True)
    return p0, t0, (DX, DY, P.DIKME_H), (0.0, 0.0, -1.0)


YAY_R_MIN = 30.0           # inis yayi demet ekseni en kucuk egrilik yaricapi (kablolama.md 6.3)
YAY_R_HEDEF = 34.0         # planlanan yay R (y gecisi / olcum payi: R_eff >= 30)
YAY_PAY_MM = 2.0           # L0 = en uzun "gergin" yay boyu + YAY_PAY_MM (ve >= YAY_L_ORAN x kord)
YAY_N = 80                 # egri ornek sayisi (spline noktalari)


def _kaplumbaga(p0, phi, parcalar, adim=0.4):
    """xz duzleminde (x, z) kaplumbaga: parcalar = [("L", boy) | ("A", R, aci_rad)] (aci > 0 sola = saat yonu tersi);
    fine ornekler (x, z) listesi."""
    x, z = p0
    pts = [(x, z)]
    for pc in parcalar:
        if pc[0] == "L":
            n = max(1, int(pc[1] / adim))
            dx, dz = math.cos(phi) * pc[1] / n, math.sin(phi) * pc[1] / n
            for _ in range(n):
                x, z = x + dx, z + dz
                pts.append((x, z))
        else:
            r, ang = pc[1], pc[2]
            n = max(2, int(abs(ang) * r / adim))
            sg = 1.0 if ang > 0 else -1.0
            cx, cz = x - sg * r * math.sin(phi), z + sg * r * math.cos(phi)       # merkez: sola (+) / saga (-)
            for i in range(1, n + 1):
                ph = phi + ang * i / n
                pts.append((cx + sg * r * math.sin(ph), cz - sg * r * math.cos(ph)))
            phi += ang
            x, z = pts[-1]
    return pts


def _duzlem_yol(p0, t0, p1, rr, delta=0.0):
    """xz duzleminde p0 (teget t0) -> dikey inis p1 (x = p1.x): once R = rr sag donus (saat yonu) x = p1.x + delta dikeyine, sonra
    delta > 0 ise iki zit yay (S: ayri R) ile p1.x'e donus, kalan dikey. Doner (fine ornekler, ...) ya da None (sigmaz)."""
    m = 1.0 if t0[0] > 0 else -1.0                  # +x grubu (T0 = -x yonlu): x aynalanir, sonuc geri aynalanir
    if m < 0:
        sonuc = _duzlem_yol((-p0[0], p0[1], p0[2]), (-t0[0], t0[1], t0[2]), (-p1[0], p1[1], p1[2]), rr, delta)
        return None if sonuc is None else [(-x, z) for x, z in sonuc]
    phi0 = math.atan2(t0[2], t0[0])
    xv = p1[0] + delta
    s = (xv - p0[0]) / t0[0]
    zc = p0[2] + s * t0[2]
    al = phi0 + math.pi / 2.0                      # saat yonunde donus: phi0 -> -90 derece
    t = rr * math.tan(al / 2.0)
    l1 = s - t
    z_arc = zc - t
    parc = [("L", l1), ("A", rr, -al)]
    if delta > 1e-9:
        cosb = 1.0 - delta / (2.0 * rr)
        if cosb < 0.0 or cosb > 1.0:
            return None
        bb = math.acos(cosb)
        parc += [("A", rr, -bb), ("A", rr, bb)]
        z_arc -= 2.0 * rr * math.sin(bb)
    l3 = z_arc - p1[2]
    if l1 < -1e-9 or l3 < -1e-9:
        return None
    parc.append(("L", l3))
    return _kaplumbaga((p0[0], p0[2]), phi0, parc)


def _egri(grup, theta_deg, rr, delta, n=YAY_N):
    """Merkez egrisi uzunlugu: xz'de duzlem yolu (R = rr, S ofseti delta), y: YH -> DY duzgun gecis. (fine, cum, ys, boy)."""
    p0, t0, p1, _ = _yay_uclari(grup, theta_deg)
    xz = _duzlem_yol(p0, t0, p1, rr, delta)
    if xz is None:
        return None
    cum = [0.0]
    for q, w in zip(xz, xz[1:]):
        cum.append(cum[-1] + math.hypot(w[0] - q[0], w[1] - q[1]))
    lp = cum[-1]
    ys = [p0[1] + (p1[1] - p0[1]) * (3 * (c / lp) ** 2 - 2 * (c / lp) ** 3) for c in cum]
    boy = sum(math.sqrt((w[0] - q[0]) ** 2 + (w[1] - q[1]) ** 2 + (yb - ya) ** 2)
              for q, w, ya, yb in zip(xz, xz[1:], ys, ys[1:]))
    return xz, cum, ys, boy


def _rmax(grup, theta_deg):
    """Tegetle sinirli en buyuk R (iki duz parca sifir): en kisa (gergin) yay."""
    p0, t0, p1, _ = _yay_uclari(grup, theta_deg)
    m = 1.0 if t0[0] > 0 else -1.0
    s = (p1[0] - p0[0]) / t0[0]
    zc = p0[2] + s * t0[2]
    al = math.atan2(t0[2], m * t0[0]) + math.pi / 2.0
    return min(s, zc - p1[2]) / math.tan(al / 2.0) - 1e-6


def _yay_gergin_boyu(grup, theta_deg):
    r = _rmax(grup, theta_deg)
    return _egri(grup, theta_deg, r, 0.0)[3], r


def yay_boyu_merkez(grup):
    """Sabit L0: tum theta'larda gergin boyun en buyugu + YAY_PAY_MM, ve >= YAY_L_ORAN x en buyuk kord."""
    kord = max(K._norm(K._fark(_yay_uclari(grup, t)[2], _yay_uclari(grup, t)[0])) for t in THETA_SUPURME)
    return max(max(_yay_gergin_boyu(grup, t)[0] for t in THETA_SUPURME) + YAY_PAY_MM, YAY_L_ORAN * kord)


def _yeniden_ornekle(xz, cum, ys, n):
    out, j = [], 0
    lp = cum[-1]
    for i in range(n + 1):
        c = lp * i / n
        while j < len(cum) - 2 and cum[j + 1] < c:
            j += 1
        w = (c - cum[j]) / max(cum[j + 1] - cum[j], 1e-12)
        out.append((xz[j][0] + (xz[j + 1][0] - xz[j][0]) * w, ys[j] + (ys[j + 1] - ys[j]) * w,
                    xz[j][1] + (xz[j + 1][1] - xz[j][1]) * w))
    return out


def merkez_egrisi(grup, theta_deg, n=YAY_N):
    """(noktalar, teğetler): demet ekseni egrisi, 3B uzunluk sabit L0 = yay_boyu_merkez(grup). Once tek yay (R = YAY_R_HEDEF
    ile Rmax arasi cozum); R = YAY_R_HEDEF'te hala fazla boy varsa fazlalik x yonunde S ofseti (iki zit yay, ayni R) ile
    emilir; tum egrilik yaricaplari >= YAY_R_HEDEF."""
    L = yay_boyu_merkez(grup)
    rmax = _rmax(grup, theta_deg)
    delta = 0.0
    boy = lambda rr, dd: (lambda e: 1e9 if e is None else e[3])(_egri(grup, theta_deg, rr, dd))
    if boy(rmax, 0.0) > L + 1e-9:
        raise ValueError(f"{grup} theta {theta_deg}: yay boyu {L:.1f} < gergin boy")
    if boy(YAY_R_HEDEF, 0.0) >= L:
        lo, hi = YAY_R_HEDEF, rmax
        for _ in range(60):
            mid = 0.5 * (lo + hi)
            lo, hi = (mid, hi) if boy(mid, 0.0) > L else (lo, mid)
        rr = 0.5 * (lo + hi)
    else:
        rr = YAY_R_HEDEF
        lo, hi = 0.0, 30.0
        for _ in range(60):
            mid = 0.5 * (lo + hi)
            lo, hi = (mid, hi) if boy(rr, mid) < L else (lo, mid)
        delta = 0.5 * (lo + hi)
    xz, cum, ys, _ = _egri(grup, theta_deg, rr, delta)
    pts = _yeniden_ornekle(xz, cum, ys, n)
    tgs = [K._fark(pts[min(i + 1, n)], pts[max(i - 1, 0)]) for i in range(n + 1)]
    return pts, tgs


def min_yaricap(pts, tgs):
    """Orneklenmis egrinin en kucuk egrilik yaricapi (merkez egrisi icin; tgs: turev)."""
    h = 1.0 / (len(pts) - 1)
    rmin = 1e9
    for i in range(1, len(pts) - 1):
        d1 = _carp(K._fark(pts[i + 1], pts[i - 1]), 1.0 / (2 * h))
        d2 = _carp(_topla(_topla(pts[i + 1], pts[i - 1]), _carp(pts[i], -2.0)), 1.0 / h ** 2)
        c = K._norm(_capraz(d1, d2))
        if c > 1e-9:
            rmin = min(rmin, K._norm(d1) ** 3 / c)
    return rmin


def yay_egrisi(grup, theta_deg, dy, vv, n=60):
    """Kablo ornekleri: merkez egrisi + dy (y) + vv e_v ofseti; e_v = T x e_y (-x grubunda baslangicta +z, +x grubunda -z,
    D1'de +x). theta_deg: kiris acisi."""
    pts, tgs = merkez_egrisi(grup, theta_deg, n)
    out = []
    for p, t in zip(pts, tgs):
        ev = _birim(_capraz(_birim(t), (0.0, 1.0, 0.0)))
        out.append(_topla(p, _topla((0.0, dy, 0.0), _carp(ev, vv))))
    return out


def yay_ornekleri(k, theta_deg):
    grup, dy, vv = k.yay
    return yay_egrisi(grup, theta_deg, dy, vv)


def yay_kordu(k, theta_deg):
    o = yay_ornekleri(k, theta_deg)
    return K._norm(K._fark(o[-1], o[0]))


# ================================================================== guc grubu
def _guc(n, r_b):
    xe, y0, ze = n["SERVO_V+"]
    kx, _ = G.kondansator_konumu(r_b)
    zl, yr, adim = G.KOND_LEHIM_Z, G.KOND_BACAK_D / 2.0, G.SERVO_KABLO_ADIM
    r_s = G.SERVO_KABLO_R
    r_v = r_s + adim
    yv, yg = n["KOND_+"][1], n["KOND_-"][1]
    xg = xe - adim
    kk = K._kablo
    uc = ("servo_MG996R", "kondansator_bacak")
    if xe - (kx + yr) >= r_v + 1.0:     # dogal yerlesim: asagi in, -x'e don, bacagin +x yuzu
        k01 = [n["SERVO_V+"], (xe, yv, ze), (xe, yv, zl), (kx + yr, yv, zl)]
        k02 = [n["SERVO_GND"], (xg, yg, ze), (xg, yg, zl), (kx + yr, yg, zl)]
    else:                               # kondansator sabit yerde, servo -x'te (r_b = 200): once +x, asagi, geri -x
        xd = max(xe + 2.0 * r_v + 2.0, kx + yr + r_v + 2.0)
        k01 = [n["SERVO_V+"], (xe, yv, ze), (xd, yv, ze), (xd, yv, zl), (kx + yr, yv, zl)]
        k02 = [n["SERVO_GND"], (xg, yg, ze), (xd - adim, yg, ze), (xd - adim, yg, zl), (kx + yr, yg, zl)]
    ks = [
        kk("K01", "servo_5V", "kirmizi", D, "servo", k01, [r_s] + [r_v] * (len(k01) - 3), uc,
           ("servo V+ (kablo cikisi)", "kondansator (+)")),
        kk("K02", "servo_GND", "siyah", D, "servo", k02, [r_s] * (len(k02) - 2), uc, ("servo GND", "kondansator (-)")),
    ]
    return ks


def _adaptor(n):
    """K04/K05: adaptor 12 V kesik ucu (taban disinda, -y, etiketli) -> XH IN klemensi (+, -): kisa, dogru, taban kenarindan."""
    kk = K._kablo
    a, b = n["XH_IN_+"], n["XH_IN_-"]
    return [kk("K04", "adaptor_12V", "kirmizi", D, "servo", [(a[0], ADAPTOR_Y, a[2]), a], [], ("xh_m401_klemens",),
               ("adaptor 12V + (kesik uc, etiket)", "XH-M401 IN (+)")),
            kk("K05", "adaptor_GND", "siyah", D, "servo", [(b[0], ADAPTOR_Y, b[2]), b], [], ("xh_m401_klemens",),
               ("adaptor GND (kesik uc, etiket)", "XH-M401 IN (-)"))]


def _xh_kond(n, r_b):
    """K21/K22: XH OUT (5 V +, GND) -> ON-A (kapakli) -> ON-B -> kondansator bacaklari (-x yuzu). OUT +x yuzunde:
    seritler LANE; K22 once kayar (kesisme yok). Kondansator ucu: K22 (-) z = zl, K06 hemen ustte (K06_Z)."""
    kx, _ = G.kondansator_konumu(r_b)
    zl, yr = G.KOND_LEHIM_Z, G.KOND_BACAK_D / 2.0
    ap, ae = n["XH_OUT_+"], n["XH_OUT_-"]
    kp, ke = n["KOND_+"], n["KOND_-"]
    r = r_hedef(D)
    kan = ("kablo_kanali_a", "kablo_kanali_kapak", "kablo_kanali_b")
    y22, y21 = LANE["K22"], LANE["K21"]
    xi = n["XH_OUT_+"][0] + 13.0                        # XH plakasi (x <= -70) sonrasi: z = XH_OUT z'de kalip y seridine gec
    x_in = P.ON_OLUK_A_X[0] - 4.0                       # oluk a govdesine girmeden z = ZO'ya iner
    k22 = [ae, (xi, y22, ae[2]), (x_in, y22, ZO), (kx - 40.0, y22, ZO), (kx - 30.0, y22, zl), (kx - yr, ke[1], zl)]   # zl'ye erken in: K06 (z >= 4) ustten gecer
    k21 = [ap, (xi, y21, ap[2]), (x_in, y21, ZO), (kx - 24.0, y21, ZO), (kx - yr, kp[1], zl)]
    kk = K._kablo
    return [kk("K21", "XH_OUT_5V", "kirmizi", D, "servo", k21, r, ("xh_m401_klemens", "kondansator_bacak"),
               ("XH-M401 OUT (+)", "kondansator (+)"), kanal=kan),
            kk("K22", "XH_OUT_GND", "siyah", D, "servo", k22, [r] * (len(k22) - 2), ("xh_m401_klemens", "kondansator_bacak"),
               ("XH-M401 OUT (-)", "kondansator (-)"), kanal=kan)]


# ---------------------------------------------------------------- breadboard kopruleri
def _kopruler(n):
    def kb(no, ad, renk, a, b, yan=False, baglanti=("breadboard",)):
        via = ((n[a][0], n[b][1]),) if yan else ()    # yan: once +y (ESP uzerinden, pin x'inde), sonra +x ile ADS sutununa
        return K._kablo(no, ad, renk, CAP_INCE, "algi", _kopru(n[a], n[b], ZT[no], via), r_hedef(CAP_INCE),
                        baglanti, (a, b))
    ads = ("breadboard", "ads1115_baslik")
    return [kb("K07", "3V3_ADS", "turuncu", "3V3_0", "ADS_VDD_0", baglanti=ads),
            kb("K13", "SDA_ADS", "mavi", "GPIO21_0", "ADS_SDA_0", True, ads),
            kb("K15", "SCL_ADS", "sari", "GPIO22_0", "ADS_SCL_0", True, ads),
            kb("K17", "GND_ADS", "siyah", "GND_alt_0", "ADS_GND_0", True, ads)]


# ------------------------------------------------------------------------- USB
def _usb(n):
    """K19: ESP USB -> PC kesik uc. Halka (kablo_usb_tutucu, x = 10.5, y = 56, z = 6.5) USIL: R >= 20 (Ø4) ile -x'ten +y'ye
    donus en az 20 mm y ilerlemesi ister, ESP USB (y = 39) ile halka (y 49..63) arasi 10 mm: kablo halkanin 6.8 mm ustunden gecer
    (halka acikligi ustte; kablo itilerek girmez). Cozum icin tutucu y <= 29 ya da USB yonu: OLCULECEK."""
    a, b = n["USB"], n["PC"]
    return [K._kablo("K19", "USB", "koyu_gri", 4.0, "usb", [a, (b[0], a[1], a[2]), b], r_hedef(4.0),
                     ("esp32_USB",), ("ESP32 USB", "PC (kesik uc, etiket)"))]


# --------------------------------------------------------------- servo sinyal / GND_ESP
def _servo_esp(n, r_b):
    """K03 (servo sinyal Ø1.6) ve K06 (kondansator (-) -> ESP GND Ø1.2): oluk b seritleri -> G3 -> U2 -> G2b -> ESP.
    K03 servodan yukari-disa cikip (z 52.8) kondansator / K01 / K02 uzerinden gecer, oluk x_j'de iner; K06 bacaktan yan seride."""
    xs = n["SERVO_sinyal"][0]
    kx, _ = G.kondansator_konumu(r_b)
    yr, zl = G.KOND_BACAK_D / 2.0, G.KOND_LEHIM_Z
    gx, gy = P.GROMET_G3
    fx, fy = P.GROMET_G2B
    sg = 1.0 if xs > gx else -1.0
    # inis noktasi servo cikisindan >= 25 mm (r_b = 200'de xs 167.4: 25 mm paysiz xj 160 -> kose R 3.9 < 5 x cap)
    xj = gx + sg * max(40.0, min(75.0, abs(xs - gx) - 25.0))
    esp3, esp6 = n["GPIO18_0"], n["GND_alt2_0"]
    kan = ("kablo_kanali_b", "taban", "kablo_alt_tutucu_3")
    spine = [(xj, gy, ZO), (gx, gy, ZO), (gx, gy, ALT_Z), (fx, fy, ALT_Z), (fx, fy, ZE)]
    frame = ((0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
    ks = []
    for no, ad, renk, cap, esp, bag, uclar in (
            ("K03", "servo_sinyal", "beyaz", 1.6, esp3, "servo_MG996R", ("servo sinyal", "ESP32 GPIO18")),
            ("K06", "GND_ESP", "siyah", CAP_INCE, esp6, "kondansator_bacak", ("kondansator (-)", "ESP32 GND"))):
        pts, dr = demet_hatti(spine, (LANE[no] - gy, 0.0), frame)
        radii = [R_OLUK + d for d in dr]
        zt, rh = ZT[no], r_hedef(cap)
        tail = [(pts[-1][0], pts[-1][1], zt), (esp[0], esp[1] - 16.0, zt), (esp[0], esp[1], zt), esp]
        if no == "K03":
            giris = [n["SERVO_sinyal"], (xs, -58.8, 52.8), (xj, LANE[no], 52.8)]
            hedef = [rh, rh, rh] + radii + [rh] * 4
        else:
            # bacaktan cikar cikmaz kendi seridine (K22 seridinden 2.05 mm): r_b = 200'de xj 142 uzak, capraz kosu K22'ye biner
            giris = [(kx - yr, n["KOND_-"][1], K06_Z), (kx - 12.0, LANE[no], K06_Z)]
            hedef = [rh, rh] + radii + [rh] * 4
        ks.append(K._kablo(no, ad, renk, cap, "servo", giris + pts + tail, hedef, (bag, "breadboard"), uclar, kanal=kan))
    return ks


# ------------------------------------------------------------------ mentese demeti
HOLE = {"K08": "ADS_VDD_1", "K18": "ADS_GND_1", "K16": "ADS_SCL_1", "K14": "ADS_SDA_1",
        "K10": "ADS_A1_2", "K11": "ADS_GND_2", "K09": "ADS_VDD_3", "K12": "ADS_A0"}
TEL = {  # no -> (ad, renk, baslangic noktasi, bagli parca)
    "K08": ("3V3_ToF", "turuncu", "TOF_VIN", "tof_VL53L0X_baslik"),
    "K18": ("GND_ToF", "siyah", "TOF_GND", "tof_VL53L0X_baslik"),
    "K16": ("SCL_ToF", "sari", "TOF_SCL", "tof_VL53L0X_baslik"),
    "K14": ("SDA_ToF", "mavi", "TOF_SDA", "tof_VL53L0X_baslik"),
    "K10": ("A1_tel_alt", "mor", "KL-_tel", "klemens_eksi"),
    "K11": ("tel_alt_GND", "siyah", "KL-_22ohm", "klemens_eksi"),
    "K09": ("3V3_tel_ust", "gri", "KL+_22ohm", "klemens_arti"),
    "K12": ("A0_cubuk", "yesil", "CUBUK_arti", "uc_blok_tampon")}
HAT_X_PAY = 12.0           # ToF pininden -x'e: arka plaka (u 286.5..290.5) disinda, -y'ye donus
X_KLEMENS = -280.0         # K10/K11 -y'ye donus x (u = 280)
X_K11 = -287.5            # K11 -y kosusu (arka plaka y | < 10 disinda: 2.5 mm)
X_ARTI = {"K12": 282.0, "K09": 286.0}                       # +x U donusleri: K12 ic, K09 dis (kesismesin)


def _spine_c():
    gx, gy = P.GROMET_G1
    ex, ey = P.GROMET_G2A
    return [(DX, DY, P.DIKME_H), (DX, DY, D1_ZT), (-35.0, DY, D1_ZT), (gx, gy, D1_ZT), (gx, gy, ALT_Z),
            (ex, ey, ALT_Z), (ex, ey, ZE)]


def _on_yol(no, n, grup, xe, ye_dy, ze):
    """Kirisla donen on kisim noktalari (ucdan son klips halka cikisi E_k'ya); E_k = (xe, YH + dy, ZH + zoff)."""
    pin = n[TEL[no][2]]
    ey, ez = ye_dy, ze
    if no in ("K08", "K18", "K16", "K14"):
        spine = [(pin[0] - HAT_X_PAY, pin[1], ZH), (pin[0] - HAT_X_PAY, YH, ZH), (xe, YH, ZH)]
        u, v = SLOT[no]
        pts, dr = demet_hatti(spine, (u * SL, v * SL), YON_KY)
        return [pin] + pts, [r_hedef(CAP_INCE), 10.0 + dr[0]]
    if no == "K10":
        q1 = (X_KLEMENS, pin[1], ez)
        return [pin, q1, (X_KLEMENS, ey, ez), (xe, ey, ez)], [8.0, 8.0]
    if no == "K11":
        # klemens (y = -12.49) -> hucre y = -25.7: lateral 13.2 mm; satirdaslari (K18 ...) ustunden z = 146'da gecip hucreye iner
        xa, zo = X_K11, 146.0
        return [pin, (xa, pin[1], pin[2]), (xa, ey, zo), (xa + 10.5, ey, zo), (xa + 16.5, ey, ez), (xe, ey, ez)],             [6.5, 6.5, 8.0, 8.0]
    x1 = X_ARTI[no]
    q1 = (x1, pin[1], 140.0 if no == "K12" else pin[2])
    return [pin, q1, (x1, ey, ez), (xe, ey, ez)], [6.5, 6.5] if no == "K09" else [8.0, 8.0]


def _mentese(n):
    cd = CAP_INCE
    rh = r_hedef(cd)
    cs = _spine_c()
    ks = []
    for no in ("K08", "K14", "K16", "K18", "K10", "K11", "K09", "K12"):
        grup = GRUP[no]
        u, v = SLOT[no]
        dy = -u * SL
        vv = v * SL
        xe = (-1.0 if grup == "-x" else 1.0) * (abs(P.KABLO_KLIPS_A_U[1]) - P.KABLO_KLIPS_U / 2.0)
        ze = ZH + GRUP_G[grup] * vv
        on, on_hedef = _on_yol(no, n, grup, xe, YH + dy, ze)
        yay = yay_egrisi(grup, 0.0, dy, vv)
        on = on[:-1] + [yay[0]]
        # arka: D1 kanali (slot) -> G1 -> U1 -> G2a -> ADS deligi
        pts, dr = demet_hatti(cs, (u * SL, v * SL), YON_D1)
        hole = n[HOLE[no]]
        px, py, _ = pts[-1]
        zt = ZT[no]
        tail = [(px, py, zt), (px, hole[1], zt), (hole[0], hole[1], zt), hole]
        radii = [R_BUKUM + d for d in dr]
        arka = pts + tail
        arka_hedef = radii + [rh] * (len(arka) - 2 - len(radii))
        parca = TEL[no][3]
        ks.append(K._kablo_yayli(no, TEL[no][0], _renk(no), cd, "algi", on, on_hedef, yay, (grup, dy, vv), arka, arka_hedef,
                                 (parca, "breadboard"), (TEL[no][2], HOLE[no]), demet="mentese",
                                 kanal=KANAL_EKSI if grup == "-x" else KANAL_ARTI))
    return ks


def _renk(no):
    return TEL[no][1]


def kablolari_uret(r_b):
    n = K.uc_noktalari(r_b)
    ks = _guc(n, r_b) + _adaptor(n) + _xh_kond(n, r_b) + _servo_esp(n, r_b) + _kopruler(n) + _mentese(n) + _usb(n)
    return sorted(ks, key=lambda k: k.no)
