"""(a) Test kuponlari: tek plaka, kucuk ve hizli basilir.

Satirlar (ustten alta, soldan saga artan capla):
  1) 3 mm cubuk delikleri 3.0 / 3.1 / 3.2 / 3.3
  2) 623ZZ yuvalari 10.0 / 10.1 / 10.2 / 10.3 (4.2 derin, 3 mm mil deligi)
  3) M3 delikleri 3.0 / 3.1 / 3.2 / 3.3 / 3.4
  4) M4: delik 4.0 / 4.2 / 4.4, uzun yuva 4.4 x 14, somun cebi
"""

import cadquery as cq

import params as P
from yardimci import hex_somun, kutu, sil_z

PLAKA_T = 6.0
ADIM = 16.0


def _etiket(metin, x, y):
    """Plakanin ust yuzune 0.5 mm oyma sayi icin katilar (font yoksa bos)."""
    try:
        return (cq.Workplane("XY").workplane(offset=PLAKA_T - 0.5)
                .center(x, y).text(metin, 3.0, -0.5, combine=False)).vals()
    except Exception:
        return []


def kupon():
    n_sutun = 5
    gen = 12.0 + ADIM * n_sutun + 8.0
    yuk = 4 * 17.0 + 8.0
    plaka = kutu(0, gen, 0, yuk, 0, PLAKA_T)
    x0 = 14.0
    yazilar = []
    satirlar = [
        ("cubuk", [3.0, 3.1, 3.2, 3.3]),
        ("rulman", [10.0, 10.1, 10.2, 10.3]),
        ("m3", [3.0, 3.1, 3.2, 3.3, 3.4]),
        ("m4", [4.0, 4.2, 4.4]),
    ]
    for si, (tur, caplar) in enumerate(satirlar):
        y = yuk - 12.0 - si * 17.0
        for i, d in enumerate(caplar):
            x = x0 + i * ADIM
            if tur == "rulman":
                plaka = plaka.cut(sil_z(d, x, y, PLAKA_T - P.RULMAN_YUVA_DER, PLAKA_T + 1))
                plaka = plaka.cut(sil_z(P.MIL_DELIK, x, y, -1, PLAKA_T + 1))
            else:
                plaka = plaka.cut(sil_z(d, x, y, -1, PLAKA_T + 1))
            yazilar += _etiket(f"{d:.1f}", x, y - 7.2)
    # M4 satiri sonuna: uzun yuva ve somun cebi
    y = yuk - 12.0 - 3 * 17.0
    xs = x0 + 3 * ADIM
    yuva = (cq.Workplane("XY").workplane(offset=-1).center(xs, y)
            .slot2D(14.0, P.M4_DELIK, 0).extrude(PLAKA_T + 2))
    plaka = plaka.cut(yuva)
    xn = x0 + 4 * ADIM
    plaka = plaka.cut(sil_z(4.4, xn, y, -1, PLAKA_T + 1))
    plaka = plaka.cut(hex_somun(P.M4_ADAM, xn, y, PLAKA_T - 3.4, PLAKA_T + 1))
    if yazilar:
        plaka = plaka.cut(cq.Workplane('XY').add(cq.Compound.makeCompound(yazilar)))
    return plaka
