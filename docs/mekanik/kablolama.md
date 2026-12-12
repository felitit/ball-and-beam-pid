# Ball and Beam: Kablolama ve İlk Güç Testi

Tarih: 2026-11-22; güncelleme 2026-11-23 (Micro USB, 12 V adaptör + XH-M401 buck, 4 pinli ToF, XSHUT yok, ESP breadboard dağıtımı). Kapsam: ESP32 (38-pin, CP2102), ADS1115, VL53L0X, MG996R servo, Ni80 tel algılama zinciri ve güç. Sayılar şu belgelerden alındı: `docs/mekanik/tasarim-ozeti.md`, `docs/arge/parts.md` (§2.2, 2.4, 2.6, 3.2, 3.3, 3.5, 4, 7), `docs/arge/model.md` (§6), `docs/protocol.md`, plan Task 13-15, `progress.md` (R17, R20). Test prosedürleri `docs/mekanik/mekanik-testler.md` içindedir.

## 0. İşaretler (bu belgede nasıl okunur)

- Kaynak belirtilmemiş sayı yok sayılmasın diye iki etiket kullanılır:
  - **doğrulanmadı, kumpas/multimetre ile kontrol et**: kaynak belgelerde olmayan, genel bilgiye dayanan olgu (ör. ESP32 pin davranışı, servo kablo renkleri, modüldeki çekme dirençleri). Kartı/modülü eline alınca kendin kontrol et.
  - **öneri, kaynakta yok**: ben koyduğum eşik ya da pratik öneri. Beğenmezsen değiştirebilirsin.
- Etiketsiz sayılar yukarıdaki kaynak belgelerden gelir ya da onlardan hesaplanmıştır (hesap belirtilir).
- Bu belge kod yazmaz. Pin numaraları Task 13'te `firmware/include/config.h` içine yazılır; burada yazılanlar o dosyanın girdisidir.

## 1. Bağlantı tabloları

### 1.1 ESP32 pinleri (38-pin geliştirme kartı)

| Sinyal | ESP32 pini | Karşı uç | Not |
|---|---|---|---|
| I2C SDA | GPIO21 | ADS1115 SDA, VL53L0X SDA | ESP32 varsayılan SDA pini |
| I2C SCL | GPIO22 | ADS1115 SCL, VL53L0X SCL | ESP32 varsayılan SCL pini. Hız 400 kHz (parts.md §3.5) |
| Servo PWM | **GPIO18** (alternatif GPIO13) | Servo sinyal teli (isteğe bağlı 220-470 Ω seri direnç üzerinden) | 50 Hz, LEDC ≥ 14 bit (parts.md §3.2). Gerekçe §2'de |
| VL53L0X XSHUT | yok | — | CJMCU-530 4 pinli (VIN, GND, SDA, SCL), XSHUT pini yok. GPIO19 kullanılmaz (2026-11-23) |
| 3V3 | 3V3 | ADS1115 VDD, VL53L0X VIN, 22 Ω (tel üst) | Toplam yük: tel zinciri ≈ 65 mA + modüller. 3V3 regülatörünün akım sınırı karta bağlı (parts.md §3.3) |
| GND | GND | Ortak toprak (§3) | |
| USB | Micro USB (CP2102) | PC | Veri destekli kablo şart (§10). 230400 baud seri protokol |

ADS1115 ALRT/RDY pini bağlanmaz. A2 ve A3 boş kalır (isteğe bağlı oranmetrik normalizasyon için ayrılabilir, parts.md §3.3).

### 1.2 ADS1115 ve algılama zinciri

| Uç | Bağlantı |
|---|---|
| ADS1115 VDD | 3V3 (+ 100 nF seramik, VDD-GND arası, modüle yakın) |
| ADS1115 GND | Ortak toprak |
| ADS1115 ADDR | GND, adres **0x48** |
| ADS1115 A0 | Algılama rayı (iletken 3 mm çubuk) |
| ADS1115 A1 | Telin alt ucu (GND tarafındaki uç, 22 Ω'a girmeden hemen önce) |
| Algılama rayı - GND | 100 kΩ (temas kaybında rayı GND'ye çeker, parts.md §3.3). **Öneri: 1 MΩ.** 100 kΩ ile temas direnci R_c = 200 Ω ≈ 3,3 mV ≈ 3,8 mm konum ofseti yapar, 1 MΩ ile ≈ 10 kat az (`mekanik-testler.md` T7). 1 MΩ için ADS1115 giriş empedansını datasheet ile doğrula |
| 3V3 - tel üst ucu | 22 Ω, 0,5 W |
| Tel alt ucu - GND | 22 Ω, 0,5 W |
| Tel | Ni80 **28 GA** (0,32 mm, 13,47 Ω/m), 500 mm ≈ **6,74 Ω** (R-M11, `tedarik.md`). 29 GA (≈ 8,5 Ω, tel düşümü ≈ 0,53 V) PGA ±0,512 V'u aşacağı için satın alınmadı. Ayrıntı `mekanik-testler.md` T6 |
| ESP32 3V3 - GND | 100 nF seramik, ESP32 3V3 pinine yakın (parts.md §2.6, kural 3) |
| A0 - GND (isteğe bağlı) | 100 nF seramik, ADS1115 girişine yakın: sinyal filtresi (parts.md §3.3). Kutup ≥ 50 Hz kalmalı: kaynak direnci ≤ ≈ 32 kΩ (hesap: 1/(2π·R·100 nF) ≥ 50 Hz). Başta takma; gürültü varsa `mekanik-testler.md` T18'de dene. 1 MΩ çekmeyle birlikte **takma**: temas kaybında τ = 1 MΩ·100 nF = 100 ms olur ve temas kaybı geç algılanır |

Firmware tarafı (Task 13, bilgi için): fark girişi A0-A1, PGA **±1,024 V** (GAIN_FOUR, tek karar; 28 GA'da tel düşümü ≈ 0,44 V, tam ölçeğin ≈ %43'ü), 860 SPS, sürekli mod (parts.md §3.3, 3.5; PGA için R-M11). ±0,512 V yalnız ileride daha ince çözünürlük için bir seçenektir, bkz. `mekanik-testler.md` T6. Protokolde ham değer işaretli ADC sayımına +32768 eklenerek yollanır (R17).

### 1.3 Servo ve güç

| Uç | Bağlantı |
|---|---|
| XH-M401 çıkışı 5 V (+) (12 V adaptörden buck ile) | Servo V+ (kırmızı), 1000 µF 16 V kondansatör (+) |
| 12 V adaptör (-) ve XH-M401 çıkış GND (-) | Servo GND, kondansatör (-), **ESP32 GND**, ADS1115 GND |
| Kondansatör | Servo konnektörüne mümkün olduğunca yakın (≤ 10 cm, öneri, kaynakta yok). Kutup: şeritli bacak (-) |
| Servo sinyal | GPIO18, isteğe bağlı 220-470 Ω seri direnç |
| ESP32 5V/VIN pini | Servo 5 V'una **bağlanmaz**. Servo 5 V'u ESP32'nin USB 5 V'undan alınmaz (parts.md §2.6, kural 1) |

### 1.4 VL53L0X (yedek sensör)

| Uç | Bağlantı |
|---|---|
| VIN | 3V3 (parts.md: 2,8-3,3 V besleme). Modülde regülatör/seviye çevirici olup olmadığı doğrulanmadı, kumpas/multimetre ile kontrol et: yine de 5 V'a bağlama |
| GND | Ortak toprak |
| SDA, SCL | Aynı I2C hattı (GPIO21, GPIO22). Adres **0x29** (R20) |
| XSHUT | yok (4 pinli modül) |

### 1.5 ESP32 breadboard dağıtımı (Solid bulgusu, 2026-11-23)

- ESP32 pin aralığı **22,86 mm** (beklenen, ölçülecek; `ESP_SIRA_ARALIK`). Pinler 5 delikli şeridin 4. satırına düşer (±11,43); yalnız dış 5. delik (±13,97) boştur. Yani her ESP pini başına tek tel bağlanır.
- 3V3 / GND / SDA / SCL dağıtımı ADS1115 başlığı sütunlarından yapılır: aynı sütun aynı nettir, 4 boş iç delik.
- ESP plakası 183 × 62 × 3 mm, vidasız (dolu ayak 8 mm); breadboard taşınır.

## 2. Pin seçimi gerekçeleri

**I2C: GPIO21/22.** ESP32'nin varsayılan I2C pinleridir (doğrulanmadı, kumpas/multimetre ile kontrol et: kartının pin şeması). Ek ayar gerektirmez.

**Servo PWM: GPIO18 öneri, GPIO13 ikinci seçenek.** Nedenler (hepsi ESP32 genel bilgisidir, doğrulanmadı, kumpas/multimetre ile kontrol et: kartının pin şeması):

1. LEDC (PWM) çevre birimi her çıkış pinine atanabilir, pin seçimi PWM kalitesini etkilemez.
2. **Strapping pinlerinden kaçın:** GPIO0, 2, 5, 12, 15. Bunlar açılışta durumu okunan pinlerdir. Servo sinyali bu pinlerden birine bağlıysa açılışta seviye yanlış okunabilir ya da servo açılışta sıçrayabilir. GPIO12 özellikle riskli (flash gerilim seçimi), kart hiç açılmayabilir.
3. GPIO1 ve GPIO3 USB-seri (UART0) hattıdır, protokol bunları kullanır. GPIO6-11 flash'a bağlıdır. Kullanma.
4. GPIO34-39 yalnız girişe yarar, PWM çıkışı veremez.
5. GPIO18 strapping, UART ya da flash pini değildir, açılışta sinyal üretmez: en temiz seçenek. GPIO13 de strapping değildir ama JTAG pinidir ve ADC2 kanalıdır. Wi-Fi bu projede kullanılmadığı için ADC2 kısıtı sorun olmaz (parts.md §2.4: kısıt Wi-Fi ile çakışmadır), yine de GPIO18 tercih edilir.
6. Kart üzerindeki yazı etiketi (D18/G18) kartlara göre değişebilir. Pini kart şemasından teyit et.

**Açılışta servo sıçraması:** ESP32 açılırken GPIO18 kısa süre kararsız olabilir. İstersen sinyal hattına 10 kΩ'luk GND'ye çekme direnci ekle (isteğe bağlı, öneri, kaynakta yok).

## 3. Devre şeması (ASCII)

Yönler: tel üst ucu (3V3 tarafı) **+x ucudur**, alt uç (GND tarafı) **-x ucudur**. Model sensör bölümü (model.md §6): `V ∝ (x + L/2)/L`, sayım konumla birlikte artar. +x, biyelin bağlandığı (servo/ayar kolu) yarıdır (tasarim-ozeti §3). Kiriş üzerinde "+" ucunu işaretle. Bu eşleşme `mekanik-testler.md` T10 ile doğrulanır.

```
A) GÜÇ VE ORTAK TOPRAK

  Priz --> [12 V ADAPTÖR] --> [XH-M401 buck, çıkış 5 V]
              (+5V)                                 (GND)
                |                                     |
                +-------+---------------+             |
                |       |               |             |
                |   [1000 uF 16V]       |             |
                |    (+)  (-)           |             |
                |     |    +------------|-------------+---> ESP32 GND
                |     |    |            |             +---> ADS1115 GND
                |     |    |            |             +---> VL53L0X GND
                |     |    |            |
                v     v    v            v
          Servo KIRMIZI   Servo KAHVERENGI/SİYAH
          (V+)            (GND)

  ESP32 GPIO18 --[220-470 ohm, ops.]--> Servo sinyal (SARI/TURUNCU)
  ESP32 USB <---- PC   (USB 5V yalnız ESP32'yi besler, servoya GİTMEZ)


B) ALGILAMA ZİNCİRİ (ADS1115 fark girişi A0 - A1)

  ESP32 3V3 --[22 ohm]--o  üst uç (+x)
                        |
                        |  Ni80 tel 28 GA, 500 mm  (~6,74 ohm)
                        |
                        o  alt uç (-x) ------+------> ADS1115 A1
                        |                    |
                     [22 ohm]                |
                        |                    |
                       GND                   |
                                             |
  İletken çubuk (algılama rayı) -------------+------> ADS1115 A0
       |                                     
    [100 kohm]      Bilye teli ve çubuğu köprüler: A0 = tel üzerindeki nokta
    (öneri: 1 Mohm, T7)
       |
      GND

  Beklenen DC (28 GA): tel üst ucu ~1,87 V, alt uç ~1,43 V, I ~65 mA,
  bilye ortada iken A0 ~1,65 V, A0-A1 ~ +0,22 V.
  Bilye yok: A0 = 0 V, A0-A1 = -1,43 V (negatife doyar, FAULT_NOBALL).
  (22 ohm x 65 mA = 1,43 V; tel düşümü ~0,44 V; zincir 22 + 6,74 + 22 = 50,7 ohm)


C) I2C VERİ YOLU

  ESP32 GPIO21 (SDA) ----+---- ADS1115 SDA ----+---- VL53L0X SDA
  ESP32 GPIO22 (SCL) ----+---- ADS1115 SCL ----+---- VL53L0X SCL
                         (çekme dirençleri: modüllerde varsa yeterli,
                          yoksa SDA ve SCL'den 3V3'e 4,7 kohm)

  ADS1115 ADDR --> GND   (adres 0x48)
  VL53L0X adres 0x29     (XSHUT yok, 4 pin)
  Her modülün VDD-GND arası ve ESP32 3V3-GND arası: 100 nF seramik
  (parts.md §2.6). İsteğe bağlı: A0-GND arası 100 nF sinyal filtresi.
```

## 4. Renk kodu önerisi (öneri, kaynakta yok)

| Hat | Renk |
|---|---|
| +5 V (yalnız servo gücü) | Kırmızı (kalın) |
| 3V3 | Turuncu |
| GND (hepsi) | Siyah |
| Servo sinyal | Beyaz (servonun kendi kablosunda sarı ya da turuncu olabilir) |
| I2C SDA | Mavi |
| I2C SCL | Sarı |
| Tel üst ucu | Gri |
| A1 (tel alt ucu) | Mor |
| A0 (algılama rayı) | Yeşil |
| (boş; XSHUT yok) | Pembe |

Servo konnektör sırası ve kablo renkleri (çoğu servoda kahverengi = GND, kırmızı = V+, turuncu/sarı = sinyal) genel bilgidir, doğrulanmadı, kumpas/multimetre ile kontrol et: konnektörü servoya takmadan önce multimetreyle ya da ürün üzerindeki etiketle teyit et. Ters takmak servoyu yakabilir.

## 5. Kablo kesitleri (öneri, kaynakta yok; genel mühendislik pratiği)

| Hat | Kesit | Uzunluk | Neden |
|---|---|---|---|
| Servo gücü (adaptör - kondansatör - servo, V+ ve GND) | 0,5-0,75 mm² (AWG 20-18), silikon izoleli | Olabildiğince kısa (≤ 30 cm) | Kalkış akımı ~2,5 A (parts.md §4.3). Örnek: 0,75 mm², gidiş-dönüş 1 m bakır (≈ 0,0175 Ω·mm²/m genel değer): ≈ 0,023 Ω, 2,5 A'de ≈ 58 mV düşüm. 0,14 mm² ile ≈ 0,125 Ω, 2,5 A'de ≈ 0,31 V düşüm (bağlantı dirençleri hariç): servo geriliminin çökmesi ve ESP32 reseti riski |
| Servo sinyal | 0,14 mm² | Kısa | Parts.md §4.2: sinyal kablosu kısa |
| Tel/algılama (A0, A1, tel uçları) | 0,14-0,25 mm² (AWG 26-24), esnek çok telli | Menteşeyi geçen kısım esnek | 65 mA taşır, ince yeter. A0 ve A1 bükülü çift |
| I2C SDA/SCL | 0,14 mm² | Mümkün olduğunca kısa | Kiriş ucundaki ToF için menteşeyi geçen yol ~ 0,3-0,5 m olabilir. 400 kHz'te hata görürsen 100 kHz'e in (doğrulanmadı, kumpas/multimetre ile kontrol et) |
| 3V3 / GND (mantık) | 0,14-0,25 mm² | | Küçük akım |

- Dupont/jumper kablo (yaklaşık 0,1-0,2 mm²) **servo gücünü taşımasın**. Pin başına akım sınırı ve temas direnci yetersizdir (doğrulanmadı, kumpas/multimetre ile kontrol et). Servo gücü lehimli ya da klemensli kalın kabloyla gider.
- Servonun kendi üç telli kablosu ince olabilir. Kesitini kontrol et. Gerekirse servo konnektörüne taktığın ara kabloyla kalın hatta geç (§7).

## 6. Yönlendirme ve menteşede bükülme payı

1. **Servo tarafı ve algılama tarafı ayrı demetlerde olsun.** Servo kabloları (kalın, akım darbeli) ile A0/A1 (küçük sinyal) yan yana uzun paralel gitmesin. Kesişmek zorundaysa 90° kes.
2. **Menteşeyi geçen demet:** kirişe bağlı üç algılama teli (tel üst ucu, A1, A0) ve ToF'un dört teli (VIN, GND, SDA, SCL) esnek tek demetle geçer. Kablolar kiriş ucuna statik bağlıdır; kiriş eğilince takip etmez. Kiriş ±3,4° eğilince `uc_blok_tof` ile 1-14 mm³ temas oluşur (K08/K10/K16/K18), pratikte önemsiz (Solid bulgusu §5). Kiriş ±10° döner (tasarim-ozeti §3), uçta 43,4 mm hareket eder. (Servo ±30° ile ±10° kiriş açısına yalnız r_b = 86 deliğinde ulaşılır: θ(±30°) = +9,85° / -10,15°; r_b = 250'de yalnız ±3,4°. Kaynak: `mechanical/out/ks_tablosu.md`.)
3. **Eksen boyunca yönlendir:** demeti menteşe eksenine (y yönü) olabildiğince paralel ve eksene yakın geçir. Böylece kablo bükülmez, yalnızca ±10° burulur, yorulma çok azalır. Eksene dik geçmek zorundaysa kabloya yumuşak bir yay/halka payı bırak (≥ 30 mm yarıçaplı kıvrım, öneri, kaynakta yok) ve kıvrımı keskin köşeye sokma.
4. **Gerilim alma (strain relief):** demet her iki uçta da sabitlenir (kablo bağı, basılı kelepçe). Lehim ya da klemens noktasına hiç çekme gelmesin.
5. **Kablo kirişi itmesin ya da çekmesin:** servo kolunu ve biyeli çıkar, kiriş serbestken demetin kirişi yatay konumdan saptırıp saptırmadığına bak. Saptırıyorsa pay artır ya da demeti yeniden yönlendir (`mekanik-testler.md` T9 ile birlikte).
6. **Tel uçları:** tel üst ve alt ucu kirişin iki ucundan çıkar. Bu iki bağlantıyı da menteşe demetinden geçir, uçta gevşek kablo bırakma.
7. **ESP32 ve breadboard** taban üstünde servo tarafında ayrı plakada durur (tasarim-ozeti §3). Servo kablosu kısa ve kalın, tel/ADC kabloları menteşe yakınında esnek demet.
8. Kablo, tavan tünelinin ya da kiriş hareketinin içine girmesin. Tavan tüneli tel/çubuk bağlantılarına ulaşmak için çıkarılabilir olmalı (tasarim-ozeti §3).

### 6.1 Kablo yolları (CAD, 2026-11-23)

Kaynak: `docs/mekanik/kablolama.md` (A0 sonrası değerler). Koordinatlar: x menteşe ekseni (x = 0), taban üstü z = 0. Yukarıdaki 1-8 maddeler ilk tasarım notudur; kirişe bağlı teller artık klipslerle kirişe tutturulur.

- **Kirişe bağlı 8 tel** (ToF 4 + tel/çubuk 4): kirişin -y yüzündeki klipslerle tutturulur. Kablo kirişle birlikte hareket eder, yere yalnız iniş yayında iner.
- **Klips a** (`h_kiris_kablo_klipsi_a`, 5 adet = 4 + 1 yedek): u = -180, -70, +70, +180. M3 etek vidası (mevcut etek vidası +3 mm, 4 adet), delik w = 12, halka iç Ø9,0.
- **Klips b** (`h_kiris_kablo_klipsi_b`, 3 adet = 2 + 1): u = ±260, delik w = 34. Uç bloğu yan yüzündeki Ø2,6 x 6 kılavuza M3 x 8 kendinden kılavuzlu vida (2 adet).
- **Kablo dikmesi** (`h_kablo_dikme`, taban sabit): kolon x -22..-8, y -43..-29, z 3..64. Düşey kanal ekseni (x -15, y -33,7), iç Ø9,4, z 6..62. Taban plakasında 2 x Ø4,4 (x -30 ve -5, y -36), 4x14 ahşap vidası.
- **Ön oluk** (taban üstü, servo/XH hattı): kanal a (`h_kablo_kanali_a`, x -56..48, kapaklı) ve kanal b (`h_kablo_kanali_b`, x 67..158,6), y -67,5..-52,7, iç 10 x 8. Kulaklar Ø4,4, 4x14 ahşap vidası. Kayar kapak `h_kablo_kanali_kapak` 104 x 11,6 x 1,6. Kanal b'nin G3 deliğinden taban altına iner.
- **Gromet ve MDF delikleri** (taban 18 mm MDF, delme yerelde):

| Delik | Konum (x; y) | MDF deliği | Gromet |
|---|---|---|---|
| G1 | (-55; -40) | Ø12 | `h_kablo_gromet` (tüp Ø11,6 / Ø9,0, boy 18, flanş Ø16) |
| G2a | (90; -2) | Ø12 | `h_kablo_gromet` |
| G3 | (85; -60,1) | Ø8 | yok (kovansız) |
| G2b | (108; -2) | Ø8 | yok (kovansız) |

- **Tutucular** (`h_kablo_tutucu`, 5 adet, iç Ø9, plaka 31 x 14, 2 x Ø4,4, 3x10 ahşap vidası): USB (10,5; 56) 1; alt yol U1 (37,8; -15,7) ve (68,7; -7,6) 2; U2 (96,5; -31,1) 1; yedek 1. Eski üç üst tutucu hattı (x = -40, `kablo_tutucu` x3) kalktı.
- **Taban ayakları** (`h_taban_ayagi`, 4 adet, 40 x 28 x 20): konumlar (±315, ±50). Taban 20 mm kalkar. Ayak altına keçe yapıştırılır (yerel, ölçülecek).
- **İniş yayları ve klips hareketi:** -x grubu R 48, +x grubu R 78. r_b = 86'da (±10,15°) klips u = ±70 ucu ±12,3 mm oynar; etkin eğrilik 30 mm üstünde (kontrol eşiği). Klips tek vidaya bağlı: kabul 0,5 N yanal yükte dönmemeli, dönerse 12 x 20 çift taraflı bant.
- **Ölçülecek:** Ø12 matkap ucu (yerelde yoksa), etek M3 vidası boyu, kablo çapı (`KABLO_D_INCE`; tasarım Ø1,6 en kötü durumla yapıldı), kondansatörün servo gövdesindeki montaj yeri.

## 7. Lehim noktaları ve klemens alternatifi

Havya var (parts.md §7). Kalıcı bağlantılar lehimlenir; test aşamasında breadboard kullanılabilir ama menteşeyi geçen ve servo gücünü taşıyan bağlantılar breadboardda **kalmaz**.

| Nokta | Önerilen yöntem | Alternatif |
|---|---|---|
| Tel (Ni80) uçları | **Mekanik sıkıştırma:** vida + pul arasında ya da vidalı klemenste, bakır kabloya sararak. Tasarım zaten uçlarda vida/pul sıkıştırması öngörür (parts.md §2.5). Ni80 normal lehimi zor tutar, akı gerekebilir (doğrulanmadı, kumpas/multimetre ile kontrol et) | Lehim denemesi: önce telin ucunu bakır tele sar, sonra akıyla lehimle. Soğuk lehim ihtimaline karşı multimetreyle süreklilik ve direnç ölç |
| Servo ara kablosu | Servo konnektörüne takılan **erkek 3'lü başlığa** kalın kabloları lehimle: V+ ve GND için 0,5-0,75 mm², sinyal için ince tel. Servonun kendi konnektörünü kesme | Vidalı klemens + kısa dişi-dişi jumper (yalnız sinyal için) |
| Kondansatör | Servo V+ ve GND hattının servo ucundaki lehim noktasına paralel lehimle | Vidalı klemensin iki vidasına paralel |
| Adaptör çıkışı | Çıkış bağlantı tipi (jak, klemens, kablo) sayfada belirtilmemiş (parts.md §6, madde 11). Çıkış ucunu kesip vidalı klemense ya da jak soketine bağla. Kutbu multimetreyle belirle | |
| ADS1115, VL53L0X pin başlıkları | Modül başlıksız gelirse başlığı lehimle (doğrulanmadı, kumpas/multimetre ile kontrol et) | |
| 22 Ω, 100 kΩ, 100 nF | Küçük bir delikli plaket ya da vidalı klemens üzerine lehimle. Breadboard yalnızca ilk test içindir | |
| Tüm lehim noktaları | Boru makaron (isteğe bağlı) ile yalıt (parts.md §2.8) | |

Her lehim ya da klemens sonrası **süreklilik testi** yap ve bitişik noktalar arasında kısa devre olmadığını doğrula (özellikle 3V3-GND, 5V-GND, çubuk-tel).

## 8. Güç açma sırası

Açma:

1. PC'ye USB ile ESP32'yi tak. Firmware açılır, servo 0° konumunda komut alır (`IDLE`). (Task 13 firmware'i henüz yoksa servo tester ya da minimal PWM taslağı kullan, doğrulanmadı, kumpas/multimetre ile kontrol et.)
2. Sonra 12 V adaptörü prize tak (XH-M401 buck üzerinden servo ve kondansatör devrede).
3. PC uygulamasını bağla.

Kapama (ters sıra):

1. PC'den `STOP` yolla (kiriş yataya gelir, `IDLE`).
2. Adaptörü prizden çek.
3. USB'yi çek.

Servo gücü ESP32 mantığından önce gelirse sinyal kararsızken servo sıçrayabilir (doğrulanmadı, kumpas/multimetre ile kontrol et), bu yüzden mantık önce açılır.

## 9. İlk güç testi (adım adım)

Bu adımlar **servo takılı değilken** yapılır. Servo ancak adım 10'da bağlanır. Her adımın kabul ölçütünü sağlamadan ilerleme. Eşikler: ±%5 kaynak toleransı için öneri, kaynakta yok; etiketsiz değerler §1-3'ten hesaplanmıştır.

**Hazırlık:** USB, adaptör ve servo çıkarılmış. Multimetre, gözlük, ince uçlu problar.

1. **Görsel kontrol.** Kablolar renk koduna uyuyor mu, kondansatör kutbu doğru mu, lehim köprüsü var mı, çubuk ile tel birbirine ya da metale değiyor mu.
2. **Süreklilik (güç kapalı).** 5 V hattı ile GND arası ve 3V3 ile GND arası kısa devre olmamalı (bip yok). Kondansatör yüklenirken ilk anda kısa bip normaldir, direnç yükselerek sonsuza gitmeli.
3. **Algılama zinciri direnci (ESP32 ve ADS1115 bağlanmadan).** 22 Ω + tel + 22 Ω uçtan uca: beklenen ≈ **50,7 Ω** (22 + 6,74 + 22; 28 GA, R-M11). Kabul: 47-55 Ω (tel ±%15 ve 22 Ω dirençler ±%5 için hesap, öneri). Ayrıca tek tek: 22 Ω dirençler, tel (≈ 6,74 Ω; 5,7-7,8 Ω, ayrıntı `mekanik-testler.md` T6), 100 kΩ (ya da 1 MΩ). Algılama rayı ile tel arasında bilye yokken kısa devre olmamalı (açık devre).
4. **12 V adaptör ve XH-M401 tek başına** (servo, ESP32, hiçbir yük bağlı değil). Adaptör çıkışı beklenen **12 V** (kabul 11,4-12,6 V, öneri); XH-M401 çıkışı beklenen **5 V** (kabul 4,75-5,25 V, öneri). Kutbu (+/-) multimetreyle doğrula ve kablolara yaz. 5 V değilse **servoyu bağlama**.
5. **Kondansatörlü servo hattı (servo hâlâ yok).** XH-M401 5 V çıkışını servo ara kablosunun başlığına getir. Başlıkta V+ ve GND arasında 5 V ölç. Kondansatörün ısınmadığını, şişmediğini kontrol et. Sinyal pini 5 V'a değmesin.
6. **ESP32 tek başına, USB'den.** Aygıt Yöneticisi'nde COM portu görünmeli (§10). 3V3 pininde gerilim ölç: kabul 3,2-3,4 V (öneri). Görünmüyorsa kabloyu ve sürücüyü sınıfla (§10).
7. **Ortak toprak.** Adaptör GND ile ESP32 GND arasında multimetreyle süreklilik: bip olmalı.
8. **ADS1115 ve VL53L0X bağla (güç kapalıyken), sonra USB ile aç.**
   - I2C taraması: **0x48** (ADS1115) ve **0x29** (VL53L0X) görünmeli. Taramayı Task 13 öncesi basit bir I2C tarama taslağıyla yap (taslak bu belgenin kapsamı dışındadır, doğrulanmadı, kumpas/multimetre ile kontrol et).
   - Birini görmüyorsan: ADDR ve besleme, SDA/SCL yer değiştirmiş mi, çekme dirençleri (§10).
9. **Algılama zinciri DC ölçümü (ESP32 3V3 bağlı).** Tel üst ucu ≈ **1,87 V**, alt uç ≈ **1,43 V** (hepsi toprağa göre, hesap; akım ≈ 65 mA). Kabul ±%15 (öneri). Bilyeyi rayın ortasına koy: çubuk gerilimi ≈ 1,65 V, A0-A1 ≈ +0,22 V. Bilyeyi kaldır: çubuk ≈ 0 V. ADS1115 okuması (fark A0-A1): bilye varken **pozitif**, yokken **negatife doymuş** (≈ -32768; protokolde +32768 ofsetiyle ≈ 0, R17).
10. **Servoyu bağla (kol takılı değil, mil serbest).** Servo konnektör yönünü iki kez kontrol et. USB'yi açık tut, adaptörü tak. Gözlem: servo titremesin, ses kesintisiz olmasın. Aynı anda XH-M401 çıkışını yük altında ölç: kabul ≥ 4,8 V (parts.md §2.2'de tork 4,8 V için verilmiştir). ESP32 resetlenmemeli (telemetride `t_ms` azalmamalı, protocol.md).
11. **Servoyu hareket ettir ve ısınmayı izle.** Servoyu ±10° `ANG` komutlarıyla oynat (Task 13 firmware'i hazır olduktan sonra; öncesinde servo test cihazı ya da minimal PWM taslağı, doğrulanmadı, kumpas/multimetre ile kontrol et). 1 dk sonra servo gövdesi ve kondansatör sıcak olmamalı. `mekanik-testler.md` T15 ayrıntıyı verir.
12. **Servo kolunu yatay takma.** Servo 0°'de iken (`STOP` ya da firmware yoksa servo tester orta nokta) kolu +x yönüne yatay takacak şekilde yerleştir (tasarim-ozeti §3). Biyel bağlamadan önce kolu elle hareket ettirip kablo gerilimi ve çarpma olmadığını doğrula.

Bütün adımlar geçince `mekanik-testler.md` sonundaki "Task 13 için mekanik hazır" listesindeki T1-T9 testlerine geç.

## 10. Bilinen tuzaklar

1. **Ortak toprak yok ya da zayıf.** Adaptör GND, ESP32 GND ve ADS1115 GND birleşik olmak zorundadır (parts.md §2.6, kural 2). Yoksa servo kontrolsüz titrer ya da hiç hareket etmez, ADS1115 okuması gezinir. Toprağı kalın kabloyla tek noktada (yıldız) birleştir.
2. **Veri hattı olmayan USB kablosu.** Yalnız şarj eden kabloyla COM portu hiç çıkmaz (parts.md §2.1). Kart ışığı yanıyor ama Aygıt Yöneticisi'nde "Bağlantı Noktaları (COM ve LPT)" altında bir şey yoksa kabloyu değiştir.
3. **CP2102 sürücüsü.** Silicon Labs "CP210x USB to UART VCP" sürücüsü gerekir. Windows 11 çoğu zaman kendisi kurar, kurmazsa Silicon Labs sitesinden indir (parts.md §2.1, indirme sayfaları okunmadı). Port görünüp seri veri akmıyorsa baud (230400) ve port numarasını kontrol et.
4. **I2C çekme dirençleri.** SDA ve SCL'nin 3V3'e çekme direnci olmalı (parts.md §3.3, 4,7 kΩ gerekirse). Modüllerde bu dirençler üzerinde olabilir. İki modül paralel bağlanınca dirençler paralele girip toplam direnci düşürür. Kontrol: güç kapalıyken SDA ile 3V3 arasındaki direnci ölç. Çok düşükse (≈ 1-2 kΩ altı) modüllerden birinin dirençlerini kaldır. Hiç yoksa 4,7 kΩ ekle. Dahili çekme dirençleri 400 kHz için zayıftır (doğrulanmadı, kumpas/multimetre ile kontrol et). Modüllerin çekme dirençleri **3V3'e** bağlı olmalı, 5 V'a değil.
5. **Modülleri 5 V'tan besleme.** ESP32 GPIO'ları 3,3 V seviyelidir. VL53L0X ve ADS1115 3V3'ten beslenir (VL53L0X için parts.md §2.9: 2,8-3,3 V).
6. **Servo gücünü ESP32 5 V'undan ya da jumper kablodan almak.** Kalkış akımında ESP32 resetlenir (parts.md §4.3).
7. **ESP32 breadboarda sığmaz.** Kart 53 mm genişliğinde, yan delik kalmayabilir. Jumper'ı kart başlığına tak (parts.md §4.6).
8. **Strapping pinleri** (GPIO0, 2, 5, 12, 15): servo sinyalini bunlara bağlama (§2).
9. **Çubuk-tel kısa devresi.** Raylar ve metal parçalar birbirine ve metal taşıyıcıya yalıtılmalı (parts.md §2.5). Kirişte metal vida varsa teli/çubuğu değmemeli.
10. **Yanlış tel (29 GA ≈ 8,5 Ω ya da daha dirençli)** tel düşümünü ≈ 0,53 V'a çıkarır ve ADS1115 ±0,512 V tam ölçeğini aşar. 28 GA seçildi (≈ 0,44 V) ve PGA ±1,024 V kullanılır (R-M11, `mekanik-testler.md` T6).
11. **Kondansatör ters bağlanırsa** patlayabilir. Şeritli bacak GND'ye.
12. **Servo konnektörü ters takmak** servoyu yakar (§4).

## 11. Bu belgedeki etiketli maddelerin özeti

**doğrulanmadı, kumpas/multimetre ile kontrol et:**
- GPIO21/22'nin kartta ESP32 varsayılan I2C pinleri olduğu ve yazı etiketleri.
- GPIO18/13'ün strapping/JTAG/ADC2 durumları, GPIO12 davranışı (ESP32 genel bilgisi).
- VL53L0X modülünün regülatör/seviye çevirici durumu ve pin sırası (4 pinli, XSHUT yok).
- Servo konnektör sırası ve kablo renkleri (kahverengi, kırmızı, turuncu/sarı).
- Servonun kendi kablo kesiti, Dupont pin akım sınırı.
- Ni80'in lehim tutmaması, ADS1115/VL53L0X başlıklarının lehimsiz gelmesi.
- Modüllerdeki çekme dirençleri, ESP32 dahili çekme direncinin yetersizliği, 100 kHz'e inme.
- Açılışta servo sıçraması, GPIO18'in açılışta davranışı.
- I2C tarama taslağı ve servo test cihazı/PWM taslağı.

**öneri, kaynakta yok:**
- Renk kodu, kablo kesitleri ve uzunluk sınırları, menteşe kıvrım yarıçapı ≥ 30 mm.
- Güç açma/kapama sırası.
- Kabul eşikleri: adaptör 4,75-5,25 V, 3V3 3,2-3,4 V, zincir 47-55 Ω, DC düğüm gerilimleri ±%15, yük altında ≥ 4,8 V.
- Kondansatör ≤ 10 cm, 10 kΩ sinyal çekme direnci.
