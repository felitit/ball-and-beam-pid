"""Tum parcalari out/stl ve out/3mf klasorlerine yazar. Kullanim: python uret.py [ad_parcasi]"""

import sys

sys.stdout.reconfigure(encoding="utf-8")

from parcalar import PARCALAR
from yardimci import disa_aktar


def uret(secim=None):
    for ad, fonk, adet, malzeme, rot, _ in PARCALAR:
        if secim and secim not in ad:
            continue
        x, y, z = disa_aktar(fonk(), ad, rot)
        print(f"{ad:26s} {x:6.1f} x {y:6.1f} x {z:6.1f} mm  adet {adet}  {malzeme}")


YOGUNLUK = {"PLA": 1.24, "ABS": 1.15}
DESTEK = {
    "a_test_kuponu": "destek yok; 1 PLA + 1 ABS (ABS kuponu servo/rotil/boynuz delikleri icin)",
    "b_mentese_kule": "duvar tablada yatik, flans ustte durur, destek yok; flans vida delikleri yatay",
    "b_ara_bilezik": "dik halka, 0.2 mm katman, 3 duvar, %100 dolgu, destek yok",
    "b_yatak_blogu_arti": "rulman yuvasi yukari bakar, destek yok (yatay M3 delikleri koprulenir)",
    "b_yatak_blogu_eksi": "rulman yuvasi yukari bakar, destek yok",
    "c_servo_yatagi": "ABS: P1S kapali oda, kenar (brim) sart; uzun parca burulabilir, %40+ dolgu",
    "c_servo_kolu_adaptoru": "duz yatik, %40+ dolgu",
    "d_ayar_kolu": "flans tabla uzerinde, serit dik; %40+ dolgu",
    "e_ray_tasiyici": "duz, destek yok; 0.12-0.16 mm katman onerilir (ray yuzeyi)",
    "e_tel_kelepce": "klemens cebi yukari bakar",
    "f_tavan_tuneli": "tavan tablada (ters), destek yok",
    "g_uc_blok_tampon": "kollar tablada, plaka dik; destek yok",
    "g_uc_blok_tof": "kollar tablada; ToF cercevesi 45 derece pahli kaburgalarla tablaya oturur, destek gerekmez (ust bar 22 mm kopru)",
    "g_limit_ayagi": "sutun dik, ped cebi yukari",
    "g_limit_kopru": "ayak tablada, sutun dik, kol altinda 50 derece destek (destek gerekmez); ped cebi yukari",
    "g_limit_cifti": "ayak tablada, iki sutun dik, ped cebi yukari",
    "g_tampon_pedi": "PLA, %100 dolgu (bant yalniz T11'de bilye sekerse)",
    "g_tof_halka": "PLA, %100 dolgu",
    "j_bilye_kafesi": "tavan tablada (ters), pimler yukari: dik pim katman cizgisinden kirilgan, toplam 2 adet bas (1 + 1 yedek)",
    "h_esp32_plaka": "destek yok; 182 x 62.7 x 3 PLA, egilmeye karsi brim/duz yatak",
    "h_xh_plaka": "destek yok; dayanaklar ustte",
    "h_kablo_tutucu": "destek yok; plaka tablada (halka z >= 0), halka ust acikligi kopru yok; USB 1 + taban alti 3 + 1 yedek",
    "h_kiris_kablo_klipsi_a": "destek yok; halka ekseni dik (y ekseninde +90): plaka dik levha, halka/plaka ayni ayak izinde, 4 duvar %20",
    "h_kiris_kablo_klipsi_b": "destek yok; halka ekseni dik, plaka dik levha; M3 x 8 kendinden kilavuzlu (uc blogu kilavuzu)",
    "h_kablo_dikme": "destek yok; plaka tablada, kolon dik, 4 duvar %25; kanal penceresi tavani 45 derece",
    "h_kablo_kanali_a": "destek yok; yatik, kapak olugu 1 mm cikinti; kapak ayri parca",
    "h_kablo_kanali_b": "destek yok; yatik, ustu acik",
    "h_kablo_kanali_kapak": "destek yok; yatik (tutma cikintisi ustte)",
    "h_kablo_gromet": "destek yok; flans tablada, tup dik (MDF Ø12 deligine)",
    "h_taban_ayagi": "destek yok; ust plaka tablada, duvarlar yukari (fincan acik yuzu yukari)",
}


def baski_listesi():
    """out/baski_listesi.md: parca, adet, malzeme, olcu (baski yonunde), kaba kutle/sure, parti."""
    import os
    from yardimci import OUT, baski_yonu, boyutlar
    sat = ["# Baski listesi (otomatik uretilir: `python uret.py`)", "",
           "Kutle = hacim x yogunluk x 0.45 (3 duvar + %15 dolgu), sure = kutle / 20 g/sa (P1S, 0.2 mm). "
           "KABA TAHMIN: dilimleyicideki degerle degistir. 1. parti = kupon, ray tasiyici (+ tel kelepcesi), "
           "bilye kafesi, mentese kuleleri (+ yatak bloklari); 2. parti = geri kalan.", "",
           "| parca | adet | malzeme | baski yonu | olcu (mm) | g/adet | sa/adet | parti | not |",
           "|---|---|---|---|---|---|---|---|---|"]
    top_g = {1: 0.0, 2: 0.0}
    for ad, fonk, adet, malzeme, rot, ac in PARCALAR:
        s = baski_yonu(fonk(), rot)
        x, y, z = boyutlar(s)
        g = s.val().Volume() / 1000.0 * YOGUNLUK[malzeme] * 0.45
        parti = 1 if ad[0] in "abej" else 2
        top_g[parti] += g * adet
        yon = "as modelleme yonu" if rot is None else "%s ekseninde %+d derece" % (rot[0], rot[1])
        sat.append("| %s | %d | %s | %s | %.1f x %.1f x %.1f | %.0f | %.1f | %d | %s |" % (
            ad, adet, malzeme, yon, x, y, z, g, g / 20.0, parti, DESTEK.get(ad, "")))
    sat += ["", "Toplam tahmini filament: 1. parti ~%.0f g, 2. parti ~%.0f g." % (top_g[1], top_g[2]), ""]
    with open(os.path.join(OUT, "baski_listesi.md"), "w", encoding="utf-8") as f:
        f.write(chr(10).join(sat))
    print("out/baski_listesi.md yazildi")


def ks_yaz():
    import os
    from kinematik import ks_tablosu
    from yardimci import OUT
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "ks_tablosu.md"), "w", encoding="utf-8") as f:
        f.write(ks_tablosu())
    print("out/ks_tablosu.md yazildi")


if __name__ == "__main__":
    uret(sys.argv[1] if len(sys.argv) > 1 else None)
    ks_yaz()
    if not (len(sys.argv) > 1):
        baski_listesi()
