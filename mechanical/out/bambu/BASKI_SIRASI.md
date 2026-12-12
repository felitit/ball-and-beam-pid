# Baski sirasi (Bambu Studio projeleri)

Otomatik uretilir: `python bambu_proje.py --dogrula --dilim-dizini <klasor>` (mechanical/). Sure/gram Bambu Studio CLI dilimlemesinden.

- Yazici: Bambu Lab P1S 0.4 nozzle; surec: 0.20mm Standard @BBL X1C; tabla: Textured PEI Plate; tek filament (PLA projelerinde Generic PLA, 02'de Generic ABS).
- Plaka 256 x 256 mm; sol-alt 18 x 28 mm dislama alani bos; kenar >= 4 mm, nesneler arasi >= 6 mm (brimlide +brim payi).

Sira = kritik yol: kuponlar, sonra sensor go/no-go parcalari (kafes + uc blok, ray, tunel), alt yapi, kablo yollari, en sonda elektronik ve tahrik (servo / ToF karti gelince). Durum = onkosul: HAZIR plaka kupon sonrasi, OLCU BEKLIYOR plaka ilgili olcu alininca basilir (ayrinti asagida).

| Sira | Durum | Proje | Plaka etiketi | Parcalar | Malzeme | Sure | Gram | Taban doluluk % | Bbox doluluk % |
|---|---|---|---|---|---|---|---|---|---|
| 1 | HEMEN | 01_Kalibrasyon_PLA.3mf | 01 Kupon PLA [HEMEN] | a_test_kuponu x1 | PLA (Generic PLA) | 0 sa 53 dk | 26.7 | 11.3 | 11.6 |
| 2 | HEMEN | 02_ABS_Kupon_Tahrik.3mf | 01 Kupon ABS [HEMEN] | a_test_kuponu x1 | ABS (Generic ABS) | 0 sa 51 dk | 22.1 | 11.3 | 11.6 |
| 3 | HAZIR (kupon sonrasi) | 03_Kiris_Ust_PLA.3mf | 01 Kafes + uc blok [KUPON SONRASI] | j_bilye_kafesi x2, e_tel_kelepce x2, g_uc_blok_tampon x1 | PLA (Generic PLA) | 1 sa 13 dk | 24.2 | 3.0 | 4.7 |
| 4 | OLCU BEKLIYOR | 03_Kiris_Ust_PLA.3mf | 02 Ray [KUPON + CITA OLCUSU SONRASI] | e_ray_tasiyici x2 | PLA (Generic PLA) | 3 sa 13 dk | 78.5 | 5.6 | 22.0 |
| 5 | OLCU BEKLIYOR | 03_Kiris_Ust_PLA.3mf | 03 Tunel [KUPON + CITA OLCUSU SONRASI] | f_tavan_tuneli x2 | PLA (Generic PLA) | 2 sa 50 dk | 88.5 | 14.2 | 22.0 |
| 6 | HAZIR (kupon sonrasi) | 04_Alt_Yapi_PLA.3mf | 01 Mentese + limit [KUPON SONRASI] | b_mentese_kule x2, b_yatak_blogu_arti x1, b_yatak_blogu_eksi x1, g_limit_ayagi x1, g_limit_kopru x1, g_limit_cifti x1, g_tampon_pedi x8 | PLA (Generic PLA) | 2 sa 18 dk | 61.2 | 13.1 | 21.2 |
| 7 | HAZIR (kupon sonrasi) | 06_Kablo_Yollari_PLA.3mf | 01 Kablo klips + kanal + gromet [KUPON SONRASI] | h_kiris_kablo_klipsi_a x5, h_kiris_kablo_klipsi_b x3, h_kablo_tutucu x5, h_kablo_dikme x1, h_kablo_kanali_a x1, h_kablo_kanali_b x1, h_kablo_kanali_kapak x1, h_kablo_gromet x3 | PLA (Generic PLA) | 2 sa 24 dk | 58.9 | 12.6 | 16.6 |
| 8 | HAZIR (kupon sonrasi) | 06_Kablo_Yollari_PLA.3mf | 02 Taban ayaklari [KUPON SONRASI] | h_taban_ayagi x4 | PLA (Generic PLA) | 1 sa 00 dk | 37.6 | 6.7 | 6.8 |
| 9 | OLCU BEKLIYOR | 05_Elektronik_PLA.3mf | 01 ESP32 + XH + ToF + bilezik [OLCUM SONRASI] | h_esp32_plaka x1, h_xh_plaka x1, g_uc_blok_tof x1, g_tof_halka x1, b_ara_bilezik x4 | PLA (Generic PLA) | 1 sa 52 dk | 54.3 | 24.6 | 27.5 |
| 10 | OLCU BEKLIYOR | 02_ABS_Kupon_Tahrik.3mf | 02 Tahrik ABS [OLCUM SONRASI] | c_servo_yatagi x1, c_servo_kolu_adaptoru x1, d_ayar_kolu x1 | ABS (Generic ABS) | 1 sa 40 dk | 47.8 | 10.3 | 17.1 |

Taban doluluk: tabladaki (z=0) ucgen alanlari toplami / 65536 mm2; bbox doluluk: parca kutu alanlari toplami / 65536 mm2.

## Olcu bekleyen parcalar (olcu alinmadan basilmaz)

Kopyalar: `out/olculecek/` (ayrinti: `out/olculecek/OLCULECEK.md`).

| Parca | Beklenen olcu | Proje | Plaka |
|---|---|---|---|
| e_ray_tasiyici | cita gercek genisligi (KIRIS_G) | 03_Kiris_Ust_PLA.3mf | 02 Ray [KUPON + CITA OLCUSU SONRASI] |
| f_tavan_tuneli | cita gercek genisligi (KIRIS_G) | 03_Kiris_Ust_PLA.3mf | 03 Tunel [KUPON + CITA OLCUSU SONRASI] |
| h_esp32_plaka | breadboard gercek eni/boyu (BB_G 54-56) | 05_Elektronik_PLA.3mf | 01 ESP32 + XH + ToF + bilezik [OLCUM SONRASI] |
| h_xh_plaka | XH-M401 boy/en, klemens | 05_Elektronik_PLA.3mf | 01 ESP32 + XH + ToF + bilezik [OLCUM SONRASI] |
| g_uc_blok_tof | CJMCU-530 karti: delik, sensor kaymasi, kalinlik | 05_Elektronik_PLA.3mf | 01 ESP32 + XH + ToF + bilezik [OLCUM SONRASI] |
| b_ara_bilezik | 623ZZ ic halka dis capi | 05_Elektronik_PLA.3mf | 01 ESP32 + XH + ToF + bilezik [OLCUM SONRASI] |
| c_servo_kolu_adaptoru | MG996R boynuz vida cemberi (ark yuvasi 18-22) | 02_ABS_Kupon_Tahrik.3mf | 02 Tahrik ABS [OLCUM SONRASI] |

## Dilim dogrulama (gcode kaniti)

| Proje | Plaka | Brim | Katman adimlari (mm) | Nesne |
|---|---|---|---|---|
| 01_Kalibrasyon_PLA.3mf | 1 | yok | 0.16 | 1 |
| 02_ABS_Kupon_Tahrik.3mf | 1 | var | 0.16 | 1 |
| 02_ABS_Kupon_Tahrik.3mf | 2 | var | 0.2 | 3 |
| 03_Kiris_Ust_PLA.3mf | 1 | yok | 0.04, 0.08, 0.12, 0.16, 0.2 | 5 |
| 03_Kiris_Ust_PLA.3mf | 2 | yok | 0.16 | 2 |
| 03_Kiris_Ust_PLA.3mf | 3 | yok | 0.2 | 2 |
| 04_Alt_Yapi_PLA.3mf | 1 | var | 0.04, 0.08, 0.12, 0.16, 0.2 | 15 |
| 05_Elektronik_PLA.3mf | 1 | yok | 0.04, 0.08, 0.12, 0.16 | 8 |
| 06_Kablo_Yollari_PLA.3mf | 1 | yok | 0.2 | 20 |
| 06_Kablo_Yollari_PLA.3mf | 2 | yok | 0.2 | 4 |

## Notlar

- Kuponlar once: 01 (PLA) ve 02 plaka 1 (ABS) basilip delik paylari olculmeden [KUPON SONRASI] / [OLCUM SONRASI] etiketli plakalar basilmaz (baski-plani.md bolum 1-2).
- Sira kritik yola gore (bambu_rapor.KRITIK_YOL): cita olculunce ray ve tunel, kablo yollarindan once basilir; sensor go/no-go (en gec 5 Ara) bu parcalara bagli.
- ABS makarasi elde (kullanici teyidi, 2026-11-23); Bambu Studio filament envanterinde (spools.json) kayitli olmayabilir, 02 projesinde Generic ABS profili kullanilir.
- g_uc_blok_tof: 13 mm pencere icin kopru ilk denemede destek OLMADAN basilir (nesne enable_support=0); kopru sarkarsa 2. denemede yalniz cerceveye destek ver.
- Ray cita olcusu: e_ray_tasiyici ic genislik 21,4 mm (KIRIS_G 21 + 2 x 0,2 pay); gercek ahsap citayi kumpasla olc, sapma varsa 03 plaka 2'den once params.py + `python uret.py` ile ray yeniden uretilir (etiket: [KUPON + CITA OLCUSU SONRASI]).
- Her proje TEK filamentlidir (AMS gerekmez). ABS yalniz 02 projesinde; P1S kapali oda, brim 5 mm.
- Sure/gram tahminleri Bambu Studio CLI dilimlemesindendir (Generic filament yogunlugu; gercek makarada sapar).
