"""BASKI_SIRASI.md uretimi (CLI dilim sonuclarindan: sure, gram, doluluk)."""

import bambu_3mf as M
import bambu_proje as B
import bambu_yerlesim as Y

TABLA_ALANI = Y.YATAK * Y.YATAK
MALZEME = {"pla": "PLA (Generic PLA)", "abs": "ABS (Generic ABS)"}

NOTLAR = (
    "Kuponlar once: 01 (PLA) ve 02 plaka 1 (ABS) basilip delik paylari olculmeden "
    "[KUPON SONRASI] / [OLCUM SONRASI] etiketli plakalar basilmaz (baski-plani.md bolum 1-2).",
    "Sira kritik yola gore (bambu_rapor.KRITIK_YOL): cita olculunce ray ve tunel, kablo yollarindan "
    "once basilir; sensor go/no-go (en gec 5 Ara) bu parcalara bagli.",
    "ABS makarasi elde (kullanici teyidi, 2026-11-23); Bambu Studio filament envanterinde (spools.json) "
    "kayitli olmayabilir, 02 projesinde Generic ABS profili kullanilir.",
    "g_uc_blok_tof: 13 mm pencere icin kopru ilk denemede destek OLMADAN basilir "
    "(nesne enable_support=0); kopru sarkarsa 2. denemede yalniz cerceveye destek ver.",
    "Ray cita olcusu: e_ray_tasiyici ic genislik 21,4 mm (KIRIS_G 21 + 2 x 0,2 pay); gercek ahsap "
    "citayi kumpasla olc, sapma varsa 03 plaka 2'den once params.py + `python uret.py` ile "
    "ray yeniden uretilir (etiket: [KUPON + CITA OLCUSU SONRASI]).",
    "Her proje TEK filamentlidir (AMS gerekmez). ABS yalniz 02 projesinde; P1S kapali oda, brim 5 mm.",
    "Sure/gram tahminleri Bambu Studio CLI dilimlemesindendir (Generic filament yogunlugu; "
    "gercek makarada sapar).",
)


def sure_yaz(saniye: float) -> str:
    dk = int(round(saniye / 60.0))
    return f"{dk // 60} sa {dk % 60:02d} dk"


def _parca_ozeti(plaka: B.Plaka) -> str:
    return ", ".join(f"{ad} x{adet}" for ad, adet in plaka.parcalar)


def doluluk(plaka: B.Plaka, meshler: dict) -> tuple:
    """(taban alani %, bbox alani %) = parca toplami / 256x256."""
    taban = bbox = 0.0
    for ad, adet in plaka.parcalar:
        (_, (w, d, _h)) = M.sinirlar(meshler[ad])
        taban += adet * M.taban_alani(meshler[ad])
        bbox += adet * w * d
    return 100.0 * taban / TABLA_ALANI, 100.0 * bbox / TABLA_ALANI


def durum(plaka: B.Plaka) -> tuple:
    """(oncelik, etiket): kupon [HEMEN] -> kesin olculu [HAZIR] -> [OLCU BEKLIYOR] (en sona)."""
    if "[HEMEN]" in plaka.etiket:
        return 0, "HEMEN"
    if B.olcu_bekleyenler(plaka):
        return 2, "OLCU BEKLIYOR"
    return 1, "HAZIR (kupon sonrasi)"


def _satir(sira: int, proje: B.Proje, plaka: B.Plaka, sonuc: dict, meshler: dict) -> str:
    taban, bbox = doluluk(plaka, meshler)
    return (f"| {sira} | {durum(plaka)[1]} | {proje.dosya} | {plaka.etiket} | {_parca_ozeti(plaka)} | "
            f"{MALZEME[proje.filament]} | {sure_yaz(sonuc['saniye'])} | {sonuc['gram']:.1f} | "
            f"{taban:.1f} | {bbox:.1f} |")


def _kanit_satiri(proje: B.Proje, plaka_no: int, sonuc: dict) -> str:
    k = sonuc["kanit"]
    return (f"| {proje.dosya} | {plaka_no} | {'var' if k['brim'] else 'yok'} | "
            f"{', '.join(f'{a:g}' for a in k['adimlar'])} | {len(sonuc['nesneler'])} |")


# Kritik yol sirasi (2026-11-23): sensor go/no-go (T18, en gec 5 Ara) once kafes + uc blok, ray ve
# tunelle acilir; cita/kupon ayni yerel alisveristen gelir, bu yuzden OLCU BEKLIYOR etiketi ray ve
# tuneli sona atmaz. Geri kalan: alt yapi, kablo yollari; elektronik ve tahrik (servo, ToF kartinin
# gelisine bagli) sonda. Durum etiketi (HEMEN / HAZIR / OLCU BEKLIYOR) sirayi degil, onkosulu anlatir.
KRITIK_YOL = (
    "01 Kupon PLA", "01 Kupon ABS", "01 Kafes + uc blok", "02 Ray", "03 Tunel",
    "01 Mentese + limit", "01 Kablo klips + kanal + gromet", "02 Taban ayaklari",
    "01 ESP32 + XH + ToF + bilezik", "02 Tahrik ABS")


def kritik_sira(plaka: B.Plaka) -> int:
    """KRITIK_YOL'daki indeks; listede olmayan plaka (yeni eklenen) sona gider."""
    ad = plaka.etiket.split(" [")[0]
    return KRITIK_YOL.index(ad) if ad in KRITIK_YOL else len(KRITIK_YOL)


def sirali_plakalar(sonuclar: list) -> list:
    """[(proje, plaka, plaka_sonucu)] kritik yol sirasinda (kararli: ayni indekste proje sirasi)."""
    return sorted(((s["proje"], plaka, ps) for s in sonuclar
                   for plaka, ps in zip(s["proje"].plakalar, s["plakalar"])),
                  key=lambda t: kritik_sira(t[1]))


def baski_sirasi_yaz(yol: str, yazici, sonuclar: list, meshler: dict) -> None:
    satirlar = [
        "# Baski sirasi (Bambu Studio projeleri)", "",
        "Otomatik uretilir: `python bambu_proje.py --dogrula --dilim-dizini <klasor>` "
        "(mechanical/). Sure/gram Bambu Studio CLI dilimlemesinden.", "",
        f"- Yazici: {yazici.makine}; surec: {yazici.surec}; tabla: Textured PEI Plate; "
        "tek filament (PLA projelerinde Generic PLA, 02'de Generic ABS).",
        "- Plaka 256 x 256 mm; sol-alt 18 x 28 mm dislama alani bos; kenar >= 4 mm, "
        "nesneler arasi >= 6 mm (brimlide +brim payi).", "",
        "Sira = kritik yol: kuponlar, sonra sensor go/no-go parcalari (kafes + uc blok, ray, tunel), "
        "alt yapi, kablo yollari, en sonda elektronik ve tahrik (servo / ToF karti gelince). "
        "Durum = onkosul: HAZIR plaka kupon sonrasi, OLCU BEKLIYOR plaka ilgili olcu alininca basilir "
        "(ayrinti asagida).", "",
        "| Sira | Durum | Proje | Plaka etiketi | Parcalar | Malzeme | Sure | Gram | Taban doluluk % | Bbox doluluk % |",
        "|---|---|---|---|---|---|---|---|---|---|"]
    sirali = sirali_plakalar(sonuclar)
    for sira, (proje, plaka, ps) in enumerate(sirali, 1):
        satirlar.append(_satir(sira, proje, plaka, ps, meshler))
    bekleyen = [(ad, B.OLCU_BEKLEYEN[ad], proje.dosya, plaka.etiket)
                for proje, plaka, _ in sirali for ad in B.olcu_bekleyenler(plaka)]
    satirlar += ["", "Taban doluluk: tabladaki (z=0) ucgen alanlari toplami / 65536 mm2; "
                 "bbox doluluk: parca kutu alanlari toplami / 65536 mm2."]
    satirlar += ["", "## Olcu bekleyen parcalar (olcu alinmadan basilmaz)", "",
                 "Kopyalar: `out/olculecek/` (ayrinti: `out/olculecek/OLCULECEK.md`).", "",
                 "| Parca | Beklenen olcu | Proje | Plaka |", "|---|---|---|---|"]
    satirlar += [f"| {ad} | {sart} | {dosya} | {etiket} |" for ad, sart, dosya, etiket in bekleyen]
    satirlar += ["", "## Dilim dogrulama (gcode kaniti)", "",
                 "| Proje | Plaka | Brim | Katman adimlari (mm) | Nesne |", "|---|---|---|---|---|"]
    for s in sonuclar:
        satirlar += [_kanit_satiri(s["proje"], ps["id"], ps) for ps in s["plakalar"]]
    uyarilar = [f"{s['proje'].dosya}, {u}" for s in sonuclar for u in s.get("uyarilar", [])]
    if uyarilar:
        satirlar += ["", "## Dilimleyici uyarilari (hata degil)", ""] + [f"- {u}" for u in uyarilar]
    satirlar += ["", "## Notlar", ""] + [f"- {n}" for n in NOTLAR]
    with open(yol, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(satirlar) + "\n")
