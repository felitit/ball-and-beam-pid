# Ball and Beam: Mekanik Test Planı

Tarih: 2026-11-22. Bu belge `docs/mekanik/tasarim-ozeti.md` (donmuş kararlar) ve `docs/arge/parts.md`, `docs/arge/model.md`, `docs/protocol.md` ile plan Task 13-15 kaynaklarına dayanır. Kablolama ve ilk güç testi: `docs/mekanik/kablolama.md`.

## 0. Nasıl okunur

**Önkoşul etiketleri.** Her test başında hangi şeye ihtiyaç duyduğu yazılıdır. `firmware/src/main.cpp` ve `ANG`/`RAW` komutları **Task 13'ün çıktısıdır**, o zamana kadar yoktur.

| Etiket | Anlam |
|---|---|
| **[FW yok]** | Firmware gerekmez. Yalnız alet ve montaj. |
| **[Tester/taslak]** | Servoyu sürmek için servo test cihazı ya da minimal bir PWM taslağı gerekir (doğrulanmadı, kumpas/multimetre ile kontrol et: elinde var mı, MG996R'de 500-2500 µs ≈ 180° varsayımı parts.md §3.2'de varsayım olarak geçer, orta nokta 1500 µs). |
| **[Task 13 FW]** | Task 13 firmware'i çalışmalı: `ANG`, `RAW`, `STOP`, `PING` (protocol.md). |
| **[ToF taslağı]** | VL53L0X'u okuyup seri monitöre yazan ayrı bir taslak. Protokolde ToF alanı/komutu **yoktur**; ekleme R20'ye göre önce `docs/protocol.md` güncellemesini gerektirir. Bu test protokole dokunmaz. |

**Etiketler (doğrulukla ilgili).**
- **doğrulanmadı, kumpas/multimetre ile kontrol et**: kaynakta olmayan, genel bilgiye dayanan olgu.
- **öneri, kaynakta yok**: bu belgeyi yazarken koyduğum eşik ya da yöntem. Kaynaklı eşikler (ör. ±0,2 mm, 8 mm, ≤ 0,3 mm, %1 = 5 mm) yanında kaynak yazılıdır.
- **hesap**: kaynaktaki sayılardan türetilmiş sayı, ölçülmemiştir.

**Geometri başarısızlıkları.** Bir ölçü tutmazsa `mechanical/` parametrelerini ya da `params.py`'yi bu belgeden değiştirmeyin: sonucu **`tasarim-ozeti.md` sahibine / CAD tarafına rapor edin**. Bu belge yalnız ölçer ve karar önerir.

**Genel kurallar.**
1. Kumpası her oturumun başında kapalı konumda sıfırla. Ölçümü aynı yerden iki kez al, farkı yaz.
2. Ölçüm tablosuna sayıyı yaz, tahminle doldurma.
3. Başarısız bir test, bağımlı olduğu görevden **önce** çözülür (her testte "Besler" satırı).
4. Elde olanlar: dijital kumpas, el matkabı, testere, multimetre, havya (tasarim-ozeti §4). Çelik cetvel, gönye, telefon (eğim ölçer), temiz cam/düz tezgâh için elde olup olmadığı doğrulanmadı, kumpas/multimetre ile kontrol et.

Temel sayılar (tasarim-ozeti): L = 500 mm, kullanılabilir aralık ±230 mm, uç hatası ±240 mm (FAULT_END tetik eşiği; eski 245), bilye Ø14 mm (r = 7 mm, ≈ 11,3 g), ray merkez aralığı 8 mm, çubuk Ø3 mm, tel Ø0,32 mm (28 GA), menteşe yüksekliği H = 120 mm, servo kolu a = 30 mm, r_b = 86 ... 250 mm.

---

## T1. Baskı kuponu: delik payı doğrulaması  [FW yok]

**Amaç.** Gerçek parçaları basmadan önce 3 mm çubuk, 623ZZ yuvası, M3 ve M4 deliklerinin payını doğrulamak (tasarim-ozeti §4).

**Malzeme/alet.** Bambu P1S ile basılmış kupon (çubuk 3 mm: 3,0 / 3,1 / 3,2 / 3,3 mm delik; 623ZZ yuvası 10,0 / 10,1 / 10,15 / 10,2 / 10,3 mm; M3 ve M4 delikleri), 3 mm çubuk parçası, 623ZZ rulman, M3 ve M4 cıvata, dijital kumpas.

**Prosedür.**
1. Kuponun deliklerini kumpasın iç çeneleriyle ölç, yaz.
2. 623ZZ'nin dış çapını ve 3 mm çubuğun gerçek çapını kumpasla ölç (rulman 10,00 ve çubuk 3,00 mm olmayabilir).
3. 3 mm çubuğu her deliğe itmeyi dene: elle hafif bastırarak girmeli, oynamamalı.
4. 623ZZ'yi her yuvaya elle (çok gerekirse tahta bir kalasla hafif vurarak) bastır. Çıkardığında rulmanın dönüşü pürüzsüz olmalı, parça çatlamamalı.
5. M3 ve M4 cıvatayı deliklerden geçir.

**Ölçülecek.** Her delik için ölçülen çap, oturma hissi (sıkı/kayar/gevşek).

**KABUL (tasarim-ozeti §4).** Çubuk için 3,2 mm delik ve 623ZZ için 10,15-10,2 mm yuva çalışıyor: çubuk elle itilince girer ve oynamaz, rulman sıkıca oturur ve pürüzsüz döner. Hangi kupon deliği oturduysa onun ölçüsü yazılır.

**Başarısızsa.** Hepsi gevşek ya da hepsi sıkıysa oturan en yakın kupon ölçüsünü ve fark değerini CAD tarafına rapor et (payı ±0,05 mm adımlarla değiştirip yeni kupon bas). Parçaları basmaya geçme.

**Besler.** Tüm basılı parçalar; menteşe (T8) ve ray yatağı (T2, T3) doğrudan buna bağlı.

---

## T2. İki ray arası mesafe 8 mm ± 0,2  [FW yok]

**Amaç.** Ray merkez aralığının 8 mm olduğunu doğrulamak (model d = 4 mm, tasarim-ozeti §1).

**Malzeme/alet.** Kumpas, çubuk ve tel monte edilmiş taşıyıcı.

**Prosedür.**
1. Çubuğun Ø'sini (≈ 3,0 mm) ve telin Ø'sini (28 GA için ≈ 0,32 mm) kumpasla ölç. Gerçek değerleri yaz.
2. Taşıyıcıyı 50 mm aralıklı 11 istasyona böl: x = -250, -200, ..., +250 mm (menteşe ekseninden).
3. Her istasyonda iki rayın **iç kenarları** arasını (iç boşluk, kumpas iç çeneleri ya da ince çene ucu) ve **dış kenarları** arasını ölç.
4. Merkez aralığını hesapla: `merkez = iç boşluk + (Ø_çubuk + Ø_tel)/2`. Nominal değerlerle (3 + 0,32) iç boşluk **6,34 mm**, dış kenarlar arası **9,66 mm** olmalı (hesap).

| x (mm) | iç boşluk | dış kenarlar | merkez aralığı |
|---|---|---|---|
| -250 | | | |
| -200 | | | |
| -150 | | | |
| -100 | | | |
| -50 | | | |
| 0 | | | |
| +50 | | | |
| +100 | | | |
| +150 | | | |
| +200 | | | |
| +250 | | | |

**Ölçülecek.** 11 merkez aralığı değeri, en küçük ve en büyük.

**KABUL.** Her istasyonda merkez aralığı **8,0 ± 0,2 mm** (tasarim-ozeti).

**Başarısızsa.** Hangi istasyonlar dışarıda: sürekli bir sapma ise (hepsi 8,3 gibi) parçadaki oluk konumu hatalı: CAD tarafına rapor et, parçayı yeniden bas. Yerel sapma (orta bükülmüş) ise çubuğu ya da teli yeniden yerleştir, çubuğu düzelt. Aralık değişirse yeni değeri model `d` parametresi için ilet (d = aralık/2, model.md §7).

**Besler.** Task 14 (sensör doğrusallığı), Task 15 ve rapor (model `d`).

---

## T3. Ray düzlüğü, iki ray üst düzlemi farkı ve tel yatağı  [FW yok]

**Amaç.** İki rayın üst düzleminin aynı düzlemde olduğunu ve her rayın düz olduğunu doğrulamak (tasarim-ozeti §2: iki rayın üst yüzeyi aynı düzlemde; tel üstü çubuk üstünden ≈ 0,2 mm yüksek; tel L basamaklı yatakta: taban tel alt yüzünde, dış duvar tel eksenine kadar).

**Neden önemli.** İki ray arasındaki 8 mm'de 0,3 mm yükseklik farkı bilyeyi yanal yönde atan(0,3/8) ≈ **2,1°** eğik oturtur (hesap): bilye alçak ray tarafına kayar ve temas kararsızlaşır.

**Malzeme/alet.** Kumpas (derinlik çubuğu), çelik cetvel, güçlü ışık, düz referans yüzey.

**Prosedür.**
1. Çubuğu kendi başına düz bir yüzeyde (cam, düz tezgâh) yuvarla: takılma ya da eğrilik var mı. Eğriyse değiştir ya da düzelt.
2. Taşıyıcıyı düz bir yüzeye oturt. Çelik cetveli ray üstlerine **boyuna** koy (önce çubuk, sonra tel). Arkasından ışık tut: ışık aralığı görünüyorsa sapma var. Aralığı kumpasın ince çenesi ya da derinlik ucuyla ölç.
3. 11 istasyonda (T2'deki gibi) kumpas derinlik çubuğunu taşıyıcının düz omuz yüzüne (ray yatağının yanındaki referans yüzey) dayayıp çubuğu **önce çubuk rayının üstüne**, sonra **tel rayının üstüne** indir ve her ikisinin yüksekliğini yaz. (Yöntem önerisi, doğrulanmadı, kumpas/multimetre ile kontrol et: kumpas ucu telin üzerine ezmeden değsin, hafif temas.)
4. Her istasyonda `Δ = tel üstü - çubuk üstü` hesapla. Tasarım değeri Δ ≈ +0,2 mm.
5. Tel yatağı yüksekliğini (dış duvar üstü ile tel üstü farkı; tasarım ≈ 0,16 mm) 11 istasyonda ölç.

| x (mm) | çubuk üstü | tel üstü | Δ | tel üstü − duvar üstü |
|---|---|---|---|---|
| -250 ... +250 (11 satır) | | | | |

**Ölçülecek.** Δ değerleri (en küçük, en büyük, aralık), her rayın kendi boyunca düzlük sapması, tel üstü − duvar üstü.

**KABUL.**
- Her rayın düzlük sapması ≤ **0,3 mm** (500 mm boyunca, hedef).
- Her istasyonda **|Δ| ≤ 0,3 mm** ve Δ'nın boy boyunca değişimi (en büyük - en küçük) **≤ 0,3 mm** (hedef; tasarım Δ ≈ +0,2).
- Tel üstü − yatak duvarı üstü **0,1-0,3 mm** (tasarım 0,16; tel yatak tabanında, duvara yaslı olmalı; tasarim-ozeti §3).

**Başarısızsa.** Tel yatağa tam oturmuyor: teli yeniden gerdir (tabana ve dış duvara yaslansın); tel kelepçesini ayarla. Çubuk bir yerde yüksekse altına ince bant ya da yuvasını doldur. Düzlük sapması taşıyıcının kendi baskı eğrilmesinden geliyorsa (PLA çarpılması) parçayı yeniden bas, CAD tarafına rapor et.

**Besler.** Task 14 (bilye temas kararlılığı, T7 ve T18 gürültüsü), Task 15.

---

## T4. Oluk, bilye tabanı sürtmesi ve serbest yuvarlanma  [FW yok]

**Amaç.** Bilyenin iki ray arasındaki zemine sürtmediğini ve çok hafif bir eğimde serbestçe yuvarlandığını doğrulamak.

**Tasarım.** Bilye tabanı ray üst düzleminin ≈ **0,9 mm altına** iner; iki ray arası zemin **en az 3 mm** çukur olmalı (tasarim-ozeti §2). Dolayısıyla zeminle bilye tabanı arasında **≥ 2,1 mm** boşluk kalır (hesap: 3 - 0,9).

**Malzeme/alet.** Kumpas (derinlik çubuğu), bilye, tavan tüneli çıkarılmış taşıyıcı, 2-3 mm kalınlıkta ince şim (kart), ışık.

**Prosedür.**
1. Zemin çukur derinliğini ray üst düzleminden oluk tabanına 11 istasyonda ölç (derinlik çubuğu rayın üstüne, ucu oluğa).
2. Bilyeyi sil (izopropil alkol, parts.md §2.7) ve raylara koy. Yandan bak: bilye tabanı ile zemin arasında ışık geçmeli.
3. Bilyeyi boyu boyunca elle yavaşça it: sürtme sesi, takılma, tel kelepçesinde ya da çubuk birleşiminde (2 × 250 mm geçmeli parçalarda) basamak olmamalı.
4. Taşıyıcıyı yatay tut. Bir ucunu aşağıdaki şimle kaldırarak eğim ver (uçtan 250 mm mesafede bir şim yüksekliği h için açı ≈ h/250 rad): **h = 2,2 mm ≈ 0,5°** (hesap: 250·sin 0,5°). Bilyeyi ortada durağan bırak: kendiliğinden yürümeli.
5. Bilye yürümüyorsa h'yi 0,5 mm'lik adımlarla artır. Bilyenin yürümeye başladığı eğimi yaz.
6. Birleşim yerinde (2 × 250 mm) ve her iki yönde tekrarla.

**Ölçülecek.** Oluk derinliği (11 nokta), yürüme eşiği açısı (her iki yönde).

**KABUL.** Oluk derinliği ≥ 3 mm (bilye tabanı boşluğu ≥ 2,1 mm), sürtme yok, **yürüme eşiği ≤ 0,5°** (h ≤ 2,2 mm, öneri, kaynakta yok; gerekçe: 0,5° ≈ 0,055 m/s² ivme, model sürtünmesiz olduğundan eşik küçük olmalı).

**Başarısızsa.** Oluk sığsa bilye zemine sürter: oluğu derinleştir (CAD tarafına rapor). Birleşimde basamak varsa geçmeli parçayı zımparala/yeniden bas. Eşik büyükse tel/çubuk pürüzü ya da bilye yüzeyi kirli: raylar ve bilyeyi alkolle temizle.

**Besler.** Task 14 (bilye hareketi ve sensör), Task 15 (sürtünmesiz model varsayımı, model.md §9).

---

## T5. Tavan boşluğu ölçümü  [FW yok]

**Amaç.** Tavan tünelinin bilye tepesinin 2,4-2,9 mm üstünde olduğunu ve bilyeye sürtmediğini doğrulamak.

**Tasarım (tasarim-ozeti §2-3).** Bilye merkezi ray üst düzleminin ≈ 6,0 mm, **bilye tepesi ≈ 13,0 mm üstünde**. Tavan alt yüzü ray üst düzleminin **15,7 mm üstünde** (2,4-2,9 mm boşluk). Tünel iç genişliği 15,2 mm (yan başına 0,6 mm boşluk).

**Malzeme/alet.** Kumpas (derinlik çubuğu), bilye, tünel takılı taşıyıcı, 2,3 mm ve 3,0 mm kalınlığında basılmış şerit (öneri, kaynakta yok).

**Prosedür.**
1. Bilyenin gerçek çapını kumpasla ölç (14,00 ±0,05 mm bekleniyor; farklıysa not al).
2. Tünel takılıyken tavan alt yüzünün ray üst düzleminden yüksekliğini her 50 mm'de ölç (tünelin ucundan, ray düzlemine dayayarak; 11 istasyon).
3. Boşluğu hesapla: `boşluk = tavan yüksekliği - 13,0 mm` (bilye Ø ≠ 14 ise tepe yüksekliğini buna göre düzelt).
4. Bilyeyi boy boyunca elle yürüt: tavana ve yan duvarlara değmemeli.
5. Kiriş ±3° eğikken (menteşe dönebiliyorsa elle) bilye uçtan uca gidip gelirken tavan sesi/sürtme kontrolü.
6. Tünel iç genişliğini 11 istasyonda ölç.

**Ölçülecek.** Tavan yüksekliği (15,5-16 mm), hesaplanan boşluk, iç genişlik.

**KABUL.** Tavan yüksekliği 15,5-16 mm, boşluk **2,4-2,9 mm**, iç genişlik 15,2 ±0,2 mm, bilye elle kaydırıldığında duvara sürtmeden geçer.

**Başarısızsa.** Boşluk az: bilye sürter ya da sıkışır, tünel parçasını yükselt ya da zımparala. Boşluk çok: bilye sıçrayıp teli bırakır (tavan amacı bu sıçramayı sınırlamaktır), tünel yüksekliğini düşür (CAD tarafına rapor et). Tel ve çubuk bağlantılarına tünel çıkarılarak ulaşılabildiğini doğrula.

**Besler.** Task 14 (sıçrama/temas kaybı, T7), ToF'un tüneli boydan boya görmesi (T17).

---

## T6. Tel direnci ve ADS1115 PGA kararı  [FW yok]

**Amaç.** 28 GA (0,32 mm) Ni80 telin direncini ölçmek ve ADS1115 giriş aralığına sığdığını doğrulamak.

**Beklenen (R-M11: 28 GA satın alınır, `tedarik.md`).** Ni80 28 GA (0,32 mm, 13,47 Ω/m): 500 mm için ≈ **6,74 Ω**. Kabul **±%15 → ≈ 5,7-7,8 Ω**. 3,3 V ve 22 Ω + 22 Ω ile zincir ≈ 50,7 Ω, akım ≈ 65 mA, tel düşümü `V_tel` ≈ **0,44 V**; düğümler üst uç ≈ 1,87 V, alt uç ≈ 1,43 V (hesap). PGA **±1,024 V** (GAIN_FOUR, tek karar): LSB 31,25 µV, tam tel ≈ 14.000 kod, ≈ 0,036 mm/LSB.

**Satın alınmadı notu.** 29 GA (0,29 mm, 16,97 Ω/m, ≈ 8,5 Ω, `V_tel` ≈ 0,53 V) ADS1115 ±0,512 V tam ölçeğini aşardı, bu yüzden 28 GA seçildi. parts.md §3.3'teki 0,3 mm / 7,8 Ω / ±0,512 V nominali bu belgede geçerli değildir.

**Malzeme/alet.** Multimetre (düşük direnç aralığı), kumpas, 500 mm tel, 22 Ω dirençler.

**Prosedür.**
1. Telin Ø'sini kumpasla ölç (28 GA için ≈ 0,32 mm). R ∝ 1/Ø² olduğundan Ø = 0,30 mm olsaydı ≈ 7,7 Ω beklenirdi (hesap).
2. Multimetre problarını kısa devre yap, okunan direnci not al (prob + kablo direnci, genelde 0,1-0,5 Ω, doğrulanmadı, kumpas/multimetre ile kontrol et). Cihazda "REL/Δ" varsa sıfırla.
3. Telin 500 mm'lik montajlı uzunluğunu (klemensten klemense) ölç. Üç kez ölç, ortalama al, prob direncini düş.
4. Zinciri kur (22 Ω + tel + 22 Ω): toplam ≈ 50,7 Ω.
5. **PGA sığma kontrolü (hesap).** Tel düşümü `V_tel = 3,3·R/(44 + R)`. Eşikler:
   - ±0,512 V tam ölçeğine tüm 500 mm için sığma: `V_tel` ≤ 0,512 V ⇔ R ≤ **8,1 Ω** (yalnız ±230 mm için R ≤ 8,5 Ω).
   - ±1,024 V tam ölçeğine sığma: `V_tel` ≤ 1,024 V, yani R ≤ ≈ 20 Ω: 28 GA için çok geniş pay.
   - 28 GA: `V_tel` ≈ 0,44 V, ±1,024 V'un ≈ %43'ü, ±0,512 V'un ≈ %86'sı. Uç koşullarda (22 Ω -%5, 3V3 3,4 V, tel +%15) `V_tel` ≈ 0,53 V'a çıkıp ±0,512 V'u aşabilir. `FAULT_END` bölgesi (240-250 mm) de taşmadan okunmalıdır.
6. **Karar: PGA ±1,024 V (GAIN_FOUR), tek karar.** Ölçtüğün gerçek değerlerle `V_tel = 3,3·R/(R_22a + R_22b + R)` hesapla: beklenen ≈ 0,44 V (±%15 için ≈ 0,38-0,49 V). `V_tel` > 0,9 V ise ölçüm/bağlantı hatası vardır, ilerleme. ±0,512 V yalnız **ileride daha ince çözünürlük** (≈ 0,018 mm/LSB) istenirse bir seçenektir ve ancak `V_tel` ≤ 0,512 V (R ≤ 8,1 Ω) ve uç koşullarda pay bırakıyorsa düşünülür. ±1,024 V'ta mm/LSB ≈ 0,036, gürültüden küçük.

**Ölçülecek.** Tel Ø, R_tel, 22 Ω dirençler, zincir direnci, 3V3 pin gerilimi.

**KABUL.** R_tel ≈ **5,7-7,8 Ω** (28 GA nominali 6,74 Ω ±%15) ve zincir ≈ 47-55 Ω (öneri). PGA ±1,024 V (Task 13 `config.h` için kaydedilir); ölçülen `V_tel` ≈ 0,38-0,49 V aralığında.

**Başarısızsa.** R_tel 5,7-7,8 Ω dışında: tel yanlış çapta ya da ölçüm hatası (prob/klemens direnci). Teli yeniden ölç, bağlantıyı sıkıştır, gerekirse farklı bir makara dene. 22 Ω direnci değiştirme: yeni zincir direnci için akım ve düşümü yeniden hesapla (`V_tel`) ve Task 13 sahibine ilet.

**Besler.** Task 13 (`config.h`: PGA seçimi), Task 14 (kalibrasyon aralığı ve kod aralığı).

---

## T7. Tel temas testi: bilye ile ray köprüleme, temas direnci, sıçrama  [Bölüm A: FW yok; Bölüm B: Task 13 FW]

**Amaç.** Bilyenin çubuk ve teli güvenilir köprülediğini, temas direncinin küçük olduğunu ve 13,9 g bilyenin sıçramasında temasın kopmadığını doğrulamak. Bu doğrudan sensör kalitesini belirler (parts.md §4.1: en büyük risk).

**Neden önemli (hesap, hata modeli).** Algılama rayı 100 kΩ ile GND'ye çekilir (parts.md §3.3). Raydan çekilen akım `V_A0/100 kΩ` temas direnci R_c üzerinde `V_A0·R_c/100 kΩ` düşüm yapar. A0 mutlak gerilimi ≈ 1,4-1,9 V olduğundan (tel düşümü yalnız 0,44 V), R_c = 200 Ω için hata ≈ **2,9-3,7 mV**'tur. Ölçek 500 mm ↔ 0,44 V (≈ 0,88 mV/mm) olduğundan bu **≈ 3,3-4,3 mm** konum ofsetidir (merkezde ≈ 3,3 mV ≈ 3,8 mm), R_c değiştikçe de oynar. ≤ 1 mm için 100 kΩ ile R_c ≤ ≈ 50 Ω gerekir. Çekmeyi **1 MΩ** yaparsan hata 10 kat küçülür (R_c = 200 Ω için ≈ 0,4 mm; öneri, kaynakta yok). 1 MΩ'da ADS1115'in giriş empedansı ve kaçak akımı devreye girer: bu değeri ADS1115 datasheet'iyle doğrula (doğrulanmadı, PGA ±1,024 V'ta MΩ mertebesinde olduğu hatırlanıyor) ve temas kaybında A0'ın A1'in altına inip negatife doyduğunu deneyle teyit et.

**Malzeme/alet.** Multimetre, bilye, izopropil alkol, temiz bez/kâğıt mendil, kumpas.

### Bölüm A: statik (FW yok, güç kapalı)

1. Bilyeyi ve teli/çubuğu izopropil alkolle sil, kurut. Parmakla dokunma (yağ temas direncini artırır, parts.md §2.7).
2. Çubuğun uçtan uca direncini ölç (genelde çok küçük olmalı, doğrulanmadı, kumpas/multimetre ile kontrol et).
3. Bilyeyi x = 0'a koy. Bir probu çubuğa, diğerini telin **üst ucuna** koy: `R_üst`. Sonra telin **alt ucuna** koy: `R_alt`.
4. Temas direnci: `R_c ≈ (R_üst + R_alt − R_tel)/2` (hesap; çubuk direnci ihmal). x = 0'da R_üst ≈ R_alt ≈ 3,4 Ω + R_c (250 mm × 13,47 Ω/m).
5. 7 konumda (T18 kafes konumları) ve her konumda bilyeyi 10 kez kaldırıp yerleştirerek tekrarla. En büyük/en küçük R_c'yi yaz.
6. Bilyeyi yerinde hafifçe sallayarak (parmakla kenardan dokunmadan) direncin kararlılığını gözle.

### Bölüm B: dinamik (Task 13 FW, `RAW,1`)

1. `RAW,1` ile `R,<t_ms>,<adc>` akışını aç (protocol.md). Bilye durağan: 60 sn boyunca `adc` değerinin 0'a (temas kaybı, R17) düşüp düşmediğini say.
2. Kirişi elle ±3° yavaşça salla (bilye ortada). Dropout sayısını ve ardışık uzunluğunu yaz.
3. Kiriş ucuna parmakla hafifçe vur (bilye ortada). Dropout sayısını yaz.
4. 5 örnekli medyan süzgeci en fazla **2 ardışık** bozuk örneği temizler (plan Task 13).
5. Bilyeyi iyice temizle ve tekrarla; temizlik farkını gözle.

**Ölçülecek.** R_c (7 konum × 10 yerleştirme), dropout sayısı ve ardışık uzunluk.

**KABUL.**
- Statik: 100 kΩ çekmeyle **R_c ≤ 50 Ω** (≈ 1 mm ofset), 1 MΩ çekmeyle **R_c ≤ 200 Ω** (≈ 0,4 mm). 10 yerleştirme arasında en büyük-en küçük fark bu eşiğin yarısından küçük olsun (öneri, kaynakta yok; hesap temelli).
- Dinamik: durağan bilyede 60 sn'de **0 dropout**; hafif sallamada/vurmada ardışık dropout **≤ 2 örnek** (öneri, kaynakta yok; dayanak: 5 örnekli medyan).

**Başarısızsa.** (1) Bilye ve teli alkolle temizle, (2) T3'e dön (düzlük, Δ ve tel yatağı), (3) teli daha dik gerdir/yatağa bastır, (4) tavan boşluğu (T5) fazla ise azalt, (5) bilyeyi değiştir (3 adet var), (6) çubuk `tedarik.md`'deki gibi pirinçse ve bilye iz/aşınma bırakıyorsa (pirinç bilyeden yumuşaktır) paslanmaz çubuğa geçmeyi değerlendir. Yine geçmezse Task 14'te yedek sensör kararı (T18).

**Besler.** Task 14 (go/no-go), Task 13 (FAULT_NOBALL eşiği ve medyan süzgeci).

---

## T8. Menteşe sürtünmesi ve oynaması  [FW yok]

**Amaç.** Menteşenin düşük sürtünmeli ve oyunsuz olduğunu doğrulamak (parts.md §2.5: boşluk kontrol sistemini bozar).

**Malzeme/alet.** Kumpas, tartılmış 1-2 g ağırlık (madeni para ya da şim), bant.

**Prosedür (servo kolu ve biyel **çıkarılmış** durumda, kiriş serbest).**
1. **Dönüş:** kirişi elle ±10° döndür: pürüzsüz, takılmasız. Rulmanları (623ZZ) tek başına parmakla çevir.
2. **Dengeyi gözle:** kiriş serbest bırakılınca bir yana yatıyor mu? Yatıyorsa yatış açısını ve yönünü yaz. (Kütle merkezi menteşeden kaymıştır: parts.md §3.1'de 10 mm kayıklık ve 150 g için 0,05 kgf·cm servo torku.)
3. **Sürtünme bandı:** kirişi elle +3° uç yüksekliğine getirip bırak, durduğu uç yüksekliğini kumpasla yaz (h_a). Aynı şeyi -3°'den yap (h_b). `|h_a − h_b|` sürtünme bandının uç karşılığıdır.
4. **Yanal oyun (y yönü):** kiriş ucunu hafifçe y yönünde it ve geri bırak, uçtaki yer değiştirmeyi kumpasla ölç.
5. **Eksenel oyun:** kirişi menteşe ekseni boyunca it-çek, oyunu ölç.
6. **Dikey oyun (x ekseni boyunca zıt ucu oynatarak):** kiriş ucunu yukarı-aşağı sallayıp rulman yuvasında boşluk var mı, gözle ve elle.
7. Menteşe kablo demeti takılıyken (kablolama.md §6) adım 2-3'ü tekrarla: demet dengeyi bozmamalı.

**Ölçülecek.** Yatış açısı, `|h_a − h_b|`, yanal oyun, eksenel oyun.

**KABUL.**
- Dönüş pürüzsüz, rulman yuvasında oyun yok.
- `|h_a − h_b|` ≤ **1 mm** (uç, 250 mm'de ≈ 0,23°) (öneri, kaynakta yok).
- Yanal oyun ≤ **0,5 mm** uçta (öneri, kaynakta yok).
- Kablo demeti takılıyken yatış yönü ve `|h_a − h_b|` anlamlı değişmez.

**Başarısızsa.** Sürtünme fazla: rulman yuvası fazla sıkı (T1 payı), mil eksenden kaçık ya da M3 mil gerilmiş: yuvayı genişlet, mili hizala. Oyun fazla: rulman yuvası gevşek (T1 payı), mil ile rulman arası boşluk: pul/ince şim ya da somunu kademeli sık. Yatış fazla: karşı ağırlık (ucuna basılı denge ağırlığı) ya da servo yatağı ve kolun konumu için CAD tarafına rapor et.

**Besler.** Task 15 (kimlik tespiti: sürtünme ve boşluk model dışı, doğrulamada fark nedeni, model.md §7), T12.

---

## T9. Kiriş yatay seviye (sıfır açıda ±0,2°)  [Bölüm A: FW yok + Tester/taslak; Bölüm B: Task 13 FW]

**Amaç.** Servo sıfır konumundayken (`STOP` ya da `ANG,0`) kirişin yatay olduğunu doğrulamak.

**Neden ±0,2° (hesap).** Kontrolcüde Ki = 0 (varsayılan). Seviye hatası θ₀ kalıcı konum hatası verir: `e ≈ θ₀/(k_s·Kp)`, Kp = 0,5 °/mm, θ₀ = 0,2° için k_s = 0,12'de **≈ 3,3 mm**, k_s = 0,35'te ≈ 1,1 mm. Yazılımda sıfır ofseti ile de düzeltilebilir ama mekanik seviye esastır.

**Malzeme/alet.** Telefon eğim ölçer ya da hassas su terazisi, kumpas, çelik cetvel, servo tester ya da `STOP` ile 0° veren firmware. Taban: yatay yüzey.

**Prosedür.**
1. Önce zemini (taban) kendi başına ölç: tezgâh eğimi kiriş seviyesine karışmasın. Telefonu ray yüzeyine **düz** koy, değeri oku, telefonu **180° çevir** (aynı yere), tekrar oku, iki değerin ortalamasını al (telefonun ofset hatası gider).
2. Servoyu 0°'ye getir (`STOP` / `ANG,0`; firmware yoksa servo tester orta nokta, yaklaşık 1500 µs; doğrulanmadı, kumpas/multimetre ile kontrol et). Servo kolu +x yönüne yatay olmalı, biyel dikey olmalı (gönye).
3. Telefon ya da su terazisi ile kiriş açısını ölç. Aynı noktada 180° çevirme yöntemini uygula.
4. **Kumpas kontrolü:** kiriş uçlarının (x = +250 ve -250) alt yüzünden tabana yüksekliği ölç. Fark ΔH hesapla: `θ ≈ ΔH/500` rad.
5. Kiriş yatay değilse biyel boyunu (rotil) ya da servo kolunun mil üzerindeki dişini ayarlayarak düzelt. Ayrıca T14 için servo yatağı konumu ile bağlantılı.
6. Kablo demetini bağlı iken bir kez daha ölç.

**Ölçülecek.** Kiriş açısı (°), ΔH (mm).

**KABUL (kaynak: kullanıcı hedefi).** **|θ| ≤ 0,2°**. Kumpasla: uçlar arası yükseklik farkı **≤ 1,75 mm** (500·sin 0,2°; hesap), tek uçta menteşe seviyesine göre ≤ 0,87 mm.

**Başarısızsa.** Rotil boyunu çeyrek tur adımlarla ayarla, tekrar ölç. Ayar yetmezse servo kolunu çıkarıp bir diş kaydır. Hâlâ yetmezse yazılımda sıfır ofseti kullan (Task 13 `config.h`), ama bunun mekanik nedenini T8'de ara.

**Besler.** Task 13 (servo sıfır ofseti), Task 15 (ANG ±3° deneyi simetrisi).

---

## T10. İşaret zinciri testi (konum işareti, kiriş eğimi, servo yönü)  [Task 13 FW]

**Amaç.** Fiziksel zincirin model işaretiyle uyumlu olduğunu doğrulamak: model.md §1'e göre pozitif θ topu **+x** yönünde ivmelendirir; model.md §6'ya göre sensör sayımı konumla **artar** (x = -250 telin GND ucu, +x telin 3V3 ucu). Ters kurulursa kontrol **pozitif geri besleme** olur ve kararsızdır.

**Malzeme/alet.** Bilye, ESP32 ve PC uygulaması (`ANG`, `RAW,1`), el.

**Prosedür.**
1. `PING` → `A,PING`. `RAW,1` aç (`R,` satırları).
2. Bilyeyi x ≈ 0 civarına, kiriş yatayken (`ANG,0`) elle tut. Kiriş +x ucunu işaretle ("+": biyelin bağlandığı, telin 3V3 ucu, `kablolama.md` §3).
3. Bilyeyi bırakmadan `ANG,3` ver (A,ANG gelir). Kirişin hangi ucunun alçaldığını gözle. Bilyeyi bırak: **+x ucuna doğru** yuvarlanmalı. Yuvarlanırken `R,` satırlarında `adc` değerinin **arttığını** izle.
4. Bilye uca varmadan elle yakala. `ANG,0`.
5. `ANG,-3` ile tekrarla: bilye **-x** yönüne yuvarlanmalı, `adc` azalmalı.
6. Telemetride `u_deg` işareti komutla aynı olmalı (`T,` satırı için `RAW,0`).

**Ölçülecek.** Bilye yönü (ANG,+3 → +x?), `adc` yönü (artıyor mu?).

**KABUL.** `ANG,+3` ⇒ bilye +x'e gider **ve** `adc` artar. `ANG,-3` ⇒ -x ve `adc` azalır.

**Başarısızsa.**
- Bilye ters yöne gidiyor ama `adc` bilye yönüne göre doğru artıyor: servo yönü ya da biyel/ayar kolu tarafı ters. Düzelt: servo kolunu ya da yatağı mekanik olarak ters tarafa kur, **ya da** Task 13 firmware'inde servo yön işaretini çevir (Task 13 sahibine ilet). **`RUN` komutunu işaret doğrulanmadan çalıştırma.**
- `adc` bilye +x'e giderken azalıyor: tel uçları (3V3 ↔ GND) ya da A0/A1 ters. Kablolamayı düzelt (`kablolama.md` §3) ya da kalibrasyon işaretini Task 14'te çevir.

**Besler.** Task 13 (servo yönü, `config.h`), Task 14 (kalibrasyon işareti), Task 15 (açık çevrim yön).

---

## T11. Uç durdurucu testi  [Bölüm A: FW yok; Bölüm B: Task 13 FW + kalibrasyon]

**Amaç.** Bilyenin ray ucunda yumuşak tampona çarpıp yerinde kaldığını ve tampon konumunun (R-M6) yazılım hata eşiğiyle (`FAULT_END`) ilişkisini ölçmek.

**Tasarım (R-M6, R-M6b, `mechanical/NOTLAR.md`).** Raylar ±250 mm'de biter. Tampon yüzü **±255 mm**: bilye merkezi en çok 255 − 7,5 = **247,5 mm**'ye gelir. -x ucunda ToF penceresi vardır; pencere çevresindeki halka yüzü u = 251,24 mm'dedir ve bilye merkezi yine 247,5 mm'de durur. +x ucu düz tampondur (servo/ayar kolu o taraftadır). Yazılım `FAULT_END` eşiği |pos| > 240 mm (L/2·1000 − 10, protocol.md; eski 245), temizleme < 230 mm (eski 235).

**Risk kapandı (R-M6, 2026-11-23, commit 302bc70).** Yazılım eşiği 240 mm'ye çekildi (eski 245 mm, pay 2,5 mm idi). Bilye tampona vurduğunda (247,5 mm) okuma eşiğin üstündedir; `FAULT_END` her zaman tetikler, debounce gerekmez. Tampon son güvenliktir, mekanik sayılar değişmez.

**Malzeme/alet.** Kumpas, bilye, el.

### Bölüm A (FW yok)

1. Her iki uçta tamponu incele: sağlam monte, yerinden oynamıyor.
2. Bilyeyi tampona dayat. Bilyenin yan yüzü ile kiriş merkezi (x = 0) işareti arasındaki mesafeyi ölç, **bilye merkezi konumunu** hesapla (`merkez = ölçülen mesafe − 7,5 mm`). Her iki uçta. Beklenen **247,5 mm**.
3. Kirişi elle ±3° eğ, bilyeyi 100 mm'den tampona doğru yuvarla. Bilye zıplayıp raydan çıkmamalı, tampon yerinde kalmalı, tel/çubuk uçlarına zarar gelmemeli, tel gerilmemeli.
4. Kirişin mekanik limitleri: kiriş altı ile taban arası boşluk (tasarım ≥ 50 mm, tasarim-ozeti §3). Kiriş **±10°** dönerken kablo ve servo kolu çarpmıyor mu? Servo kolu, biyel ve ayar kolu ±30° servo hareketinde birbirine/tabana çarpmıyor mu? Kiriş açısı `mechanical/out/ks_tablosu.md`'deki gibidir: ±30° servo ile **r_b = 86'da** θ(+30°) = 9,85°, θ(−30°) = −10,15° (±10° kiriş yalnız bu delikte erişilir), r_b = 250'de yalnız ±3,4°. Servo ±30° hareketi protokolden (`ANG` yalnız ±10°) sürülemez: **[Tester/taslak]** ile (doğrulanmadı, kumpas/multimetre ile kontrol et) 30°'ye kadar elle ya da servo tester ile çarpma var mı bak.

### Bölüm B (Task 13 FW ve kalibrasyon sonrası)

1. `ANG` ile (OPEN, protocol.md: arızalar yalnız `RUN`/`OPEN`'de geçerli) bilyeyi +x tarafında 230 mm'de tut: `FAULT_END` olmamalı. Sonra bilyeyi **tampona dayat (247,5 mm)**: `T,` satırlarında 5 sn durumu kaydet ve `FAULT_END`'de geçen örneklerin oranını yaz. Tetiklenirse `u_deg = 0` olmalı ve kiriş yataya dönmeli. Tetiklenmemesi hata sayılmaz (kabul edilen risk).
2. Bilyeyi 230 mm altına çek (eski 235): durum geri dönmeli (10 ardışık tick sonra, protocol.md).
3. Aynı testi -x ucunda yap.

**Ölçülecek.** Tampon temasında bilye merkezi konumu (her iki uç), tampon darbe gözlemi, tamponda `FAULT_END` oranı.

**KABUL.** Bilye merkezi tampon temasında **247,5 mm** (± 1 mm: 246,5-248,5), ray uçları (±250) o noktayı kapsıyor, darbede bilye raydan çıkmıyor, çarpma yok. `FAULT_END` oranı yalnız kayda geçer (R-M6).

**Başarısızsa.** Merkez 246,5 mm altında ise **`tasarim-ozeti.md` sahibine / CAD tarafına rapor et** (tampon yerinden kaymış ya da yüz ±255'te değil). Merkez 248,5 üstünde ise tampon fazla geride: aynı rapor. Tampon sertse (TPU yok, ped PLA) ped yüzüne 1 mm köpük çekirdekli çift taraflı bant yapıştır (koruyucu film sökülmez; `tedarik.md` §2.7). Bant kalınlığı kadar bilye merkezi geri gelir (1 mm bant -> 246,5 mm, bu aralığın alt sınırı): toplam yükseklik 246,5-248,5 mm içinde kalmalı.

**Besler.** Task 13 (FAULT_END gözlemi), Task 15 (bilye uca varmadan durdurma güvenliği).

---

## T12. Dişli ve biyel boşluğu  [Servo tester ya da Task 13 FW]

**Amaç.** Servo dişlisi, rotiller, biyel ve ayar kolu boşluğunun küçük olduğunu doğrulamak. Boşluk kontrolcüde sınır çevrimine yol açabilir (parts.md §3.2).

**Beklenti (hesap).** Servo dişli boşluğu yaklaşık 0,5-1° (parts.md §3.2). Kiriş açısı = servo açısı × k_s, uç = 250 mm × kiriş açısı. **r_b = 86 mm (k_s ≈ 0,349, ks_tablosu.md)**: 0,5-1° servo → 0,17-0,35° kiriş → uçta **0,76-1,5 mm**. **r_b = 250 mm (k_s ≈ 0,120)**: → 0,06-0,12° → uçta 0,26-0,52 mm. Yani boşluk r_b küçüldükçe uçta daha çok görünür.

**Malzeme/alet.** Kumpas (derinlik çubuğu, tabana ya da sabit bir bloğa dayalı), servo `ANG,0` ya da tester ile sabit.

**Prosedür (servo enerjili ve 0°'de tutuluyor).**
1. Kiriş yatay (T9 geçti). Kiriş ucunun altına (x = +250) kumpas derinlik çubuğunu yerleştir, referans yüksekliği oku.
2. Kirişi ucundan **çok hafif** bir kuvvetle yukarı it, bırak: oyun varsa kiriş yukarı gider. Ucun en yüksek noktasını oku. Sonra aynı hafiflikle aşağı it, en alçak noktayı oku. Fark = uçtaki **toplam oyun**. (Enerjili servoyu zorlama: dişliyi bozar. Parmak ucuyla hissedilir kuvvet yeter.)
3. Servo gücünü kes (adaptör çek) ve aynı ölçümü tekrarla: fark dişli boşluğunu gösterir.
4. Oyunun yerini ayır: biyelin rotilini servo kolundan çıkar, kiriş ucunu salla (T8'e göre menteşe payı) → rotil/biyel/ayar kolu payı = toplam − menteşe − dişli.
5. Hâlâ gevşek vida/rotil var mı, M3 somunlar sıkı mı.
6. Her seçilen r_b için tekrarla.

**Ölçülecek.** Uçta toplam oyun (mm, her r_b), enerjili/enerjisiz fark, kaynağı.

**KABUL.** Uçta toplam oyun **< 1 mm** (kullanıcı hedefi). r_b = 86'da servo dişlisi tek başına bunu aşabilir; bu durumda r_b ≥ 120 mm ile çalışmayı düşün.

**Başarısızsa.** Oyunun kaynağı rotil/ayar kolu ise delik payını sıkılaştır ya da yay/ön gerilim ekle (parts.md §4.2: "küçük bir ön gerilim"). Servo dişlisi ise başka servoya (DS3218MG, ikinci sipariş) geçme kararı kullanıcıya bildirilir; ara çözüm: büyük r_b (küçük k_s).

**Besler.** Task 15 (kimlik tespiti: sınır çevrimi, doğrulamada fark nedeni), Task 13 (ölü bant telafisi).

---

## T13. Servo ölü bandı  [Bölüm A: Task 13 FW; Bölüm B: Tester/taslak]

**Amaç.** Servonun küçük komut değişimlerine tepki vermediği aralığı (ölü bant + histerezis) ölçmek ve 0-30° servo hareketinin doğrusallığını görmek.

**Beklenti (parts.md §3.2).** MG996R ölü bandı 5 µs (≈ 0,45° servo, ≈ 0,16° kiriş) iki sayfada, 1 µs bir sayfada (çelişki). Dişli boşluğu daha belirleyici.

**Neden zor ve yorum notu.** Kiriş açısı ölü bandı r_b = 86'da bile ≈ 0,16°: telefon eğim ölçer ile görülemez. **Uç yüksekliği farkı** kumpasla ölçülür: uçta 250 mm × 0,16° ≈ 0,7 mm. Kriter "±0,5°" **servo açısı** (servo mili) cinsinden yorumlanmıştır, kiriş açısı cinsinden değil (kiriş açısında 0,5° çok gevşek olurdu: servo cinsinden ≈ 1,4°, k_s = 0,349 için).

**Malzeme/alet.** Kumpas (derinlik çubuğu), PC (`ANG`), servo kolu bağlı kiriş (bilye yok), r_b = 86 mm (en hassas, öneri).

### Bölüm A: ±3° içinde ince adım (`ANG`, [Task 13 FW])

1. r_b = 86 mm seç (T14 öncesi doğru geometriyle). Bilye yok. `ANG,0`, bekle 2 sn, uç yüksekliğini oku (h₀).
2. `ANG` değerini **0,25°** adımla +3°'ye artır; her adımda 2 sn bekle, uç yüksekliğini oku. (Adım başına beklenen uç hareketi r_b = 86'da ≈ 0,38 mm, hesap.)
3. Aynı adımla +3°'den 0'a, sonra 0 → -3° → 0 tam döngü yap.
4. Sonuçları (komut, uç yüksekliği) tabloya yaz. Tepkisiz kalan komut aralığını ve yön değişiminde tepkinin başladığı farkı bul.
5. Ölü bant/histerezis genişliği (servo derecesi) = yön değişiminden sonra çıkışın hareket etmediği toplam komut aralığı.

### Bölüm B: 0-30° geniş aralık ([Tester/taslak])

`ANG` yalnızca ±10° kabul eder (protocol.md); servo ±30° yazılım sınırına, ya da 0-30° adımlarına **protokolle ulaşılamaz**. Bu bölüm için servo test cihazı ya da ayrı bir PWM taslağı gerekir (doğrulanmadı, kumpas/multimetre ile kontrol et). Sonra:
1. Servo açısını 0° → 30° arası 5° adımlarla artır (µs karşılığı 500-2500 µs ≈ 180° varsayımıyla ≈ 11,1 µs/°, parts.md §3.2).
2. Her adımda uç yüksekliğini kumpasla oku, kiriş açısını hesapla: `θ = asin(Δh/250)`.
3. Çarpma, kablo gerilmesi, rotil açısı sınırı (T11 Bölüm A, madde 4).

**Ölçülecek.** Ölü bant/histerezis (servo derecesi), 0-30° doğrusallık (θ/φ sabit mi), çarpma var mı.

**KABUL.** Toplam ölü bant + histerezis **≤ 0,5° servo açısı** (hedef, kullanıcı ölçütünün servo cinsinden yorumu). **> 1°** ise kabul edilmez (parts.md §3.2: dişli boşluğu 0,5-1°, sınır çevrimi riski). 0-30° boyunca θ/φ yaklaşık sabit (sapma < %10, öneri, kaynakta yok).

**Başarısızsa.** Ölü bant servodan ise Task 13'te komuta küçük sürekli sapma (ölü bant telafisi) ve alçak geçiren filtre (parts.md §4.2). Boşluk T12 ile aynı kaynaktan ise onu düzelt. Servo titremesi sürerse DS3218MG ikinci siparişi (parts.md §4.2) kullanıcıya bildir.

**Besler.** Task 13 (PWM çözünürlüğü ≥ 14 bit, ölü bant telafisi), Task 15 (ANG ±3° adımları ölü banttan büyük mü).

---

## T14. Her r_b için gerçek k_s ölçümü  [Task 13 FW]

**Amaç.** Seçilebilir her biyel deliği (r_b) için kiriş/servo açı oranı k_s'yi ölçmek (model k_s = θ/φ; modelde varsayılan 0,12, kimlik tespitiyle bulunur, model.md §3, §7).

**Tek referans: `mechanical/out/ks_tablosu.md`** (CAD'den otomatik üretilir, `python uret.py`). Beklenen k_s değerleri oradan alınır, burada kopya olarak verilir; fark görürsen o dosya geçerlidir. İşaret: pozitif φ = servo kolu ucu yukarı, pozitif θ = kirişin +x ucu yukarı. Küçük sinyalde k_s tam a/r_b'dir (a = 30 mm, ayar deliği menteşe ekseninin 10 mm altında, biyel boyu sabit 70 mm). ±30° genelinde etkin (sekant) k_s ≈ %4,4-4,7 düşüktür.

| r_b (mm) | k_s = a/r_b | k_s (LS, ±30°) | θ(φ=+30°) | θ(φ=−30°) | Δh ±10° servo (mm) | Δh ±3° servo (mm) |
|---|---|---|---|---|---|---|
| 86 | 0,3488 | 0,3393 | 9,85° | −10,15° | 30,3 | 9,1 |
| 100 | 0,3000 | 0,2916 | 8,48° | −8,70° | 26,0 | 7,9 |
| 120 | 0,2500 | 0,2429 | 7,08° | −7,23° | 21,7 | 6,5 |
| 150 | 0,2000 | 0,1942 | 5,67° | −5,77° | 17,4 | 5,2 |
| 200 | 0,1500 | 0,1457 | 4,26° | −4,32° | 13,0 | 3,9 |
| 250 | 0,1200 | 0,1165 | 3,41° | −3,46° | 10,4 | 3,1 |

Önemli: servo ±30° ile **±10° kiriş açısına yalnız r_b = 86'da (neredeyse)** ulaşılır (θ(±30°) sütunu); diğer deliklerde ulaşılabilir kiriş açısı ≈ 30·k_s ile sınırlıdır. `ANG` yalnız ±10° servo verir, yani ANG ile kiriş açısı r_b = 86'da ≈ ±3,4°, r_b = 250'de ≈ ±1,2°dir.

Δh sütunları (hesap): uçta (±250 mm) `Δh = h(−10°) − h(+10°) ≈ 500·a·sin 10°/r_b ≈ 2605/r_b mm` ve ±3° için ≈ 785/r_b mm (küçük açı, ks_tablosu.md ile ≈ %1 içinde tutarlı).

**Malzeme/alet.** Kumpas (derinlik çubuğu), gönye, PC, bilye **yok**.

**Prosedür (her r_b için).**
1. **Bilyeyi çıkar.** Ayar kolundaki r_b deliğine rotil tak. Servo yatağını uzun yuvada **x = r_b − 30 mm** konumuna kaydır (tasarim-ozeti §3) ve sık.
2. `ANG,0`. Kiriş yatay (T9). Biyelin **dikey** olduğunu gönyeyle kontrol et: değilse servo konumunu yuvada ince ayarla (yoksa k_s a/r_b'den sapar).
3. Kiriş ucunun (x = +250) alt yüzünden sabit bir referansa (taban ya da blok) yüksekliği kumpasla ölç: h₀.
4. `ANG,10`, 2 sn bekle, h₊ oku. `ANG,-10`, 2 sn bekle, h₋ oku. Her seferinde **0'dan yaklaşarak** (önce `ANG,0`) ölç (histerezis etkisini sabit tut).
5. `θ = asin(|h₊ − h₋|/500)`. `k_s = θ/10°`.
6. Simetri: `|h₀ − h₊|` ile `|h₋ − h₀|` farkı ≤ %10 olmalı (öneri).
7. Doğrusallık: `ANG,±3` ile tekrarla, `k_s(3°)` ile `k_s(10°)` farkı küçük olmalı.
8. Bu işlemi 6 r_b deliği için tekrarla ve tabloya yaz.
9. Bu ölçüm sırasında kiriş tamamen serbest hareket etmeli: kablo demeti gerilimi kontrol et.

**Ölçülecek.** Her r_b için Δh, k_s (10° ve 3°), simetri.

**KABUL.** Ölçülen **k_s beklenenden ±%15** sapmaz (öneri, kaynakta yok) **ve** k_s **0,06-0,36** aralığında (model.md §5, ölçüt 6: kontrolcü bu aralıkta kararlı doğrulanmıştır). Not: r_b = 86 için k_s ≈ 0,349 (LS 0,339), aralığın üst ucuna çok yakın. Varsayılan model k_s = 0,12 (r_b ≈ 250).

**Başarısızsa.** k_s beklenenden çok sapıyorsa: biyel dikey değil (adım 2), delik konumu çizimden farklı (kumpasla delik mesafesini ölç), servo kolu uzunluğu 30 mm değil (kumpasla ölç). Düzelt ve tekrar ölç. Sonucu CAD tarafına ve kimlik tespiti sahibine bildir.

**Öneri (kaynakta yok, model çıkarımı).** Kontrolcü varsayılanları k_s = 0,15 (r_b = 200 mm referansı) için kontrol edildi (kontrolcü k_s 0,06–0,36 aralığında doğrulu). İlk kapalı çevrim denemelerini r_b = 200 mm (k_s ≈ 0,15) ile yap; r_b = 250 mm plandan çıkarıldı (servo kolu rotili limit ayağına 2,0 mm); yüksek k_s döngü kazancını orantılı artırır (K = K_b·k_s, model.md §4). Daha küçük r_b'ye geçerken kazanç payını (üst kazanç payı ≈ 6,6, model.md §5) hatırla.

**Besler.** Task 15 (`fit_plant` başlangıç `k_s`, `p0`), model.md §7 tablosu, Task 13 (`config.h`).

---

## T15. Servo sıcaklık, akım ve adaptör gözlemi  [Tester/taslak ya da Task 13 FW]

**Amaç.** Servo ve adaptörün sürekli çalışmada güvenli olduğunu, gerilimin çökmediğini ve ESP32'nin resetlenmediğini doğrulamak (parts.md §4.3: kalkış akımı ~2,5 A).

**Malzeme/alet.** Multimetre (DC gerilim, mümkünse Min/Max kayıt), isteğe bağlı: sıcaklık ölçer/parmak, PC. Akım ölçümü için multimetrenin 10 A aralığı ve sigortası (isteğe bağlı, dikkatli).

**Prosedür.**
1. `kablolama.md` §9 adım 1-10 geçmiş olmalı.
2. Multimetreyi servo besleme ucuna (servo konnektöründe V+/GND) bağla. `ANG,10` ve `ANG,-10` ile 1 sn aralıkla **10 dk** salla.
3. Multimetrede Min değerini yaz. Telemetride `t_ms` azalıyor mu (protocol.md: azalma = reset) izle.
4. Servo kasasına, kondansatöre ve adaptöre 10 dk sonunda dokun (çok sıcak olmasın), sıcaklığı yaz (ölçer yoksa "dokunulabilir" ya da "elini çektiriyor").
5. Servo kolunu çıkar, mil serbestken aynı testi tekrarla (yüksüz referans). Fark mekanik yükten gelir.
6. Kiriş bir uca mekanik olarak takılırsa (T11) servo stall: bunu **kasıtlı yapma**, servo ya da adaptörü zorlar.
7. İsteğe bağlı: servo besleme hattına seri 10 A aralığında akım ölç (kalkış ~2,5 A beklenir, ölçüm aletini bozmamak için sigortalı aralık).

**Ölçülecek.** Minimum servo besleme gerilimi, reset sayısı, sıcaklık gözlemi, (isteğe bağlı) akım.

**KABUL.** Servo besleme minimumu **≥ 4,8 V** (parts.md §2.2 tork değerleri 4,8 V için), ESP32 resetleri **0** (`t_ms` hiç azalmıyor), adaptör ve servo dokunulabilir sıcaklıkta (öneri, kaynakta yok: sıcaklık sınırı sayısal tanımsız). Multimetre Min/Max kısa düşmeleri yakalayamaz; asıl ölçüt reset yok.

**Başarısızsa.** Gerilim düşüyor: servo güç kablosu ince/uzun (kablolama.md §5), kondansatör servo konnektöründen uzak ya da zayıf, adaptör yetersiz. ESP32 reset: servo gücü ortak toprak üzerinden ESP32'yi etkiliyor, kondansatörü artır (yedek 1000 µF), servo gücü ESP32'den bağımsız olsun. Servo çok ısınıyor: boşluk/sürtünme yüzünden sürekli çabalıyor (T8, T12), titreşim komutu (türev gürültüsü, model.md §5), r_b küçük (k_s büyük) ise döngü kazancı yüksek.

**Besler.** Task 13 (güç ve reset gözlemi), Task 15.

---

## T16. Kablo ve menteşe yorulma testi  [Task 13 FW]

**Amaç.** Kablo demetinin, menteşenin ve bağlantıların yüzlerce ±10° döngüden sonra bozulmadığını doğrulamak.

**Malzeme/alet.** PC, seri bağlantı, multimetre, kumpas.

**Prosedür.**
1. **Önce** T8 (oyun, h_a/h_b), T6 (tel direnci) ve T12'nin değerlerini "başlangıç" olarak kaydet.
2. Bilye yokken ya da bilye çıkarılmış, `ANG,10` ve `ANG,-10` ile **500 döngü** (her yön 1 sn, ≈ 17 dk) çalıştır (öneri, kaynakta yok: "yüzlerce"). Aşağıdaki küçük betik PC'den döngüyü yapar ve `t_ms` azalmasını (reset) sayar (pyserial yüklü olduğu doğrulanmadı, kumpas/multimetre ile kontrol et; portu kendi kartına göre değiştir):

```python
import serial, time
s = serial.Serial("COM5", 230400, timeout=0.05)
last_t, resets = 0, 0
for i in range(500):
    for a in (10, -10):
        s.write(f"ANG,{a}\n".encode())
        t_end = time.time() + 1.0
        while time.time() < t_end:
            f = s.readline().decode(errors="ignore").strip().split(",")
            if f[0] == "T" and len(f) == 6:
                t = int(float(f[1]))
                if t < last_t:
                    resets += 1
                last_t = t
s.write(b"STOP\n")
print("reset sayisi:", resets)
```

3. 100, 300 ve 500. döngüde dur: vidalar, rotiller, rulman yuvaları, kablo demeti, servo yatağı (ABS), ayar kolu çatlak/gevşeme.
4. Tel ucu klemens/lehim noktalarında süreklilik ve direnci yeniden ölç (T6).
5. Menteşe demetinin yanal/burulma gerginliğini gözle.
6. Bitişte tekrar `STOP`, T8/T12 ölçümlerini tekrarla.

**Ölçülecek.** Reset sayısı, T6/T8/T12 sonrası değerler, gözle hasar.

**KABUL.** 500 döngü sonunda reset **0**, tel direnci değişimi ≤ %2 (öneri), uç oyunu T12'ye göre ≤ 0,2 mm artış (öneri), gevşeyen vida/çatlak yok, kablo kırığı yok.

**Başarısızsa.** Gevşeyen vidaya diş kilidi/yaylı pul, kablo bükülmesi (kablolama.md §6: eksen boyunca yönlendir, kıvrım payı), ABS parça çatlıyorsa dolgu/duvar sayısını artırıp yeniden bas (CAD tarafına rapor).

**Besler.** Task 13 (güvenilirlik), Task 15 (uzun deney öncesi donanım güveni).

---

## T17. ToF (VL53L0X) görüş testi  [ToF taslağı]

**Amaç.** VL53L0X'in kirişin -x ucundan tüneli boydan boya görüp bilyeyi doğru ve tutarlı ölçtüğünü doğrulamak. Rolü R20'ye göre **yedek/makullük sensörü**dür: tek başına 100 Hz kontrol sensörü değildir (≈ 30 Hz, ±%3-10, 15 mm bilyede güvenilmez).

**Önkoşul.** Protokolde ToF kanalı yok (protocol.md). Test **ayrı bir taslakla** seri monitörden yapılır. Bu test protokole alan eklemez; ileride eklenecekse önce protocol.md güncellenir (R20).

**Geometri (R-M6b, `mechanical/params.py`, `NOTLAR.md`).** ToF **yalnız -x ucundadır**; sensör yüzü **x = -285 mm** (tampondan 30 mm geride, tampon yüzü -255), pencere ≥ 12 mm (kurulu: 13 mm). Pencere çevresinde PLA halka vardır, halka yüzü **u = 251,24 mm**; bilye merkezi 247,5 mm'de durur. +x ucu düz tampondur (servo/ayar kolu tarafı). Bilye merkezi x konumundayken sensörden bilye **yüzeyine** mesafe `d = x + 277,5 mm` (hesap: x + 285 − 7,5): x = -247,5 → ≈ **30**, x = -230 → ≈ **47,5**, -150 → 127,5, -80 → 197,5, 0 → 277,5, +80 → 357,5, +150 → 427,5, +230 → 507,5 mm. Bilye yokken sensör +x tamponunu görür (≈ 540 mm).

**Malzeme/alet.** Bilye, kumpas/cetvel, T18'deki 7 kafes konumu, ToF taslağı (kütüphane ve kullanım doğrulanmadı, kumpas/multimetre ile kontrol et).

**Prosedür.**
1. Sensör kablolamasını kontrol et (I2C 0x29, `kablolama.md` §3). Taslak bir okuma versin.
2. **Bilye yok** durumunda okuma: tünelin karşı ucundaki +x tamponunu görmeli (≈ 540 mm). Değeri yaz ("boş mesafe").
3. Bilyeyi 7 kafes konumuna (T18) ve ek olarak -x tampon/halka temasına (x = -247,5, d ≈ 30 mm) sırayla koy. Her konumda ≥ 20 okuma al, ortalama ve standart sapmayı yaz.
4. Her konum için **gerçek mesafe** `d = x + 277,5 mm` (yukarıdaki geometri). Sensör penceresi ile bilye **yüzeyi** arasını kumpasla bir kez doğrula (bilye merkezi için +7,5 mm).
5. Ortalama okumaları gerçek mesafe ile karşılaştır: ofset (sabit fark) ve ölçek hatası, kalan hata.
6. En yakın konumlar: x = -230'da d ≈ 47,5 mm, tampon/halka temasında (x = -247,5) d ≈ 30 mm. Pololu'ya göre pratik alt sınır ≈ 30 mm (parts.md §2.9), yani en uçta okuma güvenilmez olabilir: sınır olarak kaydet. Uzak konumlarda (d > ≈ 100 mm) 25° koni tünel/ray alt zeminini de görür (NOTLAR §7), +x tarafında 15 mm bilye 0,5 m'de zayıf hedeftir: okuma kararlılığını kaydet.
7. 13 mm pencere sensörün görüş alanını kırpıyor (≈ 10,9° yarı açı, nominal 12,5°; NOTLAR §6) ve tünel/raylardan yansıma okumayı bozabilir: bilye yokken ve varken okuma kararlı mı gözle. Bozuyorsa pencere çapı (TOF_PENCERE_D = 14) için CAD tarafına rapor et.

**Ölçülecek.** Boş mesafe, 7 konumda ortalama okuma ve sapma, ofset/ölçek, kalan hata, geçersiz okuma sayısı.

**KABUL.** Her konumda geçerli okuma (geçersiz/aşırı değer yok), ofset ve ölçek düzeltmesinden sonra **kalan hata ≤ gerçek mesafenin %10'u** (parts.md §2.9: Pololu ±%3 ile ±%10; öneri eşiği, kaynakta yok), "bilye yok" ile "bilye var" okumaları açıkça ayrılıyor.

**Başarısızsa.** Okuma tutarsızsa bilye yüzeyi (parlak, küçük hedef) sorunludur: sensörü bilye merkez hattına hizala, tünel iç yüzeyini mat yap, sensörü kiriş ucundan biraz uzağa al ve alt sınırın (≈ 30 mm) dışına çıkar. Yetmezse ToF'u yalnız "bilye var/yok" ve kaba makullük kontrolü için kullan (R20), kalibrasyonda çapraz ölçüm değerini azalt ve kullanıcıya bildir.

**Besler.** Task 14 (kalibrasyonda çapraz ölçüm, R20), Task 13 (ToF okuma ve makullük eşiği: protokol güncellemesi gerekirse önce protocol.md).

---

## T18. Tel sensörü gürültü ve kalibrasyon go/no-go  [Task 13 FW; Task 14 aracıyla]

**Amaç.** Plan Task 14, adım 5'in donanım kapısı: sensör kullanılabilir mi, yoksa yedek sensöre mi geçilecek?

**Karar ölçütü (plan Task 14).** `RAW,1` ile bilye **en az 7 bilinen konumda 5 sn** durdurulur (`tools/calibrate_sensor.py` kaydeder ve uydurur; bu araç Task 14'te yazılır). Durağan bilyede:
- süzülmüş konum **tepeden tepeye gürültü < kiriş boyunun %1'i = 5 mm**, ve
- kalibrasyon uydurmasının **`rms_mm` < 2 mm**.

Sağlanmazsa yedek sensöre geçilir (Task 1'deki alternatif) ve kullanıcıya bildirilir.

**Sensör çözünürlüğü (hesap, T6: 28 GA, PGA ±1,024 V).** ≈ 0,036 mm/LSB (500 mm / ≈ 14.000 kod). 5 mm tepeden tepeye ≈ **140 LSB**. (PGA ±0,512 V olsaydı ≈ 0,018 mm/LSB, 5 mm ≈ 280 LSB.)

**Malzeme/alet.** Bilye, kumpas/çelik cetvel, kâğıt etiket ya da ince bant, PC ve `RAW,1`.

**7 konum (R-M9, `mechanical/params.py` KAFES_KONUMLARI).** x = **-230, -150, -80, 0, +80, +150, +230 mm** (10 mm ızgarası). Konumlar x = 0 (menteşe ekseni) merkezli; + yönü biyelin ve telin 3V3 ucunun olduğu yandır. Konumları elle işaretleme yerine taşıyıcı omuzlarındaki **10 mm adımlı indeks delikleri** (x = -240..+240) ve pimle oturan **bilye kafesi** (j_bilye_kafesi, iç boy 15,3 mm) belirler: bilye merkezi indeks x'inde, ±0,15 (kafes) ± 0,2 (pim payı) mm (README). Kafes tünelin yerine konur (tünel çıkarılır).

Beklenen sayım (hesap; 28 GA, `V_tel` ≈ 0,44 V, PGA ±1,024 V, LSB 31,25 µV, telin tam ±250 mm'yi kapsadığı ve +x ucunun 3V3 tarafı olduğu varsayımıyla; sinyal ADS1115 fark A0-A1; `R,` satırında +32768 ofsetle gelir, R17):

| İşaret | x (mm) | Beklenen sayım (işaretli) | `R,` satırında (+32768) |
|---|---|---|---|
| P1 | -230 | ≈ 560 | ≈ 33.330 |
| P2 | -150 | ≈ 2.800 | ≈ 35.570 |
| P3 | -80 | ≈ 4.770 | ≈ 37.530 |
| P4 | 0 | ≈ 7.010 | ≈ 39.780 |
| P5 | +80 | ≈ 9.250 | ≈ 42.020 |
| P6 | +150 | ≈ 11.210 | ≈ 43.980 |
| P7 | +230 | ≈ 13.450 | ≈ 46.220 |

Formül: `sayım ≈ (V_tel/LSB)·(x + 250)/500 ≈ 28,0·(x + 250)` (28,03 sayım/mm; `V_tel`/LSB = 0,438 V / 31,25 µV ≈ 14.020). PGA ±0,512 V seçilseydi katsayı ≈ 56,1 olurdu. Gerçek değerler tel direnci, 3V3 ve montaja göre ±%15 oynar; **bu, kalibrasyonun görevidir**, sapma hata değildir.

Konum çizimi:

```
 -250   -230       -150       -80        0        +80       +150      +230   +250
  |      |          |          |         |         |          |         |      |
 ray    P1         P2         P3        P4        P5         P6        P7    ray
 ucu                                 (menteşe)                                ucu
```

Kafes kullanımı:
1. Tüneli çıkar. Kafesi pimleriyle (x = x_c ± 10) ilgili indeks deliklerine geçirerek taşıyıcı omzuna oturt. ±230 konumunda dış pim 240 deliğine girer.
2. Bilyeyi sil (alkol) ve kafese koy: bilye merkezi indeks konumundadır. Bilye kafesin ray ve tel üstünde serbest durmalı, uç duvarlara ve kafes alt kenarına sürtmemeli.
3. İlk kullanımda her konumda kafes merkezini kumpasla x = 0 işaretinden ölçüp indeks x'ine uyduğunu doğrula (sapma ≤ 0,5 mm, öneri, kaynakta yok).
4. Her konuma bilyeyi koyarken önce sil, aynı yönden yaklaştır.

**Prosedür.**
1. T1-T10 geçmiş olmalı (özellikle T3, T4, T5, T7, T10).
2. `RAW,1`. Kafesi P1'e takıp bilyeyi koy, 5 sn (≈ 500 örnek) kaydet. Aynı işlemi P2…P7 için yap.
3. Bilyeyi her konumda **kaldırıp yeniden koyarak** 3 tekrar al (temas tekrarlanabilirliği).
4. `tools/calibrate_sensor.py` ile veriyi uydur (ikinci derece). `rms_mm` ve durağan bilye gürültüsünü (süzülmüş konum tepeden tepeye) oku.
5. Sonuçları tabloya yaz.

**Ölçülecek.** Her konumda ortalama sayım ve tepeden tepeye, `rms_mm`, 3 tekrarın farkı.

**KABUL.** Tepeden tepeye gürültü **< 5 mm** (her 7 konumda) ve **`rms_mm` < 2 mm**. İkisi de sağlanırsa katsayılar Task 14'te `config.h`'ye yazılır.

**Başarısızsa (sırasıyla, her adımdan sonra ölç).**
1. Bilye ve teli/çubuğu alkolle temizle (T7).
2. Ray Δ'sı, tel yatağı ve düzlük (T3).
3. Tavan boşluğu (T5): fazla ise sıçrama.
4. Kablolama: A0/A1 bükülü çift, servo kablosundan ayır, kondansatör, ortak toprak, ADS1115 VDD 100 nF (`kablolama.md`).
5. Algılama hattına 100 nF filtre (kutup ≥ 50 Hz; parts.md §3.3).
6. PGA/oranmetrik normalizasyon (A2-A3).
7. Hâlâ geçmiyorsa **yedek sensör kararı kullanıcıya bildirilir**: ToF tek başına 100 Hz kontrol sensörü değildir (R20), plan "yedek sensöre geç" der. Bu durumda bilye ve gözlemleyici değişiklikleri kullanıcıyla kararlaştırılır.

**Besler.** Task 14 (go/no-go kapısı ve `config.h` katsayıları), sonrasındaki tüm görevler.

---

## Özet tablo

| Test | Önkoşul | Besler | Kabul (kısa) |
|---|---|---|---|
| T1 Kupon | FW yok | CAD, tüm baskı | çubuk 3,2 / 623ZZ 10,15-10,2 oturur |
| T2 Ray aralığı | FW yok | 14, 15, model d | 8,0 ± 0,2 mm |
| T3 Düzlük/Δ/tel yatağı | FW yok | 14 | ≤ 0,3 mm, tel üstü − duvar üstü 0,1-0,3 |
| T4 Oluk/yürüme | FW yok | 14, 15 | oluk ≥ 3 mm, eşik ≤ 0,5° |
| T5 Tavan | FW yok | 14, 17 | 2,4-2,9 mm |
| T6 Tel direnci | FW yok | 13 (PGA), 14 | 28 GA ≈ 6,74 Ω (5,7-7,8 Ω); PGA ±1,024 V |
| T7 Temas | A: yok, B: 13 | 13, 14 | R_c ≤ 50 Ω (100 kΩ çekme) / ≤ 200 Ω (1 MΩ), ardışık dropout ≤ 2 |
| T8 Menteşe | FW yok | 15 | oyun/sürtünme ≤ 1 mm uçta |
| T9 Seviye | Tester / 13 | 13, 15 | ±0,2° |
| T10 İşaret | 13 | 13, 14, 15 | +ANG → +x, sayım artar |
| T11 Durdurucu | A: yok, B: 13 | 13, 15 | merkez 247,5 ± 1 mm (tampon ±255) |
| T12 Boşluk | Tester / 13 | 13, 15 | < 1 mm uçta |
| T13 Ölü bant | 13 / Tester | 13, 15 | ≤ 0,5° servo |
| T14 k_s | 13 | 15 | ±%15, 0,06-0,36 |
| T15 Güç/ısı | Tester / 13 | 13, 15 | ≥ 4,8 V, reset 0 |
| T16 Yorulma | 13 | 13, 15 | 500 döngü, reset 0 |
| T17 ToF | ToF taslağı | 14 (R20) | kalan hata ≤ %10 |
| T18 Go/no-go | 13 + Task 14 aracı | 14 | p-p < 5 mm, rms < 2 mm |

---

## Mekanik hazır kontrol listesi

Bu liste **döngüsel değildir**: Task 13'e başlamak için firmware gerektirmeyen maddeler, Task 14 ve Task 15 için ise önceki görevin çıktısı olan maddeler sıralıdır.

### Task 13 (firmware donanım döngüsü) için mekanik hazır  [firmware gerekmez]

- [ ] Kablolama ve ilk güç testi tamam: `kablolama.md` §9 adım 1-10 (adaptör 5 V, 3V3, ortak toprak, I2C taraması 0x48 ve 0x29, algılama DC değerleri).
- [ ] T1 kupon: delik payları doğrulandı, gerçek parçalar basıldı.
- [ ] T2 ray aralığı 8,0 ± 0,2 mm.
- [ ] T3 ray düzlüğü ve Δ ≤ 0,3 mm, tel üstü − duvar üstü 0,1-0,3 mm.
- [ ] T4 oluk ≥ 3 mm, bilye serbest yuvarlanıyor (eşik ≤ 0,5°).
- [ ] T5 tavan boşluğu 2,4-2,9 mm, sürtme yok.
- [ ] T6 tel direnci (28 GA ≈ 6,74 Ω; 5,7-7,8 Ω) ölçüldü, PGA ±1,024 V `config.h` notu için kaydedildi.
- [ ] T7 Bölüm A: R_c ≤ 50 Ω (100 kΩ çekme) ya da ≤ 200 Ω (1 MΩ çekme).
- [ ] T8 menteşe oyunsuz ve düşük sürtünmeli.
- [ ] T9 Bölüm A (servo tester ile): kiriş yatay ±0,2°, biyel dikey.
- [ ] Servo yüksüz, ±10° aralığında sürüldü, güç testi (T15) başlangıç gözlemi tamam.
- [ ] r_b seçildi, servo yatağı yuvası x = r_b − 30 mm.

### Task 14 (sensör testi ve kalibrasyon) için mekanik hazır  [Task 13 firmware çıktısı gerekir]

- [ ] T7 Bölüm B: durağan bilyede 0 dropout, hafif sallamada ardışık ≤ 2 örnek.
- [ ] T10 işaret zinciri doğrulandı (ANG,+3 → bilye +x, `adc` artıyor).
- [ ] T9 Bölüm B: `STOP`/`ANG,0` ile kiriş yatay ±0,2°.
- [ ] 7 kafes konumu hazır (-230, -150, -80, 0, +80, +150, +230; kafes ve indeks delikleri basıldı, kafes konumu kumpasla doğrulandı, ≤ 0,5 mm).
- [ ] T17 ToF görüş testi yapıldı (yedek sensör rolü için).
- [ ] T18 ölçüm donanımı hazır: bilye temiz, raylar temiz, tavan takılı.

### Task 15 (kimlik tespiti) için mekanik hazır  [Task 13 ve Task 14 çıktısı gerekir]

- [ ] T18 geçti (p-p < 5 mm, rms < 2 mm) ve katsayılar `config.h`'de.
- [ ] T14 k_s ölçüldü (her kullanılacak r_b için) ve tablo kaydedildi; ilk deney için r_b seçildi (k_s ≈ 0,12 önerilir).
- [ ] T12 uçta toplam oyun < 1 mm (seçilen r_b için).
- [ ] T13 ölü bant + histerezis ≤ 0,5° servo (ya da kabul edilmiş sapma).
- [ ] T11 uç durdurucu: bilye merkezi 247,5 ± 1 mm ve çarpma güvenli; tamponda FAULT_END oranı kaydedildi (tetiklenmeyebilir, kabul edilen risk R-M6, kontrol-proje-34'e bildirildi).
- [ ] T15 servo sıcaklık ve adaptör gerilimi (≥ 4,8 V), reset 0.
- [ ] T16 yorulma testi (500 döngü) geçti.
- [ ] T9 seviye ve T8 menteşe, T16 sonrası yeniden ölçüldü.
- [ ] `ANG,±3` komutu ile bilye uca varmadan durdurulabildiği el ile denendi (Task 15 güvenliği).

---

## Etiketli maddelerin özeti

**doğrulanmadı, kumpas/multimetre ile kontrol et** (kaynakta yok, genel bilgi):
- Servo tester ya da minimal PWM taslağının elde olması; MG996R'de 500-2500 µs ≈ 180° ve orta nokta 1500 µs (varsayım, parts.md §3.2) (T9, T11, T13, T15).
- Çelik cetvel, gönye, telefon eğim ölçer, düz cam/tezgâh elde var mı (genel kurallar).
- Kumpas derinlik çubuğuyla tel üstü ve çubuk üstü ölçüm yöntemi (T3).
- Multimetre prob/kablo direnci 0,1-0,5 Ω; çubuğun uçtan uca direncinin çok küçük olması (T6, T7).
- Servoyu ±30° sürmek için tester/taslak (T11, T13).
- pyserial'in yüklü olması (T16); VL53L0X taslağı ve kütüphanesi (T17).

**öneri, kaynakta yok** (eşik ya da yöntem ben koydum):
- T4: bilye yürüme eşiği ≤ 0,5° (h ≤ 2,2 mm); T5: 2,3/3,0 mm şerit.
- T6: zincir ≈ 47-55 Ω; `V_tel` > 0,9 V hata eşiği.
- T7: R_c ≤ 50 Ω (100 kΩ) / ≤ 200 Ω (1 MΩ çekme) ve 10 yerleştirmede fark eşiğin yarısından küçük; 1 MΩ çekme önerisi; durağan 0 dropout, ardışık ≤ 2 örnek.
- T8: |h_a − h_b| ≤ 1 mm, yanal oyun ≤ 0,5 mm.
- T11: bilye merkezi 247,5 ± 1 mm toleransı.
- T13: 0-30° boyunca θ/φ sapması < %10. Ölü bant ölçütü "±0,5°" **servo açısı** olarak yorumlandı.
- T14: k_s beklenenden ±%15, simetri ≤ %10.
- T15: sıcaklık için sayısal sınır yok. T16: 500 döngü, direnç ≤ %2, oyun artışı ≤ 0,2 mm.
- T17: kalan hata ≤ gerçek mesafenin %10'u.

**hesap** (kaynak sayılarından türetildi, ölçülmedi): iç boşluk 6,34 / dış 9,66 mm (T2), 2,1° eğim (T3), oluk boşluğu ≥ 2,1 mm (T4), `V_tel` ≈ 0,44 V, PGA sınırı 8,1 Ω ve 28 GA değerleri (T6), ofset ≈ 3,8 mm (T7), `e ≈ θ₀/(k_s·Kp)` (T9), uç oyunu 0,76-1,5 mm / 0,26-0,52 mm (T12), k_s ve Δh tablosu (T14), beklenen sayımlar 63,6·(x + 250) (T18).

## Ek: yazılım tarafından notlar (2026-11-22, Task 13b sonrası)

- **T7 / temas kaybı:** A0-A1 farkını 100 kΩ ve 1 MΩ çekme dirençleriyle **ayrı ayrı** ölç ve not et. Firmware eşiği −0,25 V (−8000 sayım) altını "bilye yok" sayar; gerçek bilye aralığında fark ≥ ~0 V olmalı (ADS giriş empedansı farkı doygunluğa götürmeyebilir).
- **Servo tezgah testi (T9A, T10, T13A):** `ANG` komutu servoyu ancak rayda bilye ve ADS teması varken sürer; bilye yoksa cihaz FAULT_NOBALL verir ve servo 0°'de kalır. Bu protokolün doğru davranışı, bozuk sanma. Bring-up modu protokolü değiştireceği için eklenmedi. Servo süpürme/ölçek/yön testi için **bağımsız sketch:** `mechanical/arac/servo_test/servo_test.ino` (GPIO18, seri monitörden açı yaz; `s` süpürme, `c` 0/+15/0/−15 adımları). Servo yönü ve 11,11 µs/° ölçeği tezgâhta doğrulanır; ters ise firmware'de tek sabitin işareti değişir.
- **Servo sinyaline 10 kΩ GND çekme** önerisi kalır; açılış darbesi donanımda gözlenecek.
- **FAULT_END payı:** (tampon 247,5 mm vs eşik 240 mm; kapandı, eski 245 mm) yazılım tarafında Task 13c'ye yazıldı.
