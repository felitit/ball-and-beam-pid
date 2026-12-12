"""Montaj kılavuzu: bağlantı elemanlarının 1:1 SVG çizimleri, küçük ikonlar ve sayfa CSS'i (kilavuz.py kullanır)."""

# DIN 912 baş ölçüleri (dk, k) ve ISO 4032 somun anahtar ağzı, ISO 7089 pul dış çapı (genel standart değerler)
_BAS = {3: (5.5, 3.0), 4: (7.0, 4.0)}
_SOMUN_S = {3: 5.5, 4: 7.0}
_PUL_D = {3: (7.0, 3.2), 4: (9.0, 4.3)}
_CIZGI = 'stroke="#111" stroke-width="0.35" fill="#d9d9d9"'


def _svg_mm(gen: float, yuk: float, govde: str) -> str:
    """Gerçek ölçüde (mm) SVG: yazdırınca 1:1 çıkar."""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{gen:.2f}mm" height="{yuk:.2f}mm" '
            f'viewBox="0 0 {gen:.2f} {yuk:.2f}">{govde}</svg>')


def _dis_cizgileri(x0: float, x1: float, y0: float, y1: float, adim: float = 0.5) -> str:
    s, x = [], x0 + adim
    while x < x1 - 0.2:
        s.append(f'<line x1="{x:.2f}" y1="{y0:.2f}" x2="{x - adim / 2:.2f}" y2="{y1:.2f}" stroke="#111" '
                 f'stroke-width="0.18"/>')
        x += adim
    return "".join(s)


def imbus(boy: float, cap: float) -> str:
    dk, k = _BAS[int(cap)]
    yuk = dk + 1.0
    yc = yuk / 2
    g = (f'<rect x="0.5" y="{yc - dk / 2:.2f}" width="{k:.2f}" height="{dk:.2f}" rx="0.5" {_CIZGI}/>'
         f'<rect x="{0.5 + k:.2f}" y="{yc - cap / 2:.2f}" width="{boy:.2f}" height="{cap:.2f}" {_CIZGI}/>'
         + _dis_cizgileri(0.5 + k, 0.5 + k + boy, yc - cap / 2, yc + cap / 2, 0.5 if cap == 3 else 0.7))
    return _svg_mm(boy + k + 1.0, yuk, g)


def ahsap(boy: float, cap: float) -> str:
    dk = 2 * cap
    yuk = dk + 1.0
    yc = yuk / 2
    bas = 2.2
    uc = 3.0
    pts = (f"0.5,{yc - dk / 2:.2f} {0.5 + 0.6:.2f},{yc - dk / 2:.2f} {0.5 + bas:.2f},{yc - cap / 2:.2f} "
           f"{0.5 + boy - uc:.2f},{yc - cap / 2:.2f} {0.5 + boy:.2f},{yc:.2f} {0.5 + boy - uc:.2f},{yc + cap / 2:.2f} "
           f"{0.5 + bas:.2f},{yc + cap / 2:.2f} {0.5 + 0.6:.2f},{yc + dk / 2:.2f} 0.5,{yc + dk / 2:.2f}")
    g = (f'<polygon points="{pts}" {_CIZGI}/>'
         + _dis_cizgileri(0.5 + bas, 0.5 + boy - 1.0, yc - cap / 2, yc + cap / 2, 1.3))
    return _svg_mm(boy + 1.0, yuk, g)


def kk(boy: float, cap: float) -> str:
    yuk = 2 * cap + 1.0
    yc = yuk / 2
    k = 2.0
    g = (f'<path d="M0.5,{yc + cap:.2f} L0.5,{yc - cap:.2f} Q{0.5 + k:.2f},{yc - cap:.2f} {0.5 + k:.2f},{yc:.2f} '
         f'Q{0.5 + k:.2f},{yc + cap:.2f} 0.5,{yc + cap:.2f} Z" {_CIZGI}/>'
         f'<polygon points="{0.5 + k:.2f},{yc - cap / 2:.2f} {0.5 + k + boy - 1.5:.2f},{yc - cap / 2:.2f} '
         f'{0.5 + k + boy:.2f},{yc:.2f} {0.5 + k + boy - 1.5:.2f},{yc + cap / 2:.2f} {0.5 + k:.2f},{yc + cap / 2:.2f}" '
         f'{_CIZGI}/>' + _dis_cizgileri(0.5 + k, 0.5 + k + boy - 1.5, yc - cap / 2, yc + cap / 2, 0.8))
    return _svg_mm(boy + k + 1.0, yuk, g)


def somun(cap: float) -> str:
    s = _SOMUN_S[int(cap)]
    r = s / 3 ** 0.5           # köşe yarıçapı
    c = r + 0.5
    import math
    pts = " ".join(f"{c + r * math.cos(math.radians(60 * i)):.2f},{c + r * math.sin(math.radians(60 * i)):.2f}"
                   for i in range(6))
    g = (f'<polygon points="{pts}" {_CIZGI}/>'
         f'<circle cx="{c:.2f}" cy="{c:.2f}" r="{cap / 2:.2f}" fill="#fff" stroke="#111" stroke-width="0.3"/>')
    return _svg_mm(2 * c, 2 * c, g)


def pul(cap: float) -> str:
    d, i = _PUL_D[int(cap)]
    c = d / 2 + 0.5
    g = (f'<circle cx="{c:.2f}" cy="{c:.2f}" r="{d / 2:.2f}" {_CIZGI}/>'
         f'<circle cx="{c:.2f}" cy="{c:.2f}" r="{i / 2:.2f}" fill="#fff" stroke="#111" stroke-width="0.3"/>')
    return _svg_mm(2 * c, 2 * c, g)


def pim(boy: float, cap: float) -> str:
    g = f'<rect x="0.5" y="0.5" width="{boy:.2f}" height="{cap:.2f}" rx="0.6" stroke="#111" stroke-width="0.35" fill="#e7c88f"/>'
    return _svg_mm(boy + 1.0, cap + 1.0, g)


def _ikon(govde: str, w: int = 60, h: int = 40) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" class="ikon">{govde}</svg>')


IKONLAR = {
    "kablobagi": _ikon('<path d="M6 20 Q6 6 20 6 L54 6" fill="none" stroke="#111" stroke-width="3"/>'
                       '<rect x="2" y="18" width="9" height="9" fill="#ddd" stroke="#111"/>'),
    "cubuk": _ikon('<rect x="2" y="17" width="56" height="6" rx="3" fill="#d9ad3a" stroke="#111"/>'),
    "tel": _ikon('<path d="M2 26 C15 6, 25 34, 38 14 S52 20, 58 10" fill="none" stroke="#777" stroke-width="2"/>'),
    "kece": _ikon('<rect x="14" y="10" width="32" height="20" rx="4" fill="#bbb" stroke="#111"/>'),
    "direnc": _ikon('<line x1="2" y1="20" x2="16" y2="20" stroke="#111" stroke-width="2"/>'
                    '<rect x="16" y="13" width="28" height="14" rx="5" fill="#e8d1a3" stroke="#111"/>'
                    '<rect x="22" y="13" width="3" height="14" fill="#c00"/><rect x="29" y="13" width="3" height="14" '
                    'fill="#c00"/><rect x="36" y="13" width="3" height="14" fill="#111"/>'
                    '<line x1="44" y1="20" x2="58" y2="20" stroke="#111" stroke-width="2"/>'),
    "seramik": _ikon('<circle cx="30" cy="14" r="9" fill="#e6a23c" stroke="#111"/>'
                     '<line x1="26" y1="22" x2="26" y2="38" stroke="#111" stroke-width="2"/>'
                     '<line x1="34" y1="22" x2="34" y2="38" stroke="#111" stroke-width="2"/>'),
    "adaptor": _ikon('<rect x="4" y="8" width="24" height="24" rx="3" fill="#333" stroke="#111"/>'
                     '<path d="M28 20 C40 20, 40 30, 56 30" fill="none" stroke="#111" stroke-width="2.5"/>'),
    "domino": _ikon('<rect x="8" y="8" width="44" height="24" rx="2" fill="#f2f2f2" stroke="#111"/>'
                    '<rect x="14" y="16" width="32" height="8" fill="#d4af37" stroke="#111" stroke-width="0.6"/>'
                    '<circle cx="21" cy="12" r="3" fill="#bbb" stroke="#111"/><circle cx="39" cy="12" r="3" '
                    'fill="#bbb" stroke="#111"/>'),
    "baslik": _ikon('<rect x="12" y="22" width="36" height="8" fill="#222"/>'
                    + "".join(f'<rect x="{17 + 12 * i}" y="6" width="3" height="30" fill="#d4af37" stroke="#111" '
                              f'stroke-width="0.5"/>' for i in range(3))),
    "usb": _ikon('<rect x="2" y="14" width="14" height="12" rx="2" fill="#ccc" stroke="#111"/>'
                 '<path d="M16 20 C30 20, 30 10, 58 10" fill="none" stroke="#333" stroke-width="3"/>'),
}


def eleman_svg(sekil: str, boy: float, cap: float) -> str:
    if sekil == "imbus":
        return imbus(boy, cap)
    if sekil == "ahsap":
        return ahsap(boy, cap)
    if sekil == "kk":
        return kk(boy, cap)
    if sekil == "somun":
        return somun(cap)
    if sekil == "pul":
        return pul(cap)
    if sekil == "pim":
        return pim(boy, cap)
    return IKONLAR[sekil]


CSS = """
@page { size: 297mm 210mm; margin: 0; }
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; background: #fff; }
body { font-family: "Segoe UI", "DejaVu Sans", Arial, sans-serif; color: #151515; font-size: 10pt; }
.sayfa { width: 297mm; min-height: 210mm; padding: 9mm 11mm 8mm 11mm; position: relative;
         page-break-after: always; break-after: page; }
.sayfa:last-child { page-break-after: auto; break-after: auto; }
.ust { display: flex; align-items: center; gap: 5mm; border-bottom: 0.6mm solid #151515; padding-bottom: 2.5mm; }
.no { width: 17mm; height: 17mm; border-radius: 50%; background: #151515; color: #fff; display: flex;
      align-items: center; justify-content: center; font-size: 22pt; font-weight: 800; flex: none; }
.baslik { flex: 1; }
.baslik .bolum { font-size: 8.5pt; text-transform: uppercase; letter-spacing: 0.8pt; color: #666; }
.baslik h2 { margin: 0.5mm 0 0 0; font-size: 16pt; }
.etiket { font-size: 8pt; color: #666; text-align: right; line-height: 1.35; }
.govde { display: flex; gap: 6mm; margin-top: 4mm; height: 160mm; }
.sol { flex: 1; display: flex; flex-direction: column; min-width: 0; }
.sag { width: 82mm; flex: none; display: flex; flex-direction: column; gap: 3mm; }
.gorseller { display: flex; gap: 3mm; height: 104mm; }
.gorseller.uzun { height: 152mm; }
.gorseller.dikey { flex-direction: column; height: 112mm; }
.gorsel { flex: 1; display: flex; flex-direction: column; min-width: 0; min-height: 0; border: 0.3mm solid #ddd;
          border-radius: 2mm; padding: 1.5mm; overflow: hidden; }
.gorseller { overflow: hidden; }
.gorsel img { width: 100%; height: 100%; object-fit: contain; min-height: 0; flex: 1; }
.gorsel .alt { font-size: 8pt; color: #555; text-align: center; margin-top: 1mm; }
ol.talimat { margin: 3mm 0 0 0; padding-left: 0; list-style: none; counter-reset: t; }
.talimat2 { display: flex; gap: 6mm; }
.talimat2 ol.talimat { flex: 1; min-width: 0; }
ol.talimat li { counter-increment: t; position: relative; padding-left: 7.5mm; margin-bottom: 1.8mm; line-height: 1.32;
                display: block; break-inside: avoid; page-break-inside: avoid; font-size: 9.6pt; }
ol.talimat li::before { content: counter(t); position: absolute; left: 0; top: 0; width: 5.4mm; height: 5.4mm;
                        border-radius: 50%; border: 0.4mm solid #151515; font-weight: 700; font-size: 8pt;
                        display: flex; align-items: center; justify-content: center; }
.kutu { border-radius: 2.5mm; padding: 2.5mm 3mm; }
.gerek { background: #e8f1fb; border: 0.4mm solid #9cc0e6; }
.gerek h3, .kontrol h3, .dikkat h3, .alet h3 { margin: 0 0 1.5mm 0; font-size: 9pt; text-transform: uppercase;
                                              letter-spacing: 0.6pt; }
.malz { display: grid; grid-template-columns: 1fr 1fr; gap: 1.8mm; }
.malz .m { display: flex; align-items: center; gap: 1.5mm; background: #fff; border-radius: 1.5mm; padding: 1mm;
           min-height: 15mm; }
.malz .m img { width: 16mm; height: 13mm; object-fit: contain; flex: none; }
.malz .m .svgk { width: 16mm; display: flex; justify-content: center; align-items: center; flex: none; }
.malz .m .svgk svg { max-width: 16mm; max-height: 12mm; }
.malz .m .svgk svg.ikon { width: 14mm; height: 10mm; }
.malz .adet { font-weight: 800; font-size: 12pt; }
.malz .ad { font-size: 7.6pt; line-height: 1.15; }
.kontrol { background: #e9f7ea; border: 0.4mm solid #8fcf94; }
.kontrol p, .dikkat p, .alet p { margin: 0; font-size: 9pt; line-height: 1.3; }
.dikkat { background: #fff3e0; border: 0.4mm solid #f0a640; }
.dikkat p + p { margin-top: 1.2mm; }
.alet { background: #f4f4f4; border: 0.3mm solid #d0d0d0; }
.delik { background: #f3eefb; border: 0.4mm solid #b9a3e0; }
.kablok { background: #eef7f8; border: 0.4mm solid #8cc6cc; }
.delik h3, .kablok h3 { margin: 0 0 1mm 0; font-size: 9pt; text-transform: uppercase; letter-spacing: 0.6pt; }
p.dk { margin: 0 0 1mm 0; font-size: 7pt; color: #666; }
.dgrid { display: grid; grid-template-columns: 1fr 1fr; column-gap: 3mm; row-gap: 0.4mm; font-size: 8pt; }
table.kt { border-collapse: collapse; width: 100%; font-size: 7.6pt; }
table.kt td { padding: 0.5mm 0.8mm; border-bottom: 0.2mm solid #cfe3e5; vertical-align: middle; }
table.kt .renk { width: 5mm; height: 3mm; }
.test { font-size: 8pt; color: #555; }
.ayak { position: absolute; bottom: 4mm; left: 11mm; right: 11mm; display: flex; justify-content: space-between;
        font-size: 7.5pt; color: #888; }
.yok { color: #999; font-style: italic; font-size: 9pt; }
/* ön sayfalar */
.kapak { display: flex; flex-direction: column; height: 190mm; }
.kapak h1 { font-size: 34pt; margin: 2mm 0 0 0; letter-spacing: -0.5pt; }
.kapak .alt1 { font-size: 13pt; color: #444; margin-top: 1mm; }
.kapak img { flex: 1; width: 100%; object-fit: contain; min-height: 0; }
.kapak .serit { display: flex; gap: 8mm; font-size: 10pt; color: #333; border-top: 0.6mm solid #151515; padding-top: 3mm; }
.kapak .serit b { font-size: 16pt; display: block; }
h1.sb { font-size: 20pt; margin: 0 0 3mm 0; border-bottom: 0.6mm solid #151515; padding-bottom: 2mm; }
.izgara { display: grid; gap: 2.5mm; }
.kart { border: 0.3mm solid #ccc; border-radius: 2mm; padding: 1.5mm; display: flex; flex-direction: column;
        align-items: center; text-align: center; }
.kart img { width: 100%; height: 20mm; object-fit: contain; }
.kart .ad { font-size: 8pt; line-height: 1.15; margin-top: 1mm; }
.kart .kod { font-size: 6.5pt; color: #888; }
.kart .adet { font-size: 11pt; font-weight: 800; }
.kart .yedek { font-size: 7pt; color: #c25e00; }
.kart.kolaj { padding: 0.8mm; }
.kart.kolaj img { height: 13mm; }
.kart.kolaj .ad { font-size: 6.4pt; }
.kart.kolaj .adet { font-size: 9pt; }
.vida1 svg.ikon { width: 14mm; height: 10mm; }
.kart svg.ikon { width: 22mm; height: 15mm; }
.yonust { display: flex; justify-content: space-between; font-weight: 800; font-size: 9.5pt; margin-bottom: 1mm; }
table.t { border-collapse: collapse; width: 100%; font-size: 8.6pt; }
table.t th { background: #151515; color: #fff; text-align: left; padding: 1.3mm 2mm; }
table.t td { border-bottom: 0.2mm solid #ddd; padding: 1.1mm 2mm; vertical-align: middle; }
.renk { display: inline-block; width: 9mm; height: 3.5mm; border: 0.2mm solid #333; border-radius: 0.8mm;
        vertical-align: middle; }
.vida1 { display: flex; align-items: center; gap: 4mm; }
.iki { display: flex; gap: 8mm; }
.iki > div { flex: 1; min-width: 0; }
ul.kural { margin: 0; padding-left: 5mm; font-size: 9.6pt; line-height: 1.4; }
ul.kural li { margin-bottom: 1.2mm; }
.isaret { display: inline-block; width: 6mm; height: 4mm; border: 0.3mm solid #333; vertical-align: middle;
          border-radius: 0.8mm; margin-right: 1.5mm; }
.yon { position: relative; }
.yon .e { position: absolute; font-weight: 800; font-size: 10pt; background: rgba(255,255,255,0.85); padding: 0.5mm 1.5mm;
          border-radius: 1mm; }
pre.sema { font-family: Consolas, "DejaVu Sans Mono", monospace; font-size: 8.4pt; line-height: 1.18; margin: 0 auto;
           white-space: pre; }
.icindekiler { columns: 2; column-gap: 8mm; font-size: 9.4pt; }
.icindekiler div { display: flex; gap: 2mm; break-inside: avoid; margin-bottom: 0.8mm; }
.icindekiler .n { width: 7mm; font-weight: 700; text-align: right; flex: none; }
.icindekiler .b { color: #666; font-size: 8pt; margin-top: 1.8mm; text-transform: uppercase; letter-spacing: 0.6pt; }
"""
