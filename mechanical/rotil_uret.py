"""M3 rotil islevsel modeli: dogrulama + cikti (out/rotil/).

Kullanim: python rotil_uret.py
  out/rotil/rotil_M3{_satin}.step, *_govde.stl, *_top.stl, *_kesit.step   (her uretim)
  out/rotil/baski/rotil_M3_baski_ABS.stl + 05_Rotil_ABS_P1S.3mf           (baski: P1S + ABS, yerinde baski)
  out/rotil/ROTIL_RAPOR.md
Baski projesi bambu_proje.PROJELER / BASKI_TAKIP'e GIRMEZ (ayri plaka). Montaj ici cakisma taramasi
(servo +-30, 6 r_b) kontrol.py'dedir; burada ek olarak montajda egilme siniri.
"""

import math
import os
import sys

import cadquery as cq
import numpy as np

import bambu_3mf as M
import bambu_ayar as A
import bambu_yerlesim as Y
import params as P
from kinematik import theta_kiris
from montaj import biyel_pimleri, kiris_grubu, kiris_yerlestir, kol_yerlestir
from parcalar import rotil as R

CIKTI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "rotil")
BASKI_DIZIN = os.path.join(CIKTI, "baski")
BASKI_3MF = "05_Rotil_ABS_P1S.3mf"
REF_R_B = 200.0         # referans poz (r_b = 200 karari)
OLCU_TOL = 1e-3         # mm: olcu yoklama araligi
DELIK_YOKLAMA = 0.02    # mm: delik capi yoklamasi (d +- bu deger)
GIRIS_ACILARI = (0.0, 10.0)   # istenen cakisma acilari (derece)
MESH_TOL, MESH_ACI = 0.01, 0.1   # tessellation (mm, rad)
SONUCLAR = []


def kontrol(ad: str, ok: bool, ayrinti: str = "") -> None:
    SONUCLAR.append((ad, bool(ok), ayrinti))
    print(f"{'PASS' if ok else 'FAIL'}  {ad}" + (f"  [{ayrinti}]" if ayrinti else ""))


def _yarim(eksen: int, deger: float, ust: bool) -> cq.Workplane:
    lo, hi = [-R.SLAB_YARI] * 3, [R.SLAB_YARI] * 3
    (lo if ust else hi)[eksen] = deger
    return R._kutu(lo[0], hi[0], lo[1], hi[1], lo[2], hi[2])


def sinir_dogru(s: cq.Workplane, eksen: int, deger: float, ust: bool) -> bool:
    """Kati eksen yonunde tam olarak 'deger'de biter (otesinde hacim 0, OLCU_TOL iceride hacim > 0)."""
    ic = deger - OLCU_TOL if ust else deger + OLCU_TOL
    return (R.kesisim_hacmi(s, _yarim(eksen, deger, ust)) <= R.EPS_HACIM
            and R.kesisim_hacmi(s, _yarim(eksen, ic, ust)) > R.EPS_HACIM)


def delik_dogru(s: cq.Workplane, d: float, p0: tuple, yon: tuple, boy: float) -> bool:
    """d - yoklama silindiri katiyla kesismez, d + yoklama kesisir: delik capi d."""
    sil = lambda dd: cq.Workplane("XY").add(R._sil(dd / 2.0, p0, yon, boy))
    return (R.kesisim_hacmi(s, sil(d - DELIK_YOKLAMA)) <= R.EPS_HACIM
            and R.kesisim_hacmi(s, sil(d + DELIK_YOKLAMA)) > R.EPS_HACIM)


def dogrula(o: R.Olcu, g: cq.Workplane, t: cq.Workplane) -> None:
    on = f"[{o.uretim}] "
    for ad, s in (("govde", g), ("top", t)):
        v = s.val()
        kontrol(on + f"topoloji: {ad} isValid() ve tekil kati", v.isValid() and len(v.Solids()) == 1,
                f"{len(v.Solids())} solid, {v.Volume():.2f} mm3")
    rk, b, tg = o.gov_d / 2.0, o.top_b / 2.0, o.gov_t / 2.0
    kontrol(on + f"olcu: toplam boy {o.boy} (kafa x = -{rk:g} .. saft ucu x = {o.a:g})",
            sinir_dogru(g, 0, -rk, False) and sinir_dogru(g, 0, o.a, True), f"{o.a + rk:.3f} mm")
    kontrol(on + f"olcu: top alin yuzleri arasi {o.top_b} mm (montaj arayuzu)",
            sinir_dogru(t, 1, b, True) and sinir_dogru(t, 1, -b, False))
    kontrol(on + f"olcu: govde kalinligi {o.gov_t} (top alnindan {b - tg:.2f} geride)",
            sinir_dogru(g, 1, tg, True) and sinir_dogru(g, 1, -tg, False))
    kontrol(on + f"olcu: mafsal deligi Ø{o.delik_d:g}", delik_dogru(t, o.delik_d, (0, -b - 1, 0), (0, 1, 0), 2 * b + 2))
    kontrol(on + f"olcu: saft deligi Ø{o.dis_d:g} derinlik {o.dis_derin:g}",
            delik_dogru(g, o.dis_d, (o.a - o.dis_derin, 0, 0), (1, 0, 0), o.dis_derin))
    for aci in GIRIS_ACILARI:
        v = max(R.kesisim_hacmi(R.egik(g, e, s * aci), t) for e in R.SALINIM_EKSENLERI.values() for s in (1, -1))
        kontrol(on + f"ic cakisma: govde x top = 0.0 mm3 ({aci:g} derece, iki eksen, iki yon)", v <= R.EPS_HACIM,
                f"{v:.6f} mm3")
    rb = o.kure_d / 2.0
    kontrol(on + "tutma: agiz bogazi < kure yaricapi (top cikmaz)", o.bogaz_r < rb,
            f"bogaz r {o.bogaz_r:.3f} < kure r {rb:.3f} (kavrama {rb - o.bogaz_r:.3f})")
    kontrol(on + "bosluk: radyal BALL_CLEARANCE > 0, kafa eti >= 0.8", o.bosluk > 0 and rk - o.yuva_r >= 0.8,
            f"bosluk {o.bosluk}, et {rk - o.yuva_r:.2f} mm")
    s = R.salinim_siniri(o)
    kontrol(on + f"salinim (genel, top alnina DIN 125 pul): her yone >= {P.ROTIL_SALINIM_HEDEF:g} derece",
            min(s.values()) >= P.ROTIL_SALINIM_HEDEF, ", ".join(f"{k} {v:.1f}" for k, v in s.items()))
    return s


def gerekli_egim() -> float:
    """Duzlem mekanizma: duzlem disi egim yalniz civata - delik boslugundan (en bol delik, 4 mm serit/kol)."""
    bosluk = max(P.BIYEL_DELIK_D, P.M3_DELIK) - 3.0
    return math.degrees(math.atan(bosluk / P.KOL_T))


def salinim_montaj(o: R.Olcu) -> dict:
    """r_b = 200, servo 0: egik rotil govdesi kol adaptoru / ayar kolu ile ilk temas (iki eksen, iki yon)."""
    th = theta_kiris(REF_R_B, 0.0)
    a, b, u, _ = biyel_pimleri(REF_R_B, 0.0, th)
    engeller = {"kol": (kol_yerlestir(0.0, REF_R_B - P.A_KOL), a, u),
                "ayar_kolu": (kiris_yerlestir(kiris_grubu()["ayar_kolu"], th), b, (-u[0], -u[1]))}
    s = {}
    for ad, (engel, pim, yon) in engeller.items():
        for ead, e in R.SALINIM_EKSENLERI.items():
            for isaret in (1, -1):
                ex = tuple(isaret * c for c in e)
                s[f"{ad}, {ead}, {'+' if isaret > 0 else '-'}"] = R.ilk_temas(
                    engel, ex, o, yerle=lambda sh, p=pim, y=yon: R.yerlestir(sh, p, y))
    en, gerek = min(s.values()), gerekli_egim()
    kontrol(f"[{o.uretim}] salinim (montajda, r_b = {REF_R_B:g}): kol / ayar kolu ile >= gerekli duzlem disi "
            f"egim {gerek:.1f} derece (delik boslugu)", en >= gerek, f"en kucuk {en:.1f} derece")
    return s


def baski_dogrula(o: R.Olcu, g: cq.Workplane, t: cq.Workplane) -> dict:
    """Ped: top ve govdeye degmez, tabla z = 0'da top alni ve ped; govde ped ustunde ped_bosluk havada."""
    p = R.ped_yerel(o)
    pg, pt = p.val().distance(g.val()), p.val().distance(t.val())
    kontrol("[baski] ped govdeye ped_bosluk, topa >= 0.5 mm uzak (kirilip atilir, yuvaya girmez)",
            abs(pg - o.ped_bosluk) < 1e-6 and pt >= 0.5 and R.kesisim_hacmi(p, t) <= R.EPS_HACIM,
            f"govde {pg:.2f}, top {pt:.2f} mm")
    zmin = lambda s: min(v.Z for v in R.baski_yonu(s, o).val().Vertices())
    kontrol("[baski] tabla: top alni ve ped z = 0, govde z = alin payi (havada, pedin ustunde)",
            abs(zmin(t)) < 1e-6 and abs(zmin(p)) < 1e-6 and abs(zmin(g) - (o.top_b - o.gov_t) / 2.0) < 1e-6,
            f"govde z_min {zmin(g):.2f}")
    kontrol("[baski] alt kure cikintisi <= 45 derece (gobek - kure birlesimi, destek yok)",
            math.degrees(math.asin(math.sqrt((o.kure_d / 2) ** 2 - (o.gobek_d / 2) ** 2) / (o.kure_d / 2))) <= 45.0)
    cidar = (o.gov_t - o.dis_d) / 2.0
    kontrol("[baski] kilavuz deligi cidari >= 2 hat (0.84 mm)", cidar >= 0.84, f"{cidar:.2f} mm")
    return {"ped": p}


def _mesh(shapes) -> M.Mesh:
    vs, ts, n = [], [], 0
    for s in shapes:
        v, tri = s.val().tessellate(MESH_TOL, MESH_ACI)
        vs.append(np.array([(p.x, p.y, p.z) for p in v], dtype=float))
        ts.append(np.array(tri, dtype=int) + n)
        n += len(v)
    return M.Mesh(np.vstack(vs), np.vstack(ts))


def baski_cikti(o: R.Olcu, g, t, p) -> list:
    os.makedirs(BASKI_DIZIN, exist_ok=True)
    yonlu = [R.baski_yonu(s, o) for s in (g, t, p)]
    stl = os.path.join(BASKI_DIZIN, "rotil_M3_baski_ABS.stl")
    cq.exporters.export(cq.Workplane("XY").add(cq.Compound.makeCompound([s.val() for s in yonlu])), stl,
                        tolerance=MESH_TOL, angularTolerance=MESH_ACI)
    mesh_ad = "rotil_M3_baski"
    meshler = {mesh_ad: _mesh(yonlu)}
    (_, (w, d, _h)) = M.sinirlar(meshler[mesh_ad])
    kutular = [Y.Kutu(f"rotil_{k}", round(w, 4), round(d, 4), P.ROTIL_BASKI_BRIM)
               for k in range(1, P.ROTIL_BASKI_ADET + 1)]
    ayar = (("layer_height", f"{P.ROTIL_BASKI_KATMAN:g}"), ("wall_loops", str(P.ROTIL_BASKI_DUVAR)),
            ("sparse_infill_density", f"{P.ROTIL_BASKI_DOLGU}%"), ("brim_type", "outer_only"),
            ("brim_width", f"{P.ROTIL_BASKI_BRIM:g}"), ("enable_support", "0"))
    nesneler = [M.Nesne(k.ad, mesh_ad, yer.x, yer.y, 0, ayar)
                for k, yer in zip(kutular, Y.paketle(kutular, dislama=Y.P1S_DISLAMA))]
    yol = os.path.join(BASKI_DIZIN, BASKI_3MF)
    M.proje_yaz(yol, meshler, nesneler, ["01 Rotil x3 ABS (yerinde baski, destek KAPALI, ped kirilir)"],
                A.proje_ayari("p1s", "abs"))
    return ["baski/rotil_M3_baski_ABS.stl", f"baski/{BASKI_3MF}"]


def cikti(o: R.Olcu, g: cq.Workplane, t: cq.Workplane) -> list:
    os.makedirs(CIKTI, exist_ok=True)
    ek = "" if o.uretim == "baski" else "_satin"
    ad = f"rotil_M3{ek}"
    yol = lambda d: os.path.join(CIKTI, d)
    R.montaj(ad, o, g, t).export(yol(f"{ad}.step"), "STEP")
    cq.exporters.export(g, yol(f"{ad}_govde.stl"), tolerance=MESH_TOL, angularTolerance=MESH_ACI)
    cq.exporters.export(t, yol(f"{ad}_top.stl"), tolerance=MESH_TOL, angularTolerance=MESH_ACI)
    R.montaj(f"{ad}_kesit", o, R.kesit(g), R.kesit(t)).export(yol(f"{ad}_kesit.step"), "STEP")
    return [f"{ad}.step", f"{ad}_govde.stl", f"{ad}_top.stl", f"{ad}_kesit.step"]


ALANLAR = ("boy", "delik_d", "gov_d", "gov_t", "kure_d", "bosluk", "gobek_d", "agiz_pah", "kafa_pah", "delik_pah",
           "uc_pah", "boyun_r", "sap_d", "dis_d", "dis_derin", "dis_pah", "ped_t", "ped_bosluk", "ped_ic_pay", "top_b")


def biyel_cubugu(o: R.Olcu) -> float:
    return P.BIYEL_L0 - 2.0 * o.a + 2.0 * P.ROTIL_CUBUK_E


def rapor(salinim: dict, dosyalar: list) -> None:
    gecen = sum(ok for _, ok, _ in SONUCLAR)
    sat = ["# M3 rotil islevsel modeli (python rotil_uret.py)", "",
           f"Montajda kullanilan uretim: **{P.ROTIL_URETIM}** (params.ROTIL_URETIM). Satin: Robiz \"Metal M3 Baglanti "
           "Parcasi\" (tedarik.md 2.4; kaynakta boy 19.5, genislik 6, delik 3, ~20 derece; gerisi MODEL DEGERI). "
           "Baski: P1S + ABS yerinde baski (bambu_ayar/p1s_abs.json, kupon: delik 0.1-0.2 kucuk).", "",
           "Yerel cerceve: orijin top merkezi (mafsal pimi), pim +Y, saft +X. Montajda y = BIYEL_Y.", "",
           "| olcu | satin | baski |", "|---|---|---|"]
    sat += [f"| {k} | {getattr(R.SATIN, k):g} | {getattr(R.BASKI, k):g} |" for k in ALANLAR]
    sat += [f"| a (mafsal - saft agzi) | {R.SATIN.a:g} (model; olculur) | {R.BASKI.a:g} |",
            f"| bogaz r / kure r | {R.SATIN.bogaz_r:.3f} / {R.SATIN.kure_d / 2:g} | {R.BASKI.bogaz_r:.3f} / "
            f"{R.BASKI.kure_d / 2:g} |",
            f"| biyel cubugu L = 70 - 2a + 2e (e = {P.ROTIL_CUBUK_E:g}) | (a olculunce) | {biyel_cubugu(R.BASKI):.1f} |",
            "", "## Baski (P1S, ABS)", "",
            f"- Dosya: `out/rotil/baski/{BASKI_3MF}` ({P.ROTIL_BASKI_ADET} adet, P1S + Generic ABS profili).",
            "- Yon: pim ekseni dikey, top alt alni + ped tablada; govde 0.26 mm hava ile ped ustunde.",
            f"- Katman {P.ROTIL_BASKI_KATMAN} (ilk 0.2), {P.ROTIL_BASKI_DUVAR} duvar, %{P.ROTIL_BASKI_DOLGU} dolgu, "
            f"brim {P.ROTIL_BASKI_BRIM:g} mm, **destek KAPALI** (destek yuva boslugunu kaynatir).",
            "- Baskidan sonra: pedi kir, topa M3 civata takip her yone birkac tur cevirerek serbest birak; DIN 975 "
            "cubugu Ø2.6 deliğe vidalayarak dis ac, kontra somunla kilitle.", "",
            "## Salinim (ilk temas, derece)", "", "| durum | aci |", "|---|---|"]
    sat += [f"| {k} | {v:.1f} |" for k, v in salinim.items()]
    sat += ["", f"## Dogrulama: {gecen}/{len(SONUCLAR)} PASS", ""]
    sat += [f"- {'PASS' if ok else 'FAIL'} {ad}" + (f" [{a}]" if a else "") for ad, ok, a in SONUCLAR]
    sat += ["", "## Dosyalar", ""] + [f"- `out/rotil/{d}`" for d in dosyalar]
    with open(os.path.join(CIKTI, "ROTIL_RAPOR.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(sat) + "\n")


def main() -> int:
    salinim, dosyalar = {}, []
    for o in (R.SATIN, R.BASKI):
        g, t = R.govde_yerel(o), R.top_yerel(o)
        salinim.update({f"[{o.uretim}] {k}": v for k, v in dogrula(o, g, t).items()})
        salinim.update({f"[{o.uretim}] montaj: {k}": v for k, v in salinim_montaj(o).items()})
        dosyalar += cikti(o, g, t)
        if o.uretim == "baski":
            dosyalar += baski_cikti(o, g, t, baski_dogrula(o, g, t)["ped"])
    rapor(salinim, dosyalar)
    gecen = sum(ok for _, ok, _ in SONUCLAR)
    print(f"SONUC: {gecen}/{len(SONUCLAR)} PASS, cikti {CIKTI}")
    return 0 if gecen == len(SONUCLAR) else 1


if __name__ == "__main__":
    sys.exit(main())
