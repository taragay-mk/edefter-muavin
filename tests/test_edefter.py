"""e-Defter Yevmiye ayrıştırma, ZIP/XML keşfi ve Excel çıktı testleri."""

from __future__ import annotations

import zipfile
from pathlib import Path

from openpyxl import load_workbook

from edefter_muavin.cli import main
from edefter_muavin.parser import find_yevmiye_entries, is_yevmiye_xml_file, parse_file

SAMPLE_YEVMIYE_XML = """<?xml version="1.0" encoding="UTF-8"?>
<xbrli:xbrl xmlns:xbrli="http://www.xbrl.org/2003/instance"
            xmlns:gl-cor="http://www.xbrl.org/int/gl/cor/2006-10-25">
  <gl-cor:accountingEntries>
    <gl-cor:entryHeader>
      <gl-cor:entryNumber>00001</gl-cor:entryNumber>
      <gl-cor:entryComment>ACILIS FISI</gl-cor:entryComment>
      <gl-cor:entryDetail>
        <gl-cor:account>
          <gl-cor:accountMainID>100</gl-cor:accountMainID>
          <gl-cor:accountMainDescription>KASA</gl-cor:accountMainDescription>
          <gl-cor:accountSub>
            <gl-cor:accountSubID>100.01</gl-cor:accountSubID>
            <gl-cor:accountSubDescription>MERKEZ KASA TL</gl-cor:accountSubDescription>
          </gl-cor:accountSub>
        </gl-cor:account>
        <gl-cor:amount>1500.50</gl-cor:amount>
        <gl-cor:debitCreditCode>D</gl-cor:debitCreditCode>
        <gl-cor:postingDate>2026-01-02</gl-cor:postingDate>
        <gl-cor:detailComment>KASA ACILIS</gl-cor:detailComment>
      </gl-cor:entryDetail>
      <gl-cor:entryDetail>
        <gl-cor:account>
          <gl-cor:accountMainID>500</gl-cor:accountMainID>
          <gl-cor:accountMainDescription>SERMAYE</gl-cor:accountMainDescription>
        </gl-cor:account>
        <gl-cor:amount>1500.50</gl-cor:amount>
        <gl-cor:debitCreditCode>C</gl-cor:debitCreditCode>
        <gl-cor:postingDate>2026-01-02</gl-cor:postingDate>
      </gl-cor:entryDetail>
    </gl-cor:entryHeader>
  </gl-cor:accountingEntries>
</xbrli:xbrl>
"""


def test_parse_yevmiye_balanced(tmp_path: Path) -> None:
    xml_path = tmp_path / "1234567890-202601-Y-000000.xml"
    xml_path.write_text(SAMPLE_YEVMIYE_XML, encoding="utf-8")

    records, warns = parse_file(xml_path, "test.zip")
    assert warns == []
    assert len(records) == 2
    assert records[0]["Hesap Kodu"] == "100.01"
    assert records[0]["Borç"] == 1500.50
    assert records[0]["Alacak"] == 0.0
    assert records[1]["Hesap Kodu"] == "500"
    assert records[1]["Açıklama"] == "ACILIS FISI"
    assert sum(r["Borç"] for r in records) == sum(r["Alacak"] for r in records)


def test_parse_invalid_amount_warns(tmp_path: Path) -> None:
    bad_xml = SAMPLE_YEVMIYE_XML.replace("1500.50", "INVALID", 1)
    xml_path = tmp_path / "1234567890-202601-Y-000001.xml"
    xml_path.write_text(bad_xml, encoding="utf-8")

    records, warns = parse_file(xml_path, "-")
    assert len(records) == 2
    assert len(warns) == 1
    assert "INVALID" in warns[0]


def test_zip_matching_excludes_yb(tmp_path: Path) -> None:
    zp = tmp_path / "edefter_202601.zip"
    with zipfile.ZipFile(zp, "w") as zf:
        zf.writestr("1234567890/2026/01/1234567890-202601-Y-000000.xml", SAMPLE_YEVMIYE_XML)
        zf.writestr("1234567890/2026/01/1234567890-202601-YB-000000.xml", "<x/>")

    with zipfile.ZipFile(zp, "r") as zf:
        entries = find_yevmiye_entries(zf)

    assert len(entries) == 1
    assert entries[0].filename.endswith("-Y-000000.xml")
    assert not is_yevmiye_xml_file(Path("1234567890-202601-YB-000000.xml"))
    assert is_yevmiye_xml_file(Path("1234567890-202601-Y-000000.xml"))


def test_cli_end_to_end_zip_and_plain_xml(tmp_path: Path) -> None:
    zp = tmp_path / "edefter_202601.zip"
    with zipfile.ZipFile(zp, "w") as zf:
        zf.writestr("1234567890/2026/01/1234567890-202601-Y-000000.xml", SAMPLE_YEVMIYE_XML)

    (tmp_path / "1234567890-202601-Y-000001.xml").write_text(SAMPLE_YEVMIYE_XML, encoding="utf-8")

    out_xlsx = tmp_path / "out.xlsx"
    rc = main(["--input-dir", str(tmp_path), "--output", str(out_xlsx), "--yes"])
    assert rc == 0
    assert out_xlsx.is_file()

    wb = load_workbook(out_xlsx)
    ws = wb["Muavin"]
    assert ws.max_row == 5  # 1 başlık + 4 veri satırı
    headers = [ws.cell(row=1, column=c).value for c in range(1, ws.max_column + 1)]
    assert headers == [
        "Tarih",
        "Fiş No",
        "Kebir Kodu",
        "Hesap Kodu",
        "Hesap Adı",
        "Açıklama",
        "Borç",
        "Alacak",
        "Kaynak ZIP",
        "Kaynak Dosya",
    ]
    assert ws.cell(row=1, column=1).fill.fgColor.rgb.endswith("1F4E79")
    assert ws.cell(row=2, column=1).number_format == "DD.MM.YYYY"
    assert ws.cell(row=2, column=7).number_format == '#,##0.00;(#,##0.00);"-"'
    assert ws.freeze_panes == "A2"
    assert ws.auto_filter.ref == "A1:J5"
