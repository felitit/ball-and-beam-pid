"""Montaj kılavuzu: kirişten inen 8 kablo (demet) sayfaları K-D. Resimler 3B montaj modelinden çizilir, duraklar
3B noktaların resimdeki izdüşümüyle numaralanır (kilavuz_render.ciz noktalar=...). kilavuz.py çağırır.

Kaynak: kilavuz_adimlar adım 31-32 (kablolama §6.1, SPEC §8), parça konumları montaj_meshleri sınır kutuları.
"""

import html
import os

import kilavuz_adimlar as A
import kilavuz_kablo_sahne as S

e = html.escape

SOL_GRUP = ("K08", "K18", "K16", "K14", "K10", "K11")
SAG_GRUP = ("K09", "K12")
SOL_RENK, SAG_RENK, ORTAK_RENK = "#7b2fb5", "#0f8a3c", "#151515"
BOYUT = (2000, 1150)

# kodun sade anlatımı: nereden başlar
NEREDEN = {
    "K08": "ToF kartı, VIN pedi", "K18": "ToF kartı, GND pedi", "K16": "ToF kartı, SCL pedi",
    "K14": "ToF kartı, SDA pedi", "K10": "sol klemens, 1. yuva", "K11": "sol klemens, 2. yuva",
    "K09": "sağ klemens, 2. yuva", "K12": "pirinç çubuğun sağ ucu",
}


def _kutu_nokta(pd, yer="orta"):
    b = pd.GetBounds()
    x, y, z = (b[0] + b[1]) / 2, (b[2] + b[3]) / 2, (b[4] + b[5]) / 2
    return {"orta": (x, y, z), "ust": (x, y, b[5]), "alt": (x, y, b[4]), "on": (x, b[2], z)}[yer]


# (etiket, renk, mesh adı, kutunun neresi, yazı, yazı kayması px)
UST_DURAKLAR = (
    ("1", SOL_RENK, "uc_blok_tof", "ust", "SOL UÇ: ToF + sol klemens", (-40, -70)),
    ("2", SOL_RENK, "kablo_klips_b_1", "on", "uçtaki klips", (-260, 30)),
    ("3", SOL_RENK, "kablo_klips_a_1", "on", "", (0, 0)),
    ("4", SOL_RENK, "kablo_klips_a_2", "on", "", (0, 0)),
    ("1", SAG_RENK, "uc_blok_tampon", "ust", "SAĞ UÇ: çubuk + sağ klemens", (-420, -70)),
    ("2", SAG_RENK, "kablo_klips_b_2", "on", "uçtaki klips", (-150, 70)),
    ("3", SAG_RENK, "kablo_klips_a_4", "on", "", (0, 0)),
    ("4", SAG_RENK, "kablo_klips_a_3", "on", "", (0, 0)),
    ("5", ORTAK_RENK, "kablo_dikme", "ust", "dikme (kablo kulesi)", (-330, -10)),
    ("6", ORTAK_RENK, "kablo_gromet_g1", "ust", "G1 deliği: tabanın altına", (-430, 50)),
)
ALT_DURAKLAR = (
    ("6", ORTAK_RENK, "kablo_gromet_g1", "alt", "G1: dikmeden iner", (-150, 150)),
    ("7", ORTAK_RENK, "kablo_alt_tutucu_1", "alt", "C tutucu 1", (-120, -150)),
    ("8", ORTAK_RENK, "kablo_alt_tutucu_2", "alt", "C tutucu 2", (-60, 170)),
    ("9", ORTAK_RENK, "kablo_gromet_g2a", "alt", "G2a: yukarı, breadboard'a", (40, -160)),
)
YON = ((0.0, -75.0, 0.0, "ÖN · SEN BURADA DUR"), (0.0, 75.0, 0.0, "ARKA"),
       (-360.0, 0.0, 0.0, "SOL"), (360.0, 0.0, 0.0, "SAĞ"))


def _ciz(c, dosya: str, g, duraklar, ekstra=()) -> dict:
    noktalar = [_kutu_nokta(c.m[m], yer) for _, _, m, yer, _, _ in duraklar] + [p[:3] for p in ekstra]
    px = c.sahne_ciz(list(c.m), [], g, dosya, BOYUT, tuple(noktalar))
    return {"dosya": dosya, "px": px}


def resimler(c, klasor: str) -> dict:
    """3B resimleri çizer, durakların piksel konumlarını döndürür (kilavuz.main çağırır)."""
    ust = _ciz(c, os.path.join(klasor, "demet_genel.png"),
               A.Gorsel(gorus="iso", pay=1.04, kablolar=A.KIRIS_KABLOLARI), UST_DURAKLAR, YON)
    kiris_parca = ("kiris", "uc_blok_tof", "uc_blok_tampon", "kablo_klips_a_1", "kablo_klips_a_2", "kablo_klips_a_3",
                   "kablo_klips_a_4", "kablo_klips_b_1", "kablo_klips_b_2", "klemens_arti", "klemens_eksi",
                   "tof_halka", "tof_VL53L0X_kart", "kablo_dikme", "mentese_kule_eksi", "mentese_kule_arti",
                   "tampon_pedi_kiris")
    on = _ciz(c, os.path.join(klasor, "demet_on.png"),
              A.Gorsel(gorus="on", pay=1.03, sadece=kiris_parca, kablolar=A.KIRIS_KABLOLARI), UST_DURAKLAR[:9])
    alt = _ciz(c, os.path.join(klasor, "demet_alt.png"),
               A.Gorsel(gorus="alt", pay=1.35, kablolar=A.KIRIS_KABLOLARI,
                        odak=("kablo_gromet_g1", "kablo_gromet_g2a", "kablo_alt_tutucu_1", "kablo_alt_tutucu_2")),
               ALT_DURAKLAR)
    return {"ust": ust, "on": on, "alt": alt}


# ------------------------------------------------------------------------------------------ HTML
def _isaretli_resim(bilgi: dict, duraklar, yon: bool, url, yukseklik_mm: float, olcek: float = 1.0) -> str:
    W, H = bilgi.get("boyut", BOYUT)
    k = olcek
    g = []
    for (no, renk, _, _, yazi, (dx, dy)), (x, y) in zip(duraklar, bilgi["px"]):
        if yazi:
            w = len(yazi) * 17 * k + 24 * k
            lx, ly = min(max(x + dx * k, 8), W - w - 8), min(max(y + dy * k, 32 * k), H - 30 * k)  # resim içinde kalsın
            g.append(f'<line x1="{x:.0f}" y1="{y:.0f}" x2="{lx + w / 2:.0f}" y2="{ly:.0f}" stroke="{renk}" '
                     f'stroke-width="{3 * k:.1f}"/>')
            g.append(f'<rect x="{lx:.0f}" y="{ly - 24 * k:.0f}" width="{w:.0f}" height="{44 * k:.0f}" rx="8" '
                     f'fill="#fff" stroke="{renk}" stroke-width="{4 * k:.1f}"/>'
                     f'<text x="{lx + 12 * k:.0f}" y="{ly + 8 * k:.0f}" font-size="{30 * k:.0f}" font-weight="700" '
                     f'fill="{renk}">{e(yazi)}</text>')
        g.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{26 * k:.0f}" fill="{renk}" stroke="#fff" '
                 f'stroke-width="{5 * k:.1f}"/><text x="{x:.0f}" y="{y + 12 * k:.0f}" font-size="{34 * k:.0f}" '
                 f'font-weight="700" fill="#fff" text-anchor="middle">{no}</text>')
    if yon:
        for (_, _, _, yazi), (x, y) in zip(YON, bilgi["px"][len(duraklar):]):
            w = len(yazi) * 21 + 30
            g.append(f'<rect x="{x - w / 2:.0f}" y="{y - 26:.0f}" width="{w}" height="50" rx="10" fill="#151515"/>'
                     f'<text x="{x:.0f}" y="{y + 10:.0f}" font-size="34" font-weight="700" fill="#ffd400" '
                     f'text-anchor="middle">{e(yazi)}</text>')
    return (f'<svg viewBox="0 0 {W} {H}" style="height:{yukseklik_mm}mm;width:auto;max-width:100%;display:block;'
            f'margin:0 auto" font-family="Segoe UI, DejaVu Sans, Arial">'
            f'<image href="{url(bilgi["dosya"])}" x="0" y="0" width="{W}" height="{H}"/>{"".join(g)}</svg>')


def _mk(no, renk) -> str:
    return (f'<span style="display:inline-block;min-width:4.6mm;height:4.6mm;border-radius:50%;background:{renk};'
            f'color:#fff;font-size:7.5pt;font-weight:700;text-align:center;line-height:4.6mm">{no}</span>')


def _ust(kod, baslik) -> str:
    return (f'<div class="ust"><div class="no" style="font-size:12pt">{kod}</div><div class="baslik">'
            f'<div class="bolum">9 · Kablolama – kirişten inen kablolar</div><h2>{e(baslik)}</h2></div>'
            f'<div class="etiket">resimler 3B modelden</div></div>')


def _rota_listesi() -> str:
    s, g, o = (lambda n: _mk(n, SOL_RENK)), (lambda n: _mk(n, SAG_RENK)), (lambda n: _mk(n, ORTAK_RENK))
    return (
        f'<div class="tkutu" style="border-color:{SOL_RENK}"><h3 style="color:{SOL_RENK}">SOL GRUP · 6 kablo</h3>'
        f'<p>ToF kartından 4 (K08, K18, K16, K14) + sol klemensten 2 (K10, K11).</p>'
        f'<p>{s(1)} sol uçtan çıkar → {s(2)} uçtaki klipse → {s(3)} kirişin ortasından 18 cm soldaki klipse → '
        f'{s(4)} 7 cm soldaki klipse → {o(5)} dikmeye.</p></div>'
        f'<div class="tkutu" style="border-color:{SAG_RENK}"><h3 style="color:{SAG_RENK}">SAĞ GRUP · 2 kablo</h3>'
        f'<p>Sağ klemensten K09 + pirinç çubuktan K12.</p>'
        f'<p>{g(1)} sağ uçtan çıkar (küçük U dönüşü) → {g(2)} uçtaki klipse → {g(3)} ortadan 18 cm sağdaki klipse → '
        f'{g(4)} 7 cm sağdaki klipse → {o(5)} dikmeye.</p></div>'
        f'<div class="tkutu"><h3>ORTAK YOL · 8 kablo birlikte</h3>'
        f'<p>{o(5)} dikmenin içinden aşağı → {o(6)} G1 deliğinden tabanın altına → {o(7)} {o(8)} iki C tutucudan → '
        f'{o(9)} G2a deliğinden yukarı → breadboard (⟦K-C⟧).</p></div>')


def _klips_dizilim(renk_of) -> str:
    """Klips halkasında 3×3 dizilim (adım 31): üst K12-K10-K09, orta K11-boş-K18, alt K08-K14-K16."""
    d = (("K12", "K10", "K09"), ("K11", "", "K18"), ("K08", "K14", "K16"))
    g = ['<circle cx="30" cy="30" r="27" fill="#eee" stroke="#151515" stroke-width="1"/>']
    for i, sira in enumerate(d):
        for j, kod in enumerate(sira):
            x, y = 15 + j * 15, 13 + i * 15
            if kod:
                g.append(f'<circle cx="{x}" cy="{y}" r="5.5" fill="{renk_of(kod)}" stroke="#151515" stroke-width="0.6"/>')
                g.append(S.t(x, y + 10, kod, 3.4, True, "#151515", "middle"))
            else:
                g.append(f'<circle cx="{x}" cy="{y}" r="5.5" fill="#fff" stroke="#999" stroke-width="0.5" '
                         f'stroke-dasharray="1.5 1"/>')
    return S.svg(60, 62, "".join(g), "width:32mm;height:auto;display:block;margin:0 auto")


def sayfalar(bilgi: dict, renk_of, boy, ayak: str, url) -> list:
    """K-D1 (yönler + genel yol), K-D2 (kiriş üstü), K-D3 (taban altı + tablo). bilgi: resimler() çıktısı."""
    if not bilgi:
        return []
    css = ('<style>.dgrid2{display:grid;grid-template-columns:1fr 1fr 1fr;gap:3mm;margin-top:2.5mm}'
           '.tkutu p{margin:1mm 0 0 0}</style>')
    yon = (f'<div class="kutu kontrol" style="margin-top:2.5mm;font-size:10pt;line-height:1.35">'
           f'<b>Yönler (kılavuzun her yerinde aynı):</b> makinenin <b>ÖNÜNDE</b> dur; servo ve ön kablo oluğu sana '
           f'baksın, ESP32 ile breadboard arkada kalsın. Senin solun = <b>SOL uç</b> (ToF kartının olduğu uç), sağın = '
           f'<b>SAĞ uç</b> (tampon ve servo tarafı). Eski çizimlerde geçen <b>−x = sol, +x = sağ, −y = ön, +y = arka</b>.'
           f'</div>')
    s1 = (f'<section class="sayfa" data-kod="K-D">{css}{_ust("K-D1", "Kirişten inen 8 kablo: yönler ve yol")}{yon}'
          f'<div style="margin-top:2mm">{_isaretli_resim(bilgi["ust"], UST_DURAKLAR, True, url, 98)}</div>'
          f'<div class="dgrid2">{_rota_listesi()}</div>{ayak}</section>')
    on_metin = (
        "Kabloları uçlardan başlayarak klipslere bastır; her klips halkası kabloyu kirişin ÖN yüzünde tutar.",
        "Klipsler arası kablo hafif bol kalsın: kiriş ±10° oynadığında gerilmemeli, sarkıp bilyeye de değmemeli.",
        "Son klipsten sonra (sol ve sağ grup ayrı ayrı) yumuşak bir yayla dikmenin tepesine in; keskin kıvrım yok.",
        "Halkada 3×3 dizilim: ölçüm kabloları K12 (çubuk) ile K10 yan yana ve hafifçe bükülü.",
    )
    s2 = (f'<section class="sayfa" data-kod="K-D">{css}{_ust("K-D2", "Kiriş üstü: uçtan klipslere, klipsten dikmeye")}'
          f'<div style="margin-top:3mm">{_isaretli_resim(bilgi["on"], UST_DURAKLAR[:9], False, url, 104)}</div>'
          f'<p style="font-size:8.5pt;color:#555;margin:1mm 0 0 0;text-align:center">Önden bakış: yalnız kiriş, '
          f'klipsler, dikme ve 8 kablo gösteriliyor.</p>'
          f'<div style="display:flex;gap:4mm;margin-top:2.5mm"><div class="tkutu" style="flex:1"><h3>Yapılacaklar</h3>'
          f'<ol style="margin:0;padding-left:5mm">{"".join(f"<li>{e(x)}</li>" for x in on_metin)}</ol></div>'
          f'<div class="tkutu" style="width:60mm;flex:none;text-align:center"><h3>Klips halkasında dizilim</h3>'
          f'{_klips_dizilim(renk_of)}<p style="font-size:8pt">önden bakınca</p></div>'
          f'<div class="kutu kontrol" style="width:62mm;flex:none"><h3>✔ Kontrol</h3><p>Kirişi elle iki yana '
          f'±10° oynat: kablo kirişi çekmiyor, kuleye ve mile sürtmüyor, bilye yoluna girmiyor.</p></div></div>'
          f'{ayak}</section>')
    satir = "".join(
        f'<tr><td><span class="kchip" style="background:{renk_of(k)}"></span><b>{k}</b></td><td>{e(NEREDEN[k])}</td>'
        f'<td style="color:{SOL_RENK if k in SOL_GRUP else SAG_RENK}"><b>{"SOL" if k in SOL_GRUP else "SAĞ"}</b></td>'
        f'<td>{e(boy(k))}</td></tr>' for k in SOL_GRUP + SAG_GRUP)
    alt_metin = (
        "Montajı ters ÇEVİRME: tabanı ön kenarı tezgâhtan ~10 cm taşacak şekilde kaydır, alttan eriş.",
        "Dikmenin alt penceresinden çıkan demeti G1 deliğinden aşağı it.",
        "Alt yüzde iki C tutucudan geçir; tutucu kabloyu tabana yaslı tutar.",
        "G2a deliğinden yukarı çıkar: kablolar breadboard'un önünde belirir. Uçları ⟦K-C⟧ sayfalarına göre tak.",
    )
    s3 = (f'<section class="sayfa" data-kod="K-D">{css}{_ust("K-D3", "Tabanın altı: G1 → G2a, sonra breadboard")}'
          f'<div class="govde" style="height:auto"><div class="sol">'
          f'{_isaretli_resim(bilgi["alt"], ALT_DURAKLAR, False, url, 100)}'
          f'<p style="font-size:8.5pt;color:#555;margin:1mm 0 0 0;text-align:center">Alttan bakış (tabanın altı); '
          f'ön kenar resmin üstünde.</p></div>'
          f'<div class="sag" style="width:92mm"><div class="tkutu"><h3>Yapılacaklar</h3><ol style="margin:0;'
          f'padding-left:5mm">{"".join(f"<li>{x}</li>" for x in alt_metin)}</ol></div>'
          f'<table class="t" style="font-size:8pt"><tr><th>kablo</th><th>nereden başlar</th><th>grup</th>'
          f'<th>boy</th></tr>{satir}</table></div></div>{ayak}</section>')
    return [s1, s2, s3]
