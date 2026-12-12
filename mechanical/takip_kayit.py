"""Olcu isleme kayitlari (git'te izlenir; BASKI_TAKIP.xlsx'e gomulur).

Bir olcu params.py'ye islendiginde (ya da "degisiklik gerekmedi" diye kapatildiginda) buraya
tek satir eklenir. BASKI_TAKIP.xlsx'teki "Kalibrasyon" Durum sutunu ve "Yeniden bas" listesi bu
sozlukten uretilir; olcu bekleyen plakalarin kilidi de buna bagli.

Anahtar: Kalibrasyon sayfasindaki "Sabit (params.py)" degeri.
Alanlar:
    deger       params.py'ye yazilan yeni deger (degisiklik yoksa None)
    tarih       "YYYY-AA-GG"
    commit      islemeyi iceren commit kimligi (kisa)
    yeniden_bas parca adlari (out/stl farkindan; bos = yeniden basilacak parca yok)
    not         kisa aciklama
"""

ISLENEN: dict = {}
