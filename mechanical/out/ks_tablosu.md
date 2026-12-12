# Ayar kolu k_s tablosu (mekanik CAD, otomatik uretilir: `python uret.py`)

Gosterim model.md ile ayni: phi = servo acisi, theta = kiris acisi, k_s = theta / phi ~ a / r_b. Isaret: pozitif phi = kol ucu yukari, pozitif theta = kirisin +x ucu yukari. Biyel boyu sabit (L0 = 70.0 mm), servo ekseni x = r_b - a, z = 40 mm, kol theta = 0'da yatay, biyel dusey.

a = 30.0 mm (servo kolu), ayar deligi menteşe ekseninin 10.0 mm altinda, H = 120 mm. Kumpas: 'delik merkezi - mil deligi merkezi' kiris boyunca u = r_b, dusey fark 10 mm; dogrudan uzaklik = sqrt(r_b^2 + 10^2).

| r_b (mm) | delik-eksen uzakligi (mm) | servo ekseni x (mm) | a (mm) | k_s = a/r_b | k_s (LS, +-30 deg) | phi(+10 deg kiris) | phi(-10 deg kiris) | theta(phi=+30) | theta(phi=-30) |
|---|---|---|---|---|---|---|---|---|---|
| 86 | 86.58 | 56 | 30.0 | 0.3488 | 0.3393 | 30.52 deg (>30 sinir disi) | -29.51 deg | 9.85 deg | -10.15 deg |
| 100 | 100.50 | 70 | 30.0 | 0.3000 | 0.2916 | 36.34 deg (>30 sinir disi) | -34.94 deg (>30 sinir disi) | 8.48 deg | -8.70 deg |
| 120 | 120.42 | 90 | 30.0 | 0.2500 | 0.2429 | 46.00 deg (>30 sinir disi) | -43.20 deg (>30 sinir disi) | 7.08 deg | -7.23 deg |
| 150 | 150.33 | 120 | 30.0 | 0.2000 | 0.1942 | ulasilamaz | -57.20 deg (>30 sinir disi) | 5.67 deg | -5.77 deg |
| 200 | 200.25 | 170 | 30.0 | 0.1500 | 0.1457 | ulasilamaz | ulasilamaz | 4.26 deg | -4.32 deg |
| 250 | 250.20 | 220 | 30.0 | 0.1200 | 0.1165 | ulasilamaz | ulasilamaz | 3.41 deg | -3.46 deg |

Notlar: k_s (LS) = +-30 deg genelinde orijinden gecen en kucuk kareler egimi; kucuk sinyalde (phi ~ 0) k_s tam a/r_b'dir; kosinus ve delik ofseti nedeniyle +-30 deg uclarinda etkin k_s (sekant) 4.4-4.7 % dusuktur. Servo +-30 deg sinirinda +-10 deg kiris yalniz r_b = 86'da (neredeyse) ulasilir; diger deliklerde ulasilabilir kiris acisi theta(phi = +-30) sutunundadir (k_s ile orantili, ~30*k_s). Delik 10 mm asagida oldugu icin iki yon simetrik degildir (r_b = 86: +10 deg icin 30.52 deg).
