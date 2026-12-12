"""Montaj kılavuzu görselleri: cadquery montajını bir kez üçgenler, VTK ile IKEA tarzı (düz dolgu + siyah kenar) çizer.

Kullanım: kilavuz.py çağırır. Önbellek: out/kilavuz/_onbellek/*.vtp (montaj değişirse klasörü sil).
"""

import os
from dataclasses import dataclass, field

import vtk

BURADA = os.path.dirname(os.path.abspath(__file__))
ONBELLEK = os.path.join(BURADA, "out", "kilavuz", "_onbellek")

GRI = (0.90, 0.90, 0.89)        # önceki adımlarda takılmış parçalar
YENI = (0.98, 0.62, 0.16)       # bu adımda takılan parçalar (turuncu)
VURGU2 = (0.25, 0.55, 0.95)     # ikinci vurgu (mavi)
AHSAP = (0.95, 0.88, 0.74)      # MDF / çıta (soluk)
KENAR = (0.08, 0.08, 0.08)


# --------------------------------------------------------------------------- mesh önbelleği
def _yaz_vtp(pd: vtk.vtkPolyData, yol: str) -> None:
    w = vtk.vtkXMLPolyDataWriter()
    w.SetFileName(yol)
    w.SetInputData(pd)
    w.SetDataModeToBinary()
    w.Write()


def _oku_vtp(yol: str) -> vtk.vtkPolyData:
    r = vtk.vtkXMLPolyDataReader()
    r.SetFileName(yol)
    r.Update()
    pd = vtk.vtkPolyData()
    pd.DeepCopy(r.GetOutput())
    return pd


def _cq_to_pd(shape) -> vtk.vtkPolyData:
    s = shape.val() if hasattr(shape, "val") else shape
    return s.toVtkPolyData(0.08, 0.25, normals=False)


def kaynak_zamani() -> float:
    """Geometriyi belirleyen kodun en yeni değişiklik zamanı (params, montaj, gorsel_montaj, parcalar/*)."""
    yollar = [os.path.join(BURADA, f) for f in ("params.py", "montaj.py", "gorsel_montaj.py", "kinematik.py",
                                                "yardimci.py")]
    pk = os.path.join(BURADA, "parcalar")
    yollar += [os.path.join(pk, f) for f in os.listdir(pk) if f.endswith(".py")]
    return max(os.path.getmtime(y) for y in yollar if os.path.exists(y))


def montaj_meshleri(r_b: float = 200.0, phi: float = 0.0) -> dict:
    """{ad: vtkPolyData}: gorsel_montaj.eklenecekler listesindeki tüm parçalar (taban çerçevesi).
    Önbellek, geometri kodu değişince kendiliğinden yenilenir."""
    os.makedirs(ONBELLEK, exist_ok=True)
    isaret = os.path.join(ONBELLEK, f"_tamam_{r_b:g}_{phi:g}.txt")
    if os.path.exists(isaret) and os.path.getmtime(isaret) >= kaynak_zamani():
        with open(isaret, encoding="utf-8") as f:
            adlar = f.read().split()
        return {ad: _oku_vtp(os.path.join(ONBELLEK, ad + ".vtp")) for ad in adlar}
    import gorsel_montaj as G
    liste, _ = G.eklenecekler(r_b, phi)
    sonuc = {}
    for ad, shape, *_ in liste:
        pd = _cq_to_pd(shape)
        _yaz_vtp(pd, os.path.join(ONBELLEK, ad + ".vtp"))
        sonuc[ad] = pd
    with open(isaret, "w", encoding="utf-8") as f:
        f.write("\n".join(sonuc))
    return sonuc


def kablo_meshleri() -> dict:
    """{K..: vtkPolyData}: out/gorsel/kablo/K*.step (kablo_yolu.py çıktısı, r_b = 200 statik poz)."""
    klasor = os.path.join(BURADA, "out", "gorsel", "kablo")
    os.makedirs(ONBELLEK, exist_ok=True)
    sonuc = {}
    for ad in sorted(os.listdir(klasor)):
        if not (ad.startswith("K") and ad.endswith(".step")):
            continue
        kod = os.path.splitext(ad)[0].split("_")[0]
        vtp = os.path.join(ONBELLEK, f"kablo_{kod}.vtp")
        if os.path.exists(vtp) and os.path.getmtime(vtp) >= os.path.getmtime(os.path.join(klasor, ad)):
            sonuc[kod] = _oku_vtp(vtp)
            continue
        import cadquery as cq
        wp = cq.importers.importStep(os.path.join(klasor, ad))
        pd = _cq_to_pd(cq.Compound.makeCompound(wp.vals()))
        _yaz_vtp(pd, vtp)
        sonuc[kod] = pd
    return sonuc


def stl_mesh(yol: str) -> vtk.vtkPolyData:
    r = vtk.vtkSTLReader()
    r.SetFileName(yol)
    r.Update()
    pd = vtk.vtkPolyData()
    pd.DeepCopy(r.GetOutput())
    return pd


# --------------------------------------------------------------------------- sahne
@dataclass(frozen=True)
class Parca:
    pd: vtk.vtkPolyData
    renk: tuple
    kayma: tuple = (0.0, 0.0, 0.0)     # patlatılmış görünüm ötelemesi (mm)
    saydam: float = 1.0
    odak: bool = False                 # kamera bu parçalara göre çerçevelenir


@dataclass
class Sahne:
    parcalar: list = field(default_factory=list)
    oklar: list = field(default_factory=list)          # [(p0, p1)] kesik çizgi + ok başı


def _tasi(pd: vtk.vtkPolyData, kayma: tuple) -> vtk.vtkPolyData:
    if tuple(kayma) == (0.0, 0.0, 0.0):
        return pd
    t = vtk.vtkTransform()
    t.Translate(*kayma)
    f = vtk.vtkTransformPolyDataFilter()
    f.SetTransform(t)
    f.SetInputData(pd)
    f.Update()
    return f.GetOutput()


def _aktor_ekle(ren: vtk.vtkRenderer, p: Parca) -> vtk.vtkPolyData:
    pd = _tasi(p.pd, p.kayma)
    norm = vtk.vtkPolyDataNormals()
    norm.SetInputData(pd)
    norm.SetFeatureAngle(35)
    norm.SplittingOn()
    m = vtk.vtkPolyDataMapper()
    m.SetInputConnection(norm.GetOutputPort())
    m.SetResolveCoincidentTopologyToPolygonOffset()
    m.SetRelativeCoincidentTopologyPolygonOffsetParameters(2.0, 2.0)
    a = vtk.vtkActor()
    a.SetMapper(m)
    pr = a.GetProperty()
    pr.SetColor(*p.renk)
    pr.SetAmbient(0.55)
    pr.SetDiffuse(0.5)
    pr.SetSpecular(0.0)
    pr.SetOpacity(p.saydam)
    ren.AddActor(a)
    fe = vtk.vtkFeatureEdges()
    fe.SetInputData(pd)
    fe.SetFeatureAngle(40)
    fe.BoundaryEdgesOn()
    fe.FeatureEdgesOn()
    fe.ManifoldEdgesOff()
    fe.NonManifoldEdgesOff()
    fe.ColoringOff()
    em = vtk.vtkPolyDataMapper()
    em.SetInputConnection(fe.GetOutputPort())
    ea = vtk.vtkActor()
    ea.SetMapper(em)
    ea.GetProperty().SetColor(*KENAR)
    ea.GetProperty().SetLineWidth(1.4)
    ea.GetProperty().SetOpacity(min(1.0, p.saydam + 0.2))
    ren.AddActor(ea)
    return pd


def _siluet_ekle(ren: vtk.vtkRenderer, pd: vtk.vtkPolyData) -> None:
    s = vtk.vtkPolyDataSilhouette()
    s.SetInputData(pd)
    s.SetCamera(ren.GetActiveCamera())
    s.BorderEdgesOn()
    m = vtk.vtkPolyDataMapper()
    m.SetInputConnection(s.GetOutputPort())
    a = vtk.vtkActor()
    a.SetMapper(m)
    a.GetProperty().SetColor(*KENAR)
    a.GetProperty().SetLineWidth(2.0)
    ren.AddActor(a)


def _ok_ekle(ren: vtk.vtkRenderer, p0: tuple, p1: tuple) -> None:
    ln = vtk.vtkLineSource()
    ln.SetPoint1(*p0)
    ln.SetPoint2(*p1)
    ln.SetResolution(40)
    m = vtk.vtkPolyDataMapper()
    m.SetInputConnection(ln.GetOutputPort())
    a = vtk.vtkActor()
    a.SetMapper(m)
    a.GetProperty().SetColor(0.85, 0.1, 0.1)
    a.GetProperty().SetLineWidth(3.0)
    ren.AddActor(a)
    d = [p1[i] - p0[i] for i in range(3)]
    boy = sum(x * x for x in d) ** 0.5 or 1.0
    k = vtk.vtkConeSource()
    h = min(9.0, boy * 0.3)
    k.SetHeight(h)
    k.SetRadius(h * 0.35)
    k.SetResolution(24)
    k.SetDirection(*[x / boy for x in d])
    k.SetCenter(*[p1[i] - d[i] / boy * h / 2 for i in range(3)])
    km = vtk.vtkPolyDataMapper()
    km.SetInputConnection(k.GetOutputPort())
    ka = vtk.vtkActor()
    ka.SetMapper(km)
    ka.GetProperty().SetColor(0.85, 0.1, 0.1)
    ka.GetProperty().SetAmbient(1.0)
    ren.AddActor(ka)


def _sinir(pds: list) -> tuple:
    b = [1e9, -1e9, 1e9, -1e9, 1e9, -1e9]
    for pd in pds:
        x = pd.GetBounds()
        for i in range(3):
            b[2 * i] = min(b[2 * i], x[2 * i])
            b[2 * i + 1] = max(b[2 * i + 1], x[2 * i + 1])
    return tuple(b)


GORUS = {
    "iso": ((0.55, -1.0, 0.62), (0, 0, 1)),        # önden-sağdan-yukarıdan (ön = -y)
    "iso_sol": ((-0.55, -1.0, 0.62), (0, 0, 1)),
    "iso_arka": ((0.55, 1.0, 0.62), (0, 0, 1)),
    "iso_alt": ((0.45, -1.0, -0.8), (0, 0, 1)),
    "ust": ((0.0, 0.0, 1.0), (0, 1, 0)),
    "alt": ((0.0, 0.0, -1.0), (0, -1, 0)),     # uzun kenar ekseninde ters çevrilmiş taban: +x sağda, ön yukarıda
    "on": ((0.0, -1.0, 0.15), (0, 0, 1)),
    "yan": ((1.0, -0.25, 0.3), (0, 0, 1)),
    "yan_sol": ((-1.0, -0.25, 0.3), (0, 0, 1)),
}


def _cercevele(ren: vtk.vtkRenderer, b: tuple, gorus: str, boyut: tuple, pay: float) -> None:
    yon, ust = GORUS[gorus]
    n = sum(x * x for x in yon) ** 0.5
    yon = [x / n for x in yon]
    cam = ren.GetActiveCamera()
    cam.ParallelProjectionOn()
    c = [(b[0] + b[1]) / 2, (b[2] + b[3]) / 2, (b[4] + b[5]) / 2]
    cam.SetFocalPoint(*c)
    cam.SetPosition(*[c[i] + 3000 * yon[i] for i in range(3)])
    cam.SetViewUp(*ust)
    cam.OrthogonalizeViewUp()
    # kamera eksenleri: sağ = yon x up
    up = cam.GetViewUp()
    dop = [-x for x in yon]
    sag = [dop[1] * up[2] - dop[2] * up[1], dop[2] * up[0] - dop[0] * up[2], dop[0] * up[1] - dop[1] * up[0]]
    koseler = [(x, y, z) for x in b[0:2] for y in b[2:4] for z in b[4:6]]
    us = [sum((k[i] - c[i]) * sag[i] for i in range(3)) for k in koseler]
    vs = [sum((k[i] - c[i]) * up[i] for i in range(3)) for k in koseler]
    asp = boyut[0] / boyut[1]
    yarim_g = (max(us) - min(us)) / 2.0
    yarim_y = (max(vs) - min(vs)) / 2.0
    olcek = max(yarim_y, yarim_g / asp) * pay
    du, dv = (max(us) + min(us)) / 2.0, (max(vs) + min(vs)) / 2.0
    fc = [c[i] + du * sag[i] + dv * up[i] for i in range(3)]
    cam.SetFocalPoint(*fc)
    cam.SetPosition(*[fc[i] + 3000 * yon[i] for i in range(3)])
    cam.SetParallelScale(max(olcek, 1.0))
    ren.ResetCameraClippingRange()


def ciz(sahne: Sahne, dosya: str, gorus: str = "iso", boyut: tuple = (1600, 1000), pay: float = 1.10,
        noktalar: tuple = ()) -> list:
    """Sahneyi PNG'ye çizer. noktalar: 3B dünya noktaları; dönüş: her birinin resimdeki (x, y) pikseli (sol üst 0)."""
    ren = vtk.vtkRenderer()
    ren.SetBackground(1, 1, 1)
    win = vtk.vtkRenderWindow()
    win.SetOffScreenRendering(1)
    win.AddRenderer(ren)
    win.SetSize(*boyut)
    win.SetMultiSamples(8)
    hepsi, odak = [], []
    for p in sahne.parcalar:
        pd = _aktor_ekle(ren, p)
        hepsi.append(pd)
        if p.odak:
            odak.append(pd)
    for p0, p1 in sahne.oklar:
        _ok_ekle(ren, p0, p1)
        odak_nokta = vtk.vtkPolyData()
        pts = vtk.vtkPoints()
        pts.InsertNextPoint(*p0)
        pts.InsertNextPoint(*p1)
        odak_nokta.SetPoints(pts)
        if odak:
            odak.append(odak_nokta)
    _cercevele(ren, _sinir(odak or hepsi), gorus, boyut, pay)
    for pd in hepsi:
        _siluet_ekle(ren, pd)
    win.Render()
    koord = vtk.vtkCoordinate()
    koord.SetCoordinateSystemToWorld()
    pikseller = []
    for p in noktalar:
        koord.SetValue(*p)
        x, y = koord.GetComputedDoubleDisplayValue(ren)
        pikseller.append((x, boyut[1] - y))
    w2i = vtk.vtkWindowToImageFilter()
    w2i.SetInput(win)
    w2i.Update()
    yaz = vtk.vtkPNGWriter()
    yaz.SetFileName(dosya)
    yaz.SetInputConnection(w2i.GetOutputPort())
    yaz.Write()
    win.Finalize()
    return pikseller
