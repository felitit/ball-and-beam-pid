"""(g) Uc durdurucular: bilye durdurma plakalari (tampon ve ToF), tel kelepcesi, kiris ucu
limit ayagi, tampon pedi, ToF halkasi.

Tampon (ped) yuzu u = +-255 (R-M6; kiris ucunun 5 mm disinda; plaka yuzu 1 mm geride, 256): bilye merkezi en cok 247.5 mm olur,
yazilim siniri (|pos| > 245) tampondan once devreye girer. Plaka kirisin altindaki iki kol
ile kirisa vidalanir (ayar kolu seridi icin orta bosluk |y| < 3.2 acik).

ToF ucu (R-M6b): sensor yuzu tampon yuzunun 30 mm gerisinde (u = -285). Tampon plakasinda
13 mm pencere vardir; duz plaka yuzu 255'te olsaydi bilye pencereye girip merkezi daha ileri
giderdi, bu yuzden pencere cevresinde halka (boss + TPU halka) yuzu bilyeyi merkezi 247.5'te
durduracak sekilde (r = 6.5 temas) one alinmistir.
"""

import math

import params as P
from yardimci import kutu, prizma_xz, sil_x, sil_y, sil_z

PAD_CIKINTI = P.PAD_T - P.PAD_CEP    # pedin plaka yuzunden cikintisi (1 mm)
U0 = P.BILYE_DURDURMA_U + PAD_CIKINTI   # 256 plaka on yuzu (ped yuzu 255 = tampon yuzu)
U1 = U0 + P.UC_BLOK_T                # 264 dis yuz
W_UST = P.RAY_UST_W + P.TAVAN_ALT + P.TUNEL_TAVAN_T   # plaka tavanla ayni yukseklik
TEL_W = P.CUBUK_EKSEN_W + P.TEL_YUKSEKLIK             # tel ekseni (w)
KEL_PILOT_DW = 8.5
TOF_ARKA_T = 4.0                     # ToF kart arka plakasi kalinligi
TOF_ON_DUDAK_T = 0.8                 # on dudak (pencere tarafi): kartin on yuzu buna yaslanir
# plaka on yuzu (dudak): kart on yuzu = +0.8, sensor ucu = kart on yuzu - H = TOF_YUZ_U (sensor yuzu / 30 mm / gorus konisi ayni kalir)
TOF_ARKA_U0 = P.TOF_YUZ_U + P.TOF_SENSOR_H - TOF_ON_DUDAK_T
TOF_ARKA_U1 = TOF_ARKA_U0 + TOF_ARKA_T
TOF_KOL_G = 3.0                      # ToF cercevesi bar kalinligi
# Gercek kart (kullanici fotografi 2026-11-28, 4 pin VIN/GND/SCL/SDA kisa kenarda + 2 bos ped karsi kosede): sensor
# kart merkezinde DEGIL. Yazili yuz bakana, pinler asagida iken sensor merkezi kart merkezinden saga 2.6, yukari 2.8 mm
# (foto olcegi kart eni 10.5'ten; +-0.5). Kart pinler ASAGIDA takilir (yukarida ust bara carpar). Cep kart merkezlidir;
# sensor pencere eksenine gelsin diye cep tof_kart_merkezi'ne kaydirilir.
TOF_SENSOR_DY = 2.6                  # sensor - kart merkezi, kisa kenar yonu (bitmis montajda +y)
TOF_SENSOR_DW = 2.8                  # sensor - kart merkezi, uzun kenar yonu (pinlerden uzaga, +w)
TOF_KART_OLCU = (10.63, 13.42)       # kart (y = pin kenari, w): kullanici kumpas 2026-11-29
TOF_KART_CEP_PAY = 0.25              # cep: kart + her yonde 0.25 (arka yuz tam acik, kart arkadan takilir)
TOF_DUDAK_PAY = 1.0                  # dudak acikligi: karttan her kenarda 1.0 kucuk (8.63 x 11.42)
TOF_KART_ON_U = TOF_ARKA_U0 + TOF_ON_DUDAK_T   # kartin on (sensorlu) yuzu; sensor ucu tam TOF_YUZ_U'da kalir (plaka 0.8 one alindi)


def tof_kart_merkezi(wc):
    """Kart merkezi (y, w): sensor pencere ekseninde (y = 0, w = wc)."""
    return -TOF_SENSOR_DY, wc - TOF_SENSOR_DW


def tof_arka_alt(wc):
    """(w0, u_t): arka plaka alt kenari ve kaburgalarin tablaya indigi en dis u (45 derece)."""
    _, wk = tof_kart_merkezi(wc)
    w0 = wk - (TOF_KART_OLCU[1] / 2.0 + TOF_KART_CEP_PAY + 2.0)
    return w0, TOF_ARKA_U1 - (w0 - P.KOL_ALT_W)


def _wc():
    return P.bilye_merkezi(r=P.UC_BILYE_R)[1]   # basili blok: 15 mm bilye merkezi


def _rib(y0, y1, u_sol, w0):
    """45 derece dayanakli kaburga (u, w profili, y0..y1): tablada (w = KOL_ALT_W) u_sol .. u_t, dis kenar 45 derece
    ile arka plaka alt kenarina (TOF_ARKA_U1, w0) cikar; ToF cercevesi destek gerektirmeden basilir."""
    u_t = TOF_ARKA_U1 - (w0 - P.KOL_ALT_W)
    pts = [(u_sol, P.KOL_ALT_W), (u_t, P.KOL_ALT_W), (TOF_ARKA_U1, w0), (TOF_ARKA_U1, w0 + 1.0), (u_sol, w0 + 1.0)]
    return prizma_xz(pts, y0, y1)


def _tof_cerceve(wc):
    """ToF cercevesi: ust bar, +y yan duvar (tablaya kadar 45 derece pahli), 2 ek kaburga, kart arka plakasi.
    Kart cebi (kart + 0.25) arka (+u) yuzden boydan boya acik: kart arkadan takilir, arka yuzdeki SMD parcalar hicbir
    yere carpmaz, kablolar acik arka yuzden cikar. On tarafta 0.8 mm dudak: kart on yuzu buna yaslanir, dudak acikligi
    kart merkezli ve karttan her kenarda 1.0 kucuk (sensor icinden gorur). -y yan acik (tel kelepcesi)."""
    ky, kw = TOF_KART_OLCU
    yk, wk = tof_kart_merkezi(wc)
    w0, u_t = tof_arka_alt(wc)
    s = kutu(U1 - 0.5, TOF_ARKA_U1, -10.0, 10.0, W_UST - TOF_KOL_G, W_UST)
    yan = [(U1 - 0.5, P.KOL_ALT_W), (u_t, P.KOL_ALT_W), (TOF_ARKA_U1, w0), (TOF_ARKA_U1, W_UST), (U1 - 0.5, W_UST)]
    s = s.union(prizma_xz(yan, 10.0 - TOF_KOL_G, 10.0))
    s = s.union(_rib(-1.0, 1.0, u_t - 2.0, w0)).union(_rib(-10.0, -8.0, u_t - 2.0, w0))
    arka = kutu(TOF_ARKA_U0, TOF_ARKA_U1, -10.0, 10.0, w0, W_UST)
    cp = TOF_KART_CEP_PAY
    arka = arka.cut(kutu(TOF_KART_ON_U, TOF_ARKA_U1 + 1, yk - ky / 2 - cp, yk + ky / 2 + cp,
                         wk - kw / 2 - cp, wk + kw / 2 + cp))
    dp = TOF_DUDAK_PAY
    arka = arka.cut(kutu(TOF_ARKA_U0 - 1, TOF_KART_ON_U + 0.01, yk - ky / 2 + dp, yk + ky / 2 - dp,
                         wk - kw / 2 + dp, wk + kw / 2 - dp))
    return s.union(arka)


def _uc_blok_arti(tof):
    """+u ucundaki blok. tof=True: pencere, halka bossu ve ToF cercevesi var, ayar kolu yuvasi yok."""
    yg = P.UC_BLOK_GEN / 2.0
    s = kutu(U0, U1, -yg, yg, P.KOL_ALT_W, W_UST)
    # alt kollar (kiris altina)
    for sgn in (1, -1):
        y0, y1 = sorted((sgn * P.UC_KOL_Y0, sgn * P.UC_KOL_Y1))
        s = s.union(kutu(P.UC_KOL_U0, U1, y0, y1, P.KOL_ALT_W, P.KIRIS_ALT_W))
        for u in P.UC_KOL_VIDA_U:
            ym = sgn * (P.UC_KOL_Y0 + P.UC_KOL_Y1) / 2.0
            s = s.cut(sil_z(P.M3_DELIK, u, ym, P.KOL_ALT_W - 1, P.KIRIS_ALT_W + 1))
            s = s.cut(sil_z(6.2, u, ym, P.KOL_ALT_W - 1, P.KOL_ALT_W + 2.0))
    wc = _wc()
    # tel gecis deligi ve kelepce kilavuz delikleri (dis yuz)
    s = s.cut(sil_x(1.0, P.TEL_CIKIS_Y, TEL_W, U0 - 1, U1 + 1))
    ym = (P.KEL_Y0 + P.KEL_Y1) / 2.0
    for dw in (-KEL_PILOT_DW, KEL_PILOT_DW):
        s = s.cut(sil_x(P.M3_KILAVUZ, ym, TEL_W + dw, U1 - 6.0, U1 + 1))
    # kablo klipsi b kilavuzu: -y yan yuzunden Ø2.6 x 6 (u = 260, w = 34; kelepce kilavuzu w 30.03 ile 1.37 mm duvar)
    s = s.cut(sil_y(P.M3_KILAVUZ, P.KABLO_KLIPS_B_U[1], P.KABLO_KLIPS_B_VIDA_W, -yg - 1, -yg + P.KABLO_KILAVUZ_DER))
    if tof:
        # halka bossu (on yuz) + pencere
        u_h = P.tof_halka_yuzu_u()
        boss = sil_x(P.TOF_HALKA_OD, 0.0, wc, u_h + P.TOF_HALKA_T, U0 + 0.5)
        s = s.union(boss)
        s = s.cut(sil_x(P.TOF_PENCERE_D, 0.0, wc, u_h - 1, U1 + 1))
        s = s.union(_tof_cerceve(wc))
    else:
        # tampon pedi cebi (on yuz) ve kirisin altindan gecen ayar kolu seridi icin yuva
        s = s.cut(sil_x(P.PAD_D + 0.2, 0.0, wc, U0 - 1, U0 + P.PAD_CEP))
        s = s.cut(kutu(U0 - 1, U1 + 1, -2.6, 2.6, P.KOL_ALT_W - 0.1, P.KIRIS_ALT_W + 0.1))
    return s


def uc_blok_tampon():
    """+x ucu: tampon plakasi (ayar kolu seridi icin yuvali)."""
    return _uc_blok_arti(False)


def uc_blok_tof():
    """-x ucu: ToF (VL53L0X) braketli durdurma plakasi (+u'nun aynasi), sensor yuzu u = -285."""
    return _uc_blok_arti(True).mirror("YZ")


def tel_kelepce():
    """+u ucu tel kelepcesi: plakanin dis yuzune iki M3 ile; ic yuzde tel kanali, dis yuzde
    22 ohm / 100 kohm lehim-klemens cebi (2'li 5.08 mm klemens)."""
    a, b, c = P.TEL_KELEPCE       # w, y, u
    ym = (P.KEL_Y0 + P.KEL_Y1) / 2.0
    s = kutu(U1, U1 + c, P.KEL_Y0, P.KEL_Y1, TEL_W - a / 2, TEL_W + a / 2)
    for dw in (-KEL_PILOT_DW, KEL_PILOT_DW):
        s = s.cut(sil_x(P.M3_DELIK, ym, TEL_W + dw, U1 - 1, U1 + c + 1))
    # tel kanali (ic yuz, y boyunca)
    s = s.cut(kutu(U1 - 1, U1 + 0.5, P.KEL_Y0 - 1, P.KEL_Y1 + 1, TEL_W - 0.4, TEL_W + 0.4))
    # klemens/lehim cebi (dis yuz)
    s = s.cut(kutu(U1 + c - 5.0, U1 + c + 1, ym - P.KLEMENS_G / 2, ym + P.KLEMENS_G / 2,
                   TEL_W - P.KLEMENS_L / 2, TEL_W + P.KLEMENS_L / 2))
    return s


def _limit_z(x_p, theta_deg):
    """Kiris +x ucu theta_deg asagidayken kol alt yuzunun (w = KOL_ALT_W) x = x_p'deki z'si;
    egimli yuzeyin ped kenarinda (r = PAD_D/2, hinge'e dogru yuksek taraf degil, asagi taraf)
    girmemesi icin ped yaricapi kadar egim payi dusulur."""
    ps = math.radians(theta_deg)
    u_c = (x_p - P.KOL_ALT_W * math.sin(ps)) / math.cos(ps)
    z = P.H - u_c * math.sin(ps) + P.KOL_ALT_W * math.cos(ps)
    return z - (P.PAD_D / 2.0) * math.tan(ps)


def limit_ayagi(x_p=P.LIMIT_POST_X, theta_deg=P.LIMIT_THETA_DEG):
    """Kiris ucu +y limit ayagi (taban cercevesi, +x ucu; x'te simetrik). TEK sutun, +y alt kolunun altinda (ped |y|
    4.4..9.4; sutun LIMIT_POST_Y0..Y1 = 3.5..10.3, kol adaptoru y payi 1.5). -y temasi +x ucunda limit_kopru, -x ucunda
    limit_cifti (bu ayagin y aynasiyla tek parca) ile saglanir: servo govdesi -y tarafinda bu sutunun yerini isgal eder.
    Ustte tampon pedi cebi. Sutun tepesi, theta_deg limit acisinda kol alt yuzune pedin cikintisi kadar degecek
    sekilde hesaplanir."""
    z_ust = _limit_z(x_p, theta_deg) - PAD_CIKINTI
    yo = P.LIMIT_POST_PAD_Y
    hw = P.LIMIT_POST_HW   # sutun x yari genisligi (r_b = 250 biyeline payi birakir)
    s = kutu(x_p - 16.0, x_p + 16.0, -1.0, 12.0, 0.0, 4.0)
    s = s.union(kutu(x_p - hw, x_p + hw, P.LIMIT_POST_Y0, P.LIMIT_POST_Y1, 0.0, z_ust))
    s = s.cut(sil_z(P.PAD_D + 0.2, x_p, yo, z_ust - P.PAD_CEP, z_ust + 1))
    for dx in (-11.5, 11.5):
        s = s.cut(sil_z(P.M4_DELIK, x_p + dx, 6.0, -1, 5.0))
    return s


def limit_cifti(x_p=P.LIMIT_POST_X, theta_deg=P.LIMIT_THETA_DEG):
    """-x ucu (ToF ucu) cift yan limit ayagi: +y sutunu ve onun y aynasi (-y sutunu) tek rijit parca; ayaklar |y| < 1'de
    birlesir (tek tek ayaklar -1..12 ve -12..1 ust uste binerdi). x ve y'de simetrik; +x ucu +y sutunu ayri parcadir
    (limit_ayagi), -y sutunu orada kopruyle (limit_kopru) yapilir."""
    a = limit_ayagi(x_p, theta_deg)
    return a.union(a.mirror("XZ"))


def limit_kopru(x_p=P.LIMIT_KOPRU_X, theta_deg=P.LIMIT_THETA_DEG):
    """+x ucu -y limit koprusu (taban cercevesi). Servo govdesi (x 202.7..257.15, y -46.8..-2, z 30..50) ve kolu -y
    sutununun yerini tutar ve r_b'ye gore kayar (6 r_b'de x ~ 38..257.2'yi kaplar); tek serbest bolge x > 257.15 (kulak
    vida baslari 259.15'e erisir). Sutun x >= 260.5'te 10 x 8 mm, tepesinden 8.8 mm'lik kol servo govdesinin ve kolun
    (z_max 61, y >= -2) ustunden |y| 3.5..11.5'te alt kolun altina uzanir (kol 8 x 8.2 mm, z >= 62.5 yatak ust z 58'in
    ustunde). Kol ustu, kirisin limit acisindaki alt yuzune (w = KOL_ALT_W) paralel ve 1 mm altindadir (yalniz ped 1 mm
    cikar); ped cebi +y sutununun y aynasidir (|y| 6.9). Kol altinda 50 derece destek, ayak sutunun +x yaninda (2 x M4);
    sutun/destek/ayak y -11..-3 (yatak kenarina 1.0 mm). Baski: dik, destek yok."""
    ps = math.tan(math.radians(theta_deg))
    r = P.PAD_D / 2.0
    z_ust = _limit_z(x_p, theta_deg) - PAD_CIKINTI
    x0, x1 = P.LIMIT_KOPRU_X0, P.LIMIT_KOPRU_X0 + P.LIMIT_KOPRU_W
    x_t0 = x_p - (P.PAD_D + 0.2) / 2.0 - P.LIMIT_CEP_DUVAR
    z_b = P.LIMIT_KOPRU_ALT_Z
    z_egim = lambda x: z_ust - (x - (x_p + r)) * ps            # limit acisinda alt yuzun 1 mm altindaki dogru
    z_g = z_b - P.LIMIT_KOPRU_EGIM * (x0 - x_t0)
    ky0, ky1, y0, y1 = P.LIMIT_KOPRU_KOL_Y0, P.LIMIT_KOPRU_KOL_Y1, P.LIMIT_KOPRU_Y0, P.LIMIT_KOPRU_Y1
    kol = prizma_xz([(x_t0, z_b), (x_t0, z_ust), (x_p + r, z_ust), (x1, z_egim(x1)), (x1, z_b)], ky0, ky1)
    destek = prizma_xz([(x_t0, z_b), (x0 + 0.5, z_g - 0.5 * P.LIMIT_KOPRU_EGIM), (x0 + 0.5, z_b)], y0, ky1)
    s = kol.union(destek).union(kutu(x0, x1, y0, y1, 0.0, z_b + 0.5))
    s = s.union(kutu(x1, P.LIMIT_KOPRU_AYAK_X1, y0, P.LIMIT_KOPRU_AYAK_Y1, 0.0, 4.0))
    s = s.cut(sil_z(P.PAD_D + 0.2, x_p, -P.LIMIT_POST_PAD_Y, z_ust - P.PAD_CEP, z_ust + 1))
    for x in (P.LIMIT_KOPRU_AYAK_X1 - 14.0, P.LIMIT_KOPRU_AYAK_X1 - 5.0):
        s = s.cut(sil_z(P.M4_DELIK, x, (y0 + P.LIMIT_KOPRU_AYAK_Y1) / 2.0, -1, 5.0))
    return s


def limit_pedleri(x_p=P.LIMIT_POST_X, theta_deg=P.LIMIT_THETA_DEG, yo=P.LIMIT_POST_PAD_Y):
    """Limit ayagi pedi (referans, ayri parca degil: tampon_pad). yo = ped / cep merkezi y (-y koprusu icin eksi)."""
    z_ust = _limit_z(x_p, theta_deg) - PAD_CIKINTI
    return sil_z(P.PAD_D, x_p, yo, z_ust - P.PAD_CEP, z_ust - P.PAD_CEP + P.PAD_T)


def ped_yerinde():
    """+u ucu tampon plakasi pedi, cebinde (ped yuzu u = 255)."""
    return sil_x(P.PAD_D, 0.0, _wc(), U0 + P.PAD_CEP - P.PAD_T, U0 + P.PAD_CEP)


def tof_halka_yerinde():
    """+u ucunda ToF halkasi (kullanimda -u'ya aynalanir): bossun onunde."""
    u_h = P.tof_halka_yuzu_u()
    return sil_x(P.TOF_HALKA_OD, 0.0, _wc(), u_h, u_h + P.TOF_HALKA_T).cut(
        sil_x(P.TOF_PENCERE_D, 0.0, _wc(), u_h - 1, u_h + P.TOF_HALKA_T + 1))


def tampon_pad():
    """TPU / kaucuk tampon pedi (PAD_D x PAD_T)."""
    return sil_z(P.PAD_D, 0, 0, 0, P.PAD_T)


def tof_halka():
    """TPU / kaucuk ToF halkasi (pencere cevresi): ic cap pencere, dis cap TOF_HALKA_OD."""
    return sil_z(P.TOF_HALKA_OD, 0, 0, 0, P.TOF_HALKA_T).cut(
        sil_z(P.TOF_PENCERE_D, 0, 0, -1, P.TOF_HALKA_T + 1))
