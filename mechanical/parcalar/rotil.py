"""M3 rotil: islevsel iki parcali model (govde + top), iki uretim (satin / baski).

Yerel cerceve: orijin top (kure) merkezi = mafsal pimi noktasi, pim ekseni +Y, saft ekseni +X (karsi rotile dogru).
Montajda `yerlestir` ile y = BIYEL_Y duzlemine, saft biyel dogrultusuna cevrilir (montaj.biyel_parcalari).
Olculer params.py ROTIL_SATIN / ROTIL_BASKI; montajda params.ROTIL_URETIM secilir.

Islev: govde kafasindaki kuresel yuva (kure_d + 2 x bosluk) topu ekvatorun iki yanindan kavrar; agiz bogazi kure
yaricapindan kucuk oldugu icin top cikmaz. Top alin gobekleri (ROTIL_TOP_B) govdeden (gov_t) tasar: civata ile kola
sikilan yalniz toptur, govde serbestce doner ve egilir. Baski uretiminde top yuvanin icinde yerinde basilir; govde
altindaki ped (ped_t, ped_bosluk) kirilip atilir.
"""

import math
from dataclasses import dataclass

import cadquery as cq

import params as P

ALUMINYUM = ("aluminyum", cq.Color(0.77, 0.79, 0.82))
PIRINC = ("pirinc", cq.Color(0.80, 0.62, 0.26))
ABS_GOVDE = ("ABS", cq.Color(0.15, 0.15, 0.17))
ABS_TOP = ("ABS", cq.Color(0.85, 0.45, 0.10))
SLAB_YARI = 50.0          # kesim/kesisim kutulari icin "sonsuz" yari boy (mm)
MATKAP_UC_ACI = 118.0     # dis dibi matkap ucu acisi (derece)
EPS_HACIM = 1e-6          # kesisim hacmi sifir esigi (mm^3)


@dataclass(frozen=True)
class Olcu:
    uretim: str
    boy: float
    delik_d: float
    gov_d: float
    gov_t: float
    kure_d: float
    bosluk: float
    gobek_d: float
    agiz_pah: float
    kafa_pah: float
    delik_pah: float
    uc_pah: float
    boyun_r: float
    sap_d: float
    dis_d: float
    dis_derin: float
    dis_pah: float
    ped_t: float
    ped_bosluk: float
    ped_ic_pay: float
    top_b: float = P.ROTIL_TOP_B

    @property
    def a(self) -> float:
        """Mafsal merkezi - saft agzi."""
        return self.boy - self.gov_d / 2.0

    @property
    def yuva_r(self) -> float:
        return self.kure_d / 2.0 + self.bosluk

    @property
    def agiz_r(self) -> float:
        """Yuvanin govde alin yuzundeki (pahsiz) agiz yaricapi."""
        return math.sqrt(self.yuva_r ** 2 - (self.gov_t / 2.0) ** 2)

    @property
    def bogaz_r(self) -> float:
        """Pahli agzin en dar yaricapi: 45 derece pah konisi ile yuva kuresinin kesisimi (tutma olcusu)."""
        h = self.gov_t / 2.0
        k = self.agiz_r + self.agiz_pah - h               # koni: r = y + k
        y = (-k + math.sqrt(2.0 * self.yuva_r ** 2 - k * k)) / 2.0
        return y + k

    @property
    def malzemeler(self) -> tuple:
        return (ALUMINYUM, PIRINC) if self.uretim == "satin" else (ABS_GOVDE, ABS_TOP)


SATIN = Olcu("satin", **P.ROTIL_SATIN)
BASKI = Olcu("baski", **P.ROTIL_BASKI)


def aktif() -> Olcu:
    return BASKI if P.ROTIL_URETIM == "baski" else SATIN


def _kutu(x0: float, x1: float, y0: float, y1: float, z0: float, z1: float) -> cq.Workplane:
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))


def _sil(r: float, p0: tuple, yon: tuple, boy: float) -> cq.Solid:
    return cq.Solid.makeCylinder(r, boy, cq.Vector(*p0), cq.Vector(*yon))


def _koni(r0: float, r1: float, p0: tuple, yon: tuple, boy: float) -> cq.Solid:
    return cq.Solid.makeCone(r0, r1, boy, cq.Vector(*p0), cq.Vector(*yon))


def _wp(s) -> cq.Workplane:
    return cq.Workplane("XY").add(s)


def _kafa(o: Olcu) -> cq.Workplane:
    return _wp(_sil(o.gov_d / 2.0, (0, -o.gov_t / 2.0, 0), (0, 1, 0), o.gov_t)).edges("%CIRCLE").chamfer(o.kafa_pah)


def _saft(o: Olcu) -> cq.Workplane:
    """Saft: uc pahli donel profil, yanlari +-gov_t/2 duz; kafa icinden baslar (x = 0)."""
    r, a, c = o.sap_d / 2.0, o.a, o.uc_pah
    saft = cq.Workplane("XY").polyline([(0, 0), (0, r), (a - c, r), (a, r - c), (a, 0)]).close() \
        .revolve(360.0, (0, 0, 0), (1, 0, 0))
    return saft.intersect(_kutu(-1.0, a + 1.0, -o.gov_t / 2.0, o.gov_t / 2.0, -r - 1.0, r + 1.0))


def _boyun_radyusu(o: Olcu, g: cq.Workplane) -> cq.Workplane:
    """Kafa silindiri - saft kesisim egrilerine boyun_r radyus."""
    r, rk = o.sap_d / 2.0, o.gov_d / 2.0
    x_kes = math.sqrt(rk * rk - r * r)
    sec = cq.selectors.BoxSelector((x_kes - 1.0, -o.gov_t, -r - 0.5), (rk + 0.5, o.gov_t, r + 0.5))
    return g.edges(sec).edges("not %LINE").fillet(o.boyun_r)


def _yuva_kesici(o: Olcu) -> cq.Workplane:
    """Kuresel yuva + iki agiz pahi konisi."""
    h, pah = o.gov_t / 2.0, o.agiz_pah
    r_yuz = o.agiz_r + pah
    derin, tas = 2.0 * max(pah, 0.1), 0.5
    k = _wp(cq.Solid.makeSphere(o.yuva_r, angleDegrees1=-90, angleDegrees2=90))
    for s in (1, -1):
        k = k.union(_wp(_koni(r_yuz - derin, r_yuz + tas, (0, s * (h - derin), 0), (0, s, 0), derin + tas)))
    return k


def _dis_kesici(o: Olcu) -> cq.Workplane:
    """M3 ic dis / kilavuz deligi, matkap ucu dibi ve giris havsasi."""
    r, a, d, pah = o.dis_d / 2.0, o.a, o.dis_derin, o.dis_pah
    x_dip = a - d
    uc = r / math.tan(math.radians(MATKAP_UC_ACI / 2.0))
    k = _wp(_sil(r, (x_dip, 0, 0), (1, 0, 0), d + 1.0))
    k = k.union(_wp(_koni(0.0, r, (x_dip - uc, 0, 0), (1, 0, 0), uc)))
    return k.union(_wp(_koni(r, r + pah + 0.5, (a - pah, 0, 0), (1, 0, 0), pah + 0.5)))


def govde_yerel(o: Olcu = None) -> cq.Workplane:
    """Govde (yerel cerceve)."""
    o = o or aktif()
    g = _boyun_radyusu(o, _kafa(o).union(_saft(o)))
    return g.cut(_yuva_kesici(o)).cut(_dis_kesici(o))


def top_yerel(o: Olcu = None) -> cq.Workplane:
    """Top: kure + paralel alin gobekleri, Ø delik_d gecis deligi (yerel cerceve)."""
    o = o or aktif()
    b, rd, pah = o.top_b / 2.0, o.delik_d / 2.0, o.delik_pah
    t = _wp(cq.Solid.makeSphere(o.kure_d / 2.0, angleDegrees1=-90, angleDegrees2=90))
    t = t.union(_wp(_sil(o.gobek_d / 2.0, (0, -b, 0), (0, 1, 0), 2.0 * b)))
    t = t.intersect(_kutu(-SLAB_YARI, SLAB_YARI, -b, b, -SLAB_YARI, SLAB_YARI))
    t = t.cut(_wp(_sil(rd, (0, -b - 1.0, 0), (0, 1, 0), 2.0 * b + 2.0)))
    for s in (1, -1):
        t = t.cut(_wp(_koni(rd, rd + pah + 0.5, (0, s * (b - pah), 0), (0, s, 0), pah + 0.5)))
    return t


def ped_yerel(o: Olcu = None) -> cq.Workplane:
    """Baski pedi (yerel): govdenin -Y yuzu altinda, top alin duzleminde (y = -B/2) baslar; yuva agzindan uzak."""
    o = o or aktif()
    if o.ped_t <= 0.0:
        raise ValueError(f"{o.uretim} uretiminde baski pedi yok")
    b = o.top_b / 2.0
    if o.ped_t + o.ped_bosluk > b - o.gov_t / 2.0 + 1e-9:
        raise ValueError("ped + bosluk top alni ile govde arasina sigmiyor")
    taban = _kafa(o).union(_saft(o))
    ayak = taban.intersect(_kutu(-SLAB_YARI, SLAB_YARI, -o.gov_t / 2.0, -o.gov_t / 2.0 + o.ped_t, -SLAB_YARI,
                                 SLAB_YARI)).translate((0, -(b - o.gov_t / 2.0), 0))
    ic = o.agiz_r + o.agiz_pah + o.ped_ic_pay
    return ayak.cut(_wp(_sil(ic, (0, -b - 1.0, 0), (0, 1, 0), o.ped_t + 2.0)))


def egik(shape: cq.Workplane, eksen: tuple, aci_deg: float) -> cq.Workplane:
    """Yerel cercevede top merkezi etrafinda egme (salinim)."""
    return shape.rotate((0, 0, 0), eksen, aci_deg)


def yerlestir(shape: cq.Workplane, pim_xz: tuple, yon_xz: tuple) -> cq.Workplane:
    """Yerel -> taban cercevesi: orijin (x, BIYEL_Y, z), +X saft -> yon_xz (birim), +Y pim -> +y."""
    ux, uz = yon_xz
    beta = math.degrees(math.atan2(-uz, ux))
    return shape.rotate((0, 0, 0), (0, 1, 0), beta).translate((pim_xz[0], P.BIYEL_Y, pim_xz[1]))


def baski_yonu(shape: cq.Workplane, o: Olcu = None) -> cq.Workplane:
    """Yerel -> tabla: pim +Y -> +Z, top alt alni (y = -B/2) z = 0'a."""
    o = o or aktif()
    return shape.rotate((0, 0, 0), (1, 0, 0), 90.0).translate((0, 0, o.top_b / 2.0))


def parcalar(pim_xz: tuple, yon_xz: tuple, o: Olcu = None) -> dict:
    """{'govde', 'top'} montajda yerinde."""
    return {"govde": yerlestir(govde_yerel(o), pim_xz, yon_xz), "top": yerlestir(top_yerel(o), pim_xz, yon_xz)}


def birlesik(pim_xz: tuple, yon_xz: tuple, o: Olcu = None) -> cq.Workplane:
    """Govde + top tek Workplane (Compound): montaj sozlugu anahtarlari (rotil_kol / rotil_ayar) icin."""
    p = parcalar(pim_xz, yon_xz, o)
    return _wp(cq.Compound.makeCompound([p["govde"].val(), p["top"].val()]))


def montaj(ad: str = "rotil_M3", o: Olcu = None, govde: cq.Workplane = None, top: cq.Workplane = None) -> cq.Assembly:
    """Malzeme/renk etiketli iki parcali cq.Assembly (varsayilan: yerel cerceve, notr konum)."""
    o = o or aktif()
    govde = govde_yerel(o) if govde is None else govde
    top = top_yerel(o) if top is None else top
    (mg, cg), (mt, ct) = o.malzemeler
    kaynak = "satin alinan (Robiz), model degeri" if o.uretim == "satin" else "P1S + ABS yerinde baski"
    asm = cq.Assembly(name=ad)
    asm.add(govde, name=f"{ad}_govde_{mg}", color=cg, metadata={"malzeme": mg, "kaynak": kaynak})
    asm.add(top, name=f"{ad}_top_{mt}", color=ct, metadata={"malzeme": mt, "kaynak": kaynak})
    return asm


def kesit(shape: cq.Workplane) -> cq.Workplane:
    """Orta duzlem (yerel z = 0: saft + pim eksenlerini iceren) kesiti: z <= 0 yarisi."""
    return shape.intersect(_kutu(-SLAB_YARI, SLAB_YARI, -SLAB_YARI, SLAB_YARI, -SLAB_YARI, 0.0))


def kesisim_hacmi(a: cq.Workplane, b: cq.Workplane) -> float:
    r = a.intersect(b)
    return sum(v.Volume() for v in r.vals()) if r.vals() else 0.0


def ilk_temas(engel: cq.Workplane, eksen: tuple, o: Olcu = None, ust_deg: float = 40.0, adim: float = 1.0,
              hassas: float = 0.05, yerle=None) -> float:
    """Govde top merkezi etrafinda (yerel) eksen'de egilirken engel ile ilk temas acisi (derece; yoksa ust_deg).

    yerle: egik yerel govdeyi engelin cercevesine tasiyan fonksiyon (montaj ici kontrol; varsayilan yerel)."""
    g = govde_yerel(o)
    yerle = yerle or (lambda s: s)
    temas = lambda a: kesisim_hacmi(yerle(egik(g, eksen, a)), engel) > EPS_HACIM
    alt, aci = 0.0, adim
    while aci <= ust_deg and not temas(aci):
        alt, aci = aci, aci + adim
    if aci > ust_deg:
        return ust_deg
    ust = aci
    while ust - alt > hassas:
        orta = (alt + ust) / 2.0
        alt, ust = (alt, orta) if temas(orta) else (orta, ust)
    return alt


PUL_D, PUL_T = 7.0, 0.5   # DIN 125 M3 pul (top alnina sikilir)
SALINIM_EKSENLERI = {"saft ekseni (X)": (1, 0, 0), "saft dik (Z)": (0, 0, 1)}


def pul_duzlemleri(o: Olcu = None) -> cq.Workplane:
    """Iki top alnina sikili DIN 125 M3 pul (genel sinir; kol/ayar kolu montaj kontrolunde ayrica)."""
    b = (o or aktif()).top_b / 2.0
    return (_wp(_sil(PUL_D / 2.0, (0, b, 0), (0, 1, 0), PUL_T))
            .union(_wp(_sil(PUL_D / 2.0, (0, -b - PUL_T, 0), (0, 1, 0), PUL_T))))


def salinim_siniri(o: Olcu = None) -> dict:
    """Her iki egilme ekseninde ilk temas: govde-top ve govde-pul. Derece."""
    top, pul = top_yerel(o), pul_duzlemleri(o)
    s = {}
    for ad, e in SALINIM_EKSENLERI.items():
        s[f"govde-top, {ad}"] = ilk_temas(top, e, o)
        s[f"govde-pul, {ad}"] = ilk_temas(pul, e, o)
    return s
