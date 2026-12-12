"""Montaj kılavuzu: kablolama ek sayfaları, "her adımda tek kablo" resimli paneller. kilavuz.py çağırır.

Kaynak: out/gorsel/kablo/KABLO_LEJANT.md (renk, uçlar, rota boyu), docs/mekanik/kablolama.md §1, §3, §7-§10,
docs/satin-alma/rapor.md (tel zinciri gerilimleri). Renk ve kesim boyu YALNIZ `lej` / `kesim_cm`'den gelir.
Breadboard düzeni: ESP32 pinlerinde tek boş delik, ADS1115 sütunlarında 4 boş delik (kablolama §1.5); 3V3 ve GND
hatları breadboard'un alt kenar ray çifti (kırmızı + / mavi −). ToF kartı: kullanıcı fotoğrafı 2026-11-28.

Sayfa grupları (kilavuz.py ilgili adımın önüne koyar): giris (temel bilgi, kesim tablosu, harita), uclar (kiriş
uçları), bb (breadboard), guc (güç hattı). Adım metinlerindeki ⟦K-C⟧ gibi yer tutucular sayfa numarasına çevrilir.
"""

import html
from dataclasses import dataclass, field
from functools import partial
from typing import Callable

import kilavuz_kablo_sahne as S

e = html.escape

# kod: (nereden, nereye, takıldığı adım(lar))
NET = {
    "K01": ("servo ara kablosu V+", "kondansatör (+)", "30 → 33"),
    "K02": ("servo ara kablosu GND", "kondansatör (−)", "30 → 33"),
    "K03": ("servo ara kablosu sinyal", "ESP32 GPIO18", "30 → 34"),
    "K04": ("adaptör (+)", "XH-M401 IN+", "33"),
    "K05": ("adaptör (−)", "XH-M401 IN−", "33"),
    "K06": ("kondansatör (−)", "ESP32 GND (2. GND pini)", "34"),
    "K07": ("ESP32 3V3", "kırmızı ray (3V3)", "34"),
    "K08": ("ToF VIN", "kırmızı ray (3V3)", "11 → 32"),
    "K09": ("sağ klemens, 22 Ω ucu", "kırmızı ray (3V3)", "12 → 32"),
    "K10": ("sol klemens, tel noktası", "ADS1115 A1", "12 → 32"),
    "K11": ("sol klemens, 22 Ω ucu", "mavi ray (GND)", "12 → 32"),
    "K12": ("çubuğun sağ ucu (sarım)", "ADS1115 A0", "10 → 32"),
    "K13": ("ESP32 GPIO21", "ADS1115 SDA", "34"),
    "K14": ("ToF SDA", "ADS1115 SDA", "11 → 32"),
    "K15": ("ESP32 GPIO22", "ADS1115 SCL", "34"),
    "K16": ("ToF SCL", "ADS1115 SCL", "11 → 32"),
    "K17": ("ESP32 GND", "mavi ray (GND)", "34"),
    "K18": ("ToF GND", "mavi ray (GND)", "11 → 32"),
    "K19": ("ESP32 Micro USB", "bilgisayar", "34"),
    "K21": ("XH-M401 OUT+", "kondansatör (+)", "33"),
    "K22": ("XH-M401 OUT−", "kondansatör (−)", "33"),
}

# breadboard'da tam olarak hangi delik (pin adı kartın üstündeki yazıdır; konum tipiktir)
_RAY_K, _RAY_M = "breadboard'un alt kenarındaki KIRMIZI (+) ray", "alt kenardaki MAVİ (−) ray"
BB_TARIF = {
    "J1": ("ADS1115'in VDD sütunundaki boş delik", _RAY_K),
    "J2": ("ADS1115'in GND sütunundaki boş delik", _RAY_M),
    "J3": ("ADS1115'in ADDR sütunundaki boş delik", _RAY_M),
    "K07": ("ESP32'nin 3V3 yazan pininin dışındaki tek boş delik", _RAY_K),
    "K17": ("ESP32'nin GND yazan bir pininin boş deliği", _RAY_M),
    "K13": ("ESP32'nin 21 (GPIO21) pininin boş deliği", "ADS1115 SDA sütunundaki boş delik"),
    "K15": ("ESP32'nin 22 (GPIO22) pininin boş deliği", "ADS1115 SCL sütunundaki boş delik"),
    "K03": ("ESP32'nin 18 (GPIO18) pininin boş deliği", "servo ara kablosunun sinyal teli"),
    "K06": ("ESP32'nin K17'nin TAKILI OLMADIĞI başka bir GND pini", "kondansatörün (−) bacağı"),
    "K08": ("kirişten gelen K08 (ToF VIN)", _RAY_K),
    "K18": ("kirişten gelen K18 (ToF GND)", _RAY_M),
    "K09": ("kirişten gelen K09 (sağ klemens)", _RAY_K),
    "K11": ("kirişten gelen K11 (sol klemens 2. yuva)", _RAY_M),
    "K14": ("kirişten gelen K14 (ToF SDA)", "ADS1115 SDA sütunundaki boş delik"),
    "K16": ("kirişten gelen K16 (ToF SCL)", "ADS1115 SCL sütunundaki boş delik"),
    "K12": ("kirişten gelen K12 (çubuk)", "ADS1115 A0 sütunundaki boş delik"),
    "K10": ("kirişten gelen K10 (sol klemens 1. yuva)", "ADS1115 A1 sütunundaki boş delik"),
}
RENK_AD = {"kirmizi": "kırmızı", "yesil": "yeşil", "sari": "sarı"}
HAZIR = ("K04", "K05", "K19")


# ------------------------------------------------------------------------------------------ panel modeli
@dataclass(frozen=True)
class Panel:
    cizim: Callable            # (renk_of) -> (svg gövdesi, işaretli kablo sırası)
    gen: float
    yuk: float
    baslik: str = ""           # boşsa işaretli kablolardan üretilir
    metin: tuple = ()
    kontrol: str = ""
    test: bool = False
    tarif: dict = field(default_factory=dict)   # kod -> (nereden, nereye) metni (varsayılan NET)
    uc_basina: int = 2         # her kablo için kaç numaralı işaret (1: yalnız başlangıç)
    kirp: tuple = ()           # (x0, y0, w, h) gösterilen bölge; boşsa tüm sahne


def _mk(no) -> str:
    return f'<span class="mk">{no}</span>'


class Baglam:
    def __init__(self, lej: dict, kesim_cm, renk: dict):
        self.lej, self.kesim_cm, self.renk = lej, kesim_cm, renk

    def renk_of(self, kod: str) -> str:
        return self.renk.get(self.lej[kod][2], "#8c8c96") if kod in self.lej else "#777"

    def renk_adi(self, kod: str) -> str:
        r = self.lej[kod][2]
        return RENK_AD.get(r, r)

    def boy(self, kod: str) -> str:
        if kod.startswith("J"):
            return "kısa jumper 5-8 cm"
        if kod in HAZIR:
            return "hazır kablo"
        return f"{self.kesim_cm(self.lej[kod][5])} cm"

    def etiket(self, kod: str) -> str:
        if kod.startswith("J"):
            return f'<span class="kchip" style="background:#777"></span>{kod} · {self.boy(kod)}'
        return (f'<span class="kchip" style="background:{self.renk_of(kod)}"></span>{kod} · '
                f'{e(self.renk_adi(kod))} · {self.boy(kod)}')


def _panel_html(no: str, p: Panel, B: Baglam) -> str:
    govde, sira = p.cizim(B.renk_of)
    resim = S.svg(p.gen, p.yuk, govde, "height:46mm;width:auto;max-width:100%;display:block;margin:0.5mm auto 0 auto",
                  p.kirp or None)
    baslik = p.baslik or " + ".join(B.etiket(k) for k in sira)
    satirlar, n = [], 1
    for k in sira:
        nereden, nereye = p.tarif.get(k) or BB_TARIF.get(k) or NET.get(k, ("", ""))[:2]
        if p.uc_basina == 2:
            satirlar.append(f"<li>{_mk(n)} {e(nereden)} → {_mk(n + 1)} {e(nereye)}</li>")
        else:
            satirlar.append(f"<li>{_mk(n)} <b>{k}</b>: {e(nereden)}</li>")
        n += p.uc_basina
    satirlar += [f"<li>{x}</li>" for x in p.metin]
    kont = f'<div class="pkont">✔ {p.kontrol}</div>' if p.kontrol else ""
    return (f'<div class="panel{" test" if p.test else ""}"><div class="pno">{no}</div>'
            f'<div class="pbas">{baslik}</div>{resim}<ul class="pmet">{"".join(satirlar)}</ul>{kont}</div>')


PANEL_CSS = """<style>
.pgrid{display:grid;grid-template-columns:1fr 1fr;gap:3mm;margin-top:3mm}
.panel{border:0.45mm solid #151515;border-radius:2.5mm;padding:2mm 2.5mm 1.5mm 2.5mm;position:relative;
 height:80mm;box-sizing:border-box;overflow:hidden;background:#fff}
.panel.test{background:#fff6d6;border-color:#b58900}
.pno{position:absolute;left:2mm;top:1.8mm;min-width:8.5mm;height:8.5mm;border-radius:4.25mm;background:#151515;
 color:#fff;font-weight:700;font-size:11pt;display:flex;align-items:center;justify-content:center;padding:0 1mm;
 box-sizing:border-box}
.panel.test .pno{background:#b58900}
.pbas{margin-left:11mm;font-size:10.5pt;font-weight:700;min-height:8.5mm;display:flex;align-items:center;
 flex-wrap:wrap;gap:0 2mm;line-height:1.15}
.kchip{display:inline-block;width:3.4mm;height:3.4mm;border-radius:0.8mm;border:0.3mm solid #151515;
 margin-right:1.2mm;vertical-align:-0.5mm}
ul.pmet{margin:1mm 0 0 0;padding-left:4mm;font-size:8.7pt;line-height:1.28}
ul.pmet li{margin-bottom:0.4mm}
.mk{display:inline-block;min-width:4.3mm;height:4.3mm;border-radius:50%;background:#e8262a;color:#fff;
 font-size:7.2pt;font-weight:700;text-align:center;line-height:4.3mm;vertical-align:0.2mm}
.pkont{font-size:8.5pt;color:#0a6b2d;font-weight:700;margin-top:0.6mm}
.tgrid{display:grid;grid-template-columns:1fr 1fr 1fr;gap:3mm;margin-top:3mm}
.tkutu{border:0.45mm solid #151515;border-radius:2.5mm;padding:2mm 3mm;font-size:8.8pt;line-height:1.3}
.tkutu h3{margin:0 0 1mm 0;font-size:10.5pt}
.tkutu p{margin:1mm 0 0 0}
.lejant{display:flex;gap:5mm;align-items:center;font-size:8.6pt;margin-top:2mm}
</style>"""


def _sayfa_ust(kod: str, bolum: str, baslik: str, etiket: str) -> str:
    return (f'<div class="ust"><div class="no" style="font-size:12pt">{kod}</div>'
            f'<div class="baslik"><div class="bolum">{e(bolum)}</div><h2>{e(baslik)}</h2></div>'
            f'<div class="etiket">{e(etiket)}</div></div>')


_LEJANT = ('<div class="lejant"><span><b style="background:#ffd400;padding:0 1.5mm">sarı parlayan</b> = bu adımda '
           'takacağın kablo</span><span><span style="opacity:.35"><b>soluk</b></span> = önceki adımlarda taktıkların'
           '</span><span>{} = kablonun uçları, metindeki numarayla aynı</span></div>').format(_mk(1) + _mk(2))


def _panel_sayfalari(kod: str, bolum: str, baslik: str, paneller: list, B: Baglam, ayak: str,
                     on_ek: str = "") -> list:
    """Paneller 4'erli sayfalara bölünür; sayfa kodu kod1, kod2 ... (data-kod hep grup kodu)."""
    harf = kod.split("-")[1]
    sayfalar = []
    for s in range(0, len(paneller), 4):
        dilim = paneller[s:s + 4]
        no_k = f"{kod}{s // 4 + 1}"
        izgara = "".join(_panel_html(f"{harf}{s + i + 1}", p, B) for i, p in enumerate(dilim))
        sayfalar.append(
            f'<section class="sayfa" data-kod="{kod}">{PANEL_CSS if not s else ""}'
            f'{_sayfa_ust(no_k, bolum, f"{baslik} ({s // 4 + 1}/{-(-len(paneller) // 4)})", "her kare = tek iş")}'
            f'{_LEJANT if not s else ""}{on_ek if not s else ""}<div class="pgrid">{izgara}</div>{ayak}</section>')
    return sayfalar


# ------------------------------------------------------------------------------------------ K-0 temel bilgi
def sayfa_temel(ayak: str) -> str:
    kutular = (
        ("1 · Breadboard'un içi", S.temel_breadboard(),
         "Bir sütundaki 5 delik içeriden bir metal şeritle bağlıdır: aynı sütuna giren iki tel birbirine "
         "bağlanmış olur. Orta kanal iki yarıyı birbirinden ayırır."),
        ("2 · Raylar (kenar sıraları)", S.temel_ray(),
         "Kenardaki uzun sıralar boydan boya bağlıdır. Bu projede ALT kenardaki çift kullanılır: KIRMIZI (+) "
         "= 3,3 V, MAVİ (−) = GND (eksi, toprak). Üst kenardaki çift boş kalır."),
        ("3 · Kablo ucu hazırlama", S.temel_soyma(),
         "Breadboard'a ve klemense girecek her ucu böyle hazırla. Kalaysız çok telli uç deliğe girmez, "
         "girerse de teller dağılıp yandaki deliğe değer."),
        ("4 · Klemens (vidalı bağlantı)", S.temel_klemens(),
         "Kirişin uçlarındaki mavi klemenslerde lehim yok: tel vidanın altına sıkıştırılır. Ni80 direnç teli "
         "lehim tutmaz, bu yüzden klemens kullanılır."),
        ("5 · Multimetre", S.temel_multimetre(),
         "Her sayfadaki sarı TEST kareleri multimetreyle yapılır. Test tutmazsa bir sonraki kareye GEÇME: "
         "son taktığın kabloyu kontrol et."),
    )
    kurallar = ("<b>Fiş takılıyken kablo takma, sökme.</b> Adaptör prizden, USB bilgisayardan çekili olsun.",
                "Her kablonun İKİ ucuna kâğıt bantla kodunu yaz (K08 …). Renk karışırsa koda bak.",
                "Pin adlarını HER ZAMAN kartın üstündeki yazıdan oku. Çizimlerdeki pin sırası tipiktir; "
                "senin kartında yer farklıysa yazıya uy.",
                "3,3 V hattına (kırmızı ray) 5 V ya da 12 V değerse ESP32, ADS1115 ve ToF yanar.",
                "Kondansatörün şeritli bacağı (−)'dir. Ters takılırsa patlar.")
    h = "".join(f'<div class="tkutu"><h3>{e(b)}</h3>{r}<p>{e(m)}</p></div>' for b, r, m in kutular)
    h += ('<div class="tkutu" style="background:#fdeeee;border-color:#b23"><h3>⚠ 5 altın kural</h3><ol style="margin:0;'
          'padding-left:4.5mm">' + "".join(f"<li style='margin-bottom:1mm'>{k}</li>" for k in kurallar) + "</ol></div>")
    return (f'<section class="sayfa" data-kod="K-0">{PANEL_CSS}'
            f'{_sayfa_ust("K-0", "9 · Kablolama – önce bunu oku", "Kablolamaya hiç bulaşmadıysan: 5 temel bilgi", "5 dakikalık okuma")}'
            f'<div class="tgrid">{h}</div>{ayak}</section>')


# ------------------------------------------------------------------------------------------ K-A hazırlık
def sayfa_hazirlik(B: Baglam, ayak: str) -> str:
    satir = []
    for kod, (nereden, nereye, adim) in NET.items():
        kes = "hazır kablo" if kod in HAZIR else f"<b>{B.boy(kod)}</b>"
        kesit = "kalın" if float(B.lej[kod][3]) >= 2.0 else "ince"
        satir.append(f'<tr><td><b>{kod}</b></td><td><span class="kchip" style="background:{B.renk_of(kod)}"></span>'
                     f'{e(B.renk_adi(kod))}</td><td>{kesit}</td><td>{kes}</td><td>{e(nereden)}</td>'
                     f'<td>→ {e(nereye)}</td><td>{e(adim)}</td></tr>')
    tablo = (f'<table class="t" style="font-size:7.6pt"><tr><th>kod</th><th>renk</th><th>kesit</th><th>kes</th>'
             f'<th>nereden</th><th>nereye</th><th>adım</th></tr>{"".join(satir)}</table>'
             '<p style="font-size:7.8pt;margin:1.5mm 0 0 0;color:#555">J1-J3 breadboard köprüleri (5-8 cm, '
             'hazır jumper olur) ve direnç/kondansatörler ⟦K-C⟧ sayfalarında.</p>')
    talimat = (
        "Tabloya göre kabloları kes. Kalın = 0,5-0,75 mm² (servo gücü), ince = 0,22 mm².",
        "Kestiğin her kablonun İKİ ucuna kâğıt bantla kodunu yaz (K08 …).",
        "Uçları 5 mm soy ve kalayla (K-0, kutu 3).",
        "Klemense ve lehime gidecek uçlara makaron geçirmeyi unutma.",
        "A0 (K12, yeşil) ile A1 (K10, mor) kablolarını birbirine hafifçe bük (≈ 2 cm'de bir tur): parazit azalır.",
        "Kesilen kabloları kodlarına göre sırayla masaya diz: K01'den K22'ye.",
    )
    dikkat = "Servo gücü (K01, K02, K21, K22) kalın kabloyla; ince jumper bu hatta kullanılmaz."
    sag = (f'<div class="kutu kontrol"><h3>Yapılacaklar</h3><ol class="talimat" style="margin:0">'
           + "".join(f"<li>{e(x)}</li>" for x in talimat) + '</ol></div>'
           f'<div class="kutu dikkat"><h3>⚠ Dikkat</h3><p>{e(dikkat)}</p></div>')
    return (f'<section class="sayfa" data-kod="K-A">'
            f'{_sayfa_ust("K-A", "9 · Kablolama", "Kablo hazırlığı: kes, etiketle, soy", "kaynak: KABLO_LEJANT")}'
            f'<div class="govde"><div class="sol">{tablo}</div><div class="sag" style="width:80mm">{sag}</div></div>'
            f'{ayak}</section>')


# ------------------------------------------------------------------------------------------ K-B harita
def _pin(x, y, etiket, sol=True, boy=2.7):
    s = f'<circle cx="{x}" cy="{y}" r="1.0" fill="#fff" stroke="#151515" stroke-width="0.35"/>'
    return s + (S.t(x - 2, y + 1, etiket, boy, hiza="end") if sol else S.t(x + 2, y + 1, etiket, boy))


def _tel(noktalar, renk, etiket="", etiket_i=None):
    s = S.kablo(S.kirik(noktalar), renk, "duz", 0.9)
    if etiket:
        i = etiket_i if etiket_i is not None else len(noktalar) // 2
        (x0, y0), (x1, y1) = noktalar[max(i - 1, 0)], noktalar[i]
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        s += (f'<rect x="{mx - 4.2:.1f}" y="{my - 2.2:.1f}" width="8.4" height="4.0" rx="0.8" fill="#fff" '
              f'stroke="{renk if renk.lower() != "#f2f2f2" else "#999"}" stroke-width="0.35"/>'
              + S.t(mx, my + 0.9, etiket, 2.6, True, hiza="middle"))
    return s


def sayfa_harita(B: Baglam, ayak: str) -> str:
    R, K = B.renk_of, S.kutu
    g = [K(3, 3, 48, 52, "KİRİŞ SOL UCU", "#fff8ec"), K(6, 10, 30, 30, "ToF kartı", "#efe3f7")]
    for ad, y in {"VIN": 16, "GND": 22, "SCL": 28, "SDA": 34}.items():
        g.append(_pin(36, y, ad))
    g += [K(6, 42, 30, 11, "sol klemens", "#e5ecfb"), _pin(36, 47, "1. yuva"), _pin(36, 51.5, "2. yuva"),
          K(3, 62, 48, 36, "KİRİŞ SAĞ UCU", "#fff8ec"), K(6, 69, 30, 11, "sağ klemens", "#e5ecfb"),
          _pin(36, 76, "2. yuva"), K(6, 84, 30, 11, "çubuk ucu", "#fbf2d5"), _pin(36, 91, "sarım"),
          K(98, 3, 62, 95, "BREADBOARD", "#f7f7f2")]
    hat = {"3V3 (kırmızı ray)": 14, "GND (mavi ray)": 26, "SCL": 38, "SDA": 50, "ADS A1": 62, "ADS A0": 74}
    for ad, y in hat.items():
        ray = S.KIRMIZI_RAY if ad.startswith("3V3") else S.MAVI_RAY if ad.startswith("GND") else "#151515"
        g.append(f'<line x1="101" y1="{y}" x2="157" y2="{y}" stroke="{ray}" stroke-width="1.3"/>')
        g.append(S.t(103, y - 1.6, ad, 2.7, True, ray))
    g += [S.t(103, 84, "ESP32: 3V3→K07, GND→K17, GPIO22→K15,", 2.4), S.t(103, 87.5, "GPIO21→K13", 2.4),
          S.t(103, 92, "ADS1115: VDD→+, GND→−, ADDR→−;", 2.4), S.t(103, 95.5, "A0 ↔ 1 MΩ ↔ − ray", 2.4)]
    gp18, gnd2 = 82, 90
    g += [_pin(160, gp18, "GPIO18", sol=False, boy=2.3), _pin(160, gnd2, "ESP GND", sol=False, boy=2.3)]
    for kod, y0, y1, xs in (("K08", 16, 14, 60), ("K18", 22, 26, 64), ("K16", 28, 38, 68), ("K14", 34, 50, 72),
                            ("K10", 47, 62, 76), ("K11", 51.5, 26, 80), ("K09", 76, 14, 84), ("K12", 91, 74, 88)):
        g.append(_tel([(37, y0), (xs, y0), (xs, y1), (101, y1)], R(kod), kod, etiket_i=1))
    g += [K(186, 3, 80, 95, "GÜÇ", "#fdeeee"), K(190, 10, 24, 14, "Adaptör 12 V", "#fff"),
          _pin(214, 16, "+", sol=False), _pin(214, 21, "−", sol=False), K(232, 10, 30, 22, "XH-M401", "#fff")]
    for ad, y in (("IN+", 16), ("IN−", 21)):
        g.append(_pin(232, y, ad, sol=False, boy=2.3))
    for ad, y in (("OUT+", 26), ("OUT−", 30)):
        g.append(_pin(262, y, ad, boy=2.3))
    g += [_tel([(215, 16), (231, 16)], R("K04"), "K04"), _tel([(215, 21), (231, 21)], R("K05"), "K05"),
          K(232, 44, 30, 16, "Kondansatör", "#fff"), S.t(234, 52, "1000 µF", 2.5),
          _pin(262, 50, "+"), _pin(262, 56, "− şerit"),
          _tel([(263, 26), (265, 26), (265, 50), (263, 50)], R("K21"), "K21", etiket_i=2),
          _tel([(263, 30), (264, 30), (264, 56), (263, 56)], R("K22")), S.t(256, 42, "K22", 2.5, True),
          K(190, 66, 30, 28, "Servo MG996R", "#fff")]
    for ad, y in (("V+", 74), ("GND", 81), ("sinyal", 88)):
        g.append(_pin(220, y, ad, sol=False, boy=2.3))
    g += [_tel([(221, 74), (240, 74), (240, 50), (231, 50)], R("K01"), "K01", etiket_i=1),
          _tel([(221, 81), (245, 81), (245, 56), (231, 56)], R("K02"), "K02", etiket_i=1),
          _tel([(221, 88), (178, 88), (178, gp18), (161, gp18)], R("K03"), "K03", etiket_i=1),
          _tel([(249, 56), (249, 96), (172, 96), (172, gnd2), (161, gnd2)], R("K06"), "K06", etiket_i=2)]
    govde = (S.svg(270, 100, "".join(g), "width:272mm;height:auto;display:block")
             + '<p style="font-size:8.5pt;margin:2mm 0 0 0;color:#333">Her çizgi bir kablo; rengi kablonun rengi, '
               'kutudaki kod kablonun etiketi. Aynı yatay hatta biten kablolar aynı noktaya (aynı ray ya da sütun) '
               'gider. Bu sayfa yalnız HARİTA: takma işini sonraki sayfalarda kare kare yapacaksın.</p>')
    ozet = ("<b>3 ayrı devre var.</b> ① GÜÇ (sağ): adaptör 12 V → XH-M401 5 V'a düşürür → kondansatör → servo. "
            "② BEYİN: ESP32 USB'den beslenir, servoya yalnız komut (K03) gönderir; K06 iki devrenin eksisini "
            "birleştirir (ortak toprak). ③ ALGILAMA (sol): direnç teli + pirinç çubuk topun yerini voltaj olarak "
            "verir, ADS1115 bu voltajı ölçer; ToF yedek sensördür.")
    return (f'<section class="sayfa" data-kod="K-B">'
            f'{_sayfa_ust("K-B", "9 · Kablolama", "Bağlantı haritası: büyük resim", "önce anla, sonra tak")}'
            f'<div class="kutu kontrol" style="margin-top:3mm;font-size:9.4pt">{ozet}</div>'
            f'<div style="margin-top:2.5mm">{govde}</div>{ayak}</section>')


# ------------------------------------------------------------------------------------------ test çizimi
def _test_uclar(a: str, b: str, ekran: str, mod: str, renk_a: str, renk_b: str):
    def ciz(_renk_of):
        g = [S.kablo("M6,14 L52,14", renk_a, "duz", 1.0),
             S.kablo("M6,30 L52,30", renk_b, "duz", 1.0),
             S.t(4, 11, a, 3.0, True), S.t(4, 27, b, 3.0, True),
             S.multimetre(84, 8, ekran, (52, 14), (52, 30), mod)]
        return "".join(g), []
    return ciz


# ------------------------------------------------------------------------------------------ gruplar
def _uclar(B: Baglam) -> list:
    R = B.renk_of
    tof_t = {"K14": ("SDA pedi (arkadan bakınca EN SOLDAKİ)", ""), "K16": ("SCL pedi (soldan 2.)", ""),
             "K18": ("GND pedi (soldan 3.)", ""), "K08": ("VIN pedi (EN SAĞDAKİ)", "")}
    return [
        Panel(lambda r: S.sahne_cubuk(r, {"K12"}, set()), S.CUBUK_GEN, S.CUBUK_YUK,
              tarif={"K12": ("K12'nin soyulmuş bakır telleri: çubuğun son 2,5 mm'si", "kirişin arkasından b klipsine")},
              metin=("K12'nin ucunu 15 mm soy, telleri yay; çubuğa TEK KAT sıkıca sar, artanı kes.",),
              kontrol="Multimetre bip: K12'nin öbür ucu ↔ çubuğun SOL ucu → ÖTMELİ."),
        Panel(lambda r: S.sahne_tof_yuzler(), S.TOF_GEN, S.TOF_YUK, baslik="ToF kartını tanı (önce bak, sonra lehimle)",
              metin=("Yazılı yüz sana baksın: alttaki 4 delik soldan <b>VIN, GND, SCL, SDA</b>.",
                     "Sağ üstteki 2 küçük ped ve sol üstteki büyük delik <b>BOŞ</b> kalır.",
                     "Kablolar ARKA yüzden lehimlenir. Kartı çevirince sıra tersine döner."),
              kontrol="Kartının üstündeki yazı çizimle aynı mı? Farklıysa kartın yazısına uy."),
        Panel(lambda r: S.sahne_tof(r, {"K14", "K16"}, set()), S.TOF_GEN, S.TOF_YUK, tarif=tof_t, uc_basina=1,
              metin=("Kartı arka yüzü sana bakacak şekilde tut. Kabloyu pedin deliğine arkadan sok, lehimle.",),
              kontrol="Lehim yandaki pede taşmadı: iki ped arasında parlak köprü yok."),
        Panel(lambda r: S.sahne_tof(r, {"K18", "K08", "C_TOF"}, {"K14", "K16"}), S.TOF_GEN, S.TOF_YUK,
              tarif=tof_t, uc_basina=1,
              metin=("100 nF'ın iki bacağını GND ve VIN pedlerine, kablolarla AYNI deliğe lehimle.",),
              kontrol="Multimetre bip: K08 ↔ K18 sürekli ÖTMEMELİ (kısa devre yok)."),
        Panel(lambda r: S.sahne_klemens("sol", r, {"TEL", "R22", "K10"}, set()), S.KLEMENS_GEN, S.KLEMENS_YUK,
              tarif={"K10": ("sol klemens 1. yuva (telle birlikte)", "tabana giden demete")},
              metin=("1. yuvaya ÜÇ şey birlikte girer: direnç telinin ucu (çift kat) + K10 + 22 Ω'un bir bacağı.",
                     "Vidayı sık, her birini ayrı ayrı hafifçe çek."),
              kontrol="Üçü de yuvada sıkı; hiçbiri çekince çıkmıyor."),
        Panel(lambda r: S.sahne_klemens("sol", r, {"K11"}, {"TEL", "R22", "K10"}), S.KLEMENS_GEN, S.KLEMENS_YUK,
              tarif={"K11": ("sol klemens 2. yuva (22 Ω'un öbür bacağıyla)", "tabana giden demete")},
              metin=("2. yuvaya: 22 Ω'un öbür bacağı + K11. Vidayı sık.",),
              kontrol="22 Ω'un gövdesi klemense değmeden havada duruyor."),
        Panel(lambda r: S.sahne_klemens("sag", r, {"TEL", "R22", "K09"}, set()), S.KLEMENS_GEN, S.KLEMENS_YUK,
              tarif={"K09": ("sağ klemens 2. yuva (22 Ω'un öbür bacağıyla)", "tabana giden demete")},
              metin=("SAĞ uçta: 1. yuvaya tel + 22 Ω'un bir bacağı (kablo YOK).",
                     "2. yuvaya 22 Ω'un öbür bacağı + K09."),
              kontrol="Sağ klemensin 1. yuvasında kablo yok, yalnız tel ve direnç bacağı."),
        Panel(_test_uclar("K10", "K11", "≈ 22 Ω", "Ω 200", R("K10"), R("K11")), 110, 44, test=True,
              baslik="TEST · kiriş uçları (fiş yok, USB yok)",
              metin=("Ω 200 kademesi: K10 ↔ K11 arası ≈ <b>22 Ω</b> (sol uçtaki direnç).",
                     "K09 ↔ K10 arası ≈ <b>29 Ω</b> (22 Ω direnç + 6,7 Ω tel).",
                     "K08 ↔ K18 ve K12 ↔ K11 bip: ÖTMEMELİ."),
              kontrol="Değerler tutuyorsa kiriş kabloları hazır; tutmuyorsa klemens vidalarını kontrol et."),
    ]


def _bb(B: Baglam) -> list:
    bb = lambda v, b, olc=None: (lambda r: S.sahne_breadboard(r, set(v), set(b), olc))
    G = S.BB_GEN, S.BB_YUK
    BP = partial(Panel, kirp=S.BB_KIRP)        # breadboard panelleri kırpık gösterilir
    U = S.bb_uclari()
    kur = ["J1", "J2", "J3", "R1M", "C_ESP", "C_ADS"]
    esp = ["K07", "K17", "K13", "K15"]
    return [
        BP(bb({"ESP", "ADS"}, set()), *G, baslik="ESP32 ve ADS1115'i breadboard'a oturt",
              metin=("ESP32 orta kanalın ÜSTÜNE biner: USB ucu sola, her pin sırasının dışında 1 boş delik kalır.",
                     "ADS1115'in pinleri kanalın hemen ALTINDAKİ sıraya; her pinin altında 4 boş delik kalır.",
                     "Pinlere eşit bastır, eğik girmesin."),
              kontrol="ESP32'nin iki pin sırası kanalın iki AYRI yanında."),
        BP(bb({"J1"}, set()), *G, metin=("ADS1115'in besleme girişi (VDD) artı raya bağlanır.",),
              kontrol="Jumper'ın iki ucu da deliğe tam oturdu."),
        BP(bb({"J2", "J3"}, {"J1"}), *G,
              metin=("ADS1115'in GND'si ve ADDR'si eksi raya. ADDR'nin GND'ye bağlanması adresi 0x48 yapar.",),
              kontrol="J2 ve J3 MAVİ raya gitti (kırmızıya değil)."),
        BP(bb({"R1M"}, ["J1", "J2", "J3"]), *G, baslik="1 MΩ direnç: A0 ↔ eksi ray",
              metin=("Bir bacak ADS1115'in A0 sütunundaki boş deliğe, öbür bacak mavi (−) raya.",
                     "Görevi: top çubuktan kalkınca A0'ı sıfıra çeker. Yönü yoktur, ters takılabilir.",
                     "Renk kodu: kahverengi-siyah-yeşil (1 MΩ)."),
              kontrol="Multimetre Ω (2M): A0 sütunu ↔ mavi ray ≈ 1 MΩ."),
        BP(bb({"C_ESP", "C_ADS"}, ["J1", "J2", "J3", "R1M"]), *G, baslik="2 × 100 nF: kırmızı ray ↔ mavi ray",
              metin=("Biri ESP32'nin, biri ADS1115'in yanında: bir bacak kırmızı raya, öbürü mavi raya.",
                     "Küçük seramik kondansatör (üstünde 104 yazar). Yönü yoktur; gürültüyü süzer."),
              kontrol="İki kondansatör de raylar arasında; bacaklar başka bir yere değmiyor."),
        BP(bb(set(), kur, (U["C_ADS"][0], U["C_ADS"][1], "OL", "bip")), *G, test=True,
              baslik="TEST 1 · kısa devre yok mu? (USB TAKILI DEĞİL)",
              metin=("Multimetre bip kademesi: kırmızı prob kırmızı raya, siyah prob mavi raya.",
                     "<b>ÖTMEMELİ</b>, ekranda OL / 1 yazmalı. (İlk anda kısa bir bip olabilir: kondansatör dolar.)"),
              kontrol="Sürekli ötüyorsa DUR: J1/J2 ya da kondansatör yanlış raya girmiş."),
        BP(bb({"K07"}, kur), *G, metin=("ESP32'nin 3,3 V çıkışı artık kırmızı rayı besler.",),
              kontrol="K07 kırmızı (+) raya girdi; 5V yazan pine DEĞİL, 3V3 yazan pine bağlı."),
        BP(bb({"K17"}, kur + ["K07"]), *G, metin=("Bu, breadboard'un eksisini ESP32'nin eksisine bağlar.",),
              kontrol="K17 mavi (−) raya girdi."),
        BP(bb({"K13"}, kur + ["K07", "K17"]), *G,
              metin=("SDA = veri hattı. ESP32 ile ADS1115 bu hattan konuşur.",),
              kontrol="Kartın üstünde 21 / G21 / D21 yazan pin."),
        BP(bb({"K15"}, kur + ["K07", "K17", "K13"]), *G,
              metin=("SCL = saat hattı. K13'ün hemen yanındaki ADS sütununa gider.",),
              kontrol="Kartın üstünde 22 / G22 / D22 yazan pin. K13 ile K15 çaprazlanmadı."),
        BP(bb(set(), kur + esp, (U["C_ESP"][0], U["C_ESP"][1], "3.30", "V⎓ 20")), *G, test=True,
              baslik="TEST 2 · 3,3 V geliyor mu? (USB TAKILI)",
              metin=("ESP32'ye USB kablosunu tak (bilgisayara). Multimetre V⎓ 20.",
                     "Kırmızı prob kırmızı raya, siyah prob mavi raya: <b>≈ 3,3 V</b> (3,2-3,4).",
                     "Sonra USB'yi ÇEK. Kiriş kabloları fiş çekiliyken takılır."),
              kontrol="0 V ise K07/K17'yi, 5 V ise K07'nin 5V pinine girip girmediğini kontrol et."),
        BP(bb({"K08", "K18"}, kur + esp), *G, metin=("ToF sensörünün beslemesi: artı ve eksi raya.",),
              kontrol="K08 kırmızıya, K18 maviye (etiketlere bak, renge değil)."),
        BP(bb({"K14", "K16"}, kur + esp + ["K08", "K18"]), *G,
              metin=("ToF de aynı veri hatlarını kullanır: K14 SDA'ya, K16 SCL'ye, ESP32 kablolarıyla AYNI sütunlara.",),
              kontrol="SDA sütununda K13 + K14, SCL sütununda K15 + K16 var."),
        BP(bb({"K09", "K11"}, kur + esp + ["K08", "K18", "K14", "K16"]), *G,
              metin=("Direnç telinin iki ucu: K09 artıya (sağ uç), K11 eksiye (sol uç).",),
              kontrol="K09 kırmızı raya, K11 mavi raya."),
        BP(bb({"K12", "K10"}, kur + esp + ["K08", "K18", "K14", "K16", "K09", "K11"]), *G,
              metin=("Ölçüm kabloları, yan yana sütunlar. İkisini birbirine hafifçe bükülü bırak.",),
              kontrol="A0 sütununda K12 + 1 MΩ bacağı, A1 sütununda K10 var."),
        BP(bb(set(), kur + esp + ["K08", "K18", "K14", "K16", "K09", "K11", "K12", "K10"],
                 (S.delik(S.ads_sutun("A1"), "i"), S.ray(46, "-"), "1.43", "V⎓ 20")), *G, test=True,
              baslik="TEST 3 · tel zinciri (USB TAKILI)",
              metin=("USB'yi tak. Siyah prob mavi rayda kalsın.",
                     "Kırmızı prob A1 sütununa: <b>≈ 1,4 V</b>. Kırmızı raya: ≈ 3,3 V.",
                     "Bitince USB'yi çek."),
              kontrol="A1 ≈ 1,4 V ise tel ve 22 Ω'lar doğru bağlı (hesap: rapor.md, 500 mm 28 GA tel)."),
    ]


def _guc(B: Baglam) -> list:
    gc = lambda v, b, olc=None: (lambda r: S.sahne_guc(r, set(v), set(b), olc))
    G = S.GUC_GEN, S.GUC_YUK
    bbtum = ["J1", "J2", "J3", "R1M", "C_ESP", "C_ADS", "K07", "K17", "K13", "K15",
             "K08", "K18", "K14", "K16", "K09", "K11", "K12", "K10"]
    return [
        Panel(gc(set(), set(), ("ad_arti", "ad_eksi", "+12.0", "V⎓ 20")), *G, test=True,
              baslik="Adaptörün artısını bul (K04 / K05)",
              metin=("Kesik iki tel birbirine DEĞMESİN. Adaptörü prize tak; probları iki tele değdir.",
                     "Ekranda <b>+12</b> görürsen kırmızı probun değdiği tel (+)'dır; <b>−12</b> görürsen tersidir.",
                     "Adaptörü çek. (+) tele kırmızı bant sar: K04. Öbürü K05."),
              kontrol="(+) tel işaretlendi, adaptör prizden çekildi."),
        Panel(gc({"K04", "K05", "XH"}, set()), *G, metin=("XH-M401'in GİRİŞ (IN) klemensine: vidayı gevşet, sok, sık.",),
              kontrol="IN+ ve IN− karışmadı; IN tarafı, OUT tarafı DEĞİL."),
        Panel(gc({"XH"}, {"K04", "K05"}, ("out_arti", "out_eksi", "5.10", "V⎓ 20")), *G, test=True,
              baslik="XH-M401 çıkışını 5,0-5,2 V'a ayarla (servo YOK)",
              metin=("Adaptörü tak. Probları OUT+ (kırmızı) ve OUT− (siyah) vidalarına değdir.",
                     "Mavi ayar vidasını küçük tornavidayla yavaşça çevir; ekranda <b>5,0-5,2 V</b> görünce dur.",
                     "Voltaj ters yönde değişirse öbür yöne çevir. Adaptörü çek."),
              kontrol="Ekranda 5,0-5,2 V. 6 V'un üstüne çıktıysa servo bağlamadan önce düşür."),
        Panel(gc({"K21", "K22", "KOND"}, {"K04", "K05"}), *G,
              metin=("Gövdedeki açık renkli ŞERİT (−) bacağı gösterir. Lehimle, makaron çek.",),
              kontrol="Şeritli bacakta K22 var (ters takılan kondansatör patlar)."),
        Panel(gc({"K01", "K02", "SERVO"}, {"K04", "K05", "K21", "K22"}), *G,
              metin=("Lehimle, makaron çek. Servo konnektörünü henüz TAKMA (güç testi B'de).",),
              kontrol="(+) bacakta K21 + K01, (−) bacakta K22 + K02."),
        Panel(lambda r: S.sahne_breadboard(r, {"K03", "K06"}, set(bbtum)), S.BB_GEN, S.BB_YUK, kirp=S.BB_KIRP,
              metin=("K06 olmazsa servo ESP32'nin komutunu anlamaz (ortak toprak).",),
              kontrol="K06, K17'nin olduğu GND pininde DEĞİL; başka bir GND pininde."),
        Panel(gc(set(), ["K04", "K05", "K21", "K22", "K01", "K02", "K03", "K06"], ("k_arti", "k_eksi", "5.10", "V⎓ 20")),
              *G, test=True, baslik="TEST · güç hattı (servo konnektörü TAKILI DEĞİL)",
              metin=("Önce fişsiz, bip kademesi: kondansatörün (+) ↔ (−) bacağı ÖTMEMELİ.",
                     "Sonra adaptörü tak, V⎓ 20: (+) ↔ (−) arası <b>5,0-5,2 V</b>. Adaptörü çek.",
                     "Devamı: Güç testi A ve B adımları."),
              kontrol="İki ölçüm de tuttu: güç hattı hazır."),
    ]


def gruplar(lej: dict, kesim_cm, renk: dict, ayak: str) -> dict:
    """{'giris': [...], 'uclar': [...], 'bb': [...], 'guc': [...]} HTML <section> dizgeleri."""
    B = Baglam(lej, kesim_cm, renk)
    return {
        "giris": [sayfa_temel(ayak), sayfa_hazirlik(B, ayak), sayfa_harita(B, ayak)],
        "uclar": _panel_sayfalari("K-U", "9 · Kablolama – kiriş uçları (tezgâhta)", "Kiriş uçlarının kabloları",
                                  _uclar(B), B, ayak),
        "bb": _panel_sayfalari("K-C", "9 · Kablolama – breadboard", "Breadboard kare kare", _bb(B), B, ayak),
        "guc": _panel_sayfalari("K-G", "9 · Kablolama – güç hattı", "Güç hattı kare kare", _guc(B), B, ayak),
    }
