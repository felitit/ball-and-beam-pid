"""BASKI_TAKIP.xlsx icerigi (2/2): montaj adimlari, MDF delik konumlari, alinacaklar, parca aciklamalari.
Saf veri (openpyxl, cadquery yok). Sayilar params.py'den hesaplanir; kaynak: docs/mekanik/tedarik.md 2.9,
docs/satin-alma/mekanik-kalemler.md, mekanik-testler.md (T2-T12), kablolama.md bolum 9, parcalar/*.py.
Kaynakta olmayan bilgi "kaynakta yok" diye yazilir.
"""

import math
from dataclasses import dataclass

import params as P

AHSAP_PILOT = "Ø2,5-3,0"
PILOT_DERINLIK = 12   # MDF 18'de vida kavramasi en cok 12 mm (tedarik 2.9)

# ------------------------------------------------------------------------------ MDF delikleri
@dataclass(frozen=True)
class Delik:
    id: str
    parca: str
    x: float          # taban cercevesi (MDF merkezi), mm
    y: float
    vida: str
    not_: str

    @property
    def mdf_x(self) -> float:   # sol-alt koseden
        return round(self.x + P.TABAN_L / 2.0, 2)

    @property
    def mdf_y(self) -> float:
        return round(self.y + P.TABAN_G / 2.0, 2)


V414 = "ahşap vidası 4x14"


def _ust_vidalar() -> list:
    """Tabana ÜSTTEN ahşap vidasıyla bağlanan parçaların delikleri (params.py; parça kodundaki konumlar)."""
    v = V414
    h = []
    for sgn, ad in ((1, "+y"), (-1, "-y")):
        for x in P.FLANS_VIDA_X:
            h.append(Delik(f"KULE{ad}{x:+.0f}", f"b_mentese_kule ({ad} kule)", x, sgn * P.FLANS_VIDA_Y, v,
                           "flanş deliğinden şablonla işaretle"))
    for y in P.YUVA_Y:
        h.append(Delik(f"YATAK{y:+.0f}", "c_servo_yatagi (yuvalı ayak)", P.TABAN_VIDA_X, y, v + " + M4 pul",
                       "sabit vida: yatak yuvada kayar (x_mil = r_b - 30)"))
    lx, ly, _ = P.ESP_PLAKA
    kose = P.ESP_PLAKA_PAY_X / 2.0
    for xi, x in enumerate((kose, lx - kose)):
        for yi, y in enumerate((kose, ly - kose)):
            h.append(Delik(f"ESP{xi}{yi}", "h_esp32_plaka (köşe)", P.ESP_X0 + x, P.ESP_Y0 + y, v,
                           "plaka +y kenarı MDF kenarıyla aynı hizada: kenar payı 4,5 mm, pilot şart"
                           if yi == 1 else "köşe deliği"))
    xlx, xly = P.XH_L + 2 * P.XH_PAY_X, P.XH_G + 2 * P.XH_PAY_Y
    ox, oy = P.XH_X0 - P.XH_PAY_X, P.XH_Y0 - P.XH_PAY_Y
    for i, x in enumerate((P.XH_PAY_X / 2.0, xlx - P.XH_PAY_X / 2.0)):
        h.append(Delik(f"XH{i}", "h_xh_plaka (uç)", ox + x, oy + xly / 2.0, v, "modül vidasız"))
    for dx in (-11.5, 11.5):
        h.append(Delik(f"LIMIT+Y{dx:+.1f}", "g_limit_ayagi (+x ucu, +y)", P.LIMIT_POST_X + dx, 6.0, v, "tek sütun"))
    for dx in (-11.5, 11.5):
        for sgn in (1, -1):
            h.append(Delik(f"LIMITCIFT{sgn:+d}{dx:+.1f}", "g_limit_cifti (-x ucu)", -(P.LIMIT_POST_X + dx), sgn * 6.0,
                           v, "iki sütun tek parça"))
    for x in (P.LIMIT_KOPRU_AYAK_X1 - 14.0, P.LIMIT_KOPRU_AYAK_X1 - 5.0):
        h.append(Delik(f"KOPRU{x:.0f}", "g_limit_kopru (+x ucu, -y)", x,
                       (P.LIMIT_KOPRU_Y0 + P.LIMIT_KOPRU_AYAK_Y1) / 2.0, v, "ayak uzantısı"))
    return h


def _kablo_ust_vidalar() -> list:
    """Kablo yolları: tabana üstten vidalanan parçalar (dikme, ön oluk, USB tutucu)."""
    h = [Delik(f"DIKME{i}", "h_kablo_dikme (taban plakası)", x, y, V414, "dikme x -35..0, y -45..-27")
         for i, (x, y) in enumerate(P.DIKME_VIDA, 1)]
    ym = (P.ON_OLUK_Y[0] + P.ON_OLUK_Y[1]) / 2.0
    k = P.ON_OLUK_KULAK / 2.0
    for ad, (x0, x1) in (("A", P.ON_OLUK_A_X), ("B", P.ON_OLUK_B_X)):
        for i, x in enumerate((x0 - k, x1 + k), 1):
            h.append(Delik(f"OLUK-{ad}{i}", f"h_kablo_kanali_{ad.lower()} (kulak)", x, ym, V414, "kulak ortası"))
    ux, uy = P.TUTUCU_USB
    for i, dx in enumerate((-P.TUTUCU_VIDA_DX, P.TUTUCU_VIDA_DX), 1):
        h.append(Delik(f"USB{i}", "h_kablo_tutucu (USB halkası)", ux + dx, uy, V414, "halka ekseni y"))
    return h


def _alt_vidalar() -> list:
    """Tabanın ALT yüzüne vidalanan parçalar (alt yol tutucuları, taban ayakları). Not: tabanı ters çevirince
    uzun kenar ekseninde ayna olur (Y' = 140 - Y); işaretlemeyi üstten yapıp delmeden önce alta geçir."""
    not_ = "ALT yüzden vidala (MDF'yi delme, pilot derinliği en çok 12 mm)"
    h = []
    for i, (x, y, aci) in enumerate(P.KABLO_ALT_TUTUCU, 1):
        c, s_ = math.cos(math.radians(aci)), math.sin(math.radians(aci))
        for j, dx in enumerate((-P.TUTUCU_VIDA_DX, P.TUTUCU_VIDA_DX), 1):
            h.append(Delik(f"ALT{i}-{j}", f"h_kablo_tutucu (alt yol {i})", x + dx * c, y + dx * s_, V414, not_))
    for i, (ax, ay) in enumerate(P.TAB_AYAK_XY, 1):
        for j, dx in enumerate((-P.TAB_AYAK_VIDA_DX, P.TAB_AYAK_VIDA_DX), 1):
            h.append(Delik(f"AYAK{i}-{j}", f"h_taban_ayagi ({i})", ax + dx, ay, V414, not_))
    return h


def _gromet_delikleri() -> list:
    ok = "matkap, MDF'yi DELİP geçer"
    return [
        Delik("G1", "h_kablo_gromet (G1)", *P.GROMET_G1, f"Ø{P.GROMET_D:g} {ok}", "dikme kanalının batısı; kovan takılır"),
        Delik("G2A", "h_kablo_gromet (G2a)", *P.GROMET_G2A, f"Ø{P.GROMET_D:g} {ok}", "ESP önü; kovan takılır"),
        Delik("G2B", "G2b (kovansız)", *P.GROMET_G2B, f"Ø{P.GROMET_KUCUK_D:g} {ok}", "kenarı zımparalı"),
        Delik("G3", "G3 (ön oluk b tabanı)", *P.GROMET_G3, f"Ø{P.GROMET_KUCUK_D:g} {ok}",
              "oluk b tabanındaki Ø8 deliğin altı; kenarı zımparalı"),
    ]


def mdf_delikleri() -> tuple:
    return tuple(_ust_vidalar() + _kablo_ust_vidalar() + _alt_vidalar() + _gromet_delikleri())


def vida_4x14_adedi() -> int:
    return sum(1 for d in mdf_delikleri() if d.vida.startswith(V414))


# ------------------------------------------------------------------------------ MONTAJ
@dataclass(frozen=True)
class Adim:
    id: str
    asama: str
    is_: str
    parcalar: tuple
    birlesir: str
    eleman: str
    alet: str
    nasil: str
    kontrol: str
    test: str = "-"


KUMPAS = "dijital kumpas"
IMBUS = "imbus anahtar takımı"
_PILOT = (f"MDF pilot {AHSAP_PILOT}, derinlik en çok {PILOT_DERINLIK} mm (matkap ucuna bant işareti sar)")

MONTAJ = (
    Adim("M01", "0 Hazırlık", "Aletleri ve basılı parçaları hazırla", (), "-", "-",
         f"{KUMPAS}, matkap + 2,5 / 3,0 mm uç, tornavida, {IMBUS} (M3, M4), yan keski, zımpara, testere + gönye, "
         "çelik cetvel, multimetre, havya",
         "1) Basılı her parçanın fil ayağını ve delik kenarı çapağını kesici/zımparayla temizle (ray yüzeyine "
         "dokunma). 2) Kalibrasyon sayfasında kupon maddelerinin 'İŞLENDİ' ya da 'DEĞİŞİKLİK YOK' olduğunu "
         "kontrol et: olmadan parçaları basma/takma.", "Çapak yok, ray yüzeyi bozulmamış."),
    Adim("M02", "1 Taban", "MDF tabanı al / kestir (700 x 140 x 18)", (), "-", "-", f"{KUMPAS}, cetvel",
         "1) MDF'nin gerçek kalınlığını 3 yerde ölç, Kalibrasyon sayfasında TABAN_T kutusuna yaz. 2) Kenarlar "
         "dik ve düz mü bak; uzun kenar 700, kısa 140.", "Kalınlık ~18 mm (sapma varsa danışmana yaz)."),
    Adim("M03", "1 Taban", "Delik konumlarını işaretle", (), "MDF Taban sayfası", "-",
         "kalem veya çivi, cetvel, kumpas",
         "1) Tabanı üstten bak: uzun kenar yatay, ToF ucu (-x) SOL, servo/limit köprüsü (+x) SAĞ, ESP (+y) kenarı "
         "ÜST. 2) Konumlar MDF'nin sol-alt köşesinden ölçülür (MDF Taban sayfası). 3) Kule, limit ayağı gibi "
         "parçaları tahtaya koyup deliklerinden işaretlemek şablon yerine geçer; tablodaki sayıyla karşılaştır.",
         "İşaretler tablodaki sayıdan en çok 0,5 mm sapar."),
    Adim("M04", "1 Taban", "Pilot delikleri aç", (), "MDF taban", "-", "matkap, 2,5-3,0 mm uç, bant",
         f"1) {_PILOT}. 2) Matkabı dik tut, yavaş sür. 3) +y kenara yakın ESP köşe deliklerinde (kenara 4,5 mm) "
         "MDF yarılabilir: önce küçük uçla başla.", "Delik dik, kenar yarılmamış."),
    Adim("C01", "1 Taban", "Gromet deliklerini aç, kovanları tak (taban altı kablo yolu)",
         ("h_kablo_gromet",), "MDF taban (G1, G2a: Ø12; G2b, G3: Ø8)", "2 adet gromet kovanı (G1, G2a); G2b ve G3 kovansız",
         "matkap, 12 mm ve 8 mm uç (12 mm uç elde yoksa ölçülecek), zımpara",
         "1) MDF Taban sayfasındaki G1, G2A, G2B, G3 konumlarını işaretle. 2) Ø12'yi G1 ve G2A'ya, Ø8'i G2B ve G3'e "
         "tam delerek aç; delik çıkışında MDF'nin altına ahşap parçası koy (patlamasın). 3) Ø8 delik kenarlarını "
         "zımparala (tel yalıtımını keser). 4) Kovanı (flanş üstte, tüp 18 mm) Ø12 deliğe bastır.",
         "Kovan deliğe serbestçe girer (pay 0,4 mm), iç Ø9."),
    Adim("C02", "1 Taban", "Taban ayaklarını ve alt yol tutucularını MDF'nin ALT yüzüne vidala",
         ("h_taban_ayagi", "h_kablo_tutucu"), "MDF taban alt yüzü (taban 20 mm kalkar)",
         "4 ayak x 2 + 3 alt tutucu x 2 = 14 adet ahşap vidası 4x14 (alt yüzden, MDF'yi DELME)",
         "matkap (pilot), tornavida",
         "1) Tabanı ters çevir (temiz bir yüzeyde, üst yüzü koru). Konumlar MDF Taban sayfasında (AYAK*, ALT*; ters "
         "çevirince Y' = 140 - Y). 2) Alt vida - üst vida arası en az 15 mm olmalı (kontrol.py bunu kontrol eder). "
         "3) Alt tutucuların halkası yol doğrultusundadır ve aşağı bakar. 4) Pilot derinliği en çok 12 mm.",
         "Dört ayak aynı yükseklikte, taban masada sallanmıyor; tutucuların halkaları G1-G2a ve G3-G2b hattında."),
    Adim("M05", "2 Kuleler / menteşe", "Menteşe kulelerini tabana vidala", ("b_mentese_kule",),
         "MDF taban (x = 0, y = ±16..24 iç yüz 16)", "4 adet ahşap vidası 4x14 (kule başına 2)",
         f"tornavida, {KUMPAS}",
         "1) İki kule AYNI parçadır: -y tarafta kuleyi 180° çevirerek kullan. 2) Flanş kulenin İÇ tarafındadır "
         "(y = 6..16), duvar dışta (y = 16..24). 3) Vidaları pilot deliğe sür; baş flanşın üstüne oturur. "
         "Aşırı sıkıp MDF'yi ezme.",
         "İki kulenin iç yüzü arası 32,0 mm, paralel, dik. Mil deliklerine 3 mm'lik çubuk iki kuleden "
         "birlikte geçmeli (hizalama)."),
    Adim("M06", "3 Kiriş (tezgâhta)", "Çıtayı 500 mm'ye kes", (), "-", "çıta 8 x 21 mm (rendelenmez)",
         "testere + gönye, zımpara, " + KUMPAS,
         "1) 240 cm çıtadan 500 mm kes (4 kiriş çıkar). 2) Uçlar dik olsun. 3) Kirişi 8 mm kalınlık DÜŞEY, "
         "21 mm genişlik YATAY olacak şekilde kullan. 4) 3 yerde genişlik ve kalınlığı ölç; Kalibrasyon "
         "sayfasına (KIRIS_G, KIRIS_T) yaz.",
         "Uzunluk 500 mm; genişlik/kalınlık ölçüleri kutuya yazılmış."),
    Adim("M07", "3 Kiriş (tezgâhta)", "İki ray taşıyıcıyı birleştir ve kirişe tak", ("e_ray_tasiyici",),
         "birbirine (x = 0) ve kirişe (etekler kirişi sarar)",
         "2 geçme pimi 3x16 (birleşim, |y| = 7,6) + 8 adet M3x12 (etek, kiriş yanına yatay)",
         f"{IMBUS}, matkap, {KUMPAS}",
         "1) İki taşıyıcıyı uçlarındaki pim deliklerinden pimlerle birleştir (her pim 8 + 8 mm girer). "
         "2) Çıtayı eteklerin arasına kaydır (iç genişlik KIRIS_G + 2 x 0,2). 3) Etek deliklerini (u = 70 ve 180, "
         "her iki yan) kirişe yatay vidala. Ahşap pilot çapı kaynakta yok: artık çıtada M3 deneyerek seç, "
         "kirişin kendisinde deneme yapma. 4) Birleşimde basamak olmamalı.",
         "Taşıyıcı kirişte sallanmaz; birleşimde basamak yok.", "T2"),
    Adim("M08", "3 Kiriş (tezgâhta)", "3 mm çubuğu (+y ray) yerleştir", ("e_ray_tasiyici",),
         "taşıyıcı çubuk yuvası (+y)", "pirinç çubuk Ø3 x 500 (çıplak)", "çelik cetvel",
         "1) Çubuğu düz yüzeyde yuvarla: eğri ya da takılıyorsa kullanma. 2) Çubuğu boydan boya oluğa yatır: "
         "uçtan uca düz. 3) Üst yüzü ray düzlemini oluşturur.",
         "Çubuk oluğa tam yatıyor, uçtan uca düz."),
    Adim("M09", "3 Kiriş (tezgâhta)", "Uç bloklarını kirişe tak (tampon +x, ToF -x)",
         ("g_uc_blok_tampon", "g_uc_blok_tof"), "kirişin iki ucu (alttan, alt kollar)",
         "8 adet M3x8 (blok başına 4), alttan; baş cebi var", IMBUS,
         "1) Tampon bloğu +x, ToF bloğu -x uca. 2) Alt kollar kirişin ALTINA girer; vidalar alttan kirişe "
         "dalar. 3) Tampon bloğunda ayar kolu şeridi için orta yuva kalır, kapatma. 4) Aşırı sıkma (ahşap).",
         "Blok kirişe tam oturur, plaka yüzü kiriş eksenine dik."),
    Adim("M10", "3 Kiriş (tezgâhta)", "Tampon pedi ve ToF halkasını yerleştir", ("g_tampon_pedi", "g_tof_halka"),
         "uç bloğu ped cebi (tampon ucu), pencere bossu (ToF ucu)", "5 x 3 mm PLA ped, 13/16 x 1 mm PLA halka", "-",
         "1) Pedi tampon bloğunun cebine bastır (cep Ø5,2, ped Ø5; 2 mm girer, 1 mm çıkar). 2) ToF halkasını "
         "pencere bossuna otur. 3) Ped gevşekse danışmana yaz.", "Ped cebinde oynamaz; ped yüzü plakadan 1 mm çıkar."),
    Adim("M11", "3 Kiriş (tezgâhta)", "Teli döşe, tel kelepçelerini tak",
         ("e_tel_kelepce",), "uç bloklarının dış yüzü", "4 adet M3x16 (kelepçe başına 2); 5,08 mm 2'li klemens x2",
         f"{IMBUS}, havya, yan keski",
         "1) Ni80 28 GA teli (0,32 mm) uç bloğundaki Ø1 delikten tek hamlede geçir, -y rayın tel yatağına üstten yatır; "
         "iki uçtan gerilince dış duvar köşesine kendiliğinden oturur (parmakla kontrol: tabanda, iç pahın üstünde değil); "
         "ray ucundan sonra tel -y tarafa kırılıp dışarı çıkar. 2) Kelepçeyi plakanın dış yüzüne M3x16 ile vidala. Klemens "
         "cebine 2'li klemens oturur: tel vida altına katlanarak sıkışır (kopmasın diye ucu çift kat). "
         "3) Teli iki uçtan gerdir (tutuş uçlardan gerilmeye dayanır). 4) 22 Ω ve 100 kΩ lehimleri için "
         "docs/mekanik/kablolama.md.",
         "Tel gergin, yatak tabanında ve dış duvara yaslı; tel üstü duvar üstünden ≈ 0,16 mm yüksek.", "T3"),
    Adim("M12", "3 Kiriş (tezgâhta)", "Ray ölçümleri: ray aralığı, düzlük, oluk", (), "-", "-",
         f"{KUMPAS} (derinlik çubuğu), çelik cetvel, ışık, bilye, 2-3 mm şim",
         "1) T2: 11 istasyonda (50 mm adım) iki ray merkez aralığı = iç boşluk + (Ø çubuk + Ø tel) / 2. "
         "2) T3: çubuk ve tel üstü yüksekliği, Δ = tel üstü - çubuk üstü. 3) T4: tünel TAKILI DEĞİLKEN "
         "bilyeyi rayda yuvarla, oluk derinliği ölç. Ayrıntı: docs/mekanik/mekanik-testler.md.",
         "Merkez aralığı 8,0 ± 0,2 mm; |Δ| <= 0,3 mm, tel yatak duvarı üstünden ≈ 0,16 mm yüksek; ray düzlük <= 0,3 mm; "
         "oluk derinliği >= 3 mm, sürtme yok.", "T2, T3, T4"),
    Adim("M13", "3 Kiriş (tezgâhta)", "Tavan tünellerini tak", ("f_tavan_tuneli",),
         "ray taşıyıcının omuzu (üstten)", "12 adet M3x25 (tünel başına 6: u = 25, 125, 225, iki yan)",
         f"{IMBUS}, {KUMPAS}",
         "1) Tünel duvarları omuza oturur. 2) Vidalar plastiğe girer (kılavuz Ø2,6): yavaş, dik sür. "
         "3) Tünel çıkarılabilir: kalibrasyonda kafesle değişir. 4) Kodda M3x30 yazıyor, doğrusu M3x25 "
         "(danışmana bildirildi).", "Tavan boşluğu 2,4-2,9 mm, iç genişlik 16,2 mm, bilye sürtmeden geçer.", "T5"),
    Adim("M14", "3 Kiriş (tezgâhta)", "Yatak bloklarını ve 623ZZ rulmanları tak",
         ("b_yatak_blogu_arti", "b_yatak_blogu_eksi"), "kirişin altı (u = 0, simetrik)",
         "2 adet 623ZZ rulman; 4 adet M3x20 (blok başına 2, alttan)", f"{IMBUS}, tahta kalas",
         "1) Rulmanı bloğun yuvasına DIŞ yüzden elle bastır (gerekirse kalasla hafifçe): +y blok (arti) +y tarafa, "
         "-y blok (eksi) -y tarafa; iki blok birbirinin aynasıdır, çevirme. 2) Blokları kirişe alttan vidala. "
         "3) Rulmanı parmakla çevir: pürüzsüz dönmeli.", "Rulman sıkı oturur, pürüzsüz döner, çatlak yok."),
    Adim("M15", "3 Kiriş (tezgâhta)", "Ayar kolunu kirişin altına tak", ("d_ayar_kolu",),
         "kirişin altı (flanş u = 76..205)", "8 adet M3x8 (alttan, baş cepli)", IMBUS,
         "1) Flanşı kirişe düz otur, şerit AŞAĞI doğru (delikler r_b = 86 / 100 / 120 / 150 / 200 / 250; referans 200, 250 KULLANILMAZ: rotil ±30°de limit ayağına 2 mm). "
         "2) Vidalar alttan kirişe. 3) Şerit dik olmalı.", "Şerit kiriş eksenine dik, flanş tam oturuyor."),
    Adim("M16", "4 Menteşe", "Kirişi kulelere tak, mili geçir", ("b_ara_bilezik",),
         "kule - ara bilezik - 623ZZ - (kiriş) - 623ZZ - ara bilezik - kule",
         "1 adet M3x55 imbus cıvata + 2 somun + 2 pul; 2 ara bilezik (PLA, iç Ø3,2 / dış Ø5,0 x 6,2)",
         f"{IMBUS}, anahtar, destek blokları",
         "1) Kirişi iki kule arasına, menteşe yüksekliğine (z = 120) destek bloklarıyla askıya al. 2) Cıvatayı "
         "pul ile +y kulenin dışından geçir: kule, bilezik, rulman, kiriş boşluğu, rulman, bilezik, -y kule. "
         "3) -y dış yüzde pul + somun + kontra somun. 4) Somunu kademeli sık (rulman iç halkası bilezik ve "
         "kuleler arasında sıkışır, dış halka dönmeye devam eder). 5) Ara bilezik dış Ø rulman iç halkasına "
         "uymuyorsa DUR, Kalibrasyon sayfasına yaz.",
         "Kiriş serbestçe ±10° döner, eksenel ve yanal oyun yok.", "T8"),
    Adim("M17", "4 Menteşe", "Menteşe ölçümleri", (), "-", "-", f"{KUMPAS}, 1-2 g tartı/para, bant",
         "T8 (servo kolu ve biyel TAKILI DEĞİL): dönüş pürüzsüz mü; kiriş serbest bırakılınca yatıyor mu; "
         "+3° ve -3°'den bırakınca durduğu uç yükseklikleri (h_a, h_b); yanal ve eksenel oyun.",
         "|h_a - h_b| <= 1 mm, yanal oyun <= 0,5 mm; yatış varsa yön ve açıyı yaz.", "T8"),
    Adim("M18", "5 Servo ve biyel", "Servoyu servo yatağına tak", ("c_servo_yatagi",),
         "yatağın dik plakası (servo penceresi)", "4 adet M4x12 + 4 somun + 4 pul (kulak başına 2)",
         f"{IMBUS}, tornavida",
         "1) MG996R'yi pencereye yerleştir; mil +y yönüne (menteşe eksenine paralel) bakar, gövde -y tarafta. "
         "2) Cıvata+pul servo kulağının üstünden girer, plakanın -y yüzündeki altıgen cebe somun oturur. "
         "3) Kulak deliklerini sınama, zorlama (ABS çatlar).", "Servo pencerede sıkı, sallanmıyor.", "T12"),
    Adim("M19", "5 Servo ve biyel", "Servo yatağını tabana vidala (r_b ayarı)", ("c_servo_yatagi",),
         "MDF taban (x = 174, y = -32 ve -44)", "2 adet ahşap vidası 4x14 + 2 M4 pul",
         f"tornavida, {KUMPAS}",
         "1) Başlangıç r_b = 200 mm (montaj.py varsayılanı, referans poz). 2) Yatak vida yuvasında kayar: servo mili ile "
         "menteşe ekseni arası yatay mesafe x_mil = r_b - 30 mm olacak şekilde kaydır (r_b = 200 -> 170 mm). "
         "3) Pul yuvanın üstünü örter; vidaları sık. 4) Yatak ayağı kule flanşına çarpmamalı.",
         "x_mil = r_b - 30 mm (kumpasla).", "T12"),
    Adim("M20", "5 Servo ve biyel", "Kol adaptörünü servoya tak (güç testinden SONRA)", ("c_servo_kolu_adaptoru",),
         "servo boynuzu (stok)", "boynuz vidaları (servo kutusundan, 4 adet) + merkez vida", "küçük tornavida",
         "1) İlk güç testinde servo 0° iken (kablolama.md §9 adım 12) kolu +x yönüne YATAY tak. 2) Boynuzu "
         "mile geçir, merkez vidayı sık, adaptörü boynuza 4 vida ile sabitle. 3) Vida yuvası ark şeklindedir "
         "(daire çapı 18-22 mm tolere eder).", "Kol yatay, +x yönünde; vidalar sıkı.", "T12"),
    Adim("M21", "5 Servo ve biyel", "Biyeli hazırla ve bağla", (),
         "kol adaptörü ucu (a = 30 mm) ile ayar kolu deliği (r_b)",
         "M3 DIN 975 tam dişli çubuk (boy L = 70 - 2a + 2e) + 2 rotil + 2 kontra somun; rotil mafsal "
         "vidası 2 adet M3x16 + 2 somun + 2 pul", f"{IMBUS}, kesici (testere/disk), tornavida, {KUMPAS}",
         "1) a = rotil mafsal deliği merkezinden gövde ağzına mesafe (Kalibrasyon: ROTIL_A). a ölçülmeden "
         "çubuğu KESME. 2) L = 70 - 2a + 2e (e >= 6,0). Çubuğu kes, uçlarını temizle. 3) Rotilleri vidala, "
         "kontra somunları sık. 4) Rotil topu kol adaptörünün ve ayar kolunun Ø3,2 deliğine M3x16 + pul + "
         "somunla bağla. 5) İnce ayar: servo 0° iken kiriş yatay olacak şekilde rotili çevirip kontra somunu "
         "sık.", "Kiriş yatay (|θ| <= 0,2°), biyelde oyun < 1 mm.", "T9, T12"),
    Adim("M22", "6 Limit ayakları", "+x ucu +y limit ayağını tak", ("g_limit_ayagi",),
         "MDF taban (x = 224,5 ve 247,5, y = 6,0)", "2 adet ahşap vidası 4x14; ped 1 adet (g_tampon_pedi)",
         "tornavida", "1) Sütun ped cebi yukarı bakar; pedi cebe bastır. 2) Sütun kirişin +y alt kolunun "
         "altında kalır.", "Sütun dik; ped kiriş limit açısında kolun altına değer.", "T11"),
    Adim("M23", "6 Limit ayakları", "+x ucu -y limit köprüsünü tak", ("g_limit_kopru", "g_tampon_pedi"),
         "MDF taban (x = 277 ve 286, y = -6)", "2 adet ahşap vidası 4x14; ped 1 adet", "tornavida",
         "1) Sütun servo gövdesinin dışında (x >= 260,5) durur, kol servo ve kolun üstünden kirişin alt kolunun "
         "altına uzanır. 2) Pedi cebe bastır.", "Köprü servo kulağına ve kola değmez.", "T11"),
    Adim("M24", "6 Limit ayakları", "-x ucu çift limit ayağını tak", ("g_limit_cifti", "g_tampon_pedi"),
         "MDF taban (x = -224,5 ve -247,5, y = ±6)", "4 adet ahşap vidası 4x14; ped 2 adet", "tornavida",
         "1) İki sütun tek parçadır, ped cepleri yukarı. 2) Pedleri bastır.",
         "Kiriş limit açısında iki pede birden değer.", "T11"),
    Adim("M25", "7 Elektronik plakalar", "ESP32 plakasını tak", ("h_esp32_plaka",),
         f"MDF taban (köşe delikleri, plaka x = {P.ESP_X0:g}..{P.ESP_X0 + P.ESP_PLAKA[0]:g})",
         "4 adet ahşap vidası 4x14", "tornavida",
         "1) Plakayı tabana vidala (MDF Taban sayfasındaki 4 köşe deliği). 2) Breadboard'u plakadaki 6 dolu "
         "ayağa yapıştır (arka yapışkan/bant, vidasız). 3) ESP32 breadboard'a takılı kalır.",
         "Plaka düz; breadboard oturuyor."),
    Adim("M26", "7 Elektronik plakalar", "XH-M401 plakasını tak", ("h_xh_plaka",), "MDF taban (uç delikleri)",
         "2 adet ahşap vidası 4x14; 2,5 x 100 mm kablo bağı (2 adet çapraz)", "tornavida",
         "1) Plakayı tabana vidala. 2) XH-M401'i dört köşe dayanağın arasına otur (cep boyu XH_L x XH_G + 0,2 pay); "
         "klemensler taşmamalı. 3) Modül vidasızdır: kablo bağını modülün üstünden yan yuvalara geçir.",
         "Modül cepte oynamıyor, klemensler serbest."),
    Adim("C03", "8 Kablo yolları / kanalları", "Kablo dikmesini tak", ("h_kablo_dikme",),
         "MDF taban (x -35..0, y -45..-27), kule dış yüzünden 3 mm uzakta", "2 adet ahşap vidası 4x14", "tornavida",
         "1) Dikmenin açık yüzü +y'ye, alt penceresi -x'e (G1 tarafı) bakar. 2) Servo yatağının kayan ayak izine "
         "(x >= 2,8) girmez: plaka x <= 0. 3) Düşey kanal Ø9,4 üstten huniyle açılır.",
         "Dikme dik, kuleye/yatağa değmiyor; kablo kanala itilerek girer."),
    Adim("C04", "8 Kablo yolları / kanalları", "Ön oluğu (a kapaklı, b açık) ve kapağı tak",
         ("h_kablo_kanali_a", "h_kablo_kanali_b", "h_kablo_kanali_kapak"),
         "MDF taban (y -67,5..-52,7; a: x -64..56, b: x 67..158,6)", "4 adet ahşap vidası 4x14 (oluk başına 2 kulak)",
         "tornavida",
         "1) Oluk a (kapaklı) XH tarafında, oluk b servo yatağının önünde. 2) Kapağı oluk a'nın yan duvarlarındaki "
         "kanala sürerek tak. 3) Oluk b'nin tabanındaki Ø8 delik G3'ün üstüne gelir. 4) Servo yatağına en az "
         "1,5 mm boşluk kalmalı (r_b 86..250 için kayarken).",
         "Kapak sürtmeden kayar; oluk servo yatağına ve XH plakasına değmez."),
    Adim("C05", "8 Kablo yolları / kanalları", "USB halkasını tak", ("h_kablo_tutucu",),
         "MDF taban (10,5; 56)", "2 adet ahşap vidası 4x14", "tornavida",
         "ESP USB kablosunun PC'ye giden halkası; halka ekseni y yönündedir.", "Kablo halkadan serbest geçer."),
    Adim("C06", "8 Kablo yolları / kanalları", "Kiriş yan klipslerini tak",
         ("h_kiris_kablo_klipsi_a", "h_kiris_kablo_klipsi_b"), "kirişin -y yan yüzü (kirişle birlikte döner)",
         "klips a x4: etek vidası (u = ±70, ±180; boy +3 mm, ölçülecek: 12+2,4 -> M3x16); klips b x2: M3x8 "
         "kendinden kılavuzlu (uç bloğu yan yüzü, u = ±260)", f"{IMBUS}, " + KUMPAS,
         "1) Klips a: ilgili etek vidasını çıkarıp klips plakasıyla birlikte daha uzun vidayla sık. 2) Klips b: "
         "uç bloğunun yan yüzündeki Ø2,6 kılavuza vidala. 3) Halkaların açık yüzü yukarı bakar. 4) Dönme testi: "
         "0,5 N yanal yükte klips dönmemeli; dönerse 12 x 20 mm çift taraflı bant ekle (kaynak önerisi).",
         "Klipsler yerinde döndürülemiyor, kiriş ±11,5° dönerken kuleye/limite değmiyor."),
    Adim("C07", "8 Kablo yolları / kanalları", "Kabloları döşe (demet düzeni)", (),
         "klipsler, dikme kanalı, G1/G2a/G2b/G3 grometleri, alt yol", "kablo bağı, kablolar (ince gri 0,22 mm²)",
         "yan keski, kablo bağı", "Kablo hangi klips/kanaldan geçer ve 3x3 slot düzeni: docs/mekanik/kablolama.md "
         "§2.4 ve §8 (kablo-kanal eşlemesi). SolidWorks adımı S2'yi bitirince kesinleşir; o zamana dek yalnız "
         "kanalları tak, kablo çekme.", "Beklemede (SPEC S2)."),
    Adim("M28", "9 İlk güç", "Güç öncesi kontrol ve ilk açılış (kablolama.md §9)", (), "-", "-",
         "multimetre, gözlük", "SERVO TAKILI DEĞİLKEN: 1) Görsel kontrol (kutup, lehim köprüsü, çubuk-tel "
         "teması). 2) Süreklilik: 5 V-GND ve 3V3-GND kısa devre yok. 3) Algılama zinciri direnci ≈ 50,7 Ω "
         "(kabul 47-55 Ω). 4) 12 V adaptör ve XH-M401 çıkışı: 12 V ve 5 V; 5 V değilse SERVOYU BAĞLAMA. "
         "5) ESP32 USB, ortak toprak, I2C tarama (0x48, 0x29). 6) Servoyu bağla (kol takılı değil), ±10° "
         "oynat; ESP32 resetlenmemeli. 7) Kolu yatay tak (M20), biyeli bağla (M21).",
         "Adım adım kabul değerleri kablolama.md §9'da.", "T6, T15"),
    Adim("M29", "9 İlk güç", "Montaj sonrası mekanik doğrulama", (), "-", "-", f"{KUMPAS}, eğim ölçer",
         "T9: servo 0° iken kiriş yatay mı (|θ| <= 0,2°; uç farkı <= 1,75 mm). T11 Bölüm A: bilye tampona "
         "dayanınca merkezi 247,5 mm. T12: biyel/dişli oyunu. Sonra firmware ile T10 (işaret zinciri).",
         "T9: |θ| <= 0,2°; T11: 247,5 ± 1 mm; T12: oyun < 1 mm.", "T9, T10, T11, T12"),
    Adim("K01", "Kalibrasyon aracı", "Test kuponu (basıp ölç)", ("a_test_kuponu",), "-", "-", f"{KUMPAS}",
         "Montaj parçası değil. İlk basılan parça: Kalibrasyon sayfasındaki dört kupon maddesine bak.",
         "Kupon sonuçları Kalibrasyon sayfasında.", "T1"),
    Adim("K02", "Kalibrasyon aracı", "Bilye kafesi (sensör kalibrasyonu)", ("j_bilye_kafesi",),
         "ray taşıyıcı omuzundaki indeks delikleri (tünelin yerine)", "-", f"{KUMPAS}",
         "Montaj parçası değil: tünel çıkarılıp yerine kafes konur, pimler indeks deliklerine (Ø3,2, 10 mm adım) "
         "girer; kalibrasyon T17/T18'de kullanılır. 2 adet (1 + yedek): dik pim kırılgan.",
         "İç boy 14,3 (bilye girer/çıkar); pim Ø2,8 deliğe elle girer.", "T17, T18"),
)

# ------------------------------------------------------------------------------ PARÇA KATALOĞU
PARCA_NE_ISE = {
    "a_test_kuponu": "Delik payı kuponu: 3 mm çubuk, 623ZZ, M3, M4 deliklerinin gerçek ölçüsünü bulmak için.",
    "b_mentese_kule": "Menteşenin iki ayağı: mili tutar, tabana ahşap vidasıyla bağlanır.",
    "b_ara_bilezik": "Kule ile rulman arası PLA distans (mil üstünde).",
    "b_yatak_blogu_arti": "Kirişin altında 623ZZ rulmanı tutan blok (+y taraf).",
    "b_yatak_blogu_eksi": "Aynı blok, -y taraf (aynası, çevirme).",
    "c_servo_yatagi": "MG996R servoyu tutan, tabana yuvadan kayarak bağlanan ABS yatak (r_b ayarı).",
    "c_servo_kolu_adaptoru": "Servo boynuzuna vidalanan a = 30 mm kol; biyelin servo ucu.",
    "d_ayar_kolu": "Kirişin altına inen, r_b delik sırasını taşıyan ABS şerit (biyelin kiriş ucu).",
    "e_ray_tasiyici": "250 mm yalıtkan ray taşıyıcı: çubuk yuvası, tel yatağı, oluk, indeks delikleri.",
    "e_tel_kelepce": "Tel ucu kelepçesi ve klemens/22 Ω cebi (uç bloklarının dışına).",
    "f_tavan_tuneli": "250 mm çıkarılabilir tavan: bilyenin raydan çıkmasını önler.",
    "g_uc_blok_tampon": "+x ucu bilye durdurma plakası (ped cepli).",
    "g_uc_blok_tof": "-x ucu bilye durdurma plakası + VL53L0X (ToF) braketi.",
    "g_limit_ayagi": "+x ucu +y kiriş limit ayağı (tek sütun).",
    "g_limit_kopru": "+x ucu -y kiriş limit köprüsü (servo üstünden geçer).",
    "g_limit_cifti": "-x ucu çift (+y ve -y) limit ayağı, tek parça.",
    "g_tampon_pedi": "5 x 3 mm PLA tampon pedi (limit ve uç tamponu).",
    "g_tof_halka": "ToF penceresi çevresi 13/16 x 1 mm halka (bilyeyi pencereye sokmaz).",
    "j_bilye_kafesi": "Sensör kalibrasyon aparatı: bilyeyi bilinen konumda tutar.",
    "h_esp32_plaka": "Breadboard + ESP32 tepsisi (182 x 62,7 x 3), tabana 4 vida.",
    "h_xh_plaka": "XH-M401 modül cep plakası (vidasız, kablo bağı).",
    "h_kablo_tutucu": "C halka kablo klipsi Ø9 (USB halkası + taban altı yol; 2 x ahşap vidası 4x14).",
    "h_kiris_kablo_klipsi_a": "Kirişin -y yan yüzüne etek vidasıyla bağlanan, kirişle dönen kablo halkası.",
    "h_kiris_kablo_klipsi_b": "Aynı halka, uç bloğu yan yüzüne (u = ±260) M3x8 ile.",
    "h_kablo_dikme": "Kablonun kirişten tabana indiği 64 mm dikme (düşey kanal Ø9,4).",
    "h_kablo_kanali_a": "Ön kablo oluğu (XH tarafı, kayar kapaklı).",
    "h_kablo_kanali_b": "Ön kablo oluğu (servo yatağı önü, üstü açık, G3 deliği tabanda).",
    "h_kablo_kanali_kapak": "Oluk a'nın kayar kapağı.",
    "h_kablo_gromet": "MDF'den geçen kablo deliği kovanı (Ø12 delik).",
    "h_taban_ayagi": "Tabanı 20 mm kaldıran fincan ayak (altından kablo geçer).",
}

# Bastiktan sonra ne kontrol edilir (parca basina): baski-plani.md bolum 4, tedarik 2.9, parca kodlari
PARCA_KONTROL = {
    "a_test_kuponu": "Kalibrasyon sayfasının dört kupon maddesini ölç.",
    "b_mentese_kule": "Mil deliği 3,2 (M3x55 geçer), flanş delikleri, duvar düz.",
    "b_ara_bilezik": "İç Ø3,2 mili geçirir, boy 6,2, dış Ø5,0.",
    "b_yatak_blogu_arti": "Rulman sıkı oturur, pürüzsüz döner, çatlak yok.",
    "b_yatak_blogu_eksi": "Rulman sıkı oturur, pürüzsüz döner, çatlak yok.",
    "c_servo_yatagi": "Servo pencereye girer, kulak delikleri/somun cepleri açık, burulma yok.",
    "c_servo_kolu_adaptoru": "Boynuza oturur, 4 ark yuvası vidaları alır, rotil deliği Ø3,2.",
    "d_ayar_kolu": "Şerit dik, M3 delikleri (r_b sırası) açık, flanş düz.",
    "e_ray_tasiyici": f"İç genişlik {P.KIRIS_G + 2 * P.TASIYICI_PAY:g} mm (çıta kayarak oturur); çubuk oluğu "
                      "boydan boya; indeks aralığı 10 mm; yüzey pürüzsüz (kritik).",
    "e_tel_kelepce": "Klemens cebi 2'li klemensi alır, M3 delikleri açık.",
    "f_tavan_tuneli": "Tavan alt yüzü düz, 3+3 vida deliği açık, yarık temiz.",
    "g_uc_blok_tampon": "Alt kollar kirişe oturur, ped cebi Ø5,2'ye ped girer, tel deliği açık.",
    "g_uc_blok_tof": f"13 mm pencere temiz, kart cebi {P.TOF_KART_Y:g} x {P.TOF_KART_W:g} (+0,2 pay), köprü sarkmamış.",
    "g_limit_ayagi": "Sütun dik, ped cebi yukarı bakar.",
    "g_limit_kopru": "Kol servo üstünden geçecek biçimde düz, ped cebi yukarı.",
    "g_limit_cifti": "İki sütun dik, ped cepleri yukarı.",
    "g_tampon_pedi": "5 x 3 mm; ped cebine girer.",
    "g_tof_halka": "Ø13 iç / Ø16 dış x 1; boss'a oturur.",
    "j_bilye_kafesi": "İç boy 14,3 (bilye girer/çıkar), pimler Ø2,8, indeks deliğine elle girer.",
    "h_esp32_plaka": "Breadboard oturur (182 x 62,7), düz (eğilme yok).",
    "h_xh_plaka": "XH-M401 cebine oturur, klemensler taşmaz.",
    "h_kablo_tutucu": f"Halka iç Ø{P.KABLO_ICI_D:g}, kablo itilerek girer; plaka 2 x Ø4,4 vida deliği.",
    "h_kiris_kablo_klipsi_a": f"Halka iç Ø{P.KABLO_KLIPS_IC_D:g}, üst açıklık {P.KABLO_KLIPS_ACIKLIK:g} mm, vida deliği açık.",
    "h_kiris_kablo_klipsi_b": f"Halka iç Ø{P.KABLO_KLIPS_IC_D:g}; vida deliği Ø3,4 temiz; plaka düz.",
    "h_kablo_dikme": f"Düşey kanal iç Ø{P.DIKME_KANAL_D:g} pürüzsüz, açıklık +y yüzünde, 2 vida deliği Ø4,4.",
    "h_kablo_kanali_a": "Kapak yan duvarlardaki kanalda sürtmeden kayar, iki uç kulakta Ø4,4 delik.",
    "h_kablo_kanali_b": f"Tabandaki Ø{P.GROMET_KUCUK_D:g} delik açık, iki uç kulakta Ø4,4 delik.",
    "h_kablo_kanali_kapak": "Oluk a kanalında sürtmeden kayar.",
    "h_kablo_gromet": f"Tüp Ø{P.GROMET_TUP_D:g} Ø{P.GROMET_D:g} deliğe girer (pay 0,4), iç Ø{P.KABLO_ICI_D:g}.",
    "h_taban_ayagi": "Üst plaka düz, 2 vida deliği Ø4,4; 4 ayak aynı yükseklikte.",
}

# ------------------------------------------------------------------------------ ALINACAKLAR
@dataclass(frozen=True)
class Kalem:
    ad: str
    spec: str
    nerede: str
    docs_adet: str        # docs/satin-alma/mekanik-kalemler.md toplam (metin)
    kod_adet: str         # rehberin koddan hesapladigi kullanim (yedek haric); "" = hesap yok
    grup: str             # "Sipariş" | "Bağlantı elemanı" | "Basılır" | "Elde" | "Elektronik"
    kaynak: str
    not_: str = ""


_N_AHSAP = vida_4x14_adedi()
ALINACAKLAR = (
    Kalem("Ni80 direnç teli", "Wire Optim Nichrome 80, 28 GA (0,32 mm), 25 FT", "algılama teli", "1 makara", "",
          "Sipariş", "esigaracam.com", "29 GA değil."),
    Kalem("Çelik bilye Ø15", "15 mm tane misket bilya (TM 15 MM)", "bilye", "5", "1 kullanım",
          "Sipariş", "rulmanal.com.tr", "Gelince çapı ölç (BILYE_D), en yuvarlak 3'ü seç."),
    Kalem("Pirinç çubuk Ø3", "3 mm yuvarlak, çıplak, 1 m (ikiye kesilir)", "+y ray çubuğu", "1 m", "500 mm",
          "Sipariş", "sanayideposu.com", "Fiyatın uzunluğa göre teyidi sepette."),
    Kalem("M3 rotil", "Robiz metal M3 bağlantı parçası (19,5 mm)", "biyel", "3", "2",
          "Sipariş", "robiz.net", "a ölçüsü gelince biyel boyu hesaplanır."),
    Kalem("Biyel çubuğu", "M3 DIN 975 tam dişli çubuk, 1 m, kesilir", "biyel gövdesi", "1 m", "1 parça",
          "Sipariş", "hırdavatçı / Çağlar Civata", "Kesim boyu ROTIL_A'ya bağlı."),
    Kalem("623ZZ rulman", "3 x 10 x 4 mm", "menteşe", "3", "2", "Sipariş", "robolinkmarket.com"),
    Kalem("Geçme pimi", "3 mm ahşap dübel, 16 mm'ye kesilir", "ray taşıyıcı birleşimi", "4", "2",
          "Sipariş", "hırdavatçı"),
    Kalem("Kiriş çıtası", "Neuhofer 8 x 21 mm, 240 cm, rendelenmez", "kiriş", "1", "500 mm", "Sipariş",
          "Bauhaus (şube)", "Şube stoğu doğrulanmadı."),
    Kalem("Taban MDF", "18 mm ham MDF, 700 x 140", "taban", "1", "1", "Sipariş", "MDF Marketi / Bauhaus",
          "Parça fiyatı sorulur."),
    Kalem("M3 x 8 imbus", "DIN 912; klips b için kendinden kılavuzlu", "ayar kolu (8) + uç blokları (8) + klips b (2)",
          "20", "18", "Bağlantı elemanı", "robolinkmarket setleri / hırdavatçı"),
    Kalem("M3 x 12 imbus", "DIN 912", "ray taşıyıcı eteği -> kiriş yanı (+y yan 4; -y yan 4'ü klips a ile M3x16)",
          "10", "4 (+4 klips a ile M3x16)", "Bağlantı elemanı", "hırdavatçı",
          "Spec: klips altındaki 4 etek vidası +3 mm uzun; boy ölçülecek (12 + 2,4 -> M3x16 hesabı)."),
    Kalem("M3 x 16 imbus", "DIN 912", "tel kelepçesi (4) + rotil mafsalı (2) + klips a etek vidası (4)", "8", "10",
          "Bağlantı elemanı", "hırdavatçı", "Klips a vida boyu spec'te '+3 mm', kesin boy ölçülecek."),
    Kalem("M3 x 20 imbus", "DIN 912", "yatak bloğu -> kiriş", "6", "4", "Bağlantı elemanı", "Robolink M3x20 seti"),
    Kalem("M3 x 25 imbus", "DIN 912", "tünel -> ray taşıyıcı", "15", "12", "Bağlantı elemanı",
          "Robolink M3x25 seti x2", "Kodda M3x30 yazıyor, doğrusu M3x25."),
    Kalem("M3 x 55 imbus", "DIN 912", "menteşe mili", "2", "1", "Bağlantı elemanı", "yerel hırdavatçı"),
    Kalem("M3 somun / pul", "ISO 4032 / ISO 7089", "mil 2 + rotil 2 + biyel kontra 2 (somun); mil 2 + rotil 2 (pul)",
          "10 somun / 8 pul", "6 somun / 4 pul", "Bağlantı elemanı", "setlerle gelir"),
    Kalem("M4 x 12 imbus + somun + pul", "DIN 912", "servo kulakları -> yatak", "6 / 6 / 8 (pul)", "4", "Bağlantı elemanı",
          "hırdavatçı"),
    Kalem("Ahşap vidası Ø4 x 14", "baş Ø <= 8", "kule 4, servo yuvası 2, ESP 4, XH 2, limit 8; kablo: dikme 2, oluk 4, "
          "USB 2, alt tutucu 6, ayak 8", "18 (14 + 4 yedek)", f"{_N_AHSAP}", "Bağlantı elemanı", "hırdavatçı",
          "ÇELİŞKİ: docs 14 sayıyor; güncel parça listesi + kablo yolları 42 gerektiriyor (yedek ayrı)."),
    Kalem("Ahşap vidası Ø3 x 10", "MDF'ye", "kablo tutucu klipsi (eski plan)", "8", "0", "Bağlantı elemanı",
          "hırdavatçı", "ÇELİŞKİ: tutucu artık 4x14 ahşap vidası kullanıyor (plaka Ø4,4); 3x10 gerekmiyor."),
    Kalem("Gromet için matkap ucu", "12 mm ve 8 mm", "G1, G2a (Ø12); G2b, G3 (Ø8)", "-", "2 delik Ø12 + 2 delik Ø8",
          "Bağlantı elemanı", "yerel", "Elde var mı, ölçülecek (kaynakta yok)."),
    Kalem("Ayak altı keçe / lastik", "yapışkanlı", "h_taban_ayagi (4)", "-", "4", "Bağlantı elemanı", "yerel",
          "Spec: ölçülecek; tür kaynakta yok."),
    Kalem("Kablo bağı 2,5 x 100 mm", "plastik", "XH modülü ve kablo demetleri", "10", "", "Bağlantı elemanı",
          "hırdavatçı"),
    Kalem("Ara bilezik, tampon pedi, ToF halkası", "PLA basılır", "05 ve 04 plakaları", "0 satın alma", "",
          "Basılır", "-", "Alınmaz."),
    Kalem("Servo MG996R, ADS1115, VL53L0X, 1000 µF, direnç/kondansatör, klemens, ince kablo", "elektronik",
          "algılama/güç", "-", "", "Elektronik", "docs/satin-alma/rapor.md", "Güncel liste için rapor.md."),
    Kalem("XH-M401, 12 V adaptör, ESP32, breadboard, USB (Micro) kablo, servo kalın kablosu", "elde", "elektronik",
          "-", "", "Elde", "satın alma envanteri"),
    Kalem("Dijital kumpas, multimetre, havya, lehim, yan keski, kablo soyucu", "alet", "tüm montaj", "-", "",
          "Elde", "satın alma envanteri"),
    Kalem("ABS makarası", "filament", "02 projesi", "-", "", "Elde", "kullanıcı teyidi 2026-11-23"),
)
