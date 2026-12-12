"""Montaj kılavuzu: kiriş üstündeki ölçüm devresi sayfaları K-T (tel, çubuk, bilye, 22 Ω'lar; hangi uca ne gelir).

Kaynak: docs/mekanik/kablolama.md §1.2 (zincir: 3V3 - 22 Ω - tel - 22 Ω - GND, A0 = çubuk, A1 = telin alt ucu,
1 MΩ çekme) ve §9 madde 9 (tel üst ucu ≈ 1,87 V, alt ucu ≈ 1,43 V, bilye ortada çubuk ≈ 1,65 V, bilye yokken ≈ 0 V).
Konumlar montaj modelinden: tel ön rayın sırtında (y ≈ −4), çubuk arka olukta (y ≈ +4), Ø14 bilye ikisine de değer.
"""

import html
import os

import kilavuz_adimlar as A
import kilavuz_kablo_demet as KD
import kilavuz_kablo_sahne as S

e = html.escape
TEL_RENK, CUBUK_RENK = "#8c8c8c", "#d9ad3a"
MAVI, TURUNCU, KOYU = "#1b4fe0", "#e07a10", "#151515"


# ------------------------------------------------------------------------------------------ 3B resimler
def _ciz(c, dosya, g, duraklar, boyut=KD.BOYUT) -> dict:
    px = c.sahne_ciz(list(c.m), [], g, dosya, boyut, tuple(d[2] for d in duraklar))
    return {"dosya": dosya, "px": px, "boyut": boyut}


KESIT = (
    ("1", TURUNCU, (0.0, -4.0, 141.6), None, "Ni80 direnç teli (ön rayın sırtında)", (-760, 160)),
    ("2", "#9a7400", (0.0, 4.0, 140.0), None, "pirinç çubuk (arka olukta)", (120, 170)),
    ("3", KOYU, (0.0, 0.0, 155.6), None, "bilye: ikisine BİRDEN değer", (90, -60)),
)
GENEL = (
    ("1", MAVI, (-270.0, -10.0, 147.0), None, "sol klemens: K10 + K11", (-80, -150)),
    ("2", MAVI, (270.0, -10.0, 147.0), None, "sağ klemens: K09", (-360, -150)),
    ("3", "#0f8a3c", (252.0, 4.0, 141.5), None, "çubuğun sağ ucu: K12", (-420, 120)),
    ("4", "#b22", (-250.0, 4.0, 141.5), None, "çubuğun sol ucu: BOŞ", (40, 130)),
)


def resimler(c, klasor: str) -> dict:
    kesit = ("tasiyici_arti", "tasiyici_eksi", "iletken_cubuk_3mm", "tel_Ni80_0.32mm", "bilye", "kiris")
    k = _ciz(c, os.path.join(klasor, "kiris_kesit.png"),
             A.Gorsel(gorus="yan", pay=2.2, sadece=kesit, odak=("bilye",)), KESIT)
    genel = ("tasiyici_arti", "tasiyici_eksi", "iletken_cubuk_3mm", "tel_Ni80_0.32mm", "bilye", "kiris",
             "klemens_arti", "klemens_eksi", "tel_kelepce_arti", "tel_kelepce_eksi", "uc_blok_tof", "uc_blok_tampon")
    g = _ciz(c, os.path.join(klasor, "kiris_uclar.png"),
             A.Gorsel(gorus="iso", pay=1.02, sadece=genel, kablolar=("K09", "K10", "K11", "K12")), GENEL, (2400, 1000))
    return {"kesit": k, "genel": g}


# ------------------------------------------------------------------------------------------ devre şeması (SVG)
def _direnc(x, y, yaz) -> str:
    return (f'<rect x="{x - 4}" y="{y - 1.4}" width="8" height="2.8" rx="1.2" fill="#e8d1a3" stroke="{KOYU}" '
            f'stroke-width="0.3"/>' + S.t(x + 5, y + 1, yaz, 2.3, True, KOYU))


def _sema(renk_of) -> str:
    t, g = S.t, []
    g.append('<defs><linearGradient id="vgrad" x1="0" x2="1" y1="0" y2="0">'
             '<stop offset="0" stop-color="#3b6fe0"/><stop offset="1" stop-color="#e8452a"/></linearGradient></defs>')
    x0, x1, yt, yc = 40.0, 170.0, 70.0, 48.0      # tel (ön) ve çubuk (arka) hatları
    g.append(t(4, 6, "Kirişe ÜSTTEN bakış (ön aşağıda)", 3.4, True))
    g.append(f'<rect x="{x0}" y="{yt + 2.2}" width="{x1 - x0}" height="3.2" fill="url(#vgrad)" opacity="0.85"/>')
    g.append(t(105, yt + 9.6, "telin üstünde voltaj soldan sağa düzgün artar", 2.6, False, "#555", "middle"))
    g.append(f'<line x1="{x0}" y1="{yt}" x2="{x1}" y2="{yt}" stroke="{TEL_RENK}" stroke-width="1.1"/>')
    g.append(f'<line x1="{x0 - 4}" y1="{yc}" x2="{x1 + 4}" y2="{yc}" stroke="{CUBUK_RENK}" stroke-width="3.2" '
             f'stroke-linecap="round"/>')
    g.append(t(x0 + 2, yt - 2, "Ni80 direnç teli (ön ray)", 2.8, True, "#555"))
    g.append(t(x0 + 2, yc - 3.4, "pirinç çubuk (arka oluk)", 2.8, True, "#8a6a00"))
    bx = 118.0
    g.append(f'<circle cx="{bx}" cy="{(yt + yc) / 2}" r="{(yt - yc) / 2 + 0.3}" fill="#d0d0d0" stroke="{KOYU}" '
             f'stroke-width="0.5"/>')
    g.append(t(bx, (yt + yc) / 2 + 1.2, "bilye", 3.0, True, KOYU, "middle"))
    for y in (yc + 1.6, yt - 0.6):
        g.append(f'<circle cx="{bx}" cy="{y}" r="1.1" fill="#ffd400" stroke="{KOYU}" stroke-width="0.3"/>')
    g.append(t(bx + 13, (yt + yc) / 2 - 1, "sarı = temas noktası:", 2.4, True))
    g.append(t(bx + 13, (yt + yc) / 2 + 2.6, "bilye teli çubuğa bağlar", 2.4))
    g.append(t(x1 - 8, yt + 15, "sağ uç ≈ 1,87 V", 3.0, True, "#c0392b", "middle"))
    g.append(t(x0 + 10, yt + 15, "sol uç ≈ 1,43 V", 3.0, True, "#2a5bd7", "middle"))
    g.append(t(bx, yc - 8, "çubuk ≈ bilyenin altındaki tel voltajı", 2.5, True, "#8a6a00", "middle"))
    g.append(t(bx, yc - 4.6, "(bilye ortadaysa ≈ 1,65 V)", 2.5, False, "#8a6a00", "middle"))
    for x, ad in ((x0 - 14, "SOL"), (x1 + 2, "SAĞ")):
        g.append(S.kutu(x, yt - 4, 12, 8, "", "#2f6fd0", KOYU, 1))
        g.append(t(x + 6, yt + 0.9, ad, 2.2, True, "#fff", "middle"))
        g.append(t(x + 6, yt - 5.5, "klemens", 2.2, True, "#2f6fd0", "middle"))
    g.append(f'<line x1="{x0 - 2}" y1="{yt}" x2="{x0}" y2="{yt}" stroke="{TEL_RENK}" stroke-width="1.1"/>'
             f'<line x1="{x1}" y1="{yt}" x2="{x1 + 2}" y2="{yt}" stroke="{TEL_RENK}" stroke-width="1.1"/>')
    # sağ: tel → 22 Ω → K09 → 3,3 V
    g.append(S.kablo(S.kirik([(x1 + 14, yt), (x1 + 20, yt), (x1 + 20, 92)]), "#777", "duz", 0.4))
    g.append(_direnc(x1 + 20, 82, "22 Ω"))
    g.append(S.kablo(S.kirik([(x1 + 20, 92), (x1 + 20, 101)]), renk_of("K09"), "duz", 1.0))
    g.append(t(x1 + 20, 105.5, "K09 → 3,3 V", 2.8, True, KOYU, "middle"))
    g.append(t(x1 + 20, 109, "(kırmızı ray)", 2.4, False, "#c0392b", "middle"))
    # sol: tel → K10 → A1 ; tel → 22 Ω → K11 → GND
    g.append(S.kablo(S.kirik([(x0 - 14, yt + 2), (x0 - 24, yt + 2), (x0 - 24, 101)]), renk_of("K10"), "duz", 1.0))
    g.append(t(x0 - 24, 105.5, "K10 → ADS A1", 2.8, True, KOYU, "middle"))
    g.append(S.kablo(S.kirik([(x0 - 8, yt + 4), (x0 - 8, 92)]), "#777", "duz", 0.4))
    g.append(_direnc(x0 - 8, 86, "22 Ω"))
    g.append(S.kablo(S.kirik([(x0 - 8, 92), (x0 - 8, 101)]), renk_of("K11"), "duz", 1.0))
    g.append(t(x0 - 4, 105.5, "K11 → GND", 2.8, True, KOYU, "start"))
    g.append(t(x0 - 4, 109, "(mavi ray)", 2.4, False, "#2a5bd7", "start"))
    # çubuk: sağ uç K12 → A0, sol uç boş
    g.append(S.kablo(S.kirik([(x1 + 4, yc), (x1 + 10, yc), (x1 + 10, 22)]), renk_of("K12"), "duz", 1.0))
    g.append(t(x1 + 10, 19, "K12 → ADS A0", 2.8, True, KOYU, "middle"))
    g.append(t(x1 + 10, 15.5, "(sarım, sağ uç)", 2.4, False, "#555", "middle"))
    g.append(t(x0 - 6, yc + 1, "sol ucu BOŞ", 2.6, True, "#b22", "end"))
    g.append(S.kutu(70, 12, 52, 15, "", "#244fae", KOYU, 1.2))
    g.append(t(96, 18, "ADS1115 ölçer:", 2.8, True, "#fff", "middle"))
    g.append(t(96, 23.4, "A0 − A1 = konum", 3.0, True, "#ffd400", "middle"))
    g.append(t(4, 113, "ToF kartı bu devreye bağlı DEĞİL: ayrı, yedek bir mesafe sensörü (K08, K18, K16, K14).",
               2.6, False, "#555"))
    return S.svg(205, 115, "".join(g), "width:100%;height:auto;display:block")


# ------------------------------------------------------------------------------------------ sayfalar
def _ust(kod, baslik) -> str:
    return (f'<div class="ust"><div class="no" style="font-size:12pt">{kod}</div><div class="baslik">'
            f'<div class="bolum">9 · Kablolama – kiriş üstündeki ölçüm devresi</div><h2>{e(baslik)}</h2></div>'
            f'<div class="etiket">kaynak: kablolama.md §1.2, §9</div></div>')


_ILKE = (
    ("Tel = cetvel", "3,3 V, 22 Ω üzerinden telin SAĞ ucuna girer; SOL ucundan yine 22 Ω üzerinden GND'ye döner. "
                     "Tel boyunca voltaj düzgün azalır: sağ uç ≈ 1,87 V, sol uç ≈ 1,43 V."),
    ("Bilye = köprü", "Metal bilye ön raydaki tele ve arka oluktaki çubuğa aynı anda değer. Çubuğa, bilyenin tam "
                      "altındaki tel voltajı gelir."),
    ("ADS1115 = okuyucu", "A0 çubuğu (K12), A1 telin sol ucunu (K10) okur. Fark A0 − A1: bilye sol uçta ≈ 0 V, sağ "
                          "uçta ≈ 0,44 V. Bu fark bilyenin yeridir."),
    ("Bilye kalkarsa", "1 MΩ direnç çubuğu 0 V'a çeker; fark eksiye düşer, yazılım 'bilye yok' anlar."),
)
_NOKTA = (
    ("SAĞ klemens · 1. yuva", "telin sağ ucu (çift kat) + 22 Ω'un bir bacağı", "—", "kablo YOK"),
    ("SAĞ klemens · 2. yuva", "22 Ω'un öbür bacağı + K09", "K09", "tele 3,3 V getirir (kırmızı ray)"),
    ("SOL klemens · 1. yuva", "telin sol ucu (çift kat) + 22 Ω'un bir bacağı + K10", "K10",
     "telin sol ucunun voltajını ADS A1'e taşır"),
    ("SOL klemens · 2. yuva", "22 Ω'un öbür bacağı + K11", "K11", "akımı GND'ye döndürür (mavi ray)"),
    ("Çubuğun SAĞ ucu", "K12'nin bakır telleri, son 2,5 mm'ye tek kat sarım", "K12",
     "bilyenin olduğu yerin voltajını ADS A0'a taşır"),
    ("Çubuğun SOL ucu", "HİÇBİR ŞEY", "—", "boş kalır"),
    ("Telin ortası", "HİÇBİR ŞEY (rayın sırtında gergin durur)", "—", "bilye üstünde yuvarlanır"),
)
_TEST = (
    "<b>Fişsiz, Ω 200:</b> sağ klemens 1. yuva ↔ sol klemens 1. yuva ≈ <b>6,7 Ω</b> (500 mm tel).",
    "<b>Fişsiz, bip:</b> bilye YOKKEN tel ↔ çubuk <b>ÖTMEMELİ</b>. Öterse tel bir yerde çubuğa değiyor.",
    "<b>USB takılı, V⎓ 20, siyah prob mavi rayda:</b> sağ klemens 1. yuva ≈ <b>1,87 V</b>, sol klemens 1. yuva "
    "≈ <b>1,43 V</b>.",
    "Bilyeyi ortaya koy: çubuk ≈ <b>1,65 V</b>. Bilyeyi kaldır: çubuk ≈ <b>0 V</b>.",
)
_YAPMA = ("Çubuğa ya da telin ortasına başka kablo bağlama.",
          "22 Ω'ları atlama: tel doğrudan 3,3 V'a bağlanırsa ≈ 0,5 A çeker, ESP32'nin regülatörü zorlanır.",
          "Tel ile çubuk birbirine ya da kirişteki vidalara değmesin.")


def sayfalar(bilgi: dict, renk_of, ayak: str, url) -> list:
    if not bilgi:
        return []
    kutular = "".join(f'<div class="tkutu"><h3>{i}. {e(b)}</h3><p>{e(m)}</p></div>' for i, (b, m) in enumerate(_ILKE, 1))
    s1 = (f'<section class="sayfa" data-kod="K-T">{_ust("K-T1", "Kirişteki ölçüm: tel, çubuk ve bilye nasıl çalışır")}'
          f'<div style="display:flex;gap:4mm;margin-top:3mm"><div style="flex:1.45">{_sema(renk_of)}</div>'
          f'<div style="flex:1"><div style="font-size:9pt;font-weight:700;margin-bottom:1mm">Kesit (3B model, '
          f'sağ uçtan bakış)</div>{KD._isaretli_resim(bilgi["kesit"], KESIT, False, url, 76, 1.7)}</div></div>'
          f'<div style="display:grid;grid-template-columns:repeat(4,1fr);gap:3mm;margin-top:3mm">{kutular}</div>'
          f'{ayak}</section>')
    tablo = "".join(
        f'<tr><td><b>{e(a)}</b></td><td>{e(b)}</td><td>'
        + (f'<span class="kchip" style="background:{renk_of(c)}"></span><b>{c}</b>' if c != "—" else "—")
        + f'</td><td>{e(d)}</td></tr>' for a, b, c, d in _NOKTA)
    s2 = (f'<section class="sayfa" data-kod="K-T">{_ust("K-T2", "Kiriş uçlarında hangi noktaya ne bağlanır")}'
          f'<div style="display:flex;gap:4mm;margin-top:3mm"><div style="flex:1">'
          f'{KD._isaretli_resim(bilgi["genel"], GENEL, False, url, 64, 1.6)}'
          f'<p style="font-size:8.3pt;color:#555;margin:0.5mm 0 0 0;text-align:center">3B model: kiriş, tel, çubuk, '
          f'klemensler ve 4 ölçüm kablosu</p></div>'
          f'<div style="width:118mm;flex:none"><table class="t" style="font-size:8pt"><tr><th>nokta</th>'
          f'<th>buraya ne girer</th><th>kablo</th><th>görevi</th></tr>{tablo}</table></div></div>'
          f'<div style="display:flex;gap:4mm;margin-top:3mm"><div class="kutu kontrol" style="flex:1.4"><h3>✔ Testler'
          f'</h3><ul style="margin:0;padding-left:4.5mm;font-size:8.8pt;line-height:1.35">'
          + "".join(f"<li>{x}</li>" for x in _TEST) + '</ul></div>'
          f'<div class="kutu dikkat" style="flex:1"><h3>⚠ Yapma</h3><ul style="margin:0;padding-left:4.5mm;'
          f'font-size:8.8pt;line-height:1.35">' + "".join(f"<li>{e(x)}</li>" for x in _YAPMA) + '</ul></div></div>'
          f'{ayak}</section>')
    return [s1, s2]
