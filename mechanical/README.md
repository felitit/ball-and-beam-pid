# Ball and Beam: mekanik CAD (CadQuery)

Tasarim sayilari `docs/mekanik/tasarim-ozeti.md` (tek kaynak) ile ayni; tek parametre dosyasi `params.py`.
Acik sorular / tutarsizliklar: `NOTLAR.md`. Baski sirasi ve plakalar: `out/bambu/BASKI_SIRASI.md`, is takibi: `out/bambu/BASKI_TAKIP.xlsx`.

## Kurulum (yalniz bu klasorde, sisteme bir sey kurulmaz)
```
cd mechanical
python -m venv .venv                      # Python 3.12 onerilir
.venv\Scripts\python.exe -m pip install -r requirements.txt     # cadquery==2.8.0
```
Git Bash: `./.venv/Scripts/python.exe ...`

## Calistirma
- `python uret.py` : tum parcalar -> `out/stl/*.stl`, `out/3mf/*.3mf`, `out/ks_tablosu.md`, `out/baski_listesi.md` (`python uret.py kafes` tek parca).
- `python kontrol.py [grup ...]` : geometri kontrolu, PASS/FAIL (gruplar: tabla kupon ray kafes mentese kinematik uc tunel servo carpisma kutle). FAIL varsa cikis kodu 1. Son satir: `SONUC: 117/117 PASS` (2026-11-23).
- `python montaj.py [r_b] [servo_derece]` : tum montaj, `out/montaj.stl` + `.step` (git'e girmez: *.step ignore). Varsayilan r_b = 200 (referans poz; r_b = 250 plandan cikarildi).
- Bambu projeleri: `python bambu_proje.py` uretir (5 proje, 3MF), `python bambu_proje.py --dogrula --dilim-dizini <klasor>` Bambu Studio CLI dilimlemesini okuyup `out/bambu/BASKI_SIRASI.md` ve `out/bambu/BASKI_TAKIP.xlsx` dosyalarini yeniler (xlsx'te sari sutunlar kullaniciya ait, girdiler korunur).

## Parametre degistirme
Yalniz `params.py`: kumpasla olculen sayilar ("DOGRULA" ve "OLCULECEK" etiketli), baski paylari (`CUBUK_DELIK`, `RULMAN_YUVA`, `M3_DELIK`, `M4_DELIK`), `KAFES_IC_BOY`, `PIM_ADIMI`, `TOF_GERI`, `TOF_PENCERE_D`. Degistirince `uret.py` ve `kontrol.py` yeniden calistir; parca degistiyse `bambu_proje.py --dogrula` de. Tasarim sayilari (L, H, a, r_b, ray araligi, tavan boslugu) degisecekse once tasarim-ozeti.md.

## Parca listesi (dosya: `out/stl/<ad>.stl`, `out/3mf/<ad>.3mf`) — 30 parca, 61 adet
| ad | adet | malzeme | parti | not |
|---|---|---|---|---|
| a_test_kuponu | 2 | PLA + ABS | 1 | 3 mm cubuk 3.0-3.3, 623ZZ 10.0-10.3, M3 3.0-3.4, M4 delik/yuva/somun |
| e_ray_tasiyici | 2 | PLA | 1 | 250 mm, cubuk yuvasi, tel yatagi (L basamak), oluk, indeks deligi (x = -240..240); cita olcusu bekliyor |
| e_tel_kelepce | 2 | PLA | 1 | tel ucu + 22 ohm / 100 kohm lehim-klemens cebi |
| j_bilye_kafesi | 2 (1 + 1 yedek) | PLA | 1 | ic boy 14.3, 4 pim, 7 konum: -230 -150 -80 0 80 150 230 |
| b_mentese_kule | 2 | PLA | 1 | 623ZZ mili kulesi, tabana ustten ahsap vidasi 4x14 (karar 2026-11-23), baski yonu x -90 |
| b_yatak_blogu_arti / _eksi | 1 + 1 | PLA | 1 | kiris alti 623ZZ blogu (aynali cift) |
| b_ara_bilezik | 4 | PLA | 1 | Ø3.2 ic, Ø5.0 dis, boy 6.2; satin alinmaz (dis capi olculecek) |
| c_servo_yatagi | 1 | ABS | 2 | uzun yuvali M4 ayak + MG996R plakasi |
| c_servo_kolu_adaptoru | 1 | ABS | 2 | a = 30 mm, M3 bilye saplamasi deligi; boynuz vida cemberi olculecek |
| d_ayar_kolu | 1 | ABS | 2 | delikler r_b = 86/100/120/150/200/250, menteşe ekseninin 10 mm altinda |
| f_tavan_tuneli | 2 | PLA | 2 | 250 mm, ic genislik 15.2, tavan ray ustunden 16.7 |
| g_uc_blok_tampon | 1 | PLA | 2 | +x tampon plakasi (yuz x = 255) |
| g_uc_blok_tof | 1 | PLA | 2 | -x plaka, 13 mm pencere, VL53L0X braketi (sensor yuzu x = -285); 4 pin, XSHUT yok |
| g_limit_ayagi | 1 | PLA | 2 | kiris ucu limiti (+y sutun, yari genislik 4) |
| g_limit_kopru | 1 | PLA | 2 | +x ucu -y limiti (portal koprusu, sutun x >= 260.5) |
| g_limit_cifti | 1 | PLA | 2 | -x ucu cift ayak (+y ve -y sutun) |
| g_tampon_pedi | 8 | PLA | 2 | 5 x 3 mm (4 ucta kullanim + yedek) |
| g_tof_halka | 1 | PLA | 2 | 13/16 x 1 mm |
| h_esp32_plaka | 1 | PLA | 2 | 182 x 62,7 x 9 (taban 3 mm, vidasiz; dolu ayak 8 mm); breadboard olcusu olculecek |
| h_xh_plaka | 1 | PLA | 2 | 81 x 53 x 7, cep 61 x 41 (XH-M401), vidasiz |
| h_kablo_tutucu | 5 | PLA | 2 | ic Ø9, 31 x 14, 2 x Ø4.4; USB 1 + taban alti 3 + 1 yedek |
| h_kiris_kablo_klipsi_a / _b | 5 / 3 | PLA | 2 | kiris etek yuzu kablo klipsi (u = +-70/+-180 ve +-260), 4 + 2 kullanim + yedek |
| h_kablo_dikme | 1 | PLA | 2 | menteşe demeti dikmesi, 35 x 18 x 64, dusey kanal |
| h_kablo_kanali_a / _b / _kapak | 1 + 1 + 1 | PLA | 2 | taban ustu oluklar (120 ve 91.6 mm) + kayar kapak |
| h_kablo_gromet | 3 | PLA | 2 | MDF Ø12/Ø8 delik grometi, flans tablada |
| h_taban_ayagi | 4 | PLA | 2 | 40 x 28 x 20 fincan ayak; taban alti kablo gecisi icin 20 mm |

Satin alinanlar (modelde referans): kiris 500 x 21 x 8 cita (8x21, rendelenmez), 3 mm iletken cubuk 500 (1 m pirinc, ikiye kesilir), 0.32 mm (28 GA) Ni80 tel, 2 x 623ZZ + M3 x 55 mil civata, geçme pimi 4 (3 x 16, ahsap dubel), M3/M4 civata ve ahsap vidalari (boy/adet: docs/satin-alma/mekanik-kalemler.md ve docs/mekanik/tedarik.md 2.9), 2 x M3 rotil, biyel: M3 DIN 975 tam disli cubuk + 2 kontra somun (karar 2026-11-23).

Baski yonu, kaba kutle/sure ve destek notlari: `out/baski_listesi.md`, plaka sirasi: `out/bambu/BASKI_SIRASI.md`. k_s tablosu (Task 15): `out/ks_tablosu.md`.
Montaj kontrolu: tum parcalar 256 mm tablaya sigar (en buyuk 250 x 28.8 x 13.5).

## Kalibrasyon kafesi kullanimi
Tunel cikarilir, kafes ray tasiyicinin omzuna pimlerle oturur (pim x = x_c +-10 indeks deliklerine), bilye icine konur: bilye merkezi indeks x'inde (+-0.15 kafes + +-0.2 pim payi).
