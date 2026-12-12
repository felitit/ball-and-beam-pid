"""BASKI_TAKIP.xlsx şeması: sayfa adları, sütun başlıkları, kullanıcı girdi tanımları.

SayfaSpec: bir sayfanın ANAHTAR başlıkları (satırı tanıyan) ve GİRDİ başlıkları (kullanıcının yazdığı,
yenilemede korunan). Eşleştirme sütun sırasına değil BAŞLIĞA ve anahtar değerine göre yapılır.
"""

from dataclasses import dataclass

S_BASLA, S_OZET, S_SIRA, S_KAL, S_OLCUM = "BAŞLA", "Özet", "Baskı Sırası", "Kalibrasyon", "Ölçülen Değerler"
S_YENIDEN, S_REVIZE, S_MONTAJ, S_MDF = "Yeniden Bas", "Revize", "Montaj", "MDF Taban"
S_KATALOG, S_PARCA, S_ALIN, S_SORUN, S_ESKI = ("Parça Kataloğu", "Parça Takibi", "Alınacaklar", "Sorun Giderme",
                                               "Eski Girdiler")
S_ESKI_OLCU = "Ölçü Takibi"     # önceki sürümün sayfası (Kalibrasyon'a taşınır)
ESKI_SATIRLAR = "__eski_satirlar__"

DURUMLAR = "Bekliyor,Basılıyor,Basıldı,Hatalı"
ON_KOSUL = "Otomatik,Evet,Hayır,Gerekmez"
EVET_HAYIR = "Evet,Hayır"

SIRA_BASLIK = ["Sıra", "Durum", "Proje", "Plaka", "Parçalar", "Malzeme", "Süre (dk)", "Süre", "Gram",
               "Basmadan önce gerekenler", "Eksik ölçü (otomatik)", "Ön koşul tamam mı?", "Baskı durumu",
               "Başlangıç", "Bitiş", "Gerçek gram", "Not", "Basılabilir mi?", "Bastıktan sonra kontrol",
               "Anahtar", "Bekleyen sıra", "Basılabilir sıra"]
PARCA_BASLIK = ["Parça", "Plaka sırası", "Proje / plaka", "Adet", "Malzeme", "Ölçü şartı", "Basılan adet",
                "Yedek / yeniden basılan", "Not", "Toplam basılan", "Kalan", "Durum", "Yeniden bas?"]
KAL_BASLIK = ["Sabit (params.py)", "Grup", "Ne ölçülür / neyi kalibre eder", "Nasıl ölçülür (adım adım)",
              "Kabul / ret", "Kim ne yapar", "Etkilenen parçalar", "Ölçü sonrası ne yeniden basılır",
              "Şimdiki değer (params)", "Birim", "Ölçülen değer", "Birim / not", "Tarih", "Alındı mı?",
              "Sayı (otomatik)", "Aralık kontrolü", "Durum", "İşlendi (kayıt)", "İşlendi tarihi"]
PARCA_GIRDI = ("Yedek / yeniden basılan", "Not")
OLCUM_BASLIK = ["Sabit (params.py)", "Grup", "Ölçülen değer", "Tarih", "Şimdiki değer (params)", "Durum",
                "İşlendi (kayıt)"]
MONTAJ_BASLIK = ["Adım", "Aşama", "İş", "Parçalar", "Nereye / neyle birleşir", "Bağlantı elemanı (tür, boy, adet)",
                 "Alet", "Nasıl yapılır / dikkat", "Kabul / kontrol", "Test", "Parçalar hazır mı?", "Yapıldı mı?",
                 "Tarih", "Not"]
MDF_BASLIK = ["Kod", "Parça", "MDF x (sol-alt köşeden, mm)", "MDF y (sol-alt köşeden, mm)", "Taban çerçevesi x",
              "Taban çerçevesi y", "Vida", "Açıklama", "Delindi mi?", "Vidalandı mı?", "Not"]
ALIN_BASLIK = ["Kalem", "Spesifikasyon", "Nerede kullanılır", "Adet (docs/satin-alma)", "Adet (koddan, kullanım)",
               "Grup", "Kaynak / mağaza", "Açıklama", "Durum", "Not"]
KATALOG_BASLIK = ["Parça", "Ne işe yarar", "Adet", "Malzeme", "Baskı ayarı", "Baskı yönü", "Proje / plaka",
                  "Ölçü bekliyor mu?", "Bastıktan sonra kontrol", "STL", "3MF", "Montaj adımı", "Basılan", "Kalan",
                  "Durum", "Not"]
YENIDEN_BASLIK = ["Parça", "Neden (sabit)", "Yeni değer", "Tarih", "Commit", "Durum (Parça Takibi)"]
SORUN_BASLIK = ["Sorun", "Olası neden", "Ne yap", "geliştiriciye ne yaz"]
REVIZE_BASLIK = ["Adım", "Kim", "Ne yapılır"]


@dataclass(frozen=True)
class SayfaSpec:
    ad: str
    anahtar: tuple
    girdi: tuple
    eski_adlar: tuple = ()
    yeni_sema_basligi: str | None = None   # yalnız yeni şemada olan başlık; yoksa sayfa ESKİ şemadadır


SPECS = (
    SayfaSpec(S_SIRA, ("Proje", "Plaka"), ("Ön koşul tamam mı?", "Baskı durumu", "Başlangıç", "Bitiş",
                                           "Gerçek gram", "Not"), yeni_sema_basligi="Eksik ölçü (otomatik)"),
    SayfaSpec(S_PARCA, ("Parça", "Proje / plaka"), ("Yedek / yeniden basılan", "Not")),
    SayfaSpec(S_KAL, ("Sabit (params.py)",), ("Ölçülen değer", "Birim / not", "Tarih", "Alındı mı?"),
              (S_ESKI_OLCU,)),
    SayfaSpec(S_MONTAJ, ("Adım",), ("Yapıldı mı?", "Tarih", "Not")),
    SayfaSpec(S_MDF, ("Kod",), ("Delindi mi?", "Vidalandı mı?", "Not")),
    SayfaSpec(S_ALIN, ("Kalem",), ("Durum", "Not")),
    SayfaSpec(S_KATALOG, ("Parça",), ("Not",)),
)

# Üretici varsayılanı olan (kullanıcı girdisi sayılmayan) değerler: yenilemede taşınmaz.
VARSAYILAN_DEGERLER = {
    "Ön koşul tamam mı?": ("Otomatik",),
    "Baskı durumu": ("Bekliyor",),
    "Alındı mı?": ("Hayır",),
    "Delindi mi?": ("Hayır",),
    "Vidalandı mı?": ("Hayır",),
    "Yapıldı mı?": ("Hayır",),
}
# Önceki üretici şemasının varsayılanları (yalnız eski şemalı sayfalarda girdi sayılmaz). Yeni şemada
# "Hayır" (plakayı beklet) ve "Gerekmez" (zorla bas) kullanıcının bilinçli seçimidir.
ESKI_SEMA_VARSAYILAN = {"Ön koşul tamam mı?": ("Hayır", "Gerekmez")}
