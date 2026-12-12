# Ball and Beam: Parça Listesi (BOM) Araştırması

**Araştırma tarihi: 2026-11-22.** Tüm fiyatlar KDV dahil TL'dir ve yalnızca o tarihte gerçekten açıp okuduğum ürün sayfalarından alınmıştır. Fiyat ve stok her an değişebilir; sipariş vermeden önce sayfayı yeniden aç. Arama motoru özetlerinde görünen fiyatlar eski çıktığı için (örnek: Robotistan MG996R özette 167,98 TL, sayfada 238,62 TL) BOM'a **girmedi**. Okuyamadığım veya doğrulayamadığım her şey "doğrulanamadı" ve "tahmin" etiketiyle ayrıca verilmiştir.

## 1. Özet ve ÖNERİLEN BOM

Öneri: ESP32 (Type-C, CP2102) + MG996R servo + ADS1115 harici ADC + 28 GA (0,32 mm) Ni80 (nikrom) direnç teli + 3 mm iletken çubuk + 15 mm krom çelik bilye (3 adet). Servo için ayrı 5 V / 5 A priz adaptörü. Elektronik kalemlerin çoğu tek mağazadan (direnc.net) alınabiliyor.

| # | Parça | Adet | Seçilen ürün | Birim (TL) | Toplam (TL) | Kaynak | Stok / kargo notu |
|---|---|---|---|---|---|---|---|
| 1 | ESP32 geliştirme kartı | 1 | ESP32 38-Pin Expansion Board (DevKitC-32, WROOM-32, **CP2102, Type-C**) | 247,20 | 247,20 | https://www.motorobit.com/esp32-38-pin-expansion-board | Stok sayfada görünmedi. Kart ölçüsü 78x53 mm yazıyor, breadboard'a takınca yan delik kalmayabilir (jumper'ı kart başlığından bağla). |
| 2 | Servo | 1 | MG996 Metal Servo Motor (180°, metal dişli) | 228,66 | 228,66 | https://www.direnc.net/mg996-metal-servo-motor | Stok adedi sayfada yok. Robiz'de aynı model "Stok Var", 306,00 TL (https://robiz.net/mg996r). |
| 3 | ADC | 1 | ADS1115 16 Bit I2C 4 Kanal Modül (Simple Robot) | 145,18 | 145,18 | https://www.direnc.net/ads1115-16-bit-i2c-4-kanal-modul | "Sepete Ekle" aktif, stok adedi yok. |
| 4 | Direnç teli (Ni80, 0,3 mm, 2 m) | 1 | Ni80 / nikrom tel | doğrulanamadı | doğrulanamadı | Türkiye'de sayfa bulunamadı (bölüm 2.3) | **Tahmin: 40-120 TL.** |
| 5 | Bilye, 15 mm çelik, tekli | 5 (ihtiyaç 3: 1 kullanım + çap eşleştirme/yedek) | Rulmanal "15 mm Tane Misket Bilya" (TM 15 MM) | 8,58 | 42,90 | https://www.rulmanal.com.tr/urun/tane-misket-33 | "8974 STOKTA"; malzeme sınıfı sayfada yok (KISMEN), bkz. `docs/mekanik/tedarik.md` kalem 2. (Eski, geçersiz: 10'lu paket ve 50-100 TL tahmini.) |
| 6 | Breadboard 830 nokta | 1 | Tekli Breadboard 830 Nokta | 59,28 | 59,28 | https://www.direnc.net/tekli-breadboard | Liste sayfasından okundu. |
| 7 | Jumper kablo | 1 | 140 Parça Jumper Kablo Seti | 87,71 | 87,71 | https://www.direnc.net/140-parca-jumper-set | Liste sayfasından okundu. |
| 8 | Kondansatör 1000 µF 16 V | 2 | 1000uF 16V Kondansatör 10x13mm | 4,02 | 8,04 | https://www.direnc.net/1000uf-16v-kondansator-10x13mm | Biri servo beslemesine, biri yedek (1 kullanım + 1 yedek). Model kondansatörü servo yanında, servo konnektörüne ≤ 10 cm (`kablolama.md` §1.3 ile uyumlu). |
| 9 | Servo güç kaynağı | 1 | Priz Tipi 5V 5A 25W Adaptör, MRW-2505 | 387,15 | 387,15 | https://www.direnc.net/priz-tipi-5v-5a-25w-adaptor-mrw-2505 | Çıkış bağlantısı (jak mı, klemens mi, kablo mu) sayfada belirtilmemiş. Çıkış ucunu kesip vidalı klemense veya jak soketine bağlaman gerekebilir. |
| 10 | Dirençler (22 Ω 0,5 W x2-4, 100 kΩ, 10 kΩ, 4,7 kΩ I2C pull-up gerekirse), 100 nF seramik | set | Karışık | tahmin | tahmin | direnc.net | **Tahmin: 20-40 TL.** |
| 11 | Ray çubuğu (3 mm iletken çubuk, modelde 1 x 500 mm) | 1 (1 m alınıp ikiye kesilir: 1 kullanılır + 1 yedek) | Pirinç dolu çubuk (paslanmaz bulunamadı) | 232,80 (KISMEN: hangi uzunluk için olduğu belirsiz) | 232,80 | sanayideposu.com, bkz. `docs/mekanik/tedarik.md` kalem 3 | (Eski, geçersiz: 2 x 500 mm ve 60-150 TL tahmini.) |
| 12 | M3 rotil (ball link) x2 + M3 cıvata (biyel gövdesi) | 2 rotil + 1 cıvata + 2 kontra somun | Robiz "Metal M3 Bağlantı Parçası" (rotil); biyel gövdesi tam dişli M3 cıvata (karar 2026-11-22, boy `tedarik.md` §2.9) | 60,00 (rotil) | 120,00 (rotil x2; cıvata fiyatı doğrulanamadı) | https://robiz.net/metalm3rod | (Eski, geçersiz: M3 itme çubuğu seti ve 80-200 TL tahmini; itme çubuğu rotile takılmaz.) |
| 13 | M3/M4 cıvata, ahşap vidası, somun, pul, ara bilezik x2, geçme pimi x2 | boy ve adet: `tedarik.md` §2.9 | Hırdavatçı | doğrulanamadı | doğrulanamadı | Hırdavatçı | Fiyat doğrulanamadı (hırdavatçıda sorulur). (Eski 50-100 TL tahmini kaldırıldı.) |
| 14 | Menteşe (2 x 623ZZ rulman + M3 cıvata) veya burç | 1 | 623ZZ (3x10x4 mm) | doğrulanamadı | doğrulanamadı | Rulman bayisi | **Tahmin: 30-80 TL.** |
| 15 | Kiriş taşıyıcı (ahşap çıta, akrilik veya 3D baskı) + uç durdurucular | 1 | Bkz. bölüm 2.5 | doğrulanamadı | doğrulanamadı | Yerel | **Tahmin: 30-70 TL.** |
| 16 | USB veri kablosu (Type-C, veri destekli) | 1 | Elinde varsa yeni alma | doğrulanamadı | doğrulanamadı | direnc.net'te uygun Type-C kablo bulamadım | **Tahmin: 0-100 TL.** |

**Toplamlar**

| Kalem | Tutar |
|---|---|
| Doğrulanmış kalemler (1, 2, 3, 6, 7, 8, 9) | **1.163,22 TL** |
| Tahmin kalemleri (4, 5, 10-16) | 360-960 TL (tahmin) |
| **Tahmini genel toplam** | **yaklaşık 1.520-2.120 TL** |
| Opsiyonel: MG996R yerine DS3218MG (Motorobit, 1.328,70 TL) | +1.100,04 TL, toplam yaklaşık 2.620-3.220 TL |

Okuduğum ama **seçmediğim** sayfalar: Robotistan ESP32 30 pin (429,89 TL, tükendi), Robotistan ADS1115 (152,52 TL, tükendi), Robotistan MG996R (238,62 TL, tükendi), Robotistan "MG90S 360°" (sürekli dönüşlü, konum kontrolü yok, tükendi, bu proje için uygun değil).

## 2. Kategori kategori karşılaştırma ve gerekçe

### 2.1 ESP32 kartı

| Seçenek | USB çipi | Fiyat | Not |
|---|---|---|---|
| **Motorobit ESP32 38-Pin Expansion Board** (okundu 2026-11-22) | CP2102, Type-C | 247,20 TL | Çip sayfada yazıyor. Stok görünmedi. |
| direnc.net ESP32-WROOM-32D Wifi Bluetooth Geliştirme Board | **Sayfada yazmıyor** | 393,20 TL | Aynı mağazadan alınabilir ama çip bilinmiyor. |
| Robotistan ESP32 30 pin (CP2102, Micro USB) | CP2102 | 429,89 TL | Tükendi. |

**Öneri: Motorobit 38 pin, CP2102, Type-C.** Hem en ucuz hem çip türü doğrulanmış tek seçenek. Dezavantajı ayrı bir mağazadan gelmesi (kargo birleşmez).

**Windows sürücü notu:** CP2102 için Silicon Labs "CP210x USB to UART VCP" sürücüsü gerekir. Windows 11 çoğu zaman Windows Update ile kendisi kurar, kurmazsa Silicon Labs sitesinden indir. CH340 olsaydı WCH "CH341SER" sürücüsü gerekirdi. Bu sürücü bilgileri genel bilgidir, bu araştırmada indirme sayfaları açılmadı. Kartı takınca Aygıt Yöneticisi'nde "Bağlantı Noktaları (COM ve LPT)" altında bir COM portu görünmüyorsa sürücü eksiktir. Kabloda yalnızca şarj olan (veri hattı olmayan) kabloyla COM portu hiç çıkmaz, bu sık yapılan bir hatadır.

### 2.2 Servo

| Özellik | MG90S | MG996R | DS3218MG (dijital) |
|---|---|---|---|
| Fiyat (okundu) | 120,98 TL (direnc.net, https://www.direnc.net/mg90s-servo-motor) | 228,66 TL (direnc.net) / 306,00 TL (Robiz) | 1.328,70 TL (Motorobit, https://www.motorobit.com/ds3218mg-20kg-waterproof-digital-servo-motor) |
| Stok | **Çelişki:** ürün sayfasında "Sepete Ekle" var, kategori listesinde "Tükendi" yazıyor. Doğrulanamadı. | direnc: belirtilmemiş, Robiz: var | Belirtilmemiş |
| Tork | 2 kgf·cm (4,8 V, direnc sayfası) | 9,4 kgf·cm (4,8 V), 11 kgf·cm (6 V) | 19 kgf·cm (5 V), 21,5 kgf·cm (6,8 V) |
| Hız | 0,11 s/60° (4,8 V) | 0,17 s/60° (4,8 V), 0,14 s/60° (6 V) | 0,16 s/60° (5 V), 0,14 s/60° (6,8 V) |
| Ölü bant | Sayfada yok (doğrulanamadı) | 5 µs (direnc ve Robotistan sayfaları); Robiz sayfası 1 µs diyor, **çelişki** | 3 µs (satıcı listelerinde; bir kaynakta 5 µs; resmî veri sayfası bulunamadı) |
| Kontrol sinyali | 50 Hz | 50 Hz (analog) | 333 Hz'e kadar (dijital, "1520 µs / 333 Hz") |
| Çözünürlük | Yaklaşık 1 µs adım (≈0,09°), ölü bant çözünürlükten kaba | Aynı | Aynı, ölü bant daha dar |
| Yük altında | Hafif plastik kasa, tork sınırlı | Metal dişli, boşluk (backlash) ve titreme sık şikayet | Tam metal dişli, dijital kontrol, daha az titreme beklenir (tahmin) |

**Gerekçe:** Tork bu projede belirleyici değil (bölüm 3.1), belirleyici olan ölü bant, dişli boşluğu ve titreme. DS3218MG teknik olarak en iyisi (dijital, dar ölü bant, 333 Hz komut yenileme ile 100 Hz kontrol döngüsüne uygun) ama öğrenci bütçesinde MG996R'den yaklaşık 5,8 kat pahalı. **Önerim: MG996R ile başla.** Titreme sorun çıkarırsa DS3218MG'ye geçmek için ikinci bir sipariş (kargo + bekleme) gerekir; 5 haftalık takvimde bu riski almak istemiyorsan ve bütçen yetiyorsa DS3218MG'yi ilk siparişe koy. MG90S yalnızca tork sınırında (bölüm 3.1) ve stok doğrulanamadığı için önerilmiyor.

Önemli not: Analog servoya 50 Hz'den hızlı sinyal göndermek genelde önerilmez (ısınma, titreme riski, genel bilgi, doğrulanmadı). MG996R ile 100 Hz kontrol döngüsünde komutu 50 Hz PWM'e yazarsın, yani servo komutu her 20 ms'de bir görür. Dijital servo (DS3218) bu kısıtı kaldırır.

### 2.3 Direnç teli

Malzeme karşılaştırması (özdirenç değerleri **genel mühendislik değerleridir**, Omega NI80 sayfası 403 verdiği için okunamadı, doğrulanamadı):

| Malzeme | Özdirenç (yaklaşık) | Yorum |
|---|---|---|
| Ni80 (nikrom 80/20) | 1,10 µΩ·m | Tercih. Oksit tabakası ince, sıcaklık katsayısı çok düşük, rezistans/köpük kesme/vape teli olarak yaygın. |
| Konstantan (CuNi44) | 0,49 µΩ·m | Alternatif. Aynı çapta direnci Ni80'in yarısından az, sinyal için daha fazla seri direnç gerekir. |
| Kanthal A1 (FeCrAl) | yaklaşık 1,45 µΩ·m | **Kaçın.** Isıtınca/zamanla yüzeyde yalıtkan alümina oksit oluşur, temas bozulur. Cimri'de Kanthal çıktı ama bu proje için uygun değil. |

**Türkiye'de nereden:** Direnc.net, Robotistan ve Motorobit'te "nikrom/nichrome/direnç teli" araması **sonuç vermedi** (direnc.net'te iki arama "ürün bulunamadı" döndü). Trendyol, Hepsiburada, Çiçeksepeti sayfalarına erişemedim (403). Önerilen arama terimleri (doğrulanmadı): "Ni80 tel", "nikrom tel 0,3 mm", "köpük kesme teli", "rezistans teli", "vape Ni80 tel 0,3 mm". Vape (elektronik sigara) tezgâhlarında ve Perşembe Pazarı/Karaköy elektronik dükkânlarında 0,2-0,5 mm Ni80 makarası bulunması muhtemeldir ama bunu doğrulayamadım. Ham ürün fiyatı **doğrulanamadı**.

**Alternatif: karbon iz / kayar potansiyometre / SoftPot.** Bu tasarım için uygun değil. Standart kayar potansiyometrede fırça yaylı metal kontaktır ve 100 mm gibi kısa kurs verir, bilye ile köprülenemez. Çıplak karbon iz bilyenin altında aşınır, temas direnci kΩ mertebesinde ve oynaktır. Membran tipi SoftPot (ör. Spectra Symbol) parmak basıncıyla çalışır, 14 g'lık bilyenin ağırlığı yalnızca yaklaşık 0,137 N (eşik değerini kontrol etmedim, tahmin: bu hafif yük için yetersiz) ve uzun modeller pahalı. Dolayısıyla ince metal direnç teli doğru yaklaşım.

### 2.4 ADC

| Seçenek | Fiyat | Not |
|---|---|---|
| **ADS1115 (direnc.net, Simple Robot)** | 145,18 TL (okundu) | Seçilen. 16 bit, 8-860 SPS, PGA ±0,256...±6,144 V, 2-5,5 V, 4 adres (0x48-0x4B). |
| ADS1115 (Motorobit) | 185,40 TL (okundu) | Sayfada "3300 SPS" yanlış yazılmış, güvenme. |
| ADS1115 (Robotistan) | 152,52 TL | Tükendi. |
| ESP32 dahili ADC | 0 TL | 12 bit nominal, ama Espressif belgesi "ADC gürültüye duyarlıdır, okumalarda büyük sapmalar olabilir" diyor ve referans geriliminin çipten çipe 1000-1200 mV arasında değiştiğini belirtiyor. |

**Gerekçe:** Telin üzerindeki gerilim düşümü küçük tutulacağı için (aşağıdaki hesap) ESP32'nin 12 bit ADC'si bu sinyali ancak kaba çözer. Dahili ADC yalnızca ADC1 pinlerinde (GPIO32-39) Wi-Fi ile çakışmaz, ADC2 Wi-Fi tarafından kullanılır (Espressif ADC belgesi). ADS1115 farksal ölçümle ortak mod gürültüyü azaltır ve PGA ile küçük sinyali büyütür. 145 TL'ye makul bir sigorta.

### 2.5 Mekanik (pratik, ucuz seçenekler; hiçbirinin fiyatı doğrulanmadı)

- **Raylar:** İki ray 8 mm aralıklı (merkezler ±4 mm). Bir ray: 3 mm iletken çubuk (paslanmaz/pirinç/çelik) iletken ray olur. Öteki ray: aynı yükseklikte yalıtkan bir 3 mm şerit (akrilik/3D baskı/ahşap) üzerine yerleştirilmiş Ni80 tel. Tel serbest açıklıkta gerilirse 14 g'lık bilye altında milimetrelerce sarkar (tel T gerginliğinde sarkma yaklaşık F·L/(4T), T=20 N için 0,86 mm, ve bu kirişe 20 N'luk basma yükü bindirir). **Pratik çözüm: teli rijit yalıtkan bir rayın üstüne kanal içine yerleştir**, 0,2-0,3 mm kadar çıkıntı yapsın, uçlarda vida/pul ile sıkıştır.
- **Alüminyum profil kullanırsan:** Her iki ray hem profilden hem birbirinden **yalıtılmalı** (plastik/akrilik ara parça). Metal taşıyıcı ile çıplak temas kısa devre yapar. Bu yüzden hafif ahşap çıta veya 3D baskı taşıyıcı daha basit ve hafiftir.
- **Menteşe:** Orta noktada M3 cıvata üzerinde iki 623ZZ rulman veya pirinç burç. Sürtünme düşük olsun, boşluk (oynama) kontrol sistemini bozar.
- **Biyel:** M3 rotil (ball link) x2 ve tam dişli M3 cıvata + 2 kontra somun (karar 2026-11-22; boy `tedarik.md` §2.9). (Eski: 2-2,5 mm itme çubuğu, rotile takılmadığı için değişti.) Servo kolundaki delikten M3 rotil.
- **Uç durdurucular:** Kiriş uçlarına yakın küçük kauçuk/yumuşak tampon ve servo kolunun mekanik sınırını geçmeyecek yazılım limiti (±30° servo).
- **Hepsi için İstanbul'da aynı gün seçenek:** Karaköy/Perşembe Pazarı hırdavat ve elektronik dükkânları (doğrulanmadı, genel bilgi).

### 2.6 Güç

| Seçenek | Fiyat | Not |
|---|---|---|
| **5V 5A priz adaptörü MRW-2505** | 387,15 TL (okundu) | Seçilen: tek parça, ayar gerektirmez, yanlış gerilim riski yok. 5 V'ta MG996R 9,4 kgf·cm verir, tork zaten fazla. |
| 12V 2A priz adaptörü (241,97 TL, https://www.direnc.net/12v-2a-adaptor-priz-tipi) + LM2596 ayarlanabilir modül (50,57 TL, https://www.direnc.net/lm2596-power-suplay-modul-1) | 292,54 TL | Daha ucuz ama modülün çıkışını 5-6 V'a **servo bağlamadan önce multimetreyle** ayarlaman gerekir, yanlış ayar servoyu yakar. LM2596 3 A sürekli, MG996R'nin kalkış/stall akımı ~2,5 A'e çıkabilir, sınırda. |

Kurulum kuralları: (1) Servo 5 V'ı ESP32'nin USB 5 V'ından **besleme**, ayrı kaynaktan al. (2) **Ortak toprak:** adaptör GND'si, ESP32 GND'si ve ADS1115 GND'si birleşik olmalı. (3) Servo besleme hattına 1000 µF 16 V kondansatör (servo konnektörüne mümkün olduğunca yakın) ekle, ESP32 3V3 ve ADS1115 yanına 100 nF. (4) Servo sinyal pinine ESP32'nin GPIO'sundan 220-470 Ω seri direnç eklenebilir (isteğe bağlı).

### 2.7 Bilye

15 mm krom çelik (52100/100Cr6 rulman çeliği, manyetik, iletken) bilye ihtiyacı 3 adet (1 kullanım + çap eşleştirme/yedek); satın alma: Rulmanal tekli, 5 adet (`tedarik.md` kalem 2). (Eski, geçersiz: "10'lu paket pratik".) Trendyol'da "15mm çelik bilya 10 adet" ve "50 adet" ilanları arama özetinde göründü ama sayfa 403 verdi, **doğrulanamadı**. Malzeme sınıfı ilanlarda genelde yazmıyor. İletkenlik için yeterli (çelik). Paslanmaz 304 bilye de iletken ama daha yumuşak, tel üstünde izi daha fazla. Bilye temiz ve yağsız olsun (yağ temas direncini artırır, izopropil alkolle sil). Kütle: Rulmanal koli ürününden 1500 adet = 20,83 kg, yani 13,9 g/adet, 14 g varsayımıyla uyumlu.

### 2.8 Diğer

Breadboard (830 nokta, 59,28 TL) ve 140 parça jumper (87,71 TL) kaleme dahil. Lehim: kalıcı bağlantı (özellikle tel uçları, servo konnektörü) için havya ve lehim yoksa, tel uçlarını vidalı klemens veya 3D baskı kelepçeyle bağlayabilirsin. Havya/lehim fiyatını araştırmadım. Kablo, boru makaron isteğe bağlı.

### 2.9 Yedek sensör

| | VL53L0X (ToF) | HC-SR04 (ultrasonik) |
|---|---|---|
| Fiyat | CJMCU-530: 126,43 TL; GY-VL53L0XV2: 340,27 TL (okundu) | 60,49 TL (okundu) |
| Menzil | Üretici 2 m'ye kadar, 1 mm çözünürlük; Pololu "pratik alt sınır yaklaşık 3 cm" | 2 cm - 4 m (direnc.net sayfası) |
| Doğruluk | Pololu: ±%3 (en iyi) ile ±%10 (kötü koşul) | Genelde ±3 mm nominal (doğrulanmadı) |
| Güncelleme hızı | Varsayılan zamanlama bütçesi yaklaşık 30 ms (~30 Hz), 20 ms'ye indirilebilir (doğrulanmadı, genel bilgi) | Önerilen ölçüm periyodu **60 ms'den büyük** (yaklaşık 16 Hz), datasheet'lerde |
| 15 mm metal bilye | Küçük ve parlak/yansıtıcı hedef, tutarsız okuma riski yüksek | 15° koni içinde 15 mm hedef zayıf eko verir, güvenilir değil |
| Besleme | 2,8-3,3 V (ESP32 ile uyumlu) | 5 V, ECHO çıkışı 5 V → ESP32'ye gerilim bölücü şart |

**Sonuç:** İkisi de 100 Hz'i yerel hızda **veremez**, ancak ~16-30 Hz ölçümle bir gözlemleyici (Kalman/Luenberger) kullanıp 100 Hz çıkış üretebilirsin. 15 mm bilyeyle güvenilmez, yedek sensörde bilyeyi büyük (ör. 40 mm pinpon topu, iletkenlik artık gerekmez) değiştirmek mantıklı.

## 3. Hesaplar

### 3.1 Geometri uyarısı ve tork

**Girdi geometrisi tutarsız.** Servo kolu 30 mm iken ±30° servo hareketi ucun yalnızca 30·sin30° = ±15 mm kaldırır. Biyel kirişin ucuna (orta noktadan 250 mm) bağlıysa kiriş açısı asin(15/250) ≈ **±3,4°** olur, ±10° istenen değil. ±10° için uçta 250·sin10° = 43,4 mm hareket gerekir; 30 mm kolla ±90° gerekir ki mümkün değil. İki çözüm:

- Biyeli orta noktadan **r_b ≈ 86 mm** bağla (86·sin10° = 14,9 mm ≈ 30·sin30° = 15 mm). Kiriş/servo açı oranı yaklaşık 0,33-0,35.
- Ya da servo kolunu uzat (yaklaşık 87 mm kol, biyel ucunda).

Aşağıdaki hesap **r_b = 86 mm** seçeneği için.

| Yük | Aktarım | Servo mili (kgf·cm) |
|---|---|---|
| Bilye en uçta (x=250 mm): 0,014·9,81·0,25 = 0,0343 N·m (0,35 kgf·cm) | 0,0343/0,086·0,03 | 0,12 |
| Kirişin kütle merkezi 10 mm kayık, 150 g: 0,15·9,81·0,01 = 0,0147 N·m | aynı oran | 0,05 |
| Dinamik: I = 0,15·0,5²/12 + 0,014·0,25² ≈ 0,0040 kg·m²; açısal ivme **50 rad/s²** (çok agresif, 10° ≈ 0,08 s) → 0,2 N·m (2,0 kgf·cm kirişte) | aynı oran | 0,71 |
| **Toplam (en kötü)** | | **≈ 0,9 kgf·cm** |

Gerçekçi bir kontrolde ivme 20 rad/s² civarı olur, toplam ≈ 0,5 kgf·cm. Güvenlik katsayısı 2 ile en kötü durumda ≥ 1,8 kgf·cm gerekir:

- **MG90S (2 kgf·cm):** Yalnızca sınırda yeterli, agresif harekette yetmeyebilir.
- **MG996R (9,4 kgf·cm @4,8 V):** Rahat yeterli.
- **DS3218MG (19 kgf·cm):** Gereğinden çok fazla.

Kiriş kütlesi 100-200 g aralığında bu sonuç değişmez. Sonuç: **tork karar belirleyici değil**, ölü bant ve dişli boşluğu belirleyici.

### 3.2 Ölü bant → kiriş açısı → bilye ivmesi

Standart servo 500-2500 µs ≈ 180° varsayımı (2000 µs/180° ≈ 11,1 µs/°; DS3218 listesi bu aralığı veriyor, MG996R için varsayım):

| Ölü bant | Servo açısı | Kiriş açısı (×0,35) |
|---|---|---|
| 5 µs (MG996R sayfaları) | 0,45° | 0,16° |
| 3 µs (DS3218 satıcı listeleri) | 0,27° | 0,095° |
| 1 µs (Robiz MG996R, çelişkili) | 0,09° | 0,03° |

Bilye ivmesi: İki ray arasında bilye (R=7,5 mm) iki rayda (yarı aralık d=4 mm) oturur, etkin yuvarlanma yarıçapı r = √(R²−d²) = 6,34 mm. Eylemsizlik faktörü 1 + 0,4·R²/r² = 1,56, yani a ≈ g·sinθ/1,56 ≈ **0,11 m/s² her derece kiriş eğimi için**. 0,16°'lik ölü bant ≈ 0,018 m/s², 0,5 s'de ~2 mm kayma. Pratikte dişli boşluğu (yaklaşık 0,5-1° servo) ölü banttan daha belirleyici, kontrolcüde sınır çevrimi (limit cycle) görebilirsin.

**PWM çözünürlüğü:** ESP32 LEDC ile 50 Hz'de en az **14 bit** kullan (20 ms/16384 ≈ 1,2 µs adım), 16 bit tercih edilir (≈0,3 µs). 10-12 bit çözünürlük (5-20 µs adım) ölü banttan kaba kalır. Servo komutunu mikro-saniye cinsinden yaz.

### 3.3 Direnç teli: direnç, akım, güç

Uzunluk 500 mm, ρ(Ni80)=1,10 µΩ·m (genel değer, doğrulanamadı), besleme 3,3 V, formül R = ρ·L/A.

| Tel | Alan (mm²) | Ω/m | 500 mm direnç |
|---|---|---|---|
| Ni80 0,2 mm | 0,0314 | 35,0 | 17,5 Ω |
| Ni80 0,32 mm (28 GA, satın alınan) | 0,0804 | 13,47 | 6,74 Ω |
| Ni80 0,5 mm | 0,196 | 5,6 | 2,8 Ω |
| Konstantan 0,2 mm (ρ=0,49) | 0,0314 | 15,6 | 7,8 Ω |
| Konstantan 0,5 mm | 0,196 | 2,5 | 1,25 Ω |

**Tek başına 3,3 V uygulamak kötü fikir:** 0,2 mm Ni80 için I = 3,3/17,5 = **189 mA**, P = **0,62 W** (yaklaşık 3,1 cm² yüzeyde ≈ 0,2 W/cm², ısınır, ESP32'nin 3V3 regülatörünü de yükler, kart bağımlı).

**Önerilen devre:** 3V3 → 22 Ω (0,5 W) → Ni80 teli → 22 Ω (0,5 W) → GND. Akım sabit, tel gerilimi küçük. ADS1115 farksal ölçüm: **A0 = ray (algılama), A1 = telin alt ucu**. Okuma = bilyenin konumuyla orantılı, 0 ile tel düşümü arası.

| Tel | Toplam R | Akım | Tel düşümü | Tel gücü | Seri direnç gücü (her biri) | PGA | LSB | Kod sayısı | mm/LSB |
|---|---|---|---|---|---|---|---|---|---|
| 0,2 mm | 61,5 Ω | 53,7 mA | 0,94 V | 50 mW | 63 mW | ±1,024 V | 31,25 µV | ~30.100 | 0,017 |
| **28 GA (0,32 mm)**, eski 0,3 mm yerine | 50,7 Ω (22 + 6,74 + 22) | 65 mA | 0,44 V | 28 mW | 93 mW (her biri) | ±1,024 V | 31,25 µV | ~14.000 | **0,036** |
| 0,5 mm | 46,8 Ω | 70,5 mA | 0,197 V | 14 mW | 109 mW | ±0,256 V | 7,81 µV | ~25.300 | 0,020 |

Telin ısınması önemsiz (tel gücü ≤ 50 mW). **Önerim (güncel, R-M11): 28 GA (0,32 mm) Ni80**, 500 mm ≈ 6,74 Ω, PGA ±1,024 V. 29 GA (≈ 8,5 Ω, V_tel ≈ 0,53 V) ±0,512 V tam ölçeğini aşar. Eski 0,3 mm / 7,8 Ω / ±0,512 V satırı geçersizdir. 0,5 mm yalnızca sarkma/gerginlik için daha sağlam olduğunda seç. Kanthal kullanma.

Ek tasarım kararları:
- **Temas kaybı algılama:** Algılama rayını 100 kΩ ile **GND'ye** çek. Alt uç yaklaşık 22 Ω × akım ≈ 1,4 V'ta durduğu için temas kaybında A0-A1 farkı ≈ −1,4 V olur, ADS1115 negatife doyar (okuma −32768 civarı), "0 V = bilye alt uçta" ile karışmaz. Yazılımda bu değeri sıçrama/temas kaybı olarak işaretle, son geçerli konumu tut veya gözlemleyicinin tahminini kullan.
- **ADS1115 mutlak giriş sınırı:** −0,3 V ... VDD+0,3 V, burada 0...3,3 V içinde, güvenli. VDD = 3V3 ile besle.
- **Ratiometrik normalizasyon (isteğe bağlı):** ADS1115'in iç referansı sabit, 3V3 dalgalanırsa ölçek kayar. İkinci farksal kanalla (A2-A3) telin toplam düşümünü ölçüp normalize edebilirsin; kanal değişimi döngü başına yaklaşık 2 x 1,2 ms ekler.
- **Sinyal filtresi:** Algılama hattına 100 nF'ı ADS1115 girişine yakın bağlamak gürültüyü azaltır, ama filtre gecikmesi ekler (kutup frekansı ≥ 50 Hz tut).

### 3.4 ADC çözünürlüğü (500 mm)

| ADC | Kod aralığı | mm/LSB | Not |
|---|---|---|---|
| ADS1115, 16 bit nominal (65.536 kod, çift kutuplu) | 65.536 | 500/65536 = **0,0076** | Teorik üst sınır. |
| ADS1115, fiilen tek uçlu pozitif (15 bit) | 32.768 | 0,015 | Negatif yarı kullanılmaz. |
| ADS1115, ±4,096 V PGA'da 0-3,3 V sinyal | ≈ 26.400 | 500/26400 = **0,019** | Tel tüm 3,3 V'u kullansaydı. |
| ADS1115, bölüm 3.3'teki tasarım (28 GA, ±1,024 V) | ≈ 14.000 | **0,036** | Önerilen. Gerçek gürültü birkaç LSB, temas gürültüsü ise ~0,1-0,5 mm (tahmin) olduğundan ikincisi baskın. |
| ESP32 12 bit, nominal | 4096 | 500/4096 = **0,122** | Gerçekte ENOB daha düşük (tahmin 9-10 bit) ve 0,1-3,1 V dışı doğrusal değil → ≈ 0,5-1 mm (tahmin). |
| ESP32 12 bit, tel düşümü 0,5 V (bizim tasarım) | 0,5/3,3·4096 ≈ 620 | 500/620 = 0,8 | Önerilen tasarımla dahili ADC kötü kalır, ADS1115 gerekçesi budur. |

### 3.5 ADS1115 hız ve gecikme

860 SPS → bir dönüşüm 1/860 ≈ **1,16 ms**. 100 Hz döngü 10 ms olduğundan tek kanal için rahat yeter, iki kanal (2 x 1,2 ms) da sığar. **Sürekli (continuous) dönüşüm modu kullan**: döngü başına en yeni örnek en fazla ~1,2 ms yaşındadır. Tek atış (single-shot) modunda her okuma için tetikle + 1,2 ms bekle + oku gerekir, daha kötü. I2C 400 kHz. Delta-sigma filtresi yaklaşık bir dönüşüm süresi kadar ek gecikme yaratır (genel bilgi, TI datasheet PDF'i metin olarak okunamadı). Kanal sayısı arttıkça, çoklayıcı değişimi sonrası ilk örnek geçerli olmayabilir, tek kanal sürekli moddan taviz verme.

## 4. Riskler ve yedekler

1. **Direnç teli sensörü (en büyük risk):** Bilye zıplayınca temas kopar (anlık sıçrama), tel yüzeyi bilyeyle aşınır/oksitlenir, tel serbest açıklıkta sarkar. Yedek: telin rijit rayın üstüne gömülmesi; bilye ve tel temizliği (alkol); yazılımda sıçrama reddi (medyan filtre, son geçerli değer, gözlemleyici). Sensör gerçekten çalışmazsa **VL53L0X** (~30 Hz, bölüm 2.9) + büyük bilye (40 mm pinpon topu) yedeği, ADS1115 ve direnç teli boşa gider (bu yüzden yedek sensörü ilk siparişe 126,43 TL ile ekleyebilirsin).
2. **Servo titremesi / ölü bant / dişli boşluğu:** Önlemler: servo beslemesi ayrı ve 1000 µF kondansatörlü; sinyal kablosu kısa; PWM ≥14 bit; kontrolcüde ölü bant telafisi (komuta küçük sürekli bir sapma) ve servo komutuna alçak geçiren filtre; menteşe/biyel boşluğunu sıfırlamak için küçük bir ön gerilim. Yine de titrerse **DS3218MG** (1.328,70 TL) ikinci siparişte.
3. **Güç:** MG996R kalkış akımı 2,5 A'e çıkabilir; adaptör yetersiz veya kablo ince olursa ESP32 resetlenir. Servo kablosunu kalın tut, ortak toprağı unutma.
4. **Geometri uyuşmazlığı (bölüm 3.1):** Biyel noktası ve kol uzunluğu oturmazsa ±10° elde edilemez. Prototip öncesi karton/CAD'le kontrol et, biyel delikleri için birkaç alternatif delik aç.
5. **Tedarik:** Direnç teli, rotil, bilye ve çubuk için doğrulanmış Türkiye kaynağı yok. Bunlar için yerel (Karaköy/Perşembe Pazarı) gün içi alım veya Trendyol/Hepsiburada'dan hızlı kargo planla.
6. **ESP32 kart ölçüsü:** 53 mm genişlik breadboard'ı kaplayabilir. Doğrudan jumper'la bağla.
7. **ESP32 ADC2/Wi-Fi çakışması:** Dahili ADC'yi yedek olarak kullanırsan yalnızca ADC1 pinleri (GPIO32-39).

## 5. Sipariş kontrol listesi

**Mağaza 1: direnc.net** (tek sepet, 916,02 TL)

- [ ] MG996 Metal Servo Motor: 228,66
- [ ] ADS1115 16 Bit I2C 4 Kanal Modül: 145,18
- [ ] Tekli Breadboard 830 Nokta: 59,28
- [ ] 140 Parça Jumper Kablo Seti: 87,71
- [ ] 1000uF 16V Kondansatör 10x13mm x2: 8,04
- [ ] Priz Tipi 5V 5A Adaptör MRW-2505: 387,15
- [ ] Dirençler (22 Ω 0,5 W x4, 100 kΩ, 10 kΩ), 100 nF seramik: tahmin 20-40
- [ ] (İsteğe bağlı yedek sensör) CJMCU-530 VL53L0X: 126,43

**Mağaza 2: Motorobit** (247,20 TL)

- [ ] ESP32 38-Pin Expansion Board (CP2102, Type-C): 247,20

**Yerel/Trendyol/Hepsiburada** (fiyatlar doğrulanamadı)

- [ ] Ni80 tel 0,3 mm, 2 m
- [ ] 15 mm çelik bilye, 5 adet tekli (Rulmanal, 8,58 TL/adet, `tedarik.md` kalem 2)
- [ ] 3 mm pirinç çubuk, 1 m alınıp ikiye kesilir (1 kullanım + 1 yedek, 500 mm) + yalıtkan ray şeridi (basılır)
- [ ] M3 rotil seti, M3 vida/somun, 623ZZ rulman x2
- [ ] Type-C veri kablosu (elinde yoksa)
- [ ] Ahşap çıta/akrilik/3D baskı taşıyıcı

**Birleştirme önerisi:** direnc.net ve Motorobit'i ayrı siparişte tut. ESP32'yi direnc.net'ten alırsan 393,20 TL (çip doğrulanamadı) ve +146 TL, tek sevkiyat. Çipin CP2102 mi CH340 mı olduğunu direnc.net'e sorarak netleştirirsen birleşik sipariş mümkün. Robotistan'ın ücretsiz kargo eşiği 1.500 TL (sayfada yazıyor); direnc.net ve Motorobit eşiklerini okumadım.

**Kargo süresi tahmini:** İstanbul için 1-3 iş günü (tahmin, sayfalarda yazmıyordu). Fiziksel parçaları bu hafta alırsan, 5 haftalık proje için montaj ve sensör testi için ~1 hafta tampon kalır.

**Sıra önerisi:** 1) Bu hafta tümünü sipariş et (yedek sensör dahil). 2) Mekanik parçaları ilk gün yerelden al. 3) Direnç teli ve bilye hızlı gelmezse VL53L0X + büyük bilyeye geç.

## 6. Doğrulanamayan maddelerin açık listesi (toplam 18)

1. Türkiye'de Ni80/nikrom direnç teli satıcısı ve fiyatı (direnc.net, Robotistan, Motorobit'te sonuç yok).
2. 15 mm krom çelik bilye fiyatı: Trendyol/Hepsiburada sayfaları 403, arama özeti fiyatları kullanılmadı.
3. 3 mm iletken çubuk (paslanmaz/pirinç) satıcısı ve fiyatı.
4. M3 rotil/itme çubuğu setinin Türkiye'deki satıcısı ve fiyatı. (Eski: rotil Robiz'de bulundu, biyel gövdesi itme çubuğu yerine M3 cıvata, `tedarik.md`.)
5. M3 vida/somun, 623ZZ rulman ve taşıyıcı malzeme fiyatları.
6. Direnç/seramik kondansatör set fiyatı.
7. MG90S stok durumu (ürün sayfası ve kategori listesi çelişiyor).
8. MG996 (direnc.net) ve ADS1115, 1000 µF, breadboard, jumper, adaptör stok durumları (adet sayfalarda yok).
9. Motorobit ESP32 38-pin stok durumu.
10. direnc.net ESP32-WROOM-32D Geliştirme Board'un USB çipi.
11. MRW-2505 adaptörünün çıkış bağlantı tipi (jak/klemens/kablo).
12. MG996R ölü bandı: 5 µs (direnc, Robotistan) ile 1 µs (Robiz) çelişiyor.
13. DS3218 ölü bandı (3 µs satıcı listelerinde, resmî veri sayfası bulunamadı, bir kaynak 5 µs).
14. Ni80 ve konstantan özdirenç değerleri (Omega sayfası 403, genel değerler kullanıldı).
15. ADS1115 dönüşüm gecikmesi ve filtre ayrıntıları (TI datasheet PDF metin olarak okunamadı; 8-860 SPS, PGA ve besleme TI ürün sayfasından ve direnc.net sayfasından doğrulandı).
16. VL53L0X zamanlama bütçesi/güncelleme hızı (Pololu sayfası net vermedi) ve HC-SR04 ±3 mm doğruluğu.
17. Analog servoya 50 Hz'den hızlı sinyal göndermenin zararı ve DS3218 333 Hz davranışı (genel bilgi).
18. Kargo süreleri ve direnc.net/Motorobit ücretsiz kargo eşikleri; Windows sürücü indirme sayfaları (okunmadı).

## Kaynaklar (okunan sayfalar, 2026-11-22)

- https://www.motorobit.com/esp32-38-pin-expansion-board
- https://www.direnc.net/mg996-metal-servo-motor
- https://www.direnc.net/mg90s-servo-motor
- https://www.direnc.net/servo-motor (liste fiyatları)
- https://robotistan.com/mg996-13kg-servo-motor
- https://robiz.net/mg996r
- https://www.motorobit.com/ds3218mg-20kg-waterproof-digital-servo-motor
- https://www.direnc.net/ads1115-16-bit-i2c-4-kanal-modul
- https://motorobit.com/ads1115-16-bit-4-channel-adc-programmable-amplifier
- https://www.robotistan.com/ads1115-16-bit-4-kanal-adc
- https://www.robotistan.com/esp32-esp-32s-wifi-bluetooth-dual-mode-gelistirme-karti
- https://www.robotistan.com/servo-mg90s-mikro-servo
- https://www.direnc.net/esp32-wroom-32d-wifi-bluetooth-gelistirme-board
- https://www.direnc.net/arama?q=breadboard , ?q=jumper+kablo , ?q=1000uf+16v , ?q=lm2596 , ?q=vl53l0x , ?q=hc-sr04 , ?q=5v+5a+adaptör , ?q=12v+2a+adaptör
- https://www.direnc.net/priz-tipi-5v-5a-25w-adaptor-mrw-2505
- https://www.direnc.net/arduino-ultrasonic-sensor-hc-sr04
- https://www.rulmanal.com.tr/kategori/tane-misket
- https://www.ti.com/product/ADS1115
- https://docs.espressif.com/projects/esp-idf/en/v5.2/esp32/api-reference/peripherals/adc_oneshot.html
- https://docs.espressif.com/projects/esp-idf/en/v5.2/esp32/api-reference/peripherals/adc_calibration.html
- https://www.pololu.com/product/2490 (VL53L0X)
- HC-SR04 datasheet özetleri (arama sonuçları, birincil PDF açılmadı)

## 7. Kullanıcı kararları (2026-11-22)

- **Servo: MG996R** (DS3218MG seçilmedi; titreme sorun çıkarırsa ikinci siparişte yeniden değerlendirilir).
- **Yedek sensör: VL53L0X (CJMCU-530, 126,43 TL) ilk siparişe eklenir.** Rolü: tel sensörüyle çapraz doğrulama (makullük kontrolü), tel temas kaybında kısa süre devam, kalibrasyonda ikinci ölçüm. 100 Hz'lik ana kontrol sensörü değildir (bölüm 2.9). Doğrulanmış kalemler toplamı 1.163,22 + 126,43 = **1.289,65 TL**. direnc.net sepeti 916,02 + 126,43 = 1.042,45 TL.
- **Üretim:** Bambu P1S (tabla 256 mm; eski "A1 ve P1S" 2026-11-22 kararıyla değişti), yalnız PLA ve ABS (TPU ve PETG yok); havya var (tel uçları ve servo konnektörü lehimlenebilir).
- **Üst sınırlayıcı (tavan):** bilyenin zıplayıp teli bırakmasını sınırlamak için kirişin üstüne yalıtkan (PLA/ABS) tünel; bilye üstünde yaklaşık 2-3 mm boşluk, bilyeye sürtmez. Yedek sensör için de sabit bir arka plan sağlar.
- **Basılacak parçalar:** servo yatağı, orta menteşe yatakları, uç durdurucular, tel kelepçeleri ve yalıtkan ray şeridi, tavan tüneli, ayarlanabilir delikli biyel kolu (k_s 0,12-0,35). Kiriş taşıyıcısı 256 mm tablaya sığmayacağından (500 mm) satın alınan düz çıta/profil olur, basılı parçalar ona takılır. Servo yatağı ve biyel kolu için ABS (ısı ve sağlamlık), diğerleri PLA. **Taban basılmaz:** MDF 700x140x18 mm, yerelden kesilir (CAD `TABAN_T` = 18, 2026-11-23; eski 16 mm iptal; `tedarik.md` kalem 11).

## 8. Güncelleme 2026-11-22 (mekanik oturum): tedarik ve mekanik kararlar

Ayrıntı ve kaynak URL'leri `docs/mekanik/tedarik.md`, sayılar `docs/mekanik/tasarim-ozeti.md`. Bu bölüm yalnız önceki bölümlerle farkı özetler (önceki metne dokunulmadı).

- **Ni80 tel: 28 GA (0,32 mm, 13,47 Ω/m)**, 500 mm ≈ 6,74 Ω, V_tel ≈ 0,44 V. §3.3'teki 0,3 mm/7,8 Ω/±0,512 V varsayımı yerine: ADS1115 PGA ±1,024 V (GAIN_FOUR) önerilir. 29 GA (8,5 Ω, ≈ 0,53 V) ±0,512 V tam ölçeğini aşardı. esigaracam, 25 FT 350 TL.
- **15 mm bilye:** Rulmanal'da tekli satış bulundu (8,58 TL/adet; 5 adet alınır, ihtiyaç 3); malzeme sınıfı (52100) garanti değil, iletken çelik yeterli.
- **Biyel:** 2 × M3 rotil + tam dişli M3 cıvata + 2 kontra somun (2026-11-22 kararı; eski: M3 dişli saplama; 2-2,5 mm itme çubuğu rotile takılmaz).
- **Tampon yüzü ±255 mm**, bilye merkezi tamponda en çok 247,5 mm (FAULT_END 240 mm'den sonra; tamponda en düşük okuma 245 mm, protocol.md); ToF yüzü tampondan 30 mm geride (x = −285, yalnız −x ucu).
- **Ray düzlemi:** tel üstü − çubuk üstü Δ ideal +0,19 mm, kabul |Δ| ≤ 0,3 mm; gerçek temas r_eff ≈ 6,56 mm, K_b ≈ 6,44 (model varsayılanı değişmedi).
- **Kalibrasyon aparatı:** 10 mm adımlı indeks delikleri + pimli bilye kafesi; 7 konum: −230, −150, −80, 0, +80, +150, +230 mm.
- **Tünel:** tavanda 10,5 mm görüş yarığı.
- **CAD:** `mechanical/` (CadQuery), kontrol 117/117 PASS (2026-11-23; eski 103); 1. parti ≈ 107 g, 2. parti ≈ 126 g filament (kaba tahmin).

## 9. Güncelleme 2026-11-22 (belge tutarlılığı, kullanıcı kararları)

Önceki bölümlere dokunulmadı; "(eski ...)" işaretleri yukarıda. Güncel sayılar `docs/mekanik/tedarik.md` (özellikle §2.9 bağlantı elemanı çizelgesi, §5 toplam) ve `docs/mekanik/baski-plani.md`.

- **Yazıcı ve filament:** Bambu P1S (kapalı oda), yalnız PLA ve ABS. TPU ve PETG yok. Servo yatağı, servo kolu adaptörü ve ayar kolu ABS; tampon pedi (6 adet: 3 kullanım + 3 yedek) ve ToF halkası PLA. TPU makarası ve kauçuk tampon alınmaz. §1 toplam tablosundaki (1.163,22 / 360-960 TL) ilk tur rakamları eskidir, güncel toplam `tedarik.md` §5.
- **Bilye:** ihtiyaç 3, satın alma 5 adet tekli (Rulmanal, 8,58 TL/adet = 42,90 TL).
- **Ray çubuğu:** modelde 1 x 500 mm; 1 m alınıp ikiye kesilir (1 kullanım + 1 yedek).
- **Klemens:** modelde 2, 4 alınır (2 kullanım + 2 yedek). **Kondansatör:** modelde 1, 2 alınır (1 kullanım + 1 yedek).
- **Biyel:** tam dişli M3 cıvata + kontra somun; MDF tabana doğrudan ahşap vidası (M4 çakma somun gerekmiyor). Listede olmayan ara bilezik x2 ve geçme pimi x2 hırdavat olarak eklendi (`tedarik.md` kalem 14-15, §2.9).
- **Baskı toplamı (`baski_listesi.md`):** 2 kupon (PLA + ABS) ve 2 kafes dahil 1. parti ~134 g, 2. parti ~120 g (eski satırdaki ≈ 107 g / ≈ 126 g değişti).
