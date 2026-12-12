# M3 rotil islevsel modeli (python rotil_uret.py)

Montajda kullanilan uretim: **baski** (params.ROTIL_URETIM). Satin: Robiz "Metal M3 Baglanti Parcasi" (tedarik.md 2.4; kaynakta boy 19.5, genislik 6, delik 3, ~20 derece; gerisi MODEL DEGERI). Baski: P1S + ABS yerinde baski (bambu_ayar/p1s_abs.json, kupon: delik 0.1-0.2 kucuk).

Yerel cerceve: orijin top merkezi (mafsal pimi), pim +Y, saft +X. Montajda y = BIYEL_Y.

| olcu | satin | baski |
|---|---|---|
| boy | 19.5 | 19.5 |
| delik_d | 3 | 3.3 |
| gov_d | 8.6 | 10.4 |
| gov_t | 4.4 | 4.6 |
| kure_d | 6.6 | 7 |
| bosluk | 0.05 | 0.4 |
| gobek_d | 4 | 5 |
| agiz_pah | 0.5 | 0.2 |
| kafa_pah | 0.4 | 0.4 |
| delik_pah | 0.2 | 0.2 |
| uc_pah | 0.3 | 0.3 |
| boyun_r | 1 | 1 |
| sap_d | 5.5 | 6 |
| dis_d | 3 | 2.6 |
| dis_derin | 8 | 8 |
| dis_pah | 0.3 | 0.3 |
| ped_t | 0 | 0.56 |
| ped_bosluk | 0 | 0.14 |
| ped_ic_pay | 0 | 0.6 |
| top_b | 6 | 6 |
| a (mafsal - saft agzi) | 15.2 (model; olculur) | 14.3 |
| bogaz r / kure r | 2.746 / 3.3 | 3.232 / 3.5 |
| biyel cubugu L = 70 - 2a + 2e (e = 6) | (a olculunce) | 53.4 |

## Baski (P1S, ABS)

- Dosya: `out/rotil/baski/05_Rotil_ABS_P1S.3mf` (3 adet, P1S + Generic ABS profili).
- Yon: pim ekseni dikey, top alt alni + ped tablada; govde 0.26 mm hava ile ped ustunde.
- Katman 0.12 (ilk 0.2), 4 duvar, %100 dolgu, brim 3 mm, **destek KAPALI** (destek yuva boslugunu kaynatir).
- Baskidan sonra: pedi kir, topa M3 civata takip her yone birkac tur cevirerek serbest birak; DIN 975 cubugu Ø2.6 deliğe vidalayarak dis ac, kontra somunla kilitle.

## Salinim (ilk temas, derece)

| durum | aci |
|---|---|
| [satin] govde-top, saft ekseni (X) | 18.4 |
| [satin] govde-pul, saft ekseni (X) | 12.6 |
| [satin] govde-top, saft dik (Z) | 18.4 |
| [satin] govde-pul, saft dik (Z) | 12.1 |
| [satin] montaj: kol, saft ekseni (X), + | 12.7 |
| [satin] montaj: kol, saft ekseni (X), - | 12.7 |
| [satin] montaj: kol, saft dik (Z), + | 12.7 |
| [satin] montaj: kol, saft dik (Z), - | 7.3 |
| [satin] montaj: ayar_kolu, saft ekseni (X), + | 12.7 |
| [satin] montaj: ayar_kolu, saft ekseni (X), - | 12.7 |
| [satin] montaj: ayar_kolu, saft dik (Z), + | 12.7 |
| [satin] montaj: ayar_kolu, saft dik (Z), - | 6.0 |
| [baski] govde-top, saft ekseni (X) | 16.1 |
| [baski] govde-pul, saft ekseni (X) | 10.7 |
| [baski] govde-top, saft dik (Z) | 16.1 |
| [baski] govde-pul, saft dik (Z) | 10.7 |
| [baski] montaj: kol, saft ekseni (X), + | 8.7 |
| [baski] montaj: kol, saft ekseni (X), - | 8.7 |
| [baski] montaj: kol, saft dik (Z), + | 8.7 |
| [baski] montaj: kol, saft dik (Z), - | 6.4 |
| [baski] montaj: ayar_kolu, saft ekseni (X), + | 8.7 |
| [baski] montaj: ayar_kolu, saft ekseni (X), - | 8.7 |
| [baski] montaj: ayar_kolu, saft dik (Z), + | 8.7 |
| [baski] montaj: ayar_kolu, saft dik (Z), - | 5.2 |

## Dogrulama: 30/30 PASS

- PASS [satin] topoloji: govde isValid() ve tekil kati [1 solid, 294.87 mm3]
- PASS [satin] topoloji: top isValid() ve tekil kati [1 solid, 108.35 mm3]
- PASS [satin] olcu: toplam boy 19.5 (kafa x = -4.3 .. saft ucu x = 15.2) [19.500 mm]
- PASS [satin] olcu: top alin yuzleri arasi 6.0 mm (montaj arayuzu)
- PASS [satin] olcu: govde kalinligi 4.4 (top alnindan 0.80 geride)
- PASS [satin] olcu: mafsal deligi Ø3
- PASS [satin] olcu: saft deligi Ø3 derinlik 8
- PASS [satin] ic cakisma: govde x top = 0.0 mm3 (0 derece, iki eksen, iki yon) [0.000000 mm3]
- PASS [satin] ic cakisma: govde x top = 0.0 mm3 (10 derece, iki eksen, iki yon) [0.000000 mm3]
- PASS [satin] tutma: agiz bogazi < kure yaricapi (top cikmaz) [bogaz r 2.746 < kure r 3.300 (kavrama 0.554)]
- PASS [satin] bosluk: radyal BALL_CLEARANCE > 0, kafa eti >= 0.8 [bosluk 0.05, et 0.95 mm]
- PASS [satin] salinim (genel, top alnina DIN 125 pul): her yone >= 10 derece [govde-top, saft ekseni (X) 18.4, govde-pul, saft ekseni (X) 12.6, govde-top, saft dik (Z) 18.4, govde-pul, saft dik (Z) 12.1]
- PASS [satin] salinim (montajda, r_b = 200): kol / ayar kolu ile >= gerekli duzlem disi egim 4.3 derece (delik boslugu) [en kucuk 6.0 derece]
- PASS [baski] topoloji: govde isValid() ve tekil kati [1 solid, 377.09 mm3]
- PASS [baski] topoloji: top isValid() ve tekil kati [1 solid, 127.62 mm3]
- PASS [baski] olcu: toplam boy 19.5 (kafa x = -5.2 .. saft ucu x = 14.3) [19.500 mm]
- PASS [baski] olcu: top alin yuzleri arasi 6.0 mm (montaj arayuzu)
- PASS [baski] olcu: govde kalinligi 4.6 (top alnindan 0.70 geride)
- PASS [baski] olcu: mafsal deligi Ø3.3
- PASS [baski] olcu: saft deligi Ø2.6 derinlik 8
- PASS [baski] ic cakisma: govde x top = 0.0 mm3 (0 derece, iki eksen, iki yon) [0.000000 mm3]
- PASS [baski] ic cakisma: govde x top = 0.0 mm3 (10 derece, iki eksen, iki yon) [0.000000 mm3]
- PASS [baski] tutma: agiz bogazi < kure yaricapi (top cikmaz) [bogaz r 3.232 < kure r 3.500 (kavrama 0.268)]
- PASS [baski] bosluk: radyal BALL_CLEARANCE > 0, kafa eti >= 0.8 [bosluk 0.4, et 1.30 mm]
- PASS [baski] salinim (genel, top alnina DIN 125 pul): her yone >= 10 derece [govde-top, saft ekseni (X) 16.1, govde-pul, saft ekseni (X) 10.7, govde-top, saft dik (Z) 16.1, govde-pul, saft dik (Z) 10.7]
- PASS [baski] salinim (montajda, r_b = 200): kol / ayar kolu ile >= gerekli duzlem disi egim 4.3 derece (delik boslugu) [en kucuk 5.2 derece]
- PASS [baski] ped govdeye ped_bosluk, topa >= 0.5 mm uzak (kirilip atilir, yuvaya girmez) [govde 0.14, top 1.14 mm]
- PASS [baski] tabla: top alni ve ped z = 0, govde z = alin payi (havada, pedin ustunde) [govde z_min 0.70]
- PASS [baski] alt kure cikintisi <= 45 derece (gobek - kure birlesimi, destek yok)
- PASS [baski] kilavuz deligi cidari >= 2 hat (0.84 mm) [1.00 mm]

## Dosyalar

- `out/rotil/rotil_M3_satin.step`
- `out/rotil/rotil_M3_satin_govde.stl`
- `out/rotil/rotil_M3_satin_top.stl`
- `out/rotil/rotil_M3_satin_kesit.step`
- `out/rotil/rotil_M3.step`
- `out/rotil/rotil_M3_govde.stl`
- `out/rotil/rotil_M3_top.stl`
- `out/rotil/rotil_M3_kesit.step`
- `out/rotil/baski/rotil_M3_baski_ABS.stl`
- `out/rotil/baski/05_Rotil_ABS_P1S.3mf`
