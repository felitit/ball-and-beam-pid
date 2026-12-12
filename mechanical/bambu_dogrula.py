"""Bambu Studio CLI ile proje dogrulama: dilimle, plaka sinirlarini ve nesne ayarlarini kontrol et.

Dilim ciktilari (gcode, dilimlenmis 3mf) teslim klasorune degil `dilim_dizini`ne gider.
"""

import os
import tempfile
import zipfile

import bambu_ayar as A
import bambu_proje as B
import bambu_rapor as R
import bambu_takip as T
import bambu_yerlesim as Y

KONUM_TOLERANSI = 0.05      # mm: planlanan konum ile CLI bbox farki
KATMAN_TOLERANSI = 1e-3
OLCU_TOLERANSI = 0.01        # mm: CLI bbox float32 yuvarlamasi


def plaka_sonuclari(sonuc: dict) -> list:
    """result.json -> plaka listesi: id, saniye, gram, uyari, nesneler[(ad, x, y, w, d, h)]."""
    plakalar = []
    for p in sonuc.get("sliced_plates", []):
        nesneler = []
        for o in p.get("objects", []):
            b = o["bbox"]
            nesneler.append((o["name"], b["x"], b["y"], b["width"], b["depth"], b["height"]))
        filament = p.get("filaments") or [{}]
        gram = sum(f.get("total_used_g", 0.0) for f in filament)
        plakalar.append({"id": p["id"], "saniye": p.get("total_predication", 0.0), "gram": gram,
                         "uyari": p.get("warning_message", ""), "nesneler": nesneler})
    return plakalar


def plaka_kontrolleri(plaka_sonuc: dict, plan_nesneler, brimler: dict, n_plaka: int, dislama) -> list:
    """CLI bbox'lari plaka-yerele cevrilir; kenar/dislama/cakisma + planlanan konum farki."""
    ofs = Y.plaka_ofset(plaka_sonuc["id"] - 1, n_plaka)
    plan = {n.ad: n for n in plan_nesneler}
    yerler, hatalar = [], []
    for ad, x, y, w, d, _h in plaka_sonuc["nesneler"]:
        yerel = (x - ofs[0], y - ofs[1])
        kutu = Y.Kutu(ad, w, d, brimler.get(ad, 0.0))
        yerler.append(Y.Yer(kutu, yerel[0], yerel[1]))
        n = plan.get(ad)
        if n is None:
            hatalar.append(f"{ad}: planda yok")
        elif abs(n.x - yerel[0]) > KONUM_TOLERANSI or abs(n.y - yerel[1]) > KONUM_TOLERANSI:
            hatalar.append(f"{ad}: konum plandan farkli {yerel} != {(n.x, n.y)}")
    return hatalar + Y.yerlesim_hatalari(yerler, dislama=dislama, tol=OLCU_TOLERANSI)


def gcode_kanit(yol: str) -> dict:
    """gcode'dan brim varligi ve katman adimlari (Z_HEIGHT farklari)."""
    brim, z = False, []
    with open(yol, encoding="utf-8", errors="ignore") as f:
        for satir in f:
            if satir.startswith("; FEATURE: Brim"):
                brim = True
            elif satir.startswith("; Z_HEIGHT:"):
                z.append(float(satir.split(":")[1]))
    adimlar = sorted({round(b - a, 3) for a, b in zip(z, z[1:]) if b > a})
    return {"brim": brim, "adimlar": adimlar, "katman_sayisi": len(z)}


def _plaka_beklentisi(nesneler, n_plaka_indeks: int) -> dict:
    """Plandan beklenen: brim var mi, en ince katman adimi."""
    secili = [n for n in nesneler if n.plaka == n_plaka_indeks]
    ayar = [dict(n.ayarlar) for n in secili]
    return {"brim": any(a.get("brim_type") == "outer_only" for a in ayar),
            "min_katman": min(float(a["layer_height"]) for a in ayar)}


def _kanit_hatalari(kanit: dict, beklenen: dict) -> list:
    hatalar = []
    if kanit["brim"] != beklenen["brim"]:
        hatalar.append(f"brim beklenen={beklenen['brim']} gcode={kanit['brim']}")
    if not any(abs(a - beklenen["min_katman"]) < KATMAN_TOLERANSI for a in kanit["adimlar"]):
        hatalar.append(f"katman adimi {beklenen['min_katman']} gcode'da yok: {kanit['adimlar']}")
    return hatalar


def png_uret(yol: str, cikti: str, veri_dizini: str) -> list:
    """--export-png: plaka onizlemeleri (izometrik + ust-on) dilim klasorune yazilir."""
    yollar = []
    for gorunum in (0, 1):
        klasor = os.path.join(cikti, f"png_gorunum{gorunum}")
        A.cli_calistir(["--export-png", "0", "--camera-view", str(gorunum), yol], klasor, veri_dizini)
        yollar += sorted(os.path.join(klasor, f) for f in os.listdir(klasor) if f.endswith(".png"))
    return yollar


def dogrula_proje(proje, yol: str, yazici, dilim_dizini: str, veri_dizini: str, meshler: dict) -> dict:
    """Projeyi dilimler; plaka sonuclarini + kontrol hatalarini dondurur."""
    cikti = os.path.join(dilim_dizini, os.path.splitext(proje.dosya)[0])
    sonuc = A.cli_calistir(["--slice", "0", "--export-3mf", "dilim.3mf", yol], cikti, veri_dizini)
    pngler = png_uret(yol, cikti, veri_dizini)
    nesneler, _ = B.proje_nesneleri(proje, meshler, yazici.dislama)
    brimler = {n.ad: float(dict(n.ayarlar).get("brim_width", 0)) for n in nesneler}
    n_plaka = len(proje.plakalar)
    plakalar = plaka_sonuclari(sonuc)
    hatalar = [] if len(plakalar) == n_plaka else [f"{len(plakalar)} plaka dilimlendi, beklenen {n_plaka}"]
    uyarilar = []
    for p in plakalar:
        plaka_nesne = [n for n in nesneler if n.plaka == p["id"] - 1]
        hatalar += plaka_kontrolleri(p, plaka_nesne, brimler, n_plaka, yazici.dislama)
        kanit = gcode_kanit(os.path.join(cikti, f"plate_{p['id']}.gcode"))
        p["kanit"] = kanit
        hatalar += _kanit_hatalari(kanit, _plaka_beklentisi(nesneler, p["id"] - 1))
        if p["uyari"]:
            uyarilar.append(f"plaka {p['id']}: {p['uyari']}")
    return {"proje": proje, "plakalar": plakalar, "hatalar": hatalar, "uyarilar": uyarilar,
            "saniye": sonuc["_saniye"], "pngler": pngler}


def dogrula_hepsi(yazici_ad: str, yollar: list, dilim_dizini: str | None, hedef: str) -> int:
    yazici = A.YAZICILAR[yazici_ad]
    dilim_dizini = dilim_dizini or tempfile.mkdtemp(prefix="bambu_dilim_")
    veri = os.path.join(dilim_dizini, "veri")
    meshler = B.meshleri_yukle()
    sonuclar = []
    for proje, yol in zip(B.PROJELER, yollar):
        s = dogrula_proje(proje, yol, yazici, dilim_dizini, veri, meshler)
        durum = "TEMIZ" if not s["hatalar"] else "HATA"
        print(f"{proje.dosya}: {durum} ({len(s['plakalar'])} plaka, {s['saniye']} sn, {len(s['pngler'])} png)")
        for h in s["hatalar"]:
            print("   -", h)
        for u in s["uyarilar"]:
            print("   (uyari)", u)
        sonuclar.append(s)
    kisisel = kisisel_tara_dosyalar(yollar)
    print("kisisel veri taramasi:", "temiz" if not kisisel else kisisel)
    if yazici_ad == "p1s":
        R.baski_sirasi_yaz(os.path.join(hedef, "BASKI_SIRASI.md"), yazici, sonuclar, meshler)
        T.takip_yaz(os.path.join(hedef, "BASKI_TAKIP.xlsx"), R.sirali_plakalar(sonuclar))
    return 0 if not kisisel and not any(s["hatalar"] for s in sonuclar) else 1


def kisisel_tara_dosyalar(yollar: list) -> list:
    """Her paketin tum girdileri icin kisisel veri taramasi (deger raporlanmaz)."""
    bulgu = []
    for yol in yollar:
        with zipfile.ZipFile(yol) as z:
            for ad in z.namelist():
                metin = z.read(ad).decode("utf-8", "ignore")
                bulgu += [f"{os.path.basename(yol)}:{ad}:{b}" for b in A.kisisel_tara(metin)]
    return bulgu
