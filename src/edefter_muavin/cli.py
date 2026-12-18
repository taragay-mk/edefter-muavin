"""CLI giriş noktası."""

from __future__ import annotations

import argparse
import shutil
import time
from datetime import date, datetime
from pathlib import Path
from typing import Any

from rich.console import Console
from rich.panel import Panel
from rich.progress import BarColumn, MofNCompleteColumn, Progress, TextColumn, TimeElapsedColumn

from edefter_muavin import __version__
from edefter_muavin.excel import write_muavin_excel
from edefter_muavin.parser import extract_zip_entries, is_yevmiye_xml_file, parse_file
from edefter_muavin.report import print_report


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="edefter-muavin",
        description=(
            "GİB e-Defter GL-COR XBRL Yevmiye ZIP ve XML dosyalarından "
            "birleşik Muavin Excel dosyası üretir."
        ),
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument(
        "--input-dir",
        type=Path,
        default=Path.cwd(),
        help="ZIP ve XML dosyalarının aranacağı klasör (varsayılan: mevcut klasör).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Çıktı Excel dosya yolu (varsayılan: input-dir/Muavin_<ilkAy>-<sonAy>.xlsx).",
    )
    parser.add_argument(
        "-y",
        "--yes",
        action="store_true",
        help="12'den fazla kaynak olduğunda onay sorusunu atlar.",
    )
    return parser


def _process_zip(
    zip_path: Path,
    console: Console,
    progress: Progress,
    all_records: list[dict[str, Any]],
    all_warnings: list[str],
    source_stats: dict[str, dict[str, Any]],
) -> None:
    zip_name = zip_path.name
    extracted, tmp_dir, error = extract_zip_entries(zip_path)
    if error is not None:
        if error == "Geçersiz ZIP":
            console.print(f"  [red]✗ Geçersiz ZIP:[/red] {zip_name}")
        else:
            console.print(f"  [yellow]⚠ Yevmiye dosyası bulunamadı:[/yellow] {zip_name}")
        source_stats[zip_name] = {"error": error}
        return

    zip_rows = 0
    zip_warnings: list[str] = []
    skipped = 0

    xml_task = progress.add_task(f"  [cyan]{zip_name}[/cyan]", total=len(extracted))
    try:
        for bare, file_path in extracted:
            try:
                records, warns = parse_file(file_path, zip_name)
                all_records.extend(records)
                zip_rows += len(records)
                if warns:
                    zip_warnings.extend(warns)
                    all_warnings.extend([f"[{zip_name} / {bare}] {w}" for w in warns])
            except Exception as exc:
                skipped += 1
                all_warnings.append(f"[{zip_name} / {bare}] PARSE HATASI: {exc}")
            progress.advance(xml_task)
    finally:
        progress.remove_task(xml_task)
        if tmp_dir is not None:
            shutil.rmtree(tmp_dir, ignore_errors=True)

    source_stats[zip_name] = {
        "xml_count": len(extracted),
        "row_count": zip_rows,
        "skipped": skipped,
        "warnings": len(zip_warnings),
    }


def _process_plain_xml(
    xml_path: Path,
    all_records: list[dict[str, Any]],
    all_warnings: list[str],
    source_stats: dict[str, dict[str, Any]],
) -> None:
    name = xml_path.name
    try:
        records, warns = parse_file(xml_path, "-")
        all_records.extend(records)
        if warns:
            all_warnings.extend([f"[{name}] {w}" for w in warns])
        source_stats[name] = {
            "xml_count": 1,
            "row_count": len(records),
            "skipped": 0,
            "warnings": len(warns),
        }
    except Exception as exc:
        all_warnings.append(f"[{name}] PARSE HATASI: {exc}")
        source_stats[name] = {"error": f"PARSE HATASI: {exc}"}


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    console = Console()

    input_dir = args.input_dir.resolve()
    zip_files = sorted(p for p in input_dir.iterdir() if p.is_file() and p.suffix.lower() == ".zip")
    xml_files = sorted(
        p
        for p in input_dir.iterdir()
        if p.is_file() and p.suffix.lower() == ".xml" and is_yevmiye_xml_file(p)
    )

    total_sources = len(zip_files) + len(xml_files)
    if total_sources == 0:
        console.print(f"[red]Klasörde işlenecek ZIP veya XML dosyası bulunamadı: {input_dir}[/red]")
        return 1

    console.print(
        Panel(
            f"[bold cyan]{len(zip_files)}[/bold cyan] ZIP ve "
            f"[bold cyan]{len(xml_files)}[/bold cyan] düz XML dosyası bulundu.",
            title="[bold]e-Defter Yevmiye → Muavin Dönüştürücü",
            border_style="blue",
        )
    )

    if total_sources > 12 and not args.yes:
        console.print(
            f"\n[bold yellow]⚠  Klasörde {total_sources} kaynak dosya var.[/bold yellow] "
            "Hepsini işlemek istiyor musunuz? \\[e/H] ",
            end="",
        )
        answer = input().strip().lower()
        if answer not in ("e", "evet", "y", "yes"):
            console.print("[dim]İşlem iptal edildi.[/dim]")
            return 0

    start = time.time()
    all_records: list[dict[str, Any]] = []
    all_warnings: list[str] = []
    source_stats: dict[str, dict[str, Any]] = {}
    source_names: list[str] = []

    with Progress(
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        MofNCompleteColumn(),
        TimeElapsedColumn(),
        console=console,
    ) as progress:
        if zip_files:
            zip_task = progress.add_task("[green]ZIP'ler[/green]", total=len(zip_files))
            for zip_path in zip_files:
                progress.update(zip_task, description=f"[green]ZIP'ler[/green] ({zip_path.name})")
                source_names.append(zip_path.name)
                _process_zip(zip_path, console, progress, all_records, all_warnings, source_stats)
                progress.advance(zip_task)

        if xml_files:
            xml_task = progress.add_task("[cyan]XML'ler[/cyan]", total=len(xml_files))
            for xml_path in xml_files:
                source_names.append(xml_path.name)
                _process_plain_xml(xml_path, all_records, all_warnings, source_stats)
                progress.advance(xml_task)

    if not all_records:
        console.print("[red]Hiç kayıt bulunamadı.[/red]")
        return 1

    console.print("\n[dim]Kayıtlar sıralanıyor…[/dim]")
    for rec in all_records:
        raw_date = rec["Tarih"]
        if isinstance(raw_date, datetime):
            rec["Tarih"] = raw_date.date()
        elif isinstance(raw_date, str):
            text = raw_date.strip()
            try:
                rec["Tarih"] = date.fromisoformat(text[:10]) if text else None
            except ValueError:
                rec["Tarih"] = None

    all_records.sort(
        key=lambda r: (
            r["Tarih"] is None,
            r["Tarih"] or date.min,
            str(r.get("Fiş No", "")),
        )
    )

    if args.output is not None:
        output_file = args.output.resolve()
    else:
        valid_dates = [r["Tarih"] for r in all_records if isinstance(r["Tarih"], date)]
        if valid_dates:
            min_date = min(valid_dates)
            max_date = max(valid_dates)
            range_str = f"{min_date.strftime('%Y%m')}-{max_date.strftime('%Y%m')}"
        else:
            range_str = datetime.now().strftime("%Y%m%d")
        output_file = input_dir / f"Muavin_{range_str}.xlsx"

    output_file.parent.mkdir(parents=True, exist_ok=True)
    console.print("[dim]Excel yazılıyor ve biçimlendiriliyor…[/dim]")
    write_muavin_excel(all_records, output_file)

    elapsed = time.time() - start
    print_report(
        console, source_names, source_stats, all_records, output_file, elapsed, all_warnings
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
