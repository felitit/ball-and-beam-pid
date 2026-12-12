"""BASKI_TAKIP.xlsx biçem yardımcıları (openpyxl): renkler, başlık, girdi sütunu, yazdırma ayarı.

Renk anlamı: koyu mavi = başlık, SARI = kullanıcının yazacağı hücre, yeşil = tamam, mavi = devam eden,
turuncu = dikkat, kırmızı = hata/ret, gri = bilgi (otomatik).
"""

from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

BASLIK_RENK, GIRDI_RENK = "1F3864", "FFF2CC"
YESIL, MAVI, TURUNCU, KIRMIZI, GRI = "C6EFCE", "DDEBF7", "FCE4D6", "FFC7CE", "F2F2F2"
BASLIK_DOLGU = PatternFill("solid", start_color=BASLIK_RENK, end_color=BASLIK_RENK)
GIRDI_DOLGU = PatternFill("solid", start_color=GIRDI_RENK, end_color=GIRDI_RENK)
GRI_DOLGU = PatternFill("solid", start_color=GRI, end_color=GRI)
BASLIK_YAZI = Font(bold=True, color="FFFFFF")
KALIN = Font(bold=True)
KENAR = Border(*(Side(style="thin", color="BFBFBF"),) * 4)
SARILI = Alignment(wrap_text=True, vertical="top")


def dolgu(renk: str) -> PatternFill:
    return PatternFill("solid", start_color=renk, end_color=renk)


def harf(basliklar, ad: str) -> str:
    """Başlığın sütun harfi (formüllerde sütun kaymasına karşı)."""
    return get_column_letter(list(basliklar).index(ad) + 1)


def baslik_yaz(ws, basliklar, genislikler, dondur: str = "B2") -> None:
    ws.append(list(basliklar))
    for i, g in enumerate(genislikler, 1):
        ws.column_dimensions[get_column_letter(i)].width = g
        c = ws.cell(row=1, column=i)
        c.fill, c.font, c.border = BASLIK_DOLGU, BASLIK_YAZI, KENAR
        c.alignment = Alignment(wrap_text=True, vertical="center")
    ws.row_dimensions[1].height = 34
    ws.freeze_panes = dondur


def girdi_sutun(ws, sutun_harf: str, son: int, liste: str | None = None, bicim: str | None = None) -> None:
    """Kullanıcı sütunu: SARI, sarılı; liste verilirse açılır liste (255 karakter altı)."""
    if liste:
        assert len(liste) < 250, "veri doğrulama listesi 255 karakteri geçemez"
        dv = DataValidation(type="list", formula1=f'"{liste}"', allow_blank=True)
        ws.add_data_validation(dv)
        dv.add(f"{sutun_harf}2:{sutun_harf}{son}")
    for r in range(2, son + 1):
        c = ws[f"{sutun_harf}{r}"]
        c.fill, c.alignment, c.border = GIRDI_DOLGU, SARILI, KENAR
        if bicim:
            c.number_format = bicim


def sar(ws, harfler: str, son: int) -> None:
    for h in harfler:
        for r in range(2, son + 1):
            ws[f"{h}{r}"].alignment = SARILI
            ws[f"{h}{r}"].border = KENAR


def kural(ws, aralik: str, formul: str, renk: str, kalin: bool = False) -> None:
    ws.conditional_formatting.add(aralik, FormulaRule(formula=[formul], fill=dolgu(renk),
                                                      font=Font(bold=True) if kalin else None))


def yazdirma(ws, dikey: bool = False) -> None:
    """A4, sığdır (genişlik 1 sayfa), başlık satırı her sayfada, filtre yoksa da çalışır."""
    ws.page_setup.orientation = "portrait" if dikey else "landscape"
    ws.page_setup.paperSize = 9
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_title_rows = "1:1"
    ws.page_margins.left = ws.page_margins.right = 0.4
    ws.page_margins.top = ws.page_margins.bottom = 0.5
    ws.oddFooter.center.text = "&A - sayfa &P / &N"


def metin_sayfasi(ws, satirlar, genislik=(26, 110)) -> None:
    """İki sütunlu rehber metni: (başlık, metin) satırları; başlığı olmayan satır bölüm başlığıdır."""
    for i, g in enumerate(genislik, 1):
        ws.column_dimensions[get_column_letter(i)].width = g
    for etiket, metin in satirlar:
        ws.append([etiket, metin])
        r = ws.max_row
        ws[f"A{r}"].alignment = SARILI
        ws[f"B{r}"].alignment = SARILI
        if metin is None and etiket:     # bölüm başlığı
            for h in "AB":
                ws[f"{h}{r}"].fill, ws[f"{h}{r}"].font = BASLIK_DOLGU, BASLIK_YAZI
        elif etiket:
            ws[f"A{r}"].font = KALIN
