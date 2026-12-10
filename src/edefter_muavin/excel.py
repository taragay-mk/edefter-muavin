"""Muavin Excel çıktı üretimi ve openpyxl biçimlendirmesi."""

from __future__ import annotations

import warnings
from pathlib import Path

import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

warnings.filterwarnings("ignore", category=UserWarning, module="openpyxl")

COL_WIDTHS = {
    "Tarih": 13,
    "Fiş No": 14,
    "Kebir Kodu": 12,
    "Hesap Kodu": 16,
    "Hesap Adı": 35,
    "Açıklama": 45,
    "Borç": 16,
    "Alacak": 16,
    "Kaynak ZIP": 28,
    "Kaynak Dosya": 30,
}


def format_worksheet(ws: Worksheet, df: pd.DataFrame) -> None:
    """Muavin çalışma sayfasına başlık, zebra satır, sayı/tarih formatı ve filtre uygular."""
    header_fill = PatternFill("solid", fgColor="1F4E79")
    header_font = Font(name="Arial", bold=True, color="FFFFFF", size=10)
    header_align = Alignment(horizontal="center", vertical="center", wrap_text=True)
    thin = Side(style="thin", color="BFBFBF")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    for col_idx, col_name in enumerate(df.columns, start=1):
        cell = ws.cell(row=1, column=col_idx, value=col_name)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_align
        cell.border = border

    ws.row_dimensions[1].height = 30

    for col_idx, col_name in enumerate(df.columns, start=1):
        ws.column_dimensions[get_column_letter(col_idx)].width = COL_WIDTHS.get(col_name, 15)

    amount_fmt = '#,##0.00;(#,##0.00);"-"'
    alt_fill = PatternFill("solid", fgColor="EEF3F8")

    for row_idx, row in enumerate(
        ws.iter_rows(min_row=2, max_row=ws.max_row, max_col=ws.max_column), start=2
    ):
        fill = alt_fill if row_idx % 2 == 0 else None
        for cell in row:
            cell.font = Font(name="Arial", size=10)
            cell.border = border
            if fill:
                cell.fill = fill
            col_name = df.columns[cell.column - 1]
            if col_name == "Tarih":
                cell.number_format = "DD.MM.YYYY"
                cell.alignment = Alignment(horizontal="center")
            elif col_name in ("Borç", "Alacak"):
                cell.number_format = amount_fmt
                cell.alignment = Alignment(horizontal="right")
            elif col_name in ("Fiş No", "Kebir Kodu", "Hesap Kodu"):
                cell.alignment = Alignment(horizontal="center")
            else:
                cell.alignment = Alignment(horizontal="left")

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions


def write_muavin_excel(df: pd.DataFrame, output_path: Path) -> None:
    """DataFrame'i biçimlendirilmiş Muavin Excel dosyasına yazar."""
    df.to_excel(output_path, index=False, engine="openpyxl")
    wb = load_workbook(output_path)
    ws = wb.active
    assert ws is not None
    ws.title = "Muavin"
    format_worksheet(ws, df)
    wb.save(output_path)
