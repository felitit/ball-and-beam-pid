"""Ball and Beam mekanigi: TEK parametre dosyasi (mm, derece).

Kaynak: docs/mekanik/tasarim-ozeti.md (donmus kararlar, R-M6..R-M9 dahil). "TASARIM"
bolumundeki sayilar oradan birebir alinmistir; degisecekse once o belge, sonra burasi
guncellenir. "DOGRULA" etiketli sayilar tahmindir: parca eline gecince dijital kumpasla
olcup burada duzelt.

Gosterim model.md ile ayni: phi = servo acisi, theta = kiris acisi, k_s = theta / phi ~ a / r_b.

Koordinat cercevesi (montaj): taban ust yuzeyi z = 0, kiris boyu x ekseni, x = 0 mentese,
y = kirise dik yatay. Kiris cercevesi (u, y, w): orijin mentese ekseninin kiris orta noktasi,
u kiris boyu, w kirise dik yukari.
"""

import math

# ---------------------------------------------------------------- TASARIM
TABLA = 256.0            # Bambu A1 / P1S tabla siniri (her eksen)
L_KIRIS = 500.0          # kiris boyu (satin alinan cita/profil)
KIRIS_G = 21.0           # kiris kesiti: genislik (y); alinan cita 8 x 21 mm, rendelenmez (kullanici karari)
KIRIS_T = 8.0            # kiris kesiti: kalinlik (w)
H = 120.0                # mentese ekseni yuksekligi
SERVO_Z = 40.0           # servo ekseni yuksekligi
A_KOL = 30.0             # servo kolu uzunlugu a
R_B = [86.0, 100.0, 120.0, 150.0, 200.0, 250.0]   # ayar kolu delik sirasi
AYAR_DELIK_W = -10.0     # delik yuksekligi: mentese ekseninin 10 mm altinda
SERVO_LIMIT_DEG = 30.0   # yazilim siniri +-30
THETA_NOMINAL_DEG = 10.0 # kiris +-10 derece (tasarim hedefi)

BILYE_D = 14.0           # celik bilye (kullanici olcumu 2026-11-30, +-0.05; onceki varsayim 15)
BILYE_R = BILYE_D / 2.0
UC_BILYE_R = 7.5         # uc bloklari / ToF 15 mm bilyeye gore BASILDI: o parcalarin geometrisi bu yaricapla sabit (BILYE_D'den bagimsiz)
RAY_ARALIK = 8.0         # ray merkez araligi (yari aralik 4)
CUBUK_D = 3.0            # iletken cubuk
TEL_D = 0.32             # Ni80 tel, 28 GA (urun sayfasi, 2026-11-23)
TEL_YUKSEKLIK = 1.53     # tel ekseni cubuk ekseninin ustunde (Delta = 1.53 + 0.32/2 - 1.5 = +0.19, R-M8 ideal)
RAY_DELTA_IDEAL = 0.19   # Delta = tel ustu - cubuk ustu, ideal (R-M8)
RAY_DELTA_TOL = 0.3      # kabul |Delta| <= 0.3 (R-M8)
OLUK_DERINLIK = 3.0      # iki ray arasi oluk, ray ust duzleminden asagi (>=3)
TAVAN_ALT = 15.7         # tavan alt yuzu, ray ust duzleminin ustunde: 14 mm bilye tepesi 13.0 (merkez 6.0) + 2.7 bosluk (2.4-2.9)
#                        dis ust yuz sabit (uc bloklari ayni yukseklik): TAVAN_ALT + TUNEL_TAVAN_T = 18.7
TUNEL_IC_GEN = 15.2      # tunel ic genisligi: bilye 14 + yan basina 0.6 mm (250 mm PLA egriligi icin surtmeyen en dar deger);
#                          bilye yana kacip telden kalkmasin: maks yan kayma 0.6 -> telden kalkma ~0.27 mm

L_TASIYICI = 250.0       # 2 x 250 mm gecmeli ray tasiyici / tunel parcasi
BILYE_YAZILIM_SINIRI = 245.0   # yazilim hatasi FAULT_END (bilye merkezi)
BILYE_DURDURMA_U = 255.0       # tampon yuzu +-255 (R-M6), kiris ucunun 5 mm disinda
BILYE_MERKEZ_MAKS = BILYE_DURDURMA_U - BILYE_R   # 248.0 (14 mm bilye) > 245: yazilim siniri once devreye girer
TOF_GERI = 30.0                # ToF yuzu tampon yuzunun gerisinde (R-M6b): x = +-285
TOF_YUZ_U = BILYE_DURDURMA_U + TOF_GERI
# ESP32 NodeMCU-32S (kullanici verisi, kesin): kart 48.26 x 25.4 x 3
ESP_KART_L, ESP_KART_G, ESP_KART_T = 48.26, 25.4, 3.0

# taban (MDF, yerelden alinir; basilmaz). TABAN_T 18: tek kaynakli urun 18 mm (kullanici karari);
# ust yuz z = 0 sabit, yalniz alt yuz iner.
TABAN_L, TABAN_G, TABAN_T = 700.0, 140.0, 18.0

# ------------------------------------------------------ BASKI TOLERANSLARI
CUBUK_DELIK = 3.2        # 3 mm cubuk -> 3.2
RULMAN_YUVA = 10.05      # 623ZZ yuvasi (kupon sonucu 10.05)
RULMAN_D, RULMAN_B = 10.0, 4.0   # 623ZZ: 3 x 10 x 4
RULMAN_YUVA_DER = 4.2
M3_DELIK = 3.3           # M3 gecis deligi (kupon sonucu 3.3)
TUNEL_M3_DELIK = 3.2     # yalniz tunel dusey M3 deligi: 3.3'te tunel dis duvari 0.35 (< 0.40) olur
KABLO_M3_DELIK = 3.4     # kablo klipsi M3 deligi (eski M3_DELIK + 0.2; geometri degismez)
M3_KILAVUZ = 2.6         # M3 kendinden kilavuz (plastige vidalama)
M4_DELIK = 4.4           # M4 gecis deligi / yuva genisligi
M4_ADAM = 7.3            # M4 somun yuvasi (anahtar acikligi, pay dahil)
MIL_DELIK = 3.4          # M3 mil deligi (rulman ici icin)
BIYEL_DELIK_D = 3.2      # M3 bilye saplamasi gecme deligi (R-M7): servo kolu ve ayar kolu

# ----------------------------------------------------------- KIRIS DUZENI
KIRIS_ALT_W = 8.0        # mentese ekseninden kiris alt yuzune (yatak blogu icin)
TASIYICI_TABAN = 4.0     # tasiyici alt yuzu ile cubuk ekseni arasi (kat: 2.5 taban + 1.5)
KIRIS_UST_W = KIRIS_ALT_W + KIRIS_T            # 16
CUBUK_EKSEN_W = KIRIS_UST_W + TASIYICI_TABAN   # 20 (cubuk ekseni, w)
RAY_UST_W = CUBUK_EKSEN_W + CUBUK_D / 2.0      # 21.5 (ray ust duzlemi = cubuk ustu)
TASIYICI_GEN = 28.8      # tasiyici toplam genislik (+-14.4; etekte M3 kilavuzu icin)
TASIYICI_PAY = 0.2       # etek ile kiris arasi pay
OMUZ_H = 0.3             # omuz seviyesi (cubuk ekseninin ustunde)
OLUK_YARI = 1.6          # oluk yari genisligi
CUBUK_OLUK_R = 1.6       # cubuk yuvasi yaricapi (3.2 mm)
CUBUK_MERKEZ_DZ = 0.1    # cubuk yuvasi merkezi, cubuk ekseninin ustunde
# Tel yatagi ("L basamak"): dis tarafta (|y| buyuk) dayanak duvari, tabani tel ALT yuzunde duz;
# ic tarafta (bilye tarafi) taban tel eksenine yakin biter, oradan omuza TEL_PAH_ACI ile iner.
# Bilye teli dis-asagi ittigi icin tel duvara ve tabana yaslanir; ic kose bilyeye degmez (kontrol.py).
TEL_EKSEN_W = CUBUK_EKSEN_W + TEL_YUKSEKLIK    # tel ekseni (w)
TEL_USTU_W = TEL_EKSEN_W + TEL_D / 2.0         # tel ustu (w)
TEL_TABAN_W = TEL_EKSEN_W - TEL_D / 2.0        # yatak tabani = tel alt yuzu (21.37)
TEL_DUVAR_W = TEL_EKSEN_W                      # dayanak duvari ust yuzu (tel ustunu gecmez)
TEL_YATAK_PAY = 0.04     # tel ile dayanak duvari arasi pay (baski toleransi ayrica ~0.1)
TEL_DUVAR_Y = -RAY_ARALIK / 2.0 - TEL_D / 2.0 - TEL_YATAK_PAY   # duvar ic yuzu (-4.2)
TEL_DUVAR_T = 0.8        # dayanak duvari kalinligi (2 nozul)
TEL_TABAN_IC_Y = -RAY_ARALIK / 2.0 + 0.05      # taban ic kenari (-3.95): tel temas noktasini (-4.04) 0.09 asar;
                         # daha ici bilyeye yaklasir, daha disi baski toleransinda teli desteksiz birakir (kontrol.py taramasi)
TEL_PAH_ACI = 60.0       # ic pah: yataya gore (bilye teget ~34 derece, >= 45 sart); baskida alttan genisler (destek yok)
OMUZ_W = CUBUK_EKSEN_W + OMUZ_H
OLUK_TABAN_W = RAY_UST_W - OLUK_DERINLIK

TUNEL_DUVAR = 4.9        # tunel yan duvari (M3 deligi icin kalin): y = 9.5 .. 14.4
ETEK_IC_Y = KIRIS_G / 2.0 + TASIYICI_PAY   # tasiyici etegi ic yuzu |y| (kiris + pay): KIRIS_G 21 -> 10.7 (etek 10.7..14.4)
TUNEL_VIDA_ETEK_PAY = 1.7   # vida ekseni - etek ic yuzu: kilavuz (2.6) ic duvari 0.4 mm + yaricap 1.3
TUNEL_VIDA_Y = round(ETEK_IC_Y + TUNEL_VIDA_ETEK_PAY, 3)   # tunel dusey M3 vida ekseni (|y|), KIRIS_G'den turetilir:
                         # KIRIS_G 21 -> 12.4; kilavuz duvari ic 0.4 / dis 0.7 mm, tunel deligi (3.2) ic 1.3 / dis 0.4 mm
                         # (iki tarafta >= 1 nozul). Etek ic yuzu kiris ile birlikte kayar, dis yuz (TASIYICI_GEN/2) sabit:
                         # KIRIS_G buyurse etek daralir ve kontrol.py 'tunel vida ekseninde etek ...' kontrolu uyarir.
TUNEL_VIDA_U = (25.0, 125.0, 225.0)   # indeks delikleri (10 mm izgara) ile 5 mm ayri
TUNEL_TAVAN_T = 3.0       # 2 -> 3: tavan alt yuzu 1 mm indi, dis ust yuz (18.7) ayni kalir
TUNEL_YARIK = 10.5       # tavanda yol boyunca gorus yarigi (bilye 15 mm, yarikdan cikamaz)

# -------------------------------------------- INDEKS DELIKLERI / KAFES (j)
INDEKS_D = 3.2           # indeks deligi capi
INDEKS_DER = 4.0         # derinlik (tasiyici omzundan asagi)
INDEKS_ADIM = 10.0       # x = -230 .. +230, 10 mm adim (x = 0 iki parcanin birlesimi)
INDEKS_MAX = 230.0       # kullanilan en uc konum (kafes merkezi)
INDEKS_Y = 11.9          # |y|: tunel duvari / omuz bolgesi ortasi
KAFES_IC_BOY = BILYE_D + 0.3   # 14.3
KAFES_UC_DUVAR = 2.0
KAFES_DUVAR_ALT_W = 23.0 # uc duvarlarinin alt kenari (ray/tel ustunden >= 1.3 mm yuksek)
PIM_ADIMI = 20.0         # pimler kafes merkezinden +-PIM_ADIMI/2 (x), her yanda bir
PIM_D = 2.8              # basili pim capi (3.2 deliginde 0.2 pay)
PIM_BOY = 3.6            # deligin 4.0 derinliginden kisa
INDEKS_DELIK_MAX = INDEKS_MAX + PIM_ADIMI / 2.0   # +-230 konumunun dis pimi icin 240'a kadar delik
KAFES_KONUMLARI = (-230.0, -150.0, -80.0, 0.0, 80.0, 150.0, 230.0)

# ------------------------------------------------------------- MENTESE
KULE_Y_IC = 16.0         # kule ic yuzu y (tasiyici etegi +-14.4 disinda)
KULE_T = 8.0             # kule kalinligi (y: 16..24)
KULE_TABAN_YARI = 22.0   # kule taban yari genisligi (x)
KULE_BOSS_D = 18.0         # kule ust boss capi (z = H: kule yuksekligi 129 bundan gelir)
YATAK_Y0, YATAK_Y1 = 4.0, 10.0   # yatak blogu y araligi (|y|)
YATAK_UZUN = 24.0        # yatak blogu u boyu
YATAK_DUVAR = 2.5
FLANS_Y0 = KULE_Y_IC - 10.0      # kule ayak flansi y araligi: 6.0 .. 16.0 (ic yuze 10 mm)
FLANS_X = KULE_TABAN_YARI        # flans x yari genisligi (22)
FLANS_VIDA_X = (-16.0, 16.0)     # flans vida deligi x konumlari
FLANS_VIDA_Y = FLANS_Y0 + 5.0    # flans vida deligi y (flans ortasi: 11.0)
# Ara bilezik (PLA basilir): kule ic yuzu y = 16 ile rulman dis yuzu y = 9.8 arasi bosluk
# (rulman yuvada tabana oturur: YATAK_Y1 - RULMAN_YUVA_DER = 5.8, +B 4.0 = 9.8)
ARA_BILEZIK = round(KULE_Y_IC - (YATAK_Y1 - RULMAN_YUVA_DER + RULMAN_B), 3)   # 6.2
ARA_BILEZIK_D_IC = 3.2           # M3 mil gecisi
ARA_BILEZIK_D_DIS = 5.0          # kullanici karari; duvar (5.0 - 3.2) / 2 = 0.9 mm >= 2 x 0.4 nozul
ARA_BILEZIK_ADET = 4             # 2 kullanim + 2 yedek

# --------------------------------------------------------------- SERVO
# MG996 (kullanici cizimi; mm). Tabandan yukseklikler: kulak alt 28.3 (uretici cizimi), kulak ust 30.8 (T 2.5),
# kasa tepesi 36.8, boynuz alt 42.8, boynuz ust 44.8. Mil gövde ucundan 10.1 (diger uc 29.9).
SERVO_L = 40.7           # govde boyu (x, MG996R kaynak 40.7); kulakli 54.5
SERVO_G = 20.2           # en genis olcu (z, uretici cizimlerinde 19.7 / 20.0 / 20.2: en kotu durum): pencere ve model buna gore
SERVO_H = 44.8           # toplam yukseklik (boynuz ustu = mil ucu)
SERVO_KULAK_L = 54.5     # kulaklar dahil boy
SERVO_KULAK_ARALIK = 49.5   # kulak delik araligi (x)
SERVO_KULAK_DZ = 10.0    # kulak delik araligi (z)
SERVO_KULAK_YUVA_D = 5.0 # kulak yuvasi capi (M4 icin M4_DELIK = 4.4 gecer)
SERVO_KULAK_ALT = 28.3   # alt yuzden kulak alt yuzune (uretici cizimi; yatak oturma tablasi = bu deger)
SERVO_KULAK_T = 2.5      # kulak kalinligi
SERVO_MIL_OFS = 10.1     # milin govde ucundan uzakligi (-x ucu)
SERVO_MIL_H = 8.0        # kasa tepesinden mil ucuna (boynuz ustu)
SERVO_PAY = 0.4          # pencere payi, HER YANDA: pencere 41.5 x 21.0. ABS (x 0.995 - 0.2): 41.09 >= 40.7 + 0.3 ve 20.70 >= 20.2 + 0.3 (gereken pay >= 0.354 / 0.302)
SERVO_KASA_BOSLUK = 6.0  # kasa tepesi ile boynuz alt yuzu arasi (cizim)
# kol adaptoru (stok boynuz uzerine vidalanir)
KOL_T = 4.0              # adaptor kalinligi (y)
BOYNUZ_T = 2.0           # stok boynuz kalinligi (cizim)
KOL_GOBEK_R = 11.0
KOL_UC_R = 6.0
KOL_MERKEZ_DELIK = 8.0   # boynuz vidasi/mil icin gecis
KOL_VIDA_PCD = 20.0      # boynuz delik dairesi capi (nominal)  OLCULECEK: kesin PCD
KOL_VIDA_PCD_MIN, KOL_VIDA_PCD_MAX = 18.0, 22.0   # ark yuvasi bu daire capi araligini tolere eder
KOL_VIDA_D = 2.2         # boynuz vida yuvasi genisligi (M2)  OLCULECEK
KOL_VIDA_N = 4
# servo yatagi (uzun yuvali ayak)
YATAK_SERVO_PLAKA_T = 6.0
YATAK_SERVO_X0, YATAK_SERVO_X1 = -22.0, 42.0   # plaka x araligi (mil=0)
YATAK_SERVO_UST = 58.0   # plaka ust z
AYAK_Y0, AYAK_Y1 = -51.0, -12.0   # ayak y araligi (blok bolgesi)
AYAK_SERIT_Y1 = -27.0    # yuvali serit ust siniri (kuleden 3 mm uzak)
AYAK_T = 4.0             # ayak kalinligi
YUVA_Y = (-32.0, -44.0)  # taban vida satirlari (y)
YUVA_SMAX = 118.0        # yuva yerel x ust sinir (mil=0)
TABAN_VIDA_X = (R_B[0] - A_KOL) + YUVA_SMAX   # 174 sabit taban vida x
# biyel (R-M7): 2 x M3 rotil (bilye saplamali) + M3 saplama (3 mm disli cubuk)
BIYEL_D = 3.0            # M3 disli cubuk (DIN 975 saplama + kontra somun)
# Rotil islevsel modeli (parcalar/rotil.py), iki uretim: "satin" = Robiz "Metal M3 Baglanti Parcasi" (tedarik.md 2.4;
# KAYNAKTA boy 19.5, genislik 6.0 = top alin yuzleri arasi [karar 2026-11-27], mafsal deligi 3.0, hareket ~20 derece;
# gerisi KAYNAKTA YOK, parca bulunamadi: MODEL DEGERI) ve "baski" = P1S + ABS yerinde (print-in-place) baski
# (karar 2026-11-27; kupon: delik 0.1-0.2 kucuk, dis olcu %0.5 kucuk, ABS = PLA; profil bambu_ayar/p1s_abs.json).
# Yerel cerceve: orijin top merkezi, pim +Y, saft +X. Montaj arayuzu ikisinde ayni: alin 6.0, y = BIYEL_Y +- 3.
ROTIL_URETIM = "baski"   # montajda kullanilan: "baski" | "satin"
ROTIL_TOP_B = 6.0        # top alin yuzleri arasi (kaynak "6 mm"); pim ekseni zarfi (her iki uretim)
ROTIL_GOV_B = ROTIL_TOP_B   # montaj arayuzu: pim ekseni zarfi (y = BIYEL_Y +- 3), kol yuzune teget
ROTIL_CUBUK_E = 6.0      # biyel cubugunun her rotile giren boyu e (tedarik.md 2.9, e >= 6)
ROTIL_SALINIM_HEDEF = 10.0   # derece, her yone (kaynak ~20 toplam)
ROTIL_SATIN = dict(
    boy=19.5,            # kafa dis kenari - saft ucu (kaynak)
    delik_d=3.0,         # top mafsal deligi (kaynak)
    gov_d=8.6,           # aluminyum kafa dis capi (ekvatorda et 0.95)
    gov_t=4.4,           # kafa / saft kalinligi (pim ekseni): top alnindan 0.8 geride (salinim payi)
    kure_d=6.6,          # pirinc top kure capi
    bosluk=0.05,         # BALL_CLEARANCE: yuva - kure radyal calisma boslugu
    gobek_d=4.0,         # top alin gobegi (paralel yan yuzler, pul/kol buraya oturur)
    agiz_pah=0.5,        # yuva agzi pahi (45 derece)
    kafa_pah=0.4, delik_pah=0.2, uc_pah=0.3, boyun_r=1.0,
    sap_d=5.5,           # saft capi (yanlar +-gov_t/2 duz)
    dis_d=3.0,           # M3x0.5 ic dis (6H), kozmetik: anma capi (DIN 975 cubuk Ø3 ile es)
    dis_derin=8.0, dis_pah=0.3,
    ped_t=0.0, ped_bosluk=0.0, ped_ic_pay=0.0,   # baski pedi yok
)
ROTIL_BASKI = dict(
    boy=19.5,            # metal parcayla ayni boy (biyel L0 hesabi ayni kalir)
    delik_d=M3_DELIK,    # 3.3: M3 gecis (kupon)
    gov_d=10.4,          # kafa: yuva r 3.9 + 1.3 et (3 hat x 0.42)
    gov_t=4.6,           # top alnindan 0.7 geride (salinim + ped bosluk payi)
    kure_d=7.0,          # top kure capi
    bosluk=0.40,         # radyal; delikler 0.1-0.2 kucuk ciktigi icin baskida ~0.3 kalir (yerinde baski)
    gobek_d=5.0,         # alt kure cikintisi <= 45 derece (gobek-kure birlesimi asin(2.45/3.5) = 44.4)
    agiz_pah=0.2,        # kucuk: buyuk boslukta bogaz kure yaricapindan kucuk kalsin (tutma)
    kafa_pah=0.4, delik_pah=0.2, uc_pah=0.3, boyun_r=1.0,
    sap_d=6.0,           # saft (yanlar +-2.3 duz): kilavuz deligine et 1.0 (y) / 1.7 (z)
    dis_d=M3_KILAVUZ,    # 2.6: DIN 975 cubuk ABS'ye kendi disini acar (+ kontra somun)
    dis_derin=8.0, dis_pah=0.3,
    ped_t=0.56,          # kirilip atilan ped (govde alti): 0.2 + 3 x 0.12 katman
    ped_bosluk=0.14,     # ped ustu - govde alti: dilimde tam 1 bos 0.12 katman (Bambu destek arayuzu = 1 katman)
    ped_ic_pay=0.6,      # ped ic kenari yuva agzindan bu kadar disarida (top bosluguna girmez)
)
ROTIL_BASKI_KATMAN = 0.12    # nesne katman yuksekligi (ilk katman profil 0.2)
ROTIL_BASKI_DUVAR = 4        # duvar sayisi (ince etler tam dolu)
ROTIL_BASKI_DOLGU = 100      # %
ROTIL_BASKI_BRIM = 3.0       # ABS kenar kalkmasina karsi (yalniz dis cevre)
ROTIL_BASKI_ADET = 3         # 2 kullanim + 1 yedek
_ROTIL_AKTIF = ROTIL_BASKI if ROTIL_URETIM == "baski" else ROTIL_SATIN
ROTIL_GOV_D = _ROTIL_AKTIF["gov_d"]                        # aktif kafa capi (solidworks_montaj R_ROTIL)
ROTIL_A = _ROTIL_AKTIF["boy"] - _ROTIL_AKTIF["gov_d"] / 2.0   # mafsal merkezi - saft agzi (baski 14.3 kesin)
BIYEL_Y = KOL_T / 2.0 + ROTIL_GOV_B / 2.0   # 5.0: rotil top yuzleri kol / ayar kolu seridine (y +-2) teget

# ---------------------------------------------------------- UC / LIMIT
UC_BLOK_T = 8.0          # durdurucu plaka kalinligi (u)
UC_BLOK_GEN = 28.8       # plaka genisligi (y, +-14.4)
KOL_ALT_W = 4.0          # uc blogu alt kol alt yuzu w
UC_KOL_U0 = 222.0        # alt kol baslangic u
UC_KOL_VIDA_U = (227.0, 249.0)   # alt kol dusey M3 vidalari (u)
UC_KOL_Y0, UC_KOL_Y1 = 3.2, 10.0 # alt kollar |y| (ortada ayar kolu serit yeri)
LIMIT_POST_X = 236.0     # kiris ucu limitoru x
LIMIT_POST_HW = 4.0      # limit sutunu x yari genisligi (5 -> 4: rotil/kol payi 1.0 -> 2.0 mm, ped cebi 5.2 icin duvar 1.4)
LIMIT_THETA_DEG = 11.5   # kiris limit acisi
PAD_D, PAD_T, PAD_CEP = 5.0, 3.0, 2.0   # TPU/kaucuk tampon: cap, boy, cepteki derinlik
# Limit sutunu y araligi (kol adaptoru y payi 1.2 -> 1.5): alt (dusuk y) kenar UC_KOL_Y0'dan 0.3 iceride; ped (d 5) alt
# kolun |y| 3.2..10 altinda kalir; cep (PAD_D + 0.2) duvari her yanda >= 0.8 mm (2 nozul), bu yuzden dis kenar kolun
# 0.3 mm disina cikar (kirisin y +-10.5 genisliginin icinde, etek |y| >= 10.7'den uzak).
LIMIT_POST_Y0 = 3.5      # sutun alt kenari |y| (kol adaptoru ust yuzu y = KOL_T/2 = 2.0 -> pay 1.5)
LIMIT_CEP_DUVAR = 0.8    # ped cebi duvari (2 nozul)
LIMIT_POST_PAD_Y = LIMIT_POST_Y0 + LIMIT_CEP_DUVAR + (PAD_D + 0.2) / 2.0   # ped / cep merkezi |y| = 6.9
LIMIT_POST_Y1 = LIMIT_POST_PAD_Y + (PAD_D + 0.2) / 2.0 + LIMIT_CEP_DUVAR   # sutun dis kenari |y| = 10.3
# Cift yanli limit (-y temasi). Servo r_b'ye gore kayar (govde x = r_b - 30 - 17.35 .. r_b - 30 + 37.15): 6 r_b'nin govde
# araliklari uc uca biner ve x ~ 38..257.2'yi kaplar, -y (|y| 3.5..11.5) tabandan dikilecek hicbir sutun bu bolgede
# servoya carpmadan duramaz. Tek serbest bolge x > 257.15 (r_b = 250 govdesi / kulagi orada biter); +x kulak M4 vidasi
# (x = 254.65, Oe 9 baslik/somun/rondela) 259.15'e erisir, bu yuzden sutun x >= 260.5'te dikilir ve kisa bir kol (8.8 mm)
# servo govdesi ve kolunun ustunden kirisin alt kolunun altina uzanir (kopru, parca g_limit_kopru).
LIMIT_KOPRU_X0 = 260.5   # sutun ic yuzu x (servo kulagi 257.15'e 3.35, kulak vida basi 259.15'e 1.35, kol adaptoru 256'ya 4.5 mm)
LIMIT_KOPRU_W = 10.0     # sutun x genisligi (kesit 10 x 8)
LIMIT_KOPRU_KOL_Y0, LIMIT_KOPRU_KOL_Y1 = -11.5, -3.5   # kol ustu y: kol adaptoru (y = -2) payi 1.5; kol z >= 62.5 > yatak ust z 58
LIMIT_KOPRU_Y0, LIMIT_KOPRU_Y1 = -11.0, -3.0   # sutun/ayak/destek y: yatak kenari (y = -12) payi 1.0; sutun x >= 260.5'te kolun disinda
LIMIT_KOPRU_X = 255.1    # ped / cep merkezi x (kolun ucu x = 251.7; cep duvari 0.8, beyaz alt yuz u = 253.8..258.9 icinde)
LIMIT_KOPRU_ALT_Z = 62.5   # kol alt yuzu z: servo kolu taramasi z_max 61 + 1.5 payi
LIMIT_KOPRU_EGIM = 1.2     # kol altindaki destek (sutuna dogru): yukseklik / yatay = 1.2 (50 derece, destek gerekmez)
LIMIT_KOPRU_AYAK_X1 = 291.0   # ayak +x ucu (2 x ahsap vidasi 4x14, x = 277 ve 286)
LIMIT_KOPRU_AYAK_Y1 = -1.0    # ayak uzantisi (x > sutun) y ust kenari: 10 mm genis, vida basi (8) sigar
TEL_CIKIS_Y = -7.5       # tel plaka deligi y (ray ucundan 5 mm aralikta yana kirilir)
# ToF (VL53L0X, CJMCU-530) braketi
TOF_KART_Y, TOF_KART_W = 10.5, 13.3   # CJMCU-530 karti y x w (satici listeleri + fotograf)
TOF_KART_PAY = 0.2
TOF_KART_DW = 0.0        # kart cebi merkezinin pencere eksenine (w) gore kaymasi  OLCULECEK (sensor ofseti)
TOF_BASLIK_N = 4         # VIN, GND, SCL, SDA (2.54 adim); XSHUT/GPIO1 pini yok
TOF_BASLIK_YARI = (TOF_BASLIK_N - 1) * 2.54 / 2.0 + 1.2   # arka yuva yari kenari (pin satiri yonu bilinmedigi icin kare)
TOF_MONTAJ_DELIK_D = 3.0 # kart montaj deligi (foto); konumu OLCULECEK -> kartta pim yok, yalniz cep
TOF_PCB_T = 1.6          # kart kalinligi  OLCULECEK
TOF_SENSOR_H = 1.5       # sensor govdesinin karttan yuksekligi  OLCULECEK
TOF_PENCERE_D = 13.0     # tampon plakasi penceresi (>= 12; 30 mm'de 25 derece FOV = 13.3)
TOF_HALKA_OD = 16.0      # pencere cevresindeki halka (bilyenin pencereye girmesini onler)
TOF_HALKA_T = 1.0        # TPU/kaucuk halka kalinligi
TEL_KELEPCE = (22.0, 8.9, 8.0)    # w x y x u
KEL_Y0, KEL_Y1 = -14.4, -5.5      # tel kelepcesi y araligi (ToF konisi |y| < 4.9 disinda)
KLEMENS_L, KLEMENS_G = 10.4, 7.0  # 2'li 5.08 mm vidali klemens cebi (w x y)  DOGRULA

# ------------------------------------------------------- ESP32 / KABLO
# Breadboard 830 nokta (kullanici OLCTU 2026-11-24): 164 x 55.7 x 9.5; BB_H modelde 8.5 kaldi (govde, 9.5 = pin dahil)
BB_L, BB_G, BB_H = 164.0, 55.7, 8.5
ESP_SIRA_ARALIK = 22.86  # NodeMCU iki pin sirasi arasi (hesap: 3.81 + 3 x 2.54 = 11.43 yari), kartla teyit OLCULECEK
ESP_PLAKA_PAY_X, ESP_PLAKA_PAY_Y = 9.0, 3.5   # breadboard disinda plaka payi (x: kose vidalari icin)
ESP_PLAKA = (BB_L + 2 * ESP_PLAKA_PAY_X, BB_G + 2 * ESP_PLAKA_PAY_Y, 3.0)   # 182 x 62.7 x 3 (P1S 256)
ESP_AYAK_H = 6.0
ESP_AYAK_D = 8.0         # dolu ayak (breadboard arka yapiskani / bant ile; vida yok)
ESP_X0, ESP_Y0 = 28.0, 7.3   # plaka sol alt kose (taban cercevesi): kule flansi x <= 22 ile 6 mm; ust kenar y = 70 (taban kenari, plaka 62.7)
KABLO_ICI_D = 9.0        # C klips / dikme kanali / gromet ic cap: 8 tel x Ø1.6'da cevrel Ø8.4 + 0.6 pay (SPEC 2.4); 8.0 idi
AHSAP_VIDA_BOY = 14.0    # ahsap vidasi 4x14 boyu (kavrama = boy - plastik kalinligi; MDF'de <= TABAN_T - 6)
AHSAP_BAS_D = 8.0        # ahsap vidasi 4x14 basi
AHSAP_BAS_K = None       # baş yuksekligi  OLCULECEK (geometriyi etkilemez)
# XH-M401 (61 x 41 x 27): sol alt kose, vidasiz (kablo bagi + cep)
XH_L, XH_G, XH_H = 61.0, 41.0, 27.0
XH_X0, XH_Y0 = -141.0, -62.0   # modul sol alt kose (taban cercevesi)
XH_PAY_X, XH_PAY_Y = 10.0, 6.0 # plaka payi: x ucunda ahsap vidasi (baş 8 + pay), y yaninda kablo bagi yuvasi
XH_PLAKA_T = 3.0
XH_CEP_PAY = 0.2         # modul ile koseli dayanak arasi pay
XH_DAYANAK_T, XH_DAYANAK_H, XH_DAYANAK_KOL = 2.0, 4.0, 8.0   # kose dayanak kalinligi / yuksekligi / kol boyu
XH_BAG_YUVA = (10.0, 3.0)      # kablo bagi (2.5 x 100 mm) yuvasi x, y; yuvalar modul x ortasindan +-XH_BAG_DX
XH_BAG_DX = 15.0
KOND_D, KOND_H = 10.0, 16.0    # 1000 uF 10x16 (Motorobit sepeti)
KOND_BACAK_ARALIK, KOND_BACAK_D = 5.0, 0.6   # Ø10 radyal standart  OLCULECEK
KABLO_D_INCE = 1.2             # ince kablo dis capi  OLCULECEK (0.22 mm2 gri; testler 1.6'ya kadar)
SERVO_KABLO_D = 2.4            # servo kablo dis capi  OLCULECEK

# ---------------------------------------------------- KABLO YOLLARI / KANALLARI
# Kaynak: docs/mekanik/kablolama.md (A0 dogrulamasi sonrasi duzeltilmis sayilar). Taban cercevesi: x, y, z (z = 0 taban
# ustu); kiris cercevesi: u, y, w. Kiris yan klipsleri kirisle doner; dikme, oluk, gromet, ayak sabittir.
# Kiris yan klipsi (a: etek vidasina, b: uc blogu kilavuzuna). Halka ekseni u yonunde, kiris -y yan yuzunde.
KABLO_YAN_YUZ = TASIYICI_GEN / 2.0       # 14.4: tasiyici / tunel / uc blok dis yuzu (|y|)
KABLO_KLIPS_PLAKA_T = 2.4                # plaka kalinligi (y): 6 nozul
KABLO_KLIPS_IC_D = 9.0                   # halka ic cap (8 tel x Ø1.6: cevrel 8.4 + 0.6)
KABLO_KLIPS_DUVAR = 2.4                  # halka duvari
KABLO_KLIPS_ACIKLIK = 6.0                # halka ust acikligi (kablo itilerek girer)
KABLO_YAN_Y = KABLO_KLIPS_PLAKA_T + KABLO_KLIPS_IC_D / 2.0 + KABLO_KLIPS_DUVAR   # 9.3: halka ekseni yan yuzden disarida
KABLO_YAN_W = RAY_UST_W                  # 21.5: halka ekseni yuksekligi (w)
KABLO_KLIPS_U = 14.0                     # plaka boyu (u)
KABLO_KLIPS_A_U = (-180.0, -70.0, 70.0, 180.0)   # etek vida delikleri (ray.ETEK_DELIK_U = 70, 180; -x tarafi ayna)
KABLO_KLIPS_A_VIDA_W = (KIRIS_ALT_W + CUBUK_EKSEN_W - TASIYICI_TABAN) / 2.0   # 12.0: etek vida yuksekligi (ray.py wm)
KABLO_KLIPS_A_W = (9.0, 30.0)            # a plaka w araligi
KABLO_KLIPS_B_U = (-260.0, 260.0)        # uc blogu kilavuzu (blok u = 256..264 ortasi)
KABLO_KLIPS_B_VIDA_W = 34.0              # b vida yuksekligi: halka (w 14.6..28.4) disinda, kelepce kilavuzu (w 30.03) ile 1.37 mm duvar
KABLO_KLIPS_B_W = (11.0, 37.0)           # b plaka w araligi
KABLO_KILAVUZ_DER = 6.0                  # uc blogu yan yuz kilavuz deligi derinligi (M3 x 8 kendinden kilavuzlu, plaka 2.4)
# Kablo dikmesi (taban, sabit): iniş yaylarinin ucu, dusey kanal
DIKME_PLAKA_X = (-35.0, 0.0)             # plaka x (servo yatagi kayan ayak izi x >= 2.8)
DIKME_PLAKA_Y = (-45.0, -27.0)           # plaka y (kule duvari y -24: 3 mm)
DIKME_PLAKA_T = 3.0
DIKME_KOLON_X = (-22.0, -8.0)
DIKME_KOLON_Y = (-43.0, -29.0)
DIKME_H = 64.0                           # toplam yukseklik
DIKME_KANAL = (-15.0, -33.7)             # dusey kanal ekseni (x, y)
DIKME_KANAL_D = 9.4                      # kanal ic cap (duvar 2.3)
DIKME_KANAL_Z = (6.0, 62.0)              # kanal z araligi (ustte 2 mm huni)
DIKME_VIDA = ((-30.0, -36.0), (-5.0, -36.0))     # ahsap vidasi 4x14 (Ø4.4)
# On oluk (taban ustu, servo/XH guc-sinyal hatti). y araligi: K03 mevcut yolu (y = -68.6, Ø1.6) 0.3 mm disarida kalir
# (spec -61.5 merkezi / dis 14.8: ayni genislik, 1.4 mm +y'ye kaydi; servo yatagi ayak izine -51'e 1.7 mm).
ON_OLUK_Y = (-67.5, -52.7)               # dis genislik 14.8
ON_OLUK_H = 10.0
ON_OLUK_DUVAR = 2.4
ON_OLUK_TABAN = 2.0
ON_OLUK_KULAK = 8.0                      # uc kulagi x boyu (merkezde Ø4.4 delik, 4x14 ahsap vidasi)
ON_OLUK_KULAK_T = 3.0
ON_OLUK_A_X = (-56.0, 48.0)              # gövde x (kapakli): kulaklar -64..-56 ve 48..56
# b: spec 66..176; mevcut K03 (x = 65.67 dusey y kosusu, z 8) ve K06 (x = 160 y kosusu, z 5) yollari kablo rotasi S2'de
# degisene kadar 66.5..159.5'e girmez: gövde 75..150.6 + kulaklar 67..75 / 150.6..158.6. S2 sonrasi x1 176'ya uzatilir.
ON_OLUK_B_X = (75.0, 150.6)
ON_OLUK_KAPAK = (11.6, 1.6)              # kayar kapak genislik (y) x kalinlik; boy = a gövdesi
ON_OLUK_KAPAK_Z = (7.3, 8.9)             # kapak z araligi (olukta Z 7.2..9.0, 1.0 x 1.8 oluk)
ON_OLUK_KAPAK_OLUK = (1.0, 7.2, 9.0)     # (y derinligi, z0, z1) kapak kilavuz olugu (kapak 11.6 + 2 x 0.2 pay)
# Gromet delikleri (MDF 18, matkap, frezeli oyuk yok) ve kovanlar
GROMET_D = 12.0                          # G1, G2a delik capi (kovan Ø11.6: pay 0.4)
GROMET_KUCUK_D = 8.0                     # G3, G2b delik capi (kovansiz, kenari zimparali)
GROMET_TUP_D = 11.6
GROMET_FLANS = (16.0, 1.5)               # flans Ø x kalinlik
GROMET_G1 = (-55.0, -40.0)               # dikme kanalinin batisi (flans x -63..-47)
GROMET_G2A = (90.0, -2.0)                # ESP onu (flans y -10..6; ESP plakasi y >= 8, yatak ayak blogu y <= -12)
GROMET_G2B = (108.0, -2.0)               # Ø8
GROMET_G3 = (85.0, (ON_OLUK_Y[0] + ON_OLUK_Y[1]) / 2.0)   # Ø8, oluk b tabaninda
# Taban ayagi (MDF altina, taban 20 mm kalkar: klips halkasi dis Ø15 + plaka 3 = 18, 2 mm pay)
TAB_AYAK = (40.0, 28.0, 20.0)            # x, y, z
TAB_AYAK_DUVAR, TAB_AYAK_PLAKA = 2.4, 4.0
TAB_AYAK_VIDA_DX = 12.0                  # plaka merkezinden +-x (Ø4.4)
TAB_AYAK_XY = tuple((sx * 315.0, sy * 50.0) for sx in (-1, 1) for sy in (-1, 1))
# kablo_tutucu (C klips): 4x14 ahsap vidasi icin Ø4.4, baslik (Ø8) halka dis yaricapindan (7.5) disarida kalsin diye
# plaka 31 x 14 (eski 24 x 14, 2 x M3 Ø3.2: MDF'ye tutmaz, ahsap vidasi basi halkaya binerdi)
TUTUCU_PLAKA = (31.0, 14.0, 3.0)
TUTUCU_VIDA_DX = 11.5
TUTUCU_USB = (10.5, 56.0)                # USB halkasi (eksen y), K19 ESP USB -> PC (spec 13.5: plaka 31 ESP plakasina (x >= 28) 1 mm binerdi)
# Alt yol tutuculari (taban altinda, halka asagi): (x, y, z ekseni donusu derece). Halka ekseni yol dogrultusunda.
# Konum, alt vida - ust vida plan mesafesi >= 15 mm kuralina (kontrol.py) gore secildi: U1 = G1 -> G2a (14.7 derece),
# U2 = G3 -> G2b (68.4 derece).
ALT_VIDA_UST_MESAFE = 15.0
KABLO_ALT_TUTUCU = ((37.8, -15.7, -75.3), (68.7, -7.6, -75.3), (96.5, -31.1, -21.6))
OLCULECEK = {
    "ESP_SIRA_ARALIK": "NodeMCU iki pin sirasi arasi (22.86 beklenen)",
    "ESP_KART_T": "PCB + modul kalinligi",
    "BB_G": "breadboard eni (54-56)",
    "TOF_KART_DW": "sensor eksen ofseti (foto ~2 mm)",
    "TOF_MONTAJ_DELIK_D": "ToF montaj deligi konumu",
    "TOF_PCB_T": "ToF PCB kalinligi",
    "TOF_SENSOR_H": "ToF sensor yuksekligi",
    "KOL_VIDA_PCD": "boynuz delik dairesi (18-22 arasi yuva tolere eder)",
    "KOL_VIDA_D": "boynuz vida capi",
    "ROTIL_GOV_B": "rotil top alin genisligi (6, kaynak) + model degerleri: kafa Ø, kure Ø, a (ROTIL_* blogu)",
    "AHSAP_BAS_K": "ahsap vida basi yuksekligi",
    "XH_KLEMENS": "XH IN/OUT klemens yonu ve adimi",
    "KABLO_D_INCE": "Motorobit gri kablo dis capi (1.2 yer tutucu)",
    "KOND_BACAK_ARALIK": "kondansator bacak araligi (5.0) ve capi (0.6)",
    "ARA_BILEZIK_D_DIS": "623ZZ ic halka omuz capi (bilezik dis 5.0 ile uyum)",
    "SERVO_KABLO_D": "servo kablo dis capi ve cikis yeri",
}

# --------------------------------------------------- TURETILMIS DEGERLER
BIYEL_L0 = H + AYAR_DELIK_W - SERVO_Z          # 70
K_S = {r: A_KOL / r for r in R_B}              # ~ a / r_b


def bilye_merkezi(cubuk=None, tel=None, r=None):
    """Bilye merkezi (y, w): cubuk (+y) ve tele (-y) teget, ray ustunde.
    cubuk / tel = (y, w, yaricap); verilmezse params degerleri (kontrol.py modelden olcer)."""
    ry, rw, rr = cubuk or (RAY_ARALIK / 2.0, CUBUK_EKSEN_W, CUBUK_D / 2.0)
    ty, tw, tr = tel or (-RAY_ARALIK / 2.0, CUBUK_EKSEN_W + TEL_YUKSEKLIK, TEL_D / 2.0)
    br = BILYE_R if r is None else r
    d1, d2 = br + rr, br + tr
    dy, dw = ty - ry, tw - rw
    d = math.hypot(dy, dw)
    aa = (d1 * d1 - d2 * d2 + d * d) / (2 * d)
    hh = math.sqrt(d1 * d1 - aa * aa)
    my, mw = ry + aa * dy / d, rw + aa * dw / d
    c1 = (my + hh * dw / d, mw - hh * dy / d)
    c2 = (my - hh * dw / d, mw + hh * dy / d)
    return c1 if c1[1] > c2[1] else c2   # ust cozum


def tof_halka_yuzu_u():
    """ToF ucunda bilyenin dayandigi halka yuzu (u): bilye merkezi BILYE_MERKEZ_MAKS'ta
    dururken halkanin ic kenarina (r = pencere/2) temas eder. Duz plaka yuzu 255'te olsaydi
    bilye pencereye girer ve merkezi daha ileri giderdi (NOTLAR.md)."""
    rho = TOF_PENCERE_D / 2.0
    return (BILYE_DURDURMA_U - UC_BILYE_R) + math.sqrt(UC_BILYE_R ** 2 - rho ** 2)   # basili ToF blogu: 15 mm bilye


if __name__ == "__main__":
    import sys
    if "--olculecek" in sys.argv:
        for ad, aciklama in OLCULECEK.items():
            print(f"{ad:26s} {aciklama}")
