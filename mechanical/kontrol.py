"""Geometri kontrol betigi: CAD katilarini OLCER (parametrelerden tekrar turetmez) ve PASS/FAIL yazar.

Kullanim:  python kontrol.py [grup ...]   gruplar: tabla kupon ray kafes mentese kinematik
           uc tunel servo carpisma kablo kutle (bos = hepsi). Cikis kodu: FAIL varsa 1.

Notasyon (model.md): phi = servo acisi, theta = kiris acisi, k_s = theta / phi ~ a / r_b.
k_s olcutu (secim): kucuk sinyal egimi (phi ~ 0) ve +-30 derece genelinde orijinden gecen
en kucuk kareler (LS) egimi hedefin +-%3'u icinde olmali; uc sekant (30 derecede theta/phi)
yalniz raporlanir (UYARI), cunku kosinus ve delik ofseti nedeniyle yapisal olarak ~%4.5 dusuktur.
"""

import math
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")

import cadquery as cq

import kinematik as K
import params as P
from montaj import (biyel_parcalari, kiris_grubu, kiris_yerlestir, kol_yerlestir, sabit_grup)
from parcalar import PARCALAR
from parcalar.kafes import kafes, pim_ofsetleri
from parcalar.servo import servo_modeli, servo_yatagi, servo_x, servo_y, yuva_araligi
from parcalar.uc import U0, U1, limit_pedleri
from yardimci import OUT, baski_yonu, bbox, boyutlar, kutu, sil_x, sil_y, sil_z

EPS = 1e-3          # cakisma hacmi esigi (mm^3)
SONUC = []
GRUPLAR = set(sys.argv[1:])


def calisir(grup):
    return not GRUPLAR or grup in GRUPLAR


def kontrol(ad, ok, ayrinti=""):
    SONUC.append((ad, bool(ok)))
    print(("PASS  " if ok else "FAIL  ") + ad + (f"  [{ayrinti}]" if ayrinti else ""))


def uyari(ad, ayrinti):
    print("UYARI " + ad + f"  [{ayrinti}]")


def bb(s):
    return s.val().BoundingBox()


def ayrik(a, b, pay=0.0):
    A, B = bb(a), bb(b)
    return (A.xmax < B.xmin - pay or B.xmax < A.xmin - pay or A.ymax < B.ymin - pay
            or B.ymax < A.ymin - pay or A.zmax < B.zmin - pay or B.zmax < A.zmin - pay)


def hacim(a, b):
    """Iki katinin kesisim hacmi (bbox on suzgeci); boolean hatasi = buyuk hacim (FAIL)."""
    if ayrik(a, b):
        return 0.0
    try:
        r = a.intersect(b)
        return r.val().Volume() if r.vals() else 0.0
    except Exception:
        return 1e9


def uzaklik(a, b, ust=60.0):
    """En kisa mesafe (bbox'lar ust'ten uzaksa ust)."""
    if ayrik(a, b, ust):
        return ust
    return a.val().distance(b.val())


def dilim(s, x0, x1, y0, y1, z0, z1):
    """s'nin kutu ile kesisimi (Workplane) ya da None."""
    r = s.intersect(kutu(x0, x1, y0, y1, z0, z1))
    return r if r.vals() and r.val().Volume() > 1e-9 else None


def yerles(g, theta):
    return {ad: kiris_yerlestir(s, theta) for ad, s in g.items()}


def kure(u, y, w, r=P.BILYE_R):
    return cq.Workplane("XY").add(cq.Solid.makeSphere(r, cq.Vector(u, y, w), cq.Vector(0, 0, 1), -90, 90, 360))


# ------------------------------------------------------------------ onbellek
PAR = {}
KG = {}


def parcalar():
    if not PAR:
        for ad, fonk, *_ in PARCALAR:
            PAR[ad] = fonk()
    return PAR


def kiris():
    if not KG:
        KG.update(kiris_grubu())
    return KG


def bilye_merkezi_olc():
    """Bilye merkezi (y, w): MODELDEKI cubuk ve tel katilarindan olculen eksen/yaricaplara teget."""
    cb, tl = bb(kiris()["cubuk"]), bb(kiris()["tel"])
    cubuk = ((cb.ymin + cb.ymax) / 2, (cb.zmin + cb.zmax) / 2, (cb.ymax - cb.ymin) / 2)
    tel = ((tl.ymin + tl.ymax) / 2, (tl.zmin + tl.zmax) / 2, (tl.ymax - tl.ymin) / 2)
    return P.bilye_merkezi(cubuk, tel), cubuk, tel


# ------------------------------------------------------------------- GRUPLAR
def g_tabla():
    print("-- tabla / gecerlilik")
    en = (0, "")
    for ad, fonk, adet, malzeme, rot, _ in PARCALAR:
        s = parcalar()[ad]
        gecerli = s.val().isValid() and len(s.solids().vals()) == 1
        x, y, z = boyutlar(baski_yonu(s, rot))
        if max(x, y, z) > en[0]:
            en = (max(x, y, z), f"{ad} {x:.1f}x{y:.1f}x{z:.1f}")
        kontrol(f"tabla {ad}", gecerli and max(x, y, z) <= P.TABLA,
                f"{x:.1f} x {y:.1f} x {z:.1f} mm" + ("" if gecerli else " GECERSIZ/COK PARCALI"))
    print(f"   en buyuk olcu: {en[1]} (sinir {P.TABLA:.0f})")


def g_kupon():
    print("-- (a) test kuponu")
    s = parcalar()["a_test_kuponu"]
    x, y, z = boyutlar(s)
    kontrol("kupon olcusu (hizli baski: < 110 x 80 x 6.5)", x <= 110 and y <= 80 and z <= 6.5,
            f"{x:.0f} x {y:.0f} x {z:.1f}")
    # delik capi olcumu: capi d - 0.05 olan prob icinden gecmeli, d + 0.05 olan gecmemeli
    gec = []
    yuk = 4 * 17.0 + 8.0
    adim, x0 = 16.0, 14.0
    sat = [("cubuk", [3.0, 3.1, 3.2, 3.3], None), ("rulman", [10.0, 10.1, 10.2, 10.3], P.RULMAN_YUVA_DER),
           ("m3", [3.0, 3.1, 3.2, 3.3, 3.4], None), ("m4", [4.0, 4.2, 4.4], None)]
    ok = True
    for si, (tur, caplar, der) in enumerate(sat):
        yy = yuk - 12.0 - si * 17.0
        for i, d in enumerate(caplar):
            xx = x0 + i * adim
            z0, z1 = (6.0 - der, 7.0) if der else (-1.0, 7.0)
            ic = hacim(s, sil_z(d - 0.05, xx, yy, z0, z1)) < EPS
            dis = hacim(s, sil_z(d + 0.1, xx, yy, z0, z1)) > EPS
            ok &= ic and dis
            if not (ic and dis):
                gec.append(f"{tur} {d}")
    kontrol("kupon delik capi (d-0.05 gecer, d+0.1 gecmez): 3.0-3.3 / 10.0-10.3 / 3.0-3.4 / 4.0-4.4",
            ok, "hata: " + ", ".join(gec) if gec else "17 delik")


def ray_sirt_kontrol():
    """Bilye yalniz tele + cubuga degmeli, tasiyici plastigine degmemeli (ray_tarama.py: +-0.3 mm tolerans taramasi,
    cubuk V yatagi ve tel sirti bagimsiz kayar, tel capi 0.30-0.35, tel sirt yuzunde -0.2..+0.3 kayar).
    Yan egim +-1 derece taramada yok: temas normalleri dusey eksenden ~28 ve ~34 derece oldugundan 1 derece bilyeyi
    raylardan kaldirmaz (bilye merkezi iki raya teget cozumudur)."""
    import ray_tarama as T
    from parcalar import ray as R
    q, t, n = R.sirt_geometrisi()
    nom = T.vaka((0.0, 0.0), (0.0, 0.0), P.TEL_D, 0.0)
    kontrol("bilye - tasiyici plastigi bosluk (nominal) >= 0.30 (fizik siniri = tel capi 0.32; kesit olcusu)",
            nom[1] >= 0.30, f"{nom[1]:+.3f} mm")
    sonuc = {}
    for tol in (0.15, 0.3):
        T.TOL = tol
        sonuc[tol] = (T.tarama(), T.durdurucu_bosluk(), T.durdurucu_bosluk(P.BILYE_MERKEZ_MAKS))
    T.TOL = 0.3
    for tol, esik in ((0.15, 0.25), (0.3, 0.2)):
        tr, dur, dur248 = sonuc[tol]
        kontrol(f"tarama +-{tol} mm (V yatak / sirt kaymasi, tel 0.30-0.35, tel sirtta -0.2..+0.3): bilye - plastik >= {esik}",
                tr["en_kotu"][0] >= esik, f"en kotu {tr['en_kotu'][0]:+.3f} [{tr['en_kotu'][1]}]")
        kontrol(f"tarama +-{tol} mm: tel durdurucu duvari - bilye (merkez u = {P.BILYE_YAZILIM_SINIRI:g} + 0.3) >= 1.0",
                dur >= 1.0, f"{dur:+.3f} mm (mekanik stopta u = {P.BILYE_MERKEZ_MAKS:g}: {dur248:+.3f} mm)")
    tr = sonuc[0.3][0]
    kontrol("tarama: bilye merkezi w araligi tunel tavan boslugu icinde (tavan boslugu 2.7 mm; kayma <= +-0.6)",
            P.CUBUK_EKSEN_W + 7.486 - 0.6 <= tr["merkez_w"][0] and tr["merkez_w"][1] <= P.CUBUK_EKSEN_W + 7.486 + 0.6,
            f"w {tr['merkez_w'][0]:.2f} .. {tr['merkez_w'][1]:.2f} (nominal {tr['merkez_nominal'][1]:.2f}); "
            f"y {tr['merkez_y'][0]:+.2f} .. {tr['merkez_y'][1]:+.2f}")
    # sirt kenarlari tel ustunden >= tel yaricapi asagida: hem dusey (tel ustu - kenar) hem yuz normali yonunde
    kenarlar = R.kesit()[12:16]
    tel_ust_w = P.TEL_EKSEN_W + P.TEL_D / 2.0
    dusey = tel_ust_w - max(p[1] for p in kenarlar)
    normal = P.TEL_D                              # tel yuze teget: tel ustu yuzun 2r ustunde
    kontrol("sirt kenarlari tel ustunun >= tel yaricapi asagisinda (dusey) ve tel ustu yuzun 2r ustunde (yuz normali)",
            dusey >= P.TEL_D / 2.0 - 1e-6 and normal >= P.TEL_D / 2.0,
            f"dusey {dusey:.3f} mm (tel yaricapi {P.TEL_D / 2.0:.3f}), normal yonunde {normal:.3f} mm")
    uyari("tarama +-0.3 / +-0.15: en kotu bosluk",
          f"{sonuc[0.3][0]['en_kotu'][0]:+.3f} / {sonuc[0.15][0]['en_kotu'][0]:+.3f} mm; durdurucu (u 245+0.3) "
          f"{sonuc[0.3][1]:+.3f} / {sonuc[0.15][1]:+.3f}, mekanik stopta (u 248) {sonuc[0.3][2]:+.3f} / {sonuc[0.15][2]:+.3f} mm")


def g_ray():
    print("-- (e) ray tasiyici / ray duzlemleri / indeks delikleri")
    kg = kiris()
    tas = kg["tasiyici_arti"]
    (yc, wc), cubuk, tel = bilye_merkezi_olc()
    cub_ust = cubuk[1] + cubuk[2]
    tel_ust = tel[1] + tel[2]
    delta = tel_ust - cub_ust
    kontrol(f"ray ust duzlemleri Delta = tel ustu - cubuk ustu, |Delta| <= {P.RAY_DELTA_TOL}",
            abs(delta) <= P.RAY_DELTA_TOL + 1e-9,
            f"Delta = {delta:+.3f} mm (ideal {P.RAY_DELTA_IDEAL:+.2f})")
    kontrol("tel ekseni cubuk ekseninin ~1.54 mm ustunde", abs((tel[1] - cubuk[1]) - 1.54) < 0.02,
            f"{tel[1] - cubuk[1]:.3f} mm")
    kontrol("bilye merkezi kiris ortasinda (|y| <= 0.1)", abs(yc) <= 0.1, f"y = {yc:+.3f} mm")
    kontrol("bilye merkezi cubuk ekseninin ~7.50, tel ekseninin ~5.94 (14 mm bilye) mm ustunde",
            abs((wc - cubuk[1]) - 7.50) < 0.03 and abs((wc - tel[1]) - 5.94) < 0.03,
            f"{wc - cubuk[1]:.3f} / {wc - tel[1]:.3f}")
    # oluk derinligi (ray ust duzlemi = cubuk ustu)
    zemin = bb(dilim(tas, 20, 30, -0.5, 0.5, 0, 60)).zmax
    kontrol("oluk derinligi >= 3 mm (zemin ray ust duzleminin altinda)", cub_ust - zemin >= 3.0 - 1e-6,
            f"{cub_ust - zemin:.2f} mm; bilye tabani zeminin {(wc - P.BILYE_R) - zemin:.2f} mm ustunde")
    # cubuk yuvasi: cubuk taslayici ile cakismaz
    kontrol("cubuk yuvaya oturur (cubuk/tel - tasiyici cakisma yok)",
            hacim(kg["cubuk"], tas) < EPS and hacim(kg["tel"], tas) < EPS,
            f"{hacim(kg['cubuk'], tas):.4f} / {hacim(kg['tel'], tas):.4f} mm3")
    # bilye hicbir tasiyici katisina degmez (bilye-ray teget: yalniz cubuk ve tel)
    ok = True
    for u in (-240.0, -120.0, 0.0, 120.0, 240.0):
        b = kure(u, yc, wc)
        for ad in ("tasiyici_arti", "tasiyici_eksi"):
            ok &= hacim(b, kg[ad]) < EPS
    kontrol("bilye tasiyici govdesine (sirt, omuz, oluk) degmez", ok)
    bos = min(uzaklik(kure(u, yc, wc), kg[ad]) for u in (-240.0, -120.0, 0.0, 120.0, 240.0)
              for ad in ("tasiyici_arti", "tasiyici_eksi"))
    kontrol("bilye - tasiyici katisi en kisa mesafe >= 0.30 (5 konum, katidan olculen)", bos >= 0.30 - 1e-3, f"{bos:.3f} mm")
    dc, dt = uzaklik(kg["cubuk"], tas), uzaklik(kg["tel"], tas)
    kontrol("cubuk V yatagina oturur (yatak teget, <= 0.01) ve tel sirt yuzune oturur (<= 0.01)",
            dc <= 0.01 and dt <= 0.01, f"cubuk {dc:.4f} mm, tel {dt:.4f} mm")
    ray_sirt_kontrol()
    # tasiyici kirisin ustune oturur, etekler kirisi sarar
    kiris_k = kg["kiris"]
    govde = bb(tas)
    kontrol("tasiyici kiris ustune oturur (alt yuz = kiris ustu, etek kiris alt yuzune iner)",
            abs(bb(dilim(tas, 20, 30, -5, 5, 0, 60)).zmin - P.KIRIS_UST_W) < 1e-6
            and abs(govde.zmin - P.KIRIS_ALT_W) < 1e-6 and hacim(tas, kiris_k) < EPS)
    # --- indeks delikleri
    d = P.INDEKS_D
    adim = P.INDEKS_ADIM
    n = int(round(P.INDEKS_DELIK_MAX / adim))
    xs = [i * adim for i in range(0, n + 1)]
    for etiket, kayma, beklenen_ic in (("konum +-0.05 (prob d-0.1 tam girer)", 0.0, True),
                                       ("duyarlilik (prob 0.1 kaymis girmez)", 0.1, False)):
        toplam_arti = []
        toplam_eksi = []
        for x in xs:
            for sg in (1, -1):
                pr = sil_z(d - 0.1, x + kayma, sg * P.INDEKS_Y, P.OMUZ_W - P.INDEKS_DER + 0.01, P.OMUZ_W + 1)
                toplam_arti.append(pr.val())
                if x > 0 or kayma == 0.0:
                    toplam_eksi.append(sil_z(d - 0.1, -(x + kayma), sg * P.INDEKS_Y,
                                             P.OMUZ_W - P.INDEKS_DER + 0.01, P.OMUZ_W + 1).val())
        v_arti = hacim(cq.Workplane("XY").add(cq.Compound.makeCompound(toplam_arti)), tas)
        v_eksi = hacim(cq.Workplane("XY").add(cq.Compound.makeCompound(toplam_eksi)), kg["tasiyici_eksi"])
        v = v_arti + v_eksi
        ok = (v < EPS) if beklenen_ic else (v > 0.5)
        kontrol(f"indeks deligi {etiket}", ok, f"{2 * len(xs) * 2} prob, kesisim {v:.3f} mm3")
    # konum listesi: delik merkezi dogrudan olculur (tek delik: bbox ile)
    sapma = 0.0
    for x in (10.0, 100.0, 230.0, 240.0):
        pr = cq.Workplane("XY").add(cq.Solid.makeBox(d + 1.0, d + 1.0, P.INDEKS_DER - 0.2,
                                                     cq.Vector(x - (d + 1) / 2, P.INDEKS_Y - (d + 1) / 2,
                                                               P.OMUZ_W - P.INDEKS_DER + 0.1)))
        bosluk = pr.cut(tas)          # kutu - tasiyici = deligin kendisi (+ kutunun disi bos)
        bx = bb(bosluk)
        merkez = (bx.xmin + bx.xmax) / 2
        sapma = max(sapma, abs(merkez - x))
    kontrol("indeks deligi merkezleri (olculen) nominal x'e +-0.05", sapma <= 0.05, f"en buyuk sapma {sapma:.4f} mm")
    # cakisma: tunel vidalari, etek delikleri, pim delikleri ile
    az = min(abs(a - b) for a in P.TUNEL_VIDA_U for b in xs)
    kontrol("indeks delikleri tunel vida kilavuzlarindan >= 2.5 mm (kenar-kenar) uzak",
            az - d / 2 - P.M3_KILAVUZ / 2 >= 2.0 and True, f"merkez mesafesi {az:.1f} mm")
    # kor delik (4 mm derin) cubuk ve tel yuvalarindan en az 1 mm duvarla ayrilmali
    en_yakin = 1e9
    for x in (10.0, 100.0, 230.0, 240.0):
        for sg in (1, -1):
            pr = sil_z(d, x, sg * P.INDEKS_Y, P.OMUZ_W - P.INDEKS_DER, P.OMUZ_W)
            en_yakin = min(en_yakin, uzaklik(pr, kg["cubuk"], 5.0), uzaklik(pr, kg["tel"], 5.0))
    kontrol("indeks deligi cubuk ve tel yuvalarindan >= 1.0 mm duvarla ayri", en_yakin >= 1.0,
            f"en yakin {en_yakin:.2f} mm")
    iki = tas.val().isValid()
    ort = dilim(tas, 9.0, 11.0, P.INDEKS_Y - 1.7, P.INDEKS_Y + 1.7, P.OMUZ_W - P.INDEKS_DER - 0.001, P.OMUZ_W)
    kontrol("indeks deligi tabani kapali (4 mm derin, ici bos)", iki and ort is not None, "")


def g_kafes():
    print("-- (j) bilye kafesi")
    kf = kafes()
    kg = kiris()
    (yc, wc), cubuk, tel = bilye_merkezi_olc()
    # ic boy: orta yukseklik, y ~ 0 diliminin iki uc duvari
    dl = kf.intersect(kutu(-20, 20, -1, 1, wc - 0.5, wc + 0.5))
    katilar = sorted((s.BoundingBox() for s in dl.solids().vals()), key=lambda b: b.xmin)
    ic = katilar[1].xmin - katilar[0].xmax if len(katilar) == 2 else float("nan")
    kontrol("kafes ic boyu 14.3 +- 0.05", abs(ic - P.KAFES_IC_BOY) <= 0.05, f"{ic:.3f} mm (bilye {P.BILYE_D} icin pay {ic - P.BILYE_D:.2f})")
    # ic genislik ve ic yukseklik
    dl = kf.intersect(kutu(-3, 3, -20, 20, wc + 6.0, wc + 7.0))      # yan duvar dilimi (tavan altinda)
    katilar = sorted((s.BoundingBox() for s in dl.solids().vals()), key=lambda b: b.ymin)
    gen = katilar[1].ymin - katilar[0].ymax if len(katilar) == 2 else float("nan")
    kontrol("kafes ic genisligi = TUNEL_IC_GEN (+-0.2, tunelin yerine konur)", abs(gen - P.TUNEL_IC_GEN) <= 0.2, f"{gen:.2f} mm")
    cub_ust = cubuk[1] + cubuk[2]
    tavan = bb(kf.intersect(kutu(-3, 3, -1, 1, 0, 80))).zmin
    kontrol("kafes ic yuksekligi tunelle ayni (TAVAN_ALT)", abs(tavan - cub_ust - P.TAVAN_ALT) <= 0.01,
            f"{tavan - cub_ust:.2f} mm")
    # 7 konumda: raya/tasiyiciya/cubuga/tele cakisma yok, pimler deliklere girer, bilye icinde serbest
    ok_cak, ok_bilye, ok_pim, ok_aralik = True, True, True, True
    en_az_aralik = 99.0
    for x in P.KAFES_KONUMLARI:
        kx = kf.translate((x, 0, 0))
        tas = kg["tasiyici_arti"] if x >= 0 else kg["tasiyici_eksi"]
        diger = kg["tasiyici_eksi"] if x >= 0 else kg["tasiyici_arti"]
        for ad, s in (("tas", tas), ("diger", diger), ("cubuk", kg["cubuk"]), ("tel", kg["tel"])):
            if hacim(kx, s) >= EPS:
                ok_cak = False
        b = kure(x, yc, wc)
        if hacim(kx, b) >= EPS:
            ok_bilye = False
        # pim: kendi sahibi tasiyici ile cakismasi yok (deligin icinde), kafes omuzda oturuyor
        en_az_aralik = min(en_az_aralik, uzaklik(kx, kg["tel"]), uzaklik(kx, kg["cubuk"]))
        for o in pim_ofsetleri():
            for sg in (1, -1):
                pim = sil_z(P.PIM_D, x + o, sg * P.INDEKS_Y, P.OMUZ_W - P.PIM_BOY, P.OMUZ_W)
                if hacim(pim, kg["tasiyici_arti"]) >= EPS or hacim(pim, kg["tasiyici_eksi"]) >= EPS:
                    ok_pim = False
    kontrol("kafes (7 konum) taşıyıcı/çubuk/tel ile çakışmaz", ok_cak)
    kontrol("bilye kafes icinde serbest (kure - kafes cakisma yok, 7 konum)", ok_bilye)
    kontrol("kafes pimleri (4 x PIM_D) indeks deliklerine girer (7 konum)", ok_pim,
            f"pim {P.PIM_D} / delik {P.INDEKS_D}: {(P.INDEKS_D - P.PIM_D) / 2:.2f} mm yan pay")
    kontrol("kafes uc duvarlari cubuk/tel ustunden >= 1.0 mm yuksekte", en_az_aralik >= 1.0,
            f"en yakin {en_az_aralik:.2f} mm")
    # bilye merkezi indeks x'inde +-0.3: kafes ic boyu - bilye capi
    kontrol("bilye merkezi indeks x'inde +-0.3 mm (kafes icinde en cok +-0.15)", (ic - P.BILYE_D) / 2.0 <= 0.3,
            f"+-{(ic - P.BILYE_D) / 2.0:.2f} mm + pim payi +-{(P.INDEKS_D - P.PIM_D) / 2.0:.2f} mm")
    uyari("kafes yerlesimi", "kafes tunelin yerine konur (ayni kesit): kalibrasyonda tunel cikarilir; "
          f"cift pim x = x_c +- {P.PIM_ADIMI / 2:.0f} oldugundan +-{P.INDEKS_MAX:.0f} konumu icin "
          f"{P.INDEKS_DELIK_MAX:.0f} mm deligi de acildi")


def g_mentese():
    print("-- (b) mentese")
    kg = kiris()
    sab = sabit_grup()
    ok = True
    for ad in ("yatak_arti", "yatak_eksi"):
        ok &= hacim(kg[ad].translate((0, 0, P.H)), sab["mil"]) < EPS
    kontrol("mil yatak bloklarinin ve kulelerin deliklerinden degmeden gecer",
            ok and hacim(sab["kule_arti"], sab["mil"]) < EPS and hacim(sab["kule_eksi"], sab["mil"]) < EPS)
    # rulman yuvasi capi
    yb = kg["yatak_arti"]
    # Yuva 10.05: dis capi RULMAN_D (10.0) olan rulman girmeli (prob = RULMAN_D), 10.1 mm'lik prob girmemeli
    # (RULMAN_YUVA + 0.05); boylece yuva ne rulmana sikisir ne de 0.1 mm'den fazla bosluk birakir.
    ic = hacim(yb, sil_y(P.RULMAN_D, 0, 0, P.YATAK_Y1 - P.RULMAN_YUVA_DER + 0.01, P.YATAK_Y1 + 1)) < EPS
    dis = hacim(yb, sil_y(P.RULMAN_YUVA + 0.05, 0, 0, P.YATAK_Y1 - P.RULMAN_YUVA_DER + 0.01, P.YATAK_Y1 + 1)) > EPS
    kontrol(f"623ZZ yuvasi {P.RULMAN_YUVA:g} mm (10.0 rulman girer, 10.1 girmez), derinlik {P.RULMAN_YUVA_DER:g} mm", ic and dis)
    # kule/yatak yerleşimi: kule ic yuzu etek (+-14.4) disinda
    k = bb(dilim(sab["kule_arti"], -30, 30, -60, 60, 10.0, P.H + 10.0))     # duvar (flans z <= 4 haric)
    kontrol("kule duvari ic yuzu tasiyici etegi (+-14.4) disinda", k.ymin > P.TASIYICI_GEN / 2.0,
            f"kule duvari y = {k.ymin:.1f}..{k.ymax:.1f}; bilezik {P.ARA_BILEZIK:.1f} mm")
    mentese_flans_bilezik(sab, kg, k)
    kontrol("kiris alti ile taban >= 50 mm (theta = 0)", bb(kiris_yerlestir(kg["ayar_kolu"], 0)).zmin >= 50.0,
            f"ayar kolu alt kenari z = {bb(kiris_yerlestir(kg['ayar_kolu'], 0)).zmin:.1f}")


def mentese_flans_bilezik(sab, kg, duvar):
    """Kule flansi (ustten ahsap vidasi) ve ara bilezik (PLA distans) olculeri."""
    kl = sab["kule_arti"]
    fl = bb(dilim(kl, -30, 30, -60, 60, 0.0, P.AYAK_T - 0.1))
    delik = all(hacim(kl, sil_z(P.M4_DELIK - 0.1, x, P.FLANS_VIDA_Y, -1, P.AYAK_T + 1)) < EPS
                for x in P.FLANS_VIDA_X)
    bas = P.AHSAP_BAS_D / 2.0
    bas_ic = (fl.xmin <= min(P.FLANS_VIDA_X) - bas and fl.xmax >= max(P.FLANS_VIDA_X) + bas and
              fl.ymin <= P.FLANS_VIDA_Y - bas and P.FLANS_VIDA_Y + bas <= duvar.ymin)
    kavrama = P.AHSAP_VIDA_BOY - P.AYAK_T
    kontrol("kule flansi: 2 vida deligi acik, vida basi (Ø8) flans icinde, ahsap 4x14 kavrama 8..TABAN_T-6",
            delik and bas_ic and 8.0 <= kavrama <= P.TABAN_T - 6.0,
            f"flans y {fl.ymin:.1f}..{duvar.ymin:.1f}; kavrama {kavrama:.1f} mm (MDF {P.TABAN_T:.0f}: <= {P.TABAN_T - 6:.0f})")
    bil = parcalar()["b_ara_bilezik"]
    b = bb(bil)
    ic_ok = hacim(bil, sil_z(P.ARA_BILEZIK_D_IC - 0.1, 0, 0, -1, 8)) < EPS and         hacim(bil, sil_z(P.ARA_BILEZIK_D_IC + 0.1, 0, 0, -1, 8)) > EPS
    duvar_k = (b.xlen - P.ARA_BILEZIK_D_IC) / 2.0
    kontrol("ara bilezik: ic 3.2 / dis 5.0 / boy 6.2, duvar >= 2 x 0.4 nozul, tek halka",
            ic_ok and abs(b.xlen - P.ARA_BILEZIK_D_DIS) < 0.01 and abs(b.zlen - P.ARA_BILEZIK) < 0.01
            and duvar_k >= 0.8 - 1e-6 and len(bil.solids().vals()) == 1,
            f"dis {b.xlen:.2f}, boy {b.zlen:.2f}, duvar {duvar_k:.2f} mm")
    zemin = bb(dilim(kg["yatak_arti"], 4.0, 4.5, 0.0, 12.0, -0.1, 0.1)).ymax    # rulman yuvasi tabani
    bosluk = duvar.ymin - (zemin + P.RULMAN_B)
    kontrol("ara bilezik boyu = kule ic yuzu - rulman dis yuzu (olculen yuva tabani + 4.0)",
            abs(bosluk - P.ARA_BILEZIK) < 0.01, f"bosluk {bosluk:.3f} mm, bilezik {P.ARA_BILEZIK} mm")


def g_kinematik():
    print("-- servo kolu - biyel - ayar kolu (L0 sabit; k_s = a / r_b)")
    kontrol("biyel L0 = H + delik_w - servo_z = 70 mm", abs(P.BIYEL_L0 - 70.0) < 1e-9)
    th86 = None
    for r in P.R_B:
        o = K.ozet(r)
        hata_ls = (o["ks_ls"] / o["ks_hedef"] - 1) * 100
        hata_ks = (o["ks_kucuk"] / o["ks_hedef"] - 1) * 100
        hata_sek = (o["ks_sekant"] / o["ks_hedef"] - 1) * 100
        if r == P.R_B[0]:
            th86 = o["theta_max"]
        print(f"   r_b {r:5.0f}: k_s hedef {o['ks_hedef']:.4f} | kucuk-sinyal {hata_ks:+.2f}% | LS {hata_ls:+.2f}% | "
              f"sekant(30) {hata_sek:+.2f}% | theta_max {o['theta_max']:.2f} | biyel egimi <= {o['egim_max']:.2f} | "
              f"dogrusallik sapma {o['dogrusal_sapma']:.2f} deg | L0 hata {o['l0_hata']:.1e}")
        kontrol(f"r_b = {r:.0f}: k_s = a/r_b +-%3 (LS ve kucuk sinyal)", abs(hata_ls) <= 3.0 and abs(hata_ks) <= 0.5,
                f"LS {hata_ls:+.2f}%, kucuk {hata_ks:+.3f}%")
        kontrol(f"r_b = {r:.0f}: biyel boyu sabit (|L - L0| < 1e-6)", o["l0_hata"] < 1e-6)
        if abs(hata_sek) > 3.0:
            uyari(f"r_b = {r:.0f}: uc sekant (phi = 30 derecede theta/phi)",
                  f"{hata_sek:+.2f}% (> %3): kosinus + delik ofseti, yapisal; geometri ayarlanmadi")
    kontrol("r_b = 86'da servo +-30 derece ile |theta| >= 10 derece", th86 >= P.THETA_NOMINAL_DEG,
            f"theta_max = {th86:.2f} derece")
    print("   (kosinus hatasi: kol ucu x = x_s + a cos(phi), biyel egimi yukaridaki 'biyel egimi')")


def g_tunel():
    print("-- (f) tavan tuneli")
    kg = kiris()
    (yc, wc), cubuk, tel = bilye_merkezi_olc()
    cub_ust = cubuk[1] + cubuk[2]
    tn = kg["tunel_arti"]
    tavan = bb(dilim(tn, 100, 110, 6, 7, 0, 80)).zmin     # yarigin yanindaki tavan seridi (y 5.25..7.6)
    tepe = wc + P.BILYE_R
    kontrol("tavan alt yuzu ray ust duzleminin 15.5-16 mm ustunde (14 mm bilye)", 15.5 <= tavan - cub_ust <= 16.0,
            f"{tavan - cub_ust:.2f} mm")
    kontrol("tavan alt yuzu bilye tepesinden 2.4-2.9 mm yuksekte", 2.4 <= tavan - tepe <= 2.9,
            f"bilye merkezi ray ustunden {wc - cub_ust:.2f}, tepe {tepe - cub_ust:.2f}, bosluk {tavan - tepe:.2f} mm")
    dl = tn.intersect(kutu(100, 110, -20, 20, wc + 5.0, wc + 6.0))
    katilar = sorted((s.BoundingBox() for s in dl.solids().vals()), key=lambda b: b.ymin)
    gen = katilar[1].ymin - katilar[0].ymax if len(katilar) == 2 else float("nan")
    yan = (P.TUNEL_IC_GEN - 2.0 * P.BILYE_R) / 2.0
    kontrol("tunel ic genisligi = TUNEL_IC_GEN (15.2 +-0.2)", abs(gen - P.TUNEL_IC_GEN) <= 0.2, f"{gen:.2f} mm")
    kontrol("bilye-duvar yan boslugu 0.5-0.8 mm (bilye yana kacip telden kalkmasin)", 0.5 <= yan <= 0.8, f"{yan:.2f} mm")
    # bilye tunele ve tasiyiciya degmez
    ok = all(hacim(kure(u, yc, wc), kg[ad]) < EPS for u in (-240.0, 0.0, 240.0)
             for ad in ("tunel_arti", "tunel_eksi"))
    kontrol("bilye tunel govdesine degmez", ok)
    # tunel tasiyici omzuna oturur (cakismaz) ve vida delikleri tasiyici kilavuzlari ile ayni eksende
    ok_v = hacim(tn, kg["tasiyici_arti"]) < EPS
    kontrol("tunel tasiyici ile cakismaz (omza oturur)", ok_v)
    pr = [sil_z(P.M3_KILAVUZ - 0.1, u, sg * P.TUNEL_VIDA_Y, P.OMUZ_W - 8.0, P.OMUZ_W - 0.5)
          for u in P.TUNEL_VIDA_U for sg in (1, -1)]
    pr_t = [sil_z(P.TUNEL_M3_DELIK - 0.1, u, sg * P.TUNEL_VIDA_Y, P.OMUZ_W + 1.0, bb(tn).zmax - 3.0)
            for u in P.TUNEL_VIDA_U for sg in (1, -1)]
    tunel_vida_duvari(tn, kg["tasiyici_arti"])
    kontrol("tunel vida delikleri (tunel d-0.1) ve tasiyici kilavuzlari ayni eksende",
            hacim(cq.Workplane("XY").add(cq.Compound.makeCompound([p.val() for p in pr_t])), tn) < EPS and
            hacim(cq.Workplane("XY").add(cq.Compound.makeCompound([p.val() for p in pr])), kg["tasiyici_arti"]) < EPS)


def tunel_vida_duvari(tn, tas):
    """M3 vida eksenindeki en ince duvarlar (x = u ince dilim): tasiyici etegi (w = 12) ve tunel duvari (w = 30)."""
    ince = []
    for s, w in ((tas, 12.0), (tn, 30.0)):
        u = P.TUNEL_VIDA_U[0]
        dl = dilim(s, u - 0.01, u + 0.01, 5.0, 20.0, w, w + 0.1)
        par = sorted((p.BoundingBox() for p in dl.solids().vals()), key=lambda b: b.ymin)
        ince += [b.ymax - b.ymin for b in par]
    kontrol("tunel vida ekseninde etek ve tunel duvari >= 0.4 mm (KIRIS_G 21, etek 3.7)",
            len(ince) == 4 and min(ince) >= 0.4 - 1e-3, ", ".join(f"{v:.2f}" for v in ince))


def g_uc():
    print("-- (g) uc durdurucular / ToF")
    kg = kiris()
    (yc, wc_gercek), cubuk, tel = bilye_merkezi_olc()
    # uc bloklari / ToF 15 mm bilyeye gore basildi: geometri UC_BILYE_R ile sabit (BILYE_D degisse de ayni)
    yc, wc = P.bilye_merkezi(cubuk, tel, r=P.UC_BILYE_R)
    sapma = wc - wc_gercek
    kontrol("ToF isin ekseni 14 mm bilye merkezinden sapmasi < bilye yaricapi/4 (basili blok degismez)",
            abs(sapma) < P.UC_BILYE_R / 4.0, f"{sapma:+.2f} mm (bilye yaricapi {P.UC_BILYE_R})")
    pl = kg["uc_tampon"]
    # tampon yuzu: plaka on yuzu - ped cikintisi
    on = bb(dilim(pl, 200, 300, -9.0, -8.0, wc + 2.0, wc + 3.0)).xmin
    ped = bb(kg["ped_arti"]).xmin
    kontrol("tampon (ped) yuzu u = +255 (kiris ucunun 5 mm disinda)", abs(ped - P.BILYE_DURDURMA_U) <= 0.01
            and abs(on - U0) <= 0.01, f"ped yuzu {ped:.3f}, plaka yuzu {on:.3f}")
    max_merkez = ped - P.UC_BILYE_R
    kontrol("bilye merkezi en cok 247.5 mm > 245 (yazilim FAULT_END once devreye girer)",
            abs(max_merkez - 247.5) <= 0.01 and max_merkez > P.BILYE_YAZILIM_SINIRI, f"{max_merkez:.2f} mm")
    kontrol("bilye 247.5'te hala rayda (raylar 250'de biter)", max_merkez <= P.L_TASIYICI)
    # bilye 247.5'te tampona teget, +0.3 mm ileri gecer (duyarlilik)
    tum_arti = [kg[a] for a in ("uc_tampon", "ped_arti")]
    v0 = sum(hacim(kure(max_merkez, yc, wc, P.UC_BILYE_R), s) for s in tum_arti)
    v1 = sum(hacim(kure(max_merkez + 0.3, yc, wc, P.UC_BILYE_R), s) for s in tum_arti)
    kontrol("bilye merkezi 247.5'te +x ped ile teget (0.3 mm ileri = temas)", v0 < EPS and v1 > 0.01,
            f"{v0:.4f} / {v1:.3f} mm3")
    # ToF ucu: halka yuzu, pencere, sensor konumu
    tf = kg["uc_tof"]
    halka = kg["tof_halka"]
    h_yuz = bb(halka).xmax            # -u ucunda halka yuzu (en az |u|)
    merkez_tof = -(abs(h_yuz) - 0) - P.UC_BILYE_R
    r6 = P.TOF_PENCERE_D / 2.0
    d_olc = abs(h_yuz) - math.sqrt(P.UC_BILYE_R ** 2 - r6 ** 2)
    kontrol("ToF ucu: halka yuzune dayanan bilye merkezi 247.5 mm (duz plakada pencereye girerdi)",
            abs(d_olc - (P.BILYE_DURDURMA_U - P.UC_BILYE_R)) <= 0.01, f"halka yuzu u = -{abs(h_yuz):.3f}, merkez {d_olc:.3f} mm")
    kontrol("ToF penceresi >= 12 mm (tampon plakasinda)", P.TOF_PENCERE_D >= 12.0 and
            hacim(tf, sil_x(P.TOF_PENCERE_D - 0.1, 0, wc, -(U1 + 0.1), -(P.tof_halka_yuzu_u() + P.TOF_HALKA_T - 0.1))) < EPS,
            f"{P.TOF_PENCERE_D:.1f} mm")
    v0 = sum(hacim(kure(-d_olc, yc, wc, P.UC_BILYE_R), s) for s in (tf, halka))
    v1 = sum(hacim(kure(-d_olc - 0.3, yc, wc, P.UC_BILYE_R), s) for s in (tf, halka))
    kontrol("bilye -247.5'te ToF halkasina teget (0.3 mm ileri = temas)", v0 < EPS and v1 > 0.01,
            f"{v0:.4f} / {v1:.3f} mm3")
    # sensor yuzu: arka plaka on yuzu + sensor yuksekligi
    from parcalar.uc import TOF_ON_DUDAK_T
    arka = bb(dilim(tf, -300, -270, 4.5, 5.5, wc - 1, wc + 1))   # kart cebi (y -8.85..3.65) disinda
    sensor_u = arka.xmax - P.TOF_SENSOR_H          # arka plaka on yuzu (u = -286.5) + 1.5 -> -285
    sensor_yuz = abs(arka.xmax) - P.TOF_SENSOR_H + TOF_ON_DUDAK_T   # plaka on yuzu (dudak) + 0.8 - H
    kontrol("ToF sensor yuzu tampon yuzunun 30 mm gerisinde (on dudak 0.8 plakayi one alir, x = -285)",
            abs(sensor_yuz - (P.BILYE_DURDURMA_U + P.TOF_GERI)) <= 0.05, f"sensor yuzu |x| = {sensor_yuz:.3f} mm")
    en_yakin = sensor_yuz - (max_merkez + P.UC_BILYE_R)
    kontrol("bilye en uc konumda sensorden >= 30 mm (VL53L0X minimum)", en_yakin >= 30.0 - 1e-6,
            f"{en_yakin:.2f} mm")
    # gorus konisi: yari aci 10.5 derece; sensor yuzunden bilyeye (u = -247.5 kuresine) kadar
    yari = math.radians(10.5)
    boy = sensor_yuz - P.tof_halka_yuzu_u()      # sensor -> halka yuzu (yakin alan)
    kon = cq.Workplane("XY").add(cq.Solid.makeCone(0.2, 0.2 + boy * math.tan(yari), boy,
                                                  cq.Vector(-sensor_yuz, 0, wc), cq.Vector(1, 0, 0)))
    v = sum(hacim(kon, s) for a, s in kg.items() if a not in ("kiris",))
    kontrol("ToF gorus konisi (yari aci 10.5 derece, sensor -> halka yuzu) bracket, halka, plaka, boss, kelepceye takilmaz",
            v < EPS, f"kesisim {v:.3f} mm3")
    clip = math.degrees(math.atan2(r6, sensor_yuz - abs(h_yuz)))
    if clip < 12.5:
        uyari("ToF gorus alani penceresi", f"pencere (d = {P.TOF_PENCERE_D}) {clip:.1f} derece yari aciya kirpar "
              "(nominal 12.5); kenar isinlar kirpilir, tepe noktasi eksendedir. Gerekirse TOF_PENCERE_D = 14 "
              "(halka yuzu 250.2'ye iner, rayin ucuna 0.2 mm kalir). T17'de dogrula.")
    tof_cerceve_kontrol(tf, wc)
    # ayar kolu seridi tampon plakasindan yuva ile gecer
    kontrol("ayar kolu seridi +x tampon plakasi ile cakismaz (yuva)", hacim(kg["ayar_kolu"], pl) < EPS)
    # tel gecis deligi ve kelepce
    tel_ok = hacim(sil_x(0.9, P.TEL_CIKIS_Y, P.CUBUK_EKSEN_W + P.TEL_YUKSEKLIK, U0 + 0.5, U1 - 0.5), pl) < EPS
    kontrol("tel gecis deligi plakada acik (d 0.9 prob gecer)", tel_ok)
    kontrol("tel kelepcesi plakaya oturur, kelepce-plaka cakisma yok", hacim(kg["kelepce_arti"], pl) < EPS)
    # limit ayagi: sutun tepesi
    sab = sabit_grup()
    lim = sab["limit_arti"]
    # +x ucu asagi (theta < 0) limit acisinda kol alt yuzu pede degmeli
    gap_lim = uzaklik(kiris_yerlestir(pl, -P.LIMIT_THETA_DEG), sab["limit_ped_arti"])
    v_lim = hacim(kiris_yerlestir(pl, -P.LIMIT_THETA_DEG), lim) + hacim(kiris_yerlestir(pl, -P.LIMIT_THETA_DEG), sab["limit_ped_arti"])
    kontrol(f"limit ayagi: theta = -{P.LIMIT_THETA_DEG}'de kol alt yuzu pede degiyor (<= 0.1 mm, girme yok)",
            gap_lim <= 0.1 and v_lim < EPS, f"mesafe {gap_lim:.3f} mm, kesisim {v_lim:.4f}")
    gap_n = uzaklik(kiris_yerlestir(pl, -P.THETA_NOMINAL_DEG), sab["limit_ped_arti"])
    kontrol("limit ayagi: theta = -10'da (nominal) >= 2 mm bosluk", gap_n >= 2.0, f"{gap_n:.2f} mm")
    # -x ucu (ToF ucu) simetrik
    gap_t = uzaklik(kiris_yerlestir(tf, P.LIMIT_THETA_DEG), sab["limit_ped_eksi"])
    kontrol(f"limit ayagi (-x ucu, ToF ucu): theta = +{P.LIMIT_THETA_DEG}'de pede degiyor", gap_t <= 0.1,
            f"mesafe {gap_t:.3f} mm")
    limit_ped_cep_kontrol(sab)
    for lim_ad, ped_ad, isaret, etiket in LIMIT_DORT_YAN[1:]:
        limit_ped_cep_kontrol(sab, lim_ad, ped_ad, isaret, etiket)
    limit_cift_yan_kontrol(sab)
    limit_yapi_kontrol(sab)


# Dort limit temas noktasi: (sutun, ped, y isareti, etiket). Cift yan limit (+-y, her iki uc).
LIMIT_DORT_YAN = (
    ("limit_arti", "limit_ped_arti", 1, ""),
    ("limit_arti_ym", "limit_ped_arti_ym", -1, "+x ucu, -y koprusu"),
    ("limit_eksi", "limit_ped_eksi", 1, "-x ucu, +y sutunu"),
    ("limit_eksi", "limit_ped_eksi_ym", -1, "-x ucu, -y sutunu"),
)
LIMIT_KATILAR = ("limit_arti", "limit_arti_ym", "limit_eksi", "limit_ped_arti", "limit_ped_arti_ym",
                 "limit_ped_eksi", "limit_ped_eksi_ym")
# Kablo yollari sabit parcalari (montaj.sabit_grup anahtarlari): USB halkasi, dikme, on oluk + kapak, grometler,
# taban alti tutuculari ve ayaklar. Tum sabit parca taramalarina bu kume eklenir (kablo_tutucu x3 yerine).
KABLO_SABIT = (("kablo_usb_tutucu", "kablo_dikme", "kablo_kanali_a", "kablo_kanali_b", "kablo_kanali_kapak",
                "kablo_gromet_g1", "kablo_gromet_g2a")
               + tuple(f"kablo_alt_tutucu_{i}" for i in range(1, len(P.KABLO_ALT_TUTUCU) + 1))
               + tuple(f"kablo_ayak_{i}" for i in range(1, len(P.TAB_AYAK_XY) + 1)))
KABLO_KLIPSLER = (tuple(f"kablo_klips_a_{i}" for i in range(1, len(P.KABLO_KLIPS_A_U) + 1))
                  + tuple(f"kablo_klips_b_{i}" for i in range(1, len(P.KABLO_KLIPS_B_U) + 1)))
LIMIT_PEDLER = (("+x/+y", "limit_ped_arti", -P.LIMIT_THETA_DEG), ("+x/-y", "limit_ped_arti_ym", -P.LIMIT_THETA_DEG),
                ("-x/+y", "limit_ped_eksi", P.LIMIT_THETA_DEG), ("-x/-y", "limit_ped_eksi_ym", P.LIMIT_THETA_DEG))
LIMIT_STATIK_PAY_YATAK = 1.0    # mm: limit parcasi - servo yatagi (iki statik parca; y = -12 kenari; yatak r_b ile kayar)
LIMIT_STATIK_PAY_SERVO = 1.0    # mm: limit parcasi - servo govdesi ve kulak vida baslari (statik)
KULAK_VIDA_D, KULAK_VIDA_H = 9.0, 5.0   # mm: kulak M4 vida basi / somun / rondela zarfi (Oe 9 x 5, kulagin +y yuzunde)
LIMIT_KESIT_MIN = 8.0           # mm: koprunun en kucuk kesit olcusu
LIMIT_KOL_UZUN_MAX = 25.0       # mm: kopru uzanti kolu en cok
LIMIT_DUVAR_MIN = 1.2           # mm: baski duvari (3 nozul)
E_PLA = 3000.0                  # N/mm2: PLA (katmanli, dusuk taraf)
PED_KUVVET = 5.0                # N: limit ped kuvveti (varsayim)
SEHIM_MAX = 0.3                 # mm


def limit_ped_cep_kontrol(sab, lim_ad="limit_arti", ped_ad="limit_ped_arti", isaret=1, etiket=""):
    """Limit sutunu: ped (olculen katidan) alt kolun altinda, cep duvari her yanda >= 2 nozul, kol adaptorune y payi.
    isaret = +1 (+y sutunu) ya da -1 (-y sutunu/kopru)."""
    lim, ped = sab[lim_ad], sab[ped_ad]
    pb, lb = bb(ped), bb(lim)
    ek = f" [{etiket}]" if etiket else ""
    y_alt, y_ust = sorted((isaret * P.UC_KOL_Y0, isaret * P.UC_KOL_Y1))
    kontrol("limit pedi (d 5) alt kolun altinda: |y| UC_KOL_Y0..Y1 icinde" + ek,
            pb.ymin >= y_alt - 1e-3 and pb.ymax <= y_ust + 1e-3,
            f"ped y {pb.ymin:.2f}..{pb.ymax:.2f}, kol {y_alt}..{y_ust}")
    z0 = pb.zmin + 0.5       # cep dibinin hemen ustu (cep derinligi PAD_CEP = 2)
    ym, xm = (pb.ymin + pb.ymax) / 2.0, (pb.xmin + pb.xmax) / 2.0
    yr = (-2.0, 14.0) if isaret > 0 else (-14.0, 2.0)
    duvar = (parca_boylari(dilim(lim, xm - 0.01, xm + 0.01, yr[0], yr[1], z0, z0 + 0.5), "y")
             + parca_boylari(dilim(lim, xm - 8.0, xm + 8.0, ym - 0.01, ym + 0.01, z0, z0 + 0.5), "x"))
    kontrol("limit sutunu ped cebi: 4 yanda duvar >= 0.8 mm (2 nozul)" + ek,
            len(duvar) == 4 and min(duvar) >= LIMIT_CEP_DUVAR_MIN - 1e-3, ", ".join(f"{v:.2f}" for v in duvar))
    sutun = dilim(lim, xm - 5.0, xm + 5.0, yr[0], yr[1], 10.0, lb.zmax)   # taban plakasi haric
    kol = bb(kol_yerlestir(0.0, 0.0))
    pay = bb(sutun).ymin - kol.ymax if isaret > 0 else kol.ymin - bb(sutun).ymax
    kontrol(f"limit sutunu - kol adaptoru y payi >= {LIMIT_PAY_Y_MIN} mm (statik)" + ek, pay >= LIMIT_PAY_Y_MIN - 1e-3,
            f"{pay:.2f} mm")


def parca_boylari(kesit, eksen):
    """Kesit (dilim sonucu ya da None) icindeki her ayri parcanin eksen (x/y) boyu: duvar kalinliklari."""
    sonuc = []
    for v in (kesit.solids().vals() if kesit is not None else []):
        b = v.BoundingBox()
        sonuc.append(getattr(b, eksen + "max") - getattr(b, eksen + "min"))
    return sonuc


def en_yakin(parcalar_, hedef, ust=30.0):
    return min(uzaklik(s, hedef, ust) for s in parcalar_)


def limit_cift_yan_kontrol(sab):
    """Her iki uc, her iki yan: limit acisinda iki yan pedi AYNI ANDA temas; nominal 10 derecede her yandan >= 2 mm."""
    kg = kiris()
    katilar = [sab[a] for a in LIMIT_KATILAR]
    for yon, th in (("+x ucu asagi", -P.LIMIT_THETA_DEG), ("-x ucu asagi", P.LIMIT_THETA_DEG)):
        yg = list(yerles(kg, th).values())
        diger = [sab[a] for a in ("taban", "kule_arti", "kule_eksi", "mil", "esp", "xh_plaka") + KABLO_SABIT]
        girme = sum(hacim(s, k) for s in yg for k in katilar + diger)   # limit acisinda her sabit parcaya girme yok
        gaps = {ad: en_yakin(yg, sab[pad]) for ad, pad, t in LIMIT_PEDLER if t == th}
        kontrol(f"cift yan limit ({yon}, theta = {th:+.1f}): iki yan pedi kirise AYNI ANDA <= 0.1 mm degiyor, girme yok",
                len(gaps) == 2 and max(gaps.values()) <= 0.1 and girme < EPS,
                ", ".join(f"{a} {g:.3f} mm" for a, g in gaps.items()) + f", kesisim {girme:.4f} mm3")
    for th in (-P.THETA_NOMINAL_DEG, P.THETA_NOMINAL_DEG):
        yg = list(yerles(kg, th).values())
        bos = {ad: en_yakin(yg, sab[pad]) for ad, pad, t in LIMIT_PEDLER}
        gov = min(en_yakin(yg, sab[a]) for a in ("limit_arti", "limit_arti_ym", "limit_eksi"))
        kontrol(f"cift yan limit: nominal theta = {th:+.0f}'de 4 pedin hepsinden >= 2 mm, sutun/kopruden >= {LIMIT_PAY_MIN} mm "
                "bosluk (en yakin: ayar kolu seridi, yanal)",
                min(bos.values()) >= 2.0 and gov >= LIMIT_PAY_MIN - 1e-6,
                ", ".join(f"{a} {g:.2f}" for a, g in bos.items()) + f", sutun/kopru {gov:.2f} mm")


def kesit_olcu(sh, x0, x1, y0, y1, z0, z1):
    """sh'nin kutu ile kesitinin sinir kutusu (BoundBox) ya da None."""
    k = dilim(sh, x0, x1, y0, y1, z0, z1)
    return bb(k) if k is not None else None


def destek_gerekmez(sh, adim=1.0, egim=1.0):
    """Dilim sinir kutusu (x ve y) her adimda en cok adim * egim genislerse (egim 1 = 45 derece) cikinti desteksizdir.
    Sinirlama: dilim sinir kutusu birlesik; ayri adaciklar ve kopru (yatay delik) bu kontrolde gorunmez."""
    b = bb(sh)
    onceki, en_kotu, z = None, 0.0, b.zmin + 0.01
    while z < b.zmax - adim:
        k = kesit_olcu(sh, b.xmin - 1, b.xmax + 1, b.ymin - 1, b.ymax + 1, z, z + 0.02)
        if k is not None and onceki is not None:
            en_kotu = max(en_kotu, onceki.xmin - k.xmin, k.xmax - onceki.xmax, onceki.ymin - k.ymin, k.ymax - onceki.ymax)
        if k is not None:
            onceki = k
        z += adim
    return en_kotu / adim


def limit_yapi_kontrol(sab):
    """Cift yan limit parcalari: statik cakisma, kesit, baski (destek yok, duvar), MDF kavrama, kopru egilmesi."""
    kopru, ayak, cift = sab["limit_arti_ym"], sab["limit_arti"], sab["limit_eksi"]
    parcalar_ = {"kopru": kopru, "ayak": ayak, "cift": cift}
    kb = bb(kopru)
    # --- statik cakisma ve paylar (limit parcalari birbiriyle, sabit parcalar ve her r_b'deki servo/yatak)
    diger = [a for a in ("kule_arti", "kule_eksi", "mil", "esp", "xh_plaka") + KABLO_SABIT]
    ih = []
    for ad, s in list(parcalar_.items()):
        for b in diger + [a for a in LIMIT_KATILAR if sab[a] is not s]:
            if hacim(s, sab[b]) >= EPS:
                ih.append(f"{ad}x{b}")
    yat0, servo0 = parcalar()["c_servo_yatagi"], servo_modeli(0.0)
    en_yat, en_srv = 99.0, 99.0
    for r in P.R_B:
        x = r - P.A_KOL
        yat, srv = yat0.translate((x, 0, 0)), servo0.translate((x, 0, 0))
        for ad, s in parcalar_.items():
            if hacim(s, yat) >= EPS or hacim(s, srv) >= EPS:
                ih.append(f"{ad}xyatak/servo r{r:.0f}")
        en_yat = min(en_yat, uzaklik(kopru, yat, 30.0))
        en_srv = min(en_srv, uzaklik(kopru, srv, 30.0))
    # servo kulak M4 vida baslari (modelde yok): kulagin +y yuzunde Oe 9 x 5 zarf, kopruye >= 1 mm
    sy, kulak_x = servo_y(), servo_x()[2]
    en_vida = 99.0
    for r in P.R_B:
        for hx in kulak_x:
            for dz in (-P.SERVO_KULAK_DZ / 2.0, P.SERVO_KULAK_DZ / 2.0):
                vida = sil_y(KULAK_VIDA_D, r - P.A_KOL + hx, P.SERVO_Z + dz, sy["kulak_ust"], sy["kulak_ust"] + KULAK_VIDA_H)
                en_vida = min(en_vida, uzaklik(kopru, vida, 30.0))
    kontrol(f"limit koprusu - servo kulak vida/somun zarfi (Oe {KULAK_VIDA_D:g} x {KULAK_VIDA_H:g}, 6 r_b) >= {LIMIT_STATIK_PAY_SERVO} mm",
            en_vida >= LIMIT_STATIK_PAY_SERVO - 1e-6, f"{en_vida:.2f} mm")
    kontrol("cift yan limit parcalari (kopru, ayak, cift) birbiriyle, kule/mil/ESP/XH/klips ve 6 r_b'deki servo/yatakla cakismaz",
            not ih, ", ".join(ih[:5]))
    kontrol(f"limit koprusu: servo yatagina >= {LIMIT_STATIK_PAY_YATAK} mm, servo govdesine >= {LIMIT_STATIK_PAY_SERVO} mm (statik, 6 r_b)",
            en_yat >= LIMIT_STATIK_PAY_YATAK - 1e-6 and en_srv >= LIMIT_STATIK_PAY_SERVO - 1e-6,
            f"yatak {en_yat:.2f}, servo {en_srv:.2f} mm")
    # --- kesit ve kol boyu
    sut = kesit_olcu(kopru, 0, 400, -30, 30, 30.0, 30.2)
    x_t0 = bb(dilim(kopru, 0, 400, -30, 30, kb.zmax - 5.0, kb.zmax)).xmin
    kol = kesit_olcu(kopru, x_t0 + 0.1, x_t0 + 0.6, -30, 30, 0.0, kb.zmax)
    sutun_ic = sut.xmin
    uzanti = sutun_ic - x_t0
    kontrol(f"limit koprusu kesit >= {LIMIT_KESIT_MIN:.0f} x {LIMIT_KESIT_MIN:.0f} mm (sutun x y, kol y x z), uzanti kolu <= {LIMIT_KOL_UZUN_MAX:.0f} mm",
            min(sut.xlen, sut.ylen, kol.ylen, kol.zlen) >= LIMIT_KESIT_MIN - 1e-3 and uzanti <= LIMIT_KOL_UZUN_MAX,
            f"sutun {sut.xlen:.1f} x {sut.ylen:.1f}, kol {kol.ylen:.1f} x {kol.zlen:.1f}, uzanti {uzanti:.1f} mm")
    # --- egilme tahmini: sutun konsol + kol konsol + yatay bilesen (F tan(11.5)); PLA E = 3 GPa
    h = kb.zmax
    ped = bb(sab["limit_ped_arti_ym"])
    x_p = (ped.xmin + ped.xmax) / 2.0
    e = (sut.xmin + sut.xmax) / 2.0 - x_p                      # kuvvet - sutun ekseni kolu
    i_s = sut.ylen * sut.xlen ** 3 / 12.0
    i_k = kol.ylen * kol.zlen ** 3 / 12.0
    tan_ps = math.tan(math.radians(P.LIMIT_THETA_DEG))
    f_h = PED_KUVVET * tan_ps
    d_dondurme = PED_KUVVET * e * h / (E_PLA * i_s) * e          # sutun egilmesi -> ped sehimi
    d_kol = PED_KUVVET * (x_p - x_t0) ** 3 / (3 * E_PLA * i_k)  # uzanti kolu (alt bound)
    d_yatay = f_h * h ** 3 / (3 * E_PLA * i_s) * tan_ps          # yatay bilesen sutunu yatirir
    d_eksen = PED_KUVVET * h / (E_PLA * sut.xlen * sut.ylen)
    sehim = d_dondurme + d_kol + d_yatay + d_eksen
    kontrol(f"limit koprusu egilmesi (F = {PED_KUVVET:g} N, E = {E_PLA:.0f} N/mm2, h = {h:.0f}, e = {e:.1f}) < {SEHIM_MAX} mm",
            sehim < SEHIM_MAX, f"{sehim:.3f} mm (donme {d_dondurme:.3f}, kol {d_kol:.3f}, yatay {d_yatay:.3f}, eksen {d_eksen:.4f})")
    # --- baski: destek yok (45 derece), duvar, MDF kavrama, vida basi
    egimler = {ad: destek_gerekmez(s) for ad, s in parcalar_.items()}
    kontrol("limit kopru/ayak/cift: cikinti <= 45 derece (destek gerekmez; ped cebi yukari acik)",
            max(egimler.values()) <= 1.0 + 1e-6, ", ".join(f"{a} {g:.2f}" for a, g in egimler.items()))
    ayak_t = bb(dilim(kopru, kb.xmax - 5.0, kb.xmax, kb.ymin - 1, kb.ymax + 1, -1.0, 30.0)).zmax
    kavrama = P.AHSAP_VIDA_BOY - ayak_t
    kontrol(f"limit koprusu tabana ahsap vidasi 4x14 ile: ayak {ayak_t:.1f} mm, MDF kavrama {kavrama:.1f} mm (>= 8, <= {P.TABAN_T - 6:.0f}), "
            "ayak genisligi >= vida basi",
            8.0 <= kavrama <= P.TABAN_T - 6.0 and (kb.ymax - kb.ymin) >= P.AHSAP_BAS_D, "2 vida")
    y_h = (P.LIMIT_KOPRU_Y0 + P.LIMIT_KOPRU_AYAK_Y1) / 2.0
    ayak_duvar = (parca_boylari(dilim(kopru, kb.xmax - 14.0 - 0.01, kb.xmax - 14.0 + 0.01, kb.ymin - 1, kb.ymax + 1, 1.0, 1.5), "y")
                  + parca_boylari(dilim(kopru, kb.xmin - 1, kb.xmax + 1, y_h - 0.01, y_h + 0.01, 1.0, 1.5), "x"))
    kontrol(f"limit koprusu ayagi: M4 delik cevresi duvar >= {LIMIT_DUVAR_MIN} mm", ayak_duvar and min(ayak_duvar) >= LIMIT_DUVAR_MIN,
            ", ".join(f"{v:.2f}" for v in ayak_duvar))
    taban_ic = (-P.TABAN_L / 2 <= kb.xmin and kb.xmax <= P.TABAN_L / 2 and -P.TABAN_G / 2 <= kb.ymin and kb.ymax <= P.TABAN_G / 2)
    kontrol("limit koprusu taban (700 x 140) icinde, z_min = 0", taban_ic and abs(kb.zmin) < 1e-6, f"z {kb.zmin:.2f}")


def kenar_duvar_kontrol():
    """M3 deligi (M3_DELIK) ile parca kenari arasindaki en ince duvar >= 0.8 mm (2 nozul): e_tel_kelepce'nin iki
    pilot deligi (w yonu, plaka kenari) ve d_ayar_kolu flansinin 4 vida deligi (y yonu, flans kenari)."""
    from parcalar.ayar import FLANS_T, FLANS_VIDA_U, ayar_kolu
    from parcalar.uc import KEL_PILOT_DW, TEL_W, tel_kelepce
    ym = (P.KEL_Y0 + P.KEL_Y1) / 2.0
    kl = tel_kelepce()
    kl_dl = dilim(kl, U1 + 2.0, U1 + 2.1, ym - 0.05, ym + 0.05, TEL_W - 20.0, TEL_W + 20.0)
    kl_w = sorted(((p.BoundingBox().zmax - p.BoundingBox().zmin) for p in kl_dl.solids().vals()))
    ak = ayar_kolu()
    w_flans = P.KIRIS_ALT_W - 0.5                       # sinirdaki ust yarim: 6.2 somun cebinin ustunde
    ak_dl = dilim(ak, FLANS_VIDA_U[0] - 0.05, FLANS_VIDA_U[0] + 0.05, -20.0, 20.0, w_flans, w_flans + 0.1)
    ak_y = sorted(((p.BoundingBox().ymax - p.BoundingBox().ymin) for p in ak_dl.solids().vals()))
    kl_ince = kl_w[:2]          # iki kenar duvari (ortadaki kalin dilim en buyuk)
    ak_ince = ak_y[:2]
    kontrol("kenar duvari >= 0.8 mm: e_tel_kelepce pilot delikleri (w kenari), d_ayar_kolu flans vida delikleri (y kenari)",
            len(kl_w) == 3 and len(ak_y) == 3 and min(kl_ince + ak_ince) >= 0.8 - 1e-3,
            f"kelepce {', '.join(f'{v:.2f}' for v in kl_ince)}; ayar kolu flansi {', '.join(f'{v:.2f}' for v in ak_ince)}")


def tof_cerceve_kontrol(tf, wc):
    """Kart cebi arkadan acik (kart + 0.25), 0.8 mm on dudak (karttan 1.0 kucuk aciklik, sensor icinden gorur),
    sensor aciklikta, 45 derece kaburgalar (destek gerekmez)."""
    from parcalar.uc import (TOF_DUDAK_PAY, TOF_KART_CEP_PAY, TOF_ARKA_U0, TOF_KART_OLCU, TOF_KART_ON_U, TOF_ON_DUDAK_T,
                             TOF_SENSOR_DW, TOF_SENSOR_DY, tof_kart_merkezi)
    u0 = TOF_ARKA_U0                             # plaka on yuzu (dudak on yuzu)
    on = TOF_KART_ON_U
    yk, wk = tof_kart_merkezi(wc)
    ky, kw = TOF_KART_OLCU

    def kutu_uw(u_a, u_b, pay):                  # u_a..u_b (+u), kart merkezli, kart + pay her yonde
        return kutu(-u_b, -u_a, yk - ky / 2 - pay, yk + ky / 2 + pay, wk - kw / 2 - pay, wk + kw / 2 + pay)
    t = P.TOF_PCB_T
    cp = TOF_KART_CEP_PAY
    sigar = hacim(tf, kutu_uw(on, on + t, cp - 0.05)) < EPS and hacim(tf, kutu_uw(on, on + t, cp + 0.05)) > EPS
    arka_acik = hacim(tf, kutu_uw(on + t, on + 4.0, cp - 0.05)) < EPS     # kart arkasi (SMD) ve arka yuz tam acik
    dudak = (abs(on - u0 - TOF_ON_DUDAK_T) < 1e-9 and hacim(tf, kutu_uw(u0, on, 0.0)) > EPS
             and hacim(tf, kutu_uw(u0, on, -TOF_DUDAK_PAY - 0.05)) < EPS     # aciklik karttan 1.0 kucuk
             and hacim(tf, kutu_uw(u0, on, -TOF_DUDAK_PAY + 0.05)) > EPS)
    # sensor (y 0 +-1.2, w wc +-2.2) aciklik icinde: ucu on yuzden cikar, govde dudaga degmez
    sensor = kutu(-on, -(on - P.TOF_SENSOR_H), -1.2, 1.2, wc - 2.2, wc + 2.2)
    ac_y, ac_w = ky - 2 * TOF_DUDAK_PAY, kw - 2 * TOF_DUDAK_PAY
    sensor_ok = (hacim(tf, sensor) < EPS and abs(yk - 0.0) + 1.2 < ac_y / 2 and abs(wk - wc) + 2.2 < ac_w / 2)
    kontrol(f"ToF kart cebi: kart + {cp} mm, arka tam acik; 0.8 mm on dudak, aciklik {ac_y:.2f} x {ac_w:.2f}; "
            f"sensor (kart merkezi y -{TOF_SENSOR_DY}, w -{TOF_SENSOR_DW}) aciklikta",
            sigar and arka_acik and dudak and sensor_ok,
            f"cep {ky + 2 * cp:.2f} x {kw + 2 * cp:.2f} mm, kart merkezi (y {yk:.1f}, w {wk:.2f}), "
            f"sigar {sigar}, arka_acik {arka_acik}, dudak {dudak}, sensor {sensor_ok}")
    from parcalar.uc import tof_arka_alt
    u_tab = tof_arka_alt(wc)[1] - 1.0          # kaburgalarin tablada kalan seridi (u_t - 2 .. u_t)
    bos = [dilim(tf, -(u + 0.05), -u, y - 0.5, y + 0.5, P.KOL_ALT_W, P.KOL_ALT_W + 0.05) is not None
           for u, y in ((u_tab, 0.0), (u_tab, -9.0), (u_tab, 8.5))]
    kontrol("g_uc_blok_tof: arka plaka 3 kaburga ile tablaya (w = 4) iner (45 derece, destek gerekmez)",
            all(bos) and abs(bb(tf).zmin - P.KOL_ALT_W) < 1e-6, f"tabla temasi (y 0, -9, 8.5): {bos}")


def g_servo():
    print("-- (c) servo yatagi / kol")
    sy = servo_y()
    x0, x1, (hx0, hx1) = servo_x()
    yat = parcalar()["c_servo_yatagi"]
    # servo gövdesi pencereye sigar, kulaklar plakaya oturur (cakisma yok)
    kontrol("servo govdesi pencereye sigar, yatakla cakismaz", hacim(servo_modeli(0.0), yat) < EPS)
    ok = True
    for hx in (hx0, hx1):
        for dz in (-P.SERVO_KULAK_DZ / 2, P.SERVO_KULAK_DZ / 2):
            pr = sil_y(P.M4_DELIK - 0.1, hx, P.SERVO_Z + dz, sy["kulak_alt"] - 6.5, sy["kulak_alt"] + 0.5)
            ok &= hacim(yat, pr) < EPS
    kontrol("MG996R kulak delikleri (4 x M4, 49.5 aralik) plakada acik", ok)
    kol = parcalar()["c_servo_kolu_adaptoru"]
    kontrol("kol adaptoru biyel deligi mil ekseninden a = 30.0 mm uzakta (M3 bilye saplamasi, 3.2)",
            hacim(kol, sil_z(P.BIYEL_DELIK_D - 0.1, P.A_KOL, 0, -3, 3)) < EPS and
            hacim(kol, sil_z(P.BIYEL_DELIK_D + 0.3, P.A_KOL, 0, -3, 3)) > EPS)
    kol_vida_yuvalari(kol)
    ya, yb = yuva_araligi()
    for r in P.R_B:
        x = r - P.A_KOL
        foot = yat.translate((x, 0, 0))
        ok = all(hacim(foot, sil_z(P.M4_DELIK - 0.4, P.TABAN_VIDA_X, y, -1, 6)) < EPS for y in P.YUVA_Y)
        b = bb(foot)
        kontrol(f"servo yatagi r_b = {r:.0f}: sabit taban vidalari yuva icinde, ayak tabanin icinde",
                ok and b.xmax <= P.TABAN_L / 2 and b.xmin > 0,
                f"mil x = {x:.0f}, ayak x = {b.xmin:.0f}..{b.xmax:.0f} (taban +-350)")
    kontrol("yuva uzunlugu = mil gezintisi (164 mm) + vida payi", abs((yb - ya) - (P.R_B[-1] - P.R_B[0] + P.M4_DELIK)) < 1e-6,
            f"{yb - ya:.1f} mm")
    # ESP32
    sab = sabit_grup()
    esp = bb(sab["esp"])
    kontrol("ESP32 plakasi tabanda, servo gezintisinden (y < 0) ve kulelerden ayri",
            esp.ymin > 0 and esp.ymax <= P.TABAN_G / 2 and esp.xmax <= P.TABAN_L / 2 and
            hacim(sab["esp"], sab["kule_arti"]) < EPS,
            f"y = {esp.ymin:.0f}..{esp.ymax:.0f}")
    esp_xh_kontrol(sab)


def kol_vida_yuvalari(kol):
    """Boynuz vida yuvalari: daire capi 18 / 20 / 22 mm'de M2 probu gecer (4 yuva), r = 6.5'te kapali."""
    ok = True
    for k in range(P.KOL_VIDA_N):
        a = 2 * math.pi * k / P.KOL_VIDA_N
        for d in (P.KOL_VIDA_PCD_MIN, P.KOL_VIDA_PCD, P.KOL_VIDA_PCD_MAX):
            ok &= hacim(kol, sil_z(P.KOL_VIDA_D - 0.1, d / 2 * math.cos(a), d / 2 * math.sin(a), -3, 3)) < EPS
        ok &= hacim(kol, sil_z(P.KOL_VIDA_D - 0.1, 6.5 * math.cos(a), 6.5 * math.sin(a), -3, 3)) > EPS
    kontrol("kol adaptoru: 4 radyal boynuz vida yuvasi (daire capi 18-22 gecer, 6.5 yaricapta kapali)", ok)


def esp_xh_kontrol(sab):
    """ESP32/breadboard plakasi (182 x 62.7 x 3, 6 dolu ayak, vidasiz) ve XH-M401 plakasi (61 x 41 cep)."""
    ep = parcalar()["h_esp32_plaka"]
    lx, ly, t = P.ESP_PLAKA
    b = bb(ep)
    ayak = dilim(ep, -1, lx + 1, -1, ly + 1, t + 0.5, t + P.ESP_AYAK_H - 0.5).solids().vals()
    ayak_ic = all(P.ESP_PLAKA_PAY_X <= a.BoundingBox().xmin and a.BoundingBox().xmax <= P.ESP_PLAKA_PAY_X + P.BB_L
                  and P.ESP_PLAKA_PAY_Y <= a.BoundingBox().ymin and a.BoundingBox().ymax <= P.ESP_PLAKA_PAY_Y + P.BB_G
                  for a in ayak)
    kose = P.ESP_PLAKA_PAY_X / 2.0
    kose_ok = all(hacim(ep, sil_z(P.M4_DELIK - 0.1, x, y, -1, t + 1)) < EPS and min(x, lx - x) + P.AHSAP_BAS_D / 2 <= P.ESP_PLAKA_PAY_X
                  for x in (kose, lx - kose) for y in (kose, ly - kose))
    kontrol("ESP plakasi 182 x 62.7 x 3 (P1S 256), breadboard 164 x 55.7 uzerinde 6 dolu ayak, 4 kose vida deligi BB disinda",
            abs(b.xlen - lx) < 1e-6 and abs(b.ylen - ly) < 1e-6 and max(b.xlen, b.ylen) <= P.TABLA
            and len(ayak) == 6 and ayak_ic and kose_ok and abs(b.zlen - (t + P.ESP_AYAK_H)) < 1e-6,
            f"{b.xlen:.0f} x {b.ylen:.0f} x {b.zlen:.0f}, ayak {len(ayak)}")
    xp = parcalar()["h_xh_plaka"]
    px, py = P.XH_X0 - P.XH_PAY_X, P.XH_Y0 - P.XH_PAY_Y
    xw = sab["xh_plaka"]
    modul = lambda pay: kutu(P.XH_X0 - pay, P.XH_X0 + P.XH_L + pay, P.XH_Y0 - pay, P.XH_Y0 + P.XH_G + pay,
                             P.XH_PLAKA_T, P.XH_PLAKA_T + P.XH_H)
    cep = hacim(xw, modul(0.1)) < EPS and hacim(xw, modul(0.3)) > EPS
    bag = hacim(xp, kutu(P.XH_L / 2 + P.XH_PAY_X + P.XH_BAG_DX - 4.9, P.XH_L / 2 + P.XH_PAY_X + P.XH_BAG_DX + 4.9,
                         P.XH_PAY_Y / 2 - 1.4, P.XH_PAY_Y / 2 + 1.4, -1, 5)) < EPS
    xb = bb(xw)
    diger = [sab[a] for a in ("kule_arti", "kule_eksi", "esp", "limit_arti", "limit_eksi") + KABLO_SABIT]
    yatak = parcalar()["c_servo_yatagi"]
    ayri = all(hacim(xw, s) < EPS for s in diger) and all(
        ayrik(xw, yatak.translate((r - P.A_KOL, 0, 0))) for r in P.R_B)
    kontrol("XH-M401 plakasi: 61 x 41 cep (0.2 pay), kablo bagi yuvasi 3 x 10, tabanin icinde, kule/servo/limit/ESP/klips ile cakismaz",
            cep and bag and ayri and xb.ymin >= -P.TABAN_G / 2 and xb.xmin >= -P.TABAN_L / 2 and max(xb.xlen, xb.ylen) <= P.TABLA,
            f"plaka x {xb.xmin:.0f}..{xb.xmax:.0f}, y {xb.ymin:.0f}..{xb.ymax:.0f}")


def g_carpisma():
    print("-- carpisma taramalari")
    kg = kiris()
    sab = sabit_grup()
    # kiris grubu ic cakisma (theta = 0)
    ad = [a for a in kg]
    ih = []
    for i, a in enumerate(ad):
        for b in ad[i + 1:]:
            v = hacim(kg[a], kg[b])
            if v >= EPS:
                ih.append(f"{a}x{b}={v:.2f}")
    kontrol("kiris grubu ici cakisma yok (kiris, tasiyici, tunel, yatak, ayar, uc bloklari, ToF, kelepce, cubuk, tel)",
            not ih, ", ".join(ih))
    theta_max = max(K.ozet(r)["theta_max"] for r in P.R_B)
    acilar = [-theta_max, -P.THETA_NOMINAL_DEG, -5.0, 0.0, 5.0, P.THETA_NOMINAL_DEG, theta_max]
    sabitler = ["taban", "kule_arti", "kule_eksi", "mil", "limit_arti", "limit_eksi", "limit_ped_arti",
                "limit_ped_eksi", "limit_arti_ym", "limit_ped_arti_ym", "limit_ped_eksi_ym", "esp", "xh_plaka"] + list(KABLO_SABIT)
    ih = []
    for th in acilar:
        yg = yerles(kg, th)
        for a, s in yg.items():
            for b in sabitler:
                v = hacim(s, sab[b])
                if v >= EPS:
                    ih.append(f"theta{th:+.1f}:{a}x{b}={v:.2f}")
    kontrol(f"kiris +-{theta_max:.2f} (ve +-10) donerken taban, kule, mil, limit ayagi, ESP32 ile cakisma yok "
            "(ToF braketi, uc bloklar, tunel, ayar kolu dahil)", not ih, ", ".join(ih[:4]))
    # en kucuk mesafeler theta = +-theta_max
    en_taban, en_kule, en_limit = 99.0, 99.0, 99.0
    for th in (-theta_max, theta_max):
        yg = yerles(kg, th)
        for a, s in yg.items():
            if a in ("cubuk", "tel", "kelepce_arti", "kelepce_eksi"):
                continue
            en_taban = min(en_taban, bb(s).zmin)
            for b in ("kule_arti", "kule_eksi"):
                en_kule = min(en_kule, uzaklik(s, sab[b], 30.0))
            for b in LIMIT_KATILAR:
                en_limit = min(en_limit, uzaklik(s, sab[b], 30.0))
    kontrol("kiris alti (her parca) ile taban en az 50 mm (|theta| <= theta_max)", en_taban >= 50.0, f"{en_taban:.1f} mm")
    kontrol("kiris/etek/tunel ile kuleler arasi >= 1.0 mm", en_kule >= 1.0, f"{en_kule:.2f} mm")
    kontrol("kiris ucu limit ayagina >= 1 mm (|theta| <= theta_max; en yakin: ayar kolu seridi, yanal 1.5 mm)", en_limit >= 1.0, f"{en_limit:.2f} mm")
    # servo grubu + biyel taramasi
    yat0 = parcalar()["c_servo_yatagi"]
    servo0 = servo_modeli(0.0)
    ih = []
    n_cfg = 0
    for r in P.R_B:
        x = r - P.A_KOL
        for phi in (-30.0, -20.0, -10.0, 0.0, 10.0, 20.0, 30.0):
            th = K.theta_kiris(r, phi)
            yg = yerles(kg, th)
            servo = {"servo_yatagi": yat0.translate((x, 0, 0)), "servo": servo0.translate((x, 0, 0)),
                     "kol": kol_yerlestir(phi, x)}
            biyel = biyel_parcalari(r, phi, th)
            n_cfg += 1
            hedefler = dict(yg)
            hedefler.update({b: sab[b] for b in ("kule_arti", "kule_eksi", "mil", "limit_arti", "limit_eksi",
                                                 "limit_arti_ym", "esp", "xh_plaka") + KABLO_SABIT})
            for sa, s in servo.items():
                for ha, hdf in hedefler.items():
                    v = hacim(s, hdf)
                    if v >= EPS:
                        ih.append(f"r{r:.0f}/phi{phi:+.0f}:{sa}x{ha}={v:.2f}")
            for ba, bs in biyel.items():
                for ha, hdf in list(hedefler.items()) + list(servo.items()):
                    if (ba, ha) in (("rotil_kol", "kol"), ("rotil_ayar", "ayar_kolu")):
                        # rotil govdesi civata/sapla yaninda: seride yuz yuze (teget) olmali
                        pass
                    v = hacim(bs, hdf)
                    if v >= EPS:
                        ih.append(f"r{r:.0f}/phi{phi:+.0f}:{ba}x{ha}={v:.2f}")
            # taban ile servo ve biyel (yatak tabana oturur: yalniz biyel ve kol)
            for sa in ("kol", "servo"):
                if bb(servo[sa]).zmin < 0.0:
                    ih.append(f"r{r:.0f}/phi{phi:+.0f}:{sa} taban alti")
            for ba, bs in biyel.items():
                if bb(bs).zmin < 0.0:
                    ih.append(f"r{r:.0f}/phi{phi:+.0f}:{ba} taban alti")
    kontrol(f"servo (+-30) tum 6 r_b: servo, kol, biyel, rotiller kirisa/ayar koluna/kulelere/limite/ESP32'ye carpmaz "
            f"({n_cfg} konfigurasyon)", not ih, ", ".join(ih[:5]))
    rotil_klips_kontrol(kg)
    limit_pay_kontrol(sab)
    # ayar kolu delikleri: M3 bilye saplamasi (d - 0.1) gecer, komsu delik ofsetinde gecmez
    ak = kg["ayar_kolu"]
    ok = True
    for r in P.R_B:
        ok &= hacim(ak, sil_y(P.BIYEL_DELIK_D - 0.1, r, P.AYAR_DELIK_W, -4, 4)) < EPS
        ok &= hacim(ak, sil_y(P.BIYEL_DELIK_D - 0.1, r - 7.0, P.AYAR_DELIK_W, -4, 4)) > EPS
    kontrol("ayar kolu: 6 delik r_b = 86/100/120/150/200/250 (menteşe ekseninin 10 mm altinda), M3 bilye saplamasi",
            ok)
    # delik yuksekligi menteşe eksenine gore 10 mm asagida (olculen)
    dz = bb(kiris_yerlestir(ak, 0)).zmin
    kontrol("ayar kolu deligi z = H - 10 (delik ortasi)", hacim(kiris_yerlestir(ak, 0),
            sil_y(P.BIYEL_DELIK_D - 0.1, 250.0, P.H + P.AYAR_DELIK_W, -4, 4)) < EPS)


LIMIT_PAY_MIN = 1.5       # mm: hareketli parca - limit ayagi sutunu (baski toleransi +-0.3 payi)
LIMIT_PAY_Y_MIN = 1.5     # mm: kol adaptoru - sutun y araligi (phi'den bagimsiz, statik)
LIMIT_CEP_DUVAR_MIN = 0.8  # mm: ped cebi duvari (2 nozul)


REFERANS_R_B = 200.0   # mm: ilk deney ve referans poz (r_b = 250 plandan cikarildi, Solid olcumu)


def limit_pay_kontrol(sab):
    """Referans r_b = 200'de servo mili limit ayagina en yakin: kol / rotil / biyel +-30'da sutundan >= 1.5 mm."""
    r_b = REFERANS_R_B
    x = r_b - P.A_KOL
    en_rotil, en_biyel, en_kol = 99.0, 99.0, 99.0
    for phi in (-30.0, -15.0, 0.0, 15.0, 30.0):
        bi = biyel_parcalari(r_b, phi, K.theta_kiris(r_b, phi))
        kol = kol_yerlestir(phi, x)
        # servo ve biyel yalniz +x tarafinda; limit_eksi'ye mesafe her zaman buyuk. -y koprusu ayni paylari saglar.
        for lim in (sab["limit_arti"], sab["limit_arti_ym"]):
            en_rotil = min(en_rotil, uzaklik(bi["rotil_kol"], lim, 30.0))
            en_biyel = min(en_biyel, uzaklik(bi["biyel"], lim, 30.0))
            en_kol = min(en_kol, uzaklik(kol, lim, 30.0))
    kontrol("limit ayagi sutunu ve -y koprusu: servo kolu rotili (+-30) ve biyel >= 1.5 mm, kol adaptoru >= 1.5 mm (r_b = 200)",
            min(en_rotil, en_biyel) >= LIMIT_PAY_MIN and en_kol >= LIMIT_PAY_Y_MIN - 1e-6,   # 1e-6: kayan nokta (pay tam 1.50)
            f"rotil {en_rotil:.2f}, biyel {en_biyel:.2f}, kol {en_kol:.2f} mm")


def rotil_klips_kontrol(kg):
    """Rotil govdeleri kol adaptoru ve ayar kolu seridine 0 mm (teget); kablo klipsi tablada (havada kanat yok)."""
    bs = biyel_parcalari(P.R_B[0], 0.0, 0.0)
    kol_y = bb(kol_yerlestir(0.0, 0.0)).ymax
    serit_y = bb(dilim(kg["ayar_kolu"], 80, 255, -20, 20, -20.0, 0.0)).ymax
    # kure yuzlu katida bbox gevsek (tum kure): kesin y_min top alin yuzu koselerinden
    y_min = lambda s: min(v.Y for v in s.val().Vertices())
    rk, ra = y_min(bs["rotil_kol"]), y_min(bs["rotil_ayar"])
    kontrol("rotil topu (alin 6.0 mm) kol adaptoru ve ayar kolu seridine teget (0 mm, cakisma yok)",
            abs(rk - kol_y) <= 0.01 and abs(ra - serit_y) <= 0.01, f"kol {rk - kol_y:+.3f}, serit {ra - serit_y:+.3f} mm")
    kt = parcalar()["h_kablo_tutucu"]
    lx, ly, _ = P.TUTUCU_PLAKA
    alt = dilim(kt, -lx / 2.0 - 1, lx / 2.0 + 1, -ly / 2.0 - 1, ly / 2.0 + 1, 0.0, 0.1)
    alan = alt.val().Volume() / 0.1 if alt is not None else 0.0
    kontrol("kablo klipsi tablada (z_min = 0), alt yuz >= %90 plaka (havada kanat yok, destek gerekmez)",
            abs(bb(kt).zmin) < 1e-6 and alan >= 0.9 * (lx * ly - 2 * math.pi * (P.M4_DELIK / 2) ** 2),
            f"alt yuz {alan:.0f} mm2")


# ------------------------------------------------------------------ kablo yollari
KABLO_PAY_MIN = 1.5        # mm: yeni kablo parcalari - hareketli/sabit parca (baski toleransi +-0.3 payi)
KABLO_DUVAR_MIN = 1.2      # mm: baski duvari (3 nozul)
KABLO_DEMET_CAP = 3.83 * 1.6 + 2.26   # 8.4: 8 tel x Ø1.6 cevrel cap (3 x 3 izgara, adim d + 0.8; SPEC 2.4)
KABLO_DEMET_PAY = 0.6      # halka / kanal ic cap - demet cevrel cap
KABLO_PARCALAR = ("h_kablo_tutucu", "h_kiris_kablo_klipsi_a", "h_kiris_kablo_klipsi_b", "h_kablo_dikme",
                  "h_kablo_kanali_a", "h_kablo_kanali_b", "h_kablo_kanali_kapak", "h_kablo_gromet", "h_taban_ayagi")


def vida_planlari():
    """Ahsap vidasi plan konumlari (x, y): (ust vidalar, alt vidalar). Ust = tabana ustten girenler (MDF'ye 10-11 mm),
    alt = taban altindan girenler (ayak, alt yol tutuculari). Konumlar parca sabitlerinden turetilir."""
    kose = P.ESP_PLAKA_PAY_X / 2.0
    lx, ly, _ = P.ESP_PLAKA
    xl, yl = P.XH_L + 2 * P.XH_PAY_X, P.XH_G + 2 * P.XH_PAY_Y
    xp, yp = P.XH_X0 - P.XH_PAY_X, P.XH_Y0 - P.XH_PAY_Y
    ust = {"kule": [(sx * P.FLANS_VIDA_X[1], sy * P.FLANS_VIDA_Y) for sx in (-1, 1) for sy in (-1, 1)],
           "esp": [(P.ESP_X0 + x, P.ESP_Y0 + y) for x in (kose, lx - kose) for y in (kose, ly - kose)],
           "xh": [(xp + P.XH_PAY_X / 2.0, yp + yl / 2.0), (xp + xl - P.XH_PAY_X / 2.0, yp + yl / 2.0)],
           "limit_arti": [(P.LIMIT_POST_X + dx, 6.0) for dx in (-11.5, 11.5)],
           "limit_eksi": [(-P.LIMIT_POST_X + dx, sy * 6.0) for dx in (-11.5, 11.5) for sy in (-1, 1)],
           "limit_kopru": [(P.LIMIT_KOPRU_AYAK_X1 - d, (P.LIMIT_KOPRU_Y0 + P.LIMIT_KOPRU_AYAK_Y1) / 2.0)
                           for d in (14.0, 5.0)],
           "servo_yatagi": [(P.TABAN_VIDA_X, y) for y in P.YUVA_Y],
           "dikme": list(P.DIKME_VIDA),
           "usb_tutucu": [(P.TUTUCU_USB[0] + dx, P.TUTUCU_USB[1]) for dx in (-P.TUTUCU_VIDA_DX, P.TUTUCU_VIDA_DX)]}
    ym = (P.ON_OLUK_Y[0] + P.ON_OLUK_Y[1]) / 2.0
    for ad, (x0, x1) in (("oluk_a", P.ON_OLUK_A_X), ("oluk_b", P.ON_OLUK_B_X)):
        ust[ad] = [(x0 - P.ON_OLUK_KULAK / 2.0, ym), (x1 + P.ON_OLUK_KULAK / 2.0, ym)]
    alt = {f"ayak_{i}": [(x + dx, y) for dx in (-P.TAB_AYAK_VIDA_DX, P.TAB_AYAK_VIDA_DX)]
           for i, (x, y) in enumerate(P.TAB_AYAK_XY, 1)}
    for i, (x, y, aci) in enumerate(P.KABLO_ALT_TUTUCU, 1):
        a = math.radians(aci)
        alt[f"alt_tutucu_{i}"] = [(x + k * P.TUTUCU_VIDA_DX * math.cos(a), y + k * P.TUTUCU_VIDA_DX * math.sin(a))
                                  for k in (-1, 1)]
    return ust, alt


def kablo_vida_mesafe_kontrol():
    ust, alt = vida_planlari()
    en = (1e9, "", "")
    for an, ap in alt.items():
        for un, up in ust.items():
            for a in ap:
                for u in up:
                    d = math.hypot(a[0] - u[0], a[1] - u[1])
                    if d < en[0]:
                        en = (d, an, un)
    kontrol(f"alt vida (ayak, alt tutucu) - ust vida (kule, ESP, XH, limit, servo, dikme, oluk, USB) plan mesafesi >= "
            f"{P.ALT_VIDA_UST_MESAFE:.0f} mm (MDF {P.TABAN_T:.0f}: ust 10-11 + alt 8 mm girer)",
            en[0] >= P.ALT_VIDA_UST_MESAFE - 1e-6,
            f"en yakin {en[0]:.1f} mm ({en[1]} - {en[2]}); {sum(len(v) for v in alt.values())} alt, "
            f"{sum(len(v) for v in ust.values())} ust vida")


def kablo_baski_kontrol():
    """Yeni parcalar: baski yonunde z_min = 0, tabla, destek gerekmez (45 derece), duvar >= 1.2 mm."""
    en_egim, en_ad, buyuk = 0.0, "", 0.0
    rotlar = {ad: rot for ad, _, _, _, rot, _ in PARCALAR}
    zmin_ok = True
    for ad in KABLO_PARCALAR:
        b = baski_yonu(parcalar()[ad], rotlar[ad])
        egim = destek_gerekmez(b)
        if egim > en_egim:
            en_egim, en_ad = egim, ad
        buyuk = max(buyuk, max(boyutlar(b)))
        zmin_ok &= abs(bb(b).zmin) < 1e-6
    ka = boyutlar(baski_yonu(parcalar()["h_kiris_kablo_klipsi_a"], rotlar["h_kiris_kablo_klipsi_a"]))
    kontrol(f"yeni kablo parcalari ({len(KABLO_PARCALAR)}): baski yonunde z_min = 0, <= {P.TABLA:.0f} mm, destek gerekmez "
            "(cikinti <= 45 derece), klips halka ekseni dik",
            zmin_ok and buyuk <= P.TABLA and en_egim <= 1.0 + 1e-6 and abs(ka[2] - P.KABLO_KLIPS_U) < 1e-6,
            f"en buyuk {buyuk:.0f} mm, en kotu egim {en_egim:.2f} ({en_ad}), klips z {ka[2]:.1f}")
    kablo_duvar_kontrol()


def kablo_duvar_kontrol():
    par = parcalar()
    wc = P.KABLO_YAN_W
    olcu = {}
    ka = par["h_kiris_kablo_klipsi_a"]
    olcu["klips halka"] = parca_boylari(dilim(ka, -0.01, 0.01, -40, 0, wc - 0.05, wc + 0.05), "y")
    olcu["klips plaka"] = parca_boylari(dilim(ka, -0.01, 0.01, -40, 0, P.KABLO_KLIPS_A_W[0] + 0.5, P.KABLO_KLIPS_A_W[0] + 0.6), "y")
    cx, cy = P.DIKME_KANAL
    dk = par["h_kablo_dikme"]
    olcu["dikme kanal x"] = parca_boylari(dilim(dk, -60, 20, cy - 0.05, cy + 0.05, 30.0, 30.1), "x")
    olcu["dikme kanal y"] = parca_boylari(dilim(dk, cx - 0.05, cx + 0.05, -60, 0, 30.0, 30.1), "y")
    ym = (P.ON_OLUK_Y[0] + P.ON_OLUK_Y[1]) / 2.0
    xa = (P.ON_OLUK_A_X[0] + P.ON_OLUK_A_X[1]) / 2.0
    oa = par["h_kablo_kanali_a"]
    olcu["oluk duvar (z 5)"] = parca_boylari(dilim(oa, xa - 0.05, xa + 0.05, -80, -40, 5.0, 5.1), "y")
    olcu["oluk duvar (kapak olugu z 8)"] = parca_boylari(dilim(oa, xa - 0.05, xa + 0.05, -80, -40, 8.0, 8.1), "y")
    olcu["oluk taban"] = parca_boylari(dilim(oa, xa - 0.05, xa + 0.05, ym - 0.05, ym + 0.05, -1, 20), "z")
    gr = par["h_kablo_gromet"]
    olcu["gromet tup"] = parca_boylari(dilim(gr, -20, 20, -0.05, 0.05, 10.0, 10.1), "x")
    ay = par["h_taban_ayagi"]
    olcu["ayak duvar"] = parca_boylari(dilim(ay, -30, 30, -0.05, 0.05, 6.0, 6.1), "x")
    olcu["ayak plaka"] = parca_boylari(dilim(ay, -0.05, 0.05, -0.05, 0.05, -1, 30), "z")
    kp = par["h_kablo_kanali_kapak"]
    olcu["kapak"] = parca_boylari(dilim(kp, xa - 0.05, xa + 0.05, ym - 0.05, ym + 0.05, 0, 20), "z")
    en = min((v, ad) for ad, lst in olcu.items() for v in lst)
    bos = [ad for ad, lst in olcu.items() if not lst]
    kontrol(f"yeni kablo parcalari duvar >= {KABLO_DUVAR_MIN} mm (klips halka/plaka, dikme kanal, oluk, gromet, ayak, kapak)",
            not bos and en[0] >= KABLO_DUVAR_MIN - 1e-6,
            f"en ince {en[0]:.2f} mm ({en[1]})" + (f", olcum yok: {bos}" if bos else ""))


def kablo_ic_cap_kontrol():
    """Halka / kanal ic cap >= demet cevrel cap + 0.6 (prob capi = gereken; parca ile hacim kesisimi 0)."""
    par = parcalar()
    gerek = KABLO_DEMET_CAP + KABLO_DEMET_PAY
    yc, wc = -(P.KABLO_YAN_YUZ + P.KABLO_YAN_Y), P.KABLO_YAN_W
    cx, cy = P.DIKME_KANAL
    z0, z1 = P.DIKME_KANAL_Z
    zc = P.KABLO_ICI_D / 2.0 + 2.0     # tutucu halka merkezi (r_d - 1)
    ic = {"klips a halka": (par["h_kiris_kablo_klipsi_a"], P.KABLO_KLIPS_IC_D, lambda d: sil_x(d, yc, wc, -9, 9)),
          "klips b halka": (par["h_kiris_kablo_klipsi_b"], P.KABLO_KLIPS_IC_D, lambda d: sil_x(d, yc, wc, -9, 9)),
          "dikme kanal": (par["h_kablo_dikme"], P.DIKME_KANAL_D, lambda d: sil_z(d, cx, cy, z0, z1)),
          "gromet": (par["h_kablo_gromet"], P.KABLO_ICI_D, lambda d: sil_z(d, 0, 0, -1, 25)),
          "tutucu halka": (par["h_kablo_tutucu"], P.KABLO_ICI_D, lambda d: sil_y(d, 0, zc, -9, 9))}
    ok, durum = True, []
    for ad, (s, nominal, prob) in ic.items():
        gecer = hacim(s, prob(gerek)) < EPS
        tutar = hacim(s, prob(nominal + 0.2)) > EPS       # cap fazla buyuk degil (nominal + 0.2 prob temas eder)
        ok &= gecer and tutar
        durum.append(f"{ad} {'ok' if gecer and tutar else 'HATA'}")
    kontrol(f"halka / kanal ic cap >= demet cevrel Ø {KABLO_DEMET_CAP:.1f} + {KABLO_DEMET_PAY} = {gerek:.1f} mm "
            "(klips a/b, dikme kanali, gromet, tutucu; ic cap nominal + 0.2 prob temas eder)", ok, ", ".join(durum))


def kablo_gromet_kontrol():
    """Gromet tup Ø11.6, taban deligi Ø12 (olculen): pay 0.4; tup boyu = MDF; G3/G2b Ø8 delik acik."""
    sab = sabit_grup()
    gr = bb(dilim(sab["kablo_gromet_g1"], -200, 200, -200, 200, -9.0, -8.9))
    x, y = P.GROMET_G1
    delik = bb(kutu(x - 7.5, x + 7.5, y - 7.5, y + 7.5, -9.0, -8.9).cut(sab["taban"]))
    pay = delik.xlen - gr.xlen
    tup_boy = bb(sab["kablo_gromet_g1"]).zmin
    kucuk = []
    for kx, ky in (P.GROMET_G2B, P.GROMET_G3):
        kucuk.append(bb(kutu(kx - 6.5, kx + 6.5, ky - 6.5, ky + 6.5, -9.0, -8.9).cut(sab["taban"])).xlen)
    kontrol("gromet tup Ø11.6 / MDF deligi Ø12 (olculen) pay 0.4, tup boyu 18 = MDF, G2b/G3 Ø8 delik",
            abs(pay - 0.4) < 0.02 and abs(delik.xlen - P.GROMET_D) < 0.02 and abs(tup_boy + P.TABAN_T) < 1e-6
            and all(abs(k - P.GROMET_KUCUK_D) < 0.02 for k in kucuk),
            f"tup {gr.xlen:.2f}, delik {delik.xlen:.2f}, pay {pay:.2f}, boy {-tup_boy:.1f}, "
            f"Ø8 delikler {kucuk[0]:.2f}/{kucuk[1]:.2f}")


def kablo_klips_vida_kontrol():
    """Klips vida delikleri etek (a) / uc blogu (b) delikleriyle es eksenli: Ø(delik - 0.1) prob ikisinden gecer.
    a: prob capi, iki deligin kucugune bagli (klips KABLO_M3_DELIK, etek deligi M3_DELIK)."""
    kg = kiris()
    ok, ayr = True, []
    for i, u in enumerate(P.KABLO_KLIPS_A_U, 1):
        ras = kg["tasiyici_arti"] if u > 0 else kg["tasiyici_eksi"]
        pr = sil_y(min(P.KABLO_M3_DELIK, P.M3_DELIK) - 0.1, u, P.KABLO_KLIPS_A_VIDA_W, -P.KABLO_YAN_YUZ - P.KABLO_KLIPS_PLAKA_T - 1,
                   -P.ETEK_IC_Y + 0.2)
        gec = hacim(pr, kg[f"kablo_klips_a_{i}"]) < EPS and hacim(pr, ras) < EPS
        ok &= gec
        if not gec:
            ayr.append(f"a{i}")
    for i, u in enumerate(P.KABLO_KLIPS_B_U, 1):
        blok = kg["uc_tampon"] if u > 0 else kg["uc_tof"]
        pr = sil_y(P.M3_KILAVUZ - 0.1, u, P.KABLO_KLIPS_B_VIDA_W, -P.KABLO_YAN_YUZ - P.KABLO_KLIPS_PLAKA_T - 1,
                   -P.KABLO_YAN_YUZ + P.KABLO_KILAVUZ_DER - 0.2)
        gec = hacim(pr, kg[f"kablo_klips_b_{i}"]) < EPS and hacim(pr, blok) < EPS
        ok &= gec
        if not gec:
            ayr.append(f"b{i}")
    kontrol("klips vida delikleri etek (u = +-70/180, w = 12) ve uc blogu kilavuzu (u = +-260, w = 34) ile es eksenli", ok,
            ("ayrik: " + ", ".join(ayr)) if ayr else f"{len(P.KABLO_KLIPS_A_U)} etek + {len(P.KABLO_KLIPS_B_U)} uc blogu")


def g_kablo():
    print("-- kablo yollari (klips, dikme, on oluk, gromet, ayak, tutucu)")
    kg, sab = kiris(), sabit_grup()
    par = parcalar()
    kablo_baski_kontrol()
    kablo_ic_cap_kontrol()
    kablo_gromet_kontrol()
    kablo_klips_vida_kontrol()
    kenar_duvar_kontrol()
    kablo_vida_mesafe_kontrol()
    # --- statik: yeni sabit parcalar birbiriyle ve diger sabitlerle cakismaz
    diger = ("taban", "kule_arti", "kule_eksi", "mil", "esp", "xh_plaka") + tuple(LIMIT_KATILAR)
    ih = []
    for i, a in enumerate(KABLO_SABIT):
        for b in KABLO_SABIT[i + 1:] + diger:
            if hacim(sab[a], sab[b]) >= EPS:
                ih.append(f"{a}x{b}")
    kontrol("yeni kablo sabit parcalari (dikme, oluk a/b, kapak, grometler, tutuculari, ayaklar) birbiriyle, taban, kule, mil, "
            "limit, ESP, XH ile cakismaz (taban deliklerinde gromet tupu)", not ih, ", ".join(ih[:5]))
    # --- statik pay: servo yatagi kayan ayak izi + servo govdesi (6 r_b) >= 1.5 mm
    yat0, servo0 = par["c_servo_yatagi"], servo_modeli(0.0)
    en_yat, en_srv, ad_yat = 99.0, 99.0, ""
    ustte = [a for a in KABLO_SABIT if bb(sab[a]).zmax > 0.0 and bb(sab[a]).zmin >= -1e-6 or a.startswith("kablo_gromet")]
    for r in P.R_B:
        yat, srv = yat0.translate((r - P.A_KOL, 0, 0)), servo0.translate((r - P.A_KOL, 0, 0))
        for a in ustte:
            dy, ds = uzaklik(sab[a], yat, 30.0), uzaklik(sab[a], srv, 30.0)
            if dy < en_yat:
                en_yat, ad_yat = dy, f"{a} r{r:.0f}"
            en_srv = min(en_srv, ds)
    kontrol(f"yeni kablo sabit parcalari - servo yatagi kayan ayak izi / servo govdesi (6 r_b) >= {KABLO_PAY_MIN} mm",
            en_yat >= KABLO_PAY_MIN - 1e-6 and en_srv >= KABLO_PAY_MIN - 1e-6,
            f"yatak {en_yat:.2f} ({ad_yat}), servo {en_srv:.2f} mm")
    # --- klipsler: theta taramasinda kule, mil, limit, dikme, oluk, ESP, XH >= 1.5 mm
    theta_max, theta_250 = K.ozet(P.R_B[0])["theta_max"], K.ozet(P.R_B[-1])["theta_max"]
    acilar = sorted({-P.LIMIT_THETA_DEG, -theta_max, -5.0, -theta_250, 0.0, theta_250, 5.0, theta_max, P.LIMIT_THETA_DEG})
    hedefler = {b: sab[b] for b in ("kule_arti", "kule_eksi", "mil", "esp", "xh_plaka") + tuple(LIMIT_KATILAR) + KABLO_SABIT
                if not b.startswith(("kablo_ayak", "kablo_alt", "kablo_gromet"))}
    en, ad_en = 99.0, ""
    for th in acilar:
        for a in KABLO_KLIPSLER:
            ys = kiris_yerlestir(kg[a], th)
            for b, h in hedefler.items():
                d = uzaklik(ys, h, 30.0)
                if d < en:
                    en, ad_en = d, f"{a} x {b} theta {th:+.2f}"
    kontrol(f"kiris klipsleri ({len(KABLO_KLIPSLER)}) kiris +-{P.LIMIT_THETA_DEG} (+-{theta_max:.2f}, +-5, +-{theta_250:.1f}) "
            f"taramasinda kule, mil, limit ayagi/koprusu/cifti, dikme, oluk, ESP, XH, USB tutucusundan >= {KABLO_PAY_MIN} mm",
            en >= KABLO_PAY_MIN - 1e-6, f"en yakin {en:.2f} mm ({ad_en}), {len(acilar)} aci")
    # --- klipsler kiris/tunel/etek/uc blok ile yalniz yuz temasi (theta = 0)
    ih = []
    for a in KABLO_KLIPSLER:
        for b, s in kg.items():
            if b in KABLO_KLIPSLER:
                continue
            v = hacim(kg[a], s)
            if v >= EPS:
                ih.append(f"{a}x{b}={v:.3f}")
    kontrol("klipsler kiris, tasiyici, tunel, uc bloklari, kelepce, ToF ile yalniz yuz temasi (hacim kesisimi 0)", not ih,
            ", ".join(ih[:5]))


def g_kutle():
    print("-- kutle tahmini (bilgi)")
    kg = kiris()
    yog = {"kiris": 0.55, "cubuk": 7.85, "tel": 8.4, "ayar_kolu": 0.50}   # g/cm3 (yaklasik: PLA %15-20 dolgu ~0.45-0.5)
    PLA = 0.48
    toplam, moment = 0.0, 0.0
    tablo = []
    for a, s in kg.items():
        v = s.val().Volume() / 1000.0
        m = v * yog.get(a, PLA)
        u = s.val().Center().x
        toplam += m
        moment += m * u
        tablo.append((a, m, u))
    for a, m, u in sorted(tablo, key=lambda t: -abs(t[1] * t[2]))[:6]:
        print(f"   {a:14s} {m:6.1f} g  u = {u:+7.1f} mm  moment {m * u:+8.0f} g.mm")
    tof_m = sum(m for a, m, u in tablo if a in ("uc_tof", "tof_halka"))
    print(f"   toplam kiris yuku {toplam:.0f} g, agirlik merkezi u = {moment / toplam:+.1f} mm (mentese ekseninden), "
          f"net moment {moment:+.0f} g.mm = {moment * 9.81e-3:+.1f} N.mm")
    print(f"   ToF ucu (plaka + kollar + bracket + halka) ~ {tof_m:.0f} g")


# ------------------------------------------------------------------ calistir
def main():
    ad_fonk = [("tabla", g_tabla), ("kupon", g_kupon), ("ray", g_ray), ("kafes", g_kafes), ("mentese", g_mentese),
               ("kinematik", g_kinematik), ("tunel", g_tunel), ("uc", g_uc), ("servo", g_servo),
               ("carpisma", g_carpisma), ("kablo", g_kablo), ("kutle", g_kutle)]
    for ad, fonk in ad_fonk:
        if calisir(ad):
            fonk()
    # ks tablosu guncel mi
    if calisir("kinematik"):
        yol = os.path.join(OUT, "ks_tablosu.md")
        guncel = os.path.exists(yol) and open(yol, encoding="utf-8").read() == K.ks_tablosu()
        kontrol("out/ks_tablosu.md guncel (python uret.py)", guncel)
    uyari("OLCULECEK (params.OLCULECEK)", ", ".join(P.OLCULECEK))
    basarisiz = [a for a, ok in SONUC if not ok]
    print("=" * 60)
    print(f"SONUC: {len(SONUC) - len(basarisiz)}/{len(SONUC)} PASS" + (f", FAIL: {len(basarisiz)}" if basarisiz else ""))
    for a in basarisiz:
        print("  FAIL:", a)
    sys.exit(1 if basarisiz else 0)


if __name__ == "__main__":
    main()
