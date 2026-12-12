"""SolidWorks'te OKUNAN olculeri params.py'ye karsi dogrulayan SALT-OKUNUR betik.

Kullanim (SolidWorks acik, out/gorsel/solidworks/ altinda SLDPRT dosyalari uretilmis):
    python solidworks_olcum.py [--asm] [--tarih=YYYY-MM-DD]

Olcumler CadQuery bbox'una degil SolidWorks govdesine bakar (GetBodyBox, silindir yuz yaricaplari).
Her kontrol: PASS/FAIL satiri; sonda 'N/M PASS'; FAIL varsa cikis kodu 1. Hicbir belge kaydedilmez.
Not: M.esleme_oku() gorunum_esleme.json eskiyse (girdilerden eski) CadQuery ile yeniden uretir.
Kontrol satir sayisi sabittir: govde/dosya bulunamazsa satir atlanmaz, olculen=yok ile FAIL olur.
"""
import datetime
import os
import sys
from typing import NamedTuple

import params as P
import solidworks_montaj as M

TOL_MM = 0.05
EKSENLER = "xyz"
# esleme JSON'dan sayilacak govde sayilari (dosya -> adet)
BEKLENEN_GOVDE_SAYISI = {"01_sabit_taban": 43, "02_kiris_grubu": 27, "03_servo_kolu": 2,
                         "04_biyel": 5, "05_mentese_mili": 5, "06_bilye": 1}
# SolidWorks'te govde olculen SLDPRT dosyalari
OLCULEN_DOSYALAR = tuple(M.PARCALAR)   # 6 hareket dosyasinin hepsi (govde esleme + hacim)
KABLO_TUTUCULAR = ("kablo_usb_tutucu", "kablo_alt_tutucu_1", "kablo_alt_tutucu_2", "kablo_alt_tutucu_3")
TEL_ADI = "tel_Ni80_0.32mm"
UZANTILAR = (".sldprt", ".sldasm")


class Kontrol(NamedTuple):
    ad: str
    beklenen: object
    olculen: object
    tol: float
    gecti: bool
    not_: str = ""


# ------------------------------------------------------------------ saf mantik
def kontrol(ad, beklenen, olculen, tol=TOL_MM, not_=""):
    """Sayisal kontrol. beklenen ya da olculen None ise FAIL (satir yine de basilir)."""
    gecti = beklenen is not None and olculen is not None and abs(olculen - beklenen) <= tol
    return Kontrol(ad, beklenen, olculen, tol, gecti, not_)


def durum_kontrolu(ad, tamam, not_=""):
    return Kontrol(ad, "tam", "tam" if tamam else "yok", 0.0, bool(tamam), not_)


def ozet_sayi(kontroller):
    return sum(1 for k in kontroller if k.gecti), len(kontroller)


def bicim(deger):
    if deger is None:
        return "yok"
    return f"{deger:.4g}" if isinstance(deger, float) else str(deger)


def satir(k):
    sonuc = "PASS" if k.gecti else "FAIL"
    son = f"  [{k.not_}]" if k.not_ else ""
    return f"{sonuc}  {k.ad:<38} beklenen={bicim(k.beklenen):<10} olculen={bicim(k.olculen):<10} tol={k.tol}{son}"


def tarih_oku(metin, bugun=None):
    """--tarih degeri (None = bugun); gecersiz bicim ValueError."""
    if metin is None:
        return bugun or datetime.date.today()
    return datetime.date.fromisoformat(metin)


# ------------------------------------------------------------------ govde okuma (COM nesnesi, duck-typed)
def kutu_mm(govde):
    return [v / M.MM for v in M.ara(govde, "GetBodyBox")]


def boyut_mm(govde):
    k = kutu_mm(govde)
    return tuple(k[i + 3] - k[i] for i in range(3))


def cap_yaricaplari(govde):
    """Silindir yuzlerinin yaricaplari + torus kucuk yaricaplari (mm); dairesel yuz yoksa bos liste."""
    r = []
    for yuz in M.ara(govde, "GetFaces") or ():
        yz = yuz.GetSurface
        if yz is None:
            continue
        if yz.IsCylinder:
            r.append(yz.CylinderParams[6] / M.MM)
        elif yz.IsTorus:
            r.append(yz.TorusParams[7] / M.MM)
    return r


def cap_kontrolu(ad, govde, beklenen, tol=TOL_MM):
    """En kucuk dairesel kesit capi (= 2 x en kucuk yaricap)."""
    r = cap_yaricaplari(govde) if govde is not None else []
    if not r:
        return kontrol(ad, beklenen, None, tol, "dairesel yuz bulunamadi")
    return kontrol(ad, beklenen, 2 * min(r), tol)


def ic_yaricap_kontrolu(ad, govde, beklenen, tol=TOL_MM):
    r = cap_yaricaplari(govde) if govde is not None else []
    if not r:
        return kontrol(ad, beklenen, None, tol, "silindir yuz bulunamadi")
    return kontrol(ad, beklenen, min(r), tol)


def eksen_kontrolleri(onek, govde, beklenen_xyz, tol=TOL_MM, not_=""):
    """beklenen_xyz'de None olan eksen atlanir (satir ayrilmaz); govde None ise ayrilan satirlar FAIL."""
    boy = boyut_mm(govde) if govde is not None else (None, None, None)
    return [kontrol(f"{onek} {EKSENLER[i]}", b, boy[i], tol, not_)
            for i, b in enumerate(beklenen_xyz) if b is not None]


def bul(eslesmis, ad):
    """Tum dosyalarda esleme adi 'ad' olan (govde, kayit) listesi."""
    return [(g, k) for liste in eslesmis.values() for g, k, _ in liste if k["ad"] == ad]


def tek_govde(eslesmis, ad):
    """(govde, kayit) -- tam bir tane yoksa (None, None)."""
    b = bul(eslesmis, ad)
    return b[0] if len(b) == 1 else (None, None)


def beklenen_degerler():
    """params.py'den turetilen beklenen olculer (mm)."""
    return dict(
        taban_z=P.TABAN_T, kiris_y=P.KIRIS_G, tel_d=P.TEL_D,
        esp=(P.ESP_PLAKA[0], P.ESP_PLAKA[1], P.ESP_PLAKA[2] + P.ESP_AYAK_H),
        xh_plaka=(P.XH_L + 2 * P.XH_PAY_X, P.XH_G + 2 * P.XH_PAY_Y, P.XH_PLAKA_T + P.XH_DAYANAK_H),
        xh_kart=(P.XH_L, P.XH_G),
        bilezik=(P.ARA_BILEZIK_D_DIS, P.ARA_BILEZIK, P.ARA_BILEZIK_D_DIS), bilezik_ic_r=P.ARA_BILEZIK_D_IC / 2,
        kule_x=2 * P.KULE_TABAN_YARI, kule_y=P.KULE_Y_IC + P.KULE_T - P.FLANS_Y0)


def duzlem_konumlari(govde, eksen):
    """Govdenin eksen normalli (0 = x, 1 = y) duzlem yuzlerinin o eksendeki konumlari (mm, benzersiz, 0.01 yuvarlak)."""
    konumlar = set()
    for yuz in M.ara(govde, "GetFaces") or ():
        yz = yuz.GetSurface
        if yz is not None and yz.IsPlane:
            pp = yz.PlaneParams
            if abs(abs(pp[eksen]) - 1.0) < 1e-6:
                konumlar.add(round(pp[3 + eksen] / M.MM, 2))
    return konumlar


def x_duzlemleri(govde):
    return duzlem_konumlari(govde, 0)


def limit_sutun_kontrolleri(eslesmis):
    """Limit ayagi sutunu: x = LIMIT_POST_X -/+ LIMIT_POST_HW duzlemleri SolidWorks govdesinde var mi (hw 5 -> 4)."""
    g, _ = tek_govde(eslesmis, "limit_ayagi_arti")
    x = x_duzlemleri(g) if g is not None else set()
    y = duzlem_konumlari(g, 1) if g is not None else set()
    beklenen = [("x", P.LIMIT_POST_X - P.LIMIT_POST_HW, x), ("x", P.LIMIT_POST_X + P.LIMIT_POST_HW, x),
                ("y", P.LIMIT_POST_Y0, y), ("y", P.LIMIT_POST_Y1, y)]
    return [kontrol(f"limit sutunu yan yuzu {eksen} = {deger:g}", deger,
                    next((v for v in konumlar if abs(v - deger) < 0.05), None))
            for eksen, deger, konumlar in beklenen]


def limit_kopru_kontrolleri(eslesmis):
    """Limit koprusu (-y sutun, +x uc): bbox ve sutun yan yuzleri params'tan (LIMIT_KOPRU_*)."""
    g, _ = tek_govde(eslesmis, "limit_koprusu")
    k = kutu_mm(g) if g is not None else None
    x = duzlem_konumlari(g, 0) if g is not None else set()
    y = duzlem_konumlari(g, 1) if g is not None else set()
    sonuc = [kontrol("limit koprusu bbox x max", P.LIMIT_KOPRU_AYAK_X1, k[3] if k else None),
             kontrol("limit koprusu bbox y min", P.LIMIT_KOPRU_KOL_Y0, k[1] if k else None),
             kontrol("limit koprusu bbox y max", P.LIMIT_KOPRU_AYAK_Y1, k[4] if k else None)]
    for eksen, deger, konumlar in (("x", P.LIMIT_KOPRU_X0, x), ("x", P.LIMIT_KOPRU_X0 + P.LIMIT_KOPRU_W, x),
                                   ("y", P.LIMIT_KOPRU_Y0, y), ("y", P.LIMIT_KOPRU_Y1, y)):
        sonuc.append(kontrol(f"limit koprusu sutun yuzu {eksen} = {deger:g}", deger,
                             next((v for v in konumlar if abs(v - deger) < 0.05), None)))
    return sonuc


def kule_z_referans(kayit):
    """Kule yuksekligi params'ta tek sabit degil (boss capi parcalar/mentese.py'de literal 18.0);
    referans: CadQuery bbox z boyu (esleme kaydi)."""
    return None if kayit is None else kayit["bbox"][5] - kayit["bbox"][2]


def kule_kontrolleri(eslesmis, b):
    sonuc = []
    for ad in ("mentese_kule_arti", "mentese_kule_eksi"):
        g, kayit = tek_govde(eslesmis, ad)
        sonuc += eksen_kontrolleri(ad, g, (b["kule_x"], b["kule_y"], None))
        z = kule_z_referans(kayit)
        boy = boyut_mm(g) if g is not None else (None,) * 3
        sonuc.append(kontrol(f"{ad} z", z, boy[2], TOL_MM, "referans: CadQuery bbox (params'ta yok)"))
    return sonuc


def bilezik_kontrolleri(eslesmis, b):
    sonuc = []
    for ad in ("ara_bilezik_arti", "ara_bilezik_eksi"):
        g, _ = tek_govde(eslesmis, ad)
        sonuc += eksen_kontrolleri(ad, g, b["bilezik"])
        sonuc.append(ic_yaricap_kontrolu(f"{ad} ic yaricap", g, b["bilezik_ic_r"]))
    return sonuc


def kablo_kanal_kontrolleri(eslesmis):
    """Kablo kanali parcalari (dikme, on oluk, gromet, ayak, kiris klipsi): bbox olculeri params'tan."""
    dikme = (P.DIKME_PLAKA_X[1] - P.DIKME_PLAKA_X[0], P.DIKME_PLAKA_Y[1] - P.DIKME_PLAKA_Y[0], P.DIKME_H)
    oluk_y = P.ON_OLUK_Y[1] - P.ON_OLUK_Y[0]
    beklenen = (("kablo_dikme", dikme), ("kablo_ayak_1", P.TAB_AYAK),
                ("kablo_kanali_a", (None, oluk_y, P.ON_OLUK_H)), ("kablo_kanali_b", (None, oluk_y, P.ON_OLUK_H)),
                ("kablo_gromet_g1", (P.GROMET_FLANS[0], P.GROMET_FLANS[0], None)),
                ("kablo_klips_a_1", (P.KABLO_KLIPS_U, None, P.KABLO_KLIPS_A_W[1] - P.KABLO_KLIPS_A_W[0])),
                ("kablo_klips_b_1", (P.KABLO_KLIPS_U, None, P.KABLO_KLIPS_B_W[1] - P.KABLO_KLIPS_B_W[0])))
    sonuc = []
    for ad, xyz in beklenen:
        sonuc += eksen_kontrolleri(ad, tek_govde(eslesmis, ad)[0], xyz)
    return sonuc


def parca_kontrolleri(eslesmis, hatalar):
    """eslesmis: {dosya: [(govde, kayit, d)]}; hatalar: {dosya: mesaj}. Satir sayisi veriden bagimsiz sabit."""
    b = beklenen_degerler()
    sonuc = [durum_kontrolu(f"esleme {d}", d in eslesmis and d not in hatalar, hatalar.get(d, ""))
             for d in OLCULEN_DOSYALAR]
    g, _ = tek_govde(eslesmis, "taban")
    sonuc.append(kontrol("taban z araligi", b["taban_z"], boyut_mm(g)[2] if g is not None else None))
    g, _ = tek_govde(eslesmis, "kiris")
    sonuc.append(kontrol("kiris kesit genisligi (y)", b["kiris_y"], boyut_mm(g)[1] if g is not None else None))
    g, _ = tek_govde(eslesmis, TEL_ADI)
    sonuc.append(cap_kontrolu("tel en kucuk kesit capi", g, b["tel_d"]))
    for ad, beklenen in (("esp32_plaka", b["esp"]), ("xh_plaka", b["xh_plaka"]),
                         ("xh_m401_kart", b["xh_kart"] + (None,))):
        sonuc += eksen_kontrolleri(ad, tek_govde(eslesmis, ad)[0], beklenen)
    sonuc += bilezik_kontrolleri(eslesmis, b)
    sonuc += kule_kontrolleri(eslesmis, b)
    sonuc += limit_sutun_kontrolleri(eslesmis)
    sonuc += limit_kopru_kontrolleri(eslesmis)
    sayi = sum(len(bul(eslesmis, ad)) for ad in KABLO_TUTUCULAR)
    sonuc.append(kontrol("kablo tutucu govde sayisi (4 isim)", len(KABLO_TUTUCULAR), sayi, 0))
    sonuc += kablo_kanal_kontrolleri(eslesmis)
    return sonuc


HACIM_ORAN_TOL = 0.002    # SolidWorks gövde hacmi / CadQuery hacmi (STEP gidis-donus)


def hacim_kontrolleri(eslesmis):
    """Her eslesen govdenin SolidWorks hacmi (IBody2.GetMassProperties, m3 -> mm3) CadQuery hacmine esit mi.
    Tek ozet satiri: en kotu oran ve govde adi."""
    en_kotu, ad_kotu, sayi = 0.0, "", 0
    for liste in eslesmis.values():
        for g, k, _ in liste:
            if "hacim" not in k or k["hacim"] <= 0:
                continue
            sw_hacim = M.ara(g, "GetMassProperties", 1.0)[3] * 1e9
            sapma = abs(sw_hacim / k["hacim"] - 1.0)
            sayi += 1
            if sapma > en_kotu:
                en_kotu, ad_kotu = sapma, k["ad"]
    return [kontrol(f"govde hacmi SolidWorks/CadQuery ({sayi} govde, en kotu: {ad_kotu or '-'})", 0.0, en_kotu, HACIM_ORAN_TOL)]


def govde_sayisi_kontrolleri(esleme):
    """Esleme JSON'undan (dosya -> kayit listesi) govde sayisi; JSON'da dosya yoksa olculen yok."""
    return [kontrol(f"govde sayisi {d}", n, len(esleme[d]) if d in esleme else None, 0)
            for d, n in BEKLENEN_GOVDE_SAYISI.items()]


# ------------------------------------------------------------------ dosya tarihleri (COM'suz)
def dosya_listesi(kok=None):
    """Bilinen 6 SLDPRT + montaj + kok/kablo altindaki SLDPRT/SLDASM (uzanti buyuk/kucuk harf fark etmez)."""
    kok = kok or M.DST
    bilinen = [os.path.join(kok, ad + ".sldprt") for ad in M.PARCALAR] + [os.path.join(kok, "hareketli_montaj.sldasm")]
    sonuc = list(bilinen)
    bilinen_norm = {os.path.normcase(p) for p in bilinen}
    for dizin, _, dosyalar in os.walk(kok):
        for f in sorted(dosyalar):
            yol = os.path.join(dizin, f)
            if f.lower().endswith(UZANTILAR) and os.path.normcase(yol) not in bilinen_norm:
                sonuc.append(yol)
    return sonuc


def tarih_kontrolleri(yollar, tarih, kok=None):
    kok = kok or M.DST
    sonuc = []
    for yol in (y for y in yollar if not os.path.basename(y).startswith("~$")):   # SolidWorks kilit dosyalari sayilmaz
        ad = "mtime " + os.path.relpath(yol, kok)
        if not os.path.exists(yol):
            sonuc.append(Kontrol(ad, str(tarih), None, 0.0, False, "dosya yok"))
            continue
        gun = datetime.date.fromtimestamp(os.path.getmtime(yol))
        sonuc.append(Kontrol(ad, str(tarih), str(gun), 0.0, gun == tarih))
    return sonuc


# ------------------------------------------------------------------ COM
def _yol_norm(yol):
    return os.path.normcase(os.path.normpath(yol))


def acik_yollar(sw):
    return {_yol_norm(M.ara(d, "GetPathName")) for d in M.belgeler(sw)}


def parcalari_esle(sw, esleme):
    """OLCULEN_DOSYALAR icin SLDPRT'yi acip govde_esle yapar. Doner: (eslesmis, hatalar). Biz actiysak kapatir."""
    onceden = acik_yollar(sw)
    eslesmis, hatalar, actiklarimiz = {}, {}, []
    try:
        for ad in OLCULEN_DOSYALAR:
            yol = os.path.join(M.DST, ad + ".sldprt")
            try:
                if ad not in esleme:
                    raise RuntimeError("gorunum_esleme.json'da yok")
                doc = M.parca_ac(sw, yol)
                if _yol_norm(yol) not in onceden:
                    actiklarimiz.append(yol)
                eslesmis[ad] = M.govde_esle(doc, esleme[ad])
            except RuntimeError as e:
                hatalar[ad] = str(e)
    finally:
        for yol in actiklarimiz:
            sw.CloseDoc(yol)
    return eslesmis, hatalar


def acik_montaj_bul(sw):
    """Montaj belgesini yol ile bulur (ActivateDoc3 cagirmaz); yoksa None."""
    hedef = _yol_norm(M.ASM_YOL)
    return next((d for d in M.belgeler(sw) if _yol_norm(M.ara(d, "GetPathName")) == hedef), None)


def bilesen_kontrolu(sw):
    import solidworks_kablo as K
    asm = acik_montaj_bul(sw)
    if asm is None:
        return kontrol("montaj bilesen sayisi", None, None, 0, "hareketli_montaj.sldasm acik degil")
    try:
        beklenen = K.beklenen_bilesen_sayisi(len(K.kablo_oku()), len(M.PARCALAR))
    except FileNotFoundError as e:
        return kontrol("montaj bilesen sayisi", None, K.bilesen_sayisi(asm), 0, f"kablo listesi yok: {e.filename}")
    return kontrol("montaj bilesen sayisi", beklenen, K.bilesen_sayisi(asm), 0)


# ------------------------------------------------------------------ giris
def tum_kontroller(sw, asm_iste, tarih):
    esleme = M.esleme_oku()
    eslesmis, hatalar = parcalari_esle(sw, esleme)
    ks = parca_kontrolleri(eslesmis, hatalar) + govde_sayisi_kontrolleri(esleme) + hacim_kontrolleri(eslesmis)
    if asm_iste:
        ks.append(bilesen_kontrolu(sw))
        ks += tarih_kontrolleri(dosya_listesi(), tarih)
    return ks


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    try:
        tarih = tarih_oku(M.arg_deger("--tarih", argv))
    except ValueError:
        print("HATA: --tarih YYYY-MM-DD bicimli olmali")
        return 2
    ks = tum_kontroller(M.baglan(), "--asm" in argv, tarih)
    for k in ks:
        print(satir(k))
    gecen, toplam = ozet_sayi(ks)
    print(f"{gecen}/{toplam} PASS")
    return 0 if gecen == toplam else 1


if __name__ == "__main__":
    sys.exit(main())
