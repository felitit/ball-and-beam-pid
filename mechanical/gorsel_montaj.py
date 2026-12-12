"""Gorsel montaj: SolidWorks'te acilacak, parca parca adlandirilmis ve renkli STEP.

Kullanim: python gorsel_montaj.py [r_b] [servo_derece]   (varsayilan 200, 0)
Cikti: out/gorsel/montaj_ayri.step + out/gorsel/PARCA_LISTESI.md (git'e girmez).

Yerlesim montaj.py'den import edilir (kopya yok). Burada yalniz (1) montaj anahtarlarinin
adi / kaynagi / malzemesi / rengi ve (2) satin alinan parcalarin YAKLASIK gorsel modelleri var.
Gorsel modeller isleve (kontrol.py) girmez; olculer params.py'deki DOGRULA sayilarindan,
yoksa tipik datasheet degerlerinden alinmistir.
"""

import os
import sys

import cadquery as cq

import params as P
from montaj import biyel_pimleri, kiris_yerlestir, montaj
from parcalar.mentese import ara_bilezik
from parcalar.servo import servo_x, servo_y
from parcalar.uc import TEL_W, TOF_KART_OLCU, TOF_KART_ON_U, U1, _wc, tof_kart_merkezi
from yardimci import kutu, sil_x, sil_y, sil_z

OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "gorsel")

# ------------------------------------------------------------------ RENKLER
RENK = {
    "pla_beyaz": ("beyaz", (0.93, 0.93, 0.90)),
    "pla_gri": ("acik gri", (0.62, 0.63, 0.65)),
    "petg_koyu": ("koyu gri", (0.17, 0.18, 0.20)),
    "tpu": ("siyah", (0.04, 0.04, 0.04)),
    "kiris": ("acik ahsap", (0.86, 0.70, 0.46)),
    "mdf": ("acik ahsap (MDF)", (0.76, 0.62, 0.42)),
    "celik": ("gumus", (0.76, 0.78, 0.81)),
    "tel": ("koyu gumus", (0.52, 0.53, 0.56)),
    "pirinc": ("sari", (0.86, 0.68, 0.18)),
    "servo": ("koyu gri / siyah", (0.10, 0.10, 0.12)),
    "boynuz": ("beyaz", (0.95, 0.95, 0.93)),
    "pcb_yesil": ("yesil", (0.05, 0.45, 0.22)),
    "pcb_mavi": ("mavi", (0.10, 0.28, 0.70)),
    "siyah": ("siyah", (0.07, 0.07, 0.07)),
    "metal_kutu": ("gumus (metal kalkan)", (0.80, 0.80, 0.82)),
    "breadboard": ("kirik beyaz", (0.92, 0.90, 0.84)),
    "klemens": ("mavi", (0.12, 0.36, 0.80)),
    "kondansator": ("koyu mavi", (0.08, 0.12, 0.35)),
}

# --------------------------------------------- montaj.py anahtari -> adlandirma
# anahtar: (ad, kaynak, malzeme, renk anahtari, aciklama)
BASILI, SATIN = "basili", "satin alinan"
ISIM = {
    # kiris grubu
    "kiris": ("kiris", SATIN, f"ahsap cita {P.L_KIRIS:g}x{P.KIRIS_G:g}x{P.KIRIS_T:g}", "kiris", ""),
    "tasiyici_arti": ("tasiyici_arti", BASILI, "PLA", "pla_beyaz", "ray tasiyici +x"),
    "tasiyici_eksi": ("tasiyici_eksi", BASILI, "PLA", "pla_beyaz", "ray tasiyici -x"),
    "tunel_arti": ("tunel_arti", BASILI, "PLA", "pla_gri", "tavan tuneli +x"),
    "tunel_eksi": ("tunel_eksi", BASILI, "PLA", "pla_gri", "tavan tuneli -x"),
    "cubuk": ("iletken_cubuk_3mm", SATIN, "pirinc cubuk 3 mm", "pirinc", "algilama rayi"),
    "tel": ("tel_Ni80_0.32mm", SATIN, "Ni80 tel 28 GA (0.32 mm)", "tel", "direnc teli"),
    "yatak_arti": ("yatak_blogu_arti", BASILI, "PLA", "pla_gri", "kiris alti 623ZZ blogu +y"),
    "yatak_eksi": ("yatak_blogu_eksi", BASILI, "PLA", "pla_gri", "kiris alti 623ZZ blogu -y"),
    "ayar_kolu": ("ayar_kolu", BASILI, "ABS/PETG", "petg_koyu", "r_b delik siralari"),
    "uc_tampon": ("uc_blok_tampon", BASILI, "PLA", "pla_beyaz", "+x durdurma plakasi"),
    "uc_tof": ("uc_blok_tof", BASILI, "PLA", "pla_beyaz", "-x durdurma plakasi + ToF braketi"),
    "kelepce_arti": ("tel_kelepce_arti", BASILI, "PLA", "pla_gri", "+x tel ucu kelepcesi"),
    "kelepce_eksi": ("tel_kelepce_eksi", BASILI, "PLA", "pla_gri", "-x tel ucu kelepcesi"),
    "ped_arti": ("tampon_pedi_kiris", BASILI, "TPU", "tpu", "+x plaka tampon pedi 5x3"),
    "tof_halka": ("tof_halka", BASILI, "TPU", "tpu", "ToF pencere halkasi 13/16x1"),
    "kablo_klips_a_1": ("kablo_klips_a_1", BASILI, "PLA", "pla_gri", "kiris -y yan klipsi a, u = -180 (5 adetten 1'i)"),
    "kablo_klips_a_2": ("kablo_klips_a_2", BASILI, "PLA", "pla_gri", "kiris -y yan klipsi a, u = -70"),
    "kablo_klips_a_3": ("kablo_klips_a_3", BASILI, "PLA", "pla_gri", "kiris -y yan klipsi a, u = +70"),
    "kablo_klips_a_4": ("kablo_klips_a_4", BASILI, "PLA", "pla_gri", "kiris -y yan klipsi a, u = +180 (5. yedek)"),
    "kablo_klips_b_1": ("kablo_klips_b_1", BASILI, "PLA", "pla_gri", "kiris -y yan klipsi b, u = -260 (3 adetten 1'i)"),
    "kablo_klips_b_2": ("kablo_klips_b_2", BASILI, "PLA", "pla_gri", "kiris -y yan klipsi b, u = +260 (3. yedek)"),
    # sabit grup
    "taban": ("taban", SATIN, f"MDF {P.TABAN_L:g}x{P.TABAN_G:g}x{P.TABAN_T:g}", "mdf", "yerelden kesilir"),
    "kule_arti": ("mentese_kule_arti", BASILI, "PLA", "pla_gri", ""),
    "kule_eksi": ("mentese_kule_eksi", BASILI, "PLA", "pla_gri", ""),
    "mil": ("mil_M3x55", SATIN, "celik M3 vida/mil", "celik", "623ZZ mili"),
    "limit_arti": ("limit_ayagi_arti", BASILI, "PLA", "pla_gri", "+y sutun, +x uc"),
    "limit_arti_ym": ("limit_koprusu", BASILI, "PLA", "pla_gri", "-y sutun, +x uc: servo gövdesi ve kolun ustunden gecen kopru (portal)"),
    "limit_eksi": ("limit_ayagi_cifti", BASILI, "PLA", "pla_gri", "-x uc, ikiz parca: +y ve -y sutunu tek rijit"),
    "limit_ped_arti": ("limit_pedi_arti", BASILI, "TPU", "tpu", "limit ayagi pedi +x"),
    "limit_ped_eksi": ("limit_pedi_eksi", BASILI, "TPU", "tpu", "limit ayagi pedi -x (+y sutun)"),
    "limit_ped_arti_ym": ("limit_pedi_koprusu", BASILI, "TPU", "tpu", "limit koprusu pedi +x (-y sutun)"),
    "limit_ped_eksi_ym": ("limit_pedi_eksi_ym", BASILI, "TPU", "tpu", "limit ayagi pedi -x (-y sutun)"),
    "esp": ("esp32_plaka", BASILI, "PLA", "pla_gri", "ESP32/breadboard plakasi 182x62.7x3 (vidasiz)"),
    "kablo_usb_tutucu": ("kablo_usb_tutucu", BASILI, "PLA", "pla_gri", "C klips Ø9, USB (5 adetten 1'i)"),
    "kablo_alt_tutucu_1": ("kablo_alt_tutucu_1", BASILI, "PLA", "pla_gri", "C klips, taban alti yol U1 (5 adetten 2'si)"),
    "kablo_alt_tutucu_2": ("kablo_alt_tutucu_2", BASILI, "PLA", "pla_gri", "C klips, taban alti yol U1 (5 adetten 3'u)"),
    "kablo_alt_tutucu_3": ("kablo_alt_tutucu_3", BASILI, "PLA", "pla_gri", "C klips, taban alti yol U2 (5 adetten 4'u; 5. yedek)"),
    "kablo_dikme": ("kablo_dikme", BASILI, "PLA", "pla_gri", "kablo dikmesi D1: dusey kanal Ø9.4, 2 x ahsap vidasi 4x14"),
    "kablo_kanali_a": ("kablo_kanali_a", BASILI, "PLA", "pla_gri", "on oluk a (XH cikisi), kapakli"),
    "kablo_kanali_b": ("kablo_kanali_b", BASILI, "PLA", "pla_gri", "on oluk b (servo yatagi onu), ustu acik, G3 deligi"),
    "kablo_kanali_kapak": ("kablo_kanali_kapak", BASILI, "PLA", "pla_beyaz", "on oluk a kayar kapagi"),
    "kablo_gromet_g1": ("kablo_gromet_g1", BASILI, "PLA", "pla_beyaz", "MDF gromet G1 (3 adetten 1'i; 1 yedek)"),
    "kablo_gromet_g2a": ("kablo_gromet_g2a", BASILI, "PLA", "pla_beyaz", "MDF gromet G2a (3 adetten 2'si)"),
    "kablo_ayak_1": ("kablo_ayak_1", BASILI, "PLA", "pla_gri", "taban ayagi (-x, -y)"),
    "kablo_ayak_2": ("kablo_ayak_2", BASILI, "PLA", "pla_gri", "taban ayagi (-x, +y)"),
    "kablo_ayak_3": ("kablo_ayak_3", BASILI, "PLA", "pla_gri", "taban ayagi (+x, -y)"),
    "kablo_ayak_4": ("kablo_ayak_4", BASILI, "PLA", "pla_gri", "taban ayagi (+x, +y)"),
    "xh_plaka": ("xh_plaka", BASILI, "PLA", "pla_gri", "XH-M401 plakasi 81x53x7 (cep 61x41, vidasiz)"),
    # servo grubu
    "servo_yatagi": ("servo_yatagi", BASILI, "ABS/PETG", "petg_koyu", "uzun yuvali ayak"),
    "servo": ("servo_MG996R", SATIN, "MG996R govde (referans)", "servo", ""),
    "kol": ("servo_kolu_adaptoru", BASILI, "ABS/PETG", "petg_koyu", "a = 30 mm"),
    # biyel
    "biyel": ("biyel_M3_saplama", SATIN, "M3 disli cubuk (celik)", "celik", "itme cubugu"),
    "rotil_kol": ("rotil_M3_kol", SATIN, "M3 rotil govdesi", "celik", "servo kolu ucu"),
    "rotil_ayar": ("rotil_M3_ayar", SATIN, "M3 rotil govdesi", "celik", "ayar kolu ucu"),
}


# ========================================================== GORSEL MODELLER
# Hepsi yaklasik/datasheet, kumpasla dogrula. Yerlesimleri kendi ana parcalarinin cebine gore.

def bilye():
    # yaklasik/datasheet, kumpasla dogrula: 15 mm celik bilye, ray ustunde u = 0 (kiris cercevesi)
    yc, wc = P.bilye_merkezi()
    return cq.Workplane("XY").sphere(P.BILYE_R).translate((0, yc, wc))


def rulman_623zz(isaret):
    # yaklasik/datasheet, kumpasla dogrula: 623ZZ 3x10x4; yuva tabaninda (y = YATAK_Y1 - 4.2 .. +4)
    y0 = P.YATAK_Y1 - P.RULMAN_YUVA_DER
    r = (cq.Workplane("XZ").circle(P.RULMAN_D / 2).circle(1.5).extrude(-P.RULMAN_B)
         .translate((0, y0, P.H)))
    return r.mirror("XZ") if isaret < 0 else r


def tof_vl53l0x():
    # CJMCU-530 (VL53L0X) karti TOF_KART_OLCU = 10.63 x 13.42 (kumpas); kalinlik ve sensor yuksekligi
    # olculecek (params.OLCULECEK); sensor 4.4x2.4 (datasheet) pencere ekseninde (y 0, w wc), kart tof_kart_merkezi'nde.
    # Kartta baslik yok: 4 ped (VIN, GND, SCL, SDA; XSHUT yok) kisa kenarda, pinler asagida, y yonunde tek sira
    # (soldan saga = +y); kablolar arka yuzden pedlere lehimlenir. +u tarafinda kurulur, -x ucuna mirror edilir.
    wc = _wc()
    u0, t = TOF_KART_ON_U, P.TOF_PCB_T            # kart on yuzu 0.8 mm on dudaga yaslanir
    ky, kw = TOF_KART_OLCU[0] / 2, TOF_KART_OLCU[1] / 2
    yk, wk = tof_kart_merkezi(wc)
    pcb = kutu(u0, u0 + t, yk - ky, yk + ky, wk - kw, wk + kw)
    # montaj deligi (sol ust kose, yaklasik O3, foto) ve sensor ustunde 2 kucuk ped (XSHUT/GPIO1; baglanmaz, duz)
    delik = (cq.Workplane("YZ").workplane(offset=u0 - 1.0).center(yk - ky + 1.7, wk + kw - 1.7)
             .circle(1.5).extrude(t + 2.0))
    pcb = pcb.cut(delik)
    xshut = None
    for y_ped in (-1.27, 1.27):
        ped = kutu(u0 - 0.1, u0, y_ped - 0.45, y_ped + 0.45, wk + kw - 1.0 - 0.45, wk + kw - 1.0 + 0.45)
        xshut = ped if xshut is None else xshut.union(ped)
    sensor = kutu(u0 - P.TOF_SENSOR_H, u0, -1.2, 1.2, wc - 2.2, wc + 2.2)
    w_ped = wk - kw + 1.27                      # pin ekseni: kart alt kenarindan 1.27
    baslik = None
    for k in range(P.TOF_BASLIK_N):
        y_ped = yk + (k - (P.TOF_BASLIK_N - 1) / 2.0) * 2.54
        ped = kutu(u0 + t, u0 + t + 2.3, y_ped - 0.6, y_ped + 0.6, w_ped - 0.6, w_ped + 0.6)
        baslik = ped if baslik is None else baslik.union(ped)
    m = lambda s: s.mirror("YZ")
    return {"tof_VL53L0X_kart": (m(pcb), "pcb_mavi"),
            "tof_VL53L0X_sensor": (m(sensor), "siyah"),
            "tof_VL53L0X_baslik": (m(baslik), "siyah"),
            "tof_VL53L0X_xshut_pedleri": (m(xshut), "siyah")}


def klemens():
    # yaklasik/datasheet, kumpasla dogrula: 2'li 5.08 mm vidali klemens 10.2x6.8 (cep 10.4x7), 6 mm boy,
    # kelepce cebine oturur (+u); cep tabani u = U1 + c - 5.
    c = P.TEL_KELEPCE[2]
    ym = (P.KEL_Y0 + P.KEL_Y1) / 2.0
    u0 = U1 + c - 5.0 + 0.1
    return kutu(u0, u0 + 6.0, ym - 3.4, ym + 3.4, TEL_W - 5.1, TEL_W + 5.1)


ADS_X_BOSLUK = 14.0      # ESP kartinin +x ucundan ADS kartina bosluk (3V3 koprusu: 2 x R7 yay icin >= 14 mm kosu)
ADS_BASLIK_DY = 13.97    # ADS baslik satiri, cy'ye gore y: +y yarisinin dis (5.) delik sirasi (3.81 + 4 x 2.54)


def esp_takimi():
    """ESP takimi esp32_plaka uzerinde, olculer params'tan: breadboard BB_L x BB_G x BB_H (830 nokta, 164 mm),
    NodeMCU-32S ESP_KART_L x ESP_KART_G (48.26 x 25.4; USB Micro -x ucunda, WROOM modulu +x ucunda), iki
    pin sirasi ESP_SIRA_ARALIK (22.86) arayla; ADS1115 (28 x 17, datasheet) basligi x boyunca, +x yaninda.
    Breadboard plakada ortali, ayaklar (z = ESP_AYAK_H) uzerinde. Delik izgarasi hizasi olculecek."""
    lx, ly, t = P.ESP_PLAKA
    cx, cy = P.ESP_X0 + lx / 2.0, P.ESP_Y0 + ly / 2.0
    z0 = t + P.ESP_AYAK_H                      # breadboard alt yuzu
    bx0, by0 = cx - P.BB_L / 2.0, cy - P.BB_G / 2.0
    z1 = z0 + P.BB_H                           # breadboard ust yuzu
    bb = kutu(bx0, bx0 + P.BB_L, by0, by0 + P.BB_G, z0, z1)
    bb = bb.cut(kutu(bx0 - 1, bx0 + P.BB_L + 1, cy - 3.8, cy + 3.8, z1 - 1.0, z1 + 1))   # orta oluk (7.62)
    d = {"breadboard": (bb, "breadboard")}
    ex0, ez = bx0 + 2.0, z1 + 2.5              # ESP kart basi, kart alt yuzu (basliklar breadboard'a girer)
    kl, kg = P.ESP_KART_L, P.ESP_KART_G
    yari = P.ESP_SIRA_ARALIK / 2.0
    d["esp32_kart"] = (kutu(ex0, ex0 + kl, cy - kg / 2.0, cy + kg / 2.0, ez, ez + 1.6), "pcb_yesil")
    bas = None
    for sgn in (1, -1):                        # 19 pin x 2.54 = 48.26: basliklar kart boyunca
        b = kutu(ex0, ex0 + 19 * 2.54, cy + sgn * yari - 1.27, cy + sgn * yari + 1.27, z1, ez)
        bas = b if bas is None else bas.union(b)
    d["esp32_basliklar"] = (bas, "siyah")
    d["esp32_WROOM_modul"] = (kutu(ex0 + kl - 18.0, ex0 + kl, cy - 12.75, cy + 12.75,
                                    ez + 1.6, ez + 1.6 + 3.0), "metal_kutu")
    d["esp32_USB"] = (kutu(ex0 - 1.5, ex0 + 4.2, cy - 3.75, cy + 3.75, ez + 1.6, ez + 1.6 + 2.5),
                      "metal_kutu")
    # ADS1115: 28 (x) x 17 (y); 10 pinli baslik x boyunca (her pin ayri sutunda), kartin -y kenarinda,
    # breadboard +y yarisinin dis deliginde; kart +y yone (disariya) uzanir, ic delikler kablo icin serbest
    ax0, ads_y = ex0 + kl + ADS_X_BOSLUK, cy + ADS_BASLIK_DY
    d["ads1115_kart"] = (kutu(ax0, ax0 + 28.0, ads_y - 1.27, ads_y - 1.27 + 17.0, ez, ez + 1.6), "pcb_mavi")
    d["ads1115_baslik"] = (kutu(ax0 + 1.27, ax0 + 1.27 + 25.4, ads_y - 1.27, ads_y + 1.27, z1, ez), "siyah")
    d["ads1115_cip"] = (kutu(ax0 + 20.0, ax0 + 24.0, ads_y + 6.0, ads_y + 9.0, ez + 1.6, ez + 2.5), "siyah")
    return d


def xh_m401():
    """XH-M401 termostat modulu (61 x 41, yaklasik): xh_plaka cebinde, plaka ustunde; PCB + role + klemens.
    XH_H = 27 tum modul yuksekligi (kullanici verisi); hangi bilesen oldugu kaynakta yok: yalniz PCB + role +
    klemens cizilir. Klemens yonu/adimi olculecek (XH_KLEMENS)."""
    x0, y0, z0 = P.XH_X0, P.XH_Y0, P.XH_PLAKA_T
    pcb = kutu(x0, x0 + P.XH_L, y0, y0 + P.XH_G, z0, z0 + 1.6)
    role = kutu(x0 + 4.0, x0 + 4.0 + 19.0, y0 + P.XH_G - 4.0 - 15.5, y0 + P.XH_G - 4.0, z0 + 1.6, z0 + 1.6 + 15.3)
    klem = kutu(x0 + P.XH_L - 22.0, x0 + P.XH_L - 2.0, y0 + 2.0, y0 + 2.0 + 10.0, z0 + 1.6, z0 + 1.6 + 10.0)
    return {"xh_m401_kart": (pcb, "pcb_mavi"), "xh_m401_role": (role, "pcb_mavi"),
            "xh_m401_klemens": (klem, "klemens")}


# ------------------------------------------- SERVO KABLOSU / KONDANSATOR (servo yani)
# kablolama.md 1.3 ve 6: 1000 uF kondansator servo konnektorune <= 10 cm (oneri). Servo kablo
# cikisi (VARSAYIM: DOGRULANMADI, kumpasla dogrula): kasanin alt yuzunde (-y), -x ucuna yakin,
# V+ / GND / sinyal x yonunde SERVO_KABLO_ADIM arayla.
SERVO_KABLO_D = P.SERVO_KABLO_D   # servo gucu (V+ / GND) yalitimli cap (params, olculecek; kablolama.md 5)
SERVO_KABLO_ADIM = 3.5     # cikis noktalari araligi: kablo capi + pay (cakisma yok)
SERVO_KABLO_X_OFS = 4.0    # V+ cikisi, govdenin -x ucundan (VARSAYIM)
SERVO_KABLO_R = 5.0 * SERVO_KABLO_D                       # min bukum yaricapi (5 x cap)
KOND_D, KOND_H = P.KOND_D, P.KOND_H                       # 1000 uF 16 V elektrolitik 10 x 16 (params)
KOND_BACAK_D, KOND_BACAK_BOY = P.KOND_BACAK_D, 6.0        # bacaklar tabana kadar uzun: kablo alttan baglanir
KOND_BACAK_ARALIK = P.KOND_BACAK_ARALIK                   # radyal bacak araligi 5.0 (params, olculecek)
KOND_LEHIM_Z = KOND_BACAK_BOY / 2.0                       # kablolarin bacaga baglandigi yukseklik
KOND_KABLO_DUZ = 2.0                                      # servo kablosu bacaga varmadan once duz pay


def servo_kablo_cikisi(r_b):
    """Servo V+ kablo cikis noktasi (x, y, z); GND = x - ADIM, sinyal = x + ADIM."""
    x0 = (r_b - P.A_KOL) + servo_x()[0]
    return (x0 + SERVO_KABLO_X_OFS, servo_y()["alt"], P.SERVO_Z)


def kondansator_konumu(r_b):
    """Kondansator merkezi (x, y): taban ustunde, servo kablo cikisinin -x / -y yaninda.
    y: V+ kablosu cikis yuzunden SERVO_KABLO_R kadar disarida asagi iner (tam yay), V+ bacagi o cizgide,
       GND bacagi ADIM kadar daha disarida -> merkez bu ikisinin ortasi. Servo yatagi ayagi (AYAK_Y0)
       ve taban kenari (-TABAN_G/2) arasindaki seride kalir.
    x: V+ kablosu asagi inip -x'e doner (R = SERVO_KABLO_R + ADIM, GND ile ic ice); bacak yuzu,
       yaydan KOND_KABLO_DUZ duz payla sonra gelir. Kol suprme alani (|y| <= 2.5) uzakta."""
    xe, y0, _ = servo_kablo_cikisi(r_b)
    y_v = y0 - SERVO_KABLO_R
    ky = y_v - KOND_BACAK_ARALIK / 2.0
    kx = xe - (SERVO_KABLO_R + SERVO_KABLO_ADIM) - KOND_KABLO_DUZ - KOND_BACAK_D / 2.0
    # on oluk b ile ayni y seridinde; r_b = 200'de dogal kx 146.1 oluga girer. Kondansator, K21/K22/K06'nin oluk b
    # cikisi dogrulanmis r_b = 250 yerinde (kx 196.1) sabit kalir; servo guc kablolari (K01/K02) +x'e uzayip geri doner.
    return max(kx, KOND_X_MIN), ky


KOND_X_MIN = 196.1   # r_b = 250 dogal kx (oluk b kulagi 158.6'da biter; daha yakin yerde K22 kulaga oturur)


def kondansator_servo_yani(r_b):
    """1000 uF kondansator + 2 bacak (bacaklar y yonunde sirali: +y bacak (+), -y bacak (-): VARSAYIM)."""
    kx, ky = kondansator_konumu(r_b)
    govde = (cq.Workplane("XY").workplane(offset=KOND_BACAK_BOY).center(kx, ky)
             .circle(KOND_D / 2.0).extrude(KOND_H))
    bacak = None
    for sgn in (1, -1):
        b = sil_z(KOND_BACAK_D, kx, ky + sgn * KOND_BACAK_ARALIK / 2.0, 0.0, KOND_BACAK_BOY)
        bacak = b if bacak is None else bacak.union(b)
    return {"kondansator_1000uF": (govde, "kondansator"), "kondansator_bacak": (bacak, "celik")}


def ara_bilezik_yerlestir(isaret):
    """parcalar.mentese.ara_bilezik (z ekseni, 0..ARA_BILEZIK) -> mentese ekseni (y), rulman dis yuzunden
    (|y| = YATAK_Y1 - RULMAN_YUVA_DER + RULMAN_B) kule ic yuzune (|y| = KULE_Y_IC); isaret < 0: -y."""
    y0 = P.YATAK_Y1 - P.RULMAN_YUVA_DER + P.RULMAN_B
    b = ara_bilezik().rotate((0, 0, 0), (1, 0, 0), -90).translate((0, y0, P.H))
    return b.mirror("XZ") if isaret < 0 else b


def servo_boynuz(r_b):
    # yaklasik/datasheet, kumpasla dogrula: stok MG996R boynuzu Ø22x2.5, kol adaptorunun altinda
    x = r_b - P.A_KOL
    y1 = -P.KOL_T / 2.0
    return sil_y(22.0, x, P.SERVO_Z, y1 - P.BOYNUZ_T, y1).cut(sil_y(6.0, x, P.SERVO_Z, y1 - P.BOYNUZ_T - 1, y1 + 1))


def rotil_saplama(x, z):
    # yaklasik/datasheet, kumpasla dogrula: rotil bilye saplamasi M3, kol/ayar kolu deliginden gecer
    return sil_y(3.0, x, z, -P.KOL_T / 2.0 - 0.5, P.KOL_T / 2.0)


# ================================================================== MONTAJ
def yeni_parcalar(r_b, theta):
    """(ad, shape, kaynak, malzeme, renk, aciklama) listesi: satin alinan gorsel parcalar."""
    yer = lambda s: kiris_yerlestir(s, theta)
    kl = klemens()
    p = [("bilye", yer(bilye()), SATIN, "celik bilye Ø15", "celik", "ray ustunde u = 0"),
         ("rulman_623ZZ_1", rulman_623zz(1), SATIN, "623ZZ 3x10x4", "celik", "+y yatak blogunda"),
         ("rulman_623ZZ_2", rulman_623zz(-1), SATIN, "623ZZ 3x10x4", "celik", "-y yatak blogunda"),
         ("klemens_arti", yer(kl), SATIN, "2'li 5.08 klemens", "klemens", "+x kelepce cebinde"),
         ("klemens_eksi", yer(kl.mirror("YZ")), SATIN, "2'li 5.08 klemens", "klemens",
          "-x kelepce cebinde"),
         ("servo_boynuz", servo_boynuz(r_b), SATIN, "servo boynuzu (plastik)", "boynuz",
          "servo ile gelir"),
         ]
    for ad, isaret in (("ara_bilezik_arti", 1), ("ara_bilezik_eksi", -1)):
        p.append((ad, ara_bilezik_yerlestir(isaret), BASILI, "PLA", "pla_beyaz",
                  "kule ic yuzu - 623ZZ arasi distans (4 adetten 2'si; 2 yedek)"))
    return p


def eklenecekler(r_b, phi_deg):
    d, theta = montaj(r_b, phi_deg)
    eksik = set(d) - set(ISIM)
    assert not eksik, f"ISIM tablosunda yok: {eksik}"
    liste = []
    for key, shape in d.items():
        ad, kaynak, malzeme, renk, ac = ISIM[key]
        liste.append((ad, shape, kaynak, malzeme, renk, ac))
    liste += yeni_parcalar(r_b, theta)
    # rotil saplamalari: kinematik mafsal merkezlerinden (govde + saft agirlik merkezi pimde degil)
    pim_kol, pim_ayar, _, _ = biyel_pimleri(r_b, phi_deg, theta)
    for ad, c in (("rotil_saplama_kol", pim_kol), ("rotil_saplama_ayar", pim_ayar)):
        liste.append((ad, rotil_saplama(c[0], c[1]), SATIN, "M3 rotil bilye saplamasi", "celik",
                      "kol deligine girer"))
    for ad, (shape, renk) in tof_vl53l0x().items():
        liste.append((ad, kiris_yerlestir(shape, theta), SATIN, "VL53L0X kart (CJMCU-530)", renk,
                      "-x ToF braketinde"))
    for ad, (shape, renk) in esp_takimi().items():
        mal = {"breadboard": "breadboard 830 nokta 164x55.7x8.5", "esp32_kart": "ESP32 NodeMCU-32S 48.26x25.4",
               "ads1115_kart": "ADS1115 modulu"}.get(ad, "elektronik")
        liste.append((ad, shape, SATIN, mal, renk, "esp32_plaka uzerinde"))
    for ad, (shape, renk) in xh_m401().items():
        mal = {"xh_m401_kart": "XH-M401 termostat modulu 61x41", "xh_m401_klemens": "klemens"}.get(ad, "role")
        liste.append((ad, shape, SATIN, mal, renk, "xh_plaka cebinde (yaklasik)"))
    for ad, (shape, renk) in kondansator_servo_yani(r_b).items():
        liste.append((ad, shape, SATIN, "1000 uF 16 V elektrolitik", renk,
                      "taban uzerinde, servo kablo cikisina <= 100 mm (kablolama.md 1.3)"))
    return liste, theta


def parca_listesi_yaz(liste, r_b, phi):
    sat = [f"# Gorsel montaj parca listesi (r_b = {r_b:g}, servo {phi:g} derece)", "",
           "Otomatik uretilir: `python gorsel_montaj.py`. Satin alinan parcalarin modelleri YAKLASIKTIR "
           "(datasheet/tipik deger), kumpasla dogrula. Git'e girmez.", "",
           "| ad | kaynak | malzeme | renk | not |", "|---|---|---|---|---|"]
    for ad, _, kaynak, malzeme, renk, ac in liste:
        sat.append(f"| {ad} | {kaynak} | {malzeme} | {RENK[renk][0]} | {ac} |")
    with open(os.path.join(OUT_DIR, "PARCA_LISTESI.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(sat) + "\n")


# ============================================= HAREKET (SolidWorks mate icin)
HAREKET_DOSYALARI = ["01_sabit_taban", "02_kiris_grubu", "03_servo_kolu", "04_biyel",
                     "05_mentese_mili", "06_bilye"]
_G3 = {"servo_kolu_adaptoru", "servo_boynuz"}
_G4 = {"biyel_M3_saplama", "rotil_M3_kol", "rotil_M3_ayar", "rotil_saplama_kol", "rotil_saplama_ayar"}
_G5 = {"mil_M3x55", "rulman_623ZZ_1", "rulman_623ZZ_2", "ara_bilezik_arti", "ara_bilezik_eksi"}
_G6 = {"bilye"}
_G1 = ({"taban", "mentese_kule_arti", "mentese_kule_eksi", "servo_yatagi", "servo_MG996R",
        "limit_ayagi_arti", "limit_ayagi_cifti", "limit_koprusu", "limit_pedi_arti", "limit_pedi_eksi",
        "limit_pedi_koprusu", "limit_pedi_eksi_ym",
        "esp32_plaka", "kablo_usb_tutucu", "kablo_alt_tutucu_1", "kablo_alt_tutucu_2", "kablo_alt_tutucu_3",
        "kablo_dikme", "kablo_kanali_a", "kablo_kanali_b", "kablo_kanali_kapak", "kablo_gromet_g1", "kablo_gromet_g2a",
        "kablo_ayak_1", "kablo_ayak_2", "kablo_ayak_3", "kablo_ayak_4", "xh_plaka",
        "kondansator_1000uF", "kondansator_bacak"} | set(esp_takimi()) | set(xh_m401()))


def hareket_gruplari(liste):
    """Liste -> 6 rijit grup (ad kumeleri); 02 = geri kalan her sey (kiris tarafi)."""
    gruplar = [set() for _ in range(6)]
    for ad, *_ in liste:
        k = next((i for i, g in ((0, _G1), (2, _G3), (3, _G4), (4, _G5), (5, _G6)) if ad in g), 1)
        gruplar[k].add(ad)
    return gruplar


def hareket_yaz(r_b):
    """out/gorsel/hareket/: dinlenme pozunda (theta = 0, phi = 0) 6 rijit grup, ayni global
    koordinat + MATES.md. Her dosya tek parca / cok govdeli STEP (renk/ad yok)."""
    klasor = os.path.join(OUT_DIR, "hareket")
    os.makedirs(klasor, exist_ok=True)
    liste, theta = eklenecekler(r_b, 0.0)
    assert abs(theta) < 1e-6, theta
    gruplar = hareket_gruplari(liste)
    assert sum(len(g) for g in gruplar) == len(liste)
    sonuc = []
    for dosya, g in zip(HAREKET_DOSYALARI, gruplar):
        solids = [o for ad, shape, *_ in liste if ad in g for o in shape.vals()]
        yol = os.path.join(klasor, dosya + ".step")
        cq.exporters.export(cq.Workplane("XY").add(cq.Compound.makeCompound(solids)), yol)
        sonuc.append((dosya, len(g), cq.importers.importStep(yol).solids().size()))
    mates_yaz(klasor, r_b, sonuc)
    return sonuc


def mates_yaz(klasor, r_b, sonuc):
    from kinematik import delik, kol_ucu, phi_icin_theta, theta_kiris
    from parcalar.servo import servo_y
    sy = servo_y()
    xs, a = r_b - P.A_KOL, P.A_KOL
    yk = P.KULE_Y_IC + P.KULE_T + 3.0
    ornek = [(phi, theta_kiris(r_b, phi)) for phi in (0.0, 15.0, -15.0)]
    ph10 = phi_icin_theta(r_b, 10.0)
    b0 = delik(r_b, 0.0)
    k0 = kol_ucu(r_b, 0.0)
    byc, bwc = P.bilye_merkezi()
    yb0, yb1 = P.BIYEL_Y - P.ROTIL_GOV_B / 2, P.BIYEL_Y + P.ROTIL_GOV_B / 2
    s = [f"# SolidWorks mate rehberi (r_b = {r_b:g} mm, dinlenme: theta = 0, phi = 0)", "",
         "Otomatik uretilir (`python gorsel_montaj.py`); git'e girmez. Sayilar params.py / kinematik.py'den.", "",
         "Koordinat: taban cercevesi, mm; x kiris boyu (mentese x = 0), y kirise dik yatay, z yukari, taban ust "
         "yuzu z = 0. STEP koordinati SolidWorks'te degismez (Z-up). **Yerlestirme:** her dosyayi 'Insert "
         "Components' ile ekleyip tiklamadan yesil onay ver: parca orijine oturur, mate'siz serbest kalir, "
         "hepsi montaj konumunda gorunur.", "",
         "**Isaret kurali:** phi (servo kolu) ve theta (kiris) pozitifi = +x ucu / kol ucu YUKARI = -y ekseni "
         f"etrafinda sag el kurali. Biyel boyu sabit L0 = {P.BIYEL_L0:g} mm; biyel duzlemi y = {P.BIYEL_Y:g} "
         f"(rotil govdesi y = {yb0:g} .. {yb1:g}; kol ve ayar kolu y = -2 .. +2).", "",
         "| # | Mate | Tur | Kalan DOF | Koordinat / eksen |", "|---|---|---|---|---|",
         f"| 1 | 01_sabit_taban | Fix | 0 | taban {P.TABAN_L:g}x{P.TABAN_G:g}x{P.TABAN_T:g} (params TABAN_T = {P.TABAN_T:g}) |",
         f"| 2 | 05_mentese_mili - 01 kule delikleri (Ø{P.M3_DELIK:g}) | Concentric + y'de ortala (mil orta duzlemi y = 0) | 0 | **mentese ekseni**: x = 0, z = {P.H:g}, dogrultu y; mil y = -{yk:g} .. +{yk:g} |",
         f"| 3 | 02_kiris_grubu - 05 rulman dis halkasi | Concentric (yatak yuvasi Ø{P.RULMAN_YUVA:g} - 623ZZ Ø{P.RULMAN_D:g}) + Coincident (orta duzlem y = 0) | **1 (mentese, theta)** | ayni eksen; rulmanlar abs(y) = {P.YATAK_Y1 - P.RULMAN_YUVA_DER:g} .. {P.YATAK_Y1 - P.RULMAN_YUVA_DER + P.RULMAN_B:g} |",
         f"| 4 | 03_servo_kolu - 01 servo mili (Ø6) | Concentric + Distance (boynuz alt yuzu - kasa tepesi = {P.SERVO_KASA_BOSLUK:g} mm) | **1 (phi, SURUCU)** | **servo mil ekseni**: x = {xs:g}, z = {P.SERVO_Z:g}, dogrultu y; kasa tepesi y = {sy['kasa_tepe']:g}, mil ucu y = {sy['mil_ucu']:g} |",
         f"| 5 | 04_biyel rotil saplamasi (kol) - 03 kol deligi (Ø3.2) | Concentric + Coincident (rotil govdesi - kol +y yuzu, y = {P.KOL_T / 2:g}) | 1 (pim) | **kol pimi ekseni**: x = {k0[0]:g}, z = {k0[1]:g} (phi = 0), dogrultu y; mil ekseninden a = {a:g} |",
         f"| 6 | 04_biyel ikinci rotil saplamasi - 02 ayar kolu deligi (Ø{P.M3_DELIK:g}) | **yalniz Concentric** (2. Coincident ayni y duzleminde, cakisan mate hatasi verir) | dongu kapanir: toplam 1 DOF | **ayar kolu deligi ekseni**: kiris cercevesi u = {r_b:g}, w = {P.AYAR_DELIK_W:g} -> x = {b0[0]:g}, z = {b0[1]:g} (theta = 0), dogrultu y |",
         f"| 7 | 04_biyel | rijit tek parca | - | uc delikleri ({k0[0]:g}, {k0[1]:g}) ve ({b0[0]:g}, {b0[1]:g}), y = {P.BIYEL_Y:g}, mesafe {P.BIYEL_L0:g} mm |",
         f"| 8 | 06_bilye - 02 cubuk (Ø3) ve tel (Ø0.3) | Tangent + Tangent (opsiyonel; sorun olursa serbest birak) | 1 (x boyunca) | bilye merkezi kiris cercevesinde u = 0, y = {byc:+.2f}, w = {bwc:.2f}; tampon siniri +-247.5 |",
         "", "**Kapali dongu (servo kolu - biyel - ayar kolu - mentese):** sirayla 2, 3 (kiris yalniz mentese etrafinda doner), "
         "4 (kol), 5 (biyel bir ucu kola), son olarak 6 (biyelin diger ucu ayar koluna). 6'yi eklemeden once "
         "phi = 0 ve theta = 0'da oldugundan emin ol; biyel boyu sabit oldugu icin dongu 1 DOF'a kapanir. "
         "SURUCU = mate 4 (servo mili acisi phi); theta ciktidir.", "",
         f"**Dogrulama (kinematik.py theta_kiris: biyel boyu L0 sabit), r_b = {r_b:g}:**", "",
         "| phi (derece) | theta (derece) |", "|---|---|"]
    s += [f"| {phi:+g} | {th:+.3f} |" for phi, th in ornek]
    ph_txt = ("phi <= 89 derece icinde ulasilamaz" if ph10 is None else f"phi = +-{abs(ph10):.1f} derece")
    s += ["", f"k_s = theta/phi ~ a/r_b = {a / r_b:.3f}. theta = +-10 derece icin gereken {ph_txt} "
          f"(yazilim siniri +-{P.SERVO_LIMIT_DEG:g}). Karsilastirma: r_b = 86, phi = +30 -> theta = {theta_kiris(86.0, 30.0):+.3f} derece.",
          "", "**Motion Study:** mate 4 uzerine Rotary Motor ekle (Oscillating, +-15..30 derece, 0.5 Hz civari) ve kiris "
          "aci sonucunu (Results > Displacement > Angular, mentese eksenine gore) yukaridaki tabloyla karsilastir. "
          "Mate/renk/ad STEP'te tasinmaz; renkli adlandirilmis tek montaj icin `../montaj_ayri.step`.", "",
          "Dosyalar (STEP geri okuma, govde = solid sayisi):", ""]
    s += [f"- `{d}.step`: {n} parca, {g} govde" for d, n, g in sonuc]
    with open(os.path.join(klasor, "MATES.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(s) + "\n")


def main():
    r_b = float(sys.argv[1]) if len(sys.argv) > 1 else 200.0
    phi = float(sys.argv[2]) if len(sys.argv) > 2 else 0.0
    liste, theta = eklenecekler(r_b, phi)
    asm = cq.Assembly(name="ball_beam_gorsel")
    for ad, shape, _, _, renk, _ in liste:
        asm.add(shape, name=ad, color=cq.Color(*RENK[renk][1]))
    os.makedirs(OUT_DIR, exist_ok=True)
    yol = os.path.join(OUT_DIR, "montaj_ayri.step")
    asm.export(yol, "STEP")
    parca_listesi_yaz(liste, r_b, phi)
    for dosya, n, g in hareket_yaz(r_b):
        print(f"hareket/{dosya}.step: {n} parca, {g} govde")
    print(f"r_b = {r_b:g} mm, servo {phi:g} deg, kiris {theta:.3f} deg, {len(liste)} parca")
    print(f"{yol} ({os.path.getsize(yol) / 1e6:.2f} MB) ve PARCA_LISTESI.md yazildi")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
