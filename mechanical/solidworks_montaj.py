"""SolidWorks'te hareketli (mate'li, kapali dongulu) montaj kurar: COM/API (pywin32, yalniz Windows).

Kullanim (SolidWorks acik olmali; --surucu-acik: aci (phi) mate'i bastirilmadan kalir;
--gorunum-yok: doku adimini atla; --sadece-gorunum: acik montaja yalniz doku uygula;
--teshis-doku: yedek parcalarda render malzemesi sayaclari (salt okunur); --kablo: kablolari ekle;
--onizleme: 4 aci PNG + piksel analizi; --malzeme-dizini=<yol>: p2m kutuphanesi):
    ./.venv/Scripts/python.exe gorsel_montaj.py            # once STEP'leri uret (r_b = 200)
    ./.venv/Scripts/python.exe solidworks_montaj.py        # STEP -> .sldprt, montaj, mate, dogrulama
    ./.venv/Scripts/python.exe solidworks_montaj.py --hizli   # .sldprt'ler hazirsa STEP'i atla

Girdi: out/gorsel/hareket/0N_*.step + MATES.md (koordinatlar oradan; burada yalniz ayni sayilar
yuzlerle eslestirilir). Cikti: yalniz out/gorsel/solidworks/ (.sldprt x6 + hareketli_montaj.sldasm).
Idempotent: kendi klasorumuzdeki acik belgeler kapatilip bastan kurulur; baska belgelere dokunulmaz,
SolidWorks kapatilmaz, kullanici tercihi degistirilmez. Montaj sonunda phi = 0 pozunda ACIK birakilir.

Yuzler koordinatla SelectByID2 yerine secilir: bilesenin govdeleri -> yuzleri dolasilir, silindir
yuzlerde eksen noktasi + yaricap (0.1 mm farkli komsu yuzler karismaz), duzlem yuzlerde normal + konum
eslestirilir, IFace2.Select4 ile secilir. Yuzler (govde, yuz) indeksiyle tutulur (mate'ler bileseni
oynatinca geometri degisir, indeks degismez).
"""

import math
import os
import sys

import pythoncom
import win32com.client as wc
from win32com.client import VARIANT

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import params as P  # noqa: E402  (HERE sys.path'e eklendikten sonra)
from kinematik import theta_kiris  # noqa: E402
SRC = os.path.join(HERE, "out", "gorsel", "hareket")
DST = os.path.join(HERE, "out", "gorsel", "solidworks")
ASM_YOL = os.path.join(DST, "hareketli_montaj.sldasm")
PARCALAR = ["01_sabit_taban", "02_kiris_grubu", "03_servo_kolu", "04_biyel", "05_mentese_mili",
            "06_bilye"]
MM = 1e-3
GENISLIK_MIN, GENISLIK_MAX = 1920, 7680  # --genislik gecerli araligi (piksel)

# swMateType_e / swMateAlign_e / swAddMateError_e
COINCIDENT, CONCENTRIC, TANGENT, DISTANCE, ANGLE = 0, 1, 4, 5, 6
ALIGNED, ANTI, CLOSEST = 0, 1, 2
HATA_ADI = {0: "bilinmeyen", 1: "OK", 2: "yanlis mate turu", 3: "yanlis hizalama",
            4: "yanlis secim", 5: "OVER-DEFINED", 6: "dislii orani"}

# MATES.md (gorsel_montaj.mates_yaz) ile ayni kaynak: params.py / kinematik.py. r_b = gorsel_montaj varsayilani.
R_B = 200.0   # referans poz (kullanici karari 2026-11-24: 250 deliginde rotil limit sutununa 2 mm, 250 kullanilmaz)
MENTESE = (0.0, P.H)                          # eksen (x, z), dogrultu y
SERVO = (R_B - P.A_KOL, P.SERVO_Z)            # servo mil ekseni (phi = 0)
KOL_PIM = (R_B, P.SERVO_Z)                    # kol pimi (phi = 0)
AYAR = (R_B, P.H + P.AYAR_DELIK_W)            # ayar kolu deligi (theta = 0)
# Yaricaplar [mm]
R_KULE_DELIK = P.M3_DELIK / 2.0               # kule delikleri Ø3.2 (parcalar/mentese.py)
R_MIL = 1.5                                   # M3 mentese mili (params'ta adi yok; 05_mentese_mili Ø3)
R_RULMAN = P.RULMAN_D / 2.0                   # 623ZZ dis halka
R_YUVA = P.RULMAN_YUVA / 2.0                  # kiris yatak yuvasi
R_SERVO_MIL = 3.0                             # servo mili Ø6 (params'ta adi yok)
R_PIM = P.BIYEL_D / 2.0                       # biyel M3 pimi
R_KOL_DELIK = P.BIYEL_DELIK_D / 2.0           # servo kolu deligi Ø3.2 (parcalar/servo.py)
R_AYAR_DELIK = P.M3_DELIK / 2.0                # ayar kolu deligi (parcalar/ayar.py M3_DELIK ile keser, kupon sonrasi 3.3)
R_ROTIL = P.ROTIL_GOV_D / 2.0                 # rotil govdesi
R_CUBUK = P.CUBUK_D / 2.0
R_TEL = P.TEL_D / 2.0
RAY_UZUN_MIN = 400.0                          # cubuk / tel boyu 500 mm; kisa silindirlerden ayirir
# Y duzlemleri (|y|, MATES.md)
KULE_DIS_Y = P.KULE_Y_IC + P.KULE_T           # 24
MIL_ASIM = 3.0                                # mil ucu - kule dis yuzu (gorsel_montaj.mates_yaz: yk)
MIL_UCU_Y = KULE_DIS_Y + MIL_ASIM             # 27
RULMAN_OMUZ_Y = P.YATAK_Y1 - P.RULMAN_YUVA_DER   # 5.8
KOL_ARKA_Y = P.KOL_T / 2.0                    # kol +y yuzu = rotil govdesi tabani (2)
BOYNUZ_ALT_Y = -(P.KOL_T / 2.0 + P.BOYNUZ_T)  # boynuz alt yuzu (-4)
KASA_TEPE_Y = BOYNUZ_ALT_Y - P.SERVO_KASA_BOSLUK  # servo kasa tepesi (-10) = parcalar.servo.servo_y()["kasa_tepe"]


def log(*a):
    print(*a, flush=True)


# ------------------------------------------------------------------ COM yardimcilari
def i4():
    return VARIANT(pythoncom.VT_BYREF | pythoncom.VT_I4, 0)


def null():
    return VARIANT(pythoncom.VT_DISPATCH, None)


def baglan():
    return wc.GetActiveObject("SldWorks.Application")


def belgeler(sw):
    d, out = sw.GetFirstDocument, []
    while d:
        out.append(d)
        d = d.GetNext
    return out


def _bizim(yol, kok=DST):
    """Yol, kok klasorun ALTINDA mi? Ayirici ile karsilastirilir: solidworks_yedek_* gibi onekli kardesler
    bizim sayilmaz."""
    if not yol:
        return False
    norm = lambda p: os.path.normcase(os.path.normpath(os.path.abspath(p)))
    return norm(yol).startswith(norm(kok) + os.sep)


def kaydet(belge, hedef):
    """SaveAs3 (swFileSaveError_e doner; 0 = basarili). Sifirdan farkli donus RuntimeError."""
    r = belge.SaveAs3(hedef, 0, 1)
    if r != 0:
        raise RuntimeError(f"SaveAs3 basarisiz: {hedef} (swFileSaveError_e = {r})")
    return r


def genislik_oku(deger):
    """--genislik degeri (None = varsayilan 7680); 1920..7680 disi / sayi olmayan -> RuntimeError."""
    if deger is None:
        return GENISLIK_MAX
    try:
        g = int(deger)
    except ValueError:
        g = None
    if g is None or not GENISLIK_MIN <= g <= GENISLIK_MAX:
        raise RuntimeError(f"--genislik gecersiz: {deger!r} ({GENISLIK_MIN}..{GENISLIK_MAX} arasi tam sayi olmali)")
    return g


def kendi_belgelerimizi_kapat(sw):
    """Yalniz out/gorsel/solidworks/ altindaki (bizim) belgeler; montaj once. Digerlerine dokunmaz."""
    bizler = [(d.GetType, d.GetPathName) for d in belgeler(sw) if _bizim(d.GetPathName)]
    for _, yol in sorted(bizler, key=lambda t: -t[0]):  # 2 = montaj once
        sw.CloseDoc(yol)
        log("kapatildi (bizim):", os.path.basename(yol))
    digerleri = [(d.GetTitle) for d in belgeler(sw) if not _bizim(d.GetPathName)]
    if digerleri:
        log("dokunulmayan acik belgeler:", digerleri)


# ------------------------------------------------------------------ 1) STEP -> .sldprt
def step_donustur(sw, kaynak, hedef):
    """Tek STEP'i .sldprt olarak kaydeder (cok parcali STEP montaj acilir; .sldprt kaydi cok govdeli parca verir)."""
    err = i4()
    d = sw.LoadFile4(kaynak, "", null(), err)
    if d is None:
        raise RuntimeError(f"STEP acilamadi: {kaynak} (hata {err.value})")
    baslik = d.GetTitle
    try:
        r = kaydet(d, hedef)
    finally:
        d = None
        sw.CloseDoc(baslik)
    log(f"{os.path.basename(hedef)} kaydedildi (SaveAs3 = {r})")


def eskiyen_parcalar(src=SRC, dst=DST, parcalar=PARCALAR):
    """--hizli guvenligi: STEP'i .sldprt'den YENI olan (ya da .sldprt'si olmayan) parcalar; STEP yoksa RuntimeError.
    Esit mtime = guncel kabul edilir. (Dunku olay: CAD degisti, STEP yenilendi ama eski .sldprt yeniden kullanildi.)"""
    eski, eksik_step = [], []
    for ad in parcalar:
        step, prt = os.path.join(src, ad + ".step"), os.path.join(dst, ad + ".sldprt")
        if not os.path.exists(step):
            eksik_step.append(ad)
        elif not os.path.exists(prt) or os.path.getmtime(step) > os.path.getmtime(prt):
            eski.append(ad)
    if eksik_step:
        raise RuntimeError(f"STEP yok (once gorsel_montaj.py calistir): {eksik_step}")
    return eski


def step_to_sldprt(sw, sadece=None):
    """sadece: yalniz bu parcalar (--hizli, STEP'i daha yeni olanlar); None = hepsi."""
    os.makedirs(DST, exist_ok=True)
    for ad in (PARCALAR if sadece is None else sadece):
        step_donustur(sw, os.path.join(SRC, ad + ".step"), os.path.join(DST, ad + ".sldprt"))
        if sadece is not None:
            log(f"{ad}: STEP daha yeni, yeniden donusturuldu")
    kalan = [d.GetTitle for d in belgeler(sw) if not os.path.exists(d.GetPathName or "x")]
    if kalan:
        log("UYARI: kapanmayan belgeler:", kalan)


# ------------------------------------------------------------------ yuz katalogu / secim
class Bilesen:
    """Bir montaj bileseni + yerlestirme anindaki (birim donusum) yuz katalogu."""

    def __init__(self, asm, comp, ad):
        self.asm, self.comp, self.ad = asm, comp, ad
        self.silindir, self.duzlem, self.xsilindir, self.kure = [], [], [], []
        for bi, b in enumerate(self.govdeler()):
            for fi, f in enumerate(b.GetFaces()):
                s = f.GetSurface
                if s.IsCylinder:
                    c = s.CylinderParams
                    if abs(abs(c[4]) - 1.0) < 1e-6:  # eksen y'ye paralel
                        bx = f.GetBox
                        self.silindir.append(dict(bi=bi, fi=fi, x=c[0] / MM, z=c[2] / MM,
                                                  r=c[6] / MM, y0=bx[1] / MM, y1=bx[4] / MM))
                    elif abs(abs(c[3]) - 1.0) < 1e-6:  # eksen x'e paralel (kiris cubugu / tel)
                        bx = f.GetBox
                        self.xsilindir.append(dict(bi=bi, fi=fi, y=c[1] / MM, z=c[2] / MM, r=c[6] / MM,
                                                   uzun=(bx[3] - bx[0]) / MM))
                elif s.IsSphere:
                    self.kure.append(dict(bi=bi, fi=fi))
                elif s.IsPlane:
                    n = f.Normal
                    p = s.PlaneParams
                    self.duzlem.append(dict(bi=bi, fi=fi, n=tuple(n), y=p[4] / MM, z=p[5] / MM,
                                            alan=f.GetArea / MM / MM))

    def govdeler(self):
        info = VARIANT(pythoncom.VT_BYREF | pythoncom.VT_VARIANT, None)
        return self.comp.GetBodies3(0, info)

    def yuz(self, bi, fi):
        return self.govdeler()[bi].GetFaces()[fi]

    def cyl(self, x, z, r, ymin=None, ymax=None, span=0.0):
        """Eksen (x, z) dogrultusu y, yaricap r olan silindir yuzu (tek olmali); y araligi [ymin, ymax]
        icinde ve en az `span` uzunlukta."""
        adaylar = [c for c in self.silindir
                   if abs(c["x"] - x) < 0.02 and abs(c["z"] - z) < 0.02 and abs(c["r"] - r) < 0.005
                   and (ymin is None or c["y0"] > ymin - 0.05) and (ymax is None or c["y1"] < ymax + 0.05)
                   and c["y1"] - c["y0"] >= span]
        if len(adaylar) != 1:
            raise RuntimeError(f"{self.ad}: silindir x={x} z={z} r={r} y=[{ymin},{ymax}] -> "
                               f"{len(adaylar)} aday: {adaylar}")
        return adaylar[0]

    def duz(self, y, ny, govde=None):
        """y = sabit duzlem, dis normal isareti ny (+1/-1); en buyuk alanli."""
        adaylar = [d for d in self.duzlem
                   if abs(d["y"] - y) < 0.02 and abs(d["n"][1] - ny) < 1e-6
                   and (govde is None or d["bi"] == govde)]
        if not adaylar:
            raise RuntimeError(f"{self.ad}: duzlem y={y} ny={ny} bulunamadi")
        return max(adaylar, key=lambda d: d["alan"])


def sec(model, parcalar):
    """parcalar: [(Bilesen, katalog kaydi)]; hepsini sirayla secer (Select4)."""
    model.ClearSelection2(True)
    sd = model.SelectionManager.CreateSelectData
    for bil, k in parcalar:
        ok = bil.yuz(k["bi"], k["fi"]).Select4(True, sd)
        if not ok:
            raise RuntimeError(f"secilemedi: {bil.ad} b{k['bi']} f{k['fi']}")


def mate_dene(asm, ad, tur, secimler, varyantlar, kontrol=None):
    """varyantlar: [dict(hiza=, flip=, dist=, aci=)]; hata vermeyen ve dinlenme konumunu bozmayan
    (kontrol() < 0.01 mm) ilk varyant kabul edilir, digerleri EditUndo2 ile geri alinir."""
    err = i4()
    for v in varyantlar:
        sec(asm, secimler)
        err = i4()
        d = v.get("dist", 0.0) * MM
        a = v.get("aci", 0.0)
        au, al = v.get("aci_ust", a), v.get("aci_alt", a)     # ust != alt: aci LIMIT mate'i (aralik disina cikmaz)
        m = asm.AddMate5(tur, v.get("hiza", CLOSEST), v.get("flip", False), d, d, d, 0.0, 0.0, a, au, al,
                         False, False, 0, err)
        asm.ClearSelection2(True)
        ok = m is not None and err.value == 1
        sapma = kontrol() if (ok and kontrol) else 0.0
        log(f"  mate {ad} {v}: hata kodu {err.value} ({HATA_ADI.get(err.value, '?')})"
            f"{'' if m is not None else ' -> OLUSMADI'}"
            f"{f', dinlenmeden sapma {sapma:.4f} mm' if (ok and kontrol) else ''}")
        if ok and sapma < 0.01:
            return m, err.value, v
        if m is not None:
            asm.EditUndo2(1)
    return None, err.value, None


# ------------------------------------------------------------------ olcum
def cagir(obj, ad, *args):
    """Late-binding'de argumansiz uyeler ozellik gibi davranir; yontemi acikca cagirir."""
    o = obj._oleobj_
    r = o.Invoke(o.GetIDsOfNames(ad), 0, pythoncom.DISPATCH_METHOD, 1, *args)
    return wc.Dispatch(r) if type(r).__name__ == "PyIDispatch" else r


def ara(obj, ad, *a):
    """Argumansiz yontemleri guvenle calistirir (late-binding bazen bound method dondurur)."""
    r = getattr(obj, ad)
    return r(*a) if callable(r) else r


def donusum_nokta(sw, comp, p):
    """p (mm, parca/dinlenme koordinati) -> bilesenin simdiki montaj koordinati (mm); SW'nin kendi donusumu."""
    mu = sw.GetMathUtility
    pt = cagir(mu, "CreatePoint", VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_R8, tuple(v * MM for v in p)))
    q = cagir(pt, "MultiplyTransform", comp.Transform2).ArrayData
    return tuple(v / MM for v in q)


def sapma_mm(sw, comps):
    """Tum bilesenlerin dinlenme (birim donusum) konumundan en buyuk sapmasi [mm]."""
    en = 0.0
    for b in comps.values():
        for p in ((0, 0, 0), (100, 0, 0), (0, 100, 0), (0, 0, 100)):
            q = donusum_nokta(sw, b.comp, p)
            en = max(en, max(abs(q[i] - p[i]) for i in range(3)))
    return en


def egim(sw, comp, pivot):
    """Bilesenin pivot (x, z) noktasindan +x yonune giden dogrusunun egimi [derece]; + = +x ucu yukari
    (-y ekseni etrafinda sag el kurali; MATES.md isaret kurali)."""
    a = donusum_nokta(sw, comp, (pivot[0], 0.0, pivot[1]))
    b = donusum_nokta(sw, comp, (pivot[0] + 100.0, 0.0, pivot[1]))
    return math.degrees(math.atan2(b[2] - a[2], b[0] - a[0]))


def phi_theta(sw, comps, etiket=None):
    th = egim(sw, comps["02_kiris_grubu"].comp, MENTESE)
    ph = egim(sw, comps["03_servo_kolu"].comp, SERVO)
    if etiket:
        log(f"  [{etiket}] phi = {ph:+.4f}  theta = {th:+.4f}  (derece)")
    return ph, th


# ------------------------------------------------------------------ mate zinciri (MATES.md sirasi)
def mate_zinciri(sw, asm, C):
    """Doner: (tamamlanan mate adlari, surucu (boyut, dinlenme_rad) ya da None, notlar)."""
    # TODO: mate_zinciri 4 faza bolunmeli; tam SW kosusuyla dogrulanmadan dokunma.
    k, n, b, bi_, mi, by = (C[a] for a in PARCALAR)
    yapilan, notlar = [], []
    kontrol = lambda: sapma_mm(sw, C)
    F, T = False, True
    tum = [dict(hiza=CLOSEST, flip=F)]

    def adim(ad, tur, secimler, varyantlar):
        m = mate_dene(asm, ad, tur, secimler, varyantlar, kontrol)[0]
        if m is not None:
            yapilan.append(ad)
        return m

    # --- 2) mil <-> kule deligi: concentric + mil ortalama (mil ucu y = 27 - kule dis yuzu y = 24 = 3 mm)
    kule = k.cyl(*MENTESE, R_KULE_DELIK, ymin=P.KULE_Y_IC - 0.1)
    mil = mi.cyl(*MENTESE, R_MIL, span=2.0 * MIL_UCU_Y - 4.0)
    if not adim("2a concentric mil - kule deligi", CONCENTRIC, [(mi, mil), (k, kule)], tum):
        return yapilan, None, ["2a basarisiz"]
    if not adim(f"2b mil ortala (mesafe {MIL_ASIM:g} mm)", DISTANCE,
                [(mi, mi.duz(MIL_UCU_Y, +1, mil["bi"])), (k, k.duz(KULE_DIS_Y, +1, kule["bi"]))],
                [dict(hiza=h, flip=f, dist=MIL_ASIM) for h in (ALIGNED, ANTI) for f in (F, T)]):
        notlar.append("2b mil ortalama mate'i basarisiz (mil y'de serbest)")

    # --- 3) kiris grubu <-> rulman: concentric + coincident (omuz yuzu y = 5.8)
    yuva = n.cyl(*MENTESE, R_YUVA, ymin=RULMAN_OMUZ_Y - 0.1)
    rul = mi.cyl(*MENTESE, R_RULMAN, ymin=RULMAN_OMUZ_Y - 0.1)
    if not adim("3a concentric kiris yuvasi - rulman", CONCENTRIC, [(n, yuva), (mi, rul)], tum):
        return yapilan, None, notlar + ["3a basarisiz"]
    if not adim(f"3b coincident omuz y={RULMAN_OMUZ_Y:g}", COINCIDENT,
                [(n, n.duz(RULMAN_OMUZ_Y, +1, yuva["bi"])), (mi, mi.duz(RULMAN_OMUZ_Y, -1, rul["bi"]))],
                [dict(hiza=h) for h in (CLOSEST, ANTI, ALIGNED)]):
        return yapilan, None, notlar + ["3b basarisiz"]
    phi_theta(sw, C, "mate 3 sonrasi")

    # --- 4) servo kolu <-> servo mili: concentric + mesafe (boynuz alt yuzu y = -4 - kasa tepesi y = -10 = 6 mm)
    if not adim("4a concentric servo mili - kol", CONCENTRIC,
                [(k, k.cyl(*SERVO, R_SERVO_MIL)), (b, b.cyl(*SERVO, R_SERVO_MIL))], tum):
        return yapilan, None, notlar + ["4a basarisiz"]
    if not adim(f"4b mesafe {P.SERVO_KASA_BOSLUK:g} mm (boynuz - kasa tepesi)", DISTANCE,
                [(k, k.duz(KASA_TEPE_Y, +1)), (b, b.duz(BOYNUZ_ALT_Y, -1))],
                [dict(hiza=h, flip=f, dist=P.SERVO_KASA_BOSLUK) for h in (ANTI, ALIGNED) for f in (F, T)]):
        return yapilan, None, notlar + ["4b basarisiz"]

    # --- 4c) surucu: kol ust yan duzlemi ile taban +x yan duzlemi arasi aci (phi = aci - dinlenme)
    kol_yan = max((d for d in b.duzlem if abs(d["n"][1]) < 1e-3 and d["n"][2] > 0.9), key=lambda d: d["alan"])
    taban_yan = max((d for d in k.duzlem if abs(d["n"][1]) < 1e-6 and d["n"][0] > 0.999),
                    key=lambda d: d["alan"])
    dot = kol_yan["n"][0] * taban_yan["n"][0] + kol_yan["n"][2] * taban_yan["n"][2]
    rest = math.acos(max(-1.0, min(1.0, dot)))
    log(f"  surucu aci dinlenme degeri: {math.degrees(rest):.4f} derece")
    var = [dict(hiza=h, flip=f, aci=a) for a in (rest, math.pi - rest) for h in (ALIGNED, ANTI) for f in (F, T)]
    m, _, _ = mate_dene(asm, "4c surucu aci (phi)", ANGLE, [(b, kol_yan), (k, taban_yan)], var, kontrol)
    if m is None:
        return yapilan, None, notlar + ["4c surucu aci basarisiz"]
    yapilan.append("4c surucu aci (phi)")
    surucu = (m.DisplayDimension.GetDimension2(0), rest)

    # --- 5) biyel kol ucu <-> kol deligi: concentric + coincident (rotil govdesi - kol +y yuzu, y = 2)
    rotil = bi_.cyl(*KOL_PIM, R_ROTIL)
    if not adim("5a concentric biyel pimi - kol deligi", CONCENTRIC,
                [(bi_, bi_.cyl(*KOL_PIM, R_PIM)), (b, b.cyl(*KOL_PIM, R_KOL_DELIK))], tum):
        return yapilan, surucu, notlar + ["5a basarisiz"]
    if not adim("5b coincident rotil govdesi - kol +y yuzu", COINCIDENT,
                [(bi_, bi_.duz(KOL_ARKA_Y, -1, rotil["bi"])), (b, b.duz(KOL_ARKA_Y, +1))],
                [dict(hiza=h) for h in (CLOSEST, ANTI, ALIGNED)]):
        return yapilan, surucu, notlar + ["5b basarisiz"]

    # --- 6) biyel ikinci ucu <-> ayar kolu deligi: yalniz concentric (dongu kapanir)
    if not adim("6 concentric biyel 2. pim - ayar kolu deligi (DONGU KAPANIR)", CONCENTRIC,
                [(bi_, bi_.cyl(*AYAR, R_PIM)), (n, n.cyl(*AYAR, R_AYAR_DELIK))], tum):
        return yapilan, surucu, notlar + ["6 basarisiz: dongu kapanmadi (acik zincir)"]

    # --- 8) bilye <-> ray (opsiyonel): kure ile cubuk (Ø3) ve tel (Ø0.32) tegetligi; olmazsa serbest birak
    try:
        cubuk = [c for c in n.xsilindir if abs(c["r"] - R_CUBUK) < 0.005 and c["uzun"] > RAY_UZUN_MIN]
        tel = [c for c in n.xsilindir if abs(c["r"] - R_TEL) < 0.005 and c["uzun"] > RAY_UZUN_MIN]
        if len(cubuk) == 1 and len(tel) == 1 and len(by.kure) == 1:
            t1 = adim("8a tangent bilye - cubuk (Ø3)", TANGENT, [(by, by.kure[0]), (n, cubuk[0])], tum)
            t2 = t1 and adim(f"8b tangent bilye - tel (Ø{P.TEL_D:g})", TANGENT, [(by, by.kure[0]), (n, tel[0])], tum)
            if not (t1 and t2):
                notlar.append("8 bilye tangent mate'leri tamamlanamadi: bilye serbest (x boyunca)")
        else:
            notlar.append(f"8 bilye/ray yuzleri bulunamadi (cubuk {len(cubuk)}, tel {len(tel)}): bilye serbest")
    except Exception as e:  # opsiyonel adim, zinciri bozmasin
        notlar.append(f"8 bilye mate'i hata: {e!r}")
    return yapilan, surucu, notlar


def surucu_ayarla(asm, surucu, phi, yon=+1):
    olcu, rest = surucu
    r = olcu.SetSystemValue3(rest + yon * math.radians(phi), 1, None)
    ara(asm, 'EditRebuild3')
    return r


def surucu_bastir(asm, bastir=True):
    """Montaj agacindaki aci mate'ini (MatePlanarAngleDim) bastirir / geri acar."""
    f = asm.FirstFeature
    while f:
        if f.GetTypeName2 == "MateGroup":
            sub = f.GetFirstSubFeature
            while sub:
                if sub.GetTypeName2 == "MatePlanarAngleDim":
                    sub.SetSuppression2(0 if bastir else 1, 1, None)
                    ara(asm, 'EditRebuild3')
                    return True
                sub = sub.GetNextSubFeature
        f = f.GetNextFeature
    return False


# MATES.md dogrulama tablosu (kinematik.py, r_b = 200)
BEKLENEN = {phi: round(theta_kiris(R_B, phi), 3) for phi in (15.0, -15.0, 0.0)}  # 1.776 / -1.781 / 0


def dogrula(sw, asm, comps, surucu):
    """phi = +15 / -15 / 0: surucu aci mate'ini degistir, kirisin mentese etrafindaki acisini olc."""
    yon = +1
    surucu_ayarla(asm, surucu, 15.0, yon)
    ph, th = phi_theta(sw, comps)
    if abs(ph - 15.0) > abs(ph + 15.0):  # isaret ters: mate acisini ters yone sur
        yon = -1
    sonuc = []
    for phi in (15.0, -15.0, 0.0):
        r = surucu_ayarla(asm, surucu, phi, yon)
        ph, th = phi_theta(sw, comps)
        sonuc.append((phi, ph, th))
        log(f"  surucu phi = {phi:+.1f} (SetSystemValue3 -> {r}): olculen phi = {ph:+.4f}, theta = {th:+.4f}"
            f" | MATES.md theta = {BEKLENEN[phi]:+.3f}  (fark {th - BEKLENEN[phi]:+.4f})")
    return sonuc


# ------------------------------------------------------------------ gorunum (doku / renk)
ESLEME_JSON = os.path.join(DST, "gorunum_esleme.json")



def esleme_uret():
    """CadQuery tarafindan: her hareket dosyasi icin govde sirasiyla (parca adi, malzeme, renk, bbox mm).
    gorsel_montaj.py ayni parca listesini kullanir (kopya yok); sonuc JSON'a dokulur."""
    import json
    sys.path.insert(0, HERE)
    import gorsel_montaj as G
    liste, _ = G.eklenecekler(R_B, 0.0)
    gruplar = G.hareket_gruplari(liste)
    sonuc = {}
    for dosya, g in zip(G.HAREKET_DOSYALARI, gruplar):
        kayit = []
        for ad, shape, _, malzeme, renk, _ in liste:
            if ad not in g:
                continue
            for o in (s for v in shape.vals() for s in v.Solids()):
                b = o.BoundingBox()
                kayit.append(dict(ad=ad, malzeme=malzeme, renk=renk, hacim=o.Volume(),
                                  bbox=[b.xmin, b.ymin, b.zmin, b.xmax, b.ymax, b.zmax]))
        sonuc[dosya] = kayit
    os.makedirs(DST, exist_ok=True)
    with open(ESLEME_JSON, "w", encoding="utf-8") as f:
        json.dump(sonuc, f, ensure_ascii=False, indent=1)
    return sonuc


def esleme_oku():
    import json
    girdi = [os.path.join(SRC, ad + ".step") for ad in PARCALAR] + [os.path.join(HERE, "gorsel_montaj.py")]
    if (not os.path.exists(ESLEME_JSON)
            or os.path.getmtime(ESLEME_JSON) < max(os.path.getmtime(p) for p in girdi if os.path.exists(p))):
        log("govde esleme tablosu uretiliyor (CadQuery)...")
        return esleme_uret()
    with open(ESLEME_JSON, encoding="utf-8") as f:
        return json.load(f)


def govde_esle(doc, kayitlar):
    """SolidWorks govdelerini (GetBodyBox) CadQuery sinir kutularina (merkez + boyut) eslestirir.
    Doner: [(govde, kayit)]; tolerans 0.1 mm."""
    govdeler = list(doc.GetBodies2(0, False))
    aday = []
    for gi, b in enumerate(govdeler):
        bx = [v / MM for v in b.GetBodyBox()]
        for ki, k in enumerate(kayitlar):
            d = max(abs(bx[i] - k["bbox"][i]) for i in range(6))
            aday.append((d, gi, ki))
    aday.sort()
    kullanilan_g, kullanilan_k, sonuc = set(), set(), []
    for d, gi, ki in aday:
        if gi in kullanilan_g or ki in kullanilan_k:
            continue
        if d > 0.1:
            break
        kullanilan_g.add(gi)
        kullanilan_k.add(ki)
        sonuc.append((govdeler[gi], kayitlar[ki], d))
    if len(sonuc) != len(govdeler) or len(sonuc) != len(kayitlar):
        raise RuntimeError(f"govde eslemesi tam degil: {len(sonuc)} / SW {len(govdeler)} / CQ {len(kayitlar)}")
    return sonuc


def arg_deger(ad, argv=None):
    """'--ad=deger' bicimindeki arguman degeri (yoksa None)."""
    for a in (sys.argv if argv is None else argv):
        if a.startswith(ad + "="):
            return a.split("=", 1)[1]
    return None


def parca_ac(sw, yol):
    e, w = i4(), i4()
    d = sw.OpenDoc6(yol, 1, 1, "", e, w)
    if d is None:
        raise RuntimeError(f"acilamadi: {yol} (hata {e.value})")
    return d


def parcalari_kaydet(belge):
    for ad, d in belge.items():
        if not d.Save3(1, i4(), i4()):
            raise RuntimeError("kaydedilemedi: " + ad)


def durum_olc(sw, asm, comps, etiket):
    """Mate sayisi + phi/theta (kablo ekleme oncesi/sonrasi karsilastirma icin)."""
    import solidworks_kablo as KB
    ph, th = phi_theta(sw, comps, etiket)
    return dict(mate=KB.mate_sayisi(asm), phi=ph, theta=th, bilesen=KB.bilesen_sayisi(asm))


def kablo_ekle_adimi(sw, asm, comps, dizin, hizli):
    """Mate zincirinden SONRA: kablolari SLDPRT yap, doku/renk uygula, ekle, sabitle; mate/poz degismemeli."""
    import solidworks_kablo as KB
    kablolar = KB.kablo_oku()
    onceki = durum_olc(sw, asm, comps, "kablo oncesi")
    KB.kablo_sldprt_uret(sw, kablolar, hizli)
    belge = KB.kablo_belgeleri_ac(sw, kablolar)
    KB.kablo_gorunum_uygula(sw, kablolar, belge, dizin)
    asm = sw.ActivateDoc3(asm.GetTitle, False, 0, i4())
    KB.kablolari_ekle(sw, asm, kablolar, belge)
    KB.kablolari_kapat(sw, kablolar)
    sonraki = durum_olc(sw, asm, comps, "kablo sonrasi")
    log(f"  mate sayisi {onceki['mate']} -> {sonraki['mate']}; bilesen {onceki['bilesen']} -> "
        f"{sonraki['bilesen']} (beklenen {KB.beklenen_bilesen_sayisi(len(kablolar))})")
    if (onceki["mate"] != sonraki["mate"] or abs(onceki["phi"] - sonraki["phi"]) > 1e-6
            or abs(onceki["theta"] - sonraki["theta"]) > 1e-6):
        raise RuntimeError(f"kablo ekleme mate/poz degistirdi: {onceki} -> {sonraki}")
    return asm


def sadece_gorunum(sw):
    """Acik montaj/parcalara (ve varsa kablo parcalarina) yalniz gorunum uygular (mate'lere dokunmaz)."""
    import solidworks_doku as D
    import solidworks_kablo as KB
    import solidworks_onizleme as O
    asm = acik_montaj(sw)
    dizin = D.malzeme_dizini(sw.GetExecutablePath, arg=arg_deger("--malzeme-dizini"))
    parca = {ad: parca_ac(sw, os.path.join(DST, ad + ".sldprt")) for ad in PARCALAR}
    D.gorunum_uygula(parca, dizin, esleme_oku(), True)
    parcalari_kaydet(parca)
    kablolar = KB.kablo_oku() if os.path.isdir(KB.KABLO_DST) else ()
    if kablolar:
        kb = KB.kablo_belgeleri_ac(sw, kablolar)
        KB.kablo_gorunum_uygula(sw, kablolar, kb, dizin)
        KB.kablolari_kapat(sw, kablolar)
    for ad in PARCALAR:
        sw.CloseDoc(os.path.join(DST, ad + ".sldprt"))
    asm = sw.ActivateDoc3(asm.GetTitle, False, 0, i4())
    O.gorunum_goster(sw, asm)
    log('kaydedildi:', asm.Save3(1, i4(), i4()))
    return asm


def teshis_doku(sw):
    import solidworks_doku as D
    dizin = D.malzeme_dizini(sw.GetExecutablePath, arg=arg_deger("--malzeme-dizini"))
    D.p2m_dogrula(dizin, D.gerekli_p2m())
    log("p2m yollarinin tamami mevcut:", len(D.gerekli_p2m()), "dosya")
    return D.teshis(sw, dizin)


def onizleme_adimi(sw, asm):
    import solidworks_onizleme as O
    genislik = genislik_oku(arg_deger("--genislik"))
    log("PhotoView/render eklentileri:", O.photoview_durumu(sw) or "kayitli degil")
    return O.onizleme_uret(sw, asm, genislik)


def acik_montaj(sw):
    asm = next((d for d in belgeler(sw) if d.GetPathName.lower() == ASM_YOL.lower()), None)
    if asm is None:
        raise RuntimeError("hareketli_montaj.sldasm acik degil; once tam calistir")
    return sw.ActivateDoc3(asm.GetTitle, False, 0, i4())


def parcalari_kur(sw, asm_baslik, dizin, gorunum):
    """Parca belgelerini acar (gorunum ise doku uygulayip kaydeder), montaja ekler. Doner: (parca_belge, comps)."""
    parca_belge = {ad: parca_ac(sw, os.path.join(DST, ad + ".sldprt")) for ad in PARCALAR}
    if gorunum:
        import solidworks_doku as D
        D.gorunum_uygula(parca_belge, dizin, esleme_oku(), True)  # parca dosyalarina kalici yazilir
        parcalari_kaydet(parca_belge)
    asm = sw.ActivateDoc3(asm_baslik, False, 0, i4())
    comps = {}
    for ad in PARCALAR:
        # AddComponent5 bileseni sinir kutusu MERKEZI verilen noktaya gelecek sekilde koyar; STEP
        # koordinati korunsun diye (birim donusum) merkezi parcanin kendi kutusundan veriyoruz
        bx = parca_belge[ad].GetPartBox(True)
        mrk = [(bx[i] + bx[i + 3]) / 2.0 for i in range(3)]
        c = asm.AddComponent5(os.path.join(DST, ad + ".sldprt"), 0, "", False, "", *mrk)
        if c is None:
            raise RuntimeError("bilesen eklenemedi: " + ad)
        comps[ad] = Bilesen(asm, c, ad)
        log(f"eklendi: {c.Name2}  silindir={len(comps[ad].silindir)} duzlem={len(comps[ad].duzlem)}")
    return asm, comps


def limit_mate_ekle(sw, asm, C, rest):
    """Servo kolu acisina +-SERVO_LIMIT_DEG LIMIT mate'i (surucu mate'i bastirilinca kol serbest surulurdu:
    |phi| > ~40 derecede biyel / rotil limit ayagindan gecer). Sinir yazilim sinirindan gelir (params)."""
    k, b = C[PARCALAR[0]], C[PARCALAR[2]]
    kol_yan = max((d for d in b.duzlem if abs(d["n"][1]) < 1e-3 and d["n"][2] > 0.9), key=lambda d: d["alan"])
    taban_yan = max((d for d in k.duzlem if abs(d["n"][1]) < 1e-6 and d["n"][0] > 0.999), key=lambda d: d["alan"])
    lim = math.radians(P.SERVO_LIMIT_DEG)
    var = [dict(hiza=h, flip=f, aci=rest, aci_ust=rest + lim, aci_alt=rest - lim)
           for h in (ALIGNED, ANTI) for f in (False, True)]
    m, _, _ = mate_dene(asm, f"4d servo kolu aci siniri +-{P.SERVO_LIMIT_DEG:g}", ANGLE,
                        [(b, kol_yan), (k, taban_yan)], var, lambda: sapma_mm(sw, C))
    return m is not None


def sabitle_ve_mate(sw, asm, comps):
    if not comps[PARCALAR[0]].comp.IsFixed:  # ilk bilesen genelde otomatik sabit
        asm.ClearSelection2(True)
        comps[PARCALAR[0]].comp.Select4(False, asm.SelectionManager.CreateSelectData, False)
        ara(asm, 'FixComponent')
        asm.ClearSelection2(True)
    log("01 sabit:", comps[PARCALAR[0]].comp.IsFixed)
    log("--- mate zinciri")
    yapilan, surucu, notlar = mate_zinciri(sw, asm, comps)
    log("tamamlanan:", yapilan)
    log("notlar:", notlar)
    phi_theta(sw, comps, "dinlenme")
    if surucu is not None:
        log("--- dogrulama")
        dogrula(sw, asm, comps, surucu)
    if surucu is not None and "--surucu-acik" not in sys.argv:
        # surucu aci mate'i dongu 0 DOF yapar (surukleme olmaz): bastirilir, agacta kalir.
        # Elle surmek: agacta 'Aci1'i geri al (Unsuppress), degerini degistir (dinlenme 86.186 derece).
        surucu_bastir(asm)
        phi_theta(sw, comps, "surucu mate'i bastirildi")
        if not limit_mate_ekle(sw, asm, comps, surucu[1]):
            log("UYARI: aci siniri (limit mate) eklenemedi: kol serbest surulurse parcalardan gecer")
        log(f"  dinlenmeden sapma {sapma_mm(sw, comps):.4f} mm")
    return surucu


def on_dogrulama(sw, gorunum, kablo):
    """Hicbir sey degismeden once: p2m yollarinin tamami var olmali (eksikse HATA)."""
    if not (gorunum or kablo):
        return None
    import solidworks_doku as D
    import solidworks_kablo as KB
    dizin = D.malzeme_dizini(sw.GetExecutablePath, arg=arg_deger("--malzeme-dizini"))
    gerekli = D.gerekli_p2m(KB.gerekli_p2m(KB.kablo_oku()) if kablo else ())
    D.p2m_dogrula(dizin, gerekli)
    log(f"malzeme kutuphanesi: {dizin} ({len(gerekli)} p2m yolu dogrulandi)")
    return dizin


def kapat_ve_uyar(sw):
    """Bizim klasordeki belgelerden kaydedilmemis degisikligi olan varsa HICBIR sey kapatilmadan RuntimeError
    (kullanici calismasi sessizce atilmaz; once SolidWorks'te kaydet/gerek yoksa kapat); yoksa kapatir."""
    kirli = [d.GetTitle for d in belgeler(sw) if _bizim(d.GetPathName) and d.GetSaveFlag]
    if kirli:
        raise RuntimeError(f"kaydedilmemis degisiklik var, islem durduruldu (once kaydet): {kirli}")
    kendi_belgelerimizi_kapat(sw)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    hizli, kablo, gorunum = "--hizli" in sys.argv, "--kablo" in sys.argv, "--gorunum-yok" not in sys.argv
    sw = baglan()
    log("SolidWorks", sw.RevisionNumber)
    if "--teshis-doku" in sys.argv:
        return teshis_doku(sw)
    ek = {a for a in sys.argv[1:] if not a.startswith(("--genislik=", "--malzeme-dizini="))}
    if ek == {"--onizleme"}:  # yalniz acik montajdan onizleme
        return onizleme_adimi(sw, acik_montaj(sw))
    dizin = on_dogrulama(sw, gorunum or "--sadece-gorunum" in sys.argv, kablo)
    if "--sadece-gorunum" in sys.argv:
        asm = sadece_gorunum(sw)
        return onizleme_adimi(sw, asm) if "--onizleme" in sys.argv else asm
    kapat_ve_uyar(sw)
    if not hizli:
        step_to_sldprt(sw)
    else:
        eski = eskiyen_parcalar()          # STEP'i .sldprt'den yeni (ya da .sldprt'si olmayan) parcalar yeniden donusur
        if eski:
            step_to_sldprt(sw, eski)
        else:
            log("--hizli: tum .sldprt'ler STEP'ten yeni, donusum atlandi")
    # --------------------------------------------------------------- montaj belgesi
    sablon = sw.GetUserPreferenceStringValue(9)  # swDefaultTemplateAssembly (yalniz oku)
    asm = sw.NewDocument(sablon, 0, 0.0, 0.0)
    if asm is None:
        raise RuntimeError("montaj belgesi acilamadi, sablon: " + sablon)
    kaydet(asm, ASM_YOL)
    asm_baslik = asm.GetTitle
    # AddComponent5 yalniz bellekte acik parcayi ekler: once hepsini ac
    asm, comps = parcalari_kur(sw, asm_baslik, dizin, gorunum)
    surucu = sabitle_ve_mate(sw, asm, comps)
    if kablo:
        asm = kablo_ekle_adimi(sw, asm, comps, dizin, hizli)
    import solidworks_onizleme as O
    log("gorunum:", O.gorunum_goster(sw, asm))
    r = kaydet(asm, ASM_YOL)
    log(f"montaj kaydedildi: {ASM_YOL} (SaveAs3 = {r})")
    for ad in PARCALAR:  # AddComponent5 icin actigimiz parca pencerelerini kapat (montaj bellekte tutar)
        sw.CloseDoc(os.path.join(DST, ad + ".sldprt"))
    asm = sw.ActivateDoc3(asm_baslik, False, 0, i4())
    if "--onizleme" in sys.argv:
        onizleme_adimi(sw, asm)
    log("acik belgeler:", [d.GetTitle for d in belgeler(sw)], "| aktif:", sw.ActiveDoc.GetTitle)
    return sw, asm, comps, surucu


if __name__ == "__main__":
    main()
