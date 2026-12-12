"""Bambu plakasi yerlesimi: plaka ofsetleri ve deterministik alt-sol paketleme.

Tum olculer mm. Konumlar plaka-yereldir (sol-alt kose 0,0); `Yer.x/y` nesne
kutusunun (brim haric) sol-alt kosesidir.
"""

import math
from dataclasses import dataclass

YATAK = 256.0                  # P1S / A1 tabla kenari
PLAKA_ADIM_KATSAYISI = 1.2     # Bambu: plakalar arasi adim = 1.2 x tabla
KENAR = 4.0                    # kenar payi (brim dahil)
UZUN_KENAR = 3.0               # 250 mm gibi uzun parcalarda kenar payi (3..253)
UZUN_ESIK = 248.0              # bu genisligin ustu "uzun parca"
ARA = 6.0                      # nesneler arasi bosluk (brim payi ustune eklenir)
DISLAMA_PAYI = 4.0             # dislama alanina en az bu kadar uzak
EPS = 1e-6
P1S_DISLAMA = ((0.0, 0.0, 18.0, 28.0),)   # (x0, y0, x1, y1) sol-alt


@dataclass(frozen=True)
class Kutu:
    ad: str
    genislik: float
    derinlik: float
    brim: float = 0.0


@dataclass(frozen=True)
class Yer:
    kutu: Kutu
    x: float
    y: float


def plaka_sutun_sayisi(adet: int) -> int:
    """Bambu kurali: round(sqrt(n)); deger > round ise +1."""
    kok = math.sqrt(adet)
    sutun = int(math.floor(kok + 0.5))
    return sutun + 1 if kok > sutun else sutun


def plaka_ofset(indeks: int, adet: int) -> tuple[float, float]:
    """0-tabanli plaka indeksi icin dunya ofseti (x, y)."""
    sutun = plaka_sutun_sayisi(adet)
    adim = PLAKA_ADIM_KATSAYISI * YATAK
    return (indeks % sutun) * adim, -(indeks // sutun) * adim


def bosluk(a: Yer, b: Yer) -> float:
    """Iki nesne kutusu arasindaki bosluk (negatifse ic ice)."""
    dx = max(a.x - (b.x + b.kutu.genislik), b.x - (a.x + a.kutu.genislik))
    dy = max(a.y - (b.y + b.kutu.derinlik), b.y - (a.y + a.kutu.derinlik))
    return max(dx, dy)


def _kenar_payi_x(kutu: Kutu) -> float:
    uzun = kutu.genislik > UZUN_ESIK and kutu.brim == 0
    return (UZUN_KENAR if uzun else KENAR) + kutu.brim


def _kenar_payi_y(kutu: Kutu) -> float:
    return KENAR + kutu.brim


def _kenar_hatasi(y: Yer, yatak: float, tol: float = EPS) -> list[str]:
    k = y.kutu
    px, py = _kenar_payi_x(k), _kenar_payi_y(k)
    if (y.x < px - tol or y.y < py - tol
            or y.x + k.genislik > yatak - px + tol
            or y.y + k.derinlik > yatak - py + tol):
        return [f"{k.ad}: kenar payi ihlali ({y.x:.2f},{y.y:.2f})"]
    return []


def _dislama_hatasi(y: Yer, dislama, tol: float = EPS) -> list[str]:
    k = y.kutu
    x0, y0 = y.x - k.brim, y.y - k.brim
    x1, y1 = y.x + k.genislik + k.brim, y.y + k.derinlik + k.brim
    for zx0, zy0, zx1, zy1 in dislama:
        if (x0 < zx1 + DISLAMA_PAYI - tol and x1 > zx0 - DISLAMA_PAYI + tol
                and y0 < zy1 + DISLAMA_PAYI - tol and y1 > zy0 - DISLAMA_PAYI + tol):
            return [f"{k.ad}: dislama alani ihlali ({y.x:.2f},{y.y:.2f})"]
    return []


def gerekli_bosluk(a: Kutu, b: Kutu) -> float:
    return ARA + a.brim + b.brim


def _cakisma_hatasi(a: Yer, b: Yer, tol: float = EPS) -> list[str]:
    if bosluk(a, b) < gerekli_bosluk(a.kutu, b.kutu) - tol:
        return [f"{a.kutu.ad} / {b.kutu.ad}: cakisma ya da yetersiz bosluk "
                f"({bosluk(a, b):.2f} < {gerekli_bosluk(a.kutu, b.kutu):.2f})"]
    return []


def _tek_hatalar(y: Yer, onceki, yatak: float, dislama, tol: float = EPS) -> list[str]:
    hatalar = _kenar_hatasi(y, yatak, tol) + _dislama_hatasi(y, dislama, tol)
    for p in onceki:
        hatalar += _cakisma_hatasi(y, p, tol)
    return hatalar


def yerlesim_hatalari(yerler, yatak: float = YATAK, dislama=P1S_DISLAMA, tol: float = EPS) -> list[str]:
    """Kenar, dislama ve nesne-nesne bosluk ihlallerini listeler (bos = temiz)."""
    hatalar: list[str] = []
    yerler = list(yerler)
    for i, y in enumerate(yerler):
        hatalar += _tek_hatalar(y, yerler[:i], yatak, dislama, tol)
    return hatalar


def _adaylar(kutu: Kutu, yerlesenler, dislama) -> tuple[list[float], list[float]]:
    xs = {_kenar_payi_x(kutu)}
    ys = {_kenar_payi_y(kutu)}
    for z in dislama:
        xs.add(z[2] + DISLAMA_PAYI + kutu.brim)
        ys.add(z[3] + DISLAMA_PAYI + kutu.brim)
    for p in yerlesenler:
        ara = gerekli_bosluk(kutu, p.kutu)
        xs.add(p.x + p.kutu.genislik + ara)
        ys.add(p.y + p.kutu.derinlik + ara)
    return sorted(round(v, 6) for v in xs), sorted(round(v, 6) for v in ys)


def _en_iyi_yer(kutu: Kutu, yerlesenler, yatak: float, dislama) -> Yer:
    xs, ys = _adaylar(kutu, yerlesenler, dislama)
    for y in ys:                       # once en alt, sonra en sol
        for x in xs:
            aday = Yer(kutu, x, y)
            if not _tek_hatalar(aday, yerlesenler, yatak, dislama):
                return aday
    raise ValueError(f"{kutu.ad} plakaya sigmiyor")


def paketle(kutular, yatak: float = YATAK, dislama=P1S_DISLAMA) -> list[Yer]:
    """Alt-sol sezgisel paketleme; buyuk alan once. Girdi sirasiyla doner."""
    kutular = list(kutular)
    sira = sorted(range(len(kutular)),
                  key=lambda i: (-kutular[i].genislik * kutular[i].derinlik,
                                 kutular[i].ad, i))
    yerlesen: dict[int, Yer] = {}
    for i in sira:
        yerlesen[i] = _en_iyi_yer(kutular[i], list(yerlesen.values()), yatak, dislama)
    return [yerlesen[i] for i in range(len(kutular))]
