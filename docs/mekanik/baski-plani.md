# Baskı planı: Bambu P1S (0,4 mm nozul)

Kaynak: `mechanical/out/baski_listesi.md` (parça, adet, malzeme, yön, süre), `mechanical/params.py` (baskı payları), `docs/mekanik/tasarim-ozeti.md` §4, `docs/mekanik/mekanik-testler.md` T1. Dosyalar: `mechanical/out/stl/<ad>.stl` ve `mechanical/out/3mf/<ad>.3mf`.

**Karar (2026-11-22, kullanıcı).** Yazıcı yalnız Bambu P1S (kapalı oda; eski "A1 / P1S" ifadesi değişti). Filament yalnız PLA ve ABS, TPU ve PETG yok. Servo yatağı, servo kolu adaptörü ve ayar kolu ABS; tampon pedi ve ToF halkası PLA.

**Etiketler.** Parça adedi, malzeme, yön ve ölçüler kaynak dosyalardan birebir alınmıştır. "Öneri" yazan her ayar (katman, duvar, dolgu, brim, destek türü) standart Bambu Studio varsayımlarına dayanır, kesin değer değildir. Süre ve gram **kaba tahmindir** (`baski_listesi.md`: 0,2 mm, 3 duvar, %15 dolgu varsayımı), dilimleyicideki değerle değiştir.

## 1. Parti sırası ve neden

| Adım | Ne basılır | Neden |
|---|---|---|
| 1a | `a_test_kuponu` x2: 1 PLA + 1 ABS (tahmin 1,2 sa her biri) | Delik paylarını (çubuk, 623ZZ, M3, M4) gerçek parçalardan önce doğrular. ABS PLA'dan farklı çeker, bu yüzden kupon ABS ile de basılır: ABS kuponu servo, rotil ve boynuz delikleri içindir (ABS parçalarının delik payı oradan okunur). Parça küçük ve en kısa baskı. |
| 1b | `e_ray_tasiyici` x2, `e_tel_kelepce` x2 (kupondan önce/yanında) | Ray taşıyıcı 250 mm ve uzun (tahmin 1,2 sa/adet); kupon ölçülürken yazıcı boş kalmasın. Ray kritik ama kuponla ilgili yalnız şu delikleri etkiler: uç pim delikleri (`CUBUK_DELIK`) ve etek M3 delikleri. Kupondan sonra çıkan sapma 3 mm matkapla (elle, yavaş, PLA'yı ısıtmadan) düzeltilir (öneri). Fark büyükse ray yeniden basılır (tahmin 1,2 sa). |
| 1c | Kupon sonucuna göre `params.py` düzeltmesi, sonra `b_mentese_kule` x2, `b_yatak_blogu_arti/eksi`, `j_bilye_kafesi` | Rulman yuvası (`RULMAN_YUVA`) yalnız yatak bloklarını etkiler; kule/blok küçük ve ucuz, yeniden basmak kolay. |
| 1d | Kafes pimlerini ray taşıyıcıdaki indeks deliklerinde dene | İndeks delikleri (`INDEKS_D` 3,2 mm, 10 mm adım) ray taşıyıcıda, pimler (`PIM_D` 2,8 mm) kafeste: uyum ikisi birlikte denenir. İkisi de 1. partide. |
| 2 | Kalan parçalar (aşağıdaki tablo) | Servo, ToF ve ESP32 ölçüleri kumpasla doğrulanınca basılır (bölüm 6). ABS parçaları (`c_servo_yatagi`, `c_servo_kolu_adaptoru`, `d_ayar_kolu`) ABS kuponu ölçüldükten sonra basılır. |

Güncel plaka dağılımı ve süreler: bölüm 8 (`out/bambu/BASKI_SIRASI.md`, 2026-11-23). Aşağıdaki parti tabloları eski ayrımdır; plaka sırası bölüm 8'dedir.

## 2. Kupon prosedürü (T1)

Dosya: `a_test_kuponu` (100,0 x 76,0 x 6,0 mm, destek yok). Aynı katman ve duvar profiliyle bas ki ölçü gerçek parçalara aktarılabilsin (öneri: 0,16 mm, 3 duvar, X-Y delik telafisi kapalı; profil değişirse kuponu yeniden bas). Satırlar ustten alta, sütunlar soldan sağa (adım 16 mm); delik yanında oyma çap etiketi vardır (yazı fontu üretimde yoksa etiket çıkmayabilir, sıra yine aynıdır).

| Satır | Delikler (mm) | Ölçü ve deneme | `params.py` sabiti (şimdiki) | Yeniden üret / bas |
|---|---|---|---|---|
| 1 Çubuk | 3,0 / 3,1 / 3,2 / 3,3 | İç çene ile delik çapı; 3 mm çubuğu elle itmek: girer ve oynamaz | `CUBUK_DELIK` (3,2); `CUBUK_OLUK_R` (1,6) ayrı sabittir, otomatik bağlı değil: elle `CUBUK_DELIK / 2` yap | `e_ray_tasiyici` (pim delikleri, çubuk oluğu) |
| 2 623ZZ | 10,0 / 10,1 / 10,2 / 10,3 | Önce rulmanın dış çapını ölç; elle bastır (gerekirse tahta kalasla hafif); çıkınca pürüzsüz dönmeli, parça çatlamamalı | `RULMAN_YUVA` (10,2; tasarım özeti 10,15-10,2) | `b_yatak_blogu_arti`, `b_yatak_blogu_eksi` |
| 3 M3 | 3,0 / 3,1 / 3,2 / 3,3 / 3,4 | M3 cıvata deliği geçer, oynamaz | `M3_DELIK` (3,2) | `b_mentese_kule`, yatak blokları, `e_ray_tasiyici`, `f_tavan_tuneli`, `d_ayar_kolu`, `h_kablo_tutucu`, uc.py parçaları (`g_uc_blok_*`, `e_tel_kelepce`) |
| 4 M4 | delik 4,0 / 4,2 / 4,4; uzun yuva 4,4 x 14; somun cebi | M4 cıvata deliği ve yuva; somun cebine somun otursun | `M4_DELIK` (4,4), `M4_ADAM` (7,3) | `c_servo_yatagi`, `h_esp32_plaka`, `g_limit_ayagi` |

Karar (T1): oturan en yakın kupon ölçüsünü yaz, `params.py`'da ilgili sabiti değiştir, ardından `mechanical/` içinde `python uret.py` ve `python kontrol.py` (117 kontrol, FAIL çıkış kodu 1). Hepsi gevşek ya da hepsi sıkıysa payı ±0,05 mm adımlarla değiştirip yeni kupon bas; gerçek parçalara geçme (T1 "Başarısızsa"). Kupon `MIL_DELIK` (3,4), rulman yuva derinliği (`RULMAN_YUVA_DER` 4,2) ve `M3_KILAVUZ` (2,6, vidalanan kılavuz delikleri) ayrı değişkenlerdir, kuponda sınanmaz; gerçek parçada denenir.

## 3. Parça başına baskı tablosu

Dosya adı = `<ad>.stl` / `<ad>.3mf`. Yön, adet, malzeme `baski_listesi.md`'den. Katman, duvar, dolgu, destek ve brim sütunları **öneridir**. Bambu Studio profil adları (0,12 Fine / 0,16 Optimal / 0,20 Standard) varsayımdır.

### Parti 1

| Dosya | Adet | Malzeme | Yön | Katman | Duvar | Dolgu | Destek / brim | Not |
|---|---|---|---|---|---|---|---|---|
| a_test_kuponu | 2 | PLA + ABS | modelleme yönü | 0,16 | 3 | %15 | yok / yok | Bölüm 2. 1 PLA, 1 ABS (ABS kuponu servo/rotil/boynuz delikleri içindir, ABS çeker). |
| e_ray_tasiyici | 2 | PLA | modelleme yönü, düz | 0,12-0,16 | 3 | %15-20 | yok / yok | 250 x 28,8 x 13,5, tablaya 6 mm payla sığar, brim koyarsan sığmaz: brimsiz ve temiz tabla (öneri). İki parça aynı STL, yan yana sığar. Ray yüzeyi kritik. |
| e_tel_kelepce | 2 | PLA | y ekseninde -90 | 0,16 | 4 | %30 | yok / yok | Klemens cebi yukarı. Klemens ölçüsü kumpasla doğrulanmadı (bölüm 6). |
| j_bilye_kafesi | 2 (1 + 1 yedek) | PLA | x ekseninde +180 (ters) | 0,12-0,16 | 4 | %30 | yok / yok | Pimler yukarı, dik pim katman çizgisinden kırılgan: toplam 2 adet bas (1 kullanım + 1 yedek). |
| b_mentese_kule | 2 | PLA | x ekseninde -90 (duvar yatık, flans üstte) | 0,2 | 4 | %20-30 | yok / yok | Mil ve ahşap vidası yükü: duvar çok. Destek yok, z_min = 0 (2026-11-23). İki adet aynı STL. |
| b_yatak_blogu_arti | 1 | PLA | x ekseninde +90 | 0,16 | 4 | %30 | yok / yok | Rulman yuvası yukarı; yatay M3 delikleri köprülenir. |
| b_yatak_blogu_eksi | 1 | PLA | x ekseninde -90 | 0,16 | 4 | %30 | yok / yok | Aynalı çift: ayrı dosya, çevirme/yansıtma yapma. |

### Parti 2

| Dosya | Adet | Malzeme | Yön | Katman | Duvar | Dolgu | Destek / brim | Not |
|---|---|---|---|---|---|---|---|---|
| c_servo_yatagi | 1 | ABS | modelleme yönü | 0,2 | 4 | %40+ | yok / brim şart | 178,4 x 39 x 58 uzun parça, burulabilir: ABS, P1S kapalı oda, brim şart. (Eski, 2026-11-22 kararıyla değişti: PETG tercihi ve A1 notu.) |
| c_servo_kolu_adaptoru | 1 | ABS | modelleme yönü, yatık | 0,2 | 4 | %40+ | yok / brim şart | Boynuz vida deseni doğrulanmadı (bölüm 6). |
| d_ayar_kolu | 1 | ABS | x ekseninde +180, flans tablada | 0,2 | 4 | %40+ | yok / brim şart | 185 x 16 x 25,5; şerit dik, brim stabilite için iyi. |
| f_tavan_tuneli | 2 | PLA | x ekseninde +180 (tavan tablada) | 0,2 | 3 | %15 | yok / yok | 250 mm, tabla payı için brim yok; M3 vida ile çıkarılabilir (boy `tedarik.md` §2.9: M3x25; kodda M3x30 yazıyor). |
| g_uc_blok_tampon | 1 | PLA | modelleme yönü, kollar tablada | 0,2 | 4 | %25 | yok / yok | Plaka dik. |
| g_uc_blok_tof | 1 | PLA | modelleme yönü, kollar tablada | 0,16-0,2 | 4 | %25 | ToF çerçevesi için destek (üst bar köprü) / yok | ToF kart cebi ve halka ölçüsü doğrulanmadı (bölüm 6). Destek yalnız çerçeveye, 13 mm pencere temiz kalmalı. |
| g_limit_ayagi | 1 | PLA | modelleme yönü, sütun dik | 0,2 | 4 | %25 | yok / brim 3-5 mm (öneri) | 32 x 13 x 74,6 ince uzun sütun, ped cebi yukarı (+y ucu). |
| g_limit_kopru / g_limit_cifti | 1 + 1 | PLA | modelleme yönü, sütun dik | 0,2 | 4 | %25 | yok / brim | +x ucu köprü (39,3 x 10,5 x 70,7), -x ucu ikiz ayak (32 x 24 x 74,6); ped cebi yukarı. 04 plakasında. |
| g_tampon_pedi | 8 | PLA | modelleme yönü | 0,2 | 2-3 | %100 | yok / yok | 5 x 3 mm; 8 adet (`baski_listesi.md`; çift yanlı limit için yedekli). Bant yalnız T11'de bilye sekerse (`tedarik.md` §2.7). TPU yok. |
| g_tof_halka | 1 | PLA | modelleme yönü | 0,2 | 2-3 | %100 | yok / yok | 16 x 16 x 1 mm, 1 yedek bas (öneri). TPU yok. |
| h_esp32_plaka | 1 | PLA | modelleme yönü | 0,2 | 3 | %15 | yok / yok | ESP32 delik aralığı (72 x 47) doğrulanmadı. |
| h_kablo_tutucu | 5 | PLA | modelleme yönü | 0,2 | 3 | %20 | yok / yok | 06 plaka 1'de. 5 adet = USB 1 + alt yol U1 2 + U2 1 + yedek 1 (2026-11-23). İç Ø9, plaka 31 x 14. |
| h_kiris_kablo_klipsi_a / _b, h_kablo_dikme, h_kablo_kanali_a / _b / _kapak, h_kablo_gromet, h_taban_ayagi | 5+3, 1, 1+1+1, 3, 4 | PLA | a/b: y +90; dikme: dik; ayak: x +180 | 0,2 | - | %20 | yok / yok | 06 projesi (`06_Kablo_Yollari_PLA`, plaka 1 ve 2). Ayrıntı ve adetler: `kablolama.md` §6.1. Ağırlık ve süre `out/baski_listesi.md` ile dilimlemede doğrulanır. |

**Ara bilezik basılır (hırdavat değil):** `b_ara_bilezik` x4 PLA (iç Ø3,2, dış Ø5,0, boy 6,2; 2 kullanım + 2 yedek; dış Ø ölçü bekliyor, `OLCULECEK`). Geçme pimi (3x16 mm, 4 adet = 2 kullanım + 2 yedek; `e_ray_tasiyici` uç pim delikleri) hırdavatçıdan alınır (`docs/satin-alma/mekanik-kalemler.md`).

## 4. Baskı sonrası kontrol listesi

Dijital kumpasla, parça başına bir kez; ölçüleri yaz. Tasarım değerleri `params.py`'dandır, "hesap" yazılanlar sabitlerden türetilmiştir.

| Parça | Ölçü | Hedef | Kabul (öneri) |
|---|---|---|---|
| e_ray_tasiyici | Etekler arası iç genişlik | 21,4 (hesap: KIRIS_G 21 + 2 x 0,2 pay) | Gerçek kirişle (ahşap, kumpasla ölç) elle kayarak oturur, sallanmaz |
| e_ray_tasiyici | Çubuk oluğu (yuvarlak, Ø) | 3,2 | 3 mm çubuk boydan boya oluğa yatar, uçtan uca düz |
| e_ray_tasiyici | Tel yatağı (L basamak) | taban tel alt yüzünde (omuzdan 1,07 yukarı), dış dayanak duvarı 0,8 kalın, tel eksenine kadar (taban + 0,16); iç kenar 60° pahlı | Taban düz, duvar tel boyunca kopuk yok; iç pah bilyeye bakan kenar pürüzsüz (eğe/zımpara yok) |
| e_ray_tasiyici | Uç pim delikleri | 3,2 (kupon sonucu) | 3 mm çubuk pim (hırdavat: 3 mm ahşap dübel ya da çelik pim, 3x16) girer, oynamaz; sıkıysa 3 mm matkap |
| e_ray_tasiyici | İndeks delikleri aralığı | 10 mm adım | 6 ardışık deliğin aynı kenarları arası 50,0 mm civarı |
| j_bilye_kafesi | İç boy | 14,3 | Bilye (kumpasla ölç) sürtünmeden girer ve çıkar |
| j_bilye_kafesi | Pim Ø | 2,8 | İndeks deliğine (3,2) elle girer, ±0,2 mm oyunla |
| b_yatak_blogu_* | Rulman yuvası | kupon sonucu (şimdi 10,2) | Rulman sıkı oturur, pürüzsüz döner, çatlak yok |
| b_mentese_kule | Mil deliği | 3,2 | M3 x 55 mil geçer |
| Tüm | Çapak | 0 | Fil ayağı ve delik kenarı çapağı kesici/zımpara ile temizle (ray yüzeyine dokunma) |

Dereceli geçiş denemesi: kupondaki gibi, çubuğu, rulmanı ve vidayı gerçek parçadaki deliğe de dene (girer, oynamaz, zorlamadan). Kupondaki aynı ölçülü deliğe oturan şey gerçek parçaya oturmuyorsa, kupon ile parça farklı profille basılmıştır: ayarı eşitle.

Yedek (karar 2026-11-22): `j_bilye_kafesi` toplam 2 adet (1 kullanım + 1 yedek); eski "4 yedek bas" ifadesi `uret.py` ve `baski_listesi.md`'den kaldırıldı. Kafes pimi kırılırsa kafes parçası ucuz (~3 g, ~0,2 sa). Tampon pedi zaten 6 (3 kullanım + 3 yedek, PLA), halka +1, tel kelepçesi +1, yatak bloğu çifti +1 (öneri).

## 5. 3MF mi STL mi

- İki biçim de aynı yönde, baskı yönüne çevrilmiş ve z = 0'a oturmuş olarak yazılır (`yardimci.disa_aktar`); yön 3MF'e özgü değildir.
- Öneri: 3MF kullan (birim mm tanımlıdır; ölçek karışmaz). STL de olur, Bambu Studio birimi mm alır.
- İçe aktar: Bambu Studio > Dosya > İçe Aktar (ya da dosyayı sürükle). Otomatik yönlendirme ve "yüzeye yatır" kullanma: parça yönü bilerek verilmiştir (özellikle yatak blokları +90 / -90, kafes ve tünel ters).
- Ölçek 1:1: parçayı seç, sağ paneldeki boyutları `baski_listesi.md` "ölçü" sütunuyla karşılaştır (ör. ray 250,0 x 28,8 x 13,5). %100 dışında ölçek verme.
- İlk katman: önizlemede tabladaki yüz düz ve geniş olmalı (ray alt yüzü, kafes ve tünel tavanı, ayar kolu flansı). Tabla temiz; ABS için brim ve kapalı oda (P1S). (Eski, PETG kullanılmadığı için geçersiz: PETG için PEI'ye ayırıcı notu.)

## 6. Bilinen belirsizlikler

| Konu | Durum | Etki |
|---|---|---|
| Tel yatağı | Taban yüksekliği (`TEL_TABAN_W`) katmana nicelenir: 0,16 mm katmanda en çok +0,07 (Δ 0,19 → 0,26, kabul ≤ 0,3), 0,2'de +0,03; duvar üstü tek katman (0,16) | Tel dış duvara yaslanır, uçlardan da gerilir (`NOTLAR.md` madde 5); duvar kopuksa eğe değil yeniden bas |
| MG996R ölçüleri (`DOGRULA`) | Gövde 40,7 x 19,7, kulak aralığı 49,5 / 10, kulak alt 24,5, mil ofseti 10,2, boynuz kalınlığı 2,5, PCD 20 / 4 x 2,2 | `c_servo_yatagi`, `c_servo_kolu_adaptoru`: 2. parti, kumpasla ölç, gerekirse `params.py` + `python uret.py` |
| VL53L0X CJMCU-530 | Kart 12 x 18, kalınlık 1,6, sensör yüksekliği 1,5; kart/delik konumu bilinmiyor | `g_uc_blok_tof` cep ve çerçeve; 13 mm pencere (`TOF_PENCERE_D`) T17'de doğrulanır |
| Klemens cebi (5,08 mm 2'li, 10,4 x 7) | `DOGRULA` | `e_tel_kelepce` 1. partide basılıyor; cep yanlışsa yalnız bu küçük parça yeniden basılır |
| ESP32 delik aralığı 72 x 47, rotil gövdesi 8 x 5 | `DOGRULA` | `h_esp32_plaka`, `d_ayar_kolu` |
| ToF tek uçta, limit ayağı tek sütun | Tasarım kararı (`NOTLAR.md` 7, 8) | Baskı kararı değil, ayrıca test (T17) |
| ABS çekmesi | ABS PLA'dan farklı çeker; ABS parçalarının delik payı PLA kuponundan alınamaz | ABS kuponu (parti 1a) ölçülür, `c_servo_yatagi`, `c_servo_kolu_adaptoru`, `d_ayar_kolu` payı oradan |
| PLA tampon pedi | TPU yok, PLA sert | T11'de bilye sekerse 1 mm köpük çekirdekli çift taraflı bant (`tedarik.md` §2.7) |
| Kablo tutucu konumu | 5 adet = USB 1 + U1 2 + U2 1 + yedek 1; eski üç üst tutucu (x = -40) kalktı (2026-11-23) | kapandı |

## 7. Kaynak tutarsızlıkları

- `mekanik-testler.md` T1 ve `tasarim-ozeti.md` §4 rulman yuvası 10,15-10,2 der; kupon 10,0 / 10,1 / 10,2 / 10,3 içerir (10,15 yok). Sonuç 10,1 ile 10,2 arasında kalırsa ±0,05 adımlı yeni kupon gerekir.
- `CUBUK_OLUK_R` (1,6) `CUBUK_DELIK`'e bağlı değil: kupon çubuk sonucu değişirse ikisini ayrı güncelle.
- Kontrol sayısı: `params.py` ve `kontrol.py` 162/162 PASS (2026-11-23, `KESINLESTI.md`); eski 103 ve 117 sayımları geçersiz.

## 8. Güncel plaka dağılımı (2026-11-23, `out/bambu/BASKI_SIRASI.md`)

30 parça / 61 adet, 6 Bambu projesi, 10 plaka (P1S, PLA ve ABS). Hazır plakalar önce, ölçü bekleyenler en sonda. Kaynak: kesinleşen baskı listesi (2026-11-23); plaka sırası ve süreler `out/bambu/BASKI_SIRASI.md`.

| Sıra | Durum | Proje / plaka | Parçalar | Süre | Gram |
|---|---|---|---|---|---|
| 1 | HEMEN | 01 Kupon PLA | a_test_kuponu x1 | 0 sa 53 | 26,7 |
| 2 | HEMEN | 02 plaka 1 Kupon ABS | a_test_kuponu x1 | 0 sa 51 | 22,1 |
| 3 | HAZIR (kupon sonrası) | 03 plaka 1 Kafes + uç blok | j_bilye_kafesi x2, e_tel_kelepce x2, g_uc_blok_tampon x1 | 1 sa 13 | 24,2 |
| 4 | ÖLÇÜ BEKLİYOR (çıta) | 03 plaka 2 Ray | e_ray_tasiyici x2 | 3 sa 13 | 78,5 |
| 5 | ÖLÇÜ BEKLİYOR (çıta) | 03 plaka 3 Tünel | f_tavan_tuneli x2 | 2 sa 50 | 88,5 |
| 6 | HAZIR (kupon sonrası) | 04 Menteşe + limit (köprü, çifti dahil) | b_mentese_kule x2, b_yatak_blogu_arti/eksi, g_limit_ayagi x1, g_limit_kopru x1, g_limit_cifti x1, g_tampon_pedi x8 | 2 sa 18 | 61,2 |
| 7 | HAZIR (kupon sonrası) | 06 plaka 1 Kablo klips + kanal + gromet + tutucu | h_kiris_kablo_klipsi_a x5, h_kiris_kablo_klipsi_b x3, h_kablo_dikme x1, h_kablo_kanali_a/b/kapak x1, h_kablo_gromet x3, h_kablo_tutucu x5 | 2 sa 24 | 58,9 |
| 8 | HAZIR (kupon sonrası) | 06 plaka 2 Taban ayakları | h_taban_ayagi x4 | 1 sa 00 | 37,6 |
| 9 | ÖLÇÜ BEKLİYOR (breadboard, XH, ToF kartı, 623ZZ) | 05 ESP32 + XH + ToF + bilezik | h_esp32_plaka x1, h_xh_plaka x1, g_uc_blok_tof x1, g_tof_halka x1, b_ara_bilezik x4 | 1 sa 52 | 54,1 |
| 10 | ÖLÇÜ BEKLİYOR (servo) | 02 plaka 2 Tahrik ABS | c_servo_yatagi x1, c_servo_kolu_adaptoru x1, d_ayar_kolu x1 | 1 sa 40 | 47,9 |

Sıra **kritik yol**dur (2026-11-23, `bambu_rapor.KRITIK_YOL`): sensör go/no-go (en geç Cmt 5 Ara, T18) kafes, tel kelepçesi, uç blok, ray ve tünele bağlıdır; çıta, 3 mm çubuk, 623ZZ ve cıvata aynı yerel alışverişten geldiği için ray ve tünel kablo yollarından önce basılır. "ÖLÇÜ BEKLİYOR" bir önkoşul etiketidir, öncelik değildir. Plaka 9 ve 10 ürün gelişine bağlıdır; Bambu Studio'da plakadaki bazı nesneler silinerek yalnız ölçüsü hazır parçalar basılabilir (ör. breadboard ve XH ölçülünce yalnız `h_esp32_plaka` + `h_xh_plaka`).

Toplam (plaka sürelerinin toplamı): 18 sa 14 dk, 499,7 g (dilimleyici değerleri, `KESINLESTI.md`).

Ölçü bekleyen parçalar (ölçü gelmeden basılmaz; kopyalar `out/olculecek/`): `c_servo_kolu_adaptoru` (MG996R boynuz vida çemberi), `e_ray_tasiyici` ve `f_tavan_tuneli` (çıta genişliği, `KIRIS_G`; tünel `TUNEL_VIDA_Y` elle bağlı), `h_esp32_plaka` (breadboard eni/boyu), `h_xh_plaka` (XH-M401 boy/en, klemens), `g_uc_blok_tof` (CJMCU-530 delik, sensör kayması, kalınlık), `b_ara_bilezik` (623ZZ iç halka dış çapı). Hazır plakalar kupon ölçüsü sonrası basılır.

ABS makarası elde (kullanıcı teyidi 2026-11-23). Takip: `out/bambu/BASKI_TAKIP.xlsx`.
- (Çözüldü 2026-11-22) Kafes "4 yedek bas" ifadesi: toplam 2 adet (1 + 1 yedek), bölüm 4.
