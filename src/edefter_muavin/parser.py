"""e-Defter GL-COR XBRL Yevmiye XML ayrıştırma ve ZIP tarama modülü."""

from __future__ import annotations

import os
import re
import shutil
import tempfile
import zipfile
from pathlib import Path
from typing import Any

from lxml import etree

YEVMIYE_ZIP_RE = re.compile(
    r"[^/\\]+[/\\]\d{4}[/\\]\d{2}[/\\](\d{10,11}-(\d{6})-Y-\d+\.xml)$",
    re.IGNORECASE,
)
YEVMIYE_XML_RE = re.compile(r"^\d{10,11}-\d{6}-Y-\d+\.xml$", re.IGNORECASE)


def local_name(tag: Any) -> str:
    if not isinstance(tag, str):
        return ""
    return tag.split("}", 1)[1] if "}" in tag else tag


def find_yevmiye_entries(zf: zipfile.ZipFile) -> list[zipfile.ZipInfo]:
    """ZIP içindeki e-Defter Yevmiye XML girdilerini (-YB- hariç) sıralı döndürür."""
    matched: list[zipfile.ZipInfo] = []
    for info in zf.infolist():
        name = info.filename.replace("\\", "/")
        if YEVMIYE_ZIP_RE.search(name):
            matched.append(info)
    return sorted(matched, key=lambda info: info.filename)


def is_yevmiye_xml_file(path: Path) -> bool:
    """Düz XML dosyasının Yevmiye dosyası olup olmadığını kontrol eder (-YB- hariç)."""
    name = path.name
    if "-YB-" in name.upper():
        return False
    return bool(YEVMIYE_XML_RE.match(name)) or path.suffix.lower() == ".xml"


def find_text(elem: etree._Element, local: str) -> str:
    """Alt düğümler arasında local-name'i eşleşen ilk elemanın metnini döndürür."""
    for child in elem.iter():
        if local_name(child.tag) == local:
            return (child.text or "").strip()
    return ""


def parse_file(file_path: Path | str, source_zip: str) -> tuple[list[dict[str, Any]], list[str]]:
    """Tek bir e-Defter GL-COR XBRL/XML Yevmiye dosyasını streaming (iterparse) ile okur."""
    records: list[dict[str, Any]] = []
    filename = os.path.basename(file_path)
    warnings_found: list[str] = []

    context = etree.iterparse(str(file_path), events=("end",), recover=True)
    try:
        for _, elem in context:
            if local_name(elem.tag) != "entryHeader":
                continue

            entry_number = find_text(elem, "entryNumber")
            header_desc = find_text(elem, "entryComment")

            for child in elem:
                if local_name(child.tag) != "entryDetail":
                    continue

                main_code = find_text(child, "accountMainID")
                main_name = find_text(child, "accountMainDescription")
                sub_code = find_text(child, "accountSubID")
                sub_name = find_text(child, "accountSubDescription")

                amount_str = find_text(child, "amount")
                try:
                    amount = float(amount_str)
                except (ValueError, TypeError):
                    if amount_str:
                        warnings_found.append(
                            f"Geçersiz tutar '{amount_str}' — fiş {entry_number}"
                        )
                    amount = 0.0

                dc_code = find_text(child, "debitCreditCode")
                post_date = find_text(child, "postingDate")
                detail_comment = find_text(child, "detailComment")
                line_desc = detail_comment if detail_comment else header_desc

                records.append(
                    {
                        "Tarih": post_date,
                        "Fiş No": entry_number,
                        "Kebir Kodu": main_code,
                        "Hesap Kodu": sub_code if sub_code else main_code,
                        "Hesap Adı": sub_name if sub_name else main_name,
                        "Açıklama": line_desc,
                        "Borç": amount if dc_code == "D" else 0.0,
                        "Alacak": amount if dc_code == "C" else 0.0,
                        "Kaynak ZIP": source_zip,
                        "Kaynak Dosya": filename,
                    }
                )

            elem.clear()
            while elem.getprevious() is not None:
                del elem.getparent()[0]
    finally:
        del context

    return records, warnings_found


def extract_zip_entries(
    zip_path: Path,
) -> tuple[list[tuple[str, Path]], Path | None, str | None]:
    """ZIP içindeki eşleşen Yevmiye XML'lerini geçici klasöre çıkarır.

    Döndürür: ([(dosya_adi, gecici_yol), ...], tmp_dir_veya_None, hata_mesaji_veya_None)
    """
    try:
        zf = zipfile.ZipFile(zip_path, "r")
    except zipfile.BadZipFile:
        return [], None, "Geçersiz ZIP"

    with zf:
        entries = find_yevmiye_entries(zf)
        if not entries:
            return [], None, "Eşleşen XML yok"

        tmp_dir = Path(tempfile.mkdtemp(prefix="yevmiye_"))
        extracted: list[tuple[str, Path]] = []
        try:
            for entry in entries:
                bare = os.path.basename(entry.filename)
                dest = tmp_dir / bare
                with zf.open(entry) as src, dest.open("wb") as dst:
                    shutil.copyfileobj(src, dst)
                extracted.append((bare, dest))
        except Exception:
            shutil.rmtree(tmp_dir, ignore_errors=True)
            raise

    return extracted, tmp_dir, None
