"""Bambu Studio proje dosyalari (.3mf, cok plakali) uretici.

Kaynak: docs/mekanik/baski-plani.md bolum 3 ('oneri' sutunlari) ve
mechanical/out/3mf/<parca>.3mf (parcalar zaten baski yonunde, z=0; DONDURULMEZ).

Kullanim (mechanical/ icinde):
    .venv/Scripts/python.exe bambu_proje.py                    # P1S, out/bambu/ icine 5 proje
    .venv/Scripts/python.exe bambu_proje.py --yazici a1        # A1 (out/bambu/a1/)
    .venv/Scripts/python.exe bambu_proje.py --dogrula --dilim-dizini <klasor>
        # Bambu Studio CLI ile dilimle, BASKI_SIRASI.md'yi sure/gram ile yaz
    .venv/Scripts/python.exe bambu_proje.py --ayar-yenile      # project_settings'i CLI'den yeniden al
"""

import argparse
import os
from dataclasses import dataclass

import bambu_3mf as M
import bambu_yerlesim as Y

HERE = os.path.dirname(os.path.abspath(__file__))
MESH_DIZINI = os.path.join(HERE, "out", "3mf")
CIKTI_DIZINI = os.path.join(HERE, "out", "bambu")
TOF_NOTU = " | g_uc_blok_tof: kopru destek YOK (ilk deneme)"


@dataclass(frozen=True)
class ParcaAyar:
    katman: float      # mm
    duvar: int
    dolgu: int         # %
    brim: float = 0.0  # mm; 0 = brimsiz
    destek: bool | None = None   # False/True = enable_support 0/1 acikca yazilir (None: proje ayari)


PARCA_AYAR = {
    "a_test_kuponu": ParcaAyar(0.16, 3, 15),
    "e_ray_tasiyici": ParcaAyar(0.16, 3, 20),
    "e_tel_kelepce": ParcaAyar(0.16, 4, 30),
    "j_bilye_kafesi": ParcaAyar(0.16, 4, 30),
    "b_mentese_kule": ParcaAyar(0.20, 4, 25),
    "b_ara_bilezik": ParcaAyar(0.20, 3, 100),
    "b_yatak_blogu_arti": ParcaAyar(0.16, 4, 30),
    "b_yatak_blogu_eksi": ParcaAyar(0.16, 4, 30),
    "f_tavan_tuneli": ParcaAyar(0.20, 3, 15),
    "g_uc_blok_tampon": ParcaAyar(0.20, 4, 25),
    "g_limit_ayagi": ParcaAyar(0.20, 4, 25, brim=4.0),
    "g_limit_kopru": ParcaAyar(0.20, 4, 25, brim=4.0),
    "g_limit_cifti": ParcaAyar(0.20, 4, 25, brim=4.0),
    "g_tampon_pedi": ParcaAyar(0.20, 3, 100),
    "h_kablo_tutucu": ParcaAyar(0.20, 3, 20),
    "h_kiris_kablo_klipsi_a": ParcaAyar(0.20, 4, 20),
    "h_kiris_kablo_klipsi_b": ParcaAyar(0.20, 4, 20),
    "h_kablo_dikme": ParcaAyar(0.20, 4, 25, destek=True),
    "h_kablo_kanali_a": ParcaAyar(0.20, 4, 20),
    "h_kablo_kanali_b": ParcaAyar(0.20, 3, 20),
    "h_kablo_kanali_kapak": ParcaAyar(0.20, 3, 20),
    "h_kablo_gromet": ParcaAyar(0.20, 3, 20),
    "h_taban_ayagi": ParcaAyar(0.20, 4, 20),
    "h_esp32_plaka": ParcaAyar(0.20, 3, 15),
    "h_xh_plaka": ParcaAyar(0.20, 3, 15),
    "g_uc_blok_tof": ParcaAyar(0.16, 4, 25, destek=False),
    "g_tof_halka": ParcaAyar(0.20, 2, 100),
    "c_servo_yatagi": ParcaAyar(0.20, 4, 35, brim=5.0),
    "c_servo_kolu_adaptoru": ParcaAyar(0.20, 4, 40, brim=5.0),
    "d_ayar_kolu": ParcaAyar(0.20, 4, 40, brim=5.0),
}


@dataclass(frozen=True)
class Plaka:
    etiket: str
    parcalar: tuple          # ((parca_adi, adet), ...)
    brim_hepsi: float | None = None   # plakadaki tum nesnelere zorla (ABS kupon)


@dataclass(frozen=True)
class Proje:
    dosya: str
    filament: str            # "pla" | "abs"
    plakalar: tuple


PROJELER = (
    Proje("01_Kalibrasyon_PLA.3mf", "pla", (
        Plaka("01 Kupon PLA [HEMEN]", (("a_test_kuponu", 1),)),)),
    Proje("02_ABS_Kupon_Tahrik.3mf", "abs", (
        Plaka("01 Kupon ABS [HEMEN]", (("a_test_kuponu", 1),), brim_hepsi=5.0),
        Plaka("02 Tahrik ABS [OLCUM SONRASI]", (
            ("c_servo_yatagi", 1), ("c_servo_kolu_adaptoru", 1), ("d_ayar_kolu", 1))))),
    Proje("03_Kiris_Ust_PLA.3mf", "pla", (
        Plaka("01 Kafes + uc blok [KUPON SONRASI]", (
            ("j_bilye_kafesi", 2), ("e_tel_kelepce", 2), ("g_uc_blok_tampon", 1))),
        Plaka("02 Ray [KUPON + CITA OLCUSU SONRASI]", (("e_ray_tasiyici", 2),)),
        Plaka("03 Tunel [KUPON + CITA OLCUSU SONRASI]", (("f_tavan_tuneli", 2),)))),
    Proje("04_Alt_Yapi_PLA.3mf", "pla", (
        Plaka("01 Mentese + limit [KUPON SONRASI]", (
            ("b_mentese_kule", 2), ("b_yatak_blogu_arti", 1), ("b_yatak_blogu_eksi", 1),
            ("g_limit_ayagi", 1), ("g_limit_kopru", 1), ("g_limit_cifti", 1),
            ("g_tampon_pedi", 8))),)),
    Proje("05_Elektronik_PLA.3mf", "pla", (
        Plaka("01 ESP32 + XH + ToF + bilezik [OLCUM SONRASI]", (
            ("h_esp32_plaka", 1), ("h_xh_plaka", 1), ("g_uc_blok_tof", 1), ("g_tof_halka", 1),
            ("b_ara_bilezik", 4))),)),
    Proje("06_Kablo_Yollari_PLA.3mf", "pla", (
        Plaka("01 Kablo klips + kanal + gromet [KUPON SONRASI]", (
            ("h_kiris_kablo_klipsi_a", 5), ("h_kiris_kablo_klipsi_b", 3), ("h_kablo_tutucu", 5),
            ("h_kablo_dikme", 1), ("h_kablo_kanali_a", 1), ("h_kablo_kanali_b", 1),
            ("h_kablo_kanali_kapak", 1), ("h_kablo_gromet", 3))),
        Plaka("02 Taban ayaklari [KUPON SONRASI]", (("h_taban_ayagi", 4),)))),
)

# Olcu (kumpas / kart / rulman / modul) gelmeden BASILMAYACAK parcalar -> sart.
# Kaynak: out/olculecek/OLCULECEK.md. Bir plakada bunlardan biri varsa plaka "OLCU BEKLIYOR".
OLCU_BEKLEYEN = {
    "e_ray_tasiyici": "cita gercek genisligi (KIRIS_G)",
    "f_tavan_tuneli": "cita gercek genisligi (KIRIS_G)",
    "g_uc_blok_tof": "CJMCU-530 karti: delik, sensor kaymasi, kalinlik",
    "c_servo_kolu_adaptoru": "MG996R boynuz vida cemberi (ark yuvasi 18-22)",
    "b_ara_bilezik": "623ZZ ic halka dis capi",
    "h_esp32_plaka": "breadboard gercek eni/boyu (BB_G 54-56)",
    "h_xh_plaka": "XH-M401 boy/en, klemens",
}


def olcu_bekleyenler(plaka: Plaka) -> tuple:
    """Plakadaki olcu bekleyen parcalar (tablo sirasiyla)."""
    return tuple(ad for ad, _ in plaka.parcalar if ad in OLCU_BEKLEYEN)


def nesne_ayarlari(ad: str, brim: float | None = None) -> tuple:
    """Nesne duzeyi Bambu anahtarlari (model_settings.config); brim her zaman acik yazilir."""
    a = PARCA_AYAR[ad]
    brim = a.brim if brim is None else brim
    ayar = [("layer_height", f"{a.katman:g}"), ("wall_loops", str(a.duvar)),
            ("sparse_infill_density", f"{a.dolgu}%")]
    if brim > 0:
        ayar += [("brim_type", "outer_only"), ("brim_width", f"{brim:g}")]
    else:
        ayar.append(("brim_type", "no_brim"))
    if a.destek is not None:
        ayar.append(("enable_support", "1" if a.destek else "0"))
    return tuple(ayar)


def plaka_adi(plaka: Plaka) -> str:
    """Etiket aynen; ToF koprusu olan plakaya destek-yok notu eklenir."""
    tof = any(ad == "g_uc_blok_tof" for ad, _ in plaka.parcalar)
    return plaka.etiket + (TOF_NOTU if tof else "")


def meshleri_yukle(dizin: str = MESH_DIZINI) -> dict:
    return {ad: M.mesh_oku(os.path.join(dizin, ad + ".3mf")) for ad in PARCA_AYAR}


def _kopyalar(plaka: Plaka):
    """(nesne_adi, parca_adi) listesi; adet>1 ise _1, _2 ... eki."""
    for ad, adet in plaka.parcalar:
        for k in range(1, adet + 1):
            yield (ad if adet == 1 else f"{ad}_{k}"), ad


def _brim_payi(plaka: Plaka, parca: str) -> float:
    return PARCA_AYAR[parca].brim if plaka.brim_hepsi is None else plaka.brim_hepsi


def plaka_kutulari(plaka: Plaka, meshler: dict) -> list:
    kutular = []
    for nesne_adi, parca in _kopyalar(plaka):
        (_, (w, d, _h)) = M.sinirlar(meshler[parca])
        kutular.append(Y.Kutu(nesne_adi, round(w, 4), round(d, 4), _brim_payi(plaka, parca)))
    return kutular


def proje_nesneleri(proje: Proje, meshler: dict, dislama) -> tuple:
    """(nesneler, plaka_adlari): her plaka paketlenir, nesneler plaka sirasiyla."""
    nesneler = []
    for p, plaka in enumerate(proje.plakalar):
        yerler = Y.paketle(plaka_kutulari(plaka, meshler), dislama=dislama)
        for yer, (nesne_adi, parca) in zip(yerler, _kopyalar(plaka)):
            ayar = nesne_ayarlari(parca, _brim_payi(plaka, parca))
            nesneler.append(M.Nesne(nesne_adi, parca, yer.x, yer.y, p, ayar))
    return nesneler, [plaka_adi(pl) for pl in proje.plakalar]


def uret_proje(proje: Proje, hedef: str, proje_ayari: dict, meshler: dict, dislama) -> str:
    os.makedirs(hedef, exist_ok=True)
    nesneler, adlar = proje_nesneleri(proje, meshler, dislama)
    yol = os.path.join(hedef, proje.dosya)
    M.proje_yaz(yol, meshler, nesneler, adlar, proje_ayari)
    return yol


def uret_hepsi(hedef: str, ayarlar: dict, dislama=Y.P1S_DISLAMA, meshler: dict | None = None) -> list:
    """ayarlar: {"pla": proje_ayari, "abs": proje_ayari}. Uretilen dosya yollarini dondurur."""
    meshler = meshler or meshleri_yukle()
    return [uret_proje(p, hedef, ayarlar[p.filament], meshler, dislama) for p in PROJELER]


def _argumanlar(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--yazici", choices=("p1s", "a1"), default="p1s")
    ap.add_argument("--cikti", default=None, help="hedef klasor (varsayilan out/bambu[/a1])")
    ap.add_argument("--dogrula", action="store_true", help="Bambu Studio CLI ile dilimle")
    ap.add_argument("--dilim-dizini", default=None, help="dilim/gcode ciktilari (gecici klasor)")
    ap.add_argument("--ayar-yenile", action="store_true", help="project_settings'i CLI'den yeniden uret")
    return ap.parse_args(argv)


def main(argv=None) -> int:
    import bambu_ayar as A
    import bambu_dogrula as D
    arg = _argumanlar(argv)
    yazici = A.YAZICILAR[arg.yazici]
    hedef = arg.cikti or (CIKTI_DIZINI if arg.yazici == "p1s" else os.path.join(CIKTI_DIZINI, "a1"))
    ayarlar = {f: A.proje_ayari(arg.yazici, f, yenile=arg.ayar_yenile, dilim_dizini=arg.dilim_dizini)
               for f in ("pla", "abs")}
    yollar = uret_hepsi(hedef, ayarlar, dislama=yazici.dislama)
    for y in yollar:
        print("yazildi:", os.path.relpath(y, HERE))
    if arg.dogrula:
        return D.dogrula_hepsi(arg.yazici, yollar, arg.dilim_dizini, hedef)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
