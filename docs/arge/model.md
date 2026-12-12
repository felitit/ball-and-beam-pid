# Ball and Beam: Matematiksel Model

Bu belge raporun model bölümünün temelidir. Koddaki karşılığı: `ballbeam/params.py` (`BeamParams`, `ball_gain`, `plant_tf`, `plant_ss_discrete`) ve `ballbeam/sim.py`.

## 1. Sistem ve işaret kuralı

Girdi: servo komutu `φ_c` (rad). Çıktı: topun kiriş merkezinden konumu `x` (m, +x yönü kirişin "pozitif" ucuna doğru). Kiriş açısı `θ` (rad): pozitif `θ`, topu +x yönünde ivmelendirir. Kontrolcü çıkışı derece cinsindendir, modelde rad'a çevrilir.

## 2. Top dinamiği

Top, iki paralel ray üzerinde kaymadan yuvarlanır. Ray yarı aralığı `d`, bilye yarıçapı `r` ise bilyenin rayla temas yarıçapı

`r_eff = √(r² − d²)`

olur (`d = 0` düz zemin demektir). Katı küre için atalet `J = (2/5)·m·r²`. Enerji/Newton dengesinden:

`(m + J/r_eff²)·x'' = m·g·sin θ + m·x·θ'²`  (sürtünme ve havada sürükleme ihmal)

Küçük açı (`sin θ ≈ θ`) ve küçük açısal hız (`x·θ'²` ihmal edilir) varsayımıyla doğrusal model:

`x'' = K_b · θ`,  `K_b = m·g / (m + J/r_eff²) = g / (1 + 0,4·r²/r_eff²)`

Kütle `m` sadeleşir; `K_b` yalnızca `r` ve `d`'ye bağlıdır. `d = 0` için `K_b = (5/7)·g = 7,007 m/s²`.

## 3. Servo ve mafsal

Servo kolu uzunluğu `a` (≈ 30 mm), biyel kirişin ucuna (merkezden `L/2 = 250 mm`) bağlıysa küçük açıda

`θ = k_s · φ`,  `k_s ≈ a / r_b = 0,15` (r_b = 200 mm referans)

Servo, komutu birinci derece gecikmeyle izler:

`φ' = (φ_c − φ)/τ`,  `τ ≈ 0,05 s` (başlangıç tahmini; kimlik tespitiyle ölçülür)

Gerçek servoda ayrıca hız sınırı (`≈ 300°/s`) ve ölü bant vardır. Model bunları içermez, "sahte ESP32" hız sınırını içerir.

## 4. Aktarım fonksiyonu

`G(s) = X(s)/Φ_c(s) = K / ( s² · (τ·s + 1) )`,  `K = K_b · k_s`

Varsayılan değerlerle (`m = 11,3 g`, `r = 7 mm` (Ø14 çelik bilye), `d = 4 mm`, `k_s = 0,15`, `τ = 0,05 s`):

- `r_eff² = r² − d² = 3,3·10⁻⁵ m²`, `K_b = 9,81/(1 + 0,4·4,9/3,3) = 6,15 m/s²`
- `K = K_b · k_s = 6,15 · 0,15 = 0,923 m/s² / rad = 16,1 mm/s² / derece`

`G(s)` iki integratöre sahiptir (kutuplar `0, 0, −1/τ`): açık çevrimde kararsızdır, top kendiliğinden düşer. Kontrolcü zorunludur. "Birim basamak" yanıtı bu yüzden kapalı çevrimde hedefin ani kaymasıdır, "birim rampa" hedefin sabit hızla kaymasıdır.

## 5. Kontrolcü ve kapalı çevrim

Kontrolcü (ESP32'de, 100 Hz): `u = Kp·e + Ki·∫e − Kd·ẏf` (türev ölçüm üzerinden, `ẏf` birinci derece süzgeçten geçmiş ölçümün türevi, süzgeç zaman sabiti `d_tau`, ±30° kırpmalı). `e` mm, `u` derece, katsayılar `°/mm`, `°·s/mm`. Varsayılanlar (firmware aynısını taşır): `Kp = 0,5`, `Ki = 0`, `Kd = 0,3`, `d_tau = 0,05 s`.

Servo gecikmesi ve süzgeç ihmal edilirse kapalı çevrim ikinci derecedir: `ωn² = K·Kp`, `2·ζ·ωn = K·Kd` (K mm/s²/° birimiyle).

- `ωn = √(16,1·0,5) = 2,84 rad/s`, `ζ = 16,1·0,3/(2·2,84) ≈ 0,85`.
- Servo gecikmesi, türev süzgeci ve 0,5·Ts öteleme gecikmesi dahil açık çevrim `L(s) = (Kp + Kd·s/(d_tau·s+1))·K/(s²(τs+1))·e^(−0,5·Ts·s)`: faz payı varsayılan modelde 43,1°, sahte cihazın gerçek planında (`m = 11,3 g`, `r = 7 mm`, `k_s = 0,14`, `τ = 0,06 s`) 41,3°. Kodda olduğu gibi örneklenmiş çevrim (geri Euler süzgeç, ZOH plant) 41,8° ve 40,1° verir, yani sürekli yaklaşım ≈ 1° iyimserdir. Üst kazanç payı (model) 5,4 (≈ 14,7 dB); `K` (yani `k_s`) 5,4 kata kadar artırılabilir. 14 mm bilyeye geçişte (15 mm'den) `K` %22 büyüdü (k_s 0,12 → 0,15 ağırlıklı); `DEFAULT_GAINS` altı ölçütü yine sağladığı için değişmedi. Doğrulama: `tests/test_pid_tuning.py` bu payları test içinde frekans taramasıyla hesaplar.

**Neden bu ayar (Task 11b, karar R19).** Türev ölçüm gürültüsünü yüksek frekansta `Kd/(d_tau + Ts)` kazancıyla büyütür. İlk ayarda (`Kp = 1`, `Kd = 0,6`, `d_tau = 0,02 s`) bu ≈ 20 °/mm'dir: 0,4 mm sensör gürültüsünde servo komutu ±30° arasında titreşir (kararlı durumda std ≈ 9,6°, tepe ≈ 30°), gerçek servoda dişliyi yıpratır ve topu dengeden çıkarır. Süzgeci büyütüp `Kp`'yi yalnız `0,8`'e indiren ara ayar (`0,8 / 0,4 / 0,15 s`) gürültüyü çözdü ama faz payı ≈ 19°, kazanç payı 2,4 kaldı (kırılgan). Seçim şu altı ölçütü birlikte sağlar (`tests/test_pid_tuning.py`):

1. Sahte cihaz, ref 0, gürültü 0,4 mm, son 10 s: `std(u) ≤ 3°`, `max|u| ≤ 10°` (20 tohumun en kötüsü).
2. Varsayılan modelde 50 mm basamak: aşım ≤ %15, 1 mm bandına yerleşme ≤ 4 s, son hata < 1 mm.
3. Sahte cihazın gerçek planında 50 mm basamak: 6 s sonra |hata| < 10 mm, 15 s sonra < 3 mm.
4. Gürültüsüz, sınır çevrimi yok (son 5 s `u` tepeden tepeye < 1°).
5. Faz payı ≥ 40° (model ve gerçek plant, yukarıdaki çevrim).
6. `k_s` ×0,5 (0,075) ve ×3 (0,45; varsayılan 0,15'e göre): kararlı, 10 s içinde |hata| < 1 mm, aşım ≤ %40; üst kazanç payı ≥ 3.

Ölçülen sonuçlar (varsayılanlarla, 14 mm bilye modeli; `tests/test_pid_tuning.py` ile aynı yöntemle 2026-12-01'de yeniden üretildi):

- Servo komutu (0,4 mm gürültü): std ≈ 2,36°, tepe ≈ 7,3° (tohum 0); 20 tohumun en kötüsü std 2,38°, tepe 9,1°. İlk ayarda std 9,57°, tepe 29,98°.
- Varsayılan modelde 50 mm basamak: aşım %0, yükselme 0,91 s, 1 mm bandına yerleşme 1,84 s.
- Sahte cihazın gerçek planında 50 mm basamak: aşım %0, 6 s sonra |hata| < 0,001 mm (gürültüsüz), 0,4 mm gürültüyle 6 s: ≈ 0,04 mm, 15 s: ≈ 0,18 mm (tek örnek; son 1 s ortalaması 0,03 mm).
- `k_s` dayanıklılığı (model, 50 mm): `k_s = 0,075` aşım %8,2, yerleşme 2,54 s; `k_s = 0,45` aşım %0, yerleşme 2,28 s.
- Gürültüsüz kararlı durumda `u` salınımı ≈ 0 (sınır çevrimi yok).

Seçim yöntemi: `Kp ∈ {0,3 … 1,0}`, `Kd ∈ {0,2 … 0,8}`, `d_tau ∈ {0,02 … 0,10}` taraması. `Kp ≥ 0,6` (`Kd` 0,3 ... 0,8) hiçbir `d_tau` ile altı ölçütü birden sağlamadı: faz payı ≥ 40° küçük `d_tau` ve küçük `Kd`/`Kp` ister, gürültü ölçütü (1) `Kp` ve `Kd/d_tau` büyüdükçe bozulur. Sağlayanlar arasından yuvarlak sayılı, faz payı ve gürültüde birkaç derecelik/yüzdelik marjı olan en küçük `d_tau` seçildi.

Çıkış 50 mm basamakta en çok 25° olur (50 mm hata × 0,5 °/mm), ±30° sınırının altında kalır, yani bu ayarla doyma yoktur. Servo hız sınırı (300°/s) ve ölü bant ise modelde yoktur ve doğrulamada ayrıca yorumlanmalıdır.

### ToF bölgesi modu (SRC,1) ve füzyon (SRC,2): durum gözlemleyici

**Donanım bulgusu (tezgâh, 2026-12-01).** VL53L0X tünelde bilyeyi yalnız ToF ucundaki tampondan ~70 mm'ye kadar görür (ham okuma ≈ 30–100 mm; sahte kalibrasyonla x ≈ [−248, −178] mm); bilye daha uzaktayken 25° koni tünel/ray zeminine çarpar ve ham okuma sabit ≈ 112–118 mm kalır (yanıltıcı, geçerli görünür). Tel teması bilye dururken %100 ve ±1 mm, eğimde/harekette ise sık kopar (2560 örnekte kopmalar 0,5–8 s, geçerli okumalar eşiğe yakın yarı-temas). Mekanik düzeltme yapılmayacak. Sonuç: ana çalışma modu **"ToF bölgesi"**: ToF + gözlemleyici ile bölge içinde kapalı çevrim; tel yalnız füzyonda (SRC,2) ikincil ölçümdür. Eski ToF PID'i (`0,04 / 0 / 0,06`, 55 ms ek gecikme ve σ 2,5 mm altında 3 kat yavaş) bu modda terk edildi.

**Gözlemleyici** (`ballbeam/observer.py`, firmware ikizi `Observer.h`). Durumlar `[x (mm), v (mm/s), φ (derece)]`; φ servonun plantta görülen birinci derece gecikmeli açısıdır, girdisi ±30° kırpılmış, 300°/s hız sınırlı komuttur (hız sınırı gözlemleyicinin içinde yürütülür; her tick'te komut edilen `u` ile, arızada 0, SETUP'ta 60°/s). ZOH ayrık model (`k_s = 0,15`, `τ = 0,06`; `x'' = K_b·k_s·φ`), her 10 ms tahmin. ToF örneği (~30 Hz) ~3 tick gecikmeli kabul edilir: durum vektörü son 3 konumu da taşır (genişletilmiş durum) ve örnek geldiği tick'te `y − x(k−3)` yeniliği sabit kazançla dağıtılır; böylece gecikme telafi edilir (sabit hızda giden bilyede gecikmesiz konuma oturur, `tests/test_tof_observer.py`). Kazançlar **periyodik kararlı durum Kalman** (ToF her 3 tick'te bir) olarak scipy ile çevrimdışı hesaplanır (`tools/design_tof_observer.py`; matris tersi cihazda yok, `ballbeam/observer_gains.py` ve `firmware/src/ObserverGains.h`'a float sabit): ToF σ = 2,5 mm, bozucu (sürtünme/seviye) ivme gürültüsü yoğunluğu 35 mm/s²·√s. Yenilik kapıları: ToF |y − x(k−3)| > 80 mm ise gözlemleyici ölçüme yeniden kurulur (bilye yerleşti/alındı/yerinden oynadı); tel örneği asimetrik kapıdan geçer: ADC yönünde yenilik −8 mm ≤ iw ≤ +50 mm değilse örnek reddedilir (yarı-temas sıçraması; dirençli temas A0'ı yalnız aşağı çeker), 10 ardışık red (`WIRE_REACQUIRE_TICKS`) kalıcı kayma sayılıp tele yeniden kurulur. Geçerli ToF yalnız `tof_mm ≤ 100` (`TOF_VALID_MAX_MM`) ve taze (≤ 150 ms) iken; aksi halde gözlemleyici model + servo girdisiyle tahmin yürütür, 30 tick (300 ms) ölçümsüzlükten sonra (31. tick) `FAULT_NOBALL`. `T` satırındaki `pos_mm = x̂`. Kontrol: `u = Kp(ref − x̂) − Kd·v̂ + Ki∫e` (integratör yalnız |e| ≤ 10 mm; ±30° kırpma, koşullu anti-windup), `TOF_GAINS = (0,2; 0,02; 0,18)`, `FUSION_GAINS = (0,3; 0,02; 0,25)` (derece/mm, derece/(mm/s)).

**Hedef kırpması.** SRC,1'de `REF`/`SIG` çıkışı kalibrasyondan türetilen aralığa kırpılır: bölge = [ToF ucundaki tampon (−248), `tof_k·TOF_VALID_MAX_MM + tof_b`], her uçtan 10 mm içeri, ±(L/2 − 20) ile kesişir (`controller.tof_zone_ref_limits`, firmware `Device.h` ikizi; `K,cfg`'ye alan eklenmedi). Sahte cihaz kalibrasyonunda (`tof_b = −278`) aralık [−230, −188]; tezgâhta tampon ≈ 65 mm okununca tek nokta kalibrasyonu `tof_b = −313` verir, geçerlilik eşiği x ≈ −213'e düşer ve hedef ≤ −223 olur: gerçek bölge ≈ 35 mm genişliğindedir (sahte cihazdaki 70 mm değil), yani aşağıdaki 20 mm basamak ve ±15 mm sinüs sahte bölgeye göredir ve tezgâhta sığmayabilir (aralık yine de hesaplanan sınırda kalır). **Kalibrasyon.** ToF tamponu (x = −248) tek nokta, eğim nominal 1,0: `tof_k = 1`, `tof_b = −248 − tof_mm` (`BumperCalibration(source="tof")` yalnız ToF tarafına yatırır; tel kaynağında da ToF katsayıları yalnız − tampondan alınır; "oturdu" sayılması için okuma pencere içinde olmalı, duvar okuması oturma değildir).

**30 Hz mi 50 Hz mi.** İki seçenek aynı ölçütlerle taranmıştır (σ 2,5 mm / 33 ms ≈ 30 Hz ve σ 3,5 mm / 20 ms ≈ 50 Hz; gözlemleyici 3 / 2 tick gecikme; `Kp ∈ {0,08…0,3}`, `Kd ∈ {0,11…0,22}`, bozucu gürültüsü ∈ {10…60}; faz payı ≥ 40°, kazanç payı ≥ 3, std(u) ≤ 3°): en iyi 50 mm basamak yerleşme süresi 30 Hz'de 1,79 s (std(u) 1,41°, aşım %5,0), 50 Hz'de 1,85 s (std(u) 1,87°, aşım %3,0). Kullanışlı ayar sayısı 32 / 34. Daha kısa bütçedeki gürültü artışı (σ 3,5) daha sık örneklemenin kazancını tam götürüyor; fark yok. **30 Hz (33 ms bütçe) seçildi:** firmware/protokol/sahte cihaz bütçesi, `kTofStaleMs` ve vektörler değişmez.

**Ölçütler ve sonuçlar** (sahte plant `k_s = 0,14`, `τ = 0,06`; ToF σ 2,5 mm, 1 örnek gecikme; `tests/test_tof_observer.py`, `tests/test_tof_tuning.py`):

| Ölçüt | Sınır | Ölçülen (yeni) | Eski ToF PID |
|---|---|---|---|
| Faz payı (gözlemleyici dahil, kaldırılmış periyodik çevrim; gecikme 1 / 3 / 4 tick) | ≥ 40° | 45,0° / 42,4° / 41,0° | 50,4° / 49,0° |
| Kazanç payı (Floquet, plant kazancı ölçekli) | ≥ 3 (gecikme +1 tick: ≥ 2,8) | 3,48 / 3,11 / 2,96 | 13,0 / 13,3 |
| std(u), 20 tohum en kötü, σ 2,0 / 2,5 / 3,0 mm | ≤ 3° | 1,46° / 1,83° / 2,20° | 2,07° / 2,59° / 3,11° |
| Konum std (true x) σ 2,5 mm | — | 0,94 mm | 0,61 mm |
| 50 mm basamak: aşım, ±3 mm yerleşme | ≤ %20, ≤ 5 s | %4,6, 1,61 s | %10,5, 5,84 s |
| 20 mm basamak (ToF bölgesi, −225 → −205): tepe, yerleşme | bölgeden çıkmaz | −203,3 (hedef −205), 1,63 s | — |
| Sinüs ±15 mm, 0,2 Hz (−210 merkez) | bölgeden çıkmaz | y ∈ [−223,5; −196,2] (genlik 13,7), x̂ hatası ≤ 5,5 mm | — |
| Bozucu (3° servo darbesi, 0,2 s) | bölgeden çıkmaz | tepe sapma 4,7 mm, 1,18 s'de ±3 mm | — |
| `k_s` ×0,7…×1,5 ve `τ` 0,04…0,08 (50 mm basamak) | kararlı, aşım ≤ %25 | aşım %3,5–8,0; yerleşme 2–3,6 s (×1,5 ve τ 0,08 köşesi 8,2 s) | — |
| Sınır çevrimi (gürültüsüz) | yok | ptp(u) < 0,1°, ptp(x) < 0,1 mm | — |
| Durağan sürtünme (kalkış 1°, kayma 0,5° servo eşdeğeri) | integratörle kalıcı hata azalır | hata ≈ 0,0 mm (integratörsüz −0,3) | — |

Sinüs izlemesi bant genişliği sınırlıdır (ωc ≈ 2,2 rad/s; 0,2 Hz = 1,26 rad/s): genlik korunur ama faz kayar (rms hata ≈ 10,8 mm); bölgeden kaçmadan döngü kapalı kalır. Seçim gerekçesi: gürültü std(u) ∝ `Kd`/L ve faz payı; `Kp ≥ 0,25` aynı `Kd` ile GM < 3. Küçük integratör (`Ki/Kp = 0,1 rad/s`, faz payına ≈ −3°) yalnız durağan sürtünme kalıntısını siler; sürtünme gerçek donanımda ölçülüp (bilye 8° servo ≈ 1,2° kirişte yuvarlanmadı) ayrıca değerlendirilmelidir, ölü bant telafisi eklenmedi ("abartma").

**Füzyon (SRC,2, ikincil).** Aynı Kalman, iki kanal: ToF (yalnız geçerlilik penceresinde, gecikmeli) + tel (tel teması ve tel kalibrasyonu varken her tick, tasarım σ 0,7 mm). Üç sabit kazanç seti çevrimdışı hesaplanır: yalnız ToF tick'i (= ToF-yalnız kazancı), yalnız tel tick'i, ikisi birden (iki sütun); kovaryans rastgele temas dizisi üzerinde yürütülüp (temas oranı 0,7, ortalama kopma 10 tick) tick türüne göre ortalama kazanç alınır. Süreç gürültüsü ToF'dakinden küçüktür (5): tel güvenilir olduğunda hız tahmini sessizdir. Tel kopmasında gözlemleyici modelle köprüler; eski 5 tick sınırı yerine 30 tick (300 ms). Sim: aralıklı Markov tel teması (`contact_sequence`), tam menzilli ToF'a göre (en iyi durum):

| Temas oranı, ort. kopma | std(x) | std(u) | 50 mm aşım / yerleşme |
|---|---|---|---|
| ToF-yalnız (tam menzil) | 0,89 mm | 1,83° | %3,2 / 1,95 s |
| %30, 100 ms | 0,32 | 0,30 | %1,2 / 1,74 s |
| %50, 300 ms | 0,73 | 0,71 | %2,6 / 1,73 s |
| %70, 100 ms | 0,20 | 0,36 | %1,2 / 1,71 s |
| %95, 20 ms | 0,11 | 0,26 | %0,8 / 1,74 s |
| %100 | 0,10 | 0,27 | %0,8 / 1,75 s |

Köprüleme (50 mm basamak hareketi sırasında tel kopar): 50 / 100 / 200 / 300 ms kopmada en çok |x̂ − x| = 0,19 / 0,23 / 0,31 / 0,37 mm, aşım %0,8 (kopma yokken aynı). Payler: yalnız tel PM 43,4° / GM 3,25; tel + ToF 43,4° / 3,26; tel hiç yokken ToF'a düşüş 41,7° / 2,63 (testte ≥ 2,5). Tel örnekleri arası sapma (ToF kalibrasyonu ile tel kalibrasyonu arası ofset) ayrıca modellenmedi; kapı ve yeniden kurma bu ofseti (>15 mm) yakalar, küçük ofset x̂'te 1–2 mm sıçrama yapabilir.

## 6. Sensör modeli

Direnç teli iki ucundan `V_ref` ile beslenir, bilye iletken rayı tele köprüler, ray gerilimi `V_x = V_ref · (x + L/2)/L` olur (gerilim bölücü, bilye temas direnci ihmal). Ölçüm `y = x + n`, `n` gürültü. Çözünürlük: 12 bit ADC ≈ 0,12 mm/LSB (gürültüyle pratikte ~1 mm), 16 bit ADS1115 ≈ 0,0076 mm/LSB. Sensör doğrusallığı kalibrasyonla (polinom) düzeltilir (Task 14).

## 7. Parametreler

| Parametre | Varsayılan | Nasıl ölçülür |
|---|---|---|
| `m` (kütle) | 11,3 g | tartı (modelde sadeleşir) |
| `r` (bilye yarıçapı) | 7 mm | kumpas |
| `d` (ray yarı aralığı) | 4 mm | kumpas, rayların iç mesafesi ve bilye ile temas geometrisi |
| `L` (kiriş boyu) | 0,5 m | cetvel |
| `k_s` | 0,15 | geometri (r_b = 200 mm); kimlik tespitiyle (Task 15) ölçülür |
| `τ` | 0,05 s | kimlik tespitiyle (Task 15) |

Doğrudan ölçülen: `m, r, d, L`. Deneyle bulunan: `k_s`, `τ` (en küçük kareler, `ANG` basamak deneyi). Sürtünme (viskoz ve Coulomb) ve servo ölü bandı ilk modelde yoktur, doğrulamada fark nedeni olarak değerlendirilir.

## 8. Doğrulama prosedürü (rapor için)

1. **Kimlik tespiti:** kirişi açık çevrimde küçük sabit açılara (`ANG ±3°`) getir, topun konumunu kaydet, `fit_plant` ile `k_s` ve `τ`'yu bul.
2. **Doğrulama seti (kimlik tespitinde kullanılmamış):** kapalı çevrim basamak, rampa, sinüs. Aynı giriş hem modele hem gerçek sisteme verilir.
3. **Karşılaştırma:** aşım, yükselme, yerleşme süresi ve kalıcı hata farkları (`compare_metrics`). Fark modelin değerinin %20'sinden büyükse model bir tur iyileştirilir (sürtünme, servo hız sınırı, sensör gecikmesi) ve tekrar doğrulanır.
4. Sonuç, iyi de olsa kötü de olsa raporlanır; sabitler deneme-yanılmayla uydurulmaz.

## 9. Varsayımlar ve sınırlar

Küçük açı (|θ| < ~10°), kaymadan yuvarlanma, sürtünme yok, servo birinci derece, gecikmesiz sensör, sabit ray geometrisi. Bilye rayın ucuna çarptığında model geçerli değildir (kontrolcü güvenliği servo'yu sıfıra çeker).

GUI SRC,2'de `DEFAULT_GAINS` (0,5 / 0 / 0,3) gönderir (`FUSION_GAINS` yalnız kazanç kutusuna elle yazılırsa kullanılır): bu kazançlarla füzyon gözlemleyicisinde yalnız tel PM 38,9° / GM 2,77, tel + ToF 38,9° / 2,78, yalnız ToF 36,8° / 2,28 (kararlı ama ölçütlerin altında; test: `test_fusion_observer_with_gui_default_gains_in_src2_margin_report`). Tel kopmaları tezgâhta 0,5–8 s sürdüğünden (köprü 300 ms) SRC,2 gerçek harekette `FAULT_NOBALL` verir; ikincil mod olarak bırakıldı.
