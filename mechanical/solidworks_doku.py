"""SolidWorks render malzemesi (p2m dokusu) uygulama + teshis. solidworks_montaj.py'den cagrilir.

Teshis (SW 2026 / 34.2.1): GetRenderMaterialsCount2(DisplayStateOption, ...) ilk argumani swThisDisplayState = 1
olmali; 0 gecersiz secenektir ve HER ZAMAN 0 dondurur. Eski kontrol 0 ile okudugu icin dokular uygulanmis olsa
da "sayac = 0" gorunuyordu (kok neden bu olcum hatasi; eski parcalarda p2m'ler gercekten vardi). Ek bulgular:
(1) `wood/...` ve `organic/wood/...` yollarinin ikisi de mevcut; organic/ onekli yol kullanilir; (2) RealView
geri okunmuyordu (bu makinede acilamiyor, bkz. onizleme); (3) govde.MaterialPropertyValues2'ye duz Python
tuple'i verilirse COM diziyi bozuk gecirir, VARIANT(VT_ARRAY | VT_R8) gerekir (latent hata: p2m yollari hep
cozuldugu icin tetiklenmemisti); (4) DeleteRenderMaterial True dondurur ama etkisizdir; ayni govdeye yeni
malzeme atamak eskisini DEGISTIRIR (ust uste binmez); (5) color.p2m + MaterialPropertyValues2 duz RGB verir.
"""

import os
import shutil
import tempfile

import pythoncom
from win32com.client import VARIANT

import solidworks_montaj as M

BU_DISPLAY_STATE = 1  # swThisDisplayState
RENK_P2M = "color.p2m"
SAHNE_DOSYASI = "Soft Box Warm and Cool.p2s"

# gorsel_montaj.py renk anahtari -> SolidWorks kutuphanesi (data/graphics/Materials altinda .p2m)
P2M = {
    "kiris": "organic/wood/pine/unfinished pine 2d.p2m",
    "mdf": "organic/wood/birch/unfinished birch 2d.p2m",
    "celik": "metal/steel/satin finish stainless steel.p2m",
    "tel": "metal/nickel/satin finish nickel.p2m",
    "pirinc": "metal/brass/polished brass.p2m",
    "pla_beyaz": "plastic/low gloss/white low gloss plastic.p2m",
    "pla_gri": "plastic/low gloss/light grey low gloss plastic.p2m",
    "petg_koyu": "plastic/satin finish/dark grey satin finish plastic.p2m",
    "servo": "plastic/satin finish/black satin finish plastic.p2m",
    "boynuz": "plastic/satin finish/white satin finish plastic.p2m",
    "tpu": "rubber/matte/matte rubber.p2m",
    "pcb_yesil": "plastic/high gloss/green high gloss plastic.p2m",
    "pcb_mavi": "plastic/high gloss/blue high gloss plastic.p2m",
    "siyah": "plastic/low gloss/black low gloss plastic.p2m",
    "metal_kutu": "metal/steel/satin finish stainless steel.p2m",
    "breadboard": "plastic/satin finish/cream satin finish plastic.p2m",
    "klemens": "plastic/satin finish/blue satin finish plastic.p2m",
    "kondansator": "plastic/high gloss/black high gloss plastic.p2m",
}
# parca adina gore ozel: bilye ve rulmanlar cilali celik
P2M_AD = {"bilye": "metal/steel/polished steel.p2m", "rulman_623ZZ_1": "metal/steel/polished steel.p2m",
          "rulman_623ZZ_2": "metal/steel/polished steel.p2m"}


# ------------------------------------------------------------------ saf mantik
def parca_p2m(ad, renk):
    """Parca adi + renk anahtari -> kutuphane goreli p2m yolu (bilinmeyen renk KeyError)."""
    return P2M_AD.get(ad) or P2M[renk]


def gerekli_p2m(ekstra=()):
    """Kodun kullanabilecegi tum p2m goreli yollari (sirali, tekil); renk-tabanli color.p2m dahil."""
    return sorted({*P2M.values(), *P2M_AD.values(), RENK_P2M, *ekstra})


def p2m_yolu(dizin, goreli):
    return os.path.join(dizin, *goreli.split("/"))


def p2m_eksikleri(dizin, goreliler, var_mi=os.path.exists):
    return [g for g in goreliler if not var_mi(p2m_yolu(dizin, g))]


def p2m_dogrula(dizin, goreliler, var_mi=os.path.exists):
    """Eksik p2m varsa HATA (sessiz renk yedegi yok); hepsini listeler."""
    eksik = p2m_eksikleri(dizin, goreliler, var_mi)
    if eksik:
        raise RuntimeError(f"p2m bulunamadi ({dizin}): " + "; ".join(eksik))


def _materials(kok):
    return os.path.join(kok, "data", "graphics", "Materials")


def malzeme_dizini(sw_kok, ortam=None, arg=None):
    """Oncelik: arguman (--malzeme-dizini=) > SW_MALZEME_DIZINI ortam degiskeni > SolidWorks kurulum koku.
    Sabit surucu yedegi YOK; bulunamazsa hata."""
    ortam = os.environ if ortam is None else ortam
    if arg is not None and not os.path.isdir(arg):
        raise RuntimeError(f"--malzeme-dizini dizin degil: {arg}")
    adaylar = [arg, ortam.get("SW_MALZEME_DIZINI"), _materials(sw_kok) if sw_kok else None]
    for d in adaylar:
        if d and os.path.isdir(d):
            return d
    raise RuntimeError(f"malzeme kutuphanesi bulunamadi (denenen: {[a for a in adaylar if a]})")


def sahne_yolu(sw_kok, dosya=SAHNE_DOSYASI):
    return os.path.join(sw_kok, "data", "graphics", "Scenes", "Studio", dosya)


# ------------------------------------------------------------------ COM: render malzemesi
def bos():
    return VARIANT(pythoncom.VT_VARIANT, None)


def render_malzemeleri(ext):
    return list(ext.GetRenderMaterials2(BU_DISPLAY_STATE, bos()) or ())


def atanan_govde_sayisi(ext):
    return sum(m.GetEntitiesCount for m in render_malzemeleri(ext))


def rgb_dizisi(rgb, parlaklik=0.5, saydamlik=0.0):
    """MaterialPropertyValues2 dizisi: R G B ambient diffuse specular shininess transparency emission."""
    r, g, b = rgb
    return VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_R8,
                   (float(r), float(g), float(b), 1.0, 1.0, parlaklik, 0.3, saydamlik, 0.0))


def p2m_ata(ext, yol, govdeler):
    """Govdelere p2m render malzemesi atar; her COM donusunu denetler (hata = RuntimeError)."""
    rm = ext.CreateRenderMaterial(yol)
    if rm is None:
        raise RuntimeError(f"CreateRenderMaterial None: {yol}")
    for g in govdeler:
        if not rm.AddEntity(g):
            raise RuntimeError(f"AddEntity False: {yol}")
    if not ext.AddRenderMaterial(rm, M.i4()):
        raise RuntimeError(f"AddRenderMaterial False: {yol}")


def renk_ata(ext, dizin, govdeler, rgb):
    """Duz RGB: color.p2m taban render malzemesi + MaterialPropertyValues2 (renk p2m'in PrimaryColor'una yansir).
    Geri okur; sapma > 0.01 ise hata."""
    p2m_ata(ext, p2m_yolu(dizin, RENK_P2M), govdeler)
    for g in govdeler:
        g.MaterialPropertyValues2 = rgb_dizisi(rgb)
        oku = g.MaterialPropertyValues2
        if max(abs(oku[i] - rgb[i]) for i in range(3)) > 0.01:
            raise RuntimeError(f"renk geri okuma uyusmadi: {tuple(oku[:3])} != {tuple(rgb)}")


def parca_rapor(ext, beklenen_govde):
    """Belgenin render malzemesi durumu: sayac(opt=1), atanan govde toplami, dosya adlari."""
    ms = render_malzemeleri(ext)
    return dict(sayac=ext.GetRenderMaterialsCount2(BU_DISPLAY_STATE, bos()),
                atanan=sum(m.GetEntitiesCount for m in ms), beklenen=beklenen_govde,
                dosyalar=sorted({os.path.basename(m.FileName) for m in ms}))


# ------------------------------------------------------------------ parca belgelerine uygulama
def _gruplarla(doc, kayitlar):
    """govde_esle sonucunu p2m goreli yoluna gore gruplar: {goreli: [govde, ...]}."""
    gruplar = {}
    for govde, k, _ in M.govde_esle(doc, kayitlar):
        gruplar.setdefault(parca_p2m(k["ad"], k["renk"]), []).append(govde)
    return gruplar


def parca_uygula(doc, kayitlar, dizin):
    """Tek parca belgesine kutuphane dokusu uygular. Doner: parca_rapor sozlugu (+ 'p2m_govde')."""
    ext = doc.Extension
    gruplar = _gruplarla(doc, kayitlar)
    for goreli, govdeler in gruplar.items():
        p2m_ata(ext, p2m_yolu(dizin, goreli), govdeler)
    doc.ForceRebuild3(False)
    rapor = parca_rapor(ext, sum(len(v) for v in gruplar.values()))
    if rapor["atanan"] != rapor["beklenen"]:
        raise RuntimeError(f"{doc.GetTitle}: atanan govde {rapor['atanan']} != beklenen {rapor['beklenen']}")
    return {**rapor, "p2m_govde": {g: len(v) for g, v in gruplar.items()}}


def gorunum_uygula(belgeler_, dizin, tablo, log_tam=False):
    """belgeler_: {ad: acik parca belgesi}; tablo: esleme JSON. Doner: {ad: rapor}. Tum p2m yollari once
    dogrulanir; herhangi bir atama basarisizsa hata (sessiz yedek yok)."""
    p2m_dogrula(dizin, gerekli_p2m())
    sonuc, toplam = {}, {}
    for ad, doc in belgeler_.items():
        r = parca_uygula(doc, tablo[ad], dizin)
        sonuc[ad] = r
        M.log(f"  {ad}: GetRenderMaterialsCount2(1) = {r['sayac']}, atanan govde {r['atanan']}/{r['beklenen']}")
        for g, n in r["p2m_govde"].items():
            toplam[g] = toplam.get(g, 0) + n
    if log_tam:
        for g, n in sorted(toplam.items()):
            M.log(f"    {n:3d} govde: {g}")
    M.log(f"gorunum: {sum(toplam.values())} govde p2m dokusu, 0 govde duz renk (parcalar)")
    return sonuc


# ------------------------------------------------------------------ teshis (--teshis-doku)
def _okunur_ac(sw, yol):
    e, w = M.i4(), M.i4()
    d = sw.OpenDoc6(yol, 1, 3, "", e, w)  # SLDPRT, silent | read-only
    if d is None:
        raise RuntimeError(f"acilamadi: {yol} (hata {e.value})")
    return d


def teshis_parca(sw, yol):
    """Salt-okunur: opt=0 (eski, hatali) ve opt=1 (dogru) sayaclari + malzeme dosyalari/govde sayisi."""
    d = _okunur_ac(sw, yol)
    try:
        ext = d.Extension
        c0 = ext.GetRenderMaterialsCount2(0, bos())
        r = parca_rapor(ext, len(list(d.GetBodies2(0, False))))
        M.log(f"  {os.path.basename(yol)}: count2(opt=0)={c0}  count2(opt=1)={r['sayac']}  "
              f"atanan/govde={r['atanan']}/{r['beklenen']}  {r['dosyalar']}")
        return c0, r
    finally:
        d = None
        sw.CloseDoc(yol)


def teshis_canli(sw, dizin, kaynak):
    """Gecici kopyada tek parca + tek govde: CreateRenderMaterial/AddEntity/AddRenderMaterial donusleri."""
    gecici = tempfile.mkdtemp(prefix="sw_teshis_")
    kopya = os.path.join(gecici, "teshis.sldprt")
    shutil.copy2(kaynak, kopya)
    d = _okunur_ac(sw, kopya)
    try:
        ext = d.Extension
        govde = list(d.GetBodies2(0, False))[0]
        yol = p2m_yolu(dizin, "plastic/satin finish/red satin finish plastic.p2m")
        rm = ext.CreateRenderMaterial(yol)
        M.log(f"  CreateRenderMaterial -> {'None' if rm is None else 'nesne'}")
        M.log(f"  AddEntity -> {rm.AddEntity(govde)}  (entity sayisi {rm.GetEntitiesCount})")
        M.log(f"  AddRenderMaterial -> {ext.AddRenderMaterial(rm, M.i4())}")
        M.log(f"  sonra: count2(opt=0)={ext.GetRenderMaterialsCount2(0, bos())} "
              f"count2(opt=1)={ext.GetRenderMaterialsCount2(BU_DISPLAY_STATE, bos())}")
        rm = None
    finally:
        d = None
        sw.CloseDoc(kopya)
        shutil.rmtree(gecici, ignore_errors=True)


def son_yedek_klasoru():
    ust = os.path.dirname(M.DST)
    yedekler = sorted(d for d in os.listdir(ust) if d.startswith("solidworks_yedek_"))
    return os.path.join(ust, yedekler[-1]) if yedekler else None


def teshis(sw, dizin):
    """Yedek klasorundeki parcalari gecici kopyalarla (ayni ad acik belgeyle cakismasin) salt-okunur inceler."""
    kaynak = son_yedek_klasoru()
    if not kaynak:
        raise RuntimeError("yedek klasoru yok; solidworks_yedek_* gerekli (teshis salt-okunur calisir)")
    M.log("--- teshis: kaynak", kaynak)
    gecici = tempfile.mkdtemp(prefix="sw_teshis_")
    try:
        sonuclar = []
        for ad in M.PARCALAR:
            kopya = os.path.join(gecici, "teshis_" + ad + ".sldprt")
            shutil.copy2(os.path.join(kaynak, ad + ".SLDPRT"), kopya)
            sonuclar.append(teshis_parca(sw, kopya))
        M.log("--- canli deneme (gecici kopya, kaydedilmez)")
        teshis_canli(sw, dizin, os.path.join(kaynak, M.PARCALAR[2] + ".SLDPRT"))
    finally:
        shutil.rmtree(gecici, ignore_errors=True)
    return sonuclar
