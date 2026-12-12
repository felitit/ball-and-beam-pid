"""Montaj kılavuzu (IKEA/LEGO tarzı PDF) adım verisi. Saf veri; kilavuz.py okur.

Kaynaklar: takip_veri_montaj.MONTAJ (M01-M29, C01-C07; özgün kimlikler her adımda küçük yazılır),
docs/mekanik/kablolama.md §1, §7-§10, docs/mekanik/kablolama.md §2.4 ve §8, out/gorsel/kablo/KABLO_LEJANT.md,
out/baski_listesi.md. Sıra fiziksel yapım sırasıdır (güç testi servo kolu ve biyelden ÖNCE).
Referans poz r_b = 200 mm (x_mil = 170 mm); 250 deliği kullanılmaz.
"""

from dataclasses import dataclass

# ------------------------------------------------------------------------------------------ katalog
# kod -> (ad, tür, küçük resim kaynağı). tür: basili | vida | diger.
# küçük resim: ("stl", dosya) | ("mesh", (parça adları)) | ("svg", şekil, boy_mm, cap_mm)
KATALOG = {
    # basılı parçalar (out/stl)
    "b_mentese_kule": ("Menteşe kulesi", "basili", ("stl", "b_mentese_kule")),
    "b_ara_bilezik": ("Ara bilezik", "basili", ("stl", "b_ara_bilezik")),
    "b_yatak_blogu_arti": ("Yatak bloğu (arka)", "basili", ("stl", "b_yatak_blogu_arti")),
    "b_yatak_blogu_eksi": ("Yatak bloğu (ön)", "basili", ("stl", "b_yatak_blogu_eksi")),
    "c_servo_yatagi": ("Servo yatağı (ABS)", "basili", ("stl", "c_servo_yatagi")),
    "c_servo_kolu_adaptoru": ("Servo kolu adaptörü (ABS)", "basili", ("stl", "c_servo_kolu_adaptoru")),
    "d_ayar_kolu": ("Ayar kolu (ABS)", "basili", ("stl", "d_ayar_kolu")),
    "e_ray_tasiyici": ("Ray taşıyıcı", "basili", ("stl", "e_ray_tasiyici")),
    "e_tel_kelepce": ("Tel kelepçesi", "basili", ("stl", "e_tel_kelepce")),
    "f_tavan_tuneli": ("Tavan tüneli", "basili", ("stl", "f_tavan_tuneli")),
    "g_uc_blok_tampon": ("Uç blok – tampon (sağ)", "basili", ("stl", "g_uc_blok_tampon")),
    "g_uc_blok_tof": ("Uç blok – ToF (sol)", "basili", ("stl", "g_uc_blok_tof")),
    "g_limit_ayagi": ("Limit ayağı (tek)", "basili", ("stl", "g_limit_ayagi")),
    "g_limit_kopru": ("Limit köprüsü", "basili", ("stl", "g_limit_kopru")),
    "g_limit_cifti": ("Limit çifti", "basili", ("stl", "g_limit_cifti")),
    "g_tampon_pedi": ("Tampon pedi", "basili", ("stl", "g_tampon_pedi")),
    "g_tof_halka": ("ToF halkası", "basili", ("stl", "g_tof_halka")),
    "h_esp32_plaka": ("ESP32 plakası", "basili", ("stl", "h_esp32_plaka")),
    "h_xh_plaka": ("XH-M401 plakası", "basili", ("stl", "h_xh_plaka")),
    "h_kablo_tutucu": ("Kablo tutucu (C halka)", "basili", ("stl", "h_kablo_tutucu")),
    "h_kiris_kablo_klipsi_a": ("Kiriş klipsi a", "basili", ("stl", "h_kiris_kablo_klipsi_a")),
    "h_kiris_kablo_klipsi_b": ("Kiriş klipsi b", "basili", ("stl", "h_kiris_kablo_klipsi_b")),
    "h_kablo_dikme": ("Kablo dikmesi", "basili", ("stl", "h_kablo_dikme")),
    "h_kablo_kanali_a": ("Ön oluk a (kapaklı)", "basili", ("stl", "h_kablo_kanali_a")),
    "h_kablo_kanali_b": ("Ön oluk b (açık)", "basili", ("stl", "h_kablo_kanali_b")),
    "h_kablo_kanali_kapak": ("Oluk kapağı", "basili", ("stl", "h_kablo_kanali_kapak")),
    "h_kablo_gromet": ("Gromet kovanı", "basili", ("stl", "h_kablo_gromet")),
    "h_taban_ayagi": ("Taban ayağı", "basili", ("stl", "h_taban_ayagi")),
    "j_bilye_kafesi": ("Bilye kafesi (kalibrasyon)", "basili", ("stl", "j_bilye_kafesi")),
    "a_test_kuponu": ("Test kuponu", "basili", ("stl", "a_test_kuponu")),
    # bağlantı elemanları (1:1 çizilir)
    "V414": ("Ahşap vidası Ø4×14", "vida", ("svg", "ahsap", 14, 4)),
    "M3x8": ("M3×8 imbus", "vida", ("svg", "imbus", 8, 3)),
    "M3x8KK": ("M3×8 kendinden kılavuzlu", "vida", ("svg", "kk", 8, 3)),
    "M3x12": ("M3×12 imbus", "vida", ("svg", "imbus", 12, 3)),
    "M3x16": ("M3×16 imbus", "vida", ("svg", "imbus", 16, 3)),
    "M3x20": ("M3×20 imbus", "vida", ("svg", "imbus", 20, 3)),
    "M3x25": ("M3×25 imbus", "vida", ("svg", "imbus", 25, 3)),
    "M3x55": ("M3×55 imbus (menteşe mili)", "vida", ("svg", "imbus", 55, 3)),
    "M4x12": ("M4×12 imbus", "vida", ("svg", "imbus", 12, 4)),
    "S_M3": ("M3 somun", "vida", ("svg", "somun", 0, 3)),
    "P_M3": ("M3 pul", "vida", ("svg", "pul", 0, 3)),
    "S_M4": ("M4 somun", "vida", ("svg", "somun", 0, 4)),
    "P_M4": ("M4 pul", "vida", ("svg", "pul", 0, 4)),
    "PIM": ("Geçme pimi Ø3×16 (ahşap dübel)", "vida", ("svg", "pim", 16, 3)),
    "KB": ("Kablo bağı 2,5×100", "vida", ("svg", "kablobagi", 0, 0)),
    # diğer satın alınan / elde olan
    "MDF": ("MDF taban 700×140×18", "diger", ("mesh", ("taban",))),
    "CITA": ("Çıta 8×21 mm (500 mm kesilir)", "diger", ("mesh", ("kiris",))),
    "CUBUK": ("Pirinç çubuk Ø3×505 (kesilmez)", "diger", ("svg", "cubuk", 0, 0)),
    "TEL": ("Ni80 tel 28 GA (0,32 mm)", "diger", ("svg", "tel", 0, 0)),
    "BILYE": ("Çelik bilye Ø14", "diger", ("mesh", ("bilye",))),
    "RUL": ("623ZZ rulman 3×10×4", "diger", ("mesh", ("rulman_623ZZ_1",))),
    "KLEMENS": ("2'li klemens 5,08 mm", "diger", ("mesh", ("klemens_arti",))),
    "SERVO": ("MG996R servo", "diger", ("mesh", ("servo_MG996R",))),
    "BOYNUZ": ("Servo boynuzu + vidaları (kutudan)", "diger", ("mesh", ("servo_boynuz",))),
    "ROTIL": ("M3 rotil", "diger", ("mesh", ("rotil_M3_kol", "rotil_saplama_kol"))),
    "DISLI": ("M3 dişli çubuk (DIN 975)", "diger", ("svg", "cubuk", 0, 0)),
    "TOF": ("VL53L0X kartı (CJMCU-530)", "diger", ("mesh", ("tof_VL53L0X_kart", "tof_VL53L0X_sensor",
                                                           "tof_VL53L0X_baslik"))),
    "BB": ("Breadboard + ESP32 + ADS1115", "diger", ("mesh", ("breadboard", "esp32_kart", "esp32_basliklar",
                                                           "esp32_WROOM_modul", "esp32_USB", "ads1115_kart",
                                                           "ads1115_baslik", "ads1115_cip"))),
    "XH": ("XH-M401 buck regülatör", "diger", ("mesh", ("xh_m401_kart", "xh_m401_role", "xh_m401_klemens"))),
    "KOND": ("1000 µF 16 V kondansatör", "diger", ("mesh", ("kondansator_1000uF", "kondansator_bacak"))),
    "KECE": ("Yapışkanlı keçe ped", "diger", ("svg", "kece", 0, 0)),
    "KABLO": ("İnce kablo 0,22 mm² (tel, lejant renginde)", "diger", ("svg", "tel", 0, 0)),
    "KALIN": ("Kalın kablo 0,5-0,75 mm² (tel)", "diger", ("svg", "tel", 0, 0)),
    "BASLIK": ("Erkek pin başlık 3'lü (servo ara kablosu)", "diger", ("svg", "baslik", 0, 0)),
    "R22": ("22 Ω 0,5 W direnç", "diger", ("svg", "direnc", 0, 0)),
    "R1M": ("1 MΩ direnç (ya da 100 kΩ)", "diger", ("svg", "direnc", 0, 0)),
    "C100N": ("100 nF seramik kondansatör", "diger", ("svg", "seramik", 0, 0)),
    "ADAPTOR": ("12 V 2 A adaptör", "diger", ("svg", "adaptor", 0, 0)),
    "USB": ("Micro USB veri kablosu", "diger", ("svg", "usb", 0, 0)),
}

# kiriş grubu (tezgâhta kurulur, menteşe adımında tabana geçer)
KIRIS_GRUBU = frozenset({
    "kiris", "tasiyici_arti", "tasiyici_eksi", "tunel_arti", "tunel_eksi", "iletken_cubuk_3mm", "tel_Ni80_0.32mm",
    "yatak_blogu_arti", "yatak_blogu_eksi", "ayar_kolu", "uc_blok_tampon", "uc_blok_tof", "tel_kelepce_arti",
    "tel_kelepce_eksi", "tampon_pedi_kiris", "tof_halka", "kablo_klips_a_1", "kablo_klips_a_2", "kablo_klips_a_3",
    "kablo_klips_a_4", "kablo_klips_b_1", "kablo_klips_b_2", "klemens_arti", "klemens_eksi", "bilye",
    "rulman_623ZZ_1", "rulman_623ZZ_2", "tof_VL53L0X_kart", "tof_VL53L0X_sensor", "tof_VL53L0X_baslik",
})

KIRIS_KABLOLARI = ("K08", "K09", "K10", "K11", "K12", "K14", "K16", "K18")
GUC_KABLOLARI = ("K01", "K02", "K04", "K05", "K21", "K22")
MANTIK_KABLOLARI = ("K03", "K06", "K07", "K13", "K15", "K17", "K19")


@dataclass(frozen=True)
class Gorsel:
    gorus: str = "iso"
    odak: tuple = ()            # kamera bu parçalara göre çerçevelenir (boş: yeni parçalar, o da yoksa hepsi)
    pay: float = 1.10
    kayma: tuple = ()           # ((parça, (dx, dy, dz)), ...) patlatılmış görünüm; ok otomatik
    dosya: str = ""             # hazır görsel (mechanical/'a göre yol) ya da "@ad" özel üretim
    kablolar: tuple = ()        # çizilecek kablolar (K..), lejant renginde
    gizle: tuple = ()           # bu görselde gösterilmeyecek parçalar
    sadece: tuple = ()          # verilirse bu görselde yalnız bu parçalar çizilir
    alt_yazi: str = ""


@dataclass(frozen=True)
class Adim:
    kaynak: str                 # özgün kimlik (takip_veri_montaj / kablolama.md / SPEC)
    bolum: str
    baslik: str
    yeni: tuple = ()            # bu adımda takılan parçalar (montaj meshi adları)
    malzeme: tuple = ()         # ((adet, katalog kodu), ...)
    talimat: tuple = ()
    kontrol: str = ""
    dikkat: tuple = ()
    gorseller: tuple = (Gorsel(),)
    mod: str = "taban"          # taban | tezgah | sadece
    goster: tuple = ()          # mod == "sadece" iken gösterilecek parçalar
    kiris_tabana: bool = False  # bu adımla kiriş grubu tabana geçer
    test: str = ""
    alet: str = ""
    delik: tuple = ()           # MDF delik kimliği önekleri (takip_veri_montaj.Delik.id): föy numarasıyla listelenir
    kablo: tuple = ()           # bu adımda kesilip bağlanan kablolar (K..): kesim boyu lejanttan


def _k(parca: str, d: tuple) -> tuple:
    return (parca, d)


# ============================================================================================ ADIMLAR
ADIMLAR = (
    # ---------------------------------------------------------------- 0 HAZIRLIK
    Adim("M01", "0 · Hazırlık", "Parçaları temizle ve ayır",
         talimat=(
             "Basılı her parçanın alt kenarındaki fil ayağını ve delik ağzındaki çapağı maket bıçağı / zımpara ile al.",
             "Ray taşıyıcının ve tavan tünelinin bilye yüzeyine (tel yatağı, oluk) DOKUNMA, zımparalama.",
             "Parçaları bölümlere göre gruplara ayır: taban, kiriş, menteşe, servo, limit, elektronik, kablo.",
             "Yedekleri (gromet, tutucu, klips, ped, bilezik, bilye kafesi) ayrı bir poşete koy.",
             "Vida torbasını 'Bağlantı elemanları' sayfasındaki 1:1 çizimlerle karşılaştırarak say.",
         ),
         kontrol="Çapak yok, ray yüzeyi bozulmamış, vida sayıları liste ile aynı.",
         gorseller=(Gorsel(dosya="@baskili_kolaj"),), mod="sadece", alet="maket bıçağı, zımpara"),

    # ---------------------------------------------------------------- 1 TABAN
    Adim("M02", "1 · Taban", "MDF tabanı kontrol et ve işaretle",
         yeni=("taban",), malzeme=((1, "MDF"),),
         talimat=(
             "Boyları ölç: uzun kenar 700, kısa kenar 140 mm. Kenarlar dik ve düz olmalı.",
             "Kalınlığı kumpasla 3 yerden ölç (beklenen ~18 mm); xlsx Kalibrasyon sayfasında TABAN_T kutusuna yaz.",
             "Üst yüzün bir köşesine büyük 'A', yüzüne 'ÜST' yaz: A = SOL uç + ÖN kenar köşesi.",
             "Bu kılavuzda yönler hep aynı: makinenin ÖNÜNDE dur (kablo oluğu ve servo sana bakar). Senin solun = SOL "
             "(ToF ucu), sağın = SAĞ (servo/tampon ucu), arkada kalan taraf = ARKA (ESP32 tarafı).",
         ),
         kontrol="Kalınlık 18 mm civarında; sapma 0,5 mm'den büyükse not al.",
         gorseller=(Gorsel(gorus="iso", pay=1.05),), alet="kumpas, çelik cetvel, kalem"),

    Adim("M03", "1 · Taban", "Üst yüz deliklerini işaretle",
         talimat=(
             "MDF_MARANGOZ.pdf sayfa 1'i (üst yüz) yanına al. Bütün ölçüler A köşesinden, delik MERKEZİNE.",
             "Önce uzun kenar boyunca (1. sayı), sonra kısa kenar boyunca (2. sayı) ölçüp kalemle artı işareti koy.",
             "Kule, limit ayağı, ESP plakası gibi parçaları tahtaya koyup deliklerinden işaretlemek şablon yerine geçer: "
             "işaret ile tablodaki sayı en çok 0,5 mm farklı olmalı.",
             "Ø12 (koyu mavi) ve Ø8 (turkuaz) kablo deliklerini farklı işaretle: bunlar BOYDAN BOYA delinecek.",
         ),
         kontrol="32 üst yüz işareti (Ü1-Ü32) tamam; her biri tablodan ≤ 0,5 mm sapıyor.",
         gorseller=(Gorsel(dosya="out/bambu/mdf/MDF_MARANGOZ_1.png", alt_yazi="MDF_MARANGOZ.pdf, sayfa 1 – üst yüz"),),
         mod="sadece", alet="çelik cetvel, kumpas, kalem / çivi"),

    Adim("M04 + C01", "1 · Taban", "Delikleri del, grometleri tak",
         yeni=("kablo_gromet_g1", "kablo_gromet_g2a"), malzeme=((2, "h_kablo_gromet"),),
         talimat=(
             "Ø3 matkap ucuna 12 mm'de bant sar. Pilot deliklerini bu derinlikte KÖR del (MDF'yi delip geçme). "
             "Matkap dik, yavaş.",
             "Arka kenara 4,5 mm yakın ESP köşe deliklerinde MDF yarılabilir: küçük uçla başla.",
             "Ø12 ile G1 ve G2a'yı, Ø8 ile G2b ve G3'ü BOYDAN BOYA del. Çıkış yüzüne artık tahta daya (patlamasın).",
             "Ø8 deliklerin ağzını zımparala (kablo yalıtımını keser).",
             "Gromet kovanını flanş ÜSTTE olacak şekilde Ø12 deliklere (G1, G2a) bastır.",
         ),
         kontrol="Delikler dik, kenar yarılmamış; kovan deliğe elle giriyor (0,4 mm pay), iç Ø9.",
         dikkat=("Pilot derinliği en çok 12 mm: alt yüzden de vida girecek, derin delersen iki vida çarpışır.",),
         gorseller=(Gorsel(gorus="ust", odak=("taban",), pay=1.03, alt_yazi="Üstten: G1 (sol) ve G2a (sağ) grometleri"),
                    Gorsel(gorus="iso", odak=("kablo_gromet_g1", "kablo_gromet_g2a"), pay=1.4,
                           kayma=(_k("kablo_gromet_g1", (0, 0, 40)), _k("kablo_gromet_g2a", (0, 0, 40))),
                           alt_yazi="Kovanı flanş üstte bastır")),
         alet="matkap, Ø3 / Ø8 / Ø12 uç, bant, zımpara",
         delik=("G",), kablo=()),

    Adim("C02", "1 · Taban", "Ayakları ve alt kablo tutucularını ALT yüze vidala",
         yeni=("kablo_ayak_1", "kablo_ayak_2", "kablo_ayak_3", "kablo_ayak_4",
               "kablo_alt_tutucu_1", "kablo_alt_tutucu_2", "kablo_alt_tutucu_3"),
         malzeme=((4, "h_taban_ayagi"), (3, "h_kablo_tutucu"), (14, "V414"), (4, "KECE")),
         talimat=(
             "Tabanı, üst yüzü çizilmesin diye temiz bir örtü üstünde TERS çevir.",
             "Konumlar MDF_MARANGOZ.pdf sayfa 2'de (alt yüz). Ters çevirince ön-arka ayna olur: işaretlemeyi o sayfadan yap.",
             "4 ayağı (fincan ağzı aşağı) köşelere, 3 kablo tutucuyu halkası AŞAĞI ve kablo yolu doğrultusunda olacak "
             "şekilde vidala (her parçaya 2 vida).",
             "Pilotlar yine en çok 12 mm. Ayakların altına keçe ped yapıştır.",
         ),
         kontrol="Taban masada sallanmıyor; tutucu halkaları G1→G2a ve G3→G2b hattında.",
         gorseller=(Gorsel(gorus="iso_alt", pay=1.05,
                           kayma=tuple(_k(f"kablo_ayak_{i}", (0, 0, -35)) for i in range(1, 5))
                           + tuple(_k(f"kablo_alt_tutucu_{i}", (0, 0, -35)) for i in range(1, 4))),
                    Gorsel(gorus="alt", odak=("taban",), pay=1.03,
                           alt_yazi="Alttan bakış: taban uzun kenarı etrafında ters çevrildi (sol-sağ aynı, ön kenar "
                                    "yukarıda)")),
         alet="matkap, tornavida",
         delik=("AYAK", "ALT"), kablo=()),

    # ---------------------------------------------------------------- 2 KULELER
    Adim("M05", "2 · Menteşe kuleleri", "Menteşe kulelerini tabana vidala",
         yeni=("mentese_kule_arti", "mentese_kule_eksi"), malzeme=((2, "b_mentese_kule"), (4, "V414")),
         talimat=(
             "İki kule AYNI parçadır: ön taraftakini 180° çevirerek kullan.",
             "Flanş kulenin İÇ tarafındadır, duvar dışta kalır.",
             "Her kuleyi 2 vidayla tabanın ortasındaki deliklere vidala. Aşırı sıkıp MDF'yi ezme.",
             "Hizalama: M3×55 cıvatayı (ya da 3 mm çubuğu) iki kulenin mil deliğinden birlikte geçir, sonra çıkar.",
         ),
         kontrol="İki kulenin iç yüzleri arası 32,0 mm, paralel ve dik; cıvata iki delikten zorlanmadan geçiyor.",
         gorseller=(Gorsel(gorus="iso", odak=("mentese_kule_arti", "mentese_kule_eksi"), pay=2.3,
                           kayma=(_k("mentese_kule_arti", (0, 0, 60)), _k("mentese_kule_eksi", (0, 0, 60)))),),
         alet="tornavida, kumpas",
         delik=("KULE",), kablo=()),

    # ---------------------------------------------------------------- 3 KİRİŞ (TEZGÂHTA)
    Adim("M06", "3 · Kiriş (tezgâhta)", "Çıtayı 500 mm kes",
         yeni=("kiris",), malzeme=((1, "CITA"),), mod="tezgah",
         talimat=(
             "240 cm çıtadan 500 mm kes; iki ucu gönyeyle dik olsun.",
             "Kiriş 8 mm kalınlık DÜŞEY, 21 mm genişlik YATAY durur.",
             "Genişlik ve kalınlığı 3 yerden ölç, Kalibrasyon sayfasına KIRIS_G, KIRIS_T olarak yaz.",
         ),
         kontrol="Boy 500 mm, uçlar dik.",
         gorseller=(Gorsel(gorus="iso", pay=1.05),), alet="testere + gönye, zımpara, kumpas"),

    Adim("M07 + C06", "3 · Kiriş (tezgâhta)", "Ray taşıyıcıları birleştir, kirişe tak, a klipslerini ekle",
         yeni=("tasiyici_arti", "tasiyici_eksi", "kablo_klips_a_1", "kablo_klips_a_2", "kablo_klips_a_3",
               "kablo_klips_a_4"),
         malzeme=((2, "e_ray_tasiyici"), (4, "h_kiris_kablo_klipsi_a"), (2, "PIM"), (4, "M3x12"), (4, "M3x16")),
         mod="tezgah",
         talimat=(
             "İki taşıyıcıyı uç uca, pim deliklerinden 2 pimle birleştir (her pim 8 + 8 mm girer).",
             "İki parça AYNI YÖNDE durur: çubuk oluğu ikisinde de ARKA tarafta. Birini 180° ÇEVİRME; oluklar hizalı.",
             "Çıtayı eteklerin arasına kaydır. Arka etekteki 4 deliğe M3×12 vidala (yatay, kirişe).",
             "Ön etekteki 4 deliğe önce klips a'nın plakasını koy, sonra M3×16 ile birlikte vidala. Klips halkasının "
             "açık yüzü YUKARI bakar.",
             "Ahşaba pilot: önce artık çıta parçasında M3 deneyerek pilot çapını seç, asıl kirişte deneme yapma.",
         ),
         kontrol="Taşıyıcı kirişte sallanmıyor, birleşimde basamak yok; klipsler elle döndürülemiyor.",
         dikkat=("Önce DENE: vidalamadan çıtayı eteklerin arasına kaydır (ray iç genişliği = çıta + 0,4 mm). Girmiyor ya da "
                 "belirgin oynuyorsa DUR, KIRIS_G'yi ölçüp yaz: ray ve tünelin yeniden basılması (~6 sa) erken karar ister.",
                 "Klips 0,5 N yanal yükte dönerse altına 12×20 mm çift taraflı bant ekle."),
         gorseller=(Gorsel(gorus="iso", pay=1.05,
                           kayma=(_k("tasiyici_arti", (40, 0, 35)), _k("tasiyici_eksi", (-40, 0, 35)))
                           + tuple(_k(f"kablo_klips_a_{i}", (0, -35, 0)) for i in range(1, 5))),
                    Gorsel(gorus="iso", odak=("kablo_klips_a_3",), pay=3.0,
                           kayma=(_k("kablo_klips_a_3", (0, -30, 0)),), alt_yazi="Klips a: etek vidasıyla birlikte")),
         test="T2", alet="imbus takımı, matkap, kumpas"),

    Adim("M08", "3 · Kiriş (tezgâhta)", "Pirinç çubuğu (505 mm) arka oluğa yatır",
         yeni=("iletken_cubuk_3mm",), malzeme=((1, "CUBUK"),), mod="tezgah",
         talimat=(
             "Çubuğu KESME: 505 mm'nin tamamı kullanılır. Uçlarını eğele, çapak kalmasın.",
             "Çubuğu düz bir yüzeyde yuvarla: eğriyse ya da takılıyorsa kullanma.",
             "Çubuğu arka oluğa yatır: SOL ucu kirişin sol ucuyla aynı hizada, SAĞ ucu kirişten 5 mm "
             "taşar (tampon plakasıyla arasında ~1 mm kalır).",
             "Lehim YOK: çubuk ADS1115'in A0 girişine gider ve akım taşımaz, sıkı bir mekanik temas yeter.",
         ),
         kontrol="Çubuk oluğa tam yatıyor, uçtan uca düz; sol uç kirişle hizalı, sağda 5 mm taşıyor.",
         gorseller=(Gorsel(gorus="iso_arka", pay=1.05, kayma=(_k("iletken_cubuk_3mm", (0, 0, 30)),)),),
         alet="eğe, çelik cetvel",
         delik=(), kablo=()),

    Adim("M09", "3 · Kiriş (tezgâhta)", "Uç bloklarını tak, çubuk kablosunu (K12) bağla",
         yeni=("uc_blok_tampon", "uc_blok_tof"),
         malzeme=((1, "g_uc_blok_tampon"), (1, "g_uc_blok_tof"), (8, "M3x8"), (1, "KABLO"), (1, "KB")),
         mod="tezgah",
         talimat=(
             "Resimli anlatım: ⟦K-U⟧. K12'nin ucunu 15 mm soy. Bakır telleri yayıp çubuğun SON 2,5 mm'sine TEK KAT, üst üste bindirmeden, sıkıca "
             "sar; artan telleri kes. Sarım 2,5 mm'den geriye taşmasın.",
             "Tampon bloğunu SAĞ uca, ToF bloğunu SOL uca kaydır; alt kollar kirişin ALTINA girer. 4'er M3×8 ALTTAN "
             "kirişe (baş cebi var). Delik açmak YOK.",
             "K12'yi, çubuk ucu ile plaka arasındaki 6 mm aralıkta plakanın iç yüzüne yaslayarak, çubuk seviyesinde ya da "
             "altında ARKAYA doğru götür ve aralığın arka yanından dışarı çıkar.",
             "Dışarıda kabloyu plakanın arka kenarından dolaştırıp dış yüzden ön tarafa al; kablo bağıyla b klipsine "
             "tuttur (sarım çekilmesin).",
         ),
         kontrol="Plaka kiriş eksenine dik; K12 ile çubuğun sol ucu arası süreklilik var; bilye sağ uçta tampona "
                 "dayanınca sarıma ve kabloya sürtmüyor.",
         dikkat=("Kablo aralıkta çubuğun üstüne çıkmasın: çubuk seviyesinde ve plakaya yaslı giderse bilyeden ≥ 3 mm "
                 "uzakta kalır. Sarım tek kat ve yalnız son 2,5 mm.",),
         gorseller=(Gorsel(gorus="iso", pay=1.05,
                           kayma=(_k("uc_blok_tampon", (45, 0, 0)), _k("uc_blok_tof", (-45, 0, 0)))),),
         alet="imbus takımı, kablo soyucu, yan keski",
         kablo=("K12",)),

    Adim("M10", "3 · Kiriş (tezgâhta)", "Tampon pedi, ToF halkası ve ToF kartı",
         yeni=("tampon_pedi_kiris", "tof_halka", "tof_VL53L0X_kart", "tof_VL53L0X_sensor", "tof_VL53L0X_baslik"),
         malzeme=((1, "g_tampon_pedi"), (1, "g_tof_halka"), (1, "TOF"), (4, "KABLO")), mod="tezgah",
         talimat=(
             "Pedi tampon bloğunun cebine bastır (cep Ø5,2, ped Ø5: 2 mm girer, 1 mm dışarıda kalır).",
             "ToF halkasını ToF bloğunun pencere çıkıntısına oturt (bilyenin pencereye girmesini önler).",
             "Kartı koymadan ÖNCE 4 kabloyu (boylar: Kablo kutusu) kartın ARKA yüzünden pedlere lehimle, başlık takma: "
             "VIN ← turuncu K08, GND ← siyah K18, SCL ← sarı K16, SDA ← mavi K14 (kartın üstündeki yazıya göre). "
             "Resimli anlatım: ⟦K-U⟧.",
             "Kart KİRİŞE DİK durur ve en uçtaki duvarın cebine DIŞARIDAN (arka taraftan) itilir. Sensörlü yüz içeri, "
             "kirişe ve halkaya bakar; PİNLER AŞAĞIDA. Kart öndeki 0,8 mm dudağa yaslanınca durur.",
             "Cep kartı kendisi ortalar (karttan her yönde 0,25 mm büyük): elle hizalama yok. Arka yüzdeki parçalar ve "
             "kablolar açıkta kalır; kartı arkadan bir şerit bantla ya da bir damla sıcak silikonla tuttur.",
         ),
         kontrol="Ped cebinde oynamıyor. Kart dudağa düz yaslanmış (eğik değil); halkanın içinden bakınca sensör çipi görünüyor.",
         gorseller=(Gorsel(gorus="iso", odak=("tampon_pedi_kiris", "uc_blok_tampon"), pay=1.6,
                           kayma=(_k("tampon_pedi_kiris", (-30, 0, 0)),), alt_yazi="sağ uç: tampon pedi"),
                    Gorsel(gorus="iso_sol", odak=("uc_blok_tof", "tof_VL53L0X_kart"), pay=1.5,
                           kayma=(_k("tof_VL53L0X_kart", (-35, 0, 0)), _k("tof_VL53L0X_sensor", (-35, 0, 0)),
                                  _k("tof_VL53L0X_baslik", (-35, 0, 0)), _k("tof_halka", (25, 0, 0))),
                           alt_yazi="sol uç: ToF halkası ve kart")),
         alet="-",
         delik=(), kablo=("K08", "K18", "K16", "K14")),

    Adim("M11", "3 · Kiriş (tezgâhta)", "Direnç telini döşe, kelepçe ve klemensleri tak",
         yeni=("tel_Ni80_0.32mm", "tel_kelepce_arti", "tel_kelepce_eksi", "klemens_arti", "klemens_eksi"),
         malzeme=((1, "TEL"), (2, "e_tel_kelepce"), (2, "KLEMENS"), (4, "M3x16"), (2, "R22"), (3, "KABLO")),
         mod="tezgah",
         talimat=(
             "Teli uç bloğundaki Ø1 delikten dışarıdan içeri tek hamlede geçir, ön rayın tel yatağına (üstten, basamağa) YATIR: "
             "ray ucundan sonra ön tarafa kıvrılan tel iki uçtan gerilince kendiliğinden dış duvara ve tabana yaslanır.",
             "Teli iki uçtan ger, sonra parmağınla yatak boyunca tara: tel basamak tabanında ve dış duvarın köşesinde olmalı, "
             "iç pahın (bilyeye bakan eğik yüz) üstüne binmemeli. Binen yeri parmakla dışa (duvara) it; eğe/zımpara kullanma.",
             "Kelepçeyi uç bloğunun DIŞ yüzüne 2 × M3×16 ile vidala; 2'li klemensi kelepçe cebine oturt.",
             "Telin ucunu çift kat yapıp klemens vidasının altına sıkıştır (kopmasın). Önce bir ucu bağla; diğer uçta teli "
             "elle gerdir, sonra o klemensi sık.",
             "SAĞ klemens: tel ile aynı noktaya 22 Ω'un bir bacağı; 22 Ω'un diğer bacağı → gri K09 kablosu (lehim + makaron).",
             "SOL klemens: tel ile aynı noktaya mor K10 kablosu ve 22 Ω'un bir bacağı; 22 Ω'un diğer bacağı → siyah K11. Resimli: ⟦K-U⟧.",
         ),
         kontrol="Tel gergin, yatağın tabanında ve dış duvara yaslı; tel üstü duvar üstünden ≈ 0,16 mm yüksek.",
         dikkat=("Ni80 normal lehim tutmaz: bağlantı klemenste mekanik sıkıştırmayla yapılır.",),
         gorseller=(Gorsel(gorus="iso", pay=1.05),
                    Gorsel(gorus="iso", odak=("tel_kelepce_arti", "klemens_arti", "uc_blok_tampon"), pay=1.5,
                           kayma=(_k("tel_kelepce_arti", (35, 0, 0)), _k("klemens_arti", (35, 0, 25))),
                           alt_yazi="sağ uç: kelepçe + klemens")),
         test="T3", alet="imbus takımı, yan keski",
         delik=(), kablo=("K09", "K10", "K11")),

    Adim("C06", "3 · Kiriş (tezgâhta)", "Uç klipslerini (b) tak",
         yeni=("kablo_klips_b_1", "kablo_klips_b_2"),
         malzeme=((2, "h_kiris_kablo_klipsi_b"), (2, "M3x8KK")), mod="tezgah",
         talimat=(
             "Klips b'yi uç bloklarının ön yan yüzündeki Ø2,6 kılavuz deliğe M3×8 kendinden kılavuzlu vidayla tak.",
             "Halkanın açık yüzü YUKARI bakar; a klipsleriyle aynı hizada olmalı.",
         ),
         kontrol="Klipsler elle döndürülemiyor.",
         gorseller=(Gorsel(gorus="iso", pay=1.05,
                           kayma=(_k("kablo_klips_b_1", (0, -35, 0)), _k("kablo_klips_b_2", (0, -35, 0)))),),
         alet="imbus / tornavida"),

    Adim("M12", "3 · Kiriş (tezgâhta)", "Ray ölçümleri ve bilye (tünel takmadan)",
         yeni=("bilye",), malzeme=((1, "BILYE"),), mod="tezgah",
         talimat=(
             "T2: 11 noktada (50 mm aralık) iki rayın merkez aralığını ölç.",
             "T3: çubuk üstü ve tel üstü yüksekliklerini ölç; fark Δ = tel üstü − çubuk üstü.",
             "T4: bilyeyi rayda baştan sona yuvarla, oluk derinliğini ölç. Takılma ya da sürtme olmamalı.",
             "Bilyeyi rayın ortasında bırak: bir sonraki adımda tünel onu içeride tutacak.",
             "Ayrıntılı yöntem: docs/mekanik/mekanik-testler.md (T2-T4).",
         ),
         kontrol="Merkez aralığı 8,0 ± 0,2 mm; |Δ| ≤ 0,3 mm; düzlük ≤ 0,3 mm; oluk derinliği ≥ 3 mm.",
         gorseller=(Gorsel(gorus="iso", odak=("kiris",), pay=1.05, kayma=(_k("bilye", (0, 0, 40)),)),
                    Gorsel(gorus="iso", odak=("bilye",), pay=4.0, alt_yazi="Bilye iki rayın (çubuk + tel) üstünde")),
         test="T2, T3, T4", alet="kumpas (derinlik çubuğu), çelik cetvel, ışık, şim"),

    Adim("M13", "3 · Kiriş (tezgâhta)", "Tavan tünellerini tak",
         yeni=("tunel_arti", "tunel_eksi"), malzeme=((2, "f_tavan_tuneli"), (12, "M3x25")), mod="tezgah",
         talimat=(
             "Tünel duvarlarını ray taşıyıcının omzuna oturt (iki tünel de aynı yönde, döndürmeden).",
             "Her tünele 6 × M3×25 (iki yanda 3'er). Vidalar plastiğe girer: yavaş ve dik sür, aşırı sıkma.",
             "Tünel sonra kalibrasyon için çıkarılabilir (yerine bilye kafesi gelir).",
         ),
         kontrol="Tavan boşluğu 2,4-2,9 mm, iç genişlik 16,2 mm; bilye sürtmeden baştan sona geçiyor.",
         gorseller=(Gorsel(gorus="iso", pay=1.05,
                           kayma=(_k("tunel_arti", (0, 0, 45)), _k("tunel_eksi", (0, 0, 45)))),),
         test="T5", alet="imbus takımı, kumpas"),

    Adim("M14", "3 · Kiriş (tezgâhta)", "Rulmanları bastır, yatak bloklarını kirişin altına tak",
         yeni=("yatak_blogu_arti", "yatak_blogu_eksi", "rulman_623ZZ_1", "rulman_623ZZ_2"),
         malzeme=((1, "b_yatak_blogu_arti"), (1, "b_yatak_blogu_eksi"), (2, "RUL"), (4, "M3x20")), mod="tezgah",
         talimat=(
             "Rulmanı bloğun yuvasına DIŞ yüzden elle bastır; gerekirse tahta kalasla hafifçe vur.",
             "Üstünde 'arti' yazan blok ARKAYA, 'eksi' yazan ÖNE gelir. İki blok birbirinin aynasıdır, çevirme.",
             "Blokları kirişin altına, tam ortaya (menteşe ekseni), alttan 2'şer M3×20 ile vidala.",
             "Rulmanı parmakla çevir.",
         ),
         kontrol="Rulman sıkı oturuyor, pürüzsüz dönüyor, blokta çatlak yok.",
         dikkat=("Yuva çok sıkıysa zorlama: yuvayı 10 mm matkap ucuyla elde hafifçe aç.",),
         gorseller=(Gorsel(gorus="iso_alt", odak=("yatak_blogu_arti", "yatak_blogu_eksi"), pay=2.2,
                           kayma=(_k("yatak_blogu_arti", (0, 0, -30)), _k("yatak_blogu_eksi", (0, 0, -30)),
                                  _k("rulman_623ZZ_1", (0, 22, -30)), _k("rulman_623ZZ_2", (0, -22, -30)))),),
         alet="imbus takımı, tahta kalas"),

    Adim("M15", "3 · Kiriş (tezgâhta)", "Ayar kolunu kirişin altına tak",
         yeni=("ayar_kolu",), malzeme=((1, "d_ayar_kolu"), (8, "M3x8")), mod="tezgah",
         talimat=(
             "Ayar kolunu servo tarafına, flanşı kirişin altına düz oturacak şekilde koy; şerit AŞAĞI.",
             "8 × M3×8'i alttan kirişe vidala.",
             "Şeritteki delikler r_b = 86 / 100 / 120 / 150 / 200 / 250 mm. Biyel 200 deliğine bağlanacak.",
         ),
         kontrol="Şerit kiriş eksenine dik, flanş tam oturuyor.",
         dikkat=("250 deliğini KULLANMA: rotil ±30°'de limit ayağına 2 mm yaklaşır.",),
         gorseller=(Gorsel(gorus="iso_alt", pay=1.05, kayma=(_k("ayar_kolu", (0, 0, -40)),)),),
         alet="imbus takımı"),

    # ---------------------------------------------------------------- 4 MENTEŞE
    Adim("M16", "4 · Menteşe", "Kirişi kulelere tak, mili geçir",
         yeni=("ara_bilezik_arti", "ara_bilezik_eksi", "mil_M3x55"),
         malzeme=((2, "b_ara_bilezik"), (1, "M3x55"), (2, "S_M3"), (2, "P_M3")), kiris_tabana=True,
         talimat=(
             "Kirişi iki kulenin arasına, rulmanlar mil deliğinin hizasına gelecek şekilde destek bloklarıyla askıya al "
             "(menteşe yüksekliği 120 mm).",
             "Cıvatayı pulla ARKA kulenin dışından sok. Sıra: kule → ara bilezik → rulman → (kiriş) → rulman → "
             "ara bilezik → ön kule.",
             "Ön dış yüzde pul + somun + kontra somun.",
             "Somunu kademeli sık: rulmanın iç halkası bilezikle kule arasında sıkışır, dış halka dönmeye devam eder.",
         ),
         kontrol="Kiriş ±10° serbestçe dönüyor; eksenel ve yanal oyun yok.",
         dikkat=("Ara bilezik rulman iç halkasına uymuyorsa DUR, zorlama; ölçüp Kalibrasyon sayfasına yaz.",),
         gorseller=(Gorsel(gorus="iso", odak=("taban",), pay=1.05, alt_yazi="Kiriş grubu kulelerin arasına"),
                    Gorsel(gorus="iso", pay=1.15,
                           odak=("mentese_kule_arti", "mentese_kule_eksi", "yatak_blogu_arti", "yatak_blogu_eksi"),
                           sadece=("mentese_kule_arti", "mentese_kule_eksi", "yatak_blogu_arti", "yatak_blogu_eksi",
                                   "rulman_623ZZ_1", "rulman_623ZZ_2", "ara_bilezik_arti", "ara_bilezik_eksi",
                                   "mil_M3x55", "taban"),
                           kayma=(_k("mil_M3x55", (0, 75, 0)), _k("ara_bilezik_arti", (0, 0, 28)),
                                  _k("ara_bilezik_eksi", (0, 0, 28))),
                           alt_yazi="Menteşe yığını (kiriş gizli): kule · bilezik · rulman · rulman · bilezik · kule")),
         test="T8", alet="imbus takımı, anahtar, destek blokları"),

    Adim("M17", "4 · Menteşe", "Menteşe ölçümleri (servo bağlı DEĞİLKEN)",
         talimat=(
             "Kirişi elle çevir: dönüş pürüzsüz mü?",
             "Kirişi yatay bırak: bir yana yatıyor mu? Yatıyorsa yönünü ve açısını yaz.",
             "+3° ve −3°'den bırak; durduğu andaki iki uç yüksekliğini (h_a, h_b) ölç.",
             "Kirişi yanlara ve eksen boyunca it: oyunu ölç.",
         ),
         kontrol="|h_a − h_b| ≤ 1 mm; yanal oyun ≤ 0,5 mm.",
         gorseller=(Gorsel(gorus="on", pay=1.05),), test="T8", alet="kumpas, bant, 1-2 g ağırlık (madeni para)"),

    # ---------------------------------------------------------------- 5 SERVO
    Adim("M18", "5 · Servo", "Servoyu servo yatağına tak (tezgâhta)",
         yeni=("servo_MG996R",), malzeme=((1, "c_servo_yatagi"), (1, "SERVO"), (4, "M4x12"), (4, "S_M4"), (4, "P_M4")),
         mod="sadece", goster=("servo_yatagi",),
         talimat=(
             "MG996R'yi yatağın dik plakasındaki pencereye yerleştir: mil ARKAYA (menteşe eksenine paralel), gövde "
             "önde kalır.",
             "M4×12 + pul servo kulağının üstünden girer; somun plakanın ön yüzündeki altıgen cebe oturur.",
             "4 cıvatayı çapraz sırayla, kademeli sık.",
         ),
         kontrol="Servo pencerede sıkı, sallanmıyor.",
         dikkat=("Kulak deliklerini zorlama: ABS çatlar. Pencere dar gelirse kenarı zımparayla hafifçe aç.",),
         gorseller=(Gorsel(gorus="iso", pay=1.3, kayma=(_k("servo_MG996R", (0, -50, 30)),)),),
         test="T12", alet="imbus takımı, tornavida"),

    Adim("M19", "5 · Servo", "Servo yatağını tabana vidala (r_b = 200)",
         yeni=("servo_yatagi", "servo_MG996R"), malzeme=((2, "V414"), (2, "P_M4")),
         talimat=(
             "Yatağı sağ tarafa, ayağındaki uzun yuva tabandaki 2 pilot deliğinin üstüne gelecek şekilde koy.",
             "Yatağı yuvada kaydırarak servo mili ile menteşe mili arası yatay mesafeyi x_mil = 170 mm yap "
             "(r_b − 30 = 200 − 30).",
             "Pulları yuvanın üstüne koy, ahşap vidalarını sık.",
         ),
         kontrol="x_mil = 170 mm (kumpasla, mil merkezinden mil merkezine). Yatak ayağı kule flanşına değmiyor.",
         gorseller=(Gorsel(gorus="iso", odak=("servo_yatagi", "mentese_kule_arti"), pay=1.15,
                           kayma=(_k("servo_yatagi", (0, 0, 50)), _k("servo_MG996R", (0, 0, 50)))),),
         test="T12", alet="tornavida, kumpas",
         delik=("YATAK",), kablo=()),

    # ---------------------------------------------------------------- 6 LİMİT
    Adim("M22", "6 · Limit ayakları", "Sağ arka limit ayağı",
         yeni=("limit_ayagi_arti", "limit_pedi_arti"), malzeme=((1, "g_limit_ayagi"), (1, "g_tampon_pedi"), (2, "V414")),
         talimat=(
             "Pedi sütunun tepesindeki cebe bastır (cep yukarı bakar).",
             "Ayağı sağ uçta, kirişin arka alt kolunun altına gelecek şekilde 2 vidayla tak.",
         ),
         kontrol="Sütun dik; kiriş limit açısında ped kolun altına değiyor.",
         gorseller=(Gorsel(gorus="iso", odak=("limit_ayagi_arti", "uc_blok_tampon"), pay=1.5,
                           kayma=(_k("limit_ayagi_arti", (0, 0, 50)), _k("limit_pedi_arti", (0, 0, 75)))),),
         test="T11", alet="tornavida",
         delik=("LIMIT+Y",), kablo=()),

    Adim("M23", "6 · Limit ayakları", "Sağ ön limit köprüsü",
         yeni=("limit_koprusu", "limit_pedi_koprusu"), malzeme=((1, "g_limit_kopru"), (1, "g_tampon_pedi"), (2, "V414")),
         talimat=(
             "Pedi köprünün ped cebine bastır.",
             "Köprünün ayağı servo gövdesinin dışında (sağında) durur; kolu servonun üstünden kirişin ön alt kolunun "
             "altına uzanır. 2 vidayla tak.",
         ),
         kontrol="Köprü servo kulağına değmiyor. Kirişin sağ ucunu elle limite kadar indir: plakadan çıkan K12 "
                 "kablosu köprüye takılmamalı. (Servo kolunu 37. adımdan sonra da kontrol et.)",
         gorseller=(Gorsel(gorus="iso", odak=("limit_koprusu", "servo_MG996R"), pay=1.4,
                           kayma=(_k("limit_koprusu", (0, 0, 50)), _k("limit_pedi_koprusu", (0, 0, 75)))),),
         test="T11", alet="tornavida",
         delik=("KOPRU",), kablo=()),

    Adim("M24", "6 · Limit ayakları", "Sol çift limit ayağı",
         yeni=("limit_ayagi_cifti", "limit_pedi_eksi", "limit_pedi_eksi_ym"),
         malzeme=((1, "g_limit_cifti"), (2, "g_tampon_pedi"), (4, "V414")),
         talimat=(
             "İki sütun tek parçadır; iki pedi ceplerine bastır.",
             "Sol uçta, kirişin iki alt kolunun altına gelecek şekilde 4 vidayla tak.",
         ),
         kontrol="Kiriş limit açısında iki pede birden değiyor.",
         gorseller=(Gorsel(gorus="iso_sol", odak=("limit_ayagi_cifti", "uc_blok_tof"), pay=1.5,
                           kayma=(_k("limit_ayagi_cifti", (0, 0, 50)), _k("limit_pedi_eksi", (0, 0, 75)),
                                  _k("limit_pedi_eksi_ym", (0, 0, 75)))),),
         test="T11", alet="tornavida",
         delik=("LIMITCIFT",), kablo=()),

    # ---------------------------------------------------------------- 7 ELEKTRONİK PLAKALAR
    Adim("M25", "7 · Elektronik plakalar", "ESP32 plakası ve breadboard",
         yeni=("esp32_plaka", "breadboard", "esp32_kart", "esp32_basliklar", "esp32_WROOM_modul", "esp32_USB",
               "ads1115_kart", "ads1115_baslik", "ads1115_cip"),
         malzeme=((1, "h_esp32_plaka"), (1, "BB"), (4, "V414")),
         talimat=(
             "Plakayı arka kenara hizalayıp 4 köşe deliğinden vidala.",
             "Breadboard'u plakadaki 6 ayağın üstüne arka yapışkanıyla yapıştır (vida yok).",
             "ESP32 ve ADS1115 breadboard'a takılı kalır (yerleşim görseldeki gibi).",
         ),
         kontrol="Plaka düz, breadboard oturuyor.",
         gorseller=(Gorsel(gorus="iso_arka", odak=("esp32_plaka",), pay=1.4,
                           kayma=(_k("breadboard", (0, 0, 40)), _k("esp32_kart", (0, 0, 70)),
                                  _k("esp32_basliklar", (0, 0, 70)), _k("esp32_WROOM_modul", (0, 0, 70)),
                                  _k("esp32_USB", (0, 0, 70)), _k("ads1115_kart", (0, 0, 70)),
                                  _k("ads1115_baslik", (0, 0, 70)), _k("ads1115_cip", (0, 0, 70)))),),
         alet="tornavida",
         delik=("ESP",), kablo=()),

    Adim("M26", "7 · Elektronik plakalar", "XH-M401 plakası ve modül",
         yeni=("xh_plaka", "xh_m401_kart", "xh_m401_role", "xh_m401_klemens"),
         malzeme=((1, "h_xh_plaka"), (1, "XH"), (2, "V414"), (2, "KB")),
         talimat=(
             "Plakayı sol-ön bölgeye 2 vidayla tak.",
             "XH-M401'i dört köşe dayanağın arasındaki cebe oturt; klemensler taşmamalı.",
             "Modül vidasızdır: 2 kablo bağını modülün üstünden çapraz geçirip yan yuvalardan sık.",
         ),
         kontrol="Modül cepte oynamıyor, klemenslere tornavida rahat giriyor.",
         dikkat=("Modülün ayar potu uzun kenardan 16,9 mm taşar: potu tabanın İÇ tarafına bakacak şekilde çevir.",),
         gorseller=(Gorsel(gorus="iso", odak=("xh_plaka",), pay=1.8,
                           kayma=(_k("xh_m401_kart", (0, 0, 40)), _k("xh_m401_role", (0, 0, 40)),
                                  _k("xh_m401_klemens", (0, 0, 40)))),),
         alet="tornavida",
         delik=("XH",), kablo=()),

    # ---------------------------------------------------------------- 8 KABLO YOLLARI
    Adim("C03", "8 · Kablo yolları", "Kablo dikmesini tak",
         yeni=("kablo_dikme",), malzeme=((1, "h_kablo_dikme"), (2, "V414")),
         talimat=(
             "Dikme ön kulenin ÖNÜNDE, menteşe ekseninin hemen solunda durur; kule dış yüzünden ~3 mm uzakta.",
             "Açık yüzü ARKAYA, alt penceresi SOLA (G1 deliğine) bakar. 2 vidayla tak.",
         ),
         kontrol="Dikme dik; kuleye ve servo yatağına değmiyor.",
         gorseller=(Gorsel(gorus="iso", odak=("kablo_dikme", "mentese_kule_eksi"), pay=1.8,
                           kayma=(_k("kablo_dikme", (0, 0, 50)),)),),
         alet="tornavida",
         delik=("DIKME",), kablo=()),

    Adim("C04", "8 · Kablo yolları", "Ön oluklar ve kayar kapak",
         yeni=("kablo_kanali_a", "kablo_kanali_b", "kablo_kanali_kapak"),
         malzeme=((1, "h_kablo_kanali_a"), (1, "h_kablo_kanali_b"), (1, "h_kablo_kanali_kapak"), (4, "V414")),
         talimat=(
             "Oluk a (kapaklı) XH tarafına (solda), oluk b (üstü açık) servo yatağının önüne (sağda) gelir.",
             "Oluk b'nin tabanındaki Ø8 delik tabandaki G3 deliğinin üstüne oturmalı.",
             "Her oluğu iki uç kulağından vidala. Kapağı şimdilik takma; kablolar döşendikten sonra sürülecek.",
         ),
         kontrol="Oluklar servo yatağına (≥ 1,5 mm) ve XH plakasına değmiyor; kapak kanalında sürtmeden kayıyor.",
         gorseller=(Gorsel(gorus="iso", odak=("kablo_kanali_a", "kablo_kanali_b"), pay=1.3,
                           kayma=(_k("kablo_kanali_a", (0, 0, 35)), _k("kablo_kanali_b", (0, 0, 35)),
                                  _k("kablo_kanali_kapak", (-60, 0, 60)))),),
         alet="tornavida",
         delik=("OLUK",), kablo=()),

    Adim("C05", "8 · Kablo yolları", "USB kablo halkası",
         yeni=("kablo_usb_tutucu",), malzeme=((1, "h_kablo_tutucu"), (2, "V414")),
         talimat=("Halkayı arka kenarda, ESP32'nin USB ucunun yakınına 2 vidayla tak (halka ekseni ön-arka yönünde).",),
         kontrol="Micro USB kablosu halkadan serbest geçiyor.",
         gorseller=(Gorsel(gorus="iso_arka", odak=("kablo_usb_tutucu", "esp32_USB"), pay=2.5,
                           kayma=(_k("kablo_usb_tutucu", (0, 0, 35)),)),),
         alet="tornavida",
         delik=("USB",), kablo=()),

    # ---------------------------------------------------------------- 9 KABLOLAMA
    Adim("kablolama §7", "9 · Kablolama", "Lehim hazırlığı (masada)",
         malzeme=((1, "BASLIK"), (2, "KALIN"), (1, "KABLO"), (1, "R1M"), (3, "C100N")),
         talimat=(
             "Servo ara kablosu: servonun 3'lü konnektörüne uyan erkek başlığa V+ ve GND için kalın (0,5-0,75 mm²; K01, "
             "K02), sinyal için ince kablo (K03) lehimle. Servonun kendi konnektörünü KESME.",
             "Kiriş uçlarındaki bağlantılar (çubuk K12 sarımla, ToF 4 tel, klemens + 22 Ω) tezgâh adımlarında "
             "(10, 11, 12) yapıldı: süreklilikle kontrol et.",
             "Breadboard: J1-J3 köprüleri, 1 MΩ (A0 sütunu ↔ mavi ray) ve 2 × 100 nF (raylar arası) ⟦K-C⟧ sayfalarındaki "
             "gibi; 3. 100 nF ToF kartında (⟦K-U⟧).",
             "Her lehimi makaronla yalıt; multimetreyle süreklilik ve komşu noktalar arası kısa devre kontrolü yap.",
         ),
         kontrol="Lehimler parlak ve makaronlu; 3V3-GND, 5V-GND, çubuk-tel arasında kısa devre yok.",
         dikkat=("Pin sıraları kartlar elde doğrulanmadı: her kartın üzerindeki yazıyı okuyarak bağla.",),
         gorseller=(Gorsel(dosya="@algi_semasi"),),
         mod="sadece", alet="havya, lehim, makaron, multimetre, kablo soyucu",
         delik=(), kablo=("K01", "K02", "K03")),

    Adim("kablolama §6.1 / SPEC §8", "9 · Kablolama", "Kiriş demeti: 8 tel klipslerden dikmeye",
         malzeme=((6, "KB"),),
         talimat=(
             "Resimli anlatım: ⟦K-D⟧. Sol grup (6 kablo: ToF'tan K08, K18, K16, K14 + sol klemensten K10, K11): sol "
             "uçtaki klips → ortadan 18 cm soldaki klips → 7 cm soldaki klips.",
             "Sağ grup (2 kablo: K09 sağ klemens, K12 çubuk): sağ uçta küçük U dönüşü → uçtaki klips → ortadan 18 cm "
             "sağdaki klips → 7 cm sağdaki klips.",
             "İki grup son klipsten sonra yumuşak bir yayla (sol R ≈ 48, sağ R ≈ 78 mm) dikmenin tepesine iner; keskin "
             "kıvrım yok.",
             "Klips halkasında 3×3 dizilim: üst sıra K12-K10-K09, orta K11-boş-K18, alt K08-K14-K16. A0 (K12) ile A1 "
             "(K10) yan yana ve hafifçe bükülü.",
             "Demeti dikmenin düşey kanalına üstten bastır; alt pencereden sola, G1 deliğine (lastik gromet) yönlendir.",
         ),
         kontrol="Kirişi ±10° elle oynat: kablo kirişi çekmiyor, kuleye / mile sürtmüyor.",
         dikkat=("Kablo tavan tünelinin ve kiriş hareketinin içine girmesin.",),
         gorseller=(Gorsel(gorus="iso", pay=1.05, kablolar=KIRIS_KABLOLARI),
                    Gorsel(gorus="iso", odak=("kablo_dikme", "mentese_kule_eksi", "kablo_klips_a_2"), pay=1.4,
                           kablolar=KIRIS_KABLOLARI, alt_yazi="Dikmeye iniş")),
         alet="kablo bağı, yan keski"),

    Adim("SPEC §3 / §8", "9 · Kablolama", "Taban altı: G1 → G2a, uçları ADS1115'e",
         talimat=(
             "Tüm montajı ters ÇEVİRME: tabanı ön kenarı tezgâhtan ~10 cm taşacak şekilde kaydır ya da iki takozun "
             "üstüne oturt; alt yüze böyle eriş.",
             "Demeti G1 gromedinden tabanın altına indir.",
             "Alt yüzdeki iki C tutucudan geçirip G2a gromedinden yukarı, ESP plakasının önüne çıkar.",
             "Uçları ⟦K-C⟧ sayfalarındaki kareler gibi bağla: K12 → ADS A0, K10 → A1, K14 → SDA, K16 → SCL; K08, K09 → kırmızı ray "
             "(3V3); K18, K11 → mavi ray (GND).",
         ),
         kontrol="Taban masada düz duruyor; kablo masaya değmiyor (ayak boşluğu 20 mm).",
         gorseller=(Gorsel(gorus="iso_alt", pay=1.05, odak=("taban",), kablolar=KIRIS_KABLOLARI),
                    Gorsel(gorus="alt", pay=1.5, odak=("kablo_gromet_g1", "kablo_gromet_g2a", "kablo_alt_tutucu_1",
                                                       "kablo_alt_tutucu_3"),
                           kablolar=KIRIS_KABLOLARI + ("K03", "K06"),
                           alt_yazi="Alttan görünüş (çizim): G1 → iki tutucu → G2a")),
         alet="-"),

    Adim("kablolama §1.3 / §9", "9 · Kablolama", "Güç hattı: adaptör → XH-M401 → kondansatör",
         yeni=("kondansator_1000uF", "kondansator_bacak"),
         malzeme=((1, "ADAPTOR"), (1, "KOND"), (4, "KALIN"), (2, "KB")),
         talimat=(
             "Adaptörün kesik ucunun kutbunu multimetreyle bul, işaretle. K04 (+) ve K05 (−) → XH-M401 GİRİŞ klemensi.",
             "Adaptörü tak; servo YOKKEN XH-M401 çıkışını potla 5,0-5,2 V'a ayarla (multimetreyle; kabul 4,75-5,25 V). "
             "Adaptörü çek.",
             "K21 (+, kırmızı) ve K22 (−, siyah): XH ÇIKIŞ → oluk a → oluk b → servo gövdesindeki kondansatör.",
             "Kondansatörü servo gövdesinin ön yüzüne bant + kablo bağıyla tuttur; şeritli bacak (−) GND'ye.",
             "K01/K02: servo ara kablosunun V+ ve GND'si kondansatör bacaklarına. Servo konnektörünü henüz TAKMA.",
             "Oluk a'nın kapağını sür.",
         ),
         kontrol="XH çıkışı yüksüz 5,0-5,2 V; kondansatör kutbu doğru.",
         dikkat=("XH çıkışı ≈ 5,0 V'a ayarlanmadan servo ASLA bağlanmaz. Kondansatörün şeritli bacağı GND (−), ters "
                 "bağlanırsa patlar. Servo gücü ESP32'den ya da jumper kablodan alınmaz.",),
         gorseller=(Gorsel(gorus="iso", odak=("kablo_kanali_a", "kablo_kanali_b", "servo_MG996R", "xh_plaka"),
                           pay=1.15, kablolar=GUC_KABLOLARI),),
         test="T15", alet="multimetre, küçük tornavida",
         delik=(), kablo=("K04", "K05", "K21", "K22")),

    Adim("SPEC §8", "9 · Kablolama", "Sinyal ve mantık: servo sinyali, ortak toprak, I2C, USB",
         malzeme=((5, "KABLO"), (1, "USB")),
         talimat=(
             "K03 (servo sinyal, beyaz) ve K06 (kondansatör − → ESP GND, siyah): oluk b → G3 → taban altı tutucu → "
             "G2b → breadboard. K03 → GPIO18.",
             "ESP32 (⟦K-C⟧): K07 3V3 → kırmızı ray, K17 GND → mavi ray, K13 GPIO21 → ADS SDA, K15 GPIO22 → ADS SCL.",
             "Ortak toprak: adaptör (−) → XH → kondansatör (−) → K06 → ESP32 GND → K17 → mavi ray (⟦K-B⟧ haritası).",
             "K19 Micro USB (veri destekli) kabloyu arka halkadan geçirip PC'ye götür.",
         ),
         kontrol="Multimetre: adaptör GND – ESP32 GND arasında süreklilik (bip).",
         dikkat=("Servo sinyalini strapping pinlerine (GPIO0, 2, 5, 12, 15) bağlama.",),
         gorseller=(Gorsel(gorus="iso", pay=1.05, kablolar=MANTIK_KABLOLARI + KIRIS_KABLOLARI + GUC_KABLOLARI),),
         alet="-",
         delik=(), kablo=("K06", "K07", "K13", "K15", "K17", "K19")),

    # ---------------------------------------------------------------- 10 İLK GÜÇ
    Adim("M28 (kablolama §9, 1-9)", "10 · İlk güç", "Güç testi A – servo TAKILI DEĞİL",
         talimat=(
             "Görsel kontrol: renkler, kondansatör kutbu, lehim köprüsü, çubuk-tel teması.",
             "Güç kapalı süreklilik: 5V-GND ve 3V3-GND arasında kısa devre YOK.",
             "Algılama zinciri (22 Ω + tel + 22 Ω) uçtan uca ≈ 50,7 Ω (kabul 47-55 Ω). Ölçerken USB çekili olsun ve "
             "K09 ile K11'in breadboard uçlarını çıkar (paralel yol olmasın); sonra geri tak.",
             "Adaptör tek başına 11,4-12,6 V; XH çıkışı 4,75-5,25 V. Değilse DUR.",
             "ESP32'yi USB ile tak: COM portu görünmeli, 3V3 pini 3,2-3,4 V.",
             "I2C tarama: 0x48 (ADS1115) ve 0x29 (VL53L0X) görünmeli.",
             "Tel üst ucu ≈ 1,87 V, alt uç ≈ 1,43 V. Bilye ortada: çubuk ≈ 1,65 V; bilye yok: ≈ 0 V.",
         ),
         kontrol="Hepsi kabul aralığında. Biri tutmazsa ilerleme (kablolama.md §10 tuzaklar).",
         dikkat=("Açma sırası: önce USB (ESP32), sonra adaptör. Kapama ters sıra.",),
         gorseller=(Gorsel(dosya="@guc_semasi"),), mod="sadece", test="T6, T15", alet="multimetre, gözlük"),

    Adim("M28 (kablolama §9, 10-11)", "10 · İlk güç", "Güç testi B – servoyu bağla (kol takılı değil)",
         talimat=(
             "Servo henüz takılı değilken adaptörü tak: servo ara kablosunun başlığında V+ ile GND arası ≈ 5 V olmalı; "
             "kondansatör ısınmamalı, şişmemeli; sinyal pini 5 V'a değmemeli. Sonra adaptörü çek.",
             "Servo konnektörünün yönünü İKİ KEZ kontrol et (kahverengi/siyah = GND, kırmızı = V+, turuncu/sarı = sinyal; "
             "servonun etiketiyle doğrula).",
             "USB açıkken adaptörü tak. Servo titrememeli; ESP32 resetlenmemeli.",
             "Yük altında XH çıkışı ≥ 4,8 V olmalı.",
             "Servoyu ±10° oynat (firmware ya da servo test cihazı). 1 dakika sonra servo ve kondansatör sıcak olmamalı.",
             "Servoyu 0°'ye getir ve orada bırak.",
         ),
         kontrol="Servo sakin, gerilim ≥ 4,8 V, ısınma yok.",
         dikkat=("Ters takılan servo konnektörü servoyu yakar.",),
         gorseller=(Gorsel(gorus="iso", odak=("servo_MG996R", "kondansator_1000uF"), pay=1.6,
                           kablolar=("K01", "K02", "K03", "K21", "K22")),),
         test="T15", alet="multimetre"),

    # ---------------------------------------------------------------- 11 SERVO KOLU VE BİYEL
    Adim("M20", "11 · Servo kolu ve biyel", "Kol adaptörünü servoya tak (servo 0°'de)",
         yeni=("servo_boynuz", "servo_kolu_adaptoru"), malzeme=((1, "c_servo_kolu_adaptoru"), (1, "BOYNUZ")),
         talimat=(
             "Servo 0°'de iken (güç testinin son maddesi) boynuzu mile geçir, merkez vidasını sık.",
             "Kol adaptörünü boynuza 4 küçük vidayla tak; kol SAĞA doğru YATAY dursun.",
             "Ark şeklindeki vida yuvaları 18-22 mm daire çapını tolere eder.",
         ),
         kontrol="Kol yatay, sağa doğru; vidalar sıkı. Kolu elle oynatınca kabloya çarpmıyor.",
         gorseller=(Gorsel(gorus="iso_arka", odak=("servo_MG996R", "servo_kolu_adaptoru"), pay=1.6,
                           kayma=(_k("servo_boynuz", (0, 30, 0)), _k("servo_kolu_adaptoru", (0, 55, 0)))),),
         test="T12", alet="küçük tornavida"),

    Adim("M21", "11 · Servo kolu ve biyel", "Biyeli hazırla ve bağla (r_b = 200 deliği)",
         yeni=("biyel_M3_saplama", "rotil_M3_kol", "rotil_M3_ayar", "rotil_saplama_kol", "rotil_saplama_ayar"),
         malzeme=((2, "ROTIL"), (1, "DISLI"), (2, "M3x16"), (4, "S_M3"), (2, "P_M3")),
         talimat=(
             "Rotilin 'a' ölçüsünü al: mafsal deliği merkezinden gövde ağzına (Kalibrasyon: ROTIL_A). a ölçülmeden KESME.",
             "Dişli çubuk boyu L = 70 − 2a + 2e (e ≥ 6,0 mm). Kes, uçlarını eğele.",
             "İki rotili çubuğa vidala, kontra somunları yaklaştır.",
             "Alt rotili kol adaptörünün ucuna, üst rotili ayar kolunun 200 deliğine M3×16 + pul + somunla bağla.",
             "İnce ayar: servo 0°'de kiriş tam yatay olana dek rotili çevir, sonra kontra somunları sık.",
         ),
         kontrol="Kiriş yatay (|θ| ≤ 0,2°, iki uç yükseklik farkı ≤ 1,75 mm); biyelde oyun < 1 mm.",
         dikkat=("250 deliği kullanılmaz.",),
         gorseller=(Gorsel(gorus="iso_arka", odak=("servo_kolu_adaptoru", "biyel_M3_saplama", "rotil_M3_ayar"), pay=1.6),),
         test="T9, T12", alet="imbus takımı, testere / disk, eğe, kumpas"),

    Adim("M29", "12 · Son kontrol", "Montaj sonrası doğrulama",
         talimat=(
             "T9: servo 0°'de kiriş yatay mı (|θ| ≤ 0,2°).",
             "T11: bilye tampona dayanınca merkezi 248 ± 1 mm'de mi (bilye Ø14).",
             "T12: biyel / servo dişli oyunu < 1 mm.",
             "Sonra firmware ile T10 (işaret zinciri: bilye sağa gidince sayım artmalı).",
             "Kalibrasyon tünel SÖKÜLMEDEN yazılımla yapılır: uygulamada 'Kalibre et' — kiriş iki yana yatar, bilye "
             "tamponlara dayanır (±248 mm). Bilye kafesi yalnız ilk kurulumda bir kez, isteğe bağlı doğrusallık kontrolü içindir.",
         ),
         kontrol="T9, T11, T12 kabul aralığında. Sistem kontrol yazılımına hazır.",
         gorseller=(Gorsel(gorus="iso", pay=1.03, kablolar=MANTIK_KABLOLARI + KIRIS_KABLOLARI + GUC_KABLOLARI),),
         test="T9, T10, T11, T12", alet="kumpas, eğim ölçer"),
)


def toplam_malzeme() -> dict:
    """{kod: toplam adet} (adımlardaki kullanım)."""
    t: dict = {}
    for a in ADIMLAR:
        for adet, kod in a.malzeme:
            t[kod] = t.get(kod, 0) + adet
    return t
