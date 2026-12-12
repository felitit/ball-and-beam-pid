"""Kucuk CadQuery yardimcilari (kutu, silindir, prizma, disa aktarim)."""

import os

import cadquery as cq

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")


def kutu(x0, x1, y0, y1, z0, z1):
    """Eksen hizali kutu, kose koordinatlariyla."""
    return (cq.Workplane("XY")
            .box(x1 - x0, y1 - y0, z1 - z0, centered=False)
            .translate((x0, y0, z0)))


def sil(d, p0, yon, boy):
    """p0 noktasindan yon (birim eksen) boyunca silindir."""
    s = cq.Solid.makeCylinder(d / 2.0, boy, cq.Vector(*p0), cq.Vector(*yon))
    return cq.Workplane("XY").add(s)


def sil_y(d, x, z, y0, y1):
    return sil(d, (x, y0, z), (0, 1, 0), y1 - y0)


def sil_x(d, y, z, x0, x1):
    return sil(d, (x0, y, z), (1, 0, 0), x1 - x0)


def sil_z(d, x, y, z0, z1):
    return sil(d, (x, y, z0), (0, 0, 1), z1 - z0)


def prizma_yz(pts, x0, x1):
    """(y, z) cokgenini x0..x1 arasinda x yonunde uzat."""
    w = cq.Workplane("YZ").polyline(pts).close().extrude(x1 - x0)
    return w.translate((x0, 0, 0))


def prizma_xz(pts, y0, y1):
    """(x, z) cokgenini y0..y1 arasinda y yonunde uzat."""
    w = cq.Workplane("XZ").polyline(pts).close().extrude(y1 - y0)
    # "XZ" duzleminin normali -y: [-(y1-y0), 0] araligina uzar
    return w.translate((0, y1, 0))


def prizma_xy(pts, z0, z1):
    w = cq.Workplane("XY").polyline(pts).close().extrude(z1 - z0)
    return w.translate((0, 0, z0))


def hex_somun(ak, x, y, z0, z1):
    """z yonunde altigen cep (ak = anahtar acikligi)."""
    return (cq.Workplane("XY").workplane(offset=z0).center(x, y)
            .polygon(6, ak / 0.8660254).extrude(z1 - z0))


def hex_prizma_y(ak, x, z, y0, y1):
    """y yonunde altigen cep; duz kenarlar x yonune bakar (anahtar acikligi ak)."""
    import math
    R = ak / math.sqrt(3.0)
    pts = [(x + R * math.cos(math.radians(30 + 60 * k)),
            z + R * math.sin(math.radians(30 + 60 * k))) for k in range(6)]
    return prizma_xz(pts, y0, y1)


def birlestir(parcalar):
    s = parcalar[0]
    for p in parcalar[1:]:
        s = s.union(p)
    return s


def bbox(shape):
    b = shape.val().BoundingBox() if hasattr(shape, "val") else shape.BoundingBox()
    return b


def boyutlar(shape):
    b = bbox(shape)
    return (b.xlen, b.ylen, b.zlen)


def baski_yonu(shape, rot=None):
    """Parcayi baski yonune cevir ve kose orijine otur (z tabana)."""
    s = shape
    if rot:
        eksen, aci = rot
        v = {"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}[eksen]
        s = s.rotate((0, 0, 0), v, aci)
    b = bbox(s)
    return s.translate((-b.xmin, -b.ymin, -b.zmin))


def disa_aktar(shape, ad, rot=None):
    """out/stl/<ad>.stl ve out/3mf/<ad>.3mf yaz; boyutlari dondur."""
    s = baski_yonu(shape, rot)
    for alt, uz in (("stl", "stl"), ("3mf", "3mf")):
        klasor = os.path.join(OUT, alt)
        os.makedirs(klasor, exist_ok=True)
        cq.exporters.export(s, os.path.join(klasor, ad + "." + uz),
                            tolerance=0.01, angularTolerance=0.1)
    return boyutlar(s)
