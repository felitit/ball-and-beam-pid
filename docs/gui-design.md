# Arayüz tasarım şartnamesi (Y5, Apple tarzı)

Masaüstü (PySide6 + pyqtgraph) mühendislik paneli. İlkeler: her ekranda en önemli şey en belirgin, ikincil seçenekler bir kat derinde, tek vurgu rengi, ayırıcı çizgi yerine boşluk ve zemin tonu. Metin kuralları bu belgenin bölüm 5'inde. Sistem açık/koyu temasını izler.

## 1. Belirteçler (`ballbeam/gui_theme.py` içinde tek yerde, bileşenlerde ham renk yok)

| Ad | Açık | Koyu | Kullanım |
|---|---|---|---|
| bg | `#F5F5F7` | `#1C1C1E` | pencere ve sayfa zemini |
| card | `#FFFFFF` | `#2C2C2E` | kart, üst çubuk, kenar çubuğu, grafik zemini |
| secondary | `#F2F2F7` | `#3A3A3C` | giriş kutusu, ikincil düğme, rozet zemini |
| separator | `#D1D1D6` | `#48484A` | kaydırıcı oluğu, açılır liste kenarı, ızgara çizgisi (%40) |
| fg | `#1D1D1F` | `#F5F5F7` | ana metin |
| mfg | `#6E6E73` | `#98989D` | ikincil metin, etiket |
| accent | `#007AFF` | `#0A84FF` | tek vurgu, odak halkası, "Açık çevrim", ölçüm eğrisi |
| selected | `#DCEBFF` | `#1E3A5F` | seçili kenar çubuğu öğesi, basılı geçiş düğmesi |
| ok | `#34C759` | `#30D158` | bağlı, çalışıyor, servo eğrisi |
| warn | `#FF9500` | `#FF9F0A` | uyarı: bağlantı koptu, hedef eğrisi |
| bad | `#FF3B30` | `#FF453A` | arıza, hata iletisi, bozucu işareti |
| bad_text | `#D70015` | `#FF6B63` | satır içi hata iletisi metni (kart üstünde ≥ 4,5:1) |
| ok_text | `#1B7A34` | `#30D158` | satır içi başarı metni ("Geçti", "Kaydedildi"; kart üstünde ≥ 4,5:1) |
| warn_text | `#A34700` | `#FF9F0A` | satır içi uyarı metni (turuncu; kart üstünde ≥ 4,5:1) |
| setup | `#AF52DE` | `#BF5AF2` | "Kurulum" durumu, model eğrisi (mavi değil: Açık çevrim'den ayrışır) |
| on_fill | `#FFFFFF` | `#FFFFFF` | dolgulu düğme üstündeki metin |
| accent_fill | `#0062CC` | `#0A6FE0` | "Başlat" dolgusu (beyaz metinle ≥ 4,5:1) |
| bad_fill | `#D70015` | `#D92D20` | "Durdur" dolgusu (beyaz metinle ≥ 4,5:1) |

Kontrast ≥ 4,5:1 `tests/test_gui.py` içinde ölçülür (fg ve mfg kart ile zemin üstünde, hata metni, dolgu düğmeleri; devre dışı metin muaf). Renk tek başına anlam taşımaz: rozetlerde nokta yanında her zaman metin, arıza ve uyarı ayrıca ileti metniyle gelir.

Boşluk: 8 px ızgara (4, 8, 12, 16, 24). Kart köşesi 12 px, düğme/giriş 8 px, kart dolgusu 16 px, sayfa kenarı 24 px.

Tipografi: arayüz "Segoe UI Variable" (yedek "Segoe UI"), sayılar "Cascadia Mono" (yedek Consolas). Ölçek: sayfa başlığı 28/700, kart başlığı 15/600, gövde 14/400, ikincil etiket 12. Büyük okuma 36 px, sabit genişlikli.

## 2. Grafik

| Seri | Belirteç | Stil |
|---|---|---|
| Hedef | warn | kesikli, 2 px |
| Bilye konumu | accent | düz, 2 px |
| Model | setup | nokta-çizgi, 2 px |
| Servo açısı | ok | düz, 1,5 px, ayrı alt grafik |
| Bozucu | bad | dikey çizgi + "Bozucu 30 mm" etiketi |

Zemin card, eksen/ızgara separator ve mfg. Tema değişince `restyle(scheme)` zemin, eksen, kalem, gösterge ve bozucu işaretlerini yeniden uygular. Çizim `setData` ile, geçiş animasyonu yok.

## 3. Yerleşim (en az 1120×680, hedef 1280×800)

```
┌──────────────────────────────────────────────────────────────────────┐
│ ● Bağlı   ● Çalışıyor   [Yeniden bağlan]                  [ Durdur ] │  üst çubuk, her sayfada
├────────────┬─────────────────────────────────────────────────────────┤
│ Kontrol    │ ┌ Hedef ───┐ ┌ Bilye konumu ┐ ┌ Servo açısı ┐            │
│ Servo      │ │ 48,7 mm  │ │ 47,9 mm      │ │ −3,2°       │  36 px     │
│  kurulumu  │ └──────────┘ └──────────────┘ └─────────────┘            │
│ Test       │ ┌ Grafik: konum + servo açısı ────────────────────────┐  │
│  sihirbazı │ │ Duraklat  Pencere [30 sn]                  Kaydet   │  │
│            │ └─────────────────────────────────────────────────────┘  │
│            │ ┌ Metrikler ───────────────┐ ┌ Bozucular ──────────┐     │
└────────────┴─────────────────────────────────────────────────────────┘
```

Kontrol sayfasında sol sütun (296 px): Hedef, Test sinyali, Kontrolcü kartları ve altta "Başlat". Kenar çubuğu 208 px, metinli öğeler, seçili öğe `selected` dolgulu. Sayfalar `MainWindow.add_page(key, title, widget)` ile kaydolur. Modüller: `gui.py` mantık, `gui_shell.py` üst çubuk, kenar çubuğu, sayfa kaydı, kalibrasyon-yok durumu, `gui_control.py` Kontrol sayfası, `gui_setup.py` Servo kurulumu, `gui_analysis.py` metrik ve çizim, `gui_widgets.py` kart, rozet, okuma, `gui_theme.py` belirteçler. Cihazdan gelen her ileti (`Telemetry`, `RawSample`, `Status`, `Config`, `Ack`, `Err`) tek döngüde sayfaların `handle(msg)` yöntemine dağıtılır; sayfa kancaları: `on_enter`, `on_leave`, `on_stop`, `on_connected`, `restyle`. Sayfalar komutu `MainWindow.send_command(ad, *arg)` ile yollar.

## 4. Davranış kuralları

- **Durdur** üst çubukta her sayfada görünür, en az 44 px yüksek, kırmızı dolgu, beyaz metin, `Esc` ile de çalışır; bağlıyken her zaman etkin. `Ctrl+S` kaydeder.
- Odak halkası her temada vurgu renginde (accent) 2 px; dolgulu düğmelerde halka fg renginde. Her düğmede metin var, yalnız simge yok.
- Bağlı değilken gönderme düğmeleri devre dışı, nedeni ipucunda. Bağlantı koptuysa üst çubukta uyarı rozeti ve "Yeniden bağlan"; grafik son veriyle kalır.
- Cihaz durum rozeti: Boşta (mfg), Çalışıyor (ok), Açık çevrim (accent), Kurulum (setup), Bilye kiriş ucunda ve Bilye algılanmıyor (bad).
- Geçersiz giriş gönderilmez; alanın altında satır içi ileti çıkar, pencere çökmez. Cihazın `E,...` yanıtı durum çubuğunda ve ilgili alanda görünür.
- Hedef kaydırıcı bırakılınca gönderir (sürüklerken değil); kutu Enter ile. Giriş alanı nokta ve virgül kabul eder.
- Metrikler yalnız basamak sinyalinde dolu, aksi halde "—". Hedef değiştikten sonraki 3 sn içinde bozucu işaretlenmez.
- Cihaz yeniden başlayınca grafik temizlenir, kazançlar varsayılana döner, durum çubuğunda "Cihaz yeniden başladı (oturum N)".
- Hareket: sayfa geçişi anında (animasyon yok), grafik ve sayılarda geçiş yok, basışta anında `pressed` rengi.
- Uzaktan okunabilirlik: hedef, bilye konumu ve servo açısı 36 px, sabit genişlik (rakam sayısı değişince komşular kaymaz).
- Tema sistemden gelir (`QGuiApplication.styleHints().colorScheme()`, belirsizse açık) ve `colorSchemeChanged` ile canlı değişir.
- Performans: 30 ms zamanlayıcı; metrik ve bozucu hesabı veri zamanında en fazla saniyede bir.

## 5. Metin

Düğmeler cümle düzeninde, eylem fiili: "Başlat", "Durdur", "Kaydet", "Yeniden bağlan" (tamamı büyük harf yok). İletiler ne oldu + ne yapılacak, suçlamadan. Sayı ile birim arasında boşluk ("48,7 mm"), derece bitişik ("−3,2°"), gösterimde ondalık virgül ve gerçek eksi işareti. Terimler: bilye, kiriş, servo, trim, kalibrasyon.

## 6. Servo kurulumu sayfası (`gui_setup.py`, mantık `setup_core.py`)

Sensörsüz, PID yok. Tüm hareket SETUP kipinde `SRV` mutlak açıyla gider. Üç kart, iki sütun (sol: konum ve süpürme, sağ: trim).

- **Servo konumu.** Büyük okuma hedef açıyı gösterir ("0,0°"). "Servoyu 0°'ye getir" birincil düğmedir. Adım düğmeleri "−2°", "−0,5°", "+0,5°", "+2°". |açı| > 20° iken turuncu satır içi uyarı: "Kol takılıyken bu açıda kol limit ayağına yaklaşır. Dikkatle ilerleyin." ±30° aşılacak adımın düğmesi devre dışıdır.
- **Süpürme testi (T15).** ±10° sinüs, 4 s periyot; süre "1 dk" ya da "10 dk" (varsayılan 10 dk). Düğme "Süpürmeyi başlat" / "Süpürmeyi durdur". Sürerken "Kalan süre: 09:42 · Cihaz yeniden başlama sayısı: 0". PC zamanlayıcısı 100 ms'de bir `SRV` yollar; yeniden başlama sayısı `client.segment` farkıdır (`t_ms` geriye gidince +1). Bitince ya da durdurulunca 0°'ye döner; süpürme sürerken öteki konum düğmeleri devre dışıdır.
- **Orta nokta ince ayarı (trim).** Değer "+12 µs (≈ +1,1°)"; düğmeler "−10 µs", "−1 µs", "+1 µs", "+10 µs"; ±100 µs aşılmaz (düğme devre dışı). Her değişiklik `TRIM` yollar. Açıklama: "Kirişi su terazisiyle ölçün; tam yatay olana kadar ayarlayın." "Trimi kaydet": `SAVE` sonra `CFG`; `K,cfg` trimi gönderilenle aynı ve `saved = 1` ise "Kaydedildi" (yeşil nokta + metin) ve `data/calibration/` altına tarihli JSON (+ `latest.json`; kalibrasyon alanları cihazdan, `points`/`notes` önceki kayıttan korunur). Aksi halde (ya da 3 s yanıt yoksa) turuncu uyarı: "Kaydedilemedi. Kartın bağlı olduğunu kontrol edip yeniden deneyin." Sayfa açılınca `CFG` ile mevcut trim okunur.
- **Çıkış.** Sayfadan ayrılınca ya da üst çubukta "Durdur"a (Esc) basılınca süpürme durur ve `STOP` gider; servo 0° + trim konumuna döner.

## 7. Kalibrasyon yok durumu (üst çubuk)

`K,stat`/`K,cfg` `cal_ok = 0` ya da `E,no_cal` gelince üst çubukta turuncu, metinli rozet: "Kalibrasyon yok. Test sihirbazında Kalibre et'e basın." Kontrol sayfasında "Başlat" devre dışı (ipucu ve altındaki satır aynı metin). Üst çubuktaki ikincil "Kalibre et" düğmesi sihirbazın kalibrasyon adımını açar. `app.py --fake-nocal` bu durumu gösterir.

## 8. Test sihirbazı sayfası (`gui_wizard.py`, mantık `wizard_core.py`, `wizard_steps.py`, `wizard_sensor.py`)

Solda adım listesi, sağda seçili adımın kartı (sonuç üstte, sonra numaralı talimat, alanlar, eylem düğmeleri). Durum etiketi her zaman metinli ve renkli: "Bekliyor", "Sürüyor", "Geçti" (ok_text), "Kaldı" (bad_text), "Belirsiz" (warn_text), "Atlandı". Adımlar sırayla çalışır; önceki adım "Kaldı" ise kartta uyarı çıkar ve "Yine de devam et" ile ilerlenir. Genel düğmeler: Başlat (kalibrasyonda "Kalibre et"; sonuç varken "Yeniden çalıştır"), Vazgeç (sürerken), Adımı atla. "Durdur"/Esc sürmekte olan adımı iptal eder (servo 0°, `RAW,0`).

Her adım sonucu `data/tests/<YYYY-MM-DD>/<HHMMSS>_<adım>.json` (ham örnek varsa `.csv`). Adım anahtarları: `connect`, `servo`, `raw`, `sign`, `cal`, `sensor`. Mantık Qt'siz; zaman cihaz `t_ms` değerinden okunur, iletiler `WizardCore.feed` ile gelir, dönen komutlar `send_command` ile gider.

| # | Adım | Ölçüt |
|---|---|---|
| 1 | Bağlantı ve I2C | `PING` yanıtı ve `K,stat` ile `ads_ok` (0x48) ve `tof_ok` (0x29) ikisi de var. Yoksa "Kaldı" ve eksik sensörün bağlantı talimatı |
| 2 | Servo kurulumu | T15: servo gerilimi en az 4,8 V, süpürmede yeniden başlama 0 (Servo kurulumu sayfasından otomatik), "dokunulabilir sıcaklık" onayı. T9: kiriş açısı en çok ±0,2°, trim `CFG` ile `saved = 1` |
| 3 | Ham akış (T6) | Tel uç gerilimleri ≈ 1,87 V ve ≈ 1,43 V (±%15), isteğe bağlı direnç 5,7–7,8 Ω; `RAW,1` ile bilye ortada 2 s: geçerli oran ≥ %90 ve sayım 32768 + 4000…10000 (ortalama civarı 39780); bilye yok 1 s: sayım 0 |
| 4 | İşaret zinciri (T10) | `SRV,+6`, bilye bırakılınca 3 s sayım eğimi ve kullanıcı yanıtı. (Evet, artıyor) geçti; (Evet, azalıyor) geçti, "tel uçları ters" notu; (Hayır, herhangi) "Servo yönünü çevir": `SDIR` cihazdaki yönün tersi, `SAVE`, adım tekrarı. Sonunda `SRV,0`, `RAW,0` |
| 5 | Tampon kalibrasyonu | `calib_store.BumperCalibration` (α = 8°); ilerleme "Kiriş sağa yatırılıyor…". Sonuç: tel ve ToF eğrisi, NVS'e yazıldı ve `CFG` ile geri okundu, `data/calibration/` JSON yolu. "Açılışta otomatik kalibre et" (varsayılan kapalı, `data/app_settings.json`) |
| 6 | Sensör go/no-go (T14b, T7) | (a) iki tamponda 5 s, 5 örnek medyan süzgeçli tepeden tepeye < 5 mm. (b) ±3° yavaş yuvarlanma: tel ile ToF konum farkı rms < 2 mm (ToF gecikmesi 0–50 ms taranır); ToF durağan std > 2 mm ise "Belirsiz: ToF gürültüsü ölçütten büyük", ikisi de kayıtta. (c) ardışık adc = 0 en uzun dizi ≤ 2 örnek, `drops` artışı kayıtta. İsteğe bağlı 7 noktalı kafes (−230…+230 mm): yapılırsa rms, kalibrasyon doğrusuna göre artıktır |

Kalibrasyon yok durumu için bölüm 7. Üst çubuktaki "Kalibre et" düğmesi bu sayfada 5. adımı seçer.

## 9. Ana sensör seçimi (protokol v2.1, geçici ToF modu)

Test sihirbazı 5. adımında "Ana sensör: Tel / ToF" bölünmüş seçim (yalnız bağlıyken ve adım sürmüyorken etkin). Seçim `SRC` + `SAVE` + `CFG` yollar; düğme durumu cihazın `CFG` yanıtından (`src`) gelir. Açılışta ve cihaz yeniden başlayınca `CFG` okunur. ToF seçiliyken üst çubukta turuncu, metinli "ToF modu (geçici)" rozeti görünür. Kaynak değişince (ve açılışta ToF okunursa) Kontrol sayfası kazanç kutularına `TOF_GAINS` (ToF) ya da `DEFAULT_GAINS` (tel) yazılır ve `GAIN` gönderilir; sonra elle değiştirilebilir. "Kalibrasyon yok" uyarısı etkin kaynağı söyler ("ToF kalibrasyonu yok…").

Kalibrasyon adımı ToF modunda `BumperCalibration(source="tof")` kullanır, ADS1115 aranmaz; ToF (0x29) yoksa kiriş oynatılmadan "Kaldı". Sonuç: "Kalibrasyon tamam (ToF). Karta yazıldı." ve küçük ikincil satırda teknik ayrıntı. Adım 6 (go/no-go) ToF modunda tel–ToF karşılaştırması yapamaz: "ToF modunda bu adım tel sensörünü ölçer; tel düzelince çalıştırın." bilgisiyle "Atlandı" olarak işaretlenir ("Kaldı" yazılmaz). `app.py --fake-tof`: kalibrasyonsuz, ADS1115 yok, ilk kurulum akışı.
