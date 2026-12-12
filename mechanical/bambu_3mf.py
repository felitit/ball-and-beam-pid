"""Bambu Studio proje (.3mf) yazici: mesh okuma + cok plakali proje paketi.

Cikti gcode ve onizleme gommez (dilimlenmemis proje). Kisisel veri yazilmaz:
DesignerUserId bos, kaynak dosya yolu yok, tarih yok (ayni girdi = ayni bayt).
"""

import json
import uuid
import zipfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from xml.sax.saxutils import quoteattr

import numpy as np

import bambu_yerlesim as Y

UYGULAMA = "BambuStudio-02.08.02.61"
ZIP_TARIHI = (1980, 1, 1, 0, 0, 0)
UUID_AD_ALANI = uuid.UUID("6f1d3a52-0b64-4d0b-9a55-2f0f2b6a9c11")
NS_CORE = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
NS_BAMBU = "http://schemas.bambulab.com/package/2021"
NS_PROD = "http://schemas.microsoft.com/3dmanufacturing/production/2015/06"
REL_MODEL = "http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"
XML_BASLIK = '<?xml version="1.0" encoding="UTF-8"?>\n'
MODEL_ETIKET = (f'<model unit="millimeter" xml:lang="en-US" xmlns="{NS_CORE}" '
                f'xmlns:BambuStudio="{NS_BAMBU}" xmlns:p="{NS_PROD}" requiredextensions="p">')
KOSE_HASSASIYET = 1e-6


@dataclass(frozen=True)
class Mesh:
    v: np.ndarray      # (n, 3) float
    t: np.ndarray      # (m, 3) int


@dataclass(frozen=True)
class Nesne:
    ad: str
    mesh_ad: str
    x: float           # nesne kutusunun plaka-yerel sol-alt kosesi
    y: float
    plaka: int         # 0-tabanli
    ayarlar: tuple = ()


def _yerel(etiket: str) -> str:
    return etiket.rsplit("}", 1)[-1]


def _kose_birlestir(v: np.ndarray, t: np.ndarray) -> Mesh:
    yuvarlak = np.round(v / KOSE_HASSASIYET).astype(np.int64)
    _, ilk, ters = np.unique(yuvarlak, axis=0, return_index=True, return_inverse=True)
    ters = np.asarray(ters).reshape(-1)
    return Mesh(v[ilk], ters[t])


def mesh_oku_xml(veri: bytes) -> Mesh:
    """Duz (cadquery) ya da Bambu alt-model XML'inden mesh; ortak koseleri birlestirir."""
    kok = ET.fromstring(veri)
    kose = [(float(e.get("x")), float(e.get("y")), float(e.get("z")))
            for e in kok.iter() if _yerel(e.tag) == "vertex"]
    ucgen = [(int(e.get("v1")), int(e.get("v2")), int(e.get("v3")))
             for e in kok.iter() if _yerel(e.tag) == "triangle"]
    return _kose_birlestir(np.array(kose, dtype=float), np.array(ucgen, dtype=np.int64))


def mesh_oku(yol: str) -> Mesh:
    with zipfile.ZipFile(yol) as z:
        ad = next(n for n in z.namelist() if n.endswith(".model") and n.startswith("3D/"))
        return mesh_oku_xml(z.read(ad))


def sinirlar(mesh: Mesh):
    """((xmin, ymin, zmin), (genislik, derinlik, yukseklik))."""
    alt, ust = mesh.v.min(axis=0), mesh.v.max(axis=0)
    return tuple(float(a) for a in alt), tuple(float(a) for a in (ust - alt))


def taban_alani(mesh: Mesh, tol: float = 1e-4) -> float:
    """Tabla (zmin) duzlemindeki ucgenlerin alan toplami, mm^2."""
    zmin = mesh.v[:, 2].min()
    tri = mesh.v[mesh.t]
    tabanda = np.all(np.abs(tri[:, :, 2] - zmin) < tol, axis=1)
    a, b, c = (tri[tabanda][:, i, :2] for i in range(3))
    u, w = b - a, c - a
    return float(np.abs(u[:, 0] * w[:, 1] - u[:, 1] * w[:, 0]).sum() / 2.0)


def _sayi(x: float) -> str:
    s = f"{float(x):.6f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def _uid(*parca) -> str:
    return str(uuid.uuid5(UUID_AD_ALANI, "/".join(str(p) for p in parca)))


def _alt_model_xml(mesh: Mesh, anahtar: str, kimlik: int) -> str:
    kose = "".join(f'<vertex x="{_sayi(x)}" y="{_sayi(y)}" z="{_sayi(z)}"/>' for x, y, z in mesh.v)
    ucgen = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in mesh.t)
    return (XML_BASLIK + MODEL_ETIKET
            + '<metadata name="BambuStudio:3mfVersion">1</metadata><resources>'
            + f'<object id="{kimlik}" p:UUID="{_uid(anahtar, "mesh")}" type="model"><mesh>'
            + f'<vertices>{kose}</vertices><triangles>{ucgen}</triangles></mesh></object>'
            + '</resources></model>')


def _model_xml(nesneler, mesh_dosyalari, ofsetler, mins) -> str:
    kaynak, yapi = [], []
    for i, n in enumerate(nesneler, start=1):
        dosya = mesh_dosyalari[n.mesh_ad]
        kaynak.append(
            f'<object id="{i}" p:UUID="{_uid(i, "obj")}" type="model"><components>'
            f'<component p:path="/3D/Objects/object_{dosya}.model" objectid="{dosya}" '
            f'p:UUID="{_uid(i, "comp")}" transform="1 0 0 0 1 0 0 0 1 0 0 0"/>'
            '</components></object>')
        ox, oy = ofsetler[n.plaka]
        mx, my, mz = mins[n.mesh_ad]
        tx, ty, tz = ox + n.x - mx, oy + n.y - my, -mz
        yapi.append(f'<item objectid="{i}" p:UUID="{_uid(i, "item")}" '
                    f'transform="1 0 0 0 1 0 0 0 1 {_sayi(tx)} {_sayi(ty)} {_sayi(tz)}" printable="1"/>')
    ust = (f'<metadata name="Application">{UYGULAMA}</metadata>'
           '<metadata name="BambuStudio:3mfVersion">1</metadata>'
           '<metadata name="DesignerUserId"></metadata>')
    return (XML_BASLIK + MODEL_ETIKET + ust + "<resources>" + "".join(kaynak) + "</resources>"
            + f'<build p:UUID="{_uid("build")}">' + "".join(yapi) + "</build></model>")


def _meta(anahtar: str, deger) -> str:
    return f"<metadata key={quoteattr(anahtar)} value={quoteattr(str(deger))}/>"


def _nesne_ayar_xml(i: int, n: Nesne, yuz: int, parca_kimligi: int) -> str:
    ek = "".join(_meta(k, v) for k, v in n.ayarlar)
    parca = (f'<part id="{parca_kimligi}" subtype="normal_part">' + _meta("name", n.ad)
             + _meta("matrix", "1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1") + "</part>")
    return (f'<object id="{i}">' + _meta("name", n.ad) + _meta("extruder", 1) + ek
            + f'<metadata face_count="{yuz}"/>' + parca + "</object>")


def _plaka_xml(indeks: int, ad: str, ornekler) -> str:
    inst = "".join(
        "<model_instance>" + _meta("object_id", oid) + _meta("instance_id", 0)
        + _meta("identify_id", 1000 + oid) + "</model_instance>" for oid in ornekler)
    return ("<plate>" + _meta("plater_id", indeks + 1) + _meta("plater_name", ad)
            + _meta("locked", "false") + inst + "</plate>")


def _model_ayar_xml(nesneler, plaka_adlari, meshler, dosyalar) -> str:
    govde = "".join(_nesne_ayar_xml(i, n, len(meshler[n.mesh_ad].t), dosyalar[n.mesh_ad])
                    for i, n in enumerate(nesneler, start=1))
    plakalar = "".join(
        _plaka_xml(p, ad, [i for i, n in enumerate(nesneler, start=1) if n.plaka == p])
        for p, ad in enumerate(plaka_adlari))
    return XML_BASLIK + "<config>" + govde + plakalar + "</config>"


def _kok_dosyalar(dosya_sayisi: int) -> dict:
    tipler = (XML_BASLIK + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
              '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
              '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
              '</Types>')
    rel = ('<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
           + "{}</Relationships>")
    kok = rel.format(f'<Relationship Target="/3D/3dmodel.model" Id="rel-1" Type="{REL_MODEL}"/>')
    alt = rel.format("".join(
        f'<Relationship Target="/3D/Objects/object_{k}.model" Id="rel-{k}" Type="{REL_MODEL}"/>'
        for k in range(1, dosya_sayisi + 1)))
    return {"[Content_Types].xml": tipler, "_rels/.rels": XML_BASLIK + kok,
            "3D/_rels/3dmodel.model.rels": XML_BASLIK + alt}


def proje_yaz(yol: str, meshler: dict, nesneler, plaka_adlari, proje_ayari: dict) -> None:
    """Cok plakali Bambu proje paketi yaz (dilimlenmemis, gcode gomulu degil)."""
    nesneler = list(nesneler)
    sira = list(dict.fromkeys(n.mesh_ad for n in nesneler))
    dosyalar = {ad: k for k, ad in enumerate(sira, start=1)}
    mins = {ad: sinirlar(meshler[ad])[0] for ad in sira}
    ofsetler = [Y.plaka_ofset(p, len(plaka_adlari)) for p in range(len(plaka_adlari))]
    icerik = _kok_dosyalar(len(sira))
    icerik["3D/3dmodel.model"] = _model_xml(nesneler, dosyalar, ofsetler, mins)
    for ad, k in dosyalar.items():
        icerik[f"3D/Objects/object_{k}.model"] = _alt_model_xml(meshler[ad], ad, k)
    icerik["Metadata/model_settings.config"] = _model_ayar_xml(nesneler, plaka_adlari, meshler, dosyalar)
    icerik["Metadata/project_settings.config"] = json.dumps(proje_ayari, indent=4, ensure_ascii=False)
    with zipfile.ZipFile(yol, "w", zipfile.ZIP_DEFLATED) as z:
        for ad, veri in icerik.items():
            bilgi = zipfile.ZipInfo(ad, date_time=ZIP_TARIHI)
            bilgi.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(bilgi, veri.encode("utf-8"))
