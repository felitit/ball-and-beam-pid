"""Ball-and-beam MONTAJ KILAVUZU (IKEA / LEGO tarzı) PDF üretici.

Kullanım:  python kilavuz.py            -> out/kilavuz/MONTAJ_KILAVUZU.pdf
           python kilavuz.py --html     -> yalnız HTML (Edge yoksa tarayıcıdan "PDF olarak yazdır")
Görseller cadquery montajından (gorsel_montaj.eklenecekler, r_b = 200, servo 0°) VTK ile çizilir; mesh önbelleği
out/kilavuz/_onbellek (parça geometrisi değişirse silin). Adım metinleri: kilavuz_adimlar.py.
"""

import datetime
import html
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.parse

import kilavuz_adimlar as A
import kilavuz_render as R
import kilavuz_svg as S

BURADA = os.path.dirname(os.path.abspath(__file__))
CIKTI = os.path.join(BURADA, "out", "kilavuz")
RESIM = os.path.join(CIKTI, "resim")
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
TARIH = datetime.date.today().isoformat()

KABLO_RENK = {
    "kirmizi": ("#cc1111", (0.80, 0.07, 0.07)), "siyah": ("#111111", (0.07, 0.07, 0.07)),
    "beyaz": ("#f2f2f2", (0.96, 0.96, 0.96)), "turuncu": ("#ff7f00", (1.0, 0.50, 0.0)),
    "gri": ("#8c8c96", (0.55, 0.55, 0.59)), "mor": ("#8a2fb5", (0.54, 0.18, 0.71)),
    "yesil": ("#11992a", (0.07, 0.60, 0.16)), "mavi": ("#1b4fe0", (0.10, 0.31, 0.88)),
    "sari": ("#f0d80a", (0.94, 0.85, 0.04)), "koyu gri": ("#333338", (0.20, 0.20, 0.22)),
}

e = html.escape


# ------------------------------------------------------------------------------------------ kaynak okuma
def kablo_lejanti() -> list:
    """KABLO_LEJANT.md tablosu: [(kod, ad, renk, cap, uclar, uzunluk, not)]."""
    yol = os.path.join(BURADA, "out", "gorsel", "kablo", "KABLO_LEJANT.md")
    satirlar = []
    with open(yol, encoding="utf-8") as f:
        for s in f:
            if re.match(r"\| K\d\d ", s):
                h = [x.strip() for x in s.strip().strip("|").split("|")]
                satirlar.append((h[0], h[1], h[2], h[3], h[4], h[5], h[7] if len(h) > 7 else ""))
    return satirlar


def baski_adetleri() -> dict:
    """out/baski_listesi.md: {parça kodu: basılan adet}."""
    yol = os.path.join(BURADA, "out", "baski_listesi.md")
    t = {}
    with open(yol, encoding="utf-8") as f:
        for s in f:
            m = re.match(r"\| ([a-z]_[a-z0-9_]+) \| (\d+) \|", s)
            if m:
                t[m.group(1)] = int(m.group(2))
    return t


# ------------------------------------------------------------------------------------------ çizim
class Cizer:
    def __init__(self) -> None:
        self.m = R.montaj_meshleri(200.0, 0.0)
        self.k = R.kablo_meshleri()
        self.lej = {s[0]: s for s in kablo_lejanti()}
        self.sayac = 0

    def _renk_onceki(self, ad: str) -> tuple:
        return R.AHSAP if ad in ("taban", "kiris") else R.GRI

    def _ok_listesi(self, parcalar: list) -> list:
        oklar, goruldu = [], []
        for p in parcalar:
            k = p.kayma
            boy = sum(x * x for x in k) ** 0.5
            if boy < 1.0:
                continue
            b = p.pd.GetBounds()
            c = [(b[0] + b[1]) / 2, (b[2] + b[3]) / 2, (b[4] + b[5]) / 2]
            # taşınmış parçanın merkezinden yerine doğru: gövde içindeki kısım derinlikle gizlenir
            p0 = [c[i] + k[i] for i in range(3)]
            p1 = [c[i] + 0.12 * k[i] for i in range(3)]
            if any(sum((p0[i] - g[i]) ** 2 for i in range(3)) < 900 for g in goruldu):
                continue
            goruldu.append(p0)
            oklar.append((tuple(p0), tuple(p1)))
        return oklar

    def sahne_ciz(self, onceki: list, yeni: list, g: A.Gorsel, dosya: str, boyut=(1600, 1000),
                  noktalar: tuple = ()) -> list:
        kay = dict(g.kayma)
        parcalar = []
        odak_adlar = set(g.odak) if g.odak else set(yeni)
        for ad in onceki + yeni:
            if ad in g.gizle or ad not in self.m or (g.sadece and ad not in g.sadece):
                continue
            renk = R.YENI if ad in yeni else self._renk_onceki(ad)
            parcalar.append(R.Parca(self.m[ad], renk, tuple(float(x) for x in kay.get(ad, (0, 0, 0))),
                                    odak=ad in odak_adlar))
        for kod in g.kablolar:
            if kod in self.k:
                rgb = KABLO_RENK.get(self.lej.get(kod, ("", "", "gri"))[2], KABLO_RENK["gri"])[1]
                parcalar.append(R.Parca(self.k[kod], rgb, odak=False))
        hareketli = [p for p in parcalar if p.kayma != (0.0, 0.0, 0.0)]
        return R.ciz(R.Sahne(parcalar, self._ok_listesi(hareketli)), dosya, g.gorus, boyut, g.pay, noktalar)

    def tek(self, adlar: tuple, dosya: str, gorus: str = "iso", boyut=(600, 420), pay: float = 1.08) -> None:
        parcalar = [R.Parca(self.m[a], R.GRI if a not in ("taban", "kiris") else R.AHSAP) for a in adlar if a in self.m]
        R.ciz(R.Sahne(parcalar), dosya, gorus, boyut, pay)

    def stl(self, kod: str, dosya: str) -> None:
        pd = R.stl_mesh(os.path.join(BURADA, "out", "stl", kod + ".stl"))
        R.ciz(R.Sahne([R.Parca(pd, R.GRI)]), dosya, "iso", (600, 420), 1.08)


def _dikey(a: A.Adim) -> bool:
    """İki görselden biri üst/alt görünüşse (uzun taban) görseller alt alta dizilir."""
    return len(a.gorseller) > 1 and any(g.gorus in ("ust", "alt") for g in a.gorseller)


def _yol_url(yol: str) -> str:
    return os.path.relpath(yol, CIKTI).replace(os.sep, "/")


# ------------------------------------------------------------------------------------------ HTML parçaları
def malzeme_kutusu(malzeme: tuple) -> str:
    if not malzeme:
        return '<div class="kutu gerek"><h3>Gerekenler</h3><p class="yok">Yeni parça yok</p></div>'
    h = []
    for adet, kod in malzeme:
        ad, tur, kaynak = A.KATALOG[kod]
        if kaynak[0] == "svg":
            gor = f'<div class="svgk">{S.eleman_svg(kaynak[1], kaynak[2], kaynak[3])}</div>'
        else:
            gor = f'<img src="resim/k_{kod}.png">'
        h.append(f'<div class="m">{gor}<div><div class="adet">{adet}×</div><div class="ad">{e(ad)}</div></div></div>')
    return f'<div class="kutu gerek"><h3>Gerekenler</h3><div class="malz">{"".join(h)}</div></div>'


KABLO_PAY_MM = 50          # CAD rota boyuna eklenen kesim payı (soyma + bağlantı)
KENDI_KABLOSU = {"K04": "adaptörün kendi kablosu", "K05": "adaptörün kendi kablosu", "K19": "hazır USB kablosu"}


def kesim_cm(uzunluk_mm: str) -> int:
    """CAD rota boyu + pay, yukarı yuvarlanmış santimetre."""
    return -(-(int(float(uzunluk_mm)) + KABLO_PAY_MM) // 10)


def delik_kutusu(onekler: tuple) -> str:
    """MDF_MARANGOZ.pdf numarasıyla (Ü = üst yüz, A = alt yüz) bu adımın delikleri, A köşesinden mm."""
    if not onekler:
        return ""
    import mdf_marangoz as MM
    satir, yuzler = [], set()
    for yuz in ("ust", "alt"):
        for no, d, u, k, tur, matkap, _ in MM.liste(yuz):
            if not any(d.id.startswith(o) for o in onekler):
                continue
            yuzler.add(yuz)
            ek = f" · {matkap} boydan" if tur != "kor" else ""
            satir.append(f'<div><b>{no}</b> {MM._sayi(u)} / {MM._sayi(k)}{ek}</div>')
    if not satir:
        raise ValueError(f"MDF deliği bulunamadı: {onekler}")
    yuz_notu = "alt yüz (föy s. 2)" if yuzler == {"alt"} else "üst yüz (föy s. 1)"
    return (f'<div class="kutu delik"><h3>⌖ Delikler · {yuz_notu}</h3>'
            f'<p class="dk">föy no · A köşesinden uzun / kısa kenar (mm)</p>'
            f'<div class="dgrid">{"".join(satir)}</div></div>')


def kablo_kutusu(kodlar: tuple, lej: dict) -> str:
    if not kodlar:
        return ""
    s = []
    for kod in kodlar:
        _, ad, renk, _, uclar, boy, _ = lej[kod]
        hx = KABLO_RENK.get(renk, KABLO_RENK["gri"])[0]
        olcu = KENDI_KABLOSU.get(kod) or f"<b>{kesim_cm(boy)} cm</b> kes"
        s.append(f'<tr><td><span class="renk" style="background:{hx}"></span></td><td><b>{kod}</b></td>'
                 f'<td>{e(uclar)}</td><td style="white-space:nowrap">{olcu}</td></tr>')
    return (f'<div class="kutu kablok"><h3>✂ Kablo boyları</h3><table class="kt">{"".join(s)}</table>'
            f'<p class="dk">CAD rota boyu + {KABLO_PAY_MM // 10} cm pay, yukarı yuvarlanmış</p></div>')


def ozel_gorsel(ad: str, baski: dict) -> str:
    if ad == "@baskili_kolaj":
        kartlar = []
        for kod, (isim, tur, _) in A.KATALOG.items():
            if tur != "basili" or kod in ("a_test_kuponu",):
                continue
            kartlar.append(f'<div class="kart kolaj"><img src="resim/k_{kod}.png"><div class="ad">{e(isim)}</div>'
                           f'<div class="adet">{baski.get(kod, "?")}×</div></div>')
        return (f'<div class="izgara" style="grid-template-columns: repeat(10, 1fr); gap:1.5mm; width:100%">'
                f'{"".join(kartlar)}</div>')
    if ad in ("@guc_semasi", "@algi_semasi"):
        with open(os.path.join(BURADA, "..", "docs", "mekanik", "kablolama.md"), encoding="utf-8") as f:
            metin = f.read()
        m = re.search(r"```\n(A\) GÜÇ.*?)```", metin, re.S)
        if not m:
            return '<p class="yok">Şema bulunamadı: docs/mekanik/kablolama.md §3</p>'
        guc, kalan = m.group(1).split("B) ALGILAMA", 1)
        sema = guc if ad == "@guc_semasi" else "B) ALGILAMA" + kalan.split("C) I2C")[0]
        baslik = "kablolama.md §3 – güç ve ortak toprak" if ad == "@guc_semasi" else "kablolama.md §3 – algılama zinciri"
        return f'<pre class="sema">{e(sema.rstrip())}</pre><div class="alt">{baslik}</div>'
    raise KeyError(ad)


def adim_sayfasi(no: int, toplam: int, a: A.Adim, resimler: list, baski: dict) -> str:
    gorsel_html = []
    for g, yol in zip(a.gorseller, resimler):
        if g.dosya.startswith("@"):
            icerik = ozel_gorsel(g.dosya, baski)
            gorsel_html.append(f'<div class="gorsel" style="justify-content:center">{icerik}</div>')
            continue
        alt = f'<div class="alt">{e(g.alt_yazi)}</div>' if g.alt_yazi else ""
        gorsel_html.append(f'<div class="gorsel"><img src="{_yol_url(yol)}">{alt}</div>')
    uzun = " uzun" if not a.talimat else ""
    uzun += " dikey" if _dikey(a) else ""
    if len(a.talimat) <= 2:
        talimat = '<ol class="talimat">' + "".join(f"<li>{e(t)}</li>" for t in a.talimat) + "</ol>"
    else:
        yarim = (len(a.talimat) + 1) // 2
        sol = "".join(f"<li>{e(t)}</li>" for t in a.talimat[:yarim])
        sag_ = "".join(f"<li>{e(t)}</li>" for t in a.talimat[yarim:])
        talimat = (f'<div class="talimat2"><ol class="talimat">{sol}</ol>'
                   f'<ol class="talimat" style="counter-reset: t {yarim}">{sag_}</ol></div>')
    sag = [malzeme_kutusu(a.malzeme), delik_kutusu(a.delik), kablo_kutusu(a.kablo, {s[0]: s for s in kablo_lejanti()})]
    if a.alet and a.alet != "-":
        sag.append(f'<div class="kutu alet"><h3>🔧 Alet</h3><p>{e(a.alet)}</p></div>')
    if a.kontrol:
        sag.append(f'<div class="kutu kontrol"><h3>✓ Kontrol</h3><p>{e(a.kontrol)}</p></div>')
    if a.dikkat:
        sag.append('<div class="kutu dikkat"><h3>⚠ Dikkat</h3>' + "".join(f"<p>{e(d)}</p>" for d in a.dikkat) + "</div>")
    test = f"Test: {e(a.test)} · " if a.test else ""
    return f"""
<section class="sayfa">
  <div class="ust"><div class="no">{no}</div>
    <div class="baslik"><div class="bolum">{e(a.bolum)}</div><h2>{e(a.baslik)}</h2></div>
    <div class="etiket">{test}kaynak: {e(a.kaynak)}<br>adım {no} / {toplam}</div></div>
  <div class="govde">
    <div class="sol"><div class="gorseller{uzun}">{"".join(gorsel_html)}</div>
      {talimat}</div>
    <div class="sag">{"".join(sag)}</div>
  </div>
  <div class="ayak"><span>Ball &amp; Beam · Montaj Kılavuzu · r_b = 200 mm</span><span>{TARIH}</span></div>
</section>"""


def _ayak(sayfa: str) -> str:
    return (f'<div class="ayak"><span>Ball &amp; Beam · Montaj Kılavuzu · r_b = 200 mm</span>'
            f'<span>{e(sayfa)}</span></div>')


def kapak(toplam: int, bolum: int, baski: dict, kablo: int) -> str:
    return f"""
<section class="sayfa"><div class="kapak">
  <div style="font-size:10pt;letter-spacing:2pt;color:#888">KONTROL PROJESİ · TOP VE KİRİŞ (BALL &amp; BEAM)</div>
  <h1>Montaj Kılavuzu</h1>
  <div class="alt1">Adım adım, resimli kurulum · referans poz r_b = 200 mm, servo 0°</div>
  <img src="resim/kapak.png">
  <div class="serit"><div><b>{toplam}</b>adım</div><div><b>{bolum}</b>bölüm</div>
    <div><b>{len(baski)}</b>basılı parça türü</div><div><b>{kablo}</b>kablo</div><div style="flex:1;text-align:right;align-self:end">Sürüm {TARIH}</div></div>
</div></section>"""


def icindekiler(adimlar: tuple) -> str:
    h, son = [], ""
    for i, a in enumerate(adimlar, 1):
        if a.bolum != son:
            h.append(f'<div class="b">{e(a.bolum)}</div>')
            son = a.bolum
        h.append(f'<div><span class="n">{i}</span><span>{e(a.baslik)}</span></div>')
    return f'<div class="icindekiler" style="columns:3">{"".join(h)}</div>'


def baslamadan() -> str:
    return f"""
<section class="sayfa"><h1 class="sb">Başlamadan önce</h1>
<div class="iki">
 <div>
  <div style="border:0.3mm solid #ddd;border-radius:2mm;padding:2mm">
   <div class="yonust"><span>◀ SOL · ToF ucu</span><span>▲ ARKA · ESP32</span><span>SAĞ · servo ucu ▶</span></div>
   <img src="resim/yon.png" style="width:100%;height:40mm;object-fit:contain">
   <div class="yonust" style="justify-content:center;margin:1mm 0 0 0">▼ ÖN · kablo oluğu (sen buradasın)</div>
  </div>
  <p style="font-size:9pt;margin:1.5mm 0 3mm 0">Bütün resimler ve metinler bu yönleri kullanır. MDF'nin <b>A köşesi</b> = sol uç + ön kenar.</p>
  <h3 style="margin:0 0 1.5mm 0">Resimler nasıl okunur</h3>
  <ul class="kural">
   <li><span class="isaret" style="background:#f99e29"></span><b>Turuncu</b>: bu adımda takacağın parça.</li>
   <li><span class="isaret" style="background:#e6e6e3"></span><b>Gri</b>: önceki adımlarda takılmış parça. <span class="isaret" style="background:#f2e1bd"></span>ahşap (MDF, çıta).</li>
   <li><span style="color:#d91a1a;font-weight:800">⇢</span> Kırmızı ok: parçanın gideceği yer (patlatılmış görünüm).</li>
   <li>Sağdaki <b>mavi kutu</b> o adımda gereken her şeyi sayar (LEGO gibi). Vidalar 'Bağlantı elemanları' sayfasında <b>1:1</b> çizilidir: vidayı sayfaya koyup karşılaştır.</li>
   <li><b>✓ Kontrol</b> sağlanmadan sonraki adıma geçme. <b>⚠ Dikkat</b> kutuları atlanmaz.</li>
  </ul>
 </div>
 <div>
  <h3 style="margin:0 0 1.5mm 0">Güvenlik ve altın kurallar</h3>
  <ul class="kural">
   <li>XH-M401 çıkışı multimetreyle <b>5,0-5,2 V</b>'a ayarlanmadan servo bağlanmaz (kabul 4,75-5,25 V).</li>
   <li>Kondansatörün <b>şeritli bacağı GND (−)</b>. Ters bağlanırsa patlar.</li>
   <li>Servo konnektör yönünü takmadan önce iki kez kontrol et; servo gücü ESP32'den alınmaz.</li>
   <li>Önce USB (ESP32), sonra adaptör; kapatırken ters sıra.</li>
   <li>MDF pilot delikleri en çok <b>12 mm</b> derinlik (kör). Yalnız Ø12 ve Ø8 kablo delikleri boydan boya.</li>
   <li>Biyel <b>r_b = 200</b> deliğine; <b>250 deliği kullanılmaz</b>.</li>
   <li>Kart pin sıraları elde doğrulanmadı: her kartın üstündeki yazıyı okuyarak bağla.</li>
   <li>Plastik parçalara vida sürerken yavaş ve dik; aşırı sıkma (PLA/ABS çatlar).</li>
  </ul>
  <h3 style="margin:3mm 0 1.5mm 0">Belgeler (yanında dursun)</h3>
  <ul class="kural">
   <li><b>MDF_MARANGOZ.pdf</b> (out/bambu/mdf): delik ölçüleri, A köşesinden.</li>
   <li><b>BASKI_TAKIP.xlsx</b> (out/bambu): Kalibrasyon sayfası ölçü kutuları (TABAN_T, KIRIS_G, ROTIL_A...).</li>
   <li><b>docs/mekanik/kablolama.md</b> ve <b>mekanik-testler.md</b>: test yöntemleri (T1-T18).</li>
  </ul>
 </div>
</div>{_ayak("Başlamadan önce")}</section>"""


ALETLER = (
    ("Dijital kumpas", "ölçüm, x_mil, kontrol"), ("Matkap", "pilot ve kablo delikleri"),
    ("Matkap uçları Ø3 · Ø8 · Ø12 (+Ø10 yedek)", "Ø10: sıkı rulman yuvası için"),
    ("Kâğıt bant", "uca 12 mm derinlik işareti"), ("Yıldız / düz tornavida", "ahşap vidaları, klemensler"),
    ("İmbus takımı (2,5 mm M3 · 3 mm M4)", "imbus cıvatalar"), ("Anahtar / pense (M3 somun)", "menteşe somunu, rotil"),
    ("Testere + gönye", "çıta, dişli çubuk"), ("Eğe, zımpara, maket bıçağı", "çapak, Ø8 delik ağzı"),
    ("Çelik cetvel, kalem / çivi", "işaretleme, düzlük"), ("Multimetre", "süreklilik, gerilim"),
    ("Havya, lehim, makaron", "kablolama"), ("Yan keski, kablo soyucu", "kablo, kablo bağı"),
    ("Eğim ölçer (telefon uygulaması olur)", "kiriş yataylığı"), ("Koruyucu gözlük", "ilk güç"),
    ("Destek blokları / kitap", "menteşe montajında kirişi tutmak"),
)


def aletler_sayfasi(adimlar: tuple) -> str:
    kart = "".join(f'<div class="kart" style="align-items:flex-start;text-align:left;padding:1.8mm 2.5mm">'
                   f'<div style="font-weight:700;font-size:9pt">{e(a)}</div>'
                   f'<div class="ad" style="color:#666">{e(n)}</div></div>' for a, n in ALETLER)
    return (f'<section class="sayfa"><h1 class="sb">Aletler ve içindekiler</h1>'
            f'<div class="izgara" style="grid-template-columns: repeat(4, 1fr); gap:1.8mm">{kart}</div>'
            f'<p style="margin:2.5mm 0 3mm 0;font-size:9pt">Çalışma alanı: en az 1 m düz masa (taban 700 mm). '
            f'Küçük parçalar (ped, bilezik, halka) için kapaklı kap.</p>'
            f'<h3 style="margin:0 0 1.5mm 0">İçindekiler</h3>{icindekiler(adimlar)}{_ayak("Aletler")}</section>')


def basili_sayfasi(baski: dict, kullanim: dict) -> str:
    kartlar = []
    for kod, (isim, tur, _) in A.KATALOG.items():
        if tur != "basili":
            continue
        basilan = baski.get(kod, 0)
        kul = kullanim.get(kod, 0)
        if kod == "j_bilye_kafesi":
            alt = '<div class="yedek">kalibrasyon aracı (son adım)</div>'
        elif kod == "a_test_kuponu":
            alt = '<div class="yedek">montajda yok</div>'
        else:
            alt = f'<div class="yedek">{basilan - kul} yedek</div>' if basilan > kul else ""
        kartlar.append(f'<div class="kart"><img src="resim/k_{kod}.png"><div class="ad">{e(isim)}</div>'
                       f'<div class="kod">{kod}</div><div class="adet">{kul if kul else basilan}×</div>{alt}</div>')
    return (f'<section class="sayfa"><h1 class="sb">Basılı parçalar ({len(baski)} tür, {sum(baski.values())} adet)</h1>'
            f'<div class="izgara" style="grid-template-columns: repeat(8, 1fr)">{"".join(kartlar)}</div>'
            f'{_ayak("Basılı parçalar")}</section>')


def vida_sayfasi(kullanim: dict) -> str:
    satir = []
    for kod, (isim, tur, kaynak) in A.KATALOG.items():
        if tur != "vida" or kod not in kullanim:
            continue
        svg = S.eleman_svg(kaynak[1], kaynak[2], kaynak[3])
        satir.append(f'<tr><td style="font-weight:800;font-size:12pt;width:14mm">{kullanim[kod]}×</td>'
                     f'<td style="width:72mm"><div class="vida1">{svg}</div></td><td>{e(isim)}</td></tr>')
    yarim = (len(satir) + 1) // 2
    tablo = lambda s: (f'<table class="t"><tr><th>adet</th><th>1:1 çizim</th><th>eleman</th></tr>{"".join(s)}</table>')
    return (f'<section class="sayfa"><h1 class="sb">Bağlantı elemanları (vida torbası)</h1>'
            f'<p style="margin:0 0 3mm 0;font-size:9.5pt">Çizimler <b>gerçek boyuttadır</b> (yazdırırken "gerçek boyut / %100" '
            f'seç). Adetler montajda kullanılan sayıdır; her türden 1-2 yedek bulundur.</p>'
            f'<div class="iki"><div>{tablo(satir[:yarim])}</div><div>{tablo(satir[yarim:])}</div></div>'
            f'{_ayak("Bağlantı elemanları")}</section>')


def diger_sayfasi(kullanim: dict) -> str:
    kart = []
    for kod, (isim, tur, kaynak) in A.KATALOG.items():
        if tur != "diger" or kod not in kullanim:
            continue
        if kaynak[0] == "svg":
            g = f'<div style="height:22mm;display:flex;align-items:center">{S.eleman_svg(kaynak[1], 0, 0)}</div>'
        else:
            g = f'<img src="resim/k_{kod}.png">'
        birim = " tel" if kod in ("KABLO", "KALIN") else ""
        kart.append(f'<div class="kart">{g}<div class="ad">{e(isim)}</div>'
                    f'<div class="adet">{kullanim[kod]}×{birim}</div></div>')
    return (f'<section class="sayfa"><h1 class="sb">Satın alınan ve elde olan parçalar</h1>'
            f'<div class="izgara" style="grid-template-columns: repeat(7, 1fr)">{"".join(kart)}</div>'
            f'<p style="margin-top:4mm;font-size:9pt">Adetler ve satıcılar: BASKI_TAKIP.xlsx "Alınacaklar" sayfası ve '
            f'docs/satin-alma/rapor.md. Bilye gelince çapını ölç, en yuvarlak olanı seç.</p>'
            f'{_ayak("Diğer parçalar")}</section>')


def kablo_ek_sayfasi() -> str:
    s = []
    for kod, ad, renk, cap, uclar, boy, not_ in kablo_lejanti():
        hx = KABLO_RENK.get(renk, KABLO_RENK["gri"])[0]
        s.append(f'<tr><td><b>{kod}</b></td><td><span class="renk" style="background:{hx}"></span> {e(renk)}</td>'
                 f'<td>{e(ad)}</td><td>{e(uclar)}</td><td>{cap}</td><td>{boy}</td>'
                 f'<td><b>{e(KENDI_KABLOSU.get(kod, f"{kesim_cm(boy)} cm"))}</b></td><td>{e(not_)}</td></tr>')
    return (f'<section class="sayfa"><h1 class="sb">Ek A · Kablo listesi ve kesim boyları ({len(s)} kablo)</h1>'
            f'<table class="t"><tr><th>kod</th><th>renk</th><th>ad</th><th>uçlar</th><th>Ø mm</th><th>rota mm</th>'
            f'<th>KES</th><th>not</th></tr>{"".join(s)}</table>'
            f'<p style="margin-top:3mm;font-size:8.6pt">Rota boyu CAD modelinden (r_b = 200, kiriş yatay). Kesim boyu = '
            f'rota + {KABLO_PAY_MM // 10} cm pay, yukarı yuvarlanmış. Menteşe demeti (kirişe bağlı) kabloları kesmeden önce '
            f'kirişi ±10° oynatarak gergin kalmadığını dene. Pin sıraları kartlar elde doğrulanmadı. Kaynak: out/gorsel/kablo/KABLO_LEJANT.md, '
            f'docs/mekanik/kablolama.md §1 ve §4.</p>{_ayak("Ek A")}</section>')


# ------------------------------------------------------------------------------------------ ana akış
def gorselleri_uret(c: Cizer, adimlar: tuple) -> list:
    os.makedirs(RESIM, exist_ok=True)
    taban, kiris, birlesti = [], [], False
    sonuc = []
    for i, a in enumerate(adimlar, 1):
        if a.mod == "sadece":
            onceki = list(a.goster)
        elif a.mod == "tezgah":
            onceki = list(kiris)
        else:
            onceki = taban + (kiris if (birlesti or a.kiris_tabana) else [])
        yeni = [y for y in a.yeni if y not in onceki]
        yollar = []
        for j, g in enumerate(a.gorseller, 1):
            if g.dosya.startswith("@"):
                yollar.append("")
                continue
            if g.dosya:
                yollar.append(os.path.join(BURADA, g.dosya))
                continue
            yol = os.path.join(RESIM, f"adim_{i:02d}_{j}.png")
            if len(a.gorseller) == 1:
                boyut = (1600, 1000)
            elif _dikey(a):
                boyut = (1700, 560)
            else:
                boyut = (1000, 1000)
            c.sahne_ciz(onceki, yeni, g, yol, boyut)
            yollar.append(yol)
        sonuc.append(yollar)
        if a.kiris_tabana:
            birlesti = True
        for y in a.yeni:
            hedef = kiris if y in A.KIRIS_GRUBU else taban
            if y not in hedef:
                hedef.append(y)
        print(f"  adım {i:2d}: {a.baslik}", flush=True)
    return sonuc


def kucuk_resimler(c: Cizer) -> None:
    geo = R.kaynak_zamani()
    for kod, (_, tur, kaynak) in A.KATALOG.items():
        yol = os.path.join(RESIM, f"k_{kod}.png")
        if kaynak[0] == "stl":
            ref = os.path.getmtime(os.path.join(BURADA, "out", "stl", kaynak[1] + ".stl"))
        else:
            ref = geo
        if os.path.exists(yol) and os.path.getmtime(yol) >= ref:
            continue
        if kaynak[0] == "stl":
            c.stl(kaynak[1], yol)
        elif kaynak[0] == "mesh":
            c.tek(kaynak[1], yol)


def _sayfa_atiflari(sayfalar: list) -> list:
    """Metindeki ⟦K-C⟧ yer tutucularını 'K-C (s. 47-50)' yapar (data-kod'lu sayfaların PDF sayfa numarası)."""
    yer = {}
    for no, s in enumerate(sayfalar, 1):
        m = re.search(r'data-kod="([^"]+)"', s)
        if m:
            yer.setdefault(m.group(1), []).append(no)

    def cevir(m):
        kod = m.group(1)
        if kod not in yer:
            raise ValueError(f"sayfa atfı bulunamadı: {kod}")
        a, b = yer[kod][0], yer[kod][-1]
        return f"{kod} (s. {a})" if a == b else f"{kod} (s. {a}-{b})"
    return [re.sub(r"⟦([^⟧]+)⟧", cevir, s) for s in sayfalar]


def html_yaz(adimlar: tuple, resimler: list, demet: dict | None = None, kiris: dict | None = None) -> str:
    baski = baski_adetleri()
    kullanim = A.toplam_malzeme()
    import takip_veri_montaj as TV
    if kullanim["V414"] != TV.vida_4x14_adedi():
        raise ValueError(f"ahşap vidası: kılavuz {kullanim['V414']}, MDF delik planı {TV.vida_4x14_adedi()}")
    toplam = len(adimlar)
    sayfalar = [kapak(toplam, len({a.bolum for a in adimlar}), baski, len(kablo_lejanti())), baslamadan(),
                aletler_sayfasi(adimlar), basili_sayfasi(baski, kullanim),
                vida_sayfasi(kullanim), diger_sayfasi(kullanim)]
    import kilavuz_kablo as KK
    lej = {s[0]: s for s in kablo_lejanti()}
    renk_hex = {ad: hx for ad, (hx, _) in KABLO_RENK.items()}
    grup = KK.gruplar(lej, kesim_cm, renk_hex, _ayak("Kablolama ek sayfası"))
    # kablolama sayfaları kullanıldıkları adımın hemen önüne (adım kaynak koduyla bulunur)
    import kilavuz_kablo_demet as KD
    B = KK.Baglam(lej, kesim_cm, renk_hex)
    import kilavuz_kablo_kiris as KT
    kt = KT.sayfalar(kiris, B.renk_of, _ayak("Kablolama ek sayfası"), _yol_url)
    once = {"M09": grup["giris"] + kt + grup["uclar"],
            "kablolama §6.1 / SPEC §8": KD.sayfalar(demet, B.renk_of, B.boy, _ayak("Kablolama ek sayfası"), _yol_url),
            "SPEC §3 / §8": grup["bb"], "kablolama §1.3 / §9": grup["guc"]}
    bulunan = {a.kaynak for a in adimlar} & set(once)
    if bulunan != set(once):
        raise ValueError(f"kablolama sayfalarının yeri bulunamadı: {sorted(set(once) - bulunan)}")
    for i, (a, r) in enumerate(zip(adimlar, resimler), 1):
        sayfalar += once.pop(a.kaynak, [])
        sayfalar.append(adim_sayfasi(i, toplam, a, r, baski))
    sayfalar.append(kablo_ek_sayfasi())
    sayfalar = _sayfa_atiflari(sayfalar)
    belge = (f'<!doctype html><html lang="tr"><head><meta charset="utf-8"><title>Ball &amp; Beam Montaj Kılavuzu</title>'
             f'<style>{S.CSS}</style></head><body>{"".join(sayfalar)}</body></html>')
    yol = os.path.join(CIKTI, "MONTAJ_KILAVUZU.html")
    with open(yol, "w", encoding="utf-8") as f:
        f.write(belge)
    return yol


def _tarayicilar() -> list:
    """Var olan Chromium tabanlı tarayıcılar, tercih sırasıyla (Edge güncelleme yarımdayken sessizce çıkabiliyor)."""
    import glob
    adaylar = [EDGE, r"C:\Program Files\Microsoft\Edge\Application\msedge.exe", shutil.which("msedge") or "",
               shutil.which("chrome") or ""]
    pw = os.path.join(os.environ.get("LOCALAPPDATA", ""), "ms-playwright")
    adaylar += sorted(glob.glob(os.path.join(pw, "chromium-*", "chrome-win64", "chrome.exe")), reverse=True)
    return [a for a in dict.fromkeys(adaylar) if a and os.path.exists(a)]


def pdf_yaz(html_yol: str) -> str:
    pdf = os.path.join(CIKTI, "MONTAJ_KILAVUZU.pdf")
    url = "file:///" + urllib.parse.quote(html_yol.replace("\\", "/"), safe="/:")
    if os.path.exists(pdf):
        os.remove(pdf)                     # eski PDF sessizce kalmasın
    for i, exe in enumerate(_tarayicilar()):
        profil = os.path.join(tempfile.gettempdir(), f"kilavuz_tarayici_profil_{i}")
        subprocess.run([exe, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", f"--user-data-dir={profil}",
                        "--run-all-compositor-stages-before-draw", "--virtual-time-budget=20000",
                        f"--print-to-pdf={pdf}", url], timeout=300, check=False,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if os.path.exists(pdf) and os.path.getsize(pdf) > 10_000:
            return pdf
        print(f"  {exe} PDF üretmedi, sıradaki tarayıcı deneniyor", flush=True)
    raise RuntimeError("PDF üretilemedi: Edge/Chrome yok ya da çalışmıyor. 'python kilavuz.py --html' ile HTML'i "
                       "tarayıcıdan %100 ölçekle PDF yazdırın.")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    os.makedirs(RESIM, exist_ok=True)
    c = Cizer()
    print("küçük resimler...", flush=True)
    kucuk_resimler(c)
    print("kapak ve yön resmi...", flush=True)
    hepsi = list(c.m)
    c.sahne_ciz(hepsi, [], A.Gorsel(gorus="iso", pay=1.03,
                                    kablolar=A.MANTIK_KABLOLARI + A.KIRIS_KABLOLARI + A.GUC_KABLOLARI),
                os.path.join(RESIM, "kapak.png"), (2000, 1100))
    c.sahne_ciz(hepsi, [], A.Gorsel(gorus="ust", pay=1.02), os.path.join(RESIM, "yon.png"), (1600, 420))
    print("adım resimleri...", flush=True)
    resimler = gorselleri_uret(c, A.ADIMLAR)
    import kilavuz_kablo_demet as KD
    demet = KD.resimler(c, RESIM)
    import kilavuz_kablo_kiris as KT
    h = html_yaz(A.ADIMLAR, resimler, demet, KT.resimler(c, RESIM))
    print("HTML:", h)
    if "--html" not in sys.argv:
        print("PDF:", pdf_yaz(h))


if __name__ == "__main__":
    main()
