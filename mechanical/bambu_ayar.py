"""Bambu Studio preset zinciri, CLI sarmalayici ve project_settings uretimi.

project_settings.config: sistem presetleri (`inherits` zinciri duzlestirilir) Bambu
Studio CLI ile bir kucuk stub modeli dilimlenerek cozulur; CLI'nin yazdigi tam ayar
kumesi alinir, tabla tipi Textured PEI yapilir ve onbellege (mechanical/bambu_ayar/)
yazilir. Kullanici verisine (BambuStudio.conf, user/ presetleri) dokunulmaz: ayri
--datadir kullanilir, sistem presetleri yalniz OKUNUR.
"""

import json
import os
import re
import subprocess
import tempfile
import time
import zipfile
from dataclasses import dataclass

import bambu_yerlesim as Y

HERE = os.path.dirname(os.path.abspath(__file__))
AYAR_ONBELLEK = os.path.join(HERE, "bambu_ayar")
BS_EXE = os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "Bambu Studio", "bambu-studio.exe")
SISTEM_KOK = os.path.join(os.environ.get("APPDATA", ""), "BambuStudio", "system", "BBL")
KULLANICI_KOK = os.path.join(os.environ.get("APPDATA", ""), "BambuStudio", "user")
TABLA_TIPI = "Textured PEI Plate"
CLI_ZAMAN_ASIMI = 900


@dataclass(frozen=True)
class Yazici:
    makine: str
    surec: str
    filament: dict
    dislama: tuple
    yukseklik: float


YAZICILAR = {
    "p1s": Yazici("Bambu Lab P1S 0.4 nozzle", "0.20mm Standard @BBL X1C",
                  {"pla": "Generic PLA", "abs": "Generic ABS"}, Y.P1S_DISLAMA, 250.0),
    "a1": Yazici("Bambu Lab A1 0.4 nozzle", "0.20mm Standard @BBL A1",
                 {"pla": "Generic PLA @BBL A1", "abs": "Generic ABS @BBL A1"}, (), 256.0),
}


def duzlestir(tur: str, ad: str, kok: str = SISTEM_KOK) -> dict:
    """Sistem presetini `inherits` zinciri boyunca tek sozluge indirger (cocuk ustun)."""
    with open(os.path.join(kok, tur, ad + ".json"), encoding="utf-8") as f:
        d = json.load(f)
    ust = d.get("inherits")
    taban = duzlestir(tur, ust, kok) if ust else {}
    taban.update({k: v for k, v in d.items() if k != "inherits"})
    return taban


def stub_stl(yol: str, kenar: float = 20.0, yukseklik: float = 10.0) -> None:
    """Kucuk kup (ASCII STL); yalniz ayar cozmek icin dilimlenir."""
    v = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)]
    t = [(0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4),
         (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7)]
    ol = (kenar, kenar, yukseklik)
    satir = ["solid stub"]
    for a, b, c in t:
        satir.append("facet normal 0 0 0\n outer loop")
        for i in (a, b, c):
            satir.append(" vertex " + " ".join(str(v[i][k] * ol[k]) for k in range(3)))
        satir.append(" endloop\nendfacet")
    satir.append("endsolid stub")
    with open(yol, "w", encoding="ascii") as f:
        f.write("\n".join(satir) + "\n")


def cli_calistir(argumanlar: list, cikti_dizini: str, veri_dizini: str) -> dict:
    """Bambu Studio CLI'yi calistirir; result.json icerigini dondurur (hata = RuntimeError)."""
    os.makedirs(cikti_dizini, exist_ok=True)
    sonuc_yolu = os.path.join(cikti_dizini, "result.json")
    if os.path.exists(sonuc_yolu):
        os.remove(sonuc_yolu)
    komut = [BS_EXE, "--datadir", veri_dizini, "--outputdir", cikti_dizini] + list(argumanlar)
    t0 = time.time()
    p = subprocess.run(komut, capture_output=True, text=True, timeout=CLI_ZAMAN_ASIMI, cwd=cikti_dizini)
    if not os.path.exists(sonuc_yolu):
        raise RuntimeError(f"CLI result.json uretmedi (rc={p.returncode})")
    with open(sonuc_yolu, encoding="utf-8") as f:
        sonuc = json.load(f)
    sonuc["_saniye"] = round(time.time() - t0, 1)
    if sonuc.get("return_code", 0) != 0:
        raise RuntimeError(f"CLI hata: {sonuc.get('error_string')} (rc={sonuc.get('return_code')})")
    return sonuc


def kisisel_desenler() -> list:
    """Cikti dosyalarinda bulunmamasi gereken dizeler (hesap kimligi, kullanici adi, yollar)."""
    desen = []
    ad = os.environ.get("USERNAME") or os.environ.get("USER")
    if ad:
        desen.append(ad)
    if os.path.isdir(KULLANICI_KOK):
        desen += [d for d in os.listdir(KULLANICI_KOK) if re.fullmatch(r"\d{5,}", d)]
    desen += [r"C:\Users", r"C:/Users", "AppData"]
    return desen


def kisisel_tara(metin: str) -> list:
    """Bulunan kisisel dize turlerini dondurur (degerlerin kendisi raporlanmaz)."""
    bulgu = []
    kucuk = metin.lower()
    for i, d in enumerate(kisisel_desenler()):
        if d.lower() in kucuk:
            bulgu.append(f"desen#{i}")
    if re.search(r'DesignerUserId"?>\s*\d', metin):
        bulgu.append("DesignerUserId dolu")
    return bulgu


def _cli_den_uret(yazici_ad: str, filament: str, calisma: str) -> dict:
    y = YAZICILAR[yazici_ad]
    os.makedirs(calisma, exist_ok=True)
    yollar = {}
    for kod, tur, ad in (("m", "machine", y.makine), ("p", "process", y.surec),
                         ("f", "filament", y.filament[filament])):
        yollar[kod] = os.path.join(calisma, kod + ".json")
        with open(yollar[kod], "w", encoding="utf-8") as f:
            json.dump(duzlestir(tur, ad), f, indent=1)
    stl = os.path.join(calisma, "stub.stl")
    stub_stl(stl)
    cikti = os.path.join(calisma, "cikti")
    cli_calistir(["--curr-bed-type", TABLA_TIPI, "--load-settings", f"{yollar['m']};{yollar['p']}", "--load-filaments", yollar["f"],
                  "--arrange", "1", "--slice", "0", "--export-3mf", "taban.3mf", stl],
                 cikti, os.path.join(calisma, "veri"))
    with zipfile.ZipFile(os.path.join(cikti, "taban.3mf")) as z:
        return json.loads(z.read("Metadata/project_settings.config"))


def ayari_duzelt(ayar: dict, yazici_ad: str, filament: str) -> dict:
    """Tabla tipini Textured PEI yap; preset kimliklerini ve tabla olcusunu dogrula."""
    y = YAZICILAR[yazici_ad]
    yeni = dict(ayar)
    yeni["curr_bed_type"] = TABLA_TIPI
    beklenen = {"printer_settings_id": y.makine, "print_settings_id": y.surec,
                "filament_settings_id": [y.filament[filament]]}
    for k, v in beklenen.items():
        if yeni.get(k) != v:
            raise ValueError(f"{k} = {yeni.get(k)!r}, beklenen {v!r}")
    if float(yeni["printable_height"]) != y.yukseklik:
        raise ValueError(f"printable_height {yeni['printable_height']} != {y.yukseklik}")
    return yeni


def onbellek_yolu(yazici_ad: str, filament: str) -> str:
    return os.path.join(AYAR_ONBELLEK, f"{yazici_ad}_{filament}.json")


def proje_ayari(yazici_ad: str, filament: str, yenile: bool = False, dilim_dizini: str | None = None) -> dict:
    """Onbellekteki project_settings'i dondurur; yoksa/yenile ise CLI'den uretir."""
    yol = onbellek_yolu(yazici_ad, filament)
    if os.path.exists(yol) and not yenile:
        with open(yol, encoding="utf-8") as f:
            return json.load(f)
    calisma = os.path.join(dilim_dizini or tempfile.mkdtemp(prefix="bambu_ayar_"), f"ayar_{yazici_ad}_{filament}")
    ayar = ayari_duzelt(_cli_den_uret(yazici_ad, filament, calisma), yazici_ad, filament)
    metin = json.dumps(ayar, indent=4, ensure_ascii=False)
    bulgu = kisisel_tara(metin)
    if bulgu:
        raise ValueError(f"project_settings kisisel veri iceriyor: {bulgu}")
    os.makedirs(AYAR_ONBELLEK, exist_ok=True)
    with open(yol, "w", encoding="utf-8") as f:
        f.write(metin)
    return ayar
