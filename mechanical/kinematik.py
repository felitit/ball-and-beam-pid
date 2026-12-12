"""Servo kolu - biyel - ayar kolu mekanizmasinin duzlem kinematigi (x-z).

Gosterim model.md ile ayni: phi = servo acisi (kol ucu yukari pozitif), theta = kiris acisi
(+x ucu yukari pozitif), k_s = theta / phi ~ a / r_b. Biyel boyu L0 sabit: servo ekseni
(r_b - a, SERVO_Z) etrafinda kol ucu, kirisin ayar deligi (u = r_b, w = AYAR_DELIK_W) arasinda.
"""

import math

import params as P


def kol_ucu(r_b, phi_deg):
    p = math.radians(phi_deg)
    return (r_b - P.A_KOL + P.A_KOL * math.cos(p), P.SERVO_Z + P.A_KOL * math.sin(p))


def delik(r_b, theta_deg):
    t = math.radians(theta_deg)
    u, w = r_b, P.AYAR_DELIK_W
    return (u * math.cos(t) - w * math.sin(t), P.H + u * math.sin(t) + w * math.cos(t))


def biyel_boyu(r_b, phi_deg, theta_deg):
    a, b = kol_ucu(r_b, phi_deg), delik(r_b, theta_deg)
    return math.hypot(a[0] - b[0], a[1] - b[1])


def theta_kiris(r_b, phi_deg):
    """Biyel boyu L0 sabit kalacak sekilde kiris acisi (derece), ikiye bolme ile."""
    lo, hi = -40.0, 40.0
    f = lambda th: biyel_boyu(r_b, phi_deg, th) - P.BIYEL_L0
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if f(mid) > 0:
            hi = mid
        else:
            lo = mid
    return 0.5 * (lo + hi)


def tara(r_b, adim=1.0):
    """phi = -30..30 taramasi: [(phi, theta, biyel_egimi_derece)]."""
    n = int(round(P.SERVO_LIMIT_DEG / adim))
    sonuc = []
    for i in range(-n, n + 1):
        phi = i * adim
        th = theta_kiris(r_b, phi)
        a, b = kol_ucu(r_b, phi), delik(r_b, th)
        egim = math.degrees(math.atan2(abs(b[0] - a[0]), b[1] - a[1]))
        sonuc.append((phi, th, egim))
    return sonuc


def ozet(r_b):
    """k_s olcutleri: kucuk sinyal (0'da), en kucuk kareler (+-30 genelinde, orijinden),
    uc sekant (+-30). Dogrusallik: LS cizgisinden en buyuk sapma (derece)."""
    t = tara(r_b)
    pairs = [(p, th) for p, th, _ in t]
    ks_ls = sum(p * th for p, th in pairs) / sum(p * p for p, _ in pairs)
    e = 0.05
    ks_kucuk = (theta_kiris(r_b, e) - theta_kiris(r_b, -e)) / (2 * e)
    th30 = theta_kiris(r_b, P.SERVO_LIMIT_DEG)
    thm30 = theta_kiris(r_b, -P.SERVO_LIMIT_DEG)
    ks_sekant = (th30 - thm30) / (2 * P.SERVO_LIMIT_DEG)
    sapma = max(abs(th - ks_ls * p) for p, th in pairs)
    return {"ks_hedef": P.A_KOL / r_b, "ks_kucuk": ks_kucuk, "ks_ls": ks_ls,
            "ks_sekant": ks_sekant, "theta_max": max(abs(th) for _, th in pairs),
            "egim_max": max(e_ for _, _, e_ in t), "dogrusal_sapma": sapma,
            "l0_hata": max(abs(biyel_boyu(r_b, p, th) - P.BIYEL_L0) for p, th in pairs)}


def phi_icin_theta(r_b, theta_hedef_deg, phi_max=89.0):
    """theta_hedef icin gereken servo acisi (derece), ikiye bolme. Ulasilamazsa None."""
    lo, hi = 0.0, phi_max if theta_hedef_deg >= 0 else -phi_max
    sgn = 1.0 if theta_hedef_deg >= 0 else -1.0
    a, b = 0.0, sgn * phi_max
    if abs(theta_kiris(r_b, b)) < abs(theta_hedef_deg):
        return None
    for _ in range(60):
        m = 0.5 * (a + b)
        if abs(theta_kiris(r_b, m)) < abs(theta_hedef_deg):
            a = m
        else:
            b = m
    return 0.5 * (a + b)


def ks_tablosu():
    """out/ks_tablosu.md icerigi (Task 15 icin)."""
    s = []
    s.append("# Ayar kolu k_s tablosu (mekanik CAD, otomatik uretilir: `python uret.py`)")
    s.append("")
    s.append("Gosterim model.md ile ayni: phi = servo acisi, theta = kiris acisi, "
             "k_s = theta / phi ~ a / r_b. Isaret: pozitif phi = kol ucu yukari, pozitif theta = "
             "kirisin +x ucu yukari. Biyel boyu sabit (L0 = %.1f mm), servo ekseni x = r_b - a, "
             "z = %.0f mm, kol theta = 0'da yatay, biyel dusey." % (P.BIYEL_L0, P.SERVO_Z))
    s.append("")
    s.append("a = %.1f mm (servo kolu), ayar deligi menteşe ekseninin %.1f mm altinda, "
             "H = %.0f mm. Kumpas: 'delik merkezi - mil deligi merkezi' kiris boyunca u = r_b, "
             "dusey fark 10 mm; dogrudan uzaklik = sqrt(r_b^2 + 10^2)." %
             (P.A_KOL, -P.AYAR_DELIK_W, P.H))
    s.append("")
    s.append("| r_b (mm) | delik-eksen uzakligi (mm) | servo ekseni x (mm) | a (mm) | "
             "k_s = a/r_b | k_s (LS, +-30 deg) | phi(+10 deg kiris) | phi(-10 deg kiris) | "
             "theta(phi=+30) | theta(phi=-30) |")
    s.append("|---|---|---|---|---|---|---|---|---|---|")
    for r in P.R_B:
        o = ozet(r)
        pp, pm = phi_icin_theta(r, 10.0), phi_icin_theta(r, -10.0)
        f = lambda v: ("%.2f deg" % v) if v is not None else "ulasilamaz"
        pp_s = f(pp) + (" (>30 sinir disi)" if pp is not None and abs(pp) > P.SERVO_LIMIT_DEG else "")
        pm_s = f(pm) + (" (>30 sinir disi)" if pm is not None and abs(pm) > P.SERVO_LIMIT_DEG else "")
        s.append("| %.0f | %.2f | %.0f | %.1f | %.4f | %.4f | %s | %s | %.2f deg | %.2f deg |" % (
            r, math.hypot(r, P.AYAR_DELIK_W), r - P.A_KOL, P.A_KOL, o["ks_hedef"], o["ks_ls"],
            pp_s, pm_s, theta_kiris(r, P.SERVO_LIMIT_DEG), theta_kiris(r, -P.SERVO_LIMIT_DEG)))
    s.append("")
    s.append("Notlar: k_s (LS) = +-30 deg genelinde orijinden gecen en kucuk kareler egimi; kucuk "
             "sinyalde (phi ~ 0) k_s tam a/r_b'dir; kosinus ve delik ofseti nedeniyle +-30 deg "
             "uclarinda etkin k_s (sekant) %.1f-%.1f %% dusuktur. Servo +-30 deg sinirinda "
             "+-10 deg kiris yalniz r_b = 86'da (neredeyse) ulasilir; diger deliklerde ulasilabilir "
             "kiris acisi theta(phi = +-30) sutunundadir (k_s ile orantili, ~30*k_s). Delik 10 mm "
             "asagida oldugu icin iki yon simetrik degildir (r_b = 86: +10 deg icin 30.52 deg)." % (
                 min((1 - ozet(r)["ks_sekant"] / ozet(r)["ks_hedef"]) * 100 for r in P.R_B),
                 max((1 - ozet(r)["ks_sekant"] / ozet(r)["ks_hedef"]) * 100 for r in P.R_B)))
    s.append("")
    return "\n".join(s)
