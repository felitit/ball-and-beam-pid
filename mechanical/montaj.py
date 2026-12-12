"""Montaj: tum parcalar tasarim-ozeti.md section 3 konumlarinda.

Kullanim: python montaj.py [r_b] [servo_derece]  -> out/montaj.stl (+ .step, gitignore'da).
Fonksiyonlar kontrol.py tarafindan da kullanilir.

Cerceveler: taban cercevesi (x, y, z; taban ust yuzu z = 0) ve kiris cercevesi (u, y, w;
orijin mentese ekseni). Kiris grubu theta kadar doner (+x ucu yukari pozitif).
"""

import sys

import cadquery as cq

import params as P
from kinematik import biyel_boyu, delik, kol_ucu, theta_kiris
from parcalar.ayar import ayar_kolu
from parcalar.kablo import (kablo_dikme, kablo_gromet, kablo_kanali_a, kablo_kanali_b, kablo_kanali_kapak, klips_a,
                            klips_b, taban_ayagi)
from parcalar.elektronik import esp_plaka, kablo_tutucu, xh_plaka
from parcalar import rotil
from parcalar.mentese import kule, yatak_blogu
from parcalar.ray import cubuk_stok, tasiyici, tel_stok
from parcalar.servo import kol_adaptoru, servo_modeli, servo_yatagi
from parcalar.tunel import tunel
from parcalar.uc import (limit_ayagi, limit_cifti, limit_kopru, limit_pedleri, ped_yerinde, tel_kelepce,
                         tof_halka_yerinde, uc_blok_tampon, uc_blok_tof)
from yardimci import kutu, sil_y, sil_z


def kiris_grubu():
    """Kiris cercevesinde donen parcalar (theta = 0)."""
    L = P.L_KIRIS / 2.0
    g = {
        "kiris": kutu(-L, L, -P.KIRIS_G / 2, P.KIRIS_G / 2, P.KIRIS_ALT_W, P.KIRIS_UST_W),
        "tasiyici_arti": tasiyici(),
        "tasiyici_eksi": tasiyici().mirror("YZ"),
        "tunel_arti": tunel(),
        "tunel_eksi": tunel().mirror("YZ"),
        "cubuk": cubuk_stok(),
        "tel": tel_stok(),
        "yatak_arti": yatak_blogu(1),
        "yatak_eksi": yatak_blogu(-1),
        "ayar_kolu": ayar_kolu(),
        "uc_tampon": uc_blok_tampon(),
        "uc_tof": uc_blok_tof(),
        "kelepce_arti": tel_kelepce(),
        "kelepce_eksi": tel_kelepce().mirror("YZ"),
        "ped_arti": ped_yerinde(),
        "tof_halka": tof_halka_yerinde().mirror("YZ"),
    }
    # kablo yan klipsleri (-y yan yuzu): a = etek vidasi (u = +-70, +-180), b = uc blogu kilavuzu (u = +-260)
    for i, u in enumerate(P.KABLO_KLIPS_A_U, 1):
        g[f"kablo_klips_a_{i}"] = klips_a().translate((u, 0, 0))
    for i, u in enumerate(P.KABLO_KLIPS_B_U, 1):
        g[f"kablo_klips_b_{i}"] = klips_b().translate((u, 0, 0))
    return g


def kiris_yerlestir(shape, theta_deg):
    """Kiris cercevesinden taban cercevesine: theta (+x ucu yukari) kadar dondur, H'ye tasi."""
    return shape.rotate((0, 0, 0), (0, 1, 0), -theta_deg).translate((0, 0, P.H))


def kol_yerlestir(phi_deg, x_mil):
    """Servo kolu adaptoru: duzlem plaka (x, y) -> (x, z) duzlemine, phi kadar yukari."""
    s = kol_adaptoru().rotate((0, 0, 0), (1, 0, 0), 90)
    s = s.rotate((0, 0, 0), (0, 1, 0), -phi_deg)
    return s.translate((x_mil, 0, P.SERVO_Z))


def biyel_pimleri(r_b, phi_deg, theta_deg):
    """Iki rotil mafsal merkezi (x, z) ve kol -> ayar birim dogrultusu."""
    a = kol_ucu(r_b, phi_deg)
    b = delik(r_b, theta_deg)
    dx, dz = b[0] - a[0], b[1] - a[1]
    boy = (dx * dx + dz * dz) ** 0.5
    return a, b, (dx / boy, dz / boy), boy


def biyel_parcalari(r_b, phi_deg, theta_deg):
    """Itme cubugu (DIN 975, iki rotile e kadar girer) ve iki islevsel rotil (govde + top, y = BIYEL_Y)."""
    a, b, u, boy = biyel_pimleri(r_b, phi_deg, theta_deg)
    giris = P.ROTIL_A - P.ROTIL_CUBUK_E            # mafsal merkezinden cubuk ucuna
    cubuk = cq.Workplane("XY").add(cq.Solid.makeCylinder(
        P.BIYEL_D / 2, boy - 2.0 * giris, cq.Vector(a[0] + u[0] * giris, P.BIYEL_Y, a[1] + u[1] * giris),
        cq.Vector(u[0], 0, u[1])))
    return {"biyel": cubuk, "rotil_kol": rotil.birlesik(a, u), "rotil_ayar": rotil.birlesik(b, (-u[0], -u[1]))}


def taban_levhasi():
    """MDF taban: gromet delikleri matkapla (G1/G2a Ø12, G2b/G3 Ø8; frezeli oyuk yok)."""
    t = kutu(-P.TABAN_L / 2, P.TABAN_L / 2, -P.TABAN_G / 2, P.TABAN_G / 2, -P.TABAN_T, 0.0)
    for (x, y), d in ((P.GROMET_G1, P.GROMET_D), (P.GROMET_G2A, P.GROMET_D),
                      (P.GROMET_G2B, P.GROMET_KUCUK_D), (P.GROMET_G3, P.GROMET_KUCUK_D)):
        t = t.cut(sil_z(d, x, y, -P.TABAN_T - 1.0, 1.0))
    return t


def gromet_yerinde(x, y):
    """Gromet kovani: flans taban ustunde (z 0..1.5), tup MDF icinde (z -18..0)."""
    return kablo_gromet().mirror("XY").translate((x, y, P.GROMET_FLANS[1]))


def alt_tutucu(x, y, aci):
    """Taban altinda tutucu: plaka MDF alt yuzune (z = -18) oturur, halka asagida; z ekseni donusu aci (halka ekseni
    yol dogrultusunda)."""
    return kablo_tutucu().mirror("XY").rotate((0, 0, 0), (0, 0, 1), aci).translate((x, y, -P.TABAN_T))


def sabit_grup(r_b=200.0):
    """Taban cercevesinde sabit parcalar (servo grubu haric)."""
    g = {
        "taban": taban_levhasi(),
        "kule_arti": kule(),
        "kule_eksi": kule().mirror("XZ"),
        "mil": sil_y(3.0, 0, P.H, -(P.KULE_Y_IC + P.KULE_T + 3), P.KULE_Y_IC + P.KULE_T + 3),
        "limit_arti": limit_ayagi(),
        "limit_arti_ym": limit_kopru(),                       # +x ucu, -y: tek serbest bolgeden gecen kopru
        "limit_eksi": limit_cifti().mirror("YZ"),             # -x ucu: +y ve -y sutunu (tek parca)
        "limit_ped_arti": limit_pedleri(),
        "limit_ped_arti_ym": limit_pedleri(P.LIMIT_KOPRU_X, yo=-P.LIMIT_POST_PAD_Y),
        "limit_ped_eksi": limit_pedleri().mirror("YZ"),
        "limit_ped_eksi_ym": limit_pedleri(yo=-P.LIMIT_POST_PAD_Y).mirror("YZ"),
        "esp": esp_plaka().translate((P.ESP_X0, P.ESP_Y0, 0)),
        "xh_plaka": xh_plaka().translate((P.XH_X0 - P.XH_PAY_X, P.XH_Y0 - P.XH_PAY_Y, 0)),
        # kablo yollari (KABLO_KANALI_SPEC.md): USB halkasi, dikme, on oluk, grometler, ayaklar, taban alti tutuculari
        "kablo_usb_tutucu": kablo_tutucu().translate((P.TUTUCU_USB[0], P.TUTUCU_USB[1], 0)),
        "kablo_dikme": kablo_dikme(),
        "kablo_kanali_a": kablo_kanali_a(),
        "kablo_kanali_b": kablo_kanali_b(),
        "kablo_kanali_kapak": kablo_kanali_kapak(),
        "kablo_gromet_g1": gromet_yerinde(*P.GROMET_G1),
        "kablo_gromet_g2a": gromet_yerinde(*P.GROMET_G2A),
    }
    for i, (x, y, aci) in enumerate(P.KABLO_ALT_TUTUCU, 1):
        g[f"kablo_alt_tutucu_{i}"] = alt_tutucu(x, y, aci)
    for i, (x, y) in enumerate(P.TAB_AYAK_XY, 1):
        g[f"kablo_ayak_{i}"] = taban_ayagi().translate((x, y, -P.TABAN_T - P.TAB_AYAK[2]))
    return g


def servo_grubu(r_b, phi_deg):
    """Servo yatagi, servo govdesi, kol (phi'de). Mil x = r_b - a."""
    x = r_b - P.A_KOL
    return {
        "servo_yatagi": servo_yatagi().translate((x, 0, 0)),
        "servo": servo_modeli(x),
        "kol": kol_yerlestir(phi_deg, x),
    }


def montaj(r_b=200.0, phi_deg=0.0):
    """Tum montaj: {ad: solid} taban cercevesinde ve theta."""
    theta = theta_kiris(r_b, phi_deg)
    d = dict(sabit_grup(r_b))
    d.update(servo_grubu(r_b, phi_deg))
    for ad, s in kiris_grubu().items():
        d[ad] = kiris_yerlestir(s, theta)
    d.update(biyel_parcalari(r_b, phi_deg, theta))
    return d, theta


def main():
    r_b = float(sys.argv[1]) if len(sys.argv) > 1 else 200.0
    phi = float(sys.argv[2]) if len(sys.argv) > 2 else 0.0
    d, theta = montaj(r_b, phi)
    print(f"r_b = {r_b} mm, servo {phi} deg, kiris {theta:.3f} deg, "
          f"biyel boyu {biyel_boyu(r_b, phi, theta):.6f} mm, {len(d)} parca")
    birlesik = cq.Compound.makeCompound([s.val() for s in d.values()])
    import os
    os.makedirs("out", exist_ok=True)
    cq.exporters.export(cq.Workplane("XY").add(birlesik), "out/montaj.stl",
                        tolerance=0.05, angularTolerance=0.2)
    cq.exporters.export(cq.Workplane("XY").add(birlesik), "out/montaj.step")
    print("out/montaj.stl ve out/montaj.step yazildi")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
