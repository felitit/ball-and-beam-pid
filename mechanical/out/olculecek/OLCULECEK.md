# Ölçü bekleyen parçalar

Bu klasör `out/stl` ve `out/3mf` içindeki kopyalardır. **Bu parçalar ürün gelip ölçü alınmadan basılmaz.** Asıl dosyalar `out/stl`, `out/3mf` altında durur, burası yalnız görünürlük içindir. Kopyaları Dilimleme adımı "Son tazeleme" adımında yeniler.

Tarih: 2026-11-23 (son tazeleme), parça kaynağı commit `8a804da`. Bu klasördeki 7 STL/3MF kopyası `out/stl`, `out/3mf` ile birebir aynıdır (bayt/mesh denetimi, bu parçalar son tazelemede değişmedi). Sabit adları `params.py`'de, `kontrol.py` sonunda `UYARI OLCULECEK` olarak listelenir.

| Parça | Bağlı sabit ve kaynak | Ne ölçülecek | Ölçü sapar ya da kaynakta yoksa |
|---|---|---|---|
| `e_ray_tasiyici` | `KIRIS_G=21` (`parcalar/ray.py:39`) | Çıta gerçek genişliği (nominal 8x21), kumpasla | Genişlik 21'den farklıysa `KIRIS_G` değişir, parça yeniden üretilir |
| `f_tavan_tuneli` | `KIRIS_G` üzerinden türetilir: `ETEK_IC_Y = KIRIS_G/2 + TASIYICI_PAY` (10,7), `TUNEL_VIDA_Y = ETEK_IC_Y + 1,7` (12,4), etek 10,7..14,4 (`params.py`) | Aynı çıta ölçüsü | `KIRIS_G` değişirse ray ve tünel birlikte otomatik değişir. Etek dış yüzü (`TASIYICI_GEN/2` = 14,4) sabittir: `KIRIS_G` büyürse etek daralır, `kontrol.py` `tunel vida ekseninde etek ...` kontrolü uyarır (KIRIS_G=23 denemesinde parça hatasız kurulur) |
| `g_uc_blok_tof` | `TOF_KART_DW`, `TOF_PCB_T`, `TOF_SENSOR_H`, `TOF_MONTAJ_DELIK_D` (`parcalar/uc.py`) | CJMCU-530: sensörün kart merkezine kayması, kart kalınlığı, sensör yüksekliği, montaj deliği çapı ve konumu, pin yönü | Kaynakta yok. Şimdilik yalnız cep (10,5x13,3), delik yok. |
| `c_servo_kolu_adaptoru` | `KOL_VIDA_D=2,2`, `KOL_VIDA_PCD=20` (`parcalar/servo.py`) | MG996R boynuz vida çemberi ve yuva genişliği | Ark yuvası 18-22 mm çemberi karşılar, bu aralıktaysa değişmez |
| `b_ara_bilezik` | `ARA_BILEZIK_D_DIS=5,0` (`parcalar/mentese.py`) | 623ZZ iç halka dış çapı | Çok ucuz parça, gerekirse dış Ø küçülür |
| `h_esp32_plaka` | `BB_L=164`, `BB_G=55,7` (kullanıcı ölçtü 2026-11-24: 164 x 55,7 x 9,5) | ESP32 kart konumu | Plaka 182x62,7x3 (pay 9 / 3,5, cep yok: breadboard 6 dolu ayağa oturur). `BB_H` 8,5 olarak kaldı (yalnız görsel) |
| `h_xh_plaka` | `XH_L=61`, `XH_G=41`, `XH_KLEMENS` | XH-M401 gerçek boy/en, klemens yönü ve adımı | Cep 61x41 + 0,2 pay. Klemens taşarsa cep büyür |

**Bu klasörde olmayan ama ölçülecekler (parçayı doğrudan etkilemiyor):** rotil `a` ve gövde kalınlığı (biyel çubuk boyu), ahşap vidası baş yüksekliği, kablo kalınlığı, kondansatör bacak aralığı, servo kablo çapı, 623ZZ iç halka. Tam liste: `python kontrol.py` sonu.

## Dolaylı bağımlılık taraması (Dilimleme adımı, 2026-11-23, ölçüyle)

Yöntem: `params.py` kopyasında her ölçülecek sabit tek tek ~%10 + 0,3 büyütüldü (türetilmiş sabitler dahil, kaynak metni yamalandı), 20 parçanın hepsi yeniden kuruldu, hacim ve sınır kutusu karşılaştırıldı (eşik 0,01). Sonuç: hangi parça gerçekten etkileniyor.

| Sabit | Etkilenen parça (kodda) |
|---|---|
| `KIRIS_G` | `e_ray_tasiyici` ve `f_tavan_tuneli` (tünel vida ekseni `TUNEL_VIDA_Y` artık `KIRIS_G`'den türetilir; uç blokları, kafes, ayar kolu **etkilenmez**). Tarama sonrası (2026-11-23) tünel bağı koda alındı: `KIRIS_G` 21 -> 23 denemesinde ray ve tünel birlikte değişir |
| `TOF_KART_DW`, `TOF_PCB_T`, `TOF_SENSOR_H`, `TOF_KART_Y/W`, `TOF_BASLIK_N` | yalnız `g_uc_blok_tof` |
| `KOL_VIDA_D` | yalnız `c_servo_kolu_adaptoru` |
| `ARA_BILEZIK_D_DIS` | yalnız `b_ara_bilezik` |
| `BB_L`, `BB_G` | yalnız `h_esp32_plaka` |
| `XH_L`, `XH_G` | yalnız `h_xh_plaka` |
| `KOL_VIDA_PCD`, `TOF_MONTAJ_DELIK_D`, `ESP_SIRA_ARALIK`, `ESP_KART_T`, `ROTIL_GOV_B`, `KABLO_D_INCE`, `KOND_BACAK_ARALIK`, `SERVO_KABLO_D` | **hiçbir parça** (yalnız montaj/kablo/görsel, `kontrol.py` ve Solid zinciri) |
| `AHSAP_BAS_K`, `XH_KLEMENS` | değer yok / parçada kullanılmıyor |

Sonuç: ölçülecek tablo (yukarıdaki 7 parça) eksiksiz. `d_ayar_kolu`, `b_mentese_kule`, kablo tutucu ve diğer parçalar ölçü beklemiyor. `KOL_VIDA_PCD` yalnız ark yuvası aralığı (18-22) dışına çıkarsa parçayı değiştirir. Ölçü gelince ilgili sabit `params.py`'de güncellenir, `python uret.py` + `python kontrol.py` + `bambu_proje.py --dogrula` yinelenir.
