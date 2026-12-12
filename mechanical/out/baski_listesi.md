# Baski listesi (otomatik uretilir: `python uret.py`)

Kutle = hacim x yogunluk x 0.45 (3 duvar + %15 dolgu), sure = kutle / 20 g/sa (P1S, 0.2 mm). KABA TAHMIN: dilimleyicideki degerle degistir. 1. parti = kupon, ray tasiyici (+ tel kelepcesi), bilye kafesi, mentese kuleleri (+ yatak bloklari); 2. parti = geri kalan.

| parca | adet | malzeme | baski yonu | olcu (mm) | g/adet | sa/adet | parti | not |
|---|---|---|---|---|---|---|---|---|
| a_test_kuponu | 2 | PLA | as modelleme yonu | 100.0 x 76.0 x 6.0 | 24 | 1.2 | 1 | destek yok; 1 PLA + 1 ABS (ABS kuponu servo/rotil/boynuz delikleri icin) |
| b_mentese_kule | 2 | PLA | x ekseninde -90 derece | 44.0 x 129.0 x 18.0 | 15 | 0.8 | 1 | duvar tablada yatik, flans ustte durur, destek yok; flans vida delikleri yatay |
| b_ara_bilezik | 4 | PLA | as modelleme yonu | 5.0 x 5.0 x 6.2 | 0 | 0.0 | 1 | dik halka, 0.2 mm katman, 3 duvar, %100 dolgu, destek yok |
| b_yatak_blogu_arti | 1 | PLA | x ekseninde +90 derece | 24.0 x 15.5 x 6.0 | 1 | 0.0 | 1 | rulman yuvasi yukari bakar, destek yok (yatay M3 delikleri koprulenir) |
| b_yatak_blogu_eksi | 1 | PLA | x ekseninde -90 derece | 24.0 x 15.5 x 6.0 | 1 | 0.0 | 1 | rulman yuvasi yukari bakar, destek yok |
| c_servo_yatagi | 1 | ABS | as modelleme yonu | 178.4 x 39.0 x 58.0 | 15 | 0.8 | 2 | ABS: P1S kapali oda, kenar (brim) sart; uzun parca burulabilir, %40+ dolgu |
| c_servo_kolu_adaptoru | 1 | ABS | as modelleme yonu | 49.1 x 26.2 x 4.0 | 2 | 0.1 | 2 | duz yatik, %40+ dolgu |
| d_ayar_kolu | 1 | ABS | x ekseninde +180 derece | 185.0 x 16.0 x 25.5 | 12 | 0.6 | 2 | flans tabla uzerinde, serit dik; %40+ dolgu |
| e_ray_tasiyici | 2 | PLA | as modelleme yonu | 250.0 x 28.8 x 13.5 | 23 | 1.2 | 1 | duz, destek yok; 0.12-0.16 mm katman onerilir (ray yuzeyi) |
| e_tel_kelepce | 2 | PLA | y ekseninde -90 derece | 22.0 x 8.9 x 8.0 | 1 | 0.0 | 1 | klemens cebi yukari bakar |
| f_tavan_tuneli | 2 | PLA | x ekseninde +180 derece | 250.0 x 28.8 x 19.9 | 39 | 2.0 | 2 | tavan tablada (ters), destek yok |
| g_uc_blok_tampon | 1 | PLA | as modelleme yonu | 42.0 x 28.8 x 36.2 | 5 | 0.3 | 2 | kollar tablada, plaka dik; destek yok |
| g_uc_blok_tof | 1 | PLA | as modelleme yonu | 67.7 x 28.8 x 36.2 | 8 | 0.4 | 2 | kollar tablada; ToF cercevesi 45 derece pahli kaburgalarla tablaya oturur, destek gerekmez (ust bar 22 mm kopru) |
| g_limit_ayagi | 1 | PLA | as modelleme yonu | 32.0 x 13.0 x 74.6 | 3 | 0.1 | 2 | sutun dik, ped cebi yukari |
| g_limit_kopru | 1 | PLA | as modelleme yonu | 39.3 x 10.5 x 70.7 | 4 | 0.2 | 2 | ayak tablada, sutun dik, kol altinda 50 derece destek (destek gerekmez); ped cebi yukari |
| g_limit_cifti | 1 | PLA | as modelleme yonu | 32.0 x 24.0 x 74.6 | 6 | 0.3 | 2 | ayak tablada, iki sutun dik, ped cebi yukari |
| g_tampon_pedi | 8 | PLA | as modelleme yonu | 5.0 x 5.0 x 3.0 | 0 | 0.0 | 2 | PLA, %100 dolgu (bant yalniz T11'de bilye sekerse) |
| g_tof_halka | 1 | PLA | as modelleme yonu | 16.0 x 16.0 x 1.0 | 0 | 0.0 | 2 | PLA, %100 dolgu |
| j_bilye_kafesi | 2 | PLA | x ekseninde +180 derece | 26.0 x 28.8 x 23.5 | 4 | 0.2 | 1 | tavan tablada (ters), pimler yukari: dik pim katman cizgisinden kirilgan, toplam 2 adet bas (1 + 1 yedek) |
| h_esp32_plaka | 1 | PLA | as modelleme yonu | 182.0 x 62.7 x 9.0 | 20 | 1.0 | 2 | destek yok; 182 x 62.7 x 3 PLA, egilmeye karsi brim/duz yatak |
| h_xh_plaka | 1 | PLA | as modelleme yonu | 81.0 x 53.0 x 7.0 | 7 | 0.4 | 2 | destek yok; dayanaklar ustte |
| h_kablo_tutucu | 5 | PLA | as modelleme yonu | 31.0 x 14.0 x 13.6 | 1 | 0.1 | 2 | destek yok; plaka tablada (halka z >= 0), halka ust acikligi kopru yok; USB 1 + taban alti 3 + 1 yedek |
| h_kiris_kablo_klipsi_a | 5 | PLA | y ekseninde +90 derece | 21.0 x 16.2 x 14.0 | 1 | 0.0 | 2 | destek yok; halka ekseni dik (y ekseninde +90): plaka dik levha, halka/plaka ayni ayak izinde, 4 duvar %20 |
| h_kiris_kablo_klipsi_b | 3 | PLA | y ekseninde +90 derece | 26.0 x 16.2 x 14.0 | 1 | 0.1 | 2 | destek yok; halka ekseni dik, plaka dik levha; M3 x 8 kendinden kilavuzlu (uc blogu kilavuzu) |
| h_kablo_dikme | 1 | PLA | as modelleme yonu | 35.0 x 18.0 x 64.0 | 5 | 0.3 | 2 | destek yok; plaka tablada, kolon dik, 4 duvar %25; kanal penceresi tavani 45 derece |
| h_kablo_kanali_a | 1 | PLA | as modelleme yonu | 120.0 x 14.8 x 10.0 | 4 | 0.2 | 2 | destek yok; yatik, kapak olugu 1 mm cikinti; kapak ayri parca |
| h_kablo_kanali_b | 1 | PLA | as modelleme yonu | 91.6 x 14.8 x 10.0 | 3 | 0.2 | 2 | destek yok; yatik, ustu acik |
| h_kablo_kanali_kapak | 1 | PLA | as modelleme yonu | 104.0 x 11.6 x 3.6 | 1 | 0.1 | 2 | destek yok; yatik (tutma cikintisi ustte) |
| h_kablo_gromet | 3 | PLA | as modelleme yonu | 16.0 x 16.0 x 19.5 | 1 | 0.0 | 2 | destek yok; flans tablada, tup dik (MDF Ø12 deligine) |
| h_taban_ayagi | 4 | PLA | x ekseninde +180 derece | 40.0 x 28.0 x 20.0 | 5 | 0.3 | 2 | destek yok; ust plaka tablada, duvarlar yukari (fincan acik yuzu yukari) |

Toplam tahmini filament: 1. parti ~135 g, 2. parti ~210 g.
