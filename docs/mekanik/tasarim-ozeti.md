# Ball and Beam: Mekanik Tasarım Özeti (donmuş kararlar)

Tarih: 2026-11-22. Son güncelleme: 2026-11-23 (kiriş 8 x 21 çıta, taban MDF 18 mm, tel 28 GA, biyel DIN 975 çubuk, ESP ve XH plakaları). Bu belge mekanik işlerin tek kaynağıdır. CAD (`mechanical/`), baskı planı, montaj ve test belgeleri buradaki sayılara uyar. Bir sayı değişirse önce burası, sonra model güncellenir.

## 1. Model ile tutarlı sabitler (değişirse rapor et)

| Sabit | Değer | Not |
|---|---|---|
| Kiriş boyu L | 500 mm | satın alınan düz çıta/profil |
| Kullanılabilir hedef aralığı | merkezden ±230 mm | uç hatası ±240 mm (FAULT_END tetik; eski 245) |
| Bilye | 14 mm çelik (kullanıcı ölçümü 2026-11-30, ±0,05), r = 7 mm, ≈ 11,3 g | 3 adet (ihtiyaç; satın alma 5 tekli, `tedarik.md`) |
| Ray merkez aralığı | 8 mm (yarı aralık 4 mm) | 3 mm iletken çubuk + 0,32 mm Ni80 tel (28 GA) |
| Servo | MG996R, ±30° yazılım sınırı | |
| k_s = θ/φ | 0,12 – 0,35 ayarlanabilir | k_s ≈ a / r_b |

## 2. Ray temas geometrisi (model notu)

Modelde `r_eff = √(r² − d²)` düz noktasal temas (d = 4 mm) varsayar → 6,34 mm. Gerçekte raylar yuvarlak: çubuk yarıçapı 1,5 mm, tel yarıçapı 0,16 mm (Ø0,32; aşağıdaki hesaplar 0,15 ile yapıldı, fark ihmal edilebilir). Temas noktası bilye merkezi ile ray ekseni arasındaki doğru üzerindedir: çubukta yatay ofset 3,29 mm, telde 3,92 mm. İki temas noktasından geçen eksene uzaklık:

- `r_eff ≈ 6,00 mm` (etkin `d ≈ 3,60 mm`), `K_b ≈ 6,35 m/s²` (14 mm bilye; modelde noktasal temasla 6,15, fark +%3,2).
- Bilye merkezi çubuk ekseninin 7,50 mm, tel ekseninin 5,94 mm üstündedir (14 mm bilye). İki rayın **üst yüzeyi aynı düzlemde** olmalı (kabul |Δ| ≤ 0,3 mm; Δ = tel üstü − çubuk üstü). İdeal Δ = +0,19 mm: tel ekseni çubuk ekseninin yaklaşık 1,56 mm üstünde (model 1,53: fark 0,03 mm, ihmal), bilye tam kiriş ortasında oturur. ±0,2 mm sapma bilyeyi yana yalnız ≈ 0,17 mm kaydırır, önemsizdir (R-M8).
- Bilye tabanı ray üst düzleminin yaklaşık 0,9 mm altına iner → iki ray arasındaki zemin en az 3 mm çukur (oluk) olmalı, yoksa bilye zemine sürter.
- Bilye merkezi ray üst düzleminin ≈ 6,0 mm, bilye tepesi ≈ 13,0 mm üstündedir. Tavan alt yüzü ray üst düzleminin 15,7 mm üstünde (2,4–2,9 mm boşluk).

Karar: model varsayılanı şimdilik değişmez (fark ölçüm belirsizliğinin içinde). Kimlik tespiti `K_b·k_s` çarpımını zaten birlikte bulur. Rapora "gerçek temas geometrisi r_eff ≈ 6,56 mm" notu girer.

## 3. Yerleşim (mm, taban üst yüzeyi z = 0, kiriş boyu x ekseni, x = 0 menteşe)

- **Taban:** 700 × 140 mm, **18 mm** MDF (CAD `TABAN_T` = 18; karar 2026-11-23, eski 16 mm iptal; yerelden kesilir, matkapla delinir, basılmaz). Basılı parçalar tabana doğrudan ahşap vidasıyla vidalanır (M4 çakma somun gerekmiyor, `tedarik.md` §2.9).
- **Menteşe ekseni yüksekliği H = 120 mm**, tabana basılı iki kule ile (kule üstten ahşap vidası 4x14, karar 2026-11-23). Eksen y yönünde (kirişe dik, yatay). Kiriş ±10° dönünce uç 43,4 mm iner/çıkar, 120 mm bunu karşılar (taban ile kiriş altı ≥ 50 mm).
- **Kiriş:** 500 mm, alınan çıta **8 × 21 mm**, rendelenmez (CAD `KIRIS_G` = 21, `KIRIS_T` = 8; karar 2026-11-23). Ray taşıyıcısı kirişin üstüne basılı parçalarla oturur. İki ucta 2 × 250 mm taşıyıcı 3 mm pim deliği + kirişi saran etekle birleşir (bindirme yok, `NOTLAR.md` madde 4).
- **Menteşe:** 2 × 623ZZ (3×10×4 mm) rulman, M3 mil. Kiriş altına basılı yatak blokları.
- **Servo ekseni:** yatay, y yönünde (menteşe eksenine paralel), taban üstünden **40 mm** yükseklikte. Servo kolu (a = 30 mm) θ = 0'da +x yönüne yatay. Biyel (2 × M3 rotil + M3 DIN 975 tam dişli çubuk + 2 kontra somun, R-M7; karar 2026-11-23: başlı cıvata değil, çubuk 1 m'den kesilir; boy `tedarik.md` §2.9, rotil ölçüsüne bağlı; eski: 2026-11-22 tam dişli M3 cıvata) kol ucundan kiriş altındaki **ayar kolu** deliğine çıkar, θ = 0'da düşey.
- **Ayar kolu (kiriş tarafı):** kirişin altına bağlı şerit, menteşe ekseninden itibaren delik sırası, r_b = 86 (k_s 0,35), 100, 120, 150, 200, 250 mm (k_s 0,12). Delik yüksekliği menteşe ekseninin ≈ 10 mm altında. Servo yatağı tabanda **uzun yuvalı** (M4), hangi r_b seçilirse servo ekseni x = r_b − a konumuna kaydırılır ki biyel düşey kalsın.
- **Uç durdurucular (R-M6):** tampon yüzü merkezden **±255 mm**'de (kiriş ucunun 5 mm dışında), tampon pedi PLA basılır (karar 2026-11-22; TPU yok; T11'de bilye sekerse 1 mm bant, `tedarik.md` §2.7). Bilye merkezi en çok 255 − 7,5 = 247,5 mm'ye gelir, yani yazılım hatası (FAULT_END, |pos| > 240 mm; eski eşik 245) tampondan önce devreye girer, tampon son güvenliktir. Tampon yüzü ±250'de olsaydı bilye merkezi en çok 242,5 mm olur; 240 eşiği bu durumda da aşılırdı (eski 245 eşiğinde aşılmazdı). Raylar ve taşıyıcı ±250 mm'de biter; temas noktaları bilye merkeziyle aynı x'te olduğundan bilye 247,5 mm'de de raydadır.
- **Tel/ray taşıyıcısı:** yalıtkan (PLA/ABS) basılı şeritler. 256 mm tablaya sığmadığı için 2 × 250 mm parça uç uca geçmeli. Teli L basamaklı yatakta tut (taban tel alt yüzünde, dış dayanak duvarı tel eksenine kadar; iç kenar bilyeye değmeyecek şekilde 60° pahlı, bilye–plastik boşluk ≥ 0,2 mm). İletken çubuk (3 mm) yarım daire oluğa bastırılır. İki ray arasında ≥ 3 mm oluk.
- **Tavan tüneli:** yalıtkan, bilye tepesinin 2,4–2,9 mm üstünde (bkz. §2). İç genişlik 15,2 mm (bilye 14 + yan başına 0,6 mm; bilye yana kaçıp telden kalkmasın). 250 mm'lik iki parça, ray taşıyıcısına oturur. Tel/çubuk bağlantılarına ulaşmak için çıkarılabilir.
- **ToF (VL53L0X, CJMCU-530, 4 pin, XSHUT yok):** kiriş ucunda tüneli boydan boya görür (bilyeye +x ya da −x doğrultusunda). Montaj için uç braketi (basılı). VL53L0X yaklaşık 30 mm'den yakını güvenilir ölçmez (üretici notu, mekanik testlerde T17'de doğrulanır). Bu yüzden sensör yüzü tampon yüzünün **30 mm gerisinde** (x = ±285 mm) durur, tampon plakasında ≥ 12 mm pencere deliği olur (R-M6b). Sensör tampon yüzüne bitişik olsaydı bilye merkezi 217,5 mm'nin ötesindeyken ölçüm geçersiz kalırdı (kullanılabilir ±230 mm'nin son 12 mm'si ToF'suz kalırdı). Uygulama (`mechanical/`): ToF yalnız −x ucunda; düz plakadaki 13 mm pencere bilyeyi içeri alırdı, bu yüzden pencere çevresinde halka bossu var (halka yüzü u = 251,24 mm, bilye merkezi 247,5'te durur).
- **ESP32/breadboard:** taban üstünde servo tarafında, **183 × 62 × 3 mm vidasız ESP plakası** üzerinde (dolu ayak 8 mm, toplam yükseklik 9 mm). ESP32 breadboarda takılı kalır, plaka breadboardu taşır (karar 2026-11-23). **XH-M401** (61 × 41 × 27) için **81 × 53 × 7 mm XH plakası** (cep 61 × 41) sol alt köşede, vidasız, kablo bağı ile durur. Tel/ADC kabloları kiriş menteşesi yakınında esnek bir demet olarak geçer (sarkma ve bükülme payı).
- **Kablo yolları (2026-11-23, CAD):** kirişe bağlı 8 tel kiriş -y yüzündeki klipslerle (a: u = -180, -70, +70, +180; b: u = ±260) tutturulur. Menteşe yanındaki dikme (x -15, y -33,7) ve ön oluk taban üstünde; taban altı yolu G1 / G2a (Ø12) ve G3 / G2b (Ø8) deliklerinden geçer. Taban 20 mm ayakla kalkar. Ayrıntı: `docs/mekanik/kablolama.md` §6.1.

## 4. Üretim kuralları

- Servo yatağı, ayar kolu ve servo kolu (a = 30 mm adaptör): ABS (P1S, brim şart, %40+ dolgu). Geri kalanı PLA. (Eski: ABS ya da PETG, 2026-11-22 kararıyla değişti; PETG ve TPU kullanılmaz.)
- Basılı delik payı: çubuk 3 mm → 3,2 mm, 623ZZ yuvası 10 mm → 10,15–10,2 mm. Önce **test kuponları** basılır (3 mm çubuk, 623ZZ, M3 ve M4 delikleri), sonra gerçek parçalar.
- Parametrik kaynak CadQuery (`mechanical/`), `mechanical/params.py` tek parametre dosyasıdır. Çıkış STL ve 3MF.
- Elde: dijital kumpas, el matkabı, testere, multimetre, havya. 3D yazıcı: Bambu P1S (eski: A1 ve P1S; 2026-11-22 kararıyla yalnız P1S), filament yalnız PLA ve ABS.
