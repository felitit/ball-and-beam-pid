"""Parca kaydi: ad, fonksiyon, adet, malzeme, baski yonu (disa aktarma donusumu), aciklama.

Her fonksiyon parcayi kendi montaj cercevesinde (kiris cercevesi u,y,w ya da taban cercevesi
x,y,z) dondurur. rot = baski icin (eksen, aci) donusumu; sonrasinda kose orijine oturtulur.
"""

from parcalar.ayar import ayar_kolu
from parcalar.elektronik import esp_plaka, kablo_tutucu, xh_plaka
from parcalar.kablo import (kablo_dikme, kablo_gromet, kablo_kanali_a, kablo_kanali_b, kablo_kanali_kapak, klips_a,
                            klips_b, taban_ayagi)
from parcalar.kafes import kafes
from parcalar.kupon import kupon
from parcalar.mentese import ara_bilezik, kule, yatak_blogu
from parcalar.ray import tasiyici
from parcalar.servo import kol_adaptoru, servo_yatagi
from parcalar.tunel import tunel
from parcalar.uc import (limit_ayagi, limit_cifti, limit_kopru, tampon_pad, tel_kelepce, tof_halka, uc_blok_tampon,
                         uc_blok_tof)

# (ad, fonksiyon, adet, malzeme, baski donusumu, aciklama)
PARCALAR = [
    ("a_test_kuponu", kupon, 2, "PLA", None,
     "3 mm cubuk 3.0-3.3, 623ZZ 10.0-10.3, M3 3.0-3.4, M4 delik/yuva/somun"),
    ("b_mentese_kule", kule, 2, "PLA", ("x", -90),
     "623ZZ mili kulesi, ic yuz flansindan tabana ustten 2 x ahsap vidasi 4x14 (ayni parca iki adet)"),
    ("b_ara_bilezik", ara_bilezik, 4, "PLA", None,
     "kule - rulman ara bilezigi: ic 3.2, dis 5.0, boy 6.2 (2 kullanim + 2 yedek)"),
    ("b_yatak_blogu_arti", lambda: yatak_blogu(1), 1, "PLA", ("x", 90),
     "kiris alti 623ZZ yatak blogu (+y)"),
    ("b_yatak_blogu_eksi", lambda: yatak_blogu(-1), 1, "PLA", ("x", -90),
     "kiris alti 623ZZ yatak blogu (-y, aynasi)"),
    ("c_servo_yatagi", servo_yatagi, 1, "ABS", None,
     "uzun yuvali M4 ayak + MG996 plakasi"),
    ("c_servo_kolu_adaptoru", kol_adaptoru, 1, "ABS", None,
     "stok boynuza (2 mm) vidalanan a = 30 mm kol, 4 radyal vida yuvasi (18-22 daire)"),
    ("d_ayar_kolu", ayar_kolu, 1, "ABS", ("x", 180),
     "kiris alti delik sirasi r_b = 86/100/120/150/200/250"),
    ("e_ray_tasiyici", tasiyici, 2, "PLA", None,
     "250 mm yalitkan ray serit (cubuk yuvasi, tel yatagi, oluk, etek, 2 x 25 indeks deligi)"),
    ("e_tel_kelepce", tel_kelepce, 2, "PLA", ("y", -90),
     "tel ucu kelepcesi + 22 ohm/100 kohm lehim-klemens cebi"),
    ("f_tavan_tuneli", tunel, 2, "PLA", ("x", 180),
     "250 mm yalitkan tavan tuneli, 6 x M3 x 25 ile cikarilabilir"),
    ("g_uc_blok_tampon", uc_blok_tampon, 1, "PLA", None,
     "+x ucu bilye durdurma plakasi, tampon yuzu x = 255 (tampon pedi cepli)"),
    ("g_uc_blok_tof", uc_blok_tof, 1, "PLA", None,
     "-x ucu bilye durdurma plakasi (13 mm pencere) + VL53L0X (CJMCU-530) braketi, sensor yuzu x = -285"),
    ("g_limit_ayagi", limit_ayagi, 1, "PLA", None,
     "+x ucu +y limit ayagi (taban, tek sutun)"),
    ("g_limit_kopru", limit_kopru, 1, "PLA", None,
     "+x ucu -y limit koprusu: servo govdesi/kolunun ustunden alt kolun altina (sutun x >= 258.5, 2 x ahsap vidasi 4x14)"),
    ("g_limit_cifti", limit_cifti, 1, "PLA", None,
     "-x ucu cift yan limit ayagi (+y ve -y sutunu tek parca, 4 x ahsap vidasi 4x14)"),
    ("g_tampon_pedi", tampon_pad, 8, "PLA", None,
     "5 x 3 mm tampon pedi (+x durdurma plakasi 1, limit 4 yan x 1 = 4, yedek 3)"),
    ("g_tof_halka", tof_halka, 1, "PLA", None,
     "ToF penceresi cevresi halka 13/16 x 1 mm (bilyeyi pencereye sokmaz)"),
    ("j_bilye_kafesi", kafes, 2, "PLA", ("x", 180),
     "kalibrasyon kafesi: ic boy 15.3, 4 x 2.8 mm pim indeks deliklerine girer"),
    ("h_esp32_plaka", esp_plaka, 1, "PLA", None,
     "164 mm breadboard tepsisi 182 x 62.7 x 3 (ESP32 NodeMCU breadboard uzerinde), 6 dolu ayak, 4 kose ahsap vidasi 4x14, vidasiz"),
    ("h_xh_plaka", xh_plaka, 1, "PLA", None,
     "XH-M401 (61 x 41) cep plakasi: 4 kose dayanak, kablo bagi yuvalari, 2 x ahsap vidasi 4x14, modul vidasiz"),
    ("h_kablo_tutucu", kablo_tutucu, 5, "PLA", None,
     "C halka kablo klipsi Ø9 (2 x ahsap vidasi 4x14): USB 1 + taban alti yol 3 + 1 yedek"),
    ("h_kiris_kablo_klipsi_a", klips_a, 5, "PLA", ("y", 90),
     "kiris -y yan klipsi (etek vidasi, u = +-70/+-180; 4 kullanim + 1 yedek), halka Ø9 ekseni u"),
    ("h_kiris_kablo_klipsi_b", klips_b, 3, "PLA", ("y", 90),
     "kiris -y yan klipsi (uc blogu M3 x 8 kilavuzu, u = +-260; 2 kullanim + 1 yedek), halka Ø9 ekseni u"),
    ("h_kablo_dikme", kablo_dikme, 1, "PLA", None,
     "kablo dikmesi 35 x 18 x 64: iniş yaylari dusey kanal Ø9.4 (x -15, y -33.7), 2 x ahsap vidasi 4x14"),
    ("h_kablo_kanali_a", kablo_kanali_a, 1, "PLA", None,
     "on oluk a (XH cikisi), kapakli, 2 x ahsap vidasi 4x14 kulak"),
    ("h_kablo_kanali_b", kablo_kanali_b, 1, "PLA", None,
     "on oluk b (servo yatagi onu), ustu acik, G3 Ø8 deligi, 2 x ahsap vidasi 4x14 kulak"),
    ("h_kablo_kanali_kapak", kablo_kanali_kapak, 1, "PLA", None,
     "on oluk a kayar kapagi 104 x 11.6 x 1.6 (yatik)"),
    ("h_kablo_gromet", kablo_gromet, 3, "PLA", None,
     "MDF 18 gromet kovani (Ø12 delik): flans Ø16 x 1.5, tup Ø11.6 / ic Ø9 x 18; G1 + G2a + 1 yedek"),
    ("h_taban_ayagi", taban_ayagi, 4, "PLA", ("x", 180),
     "taban ayagi fincan 40 x 28 x 20 (taban 20 mm kalkar), 2 x ahsap vidasi 4x14"),
]
