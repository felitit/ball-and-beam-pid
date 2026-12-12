# Ball and Beam seri protokolü

Sürüm 2 (2026-12-01): servo kurulum modu (`SETUP`), trim, kalıcı kalibrasyon (NVS), `K,` satırları. "(v2)" ile işaretli.
Sürüm 2.1 (2026-12-01): ana sensör seçimi `SRC` (tel / ToF; ToF modu ADS1115 yokken geçici çözüm ve Plan B). "(v2.1)" ile işaretli.
Sürüm 2.2 (2026-12-01): füzyon kestirimi (`SRC,2`: ToF + aralıklı tel, Kalman) ve eşzamanlı kayıt satırı `F,` (`LOG`). "(v2.2)" ile işaretli.
Sürüm 2.3 (2026-12-02): PID tolerans bandı (ölü bölge) komutu `TOL`. "(v2.3)" ile işaretli.
Sürüm 2.4 (2026-12-02): `SLEW` (servo hız sınırı) ve `ULIM` (RUN PID çıkış sınırı) komutları. "(v2.4)" ile işaretli.
Not (2026-12-03): kestirim zinciri tezgâh sonucuna göre a2f72a2 davranışına döndürüldü (tel uzlaşısı 2 örnek / 25 mm, yeniden kurulma 10 red ya da ustte tutarli uzlaşı, kuru tick sayacı sıfırlar, UpperFilter eski yedek yolu, tel aralık payı 15 mm).
Sürüm 2.5 (2026-12-02): `SRC,2` ölçümsüz köprüsü 30 → 100 tick, temas uyandırma yalnız yavaş bilyede (`dry >= 20`, `|v̂| < 30 mm/s`), asimetrik tel yenilik kapısı (+15 / −5 mm). Yeni komut yok; satır biçimleri aynı. "(v2.5)" ile işaretli.

Bu belge ESP32 yazılımı (C++) ile PC uygulaması (`ballbeam/protocol.py`) arasındaki
tek kaynaktır. Uygulama `ballbeam.protocol` modülünde bu belgeyi birebir uygular.

## Fiziksel katman ve genel kurallar

| Özellik | Değer |
|---|---|
| Bağlantı | USB seri (CDC/UART köprüsü) |
| Hız | 230400 baud, 8N1, akış kontrolü yok |
| Telemetri hızı | 100 Hz (10 ms'de bir `T,` veya `R,` satırı) |
| Karakter kümesi | ASCII, satır sonu `\n` (alıcı `\r\n` de kabul eder) |
| Maksimum satır uzunluğu | 200 karakter (satır sonu hariç) |
| Alan ayırıcı | `,` (boşluk yok) |
| Sayı biçimi | ondalık; `1`, `-3.2`, `1e-3`, `+.5` geçerli. `nan`, `inf`, `0x..`, `1_0`, boşluk geçersiz |

Birimler: konum **mm** (kiriş merkezinden ölçülür; işaret kirişin iki yönünü ayırır),
açı/kontrol çıkışı **derece**, zaman **ms**.

Satır sonu: gönderen her satırı tek bir `\n` ile bitirir. Alıcı sondaki bir `\r\n`
veya `\n` kaldırır, daha fazlasını kaldırmaz.

## Aşağı akış: cihaz -> PC

| Satır | Biçim | Alanlar |
|---|---|---|
| Telemetri | `T,<t_ms>,<ref_mm>,<pos_mm>,<u_deg>,<state>` | tam 6 alan |
| Ham örnek | `R,<t_ms>,<adc>` | tam 3 alan |
| Onay | `A,<cmd>` | tam 2 alan |
| Hata | `E,<reason>` | tam 2 alan |
| Füzyon kaydı (v2.2) | `F,<t_ms>,<adc>,<tof_mm>,<x_hat>,<v_hat>,<u_deg>,<used>` | tam 8 alan; `LOG,1` iken her yeni ToF örneğinde |
| Durum/ayar (v2) | `K,stat,<t_ms>,<ads_ok>,<tof_ok>,<cal_ok>,<tof_mm>,<drops>,<mismatch>` | tam 9 alan, 10 Hz |
| Durum/ayar (v2.1) | `K,cfg,<trim_us>,<dir>,<cal_ok>,<tel_k>,<tel_b>,<tof_k>,<tof_b>,<saved>,<src>` | tam 11 alan, `CFG` yanıtı |

Alanlar:

- `t_ms`: işaretsiz tamsayı, cihazın **açılışından (boot) beri geçen ms**.
  Aralık 0..4294967295 (uint32); ~49.7 gün sonra başa sarar. Bu aralığın dışındaki
  değer içeren satır bozuk sayılır (`parse_line` -> `None`). `t_ms`'nin azalması cihazın
  yeniden başladığı (reset) veya sardığı anlamına gelir; PC bunu yeni oturum olarak ele almalıdır.
- `ref_mm`: o anda kullanılan hedef konum (mm), sonlu ondalık.
- `pos_mm`: ölçülen top konumu (mm), sonlu ondalık.
- `u_deg`: **komut edilen** servo açısı (derece), sonlu ondalık: PID çıkışı (±30° kırpmadan sonra)
  veya `ANG` değeri; `IDLE`'da ve ilk arıza tick'inden itibaren her arızada 0. Telemetride her
  zaman **±30° içindedir** (servo sınırı); `ANG` komutu ise yalnızca ±20° kabul eder. Servonun
  hız sınırından geçen gerçek açı plantın/donanımın iç işidir ve raporlanmaz.
- `state`: `STATES` içinden biri.
- `adc`: ham ADC sayımı, tamsayı 0..65535 (12 bit dahili veya 16 bit harici ADC ikisi de sığar).
- `cmd`: onaylanan komutun adı (`REF`, `PING`, ...). Yalnızca `[A-Za-z0-9_]+`.
- `reason`: hata nedeni. Yalnızca `[A-Za-z0-9_]+`.

### Durumlar (`state`)

| Değer | Anlam |
|---|---|
| `IDLE` | Boşta; kontrol kapalı, kiriş yatay |
| `RUN` | Kapalı çevrim kontrol çalışıyor |
| `OPEN` | Açık çevrim; `ANG` ile verilen açı uygulanıyor |
| `FAULT_END` | Top kirişin ucuna ulaştı (hata); servo 0°'ye gider (kiriş yatay), `u_deg` = 0 (ilk arıza tick'inden itibaren) |
| `FAULT_NOBALL` | Top algılanmıyor (hata); servo 0°'ye gider (kiriş yatay), `u_deg` = 0 (ilk arıza tick'inden itibaren) |
| `SETUP` | (v2) Servo kurulum/kalibrasyon modu: `SRV` açısı uygulanır; **arıza değerlendirilmez**, kalibrasyon gerekmez, sensör takılı olmasa da çalışır; servo hız sınırı 60°/s |

### Hata nedenleri (`E,<reason>`)

| `reason` | Ne zaman |
|---|---|
| `unknown` | Bilinmeyen komut adı; ayrıştırılamayan, boş, 200 karakterden uzun veya ASCII olmayan satır (komut adı tanınsa bile) |
| `bad_args` | Tanınan komutta yanlış argüman sayısı/türü, sonlu olmayan sayı, negatif kazanç, geçersiz `SIG` adı/parametresi |
| `range` | Değer izin verilen aralığın dışında (örn. `ANG` ±20° dışında) |
| `no_cal` | (v2) `RUN` geldi ama geçerli kalibrasyon yok (NVS boş/bozuk ve `CAL` verilmemiş); durum değişmez |
| `busy` | (v2) `TRIM`/`SDIR`/`CAL`/`SAVE` yalnız `IDLE` ya da `SETUP` modunda kabul edilir |
| `store` | (v2) `SAVE` sırasında kalıcı belleğe yazılamadı ya da geri okuma tutmadı |

Hatalı bir komutta cihaz **hiçbir durumu değiştirmez**, yalnızca `E,<reason>` yollar.

### Ham mod

`RAW,1` komutundan sonra cihaz `T,` satırları yerine `R,<t_ms>,<adc>` satırları yollar
(yine 100 Hz); `RAW,0` ile `T,` satırlarına geri dönülür. Ham modda kontrol çıkışı
değişmez, yalnızca raporlanan satır türü değişir. `A,`/`E,` satırları her modda yollanır.

## Yukarı akış: PC -> cihaz

Her komut tek satırdır, `\n` ile biter. Başarılı komuta cihaz `A,<cmd>` ile yanıt verir
(`<cmd>` komut adının aynısı), başarısızına `E,<reason>`. Komut adları büyük harftir.

| Komut | Biçim | Anlam |
|---|---|---|
| `REF` | `REF,<mm>` | Hedef konumu ayarlar (mm, kiriş merkezinden) |
| `SIG` | `SIG,<name>,<amp_mm>,<param>,<offset_mm>` | Referans sinyali üretecini ayarlar |
| `GAIN` | `GAIN,<kp>,<ki>,<kd>` | PID kazançlarını ayarlar (negatif olamaz) |
| `RUN` | `RUN` | Kapalı çevrim kontrolü başlatır (durum `RUN`) |
| `STOP` | `STOP` | Kontrolü durdurur, kirişi yataya getirir (durum `IDLE`) |
| `ANG` | `ANG,<deg>` | Açık çevrim açı (derece, **±20°**), durum `OPEN` |
| `RAW` | `RAW,<0\|1>` | 1: ham `R,` satırları, 0: normal `T,` satırları |
| `PING` | `PING` | Bağlantı denemesi; cihaz `A,PING` yanıtlar |
| `SRV` | `SRV,<deg>` | (v2) Kurulum modu, mutlak servo açısı (derece, **±30°**), durum `SETUP` (çıkış `STOP`) |
| `TRIM` | `TRIM,<us>` | (v2) Orta nokta ince ayarı (µs, **±100**); 0° = 1500 µs + trim |
| `SDIR` | `SDIR,<1\|-1>` | (v2) Servo yönü: 1 normal, -1 ters (T10 başarısızsa) |
| `CAL` | `CAL,<tel_k>,<tel_b>,<tof_k>,<tof_b>` | (v2) Doğrusal kalibrasyon: konum_mm = tel_k·adc + tel_b; ToF konum_mm = tof_k·tof_mm + tof_b |
| `SAVE` | `SAVE` | (v2) Trim, yön ve kalibrasyonu kalıcı belleğe (NVS) yazar |
| `CFG` | `CFG` | (v2) Ayarları sorar: önce `K,cfg,...`, sonra `A,CFG` |
| `SRC` | `SRC,<0\|1\|2>` | (v2.1) Ana konum kaynağı: 0 tel (varsayılan), 1 ToF, (v2.2) 2 füzyon. Yalnız `IDLE`/`SETUP` (yoksa `busy`); `SAVE` ile kalıcı |
| `LOG` | `LOG,<0\|1>` | (v2.2) 1: `F,` kayıt satırlarını aç, 0: kapat (her modda kabul) |
| `TOL` | `TOL,<mm>` | (v2.3) PID tolerans bandı, mm (0..100; varsayılan 15, açılışta her zaman 15, NVS'e yazılmaz; her modda kabul). Yanıt `A,TOL` |
| `SLEW` | `SLEW,<deg_s>` | (v2.4) `RUN`/`OPEN` servo hız sınırı, °/s (10..300; varsayılan 120, açılışta her zaman 120, NVS'e yazılmaz; her modda kabul). `SETUP` hızı (60°/s) etkilenmez. Gözlemleyici ilerletmesi aynı değeri kullanır. Yanıt `A,SLEW` |
| `ULIM` | `ULIM,<deg>` | (v2.4) `RUN`'daki PID çıkış sınırı, ° (1..30; varsayılan 30, açılışta her zaman 30, NVS'e yazılmaz; her modda kabul). `ANG` (±20) ve `SRV` (±30) etkilenmez. Yanıt `A,ULIM` |

Komut argümanları:

- Sayısal argümanlar sonlu olmalıdır (`nan`/`inf` yasak). PC tamsayıyı `str`, ondalığı
  Python `repr` ile yazar (`1.0` -> `1.0`, `10` -> `10`); cihaz ikisini de kabul etmelidir.
- `SIG` içindeki `<name>` küçük harf/rakam/alt çizgi (`[a-z0-9_]+`), örn. `step`, `ramp`,
  `sine`, `square`. Virgül, boşluk, satır sonu içeremez.
- `SIG` parametreleri: `amp_mm` genlik (mm), `offset_mm` ortalama/ofset (mm).
  `param`: `ramp` için eğim (mm/s), `sine` ve `square` için frekans (Hz);
  `step` için **yok sayılır** (yine de gönderilmelidir, alan sayısı sabittir).
- `GAIN` ile `kp`, `ki`, `kd` >= 0 olmalıdır, aksi halde `E,bad_args`.
- `ANG` değeri [-20, 20] içindeyse durum `OPEN` olur (çıkış `STOP` ile); dışındaysa `E,range` ve durum **değişmez**.
- `RAW` argümanı yalnızca `0` veya `1`; başka sayısal değer `E,range`, sayı olmayan veya eksik/fazla argüman `E,bad_args`.

- (v2) `SRV`: [-30, 30] dışı `E,range`. Fiziksel açı (yön·açı + trim karşılığı) yine ±30°'ye kırpılır.
- (v2) `TRIM`: [-100, 100] µs dışı `E,range`. Değişiklik servo hız sınırıyla uygulanır (sıçrama yok).
- (v2) `SDIR`: yalnız `1` ya da `-1`; başka sayı `E,range`.
- (v2) `CAL`: dört sonlu sayı. (v2.1) `tel_k = tel_b = 0` "tel kalibrasyonu yok" demektir; aksi halde `|tel_k|` 0,001..1 mm/sayım aralığında olmalı, aksi `E,range`. İkisi birden yok (dört sıfır) `E,range`.
  `tof_k = tof_b = 0` "ToF kalibrasyonu yok" demektir (ToF yalnız ham okunur, köprü/makullük kapalı);
  aksi halde `|tof_k|` 0,5..2 olmalı. Kabul edilen kalibrasyon hemen geçerli olur (RAM); kalıcı olması için `SAVE`.
- (v2.1) `SRC`: yalnız `0`, `1` ya da (v2.2) `2`; başka sayı `E,range`.
- (v2.2) `LOG`: yalnız `0` ya da `1`; başka sayı `E,range`. Denetim sırası `bad_args` -> `range` -> `busy` (`TRIM` gibi). `SRC` kaynak kalibrasyonu olmasa da kabul edilir (`RUN` sonra `E,no_cal` verir).

- (v2.3) `TOL`: bir sayı, 0..100 mm (uçlar dahil); aralık dışı `E,range`, ayrıştırılamayan ya da yanlış sayıda argüman `E,bad_args` (hatada bant değişmez). `K,cfg` alanları değişmedi.

- (v2.4) `SLEW` bir sayı, 10..300 °/s (uçlar dahil); `ULIM` bir sayı, 1..30 ° (uçlar dahil). Aralık dışı `E,range`, ayrıştırılamayan ya da yanlış sayıda argüman `E,bad_args`; hatada değer değişmez. `K,cfg` alanları değişmedi.
  Gerekçe (tezgâh 2026-12-02): servo hızlanınca bilye sekiyor, tel ölçümü bozuluyor; benzetimde 40°/s ve ±10° ile ±15 mm bantta kalma ~%84 (120°/s, ±30° ile aynı başarı), servo çok daha yumuşak.

Tolerans bandı (v2.3): hata e = ref - konum, bant b = `TOL`. `|e| <= b` iken orantı katkısı 0 ve integratör o tick'te birikmez
(donar, sıfırlanmaz). `|e| > b` iken orantı ve integratör `e_eff = e - işaret(e)·b` ile çalışır (bant kenarında süreklilik, ani sıçrama yok).
Türev/hız terimi (`-Kd·dy/dt` ya da gözlemleyicili modda `-Kd·v̂`) bant içinde de aynen çalışır (fren). Gözlemleyicili modda
(`SRC,1`/`SRC,2`) integratörün `|e| <= 10 mm` penceresi `e_eff` üzerinden uygulanır (`|e_eff| <= 10`). `TOL,0` bantsız eski davranıştır.
Gerekçe: hedefin ±15 mm içi başarıdır; bant içinde sert servo hareketi bilyeyi sektirip tel temasını koparıyordu (kullanıcı kararı 2026-12-02).

### Durum/ayar satırları (`K,`, v2)

- `K,stat` her 10 tick'te bir (10 Hz), `T,`/`R,` satırına ek olarak, her modda yollanır:
  `ads_ok`, `tof_ok` 0/1 (cihaz I2C adresinde yanıt veriyor mu: ADS1115 0x48, VL53L0X 0x29);
  `cal_ok` 0/1; `tof_mm` son geçerli ToF okuması (tamsayı mm, sensör yüzünden bilye yüzeyine) ya da `-1`;
  `drops` açılıştan beri tel temas kopması **olay** sayısı (geçerli → geçersiz geçişi, uint32);
  `mismatch` 0/1 (tel ve ToF konumları ikisi de geçerli ve kalibreliyken farkı > 30 mm).
- `K,cfg` yalnız `CFG` yanıtıdır: `trim_us` ondalık, `dir` 1/-1, `cal_ok` 0/1, dört katsayı ondalık,
  `saved` 0/1 (RAM'deki ayarlar kalıcı bellektekiyle aynı mı), (v2.1) `src` 0/1. `cal_ok` hem `K,stat` hem `K,cfg`'de **etkin kaynağın** kalibrasyonu var mı demektir (`src = 0`: `tel_k, tel_b` sıfır değil; `src = 1`: ToF katsayıları sıfır değil).
- PC tarafı `K,` satırlarını sıkı ayrıştırır (alan sayısı, sayı biçimi); bozuksa `None`.

### Kalıcı ayarlar (NVS, v2)

Kayıt: sihirli sayı + sürüm + trim (µs) + yön + kalibrasyon (4 katsayı, geçerlilik) + (v2.1, sürüm 2) `src` + CRC32. Sürüm 1 kaydı okunursa **geçerli** yüklenir (`src = 0`): kullanıcının kayıtlı trim/kalibrasyonu kaybolmaz. Açılışta okunur.
Kayıt yok, sürüm tutmuyor ya da CRC bozuksa: trim 0, yön 1, **kalibrasyon yok** (`cal_ok = 0`): `RUN`
reddedilir (`E,no_cal`), `SETUP`/`OPEN`/`IDLE` çalışır. PC aynı içeriği tarihli JSON olarak `data/calibration/` altında tutar.

### Bağlantı kopması

Cihaz PC sessiz kalsa da **son referansı tutmaya devam eder** (kontrol döngüsü
kendi başına çalışır, `T,` satırları akmaya devam eder). Zaman aşımı nedeniyle kendiliğinden
durmaz; durdurmak için `STOP` gerekir.

## Ayrıştırma kuralları (PC tarafı, sıkı)

`parse_line(line)` aşağıdaki durumların **hepsinde** `None` döner (asla istisna fırlatmaz):

- Boş satır (satır sonu soyulduktan sonra) veya 200 karakterden uzun satır.
- Bilinmeyen satır türü (ilk alan `T`, `R`, `A`, `E`, `K` dışında; `K` için ikinci alan `stat` ya da `cfg`).
- Alan sayısı tam eşleşmiyor (`T`: 6, `R`: 3, `A`/`E`: 2, (v2) `K,stat`: 9, (v2.1) `K,cfg`: 11, (v2.2) `F`: 8); fazla alan da reddedilir.
- Sayı biçimi geçersiz, `nan`/`inf` veya taşma (örn. `1e999`) sonucu sonlu olmayan değer.
- `t_ms` negatif, 4294967295'ten büyük veya tamsayı değil; `adc` tamsayı değil veya 0..65535 dışında.
- `state` bilinmeyen (büyük/küçük harf duyarlı).
- `cmd`/`reason` boş veya `[A-Za-z0-9_]+` dışında karakter içeriyor.
- (v2) `K` satırlarında bayraklar yalnız `0`/`1` (`01`, `true`, `2` geçersiz); `tof_mm` tamsayı ≥ 0 ya da `-1` (PC'de `None`); `drops` uint32; `dir` yalnız `1`/`-1`.

Firmware ayrıştırıcısı da aynı kuralları (satır uzunluğu sınırı, sıkı alan sayısı, sonlu sayı)
uygulamalıdır. Yanıt: ayrıştırılamayan, boş, 200 karakterden uzun, ASCII olmayan veya bilinmeyen
komutlu satır `E,unknown` (örn. `REF,` + 300 hane, `REF,5é`); komut adı tanınıp argüman sayısı/türü
yanlışsa, sayı sonlu değilse veya kazanç negatifse `E,bad_args`.

## Örnek oturum

```
PC  -> PING
ESP <- A,PING
PC  -> GAIN,0.5,0.0,0.3
ESP <- A,GAIN
PC  -> SIG,step,20.0,0.0,0.0
ESP <- A,SIG
PC  -> RUN
ESP <- A,RUN
ESP <- T,1200,50.0,48.7,-3.2,RUN
ESP <- T,1210,50.0,48.9,-3.1,RUN
PC  -> ANG,25
ESP <- E,range
PC  -> RAW,1
ESP <- A,RAW
ESP <- R,1230,2048
```

## Cihaz durum makinesi

Sahte ESP32 (`ballbeam/fake_esp32.py`) bu davranışın referans uygulamasıdır; gerçek yazılım aynısını yapmalıdır.

- **Açılış:** durum `IDLE`, `u=0`, `ref=0`, (v2) trim/yön/kalibrasyon NVS'ten, kazançlar `DEFAULT_GAINS` (0.5, 0.0, 0.3), türev süzgeci `d_tau` = 0.05 s. `T,`/`R,` satırları her durumda her 10 ms'de akar.
- **İstenen mod:** `RUN` -> `RUN`, `ANG` -> `OPEN`. `STOP` -> `IDLE` (`u=0`, PID sıfırlanır, etkin sinyal iptal, arızalar temizlenir; statik `ref` ve kazançlar korunur). `RUN`'a `RUN` dışı bir moddan geçerken PID sıfırlanır. Reddedilen komut durumu değiştirmez.
- **`REF`:** etkin sinyali iptal eder, statik referansı ±(L/2·1000 − 20) mm'ye sınırlayarak ayarlar. **`SIG`:** sinyali komutun işlendiği tick'ten başlatır; geçersiz ad/parametre (`ValueError`), yanlış alan sayısı veya sonlu olmayan sayı `E,bad_args`.
- **Arızalar** yalnızca istenen mod `RUN` veya `OPEN` iken geçerlidir. `FAULT_END`: |pos| > L/2·1000 − 10 mm = 240 mm (|pos| < L/2·1000 − 20 mm = 230 mm olunca temizlenir, histerezis 10 mm = 2× konum gürültüsü p-p; ardışık-tick debounce yok, mandal tek okumada kurulur). Gerekçe: tampon yüzü ±255, bilye merkezi en çok 248,0 mm (14 mm bilye, v2), gürültü p-p 5 mm (±2,5) ⇒ tamponda en düşük okuma 245,5 > 240 (5,5 mm pay, her zaman tetikler); hedef sınırı ±230 tetik eşiğinden 10 mm uzak. `FAULT_NOBALL`: geçerli okuma yok ve (v2) köprü süresi doldu (okuma dönünce temizlenir; telemetride `pos_mm` son geçerli ölçümdür, ham modda `adc=0`).
- **Arızada:** bildirilen durum arızadır, `u_deg=0`, servo 0°'ye hız sınırıyla gider, PID çalışmaz. Arıza koşulu **10 ardışık tick** yokken (10. tick dahil) durum istenen moda döner ve PID sıfırlanır (integratör temizlenir).
- **Uçtan kurtarma (2026-12-02):** `RUN` istenmişken `FAULT_END`'de u = 0 değil, kirişi merkeze doğru eğen −sign(konum)·min(15°, ULIM) uygulanır (`kEndRecoverDeg` / fake `END_RECOVER_DEG`); bilye tampondan ayrılınca normal kontrol döner. `OPEN`'da ve `FAULT_NOBALL`'da u = 0 kalır. Gerekçe: bilye uca dayanınca sistem sonsuza dek bekliyordu.
- **RUN çıkış süzgeci (2026-12-02):** `RUN`'da PID çıkışı birinci derece alçak geçiren süzgeçten (τ = 0,05 s; `kUFilterTauS` / `controller.U_FILTER_TAU_S`) geçer; arızada u yine ilk tick'ten 0, süzgeç son çıkıştan sürer. Gerekçe: sert yön değişiminde bilye sekiyor, tel teması kopuyordu. Telemetri `u` süzgeçli değerdir.
- **`u_deg`** telemetride komut edilen açıdır (±30° kırpmadan sonra, servo hız sınırından önce); arızada ilk tick'ten itibaren 0. Servo hız sınırı (120°/s; 2026-12-02'ye dek 300) yalnızca plantın gördüğü gerçek açıyı etkiler; bu açı iç değerdir, raporlanmaz.
- **`RAW,1`:** yalnızca satır türü değişir; kontrol döngüsü ve arızalar aynen sürer. (v2) `adc = round(32768 + 28,03·(x_mm + 250))` (ADS1115 + 500 mm tel modeli, ölçüm gürültüsü sayımda), 0..65535'e sınırlı, konumla monoton; top yoksa ya da tel teması kopukken `0`.
- **(v2) `SETUP`:** `SRV` ile girilir, `STOP` ile çıkılır. Arıza değerlendirilmez (sensörsüz çalışır; tampon kalibrasyonunda bilye ±248 mm'de durur ve `FAULT_END` tetiklenmemelidir). `u_deg` = `SRV` açısı; servo 60°/s ile yaklaşır. `pos_mm` kalibrasyon varsa hesaplanır, yoksa 0. `RUN`/`ANG` ile çıkılırsa ilgili moda geçilir.
- **(v2) Konum:** `pos_mm = tel_k·adc + tel_b` (adc protokol sayımı, 0..65535). Kalibrasyon yoksa `pos_mm` = 0 (geçerlilik yine tel temasından).
- **Sürtünme telafisi (2026-12-03, yeni komut yok):** yalnız `SRC,2`, `RUN`, arıza yokken: çıkış süzgecinden sonra, uyandırma kare dalgasından önce servoya giden açı `u = clamp(u_lin + 6·tanh(u_lin/2), ±ULIM)` olur (`kFrictionCompDeg` = 6, `kFrictionWidthDeg` = 2 / fake `FRICTION_COMP_DEG`, `FRICTION_WIDTH_DEG`); `u_lin` süzgeç çıkışıdır ve süzgeç durumunda saklanır. Telemetri `T,` `u` telafili açıdır; gözlemleyici yalnız `u_lin` (+ uyandırma) görür, telafi açısı sahte ivme üretmez. `SRC,0/1`, `FAULT_END` kurtarması, `FAULT_NOBALL`, `OPEN`, `SETUP` etkilenmez. Gerekçe: MG996R ölü bandı + ~6° ray sürtünmesi küçük çıkışı (±0,5..1,5°) yenemiyor, bilye merkezde uyuyup kaçıyordu. Test bayrağı: `Device::setFrictionComp` / `FakeESP32(friction_comp=)` (üretimde açık).
- **(v2.2) Füzyon modu (`SRC,2`):** konum/hız durum gözlemleyiciden (Kalman, durumlar x, v, φ; servo komutu girdi) gelir; her ToF örneği ölçüm güncellemesi yapar; tel teması geçerli ve tel kalibrasyonu varken tel ölçümü (çok daha düşük gürültü varyansıyla) ikinci ölçüm olarak her tick girer. `pos_mm` = x̂. `cal_ok` = ToF ya da tel kalibrasyonu var (biri yeter; tezgâh 2026-12-02: ToF bilyeyi görmediğinde yalnız tel + gözlemleyici). Gözlemleyici SRC,1'dekiyle aynıdır, tel kanalı eklenir: ToF yalnız geçerlilik penceresinde (`tof_mm <= 100`) ölçüm olur; tel örneği (v2.5) **asimetrik kapıdan** geçer: yenilik `iw = tel − x̂` için kabul −8 mm ≤ iw ≤ +50 mm, dışı reddedilir (yarı temas sıçraması; dirençli temas A0'ı yalnız aşağı çektiği için aşağı yön dar: −8 mm'den fazla çöken bozuk örnekler v̂'ı bozuyordu; yukarı yön geniş, çünkü gerçek hızlı hareketin yeniliği büyük olabilir (2026-12-03 kaydı `run_diag.csv` üzerinde benzetimle seçildi, medyan takip hatası 265 → 26,8 mm); kapı **ADC yönünde** uygulanır: `tel_k < 0` ise `iw = x̂ − tel` (düşük ADC = aşağı; uzlaşı da ADC yönünde en yüksek 2 örnek, "üstte" = ADC yönünde, yani mm'de `yc < x̂ − 50`), `kWireGateMm = 50`, `kWireGateDownMm = 8`; 10 ardışık red kalıcı kayma sayılır ve gözlemleyici tele yeniden kurulur, ama yalnız **uzlaşıyla**: son 15 tel örneğinden (`kWireHist`; en çok 50 tick = 500 ms içindekiler) en büyük 2'sinin yayılımı ≤ 25 mm ise medyanlarına; ilk kurulma da aynı kuralla; dirençli temas okumayı yalnız aşağı çektiği için uzlaşı tahminin +50 mm'den fazla **üstündeyse** 10 red beklenmeden hemen kurulur; tezgâh 2026-12-02: dirençli temas örnekleri ±250 mm'ye saçılır, tek örneğe kurulmak sahte konum/sıçrama verdi); tel ve ToF yokken gözlemleyici model + servo girdisiyle tahmin yürütür. Arıza: ToF da tel de geçersizse (kopma/pencere dışı) **(v2.5) 100 tick (1,0 s; `kBridgeFusionTicks` / fake `BRIDGE_FUSION_TICKS`)** boyunca gözlemleyici tahmin yürütür, geçersiz tick n = 101 `FAULT_NOBALL` olur (gözlemleyici sıfırlanır; tezgâh 2026-12-02: yuvarlanırken kuru temas koşulları 42-66 tick sürüyor, 30 tick'te kontrol bırakılıyordu; `SRC,1` köprüsü 30 tick kalır); `REF` sınırı ±(L/2 − 20) (bölge kırpması yok). **Temas uyandırma:** `RUN` istenmişken (`FAULT_NOBALL` dahil, `FAULT_END` hariç) tel (v2.5) **en az 20 ardışık tick** temassızsa **ve** bilye neredeyse duruyorsa (gözlemleyici kurulmamış ya da |v̂| < 30 mm/s; `kWakeAfterTicks` = 20, `kWakeMaxSpeedMmS` = 30) servo komutuna ±1° kare dalga eklenir (dry = 20'den başlayarak 10 tick'te bir yön değişir; telemetri `u` bunu içerir), temas gelince hemen kalkar (tezgâh 2026-12-02: 11 g bilye durunca µA ölçüm akımında kuru temas; titreşim teması geri getirdi). `F,` satırı: `adc` (tel teması yoksa 0), `tof_mm` (yoksa -1), x̂ (mm), v̂ (mm/s), `u_deg`, `used` = bu tick'te kestirime giren ölçümler bit maskesi (1 ToF, 2 tel).
- **(v2.1, v2.2) ToF modu (`SRC,1`) = ToF bölgesi modu:** VL53L0X tünelde yalnız ToF ucundaki tampondan ~70 mm'ye kadar bilyeyi görür; daha uzakta tünel zeminini (~112-118 mm, sabit) okur. Bu yüzden ham okuma `tof_mm <= 100` (`TOF_VALID_MAX_MM`) ve taze (≤ 150 ms) ise **geçerli**, aksi halde **geçersiz** sayılır (ölçüm olarak kullanılmaz). Konum durum gözlemleyiciden (Kalman; durumlar x, v, φ; girdi servo komutu, servo hız sınırı dahil) gelir: her yeni ToF örneği (~30 Hz, ölçüm ~3 tick gecikmeli kabul edilir) düzeltme yapar, aralarda ve geçersizlikte model tahmin yürütür. `pos_mm` = x̂ ve PID `u = Kp(ref − x̂) − Kd·v̂ + Ki∫e` (integratör yalnız |e| ≤ 10 mm). **Hedef bölgesi (v2.2):** bölge = [ToF ucundaki tampon (x = −248), `tof_k·100 + tof_b`] (geçerlilik eşiğinin konum karşılığı; sahte cihaz kalibrasyonunda x ∈ [−248, −178], tezgâhta tampon ≈ 65 mm okununca x ≈ −213'e kadar); `REF`/`SIG` çıkışı bu modda her iki uçtan 10 mm içeri ve ±(L/2 − 20) ile kesişen aralığa kırpılır (cihaz her tick'te kalibrasyondan hesaplar; `T` satırındaki `ref` kırpılmış değerdir; bölge bundan dar çıkarsa hedef alt uca çökertilir; `SRC,0/2`'de ±(L/2 − 20) aynen). `cal_ok` = ToF kalibrasyonu var (`tof_k ≠ 0`); `RUN` buna göre kapılanır (`E,no_cal`). Tel köprüsü ve `mismatch` kapalı. ToF geçersiz (bölge dışı, okuma yok ya da 150 ms'den eski) olunca gözlemleyici tahmin yürütür: geçersiz tick n = 1..30 sürer, **n = 31 `FAULT_NOBALL`** (tel köprüsüyle aynı sayım; gözlemleyici sıfırlanır, geçerli okuma gelince ölçüme kurulur; `K,stat` `tof_mm` bu sürede `-1`). ToF yenilik kapısı: |ölçüm − x̂(k−gecikme)| > 80 mm ise gözlemleyici ölçüme yeniden kurulur. Bilye alınırsa ToF karşı tamponu (~540 mm) okur: geçersiz, 31. tick `FAULT_NOBALL`. Kalibrasyon: ToF tamponunda (x = −248) tek nokta, eğim nominal 1,0 (`tof_k = 1`, `tof_b = −248 − tof_mm`). Sahte cihaz test yardımcısı `drop_tof(n)`: n tick ToF güncellemesi yok. `FAULT_END` eşikleri aynı (ham ToF konumu üzerinden). Ham modda `R,` satırı yine ADS sayımını yollar (ADS yoksa 0). Tel modunda (`SRC,0`) `cal_ok` = tel kalibrasyonu var.
- **(v2) Servo:** fiziksel açı = `dir·u + trim_us/(2000/180)` derece, ±30°'ye kırpılır; hız sınırı `SETUP`'ta 60°/s, diğer modlarda 120°/s (tezgâh 2026-12-02: 300°/s'de kiriş sarsılıp bilye sekiyordu; benzetimde 120 = 300 başarımı) (trim değişimi de bu hızla uygulanır). `u_deg` telemetrisi yön/trim öncesi komuttur.
- **(v2) Tampon ve ToF (sahte cihaz modeli):** bilye merkezi ±248,0 mm'de durur (hız sıfırlanır). ToF ~30 Hz güncellenir, ~2 tick gecikmeli, `tof_mm = x + 278` (σ 3 mm); `x + 278` ~114'ü aşınca tünel zemini okunur (sabit ≈ 114 mm, `tof_wall_mm`), bilye yokken ≈ 540. `RUN` kalibrasyon yokken `E,no_cal`.
- **(v2) Temas kopması köprüsü** (yalnız `RUN`/`OPEN`, kalibrasyon varken): tel okuması geçersizleşince en çok 15 tick (150 ms; `kBridgePredictTicks` / fake `BRIDGE_TEL_TICKS`; tezgâh: kopma koşulları 1–15 tick) son konum + süzülmüş hızla tahmin yürütülür (arıza yok); ToF kalibreliyse ve ToF konumu kiriş içindeyse (|x| ≤ L/2) ToF konumuyla **toplam** 30 tick (300 ms) devam edilir. Kesin sayım (kopuk tick n = 1, 2, …; sahte cihaz birebir uyar): n = 1..15 tahmin, n = 16..30 ToF, **n = 31 `FAULT_NOBALL`**; ToF kalibrasyonsuz/yoksa n = 16 `FAULT_NOBALL`. Hız süzgeci: `v += 0,3·((x_k − x_{k−1})/Ts − v)`, tahmin `x += v·Ts`. Kalibrasyon yoksa köprü yok (ilk geçersiz tick arıza). **Tel aralık kapısı (v2.2):** tel kalibrasyonu varken tel konumu `tel_k·adc + tel_b` için |konum| > L/2 + 15 mm (`kWireRangeMarginMm`; 500 mm kirişte 265 mm) ise o tick **temas yok** sayılır: `drops` sayacı, köprü ve `FAULT_NOBALL` sayımı gerçek kopmayla aynı yoldan işler (`SRC,0` ve `SRC,2` tel düzeltmesi için geçerli; tam 265 mm hâlâ temas). Gerekçe: bilye tel+pirinç çubukta yuvarlanırken dirençli temas A0'ı yalnız GND'ye doğru çeker, hatalı örnek gerçek değerin altında kalır; kiriş dışına düşen okuma kopma sayılır. Kalibrasyon yokken davranış değişmez. **ADS tahmincisi (üst zarf):** kontrol tick'i, ADS1115'in o tick'te aldığı 5 ham örneğin (2 ms) geçerli (I2C başarılı) olanlarının **ikinci en büyüğünü** kullanır (`UpperFilter`; medyan değil: hatalı örnekler yalnız aşağı saptığı için medyan da aşağı kayar, ikinci en büyük tek bir yukarı sıçramaya da dayanır). En az 3 geçerli I2C örneği yoksa bu tick'te ölçüm yoktur (temas yok). Süre dolarsa `FAULT_NOBALL`. Telemetride `pos_mm` tahmindir.
- **Bozuk satır:** ayrıştırılamayan, boş, bilinmeyen, 200 karakterden uzun veya ASCII olmayan satır `E,unknown`; tanınan komutta yanlış alan sayısı/sayı biçimi/sonlu olmayan değer/negatif kazanç `E,bad_args`.

### Firmware (Task 12) için kopyalanacak seçimler

- **Arıza tutma:** arıza koşulu yokken durum 9 tick daha arıza olarak raporlanır; koşulun yok olduğu 10. ardışık tick'te istenen moda dönülür ve PID sıfırlanır.
- Arıza kontrolleri **gürültülü ölçüm** üzerinden yapılır (PID de gürültülü ölçümü görür). `FAULT_NOBALL`, `FAULT_END`'e önceliklidir; top yokken uç mandalı (histerezis) güncellenmez.
- `RUN`'a `RUN` dışı bir moddan (`IDLE`, `OPEN`) geçerken PID sıfırlanır; zaten `RUN` iken `RUN` sıfırlamaz.
- `GAIN` ile `ki = 0` verilince integratör sıfırlanır (eski birikim sabit ofset olarak kalmaz, `ki` tekrar > 0 olunca geri sıçramaz); `ki > 0` iken kazanç değişimi integratörü korur.
- `STOP` statik referansı ve kazançları korur (yalnızca sinyali iptal eder).
- `RAW,1.0` (ve `RAW,0.0`) sayısal olarak 1 (0) sayılır ve kabul edilir; `RAW,2` `E,range`.
- Boş satır `E,unknown` döner.
- Cihaz arıza durumunda da her tick telemetri yollar; ölçüm gürültüsü her tick çekilir (sahte cihazda tekrarlanabilirlik için).
- **Bilinen sahte/cihaz farkları (Task 13a, R25; saçma girdilerde, güvenli yönde):** (a) bir satırın argümanında 0x00 baytı: cihaz `E,unknown`, sahte `E,bad_args`; (b) `|kazanç| >= ~1e36` ile RUN'da cihaz taşma koruması `u=0` verir, sahte ±30'a kırpar; (c) `SIG` parametresi `|x| > FLT_MAX` ise cihaz ±FLT_MAX'e doyurur, sahte çift duyarlıkla işler. Kullanıcı arayüzünde makul kazanç sınırı Task 11 minör listesindedir.
- `place_ball` sahte cihaza özgü bir **test yardımcısıdır, protokol özelliği değildir**: topu yerleştirirken plantın kiriş açısı durumunu da sıfırlar (servo o anda sıfır değilse küçük bir sıçrama). Gerçek yazılımda karşılığı yoktur.
