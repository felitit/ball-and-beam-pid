"""BASKI_TAKIP.xlsx icerigi (1/2): kalibrasyon / olcum maddeleri, revize adimlari, sorun giderme,
danışmana yazilacak cumleler. Saf veri: openpyxl yok.

Kaynak: docs/mekanik/baski-plani.md bolum 2 (kupon), mekanik-testler.md (T1-T18), mechanical/params.py
(OLCULECEK), out/olculecek/OLCULECEK.md, docs/mekanik/tedarik.md 2.9. Kaynakta olmayan bilgi
"kaynakta yok" diye yazilir; sayi uydurulmaz.
"""

from dataclasses import dataclass

import params as P

KUPON_SABITLERI = ("CUBUK_DELIK", "RULMAN_YUVA", "M3_DELIK", "M4_DELIK")
ABS_KUPON = "ABS_KUPON"

# Plakadaki olcu bekleyen parca -> kilidi acan Kalibrasyon maddeleri (B.OLCU_BEKLEYEN ile ayni parcalar).
OLCU_KILIDI = {
    "e_ray_tasiyici": ("KIRIS_G",),
    "f_tavan_tuneli": ("KIRIS_G",),
    "g_uc_blok_tof": ("TOF_KART_DW", "TOF_PCB_T", "TOF_SENSOR_H"),
    "c_servo_kolu_adaptoru": ("KOL_VIDA_PCD", "KOL_VIDA_D"),
    "b_ara_bilezik": ("ARA_BILEZIK_D_DIS",),
    "h_esp32_plaka": ("BB_G", "BB_L"),
    "h_xh_plaka": ("XH_L", "XH_G"),
}


@dataclass(frozen=True)
class Olcu:
    id: str            # anahtar: params sabiti ya da ozel madde adi
    grup: str          # "Kupon" | "Parça ölçüsü" | "Montaj / kablo" | "Mentora"
    ne: str            # ne olduğu / neyi kalibre ettiği
    nasil: str         # aletle nasıl ölçülür
    kabul: str         # kabul / ret
    kim: str           # kim ne yapar
    etki: str          # etkilenen parçalar
    sonra: str         # ölçü sonrası ne yeniden basılır
    birim: str = "mm"
    kmin: float | None = None   # kaynaktaki sayısal kabul aralığı (varsa)
    kmax: float | None = None


def _g(ad: str, varsayilan=None):
    return getattr(P, ad, varsayilan)


KIM_PARAMS = ("Sen ölçüp yazarsın; Geliştirici params.py'yi günceller, uret/kontrol/dilim koşar, yalnız "
              "değişen parçaları yeniden-bas listesine ekler.")
KIM_KUPON = ("Sen kuponu ölçüp yazarsın. Baskı-kalite sorumlusu (bu rehberin sahibi) değeri params.py'ye "
             "işler, uret/kontrol/dilim koşar, parça değişirse montaj tasarımcısına haber verir; ayrı onay beklemez.")
KIM_MENTOR = ("Sen ölçüp yazarsın. Bu değer params.OLCULECEK dışında ya da bir tasarım kararına bağlı: "
              "baskı-kalite sorumlusu kararı verir; parça tasarımını değiştiren bir sonuç çıkarsa mekanik/tasarım "
              "sorumlusuna danışır.")
KIM_KAYIT = "Sen ölçüp yazarsın; yalnız kayıt/kablo/montaj: Geliştirici params.py'ye işler, parça basılmaz."

KUPON_ORTAK = ("Aynı ayarla basılmış kuponu kullan (0,16 mm, 3 duvar). Dijital kumpas: önce kapalıyken "
               "sıfırla. İç çeneler delik ölçer, dış çeneler çubuk/rulman ölçer.")

OLCULER = (
    # ------------------------------------------------------------------ KUPON (T1)
    Olcu("CUBUK_DELIK", "Kupon",
         "3 mm çubuk deliği payı (kupon satır 1: 3,0 / 3,1 / 3,2 / 3,3). Ray taşıyıcının uç pim "
         "deliklerini belirler.",
         KUPON_ORTAK + " 1) Her deliğin çapını iç çeneyle ölç. 2) 3 mm çubuğun gerçek çapını dış çeneyle ölç "
         "(3,00 olmayabilir). 3) Çubuğu her deliğe elle hafifçe bastırarak sok. Ölçüm kutusuna ÇUBUĞUN "
         "OYNAMADAN GİRDİĞİ EN KÜÇÜK delik çapını yaz.",
         f"3,0-3,3 kupon değerlerinden biri. Şimdiki {_g('CUBUK_DELIK')}. Hepsi gevşek ya da hepsi sıkıysa "
         "gerçek parçaya geçme: Geliştirici ±0,05 adımlı yeni kupon hazırlar (danışmana sorar).",
         KIM_KUPON, "e_ray_tasiyici (uç pim delikleri). CUBUK_OLUK_R ayrı sabittir: Geliştirici ikisini birlikte günceller "
         "(CUBUK_OLUK_R = CUBUK_DELIK / 2).", "e_ray_tasiyici x2 (3 sa 13 dk)", kmin=3.0, kmax=3.3),
    Olcu("RULMAN_YUVA", "Kupon",
         "623ZZ rulman yuvası payı (kupon satır 2: 10,0 / 10,1 / 10,2 / 10,3; derinlik 4,2 sabit).",
         KUPON_ORTAK + " 1) Rulmanın dış çapını dış çeneyle ölç (10,00 olmayabilir). 2) Rulmanı her yuvaya elle "
         "bastır (gerekirse tahta kalasla hafifçe). 3) Çıkarıp çevir: pürüzsüz dönmeli, kupon çatlamamalı. "
         "Kutuya RULMANIN SIKI OTURDUĞU, PÜRÜZSÜZ DÖNDÜĞÜ EN KÜÇÜK yuva çapını yaz.",
         f"10,0-10,3 kupon değerlerinden biri. Şimdiki {_g('RULMAN_YUVA')} (10,0 ile 10,1 arasında ara değer: kuponda "
         "10,05 yok, baskıda doğrulanır; tutmazsa 10,0 / 10,1 / 10,2 / 10,3 kupon değerlerinden birine dön).",
         KIM_KUPON, "b_yatak_blogu_arti, b_yatak_blogu_eksi", "b_yatak_blogu_arti + b_yatak_blogu_eksi (küçük)",
         kmin=10.0, kmax=10.3),
    Olcu("M3_DELIK", "Kupon",
         "M3 geçiş deliği payı (kupon satır 3: 3,0 / 3,1 / 3,2 / 3,3 / 3,4).",
         KUPON_ORTAK + " 1) Delik çaplarını iç çeneyle ölç. 2) M3 cıvatayı her delikten geçir: geçmeli, oynamamalı. "
         "Kutuya CIVATANIN OYNAMADAN GEÇTİĞİ EN KÜÇÜK delik çapını yaz.",
         f"3,0-3,4 kupon değerlerinden biri. Şimdiki {_g('M3_DELIK')}. Değişirse 8 parça etkilenir: "
         "değişiklik öncesi danışmana haber ver.",
         KIM_KUPON, "b_mentese_kule, b_yatak_blogu_arti/eksi, d_ayar_kolu, e_ray_tasiyici, e_tel_kelepce, "
         "g_uc_blok_tampon, g_uc_blok_tof (f_tavan_tuneli ve klipsler kendi sabitlerinde: TUNEL_M3_DELIK, KABLO_M3_DELIK)",
         "Değişen STL listesi (git status --porcelain out/stl) ile belirlenir", kmin=3.0, kmax=3.4),
    Olcu("M4_DELIK", "Kupon",
         "M4 geçiş deliği / yuva payı (kupon satır 4: delik 4,0 / 4,2 / 4,4; uzun yuva 4,4 x 14; somun cebi "
         f"M4_ADAM = {_g('M4_ADAM')}).",
         KUPON_ORTAK + " 1) Delik çaplarını iç çeneyle ölç. 2) M4 cıvatayı deliklerden ve uzun yuvadan geçir. "
         "3) M4 somunu cebe oturt: oturmalı. Kutuya CIVATANIN OYNAMADAN GEÇTİĞİ EN KÜÇÜK delik çapını yaz; "
         "somun cebi sıkı/gevşek ise 'Birim / not' kutusuna yaz.",
         f"4,0-4,4 kupon değerlerinden biri. Şimdiki {_g('M4_DELIK')}. Somun cebi uymazsa M4_ADAM de değişir: "
         "danışmana yaz.",
         KIM_KUPON, "b_mentese_kule, c_servo_yatagi, h_esp32_plaka, h_xh_plaka, g_limit_ayagi, g_limit_kopru, "
         "g_limit_cifti (M4_ADAM: yalnız c_servo_yatagi)", "Değişen STL listesiyle belirlenir", kmin=4.0, kmax=4.4),
    Olcu(ABS_KUPON, "Mentora",
         "ABS kuponu (02 projesi, plaka 1): ABS parçalarının (servo yatağı, kol adaptörü, ayar kolu) delik payı. "
         "ABS PLA'dan farklı çeker; PLA kuponundan alınamaz.",
         "PLA kuponuyla aynı dört satırı ölç (çubuk, 623ZZ, M3, M4). Kutuya şu biçimde yaz: 'çubuk 3,2; rulman "
         "10,2; M3 3,2; M4 4,4' (oturan en küçük değerler) ve PLA ile farkı not et.",
         "Karar kuralı: M3 / M4 / rotil (çubuk) satırlarında PLA'ya göre fark <= 0,1 mm ise ABS parçaları "
         "değişmez (kalan fark matkapla). Fark > 0,1 mm ise ABS parçalarının deliklerine tek bir ABS payı "
         "(ABS_DELIK_EK) eklenir, yalnız ABS plaka 2 yeniden üretilir (henüz basılmadığı için kayıp yok). "
         "ABS parçalarında 623ZZ yuvası yoktur, o satır ABS için gerekmez.", KIM_MENTOR,
         "c_servo_yatagi, c_servo_kolu_adaptoru, d_ayar_kolu", "ABS plaka 2 (1 sa 40 dk), karara göre", ),
    # ------------------------------------------------------------------ PARÇA ÖLÇÜLERİ
    Olcu("KIRIS_G", "Parça ölçüsü",
         "Kiriş çıtasının gerçek genişliği (alınan çıta nominal 8 x 21 mm; rendelenmez). Ray taşıyıcı iç "
         "genişliğini ve tünel vida eksenini belirler.",
         "500 mm kesilmiş çıtanın 3 yerinde (iki uç, orta) 21 mm'lik kenarı dış çeneyle ölç; en BÜYÜK değeri "
         "yaz. Aynı yerlerde 8 mm'lik kalınlığı da ölç ve 'Birim / not' kutusuna yaz. Eğri/kıvrık çıtayı "
         "kullanma.",
         f"Şimdiki {_g('KIRIS_G')}; ray iç genişliği = KIRIS_G + 2 x {_g('TASIYICI_PAY')} = "
         f"{_g('KIRIS_G') + 2 * _g('TASIYICI_PAY'):g} mm. {_g('KIRIS_G'):g}'den farklıysa KIRIS_G güncellenir (ray ve "
         "tünel birlikte değişir). 21'den BÜYÜKSE kontrol.py etek duvarı uyarısı verebilir: DUR, danışmana yaz.",
         KIM_PARAMS, "e_ray_tasiyici, f_tavan_tuneli (uç blokları, kafes, ayar kolu etkilenmez)",
         "e_ray_tasiyici x2 + f_tavan_tuneli x2 (ikisi birlikte)"),
    Olcu("BB_G", "Parça ölçüsü",
         "Breadboard gerçek eni (kısa kenar). ESP32 plakasının genişliğini belirler (plaka = breadboard + pay).",
         "Breadboard'u düz tezgâha koy; kısa kenarı dış çeneyle 2 yerde ölç, büyüğünü yaz.",
         f"Kaynak aralığı 54-56 mm; şimdiki {_g('BB_G')}. Aralık dışıysa DUR, danışmana yaz.",
         KIM_PARAMS, "h_esp32_plaka", "h_esp32_plaka (1 sa 51 dk'lık 05 plakası)", kmin=54.0, kmax=56.0),
    Olcu("BB_L", "Parça ölçüsü",
         "Breadboard gerçek boyu (uzun kenar). ESP32 plakasının uzunluğunu belirler.",
         "Uzun kenarı dış çeneyle (gerekirse cetvel + kumpas) 2 yerde ölç, büyüğünü yaz.",
         f"Şimdiki {_g('BB_L')}; kaynakta aralık yok. %10'dan büyük sapma varsa DUR, danışmana yaz "
         "(Geliştirici çalışma kuralı).", KIM_PARAMS, "h_esp32_plaka", "h_esp32_plaka"),
    Olcu("XH_L", "Parça ölçüsü",
         "XH-M401 modülünün gerçek boyu (cep boyu buna göre).",
         "Modül PCB'sinin uzun kenarını dış çeneyle ölç. Kenardan taşan klemens/kondansatörü sayma; yalnız PCB.",
         f"Şimdiki {_g('XH_L')}; cep = ölçü + 2 x {_g('XH_CEP_PAY')} pay. Kaynakta aralık yok; %10'dan büyük sapma "
         "varsa danışmana yaz.", KIM_PARAMS, "h_xh_plaka", "h_xh_plaka"),
    Olcu("XH_G", "Parça ölçüsü",
         "XH-M401 modülünün gerçek eni.",
         "PCB'nin kısa kenarını dış çeneyle ölç (yalnız PCB).",
         f"Şimdiki {_g('XH_G')}; kaynakta aralık yok; %10'dan büyük sapma varsa danışmana yaz.",
         KIM_PARAMS, "h_xh_plaka", "h_xh_plaka"),
    Olcu("XH_KLEMENS", "Parça ölçüsü",
         "XH-M401 IN/OUT klemenslerinin yönü ve adımı (kablo çıkış yönü).",
         "Klemenslerin hangi kenarda olduğunu, kaç pinli olduğunu ve pin merkezleri arası mesafeyi (adım) yaz. "
         "Telefonla fotoğraf çekip kenarları not et.",
         "Kaynakta değer yok (modelde yok). Yalnız kayıt: cep klemensi taşırıyorsa XH_L / XH_G'ye yansıtılır.",
         KIM_PARAMS, "- (modelde yok); klemens taşarsa h_xh_plaka", "Yok (yalnız taşarsa h_xh_plaka)",
         birim="not"),
    Olcu("TOF_KART_DW", "Parça ölçüsü",
         "VL53L0X (CJMCU-530) kartında sensörün kart merkezine göre kayması. g_uc_blok_tof kart cebinin "
         "yerini belirler. Kart boyutu da buradan kontrol edilir: modelde 10,5 x 13,3.",
         "1) Kartın iki kenarını dış çeneyle ölç (beklenen 10,5 x 13,3). 2) Sensörün (küçük siyah kare) "
         "merkezinden kartın dört kenarına mesafeyi ölç. 3) Kartın pin başlığı hangi kenarda: not et. "
         "Kutuya sensörün kart merkezinden KAÇ MM VE HANGİ KENARA DOĞRU kaydığını yaz (örn. '2,0 mm pin "
         "başlığına doğru').",
         f"Şimdiki {_g('TOF_KART_DW')} (fotoğraftan ~2 mm tahmini). İşaret/yön kuralı kodda kartın bracket'taki "
         "yönüne bağlı: Geliştirici yönü çözemezse danışmana sorar. Kart 10,5 x 13,3'ten farklıysa danışmana yaz.",
         KIM_PARAMS, "g_uc_blok_tof", "g_uc_blok_tof (05 plakası)"),
    Olcu("TOF_PCB_T", "Parça ölçüsü",
         "ToF kartı kalınlığı (PCB).",
         "Kartın boş bir yerinde kalınlığı dış çeneyle ölç (lehim ve pin olmayan yer).",
         f"Şimdiki {_g('TOF_PCB_T')} (satıcı listelerine göre). Kaynakta aralık yok.",
         KIM_PARAMS, "g_uc_blok_tof", "g_uc_blok_tof"),
    Olcu("TOF_SENSOR_H", "Parça ölçüsü",
         "Sensör gövdesinin karttan yüksekliği (kart yüzünden sensör üstüne).",
         "Kumpasın derinlik ucuyla kart yüzünden sensörün üstüne kadar ölç (ya da sensör + PCB toplamından "
         "PCB'yi çıkar).",
         f"Şimdiki {_g('TOF_SENSOR_H')}. Kaynakta aralık yok.", KIM_PARAMS, "g_uc_blok_tof", "g_uc_blok_tof"),
    Olcu("TOF_MONTAJ_DELIK_D", "Montaj / kablo",
         "ToF kartının montaj deliği (çapı ve kart kenarlarına göre konumu). Parçada delik yok, yalnız kayıt.",
         "Kartta montaj deliği var mı bak. Varsa çapını iç çeneyle, merkezinin iki kart kenarına uzaklığını "
         "ölç.",
         f"Şimdiki {_g('TOF_MONTAJ_DELIK_D')} (fotoğraftan). Hiçbir parçayı etkilemez.", KIM_KAYIT,
         "- (parçada delik yok)", "Yok"),
    Olcu("KOL_VIDA_PCD", "Parça ölçüsü",
         "MG996R stok servo boynuzunda vida deliklerinin daire çapı (merkezden merkeze). Kol adaptörü ark "
         "yuvasıyla bunu tolere eder.",
         "Boynuzda karşılıklı iki vida deliğinin iç kenarları arası (a) ve dış kenarları arası (b) mesafeyi "
         "ölç; daire çapı = (a + b) / 2. Dört deliği ölçüp ortalamasını yaz.",
         f"18-22 mm aralığı yuva ile karşılanır, parça DEĞİŞMEZ. Şimdiki {_g('KOL_VIDA_PCD')}. 18-22 dışıysa DUR, "
         "danışmana yaz.", KIM_PARAMS, "c_servo_kolu_adaptoru (yalnız 18-22 dışına çıkarsa)", "Yok (aralıktaysa)",
         kmin=18.0, kmax=22.0),
    Olcu("KOL_VIDA_D", "Parça ölçüsü",
         "Boynuz vida deliği/vida çapı (yuva genişliği).",
         "Boynuz vida deliğinin çapını iç çeneyle, servo kutusundan çıkan boynuz vidasının gövde çapını dış "
         "çeneyle ölç; büyük olanı yaz.",
         f"Şimdiki {_g('KOL_VIDA_D')} (M2 vidası). Kaynakta aralık yok.", KIM_PARAMS, "c_servo_kolu_adaptoru",
         "c_servo_kolu_adaptoru (02 plaka 2, ABS)"),
    Olcu("ARA_BILEZIK_D_DIS", "Parça ölçüsü",
         "623ZZ rulmanın iç halka omuz çapı. Ara bilezik (kule ile rulman arası) dış çapı bununla uyumlu olmalı.",
         "Rulmanın iç halkasının dışa çıkan yüzünün (omuz) dış çapını dış çeneyle ölç (mümkünse mercekle "
         "bak; iç halka yüzünü, metal kapağı değil).",
         f"Bilezik dış Ø şimdi {_g('ARA_BILEZIK_D_DIS')}; omuz çapı bundan küçükse bilezik dış halkaya sürter: "
         "DUR, danışmana yaz (kaynak: gerekirse dış Ø küçülür). Omuz >= bilezik dış Ø ise değişiklik yok.",
         KIM_PARAMS, "b_ara_bilezik", "b_ara_bilezik x4 (çok küçük, 05 plakası)"),
    Olcu("ROTIL_GOV_B", "Montaj / kablo",
         "Rotil gövde genişliği (pin ekseni boyunca). Biyel ve ayar kolu aralığı bununla hesaplanır.",
         "Rotil gövdesini pin (top) ekseni yönünde dış çeneyle ölç.",
         f"Şimdiki {_g('ROTIL_GOV_B')} (Robiz sayfası 6 mm). Kaynakta aralık yok. Hiçbir parçayı etkilemez, "
         "yalnız montaj/biyel kontrolü.", KIM_KAYIT, "- (yalnız montaj/biyel)", "Yok"),
    Olcu("ESP_SIRA_ARALIK", "Montaj / kablo",
         "NodeMCU-32S'in iki pin sırası arası mesafe (merkez-merkez).",
         "Karşılıklı iki pinin dış kenarları arasını dış çeneyle ölç, sonra tek pinin kalınlığını ölç ve çıkar.",
         f"Beklenen {_g('ESP_SIRA_ARALIK')}. Kaynakta tolerans yok. Hiçbir parçayı etkilemez (kablo/montaj).",
         KIM_KAYIT, "- (yalnız kablo/montaj)", "Yok"),
    Olcu("ESP_KART_T", "Montaj / kablo",
         "ESP32 kartı kalınlığı (PCB + üstündeki modül).",
         "Kartın en kalın noktasını (üstteki metal modül dahil) dış çeneyle ölç.",
         f"Şimdiki {_g('ESP_KART_T')}. Hiçbir parçayı etkilemez.", KIM_KAYIT, "- (yalnız montaj/görsel)", "Yok"),
    Olcu("AHSAP_BAS_K", "Montaj / kablo",
         "Ahşap vidasının baş yüksekliği (4x14 ve 3x10). Parça geometrisini etkilemez, vida seçimini etkiler.",
         "Vidanın başını (yüksekliği) ve baş çapını dış çeneyle ölç. Baş çapı 8 mm'yi geçmemeli.",
         "Kaynakta değer yok (params None). Kaynak notu: CAD'de baş cebi 9,5 x 4,8 (kodda cep yok). "
         "Baş > 8 mm ise danışmana yaz.", KIM_KAYIT, "- (yalnız vida seçimi)", "Yok"),
    Olcu("KABLO_D_INCE", "Montaj / kablo",
         "İnce gri kablo (0,22 mm²) dış çapı. Kablo klips/kanal iç çapını belirler.",
         "Kablonun yalıtımlı dış çapını dış çeneyle ezmeden ölç (3 yerden ortalama).",
         f"Şimdiki {_g('KABLO_D_INCE')} (yer tutucu); kablo kanalı tasarımı 1,6 mm'ye kadar çalışır. "
         "1,6'dan büyükse danışmana yaz.", KIM_KAYIT, "- (yalnız kablo)", "Yok", kmin=0.0, kmax=1.6),
    Olcu("KOND_BACAK_ARALIK", "Montaj / kablo",
         "1000 µF kondansatör bacak aralığı ve bacak çapı.",
         "Bacak merkezleri arası mesafeyi ve bacak çapını dış çeneyle ölç; kutuya aralığı yaz, çapı 'Birim / "
         "not'a yaz.",
         f"Şimdiki {_g('KOND_BACAK_ARALIK')} / çap {_g('KOND_BACAK_D')}. Hiçbir parçayı etkilemez.", KIM_KAYIT,
         "- (yalnız kablo)", "Yok"),
    Olcu("SERVO_KABLO_D", "Montaj / kablo",
         "Servo kablosu dış çapı ve çıkış yeri.",
         "Servo kablo demetinin dış çapını (üç tel birlikte) ölç; kablonun servo gövdesinden hangi yüzden "
         "çıktığını not et.",
         f"Şimdiki {_g('SERVO_KABLO_D')}. Hiçbir parçayı etkilemez.", KIM_KAYIT, "- (yalnız kablo)", "Yok"),
    # ------------------------------------------------------------------ MENTORA (params dışı / tasarım kararı)
    Olcu("ROTIL_A", "Mentora",
         "Rotilde mafsal (top) deliği merkezinden gövde ağzına (çubuğun girdiği uç) mesafe a. Biyel çubuğu "
         "boyu L = 70 - 2a + 2e formülünden çıkar (e = her rotile giren boy, e >= 6,0).",
         "Rotili kumpasla ölç: top deliği çapı (beklenen 3) ve deliğin gövde ağzına yakın kenarından ağza "
         "uzaklık. a = bu uzaklık + delik çapı / 2. Ayrıca çubuğu rotile vidalayıp en çok kaç mm girdiğini "
         "(diş derinliği) not et.",
         "Kaynakta a ve diş derinliği yok. a ölçülmeden çubuk KESİLMEZ.", KIM_MENTOR,
         "- (parça yok; biyel çubuğu hırdavat)", "Yok"),
    Olcu("BILYE_D", "Mentora",
         "14 mm çelik bilyelerin gerçek çapı ve yuvarlaklığı (5 adet alınır, en yuvarlak 3 tanesi seçilir).",
         "Her bilyeyi 3 farklı yönde dış çeneyle ölç (çap ±0,02 mm). Farkı en küçük 3 bilyeyi seç. Kutuya "
         "seçtiğin bilyelerin ortalama çapını yaz.",
         f"Tasarım {_g('BILYE_D')} mm (r = 7). Sapma kaynakta tanımsız: 14,0'dan farklıysa danışmana yaz.",
         KIM_MENTOR, "- (parça yok; ray geometrisi bilye çapına bağlı)", "Yok"),
    Olcu("KIRIS_T", "Mentora",
         "Çıta kalınlığı (nominal 8). Kiriş altı vida boyları (M3x8, M3x20) buna bağlıdır.",
         "Çıtanın 3 yerinde 8 mm'lik kalınlığı dış çeneyle ölç, en büyüğünü yaz.",
         f"Şimdiki {_g('KIRIS_T')}. 8,0'dan farklıysa vida boyları değişebilir: danışmana yaz.", KIM_MENTOR,
         "- (vida boyu: M3x8, M3x20)", "Yok"),
    Olcu("TABAN_T", "Mentora",
         "MDF tabanın gerçek kalınlığı (nominal 18). Ahşap vidası kavraması ve parça zemini buna bağlı.",
         "MDF'nin kenarında 3 yerde kalınlığı ölç, en küçüğünü yaz.",
         f"Şimdiki {_g('TABAN_T')}. Vida kavraması MDF'de en çok 12 mm olmalı: 18'den çok farklıysa danışmana yaz.",
         KIM_MENTOR, "- (MDF; kule/ayak vida kavraması)", "Yok"),
    Olcu("SERVO_KULAK_T", "Mentora",
         "Servo kulağı kalınlığı (M4x12 boyu buna bağlı).",
         "Servo kulağının kalınlığını (kulak delikleri çevresinde) dış çeneyle ölç.",
         f"Şimdiki {_g('SERVO_KULAK_T')}. Farklıysa M4 vida boyu değişebilir: danışmana yaz.", KIM_MENTOR,
         "- (vida boyu M4x12)", "Yok"),
)

OLCU_ID = tuple(o.id for o in OLCULER)

# ------------------------------------------------------------------------------ REVİZE
REVIZE_ADIMLARI = (
    ("1", "Sen", "Kalibrasyon sayfasında ölçü kutusuna değeri, tarihi yaz; 'Alındı mı?' = Evet yap. Dosyayı "
     "KAYDET ve KAPAT (Excel açıkken güncelleme yazılamaz). Sonra Geliştirici'a şablon cümleyle haber ver "
     "(BAŞLA sayfası)."),
    ("2", "Geliştirici", "Dosyayı kopya üzerinden okur (kullanıcı dosyasına yazmaz), değeri alır. Kabul aralığı "
     "dışındaysa ya da params'taki değerden %10'dan fazla saparsa (bu rehberin çalışma kuralı) DUR, danışmana "
     "(ana oturum) yazar. Kupon sabitleri params.OLCULECEK dışındadır: önce danışmana bildirir."),
    ("3", "Geliştirici", "params.py'de yalnız ilgili sabiti günceller (CUBUK_DELIK değişirse CUBUK_OLUK_R = "
     "CUBUK_DELIK / 2 birlikte)."),
    ("4", "Geliştirici", "mechanical/ içinde: .venv/Scripts/python.exe uret.py (STL, 3MF, baski_listesi.md)."),
    ("5", "Geliştirici", ".venv/Scripts/python.exe kontrol.py: hepsi PASS olmalı (UYARI OLCULECEK satırları normal). "
     "FAIL varsa DUR, danışmana yazar."),
    ("6", "Geliştirici", "Hangi parça değişti: git status --porcelain out/stl (STL çıktısı bayt-kararlıdır, fark = "
     "yeniden basılacak parça). Yalnız CreationDate değişen out/3mf dosyalarını git checkout -- <dosya> ile "
     "geri alır."),
    ("7", "Geliştirici", "takip_kayit.py'ye kaydı ekler: sabit, yeni değer, tarih, yeniden basılacak parçalar."),
    ("8", "Geliştirici", ".venv/Scripts/python.exe bambu_proje.py --dogrula --dilim-dizini <geçici klasör>: dilim "
     "hatasız olmalı. Bu adım BASKI_TAKIP.xlsx'i de yeniler: girdilerin korunur, 'Yeniden bas' listesi "
     "güncellenir."),
    ("9", "Geliştirici", "Commit (yalnız yerel, dal dev, push yok, git add -A yok): dosyaları tek tek ekler, "
     "git commit -m \"...\" -- <yollar>."),
    ("10", "Geliştirici", "Sana kısa özet verir: işlenen değer, yeniden basılacak parçalar. Excel'i aç, 'Parça "
     "Kataloğu' ve 'Parça Takibi' sayfasında 'Yeniden bas' sütununa bak."),
)
REVIZE_NOT = ("out/olculecek/ klasöründeki kopyalar revizyondan sonra eskiyebilir: onların yenilenmesi "
              "danışmana ait. Kalan her şüphede DUR ve danışmana yaz.")

# ------------------------------------------------------------------------------ MENTORA ŞABLON CÜMLELERİ
SABLONLAR = (
    ("Kupon ölçtüm", "T1 kuponu ölçtüm (PLA): 3 mm çubuk deliği için 3,2 mm geçti; 623ZZ için 10,2 mm; "
     "M3 için 3,2 mm; M4 için 4,4 mm. Kalibrasyon sayfasına yazdım, dosyayı kapattım."),
    ("ABS kuponu ölçtüm", "ABS kuponunu ölçtüm: çubuk 3,2; 623ZZ 10,2; M3 3,2; M4 4,4. PLA ile fark: "
     "[yok / şu kadar]."),
    ("Parça ölçüsü", "Çıtayı ölçtüm: 3 noktada 21,0 / 21,1 / 21,0 mm (en büyük 21,1), kalınlık 8,0 mm. "
     "KIRIS_G için Kalibrasyon sayfasına yazdım."),
    ("Ürün geldi", "[Ürün adı] geldi, ölçülerini Kalibrasyon sayfasına yazdım. Sıradaki basılabilir plaka hangisi?"),
    ("Baskı bitti", "[Plaka adı] bitti, kupon/parça kontrollerini yaptım: [sonuç]. Takip sayfasını 'Basıldı' yaptım."),
    ("Baskı sorunu", "[Plaka/parça] basılırken [ne oldu] (örn. köşe kalktı / köprü sarktı / dilim uyarısı). "
     "Sorun Giderme sayfasındaki [satır] işe yaramadı."),
    ("Montaj sorusu", "Montaj adımı [M12]'de [ne yaptım], [ne gördüm]. Kabul ölçüsü [x], ölçtüğüm [y]."),
    ("Ölçü şüphesi", "[Madde] için ölçtüğüm değer kabul aralığının dışında: [değer]. Parçayı basmadım."),
)

# ------------------------------------------------------------------------------ SORUN GİDERME
SORUNLAR = (
    ("Kupon deliği çok sıkı (çubuk/vida/rulman girmiyor)", "Delik payı küçük kalmış ya da yazıcı delik çapını "
     "küçük bastı.", "Bir sonraki büyük kupon deliğini dene. Oturan en küçük değeri Kalibrasyon sayfasına yaz. "
     "Hepsi sıkıysa gerçek parçayı basma; Geliştirici ±0,05 adımlı yeni kupon hazırlar. Ray pim deliği hafif sıkıysa "
     "3 mm matkapla elle, yavaş, PLA'yı ısıtmadan düzeltilebilir (baski-plani önerisi).", "Kupon sonucu ve "
     "denenen delikler"),
    ("Kupon deliği çok gevşek (oynuyor)", "Pay büyük kalmış.", "Oynamadan oturan en küçük deliği yaz. Hepsi "
     "gevşekse aynı şekilde yeni kupon gerekir: gerçek parçaya geçme.", "Kupon sonucu"),
    ("Rulman yuvaya girmiyor ya da yuvayı çatlatıyor", "Yuva fazla sıkı (RULMAN_YUVA).", "Zorlama. Kuponda "
     "10,1 / 10,2 / 10,3 değerlerinden hangisinde pürüzsüz döndüğüne bak. Çatlayan parçayı yeniden basmak "
     "gerekir (yatak bloğu küçük ve ucuz).", "Hangi yuva, çatlak var mı"),
    ("Rulman yuvada gevşek, oynuyor", "Yuva fazla büyük.", "Daha küçük kupon yuvasını yaz. Geçici çözüm: "
     "kalıcı değil; bloğu yeniden bas.", "Kupon sonucu"),
    ("Parça çarpık / kenarı tablodan kalkıyor (ABS)", "ABS çeker; uzun parçalar (servo yatağı 178 mm) burulur.",
     "ABS yalnız P1S kapalı odada, kapak kapalı basılır. Projede brim 5 mm verilmiştir: kaldırma. Tablayı "
     "temizle. Dolgu %40 ve üstü.", "Hangi parça, kaç mm kalktı"),
    ("Parça çarpık (PLA, uzun ray/tünel)", "Tabla kirli ya da uzun parça kenardan kalkıyor.", "Tablayı "
     "temizle. Ray ve tünel brimsiz, tek başına bir plakadadır (brim koyarsan sığmaz); önizlemede ilk "
     "katman geniş ve düz olmalı.", "Hangi plaka"),
    ("Ray yüzeyi pürüzlü / çizgili", "Ray yüzeyi kritiktir (bilye üstünden geçer).", "Ray 0,16 mm katmanla "
     "basılır; profili değiştirme. Tabla temiz, nozul temiz olsun. Yüzeye zımpara VURMA (tel kanalı ve "
     "omuz bozulur); çapak yalnız kenarlardan alınır. Pürüz ölçüyü bozuyorsa T3'te Δ'ya bak ve danışmana yaz.",
     "Fotoğraf"),
    ("Tel yatağından kayıyor / duvara yaslanmıyor", "Yatak tabanı tel alt yüzünde, dış duvar tel eksenine kadar; "
     "baskı toleransı yatağı ~0,1 mm genişletir.", "Teli iki uçtan klemensle gerdir; bilye teli zaten dışa-aşağı iter. "
     "Duvar kopuk ya da taban dalgalıysa danışmana yaz (yeniden basılır; yatağı eğe/zımparayla kurcalama).", "Tel ve ray fotoğrafı"),
    ("Dilimleme uyarısı (floating cantilever vb.) ya da Bambu Studio'da parça yan yatık", "Parça yönü bilerek "
     "verilmiştir (yatak blokları +90/-90, kafes ve tünel ters).", "Projedeki 3MF'yi (01..05) aç, "
     "'yüzeye yatır' ve otomatik yönlendirme KULLANMA, ölçek %100. STL yerine 3MF kullan. Uyarı çıkıyorsa "
     "danışmana yaz.", "Uyarı metni, hangi proje/plaka"),
    ("g_uc_blok_tof köprüsü sarktı", "13 mm pencere köprüsü ilk denemede destek OLMADAN basılır.", "İkinci "
     "denemede yalnız çerçeveye destek ver; 13 mm pencere temiz kalmalı.", "Fotoğraf"),
    ("j_bilye_kafesi pimi kırıldı", "Dik pim katman çizgisinden kırılgan.", "İkinci (yedek) kafesi kullan. "
     "Kafes ucuzdur (~3 g, ~0,2 sa).", "-"),
    ("Plastiğe vidalanan M3 çatlıyor ya da dönüyor (kılavuz delik)", "Kılavuz delik Ø2,6; vida zorla sürülmüş.",
     "Vidayı yavaş ve dik sür; ilk girişte tersine yarım tur geri al. Ahşap kirişte pilot çapı kaynakta yok: "
     "artık çıtada deneyerek seç.", "Hangi parça/vida"),
    ("Kule vidası MDF'yi yarıyor", "Pilot delik yok/küçük ya da kenara çok yakın.", "Pilot Ø2,5-3,0, derinlik "
     "en çok 12 mm (MDF 18). Delik işaretini MDF Taban sayfasındaki konumdan al.", "Hangi delik"),
    ("Menteşe sıkı ya da kiriş yatıyor", "Rulman yuvası/mil hizası, ara bilezik, denge (T8).", "Önce rulmanları "
     "tek başına çevir. Mil eksenden kaçıksa kuleleri gevşetip hizala. Oyun varsa pul/somunu kademeli sık. Kiriş "
     "bir yana yatıyorsa yönü ve açıyı danışmana yaz.", "T8 ölçümleri"),
    ("BASKI_TAKIP.xlsx'te 'okunamadı' uyarısı", "Dosya bozuk ya da yarım yazılmış.", "Dosyaya DOKUNMA, "
     "kopyasını al. Geliştirici dosyayı değiştirmez; kopyadan girdilerini kurtarıp yeni dosyayı yazar.", "Uyarı metni"),
    ("Excel güncellenmiyor ('Excel'de açık olabilir' uyarısı)", "Dosya açıkken yazılamaz.", "Excel'i kapat, "
     "geliştiriciden yenilemesini iste; girdilerin değişmez.", "-"),
)
