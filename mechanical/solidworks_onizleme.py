"""SolidWorks montaj onizlemesi: RealView + Studio sahnesi, 4 aci, yuksek cozunurluklu PNG, piksel analizi.

Cikti: out/gorsel/solidworks/onizleme/*.png (repo disi). SaveBMP -> Pillow ile PNG; bir kademe basarisizsa
(hata / bos / yanlis boyut) bir alt cozunurluge dusulur (7680 -> 3840 -> 1920).
"""

import os

import numpy as np
import pythoncom
from PIL import Image

import solidworks_doku as D
import solidworks_montaj as M

ONIZLEME = os.path.join(M.DST, "onizleme")
KADEMELER = [(7680, 4320), (3840, 2160), (1920, 1080)]
TEK_RENK_STD = 1.0
HUE_ARALIKLARI = {  # (alt, ust) derece; turuncu icin doygunluk esigi daha yuksek (ahsapla karismasin)
    "kirmizi": None, "turuncu": (15, 42), "sari": (42, 75), "yesil": (75, 170), "mavi": (190, 255),
    "mor": (255, 330),
}
MIN_DOYGUNLUK = 0.55
TURUNCU_DOYGUNLUK = 0.8
MIN_PARLAKLIK = 0.2
SIYAH_PARLAKLIK = 0.12
# yakin plan kutusu (model, mm): servo + ESP + kondansator
KABLO_RENKLERI = ("kirmizi", "turuncu", "sari", "yesil", "mavi", "mor", "siyah")
MIN_RENK_PIKSEL = 500
YAKIN_KUTU_MM = (50.0, -50.0, 0.0, 265.0, 75.0, 50.0)


# ------------------------------------------------------------------ saf mantik (numpy)
def cozunurluk_kademeleri(en_fazla_genislik, kademeler=KADEMELER):
    return [k for k in kademeler if k[0] <= en_fazla_genislik]


def _hsv(arr):
    """uint8 (H, W, 3) -> h (derece), s, v (0..1)."""
    a = arr.astype(np.float64) / 255.0
    mx, mn = a.max(axis=-1), a.min(axis=-1)
    d = mx - mn
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    guvenli = np.where(d == 0, 1.0, d)
    h = np.where(mx == r, ((g - b) / guvenli) % 6,
                 np.where(mx == g, (b - r) / guvenli + 2, (r - g) / guvenli + 4)) * 60.0
    h = np.where(d == 0, 0.0, h)
    s = np.where(mx == 0, 0.0, d / np.where(mx == 0, 1.0, mx))
    return h, s, mx


def hue_kutulari(arr):
    """Piksel sayilari: siyah (dusuk parlaklik) ve doygun renkler (kirmizi, turuncu, sari, yesil, mavi, mor)."""
    h, s, v = _hsv(arr)
    sayim = {"siyah": int((v < SIYAH_PARLAKLIK).sum())}
    renkli = (v >= MIN_PARLAKLIK) & (s >= MIN_DOYGUNLUK)
    for ad, aralik in HUE_ARALIKLARI.items():
        if aralik is None:
            m = (h < 15) | (h >= 345)
        else:
            m = (h >= aralik[0]) & (h < aralik[1])
        if ad == "turuncu":
            m = m & (s >= TURUNCU_DOYGUNLUK)
        sayim[ad] = int((renkli & m).sum())
    return sayim


def piksel_analizi(arr):
    std = float(arr.astype(np.float64).std())
    return {"boyut": (arr.shape[1], arr.shape[0]), "std": std, "tek_renk": std < TEK_RENK_STD,
            "hue": hue_kutulari(arr)}


def _kutu_ort(a, k):
    pad = k // 2
    p = np.pad(a, pad, mode="edge")
    c = p.cumsum(axis=0).cumsum(axis=1)
    c = np.pad(c, ((1, 0), (1, 0)))
    return (c[k:, k:] - c[:-k, k:] - c[k:, :-k] + c[:-k, :-k]) / (k * k)


def yerel_varyans(arr, maske=None, pencere=5):
    """Yuksek frekans (doku) olcusu: gri goruntunun kutu-bulaniklastirmadan farkinin ortalama karesi.
    Duz renk / yumusak gradyan ~ 0, ahsap damari / gurultu buyuk. maske (bool H x W) verilirse yalniz o piksellerde."""
    gri = arr.astype(np.float64).mean(axis=-1)
    fark = gri - _kutu_ort(gri, pencere)
    if maske is not None:
        return float((fark[maske] ** 2).mean()) if maske.any() else 0.0
    return float((fark ** 2).mean())


def ahsap_maskesi(arr):
    h, s, v = _hsv(arr)
    return (h >= 18) & (h <= 48) & (s >= 0.25) & (s <= 0.75) & (v >= 0.35)


def icerik_kutusu(arr, esik=6.0):
    """Yumusak gradyan zeminde modelin piksel sinir kutusu (x0, y0, x1, y1) (+-1 px); kenar (gradyan) tabanli.
    Zeminden baska bir sey yoksa None."""
    gri = arr.astype(np.float64).mean(axis=-1)
    kenar = np.zeros(gri.shape, dtype=bool)
    gx, gy = np.abs(np.diff(gri, axis=1)) > esik, np.abs(np.diff(gri, axis=0)) > esik
    kenar[:, :-1] |= gx
    kenar[:, 1:] |= gx
    kenar[:-1, :] |= gy
    kenar[1:, :] |= gy
    ys, xs = np.where(kenar)
    if xs.size == 0:
        return None
    return int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())


def kadraj_duzeltmesi(kutu, boyut, oran=0.9):
    """Model kutusunu goruntu merkezine tasimak (dx, dy piksel) ve kareyi `oran` dolduracak yakinlastirma carpani."""
    x0, y0, x1, y1 = kutu
    w, h = boyut
    faktor = min(oran * w / max(x1 - x0, 1), oran * h / max(y1 - y0, 1))
    return faktor, w / 2 - (x0 + x1) / 2, h / 2 - (y0 + y1) / 2


def eksik_renkler(sayim, beklenen, esik):
    return [r for r in beklenen if sayim.get(r, 0) < esik]


def analiz_dosyasi(yol):
    arr = np.asarray(Image.open(yol).convert("RGB"))
    a = piksel_analizi(arr)
    maske = ahsap_maskesi(arr)
    a["ahsap_piksel"] = int(maske.sum())
    a["ahsap_yerel_varyans"] = yerel_varyans(arr, maske)
    a["genel_yerel_varyans"] = yerel_varyans(arr)
    return a


# ------------------------------------------------------------------ SolidWorks: sahne + gorunum
def realview_ac(asm):
    """RealView'i acar ve GERI OKUR (hata yutulmaz); desteklenmiyorsa False dondurur."""
    ext = asm.Extension
    try:
        ext.ViewDisplayRealView = True
    except pythoncom.com_error as e:
        M.log("  RealView ayarlama hatasi (setattr):", e)
        o = ext._oleobj_
        o.Invoke(o.GetIDsOfNames("ViewDisplayRealView"), 0, pythoncom.DISPATCH_PROPERTYPUT, 0, True)
    durum = bool(ext.ViewDisplayRealView)
    M.log("  RealView (geri okunan):", durum)
    return durum


def sahne_ekle(asm, yol):
    """Studio sahnesini ekler (varsa once mevcut sahneyi siler); InsertScene donusunu loglar."""
    if not os.path.exists(yol):
        raise RuntimeError("sahne dosyasi yok: " + yol)
    try:
        asm.Extension.DeleteScene()
    except pythoncom.com_error as e:
        M.log("  DeleteScene (once):", e)
    ok = bool(asm.Extension.InsertScene(yol))
    M.log(f"  InsertScene({os.path.basename(yol)}) -> {ok}")
    return ok


def gorunum_goster(sw, asm, sahne=True):
    """Golgeli + RealView + Studio sahnesi; Z-yukari izometrik ('*Bottom' + 35 derece egim / dondurme)."""
    M.ara(asm, "ViewDisplayShaded")
    sonuc = {"realview": realview_ac(asm)}
    if sahne:
        sonuc["sahne"] = sahne_ekle(asm, D.sahne_yolu(sw.GetExecutablePath))
    izometrik(asm)
    return sonuc


def izometrik(asm):
    asm.ShowNamedView2("*Bottom", 6)
    asm.ActiveView.RotateAboutCenter(0.0, -0.6)
    asm.ActiveView.RotateAboutCenter(0.6, 0.0)
    M.ara(asm, "ViewZoomtofit2")


def ust_gorunum(asm):
    asm.ShowNamedView2("*Front", 1)  # model Z-yukari: SW 'Front' Z eksenine bakar = ustten gorunum
    M.ara(asm, "ViewZoomtofit2")


def on_gorunum(asm):
    asm.ShowNamedView2("*Bottom", 6)
    M.ara(asm, "ViewZoomtofit2")


def yakin_gorunum(asm):
    izometrik(asm)
    x1, y1, z1, x2, y2, z2 = (v * M.MM for v in YAKIN_KUTU_MM)
    asm.ViewZoomTo2(x1, y1, z1, x2, y2, z2)


ACILAR = {"izometrik": izometrik, "ust": ust_gorunum, "on": on_gorunum, "yakin": yakin_gorunum}


# ------------------------------------------------------------------ disa aktarma
def _bmp_kaydet(asm, yol, w, h):
    if os.path.exists(yol):
        os.remove(yol)
    ok = bool(asm.SaveBMP(yol, w, h))
    return ok and os.path.exists(yol) and os.path.getsize(yol) > 0


def _png_yap(bmp, png, boyut):
    with Image.open(bmp) as im:
        rgb = im.convert("RGB")
    if rgb.size != boyut:
        raise RuntimeError(f"boyut uyusmuyor: {rgb.size} != {boyut}")
    if np.asarray(rgb).std() < TEK_RENK_STD:
        raise RuntimeError("goruntu bos / tek renk")
    rgb.save(png)


def disa_aktar(asm, ad, en_fazla_genislik=7680):
    """Mevcut gorunumu PNG'ye aktarir; kademeli geri dusme. Doner: (png yolu, (w, h))."""
    os.makedirs(ONIZLEME, exist_ok=True)
    png, bmp = os.path.join(ONIZLEME, ad + ".png"), os.path.join(ONIZLEME, ad + ".bmp")
    M.ara(asm, "GraphicsRedraw2")
    for w, h in cozunurluk_kademeleri(en_fazla_genislik):
        try:
            if not _bmp_kaydet(asm, bmp, w, h):
                M.log(f"  {ad}: SaveBMP {w}x{h} basarisiz, alt kademe")
                continue
            _png_yap(bmp, png, (w, h))
            return png, (w, h)
        except (RuntimeError, OSError, pythoncom.com_error) as e:
            M.log(f"  {ad}: {w}x{h} hata ({e!r}), alt kademe")
        finally:
            if os.path.exists(bmp):
                os.remove(bmp)
    raise RuntimeError(f"{ad}: hicbir cozunurluk basarili olmadi")


PROBE_GENISLIK = 960
PAN_ADIMI = 0.01   # TranslateBy kalibrasyon adimi (birim: SW gorunum birimi; piksele cevrimi olculur)
KADRAJ_ORANI = 0.85


def _probe(asm, boyut):
    """Dusuk cozunurluklu BMP -> modelin piksel sinir kutusu (zemin gradyaninda kenar tabanli)."""
    yol = os.path.join(ONIZLEME, "_probe.bmp")
    try:
        if not _bmp_kaydet(asm, yol, *boyut):
            raise RuntimeError("probe SaveBMP basarisiz")
        with Image.open(yol) as im:
            kutu = icerik_kutusu(np.asarray(im.convert("RGB")))
    finally:
        if os.path.exists(yol):
            os.remove(yol)
    if kutu is None:
        raise RuntimeError("probe: model bulunamadi")
    return kutu


def _merkez(kutu):
    return (kutu[0] + kutu[2]) / 2, (kutu[1] + kutu[3]) / 2


def _ortala(asm, boyut, oran):
    """Modeli goruntu merkezine tasir (TranslateBy; piksel/birim katsayisi bir kalibrasyon adimiyla olculur)."""
    k0 = _probe(asm, boyut)
    asm.ActiveView.TranslateBy(PAN_ADIMI, PAN_ADIMI)
    try:
        k1 = _probe(asm, boyut)
    finally:
        asm.ActiveView.TranslateBy(-PAN_ADIMI, -PAN_ADIMI)
    (x0, y0), (x1, y1) = _merkez(k0), _merkez(k1)
    kx, ky = (x1 - x0) / PAN_ADIMI, (y1 - y0) / PAN_ADIMI
    _, dx, dy = kadraj_duzeltmesi(k0, boyut, oran)
    asm.ActiveView.TranslateBy(dx / kx if abs(kx) > 1e-9 else 0.0, dy / ky if abs(ky) > 1e-9 else 0.0)


def kadraj_duzelt(asm, oran=KADRAJ_ORANI):
    """SaveBMP goruntusunde modeli ortalar ve kareyi `oran` doldurur (SW'nin zoom-fit'i FeatureManager panelini
    hesaba kattigindan model sola/saga kayiyor). Once ortala, yakinlastir, sonra tekrar ortala; sonucu loglar."""
    boyut = (PROBE_GENISLIK, round(PROBE_GENISLIK * 9 / 16))
    os.makedirs(ONIZLEME, exist_ok=True)
    _ortala(asm, boyut, oran)
    faktor, _, _ = kadraj_duzeltmesi(_probe(asm, boyut), boyut, oran)
    asm.ActiveView.ZoomByFactor(min(max(faktor, 0.5), 4.0))
    _ortala(asm, boyut, oran)
    son = _probe(asm, boyut)
    M.log(f"    kadraj: kutu {son} / {boyut[0]}x{boyut[1]} (merkez {tuple(round(v) for v in _merkez(son))})")
    return son


def onizleme_uret(sw, asm, en_fazla_genislik=7680):
    """4 aciyi aktarir ve piksel analizini loglar. Doner: {ad: (png, boyut, analiz)}."""
    M.log("  grafik guncelleme:", asm.ActiveView.EnableGraphicsUpdate,
          "| pencere:", asm.ActiveView.FrameWidth, "x", asm.ActiveView.FrameHeight)
    sonuc = {}
    for ad, ac in ACILAR.items():
        ac(asm)
        kadraj_duzelt(asm)
        png, boyut = disa_aktar(asm, ad, en_fazla_genislik)
        a = analiz_dosyasi(png)
        sonuc[ad] = (png, boyut, a)
        M.log(f"  {ad}: {png} {boyut[0]}x{boyut[1]} std={a['std']:.1f} tek_renk={a['tek_renk']} hue={a['hue']} "
              f"ahsap_px={a['ahsap_piksel']} ahsap_yerel_var={a['ahsap_yerel_varyans']:.2f} "
              f"genel_yerel_var={a['genel_yerel_varyans']:.2f}")
    izometrik(asm)
    toplam = {}
    for _, _, a in sonuc.values():
        for r, n in a["hue"].items():
            toplam[r] = toplam.get(r, 0) + n
    eksik = eksik_renkler(toplam, KABLO_RENKLERI, MIN_RENK_PIKSEL)
    M.log("  kablo rengi (4 aci toplami):", "TAMAM" if not eksik else f"EKSIK {eksik}", {r: toplam[r] for r in KABLO_RENKLERI})
    return sonuc


def photoview_durumu(sw):
    """PhotoView 360 / render eklentisi kayitli mi (HKLM AddIns baslik/aciklama) ve yuklu mu (GetAddInObject)?"""
    import winreg
    bulunan = []
    try:
        ana = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\SolidWorks\AddIns")
    except OSError as e:  # kayit defteri anahtari yok/okunamiyor: akisi kesme, durumu bilinmiyor diye bildir
        M.log(f"UYARI: AddIns kayit anahtari okunamadi ({e}); PhotoView durumu bilinmiyor")
        return bulunan
    with ana as k:
        i = 0
        while True:
            try:
                guid = winreg.EnumKey(k, i)
            except OSError:
                break
            i += 1
            with winreg.OpenKey(k, guid) as s:
                bilgi = {}
                j = 0
                while True:
                    try:
                        ad, deger, _ = winreg.EnumValue(s, j)
                    except OSError:
                        break
                    bilgi[ad], j = deger, j + 1
            metin = f"{bilgi.get('Title', '')} {bilgi.get('Description', '')}".lower()
            if "photo" in metin or "render" in metin:
                yuklu = sw.GetAddInObject(guid) is not None
                bulunan.append((guid, bilgi.get("Title"), yuklu))
    return bulunan
