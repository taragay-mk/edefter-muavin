"""Rich tabanlı terminal özet ve denge raporu."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Any

from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text


def print_report(
    console: Console,
    source_names: list[str],
    source_stats: dict[str, dict[str, Any]],
    records: Sequence[dict[str, Any]],
    output_file: Path,
    elapsed: float,
    all_warnings: list[str],
) -> None:
    total_borc = sum(float(r.get("Borç", 0.0) or 0.0) for r in records)
    total_alacak = sum(float(r.get("Alacak", 0.0) or 0.0) for r in records)
    diff = abs(total_borc - total_alacak)
    balanced = diff <= 0.01

    console.print()
    console.rule("[bold blue]İşlem Raporu")
    console.print()

    tbl = Table(
        box=box.SIMPLE_HEAVY,
        show_header=True,
        header_style="bold white on dark_blue",
        expand=False,
    )
    tbl.add_column("Kaynak (ZIP / XML)", style="cyan", no_wrap=True)
    tbl.add_column("XML", justify="right")
    tbl.add_column("Satır", justify="right")
    tbl.add_column("Uyarı", justify="right")
    tbl.add_column("Durum", justify="center")

    for name in source_names:
        stat = source_stats.get(name, {})
        if "error" in stat:
            tbl.add_row(name, "-", "-", "-", f"[red]✗ {stat['error']}[/red]")
        else:
            warn_str = str(stat["warnings"]) if stat["warnings"] else "[green]0[/green]"
            skip_str = f" (+{stat['skipped']} atlandı)" if stat["skipped"] else ""
            tbl.add_row(
                name,
                str(stat["xml_count"]),
                f"{stat['row_count']:,}{skip_str}",
                warn_str,
                "[green]✓[/green]",
            )

    console.print(tbl)

    balance_line = (
        f"[green]✓ Denge sağlandı[/green]  ({total_borc:,.2f} TL)"
        if balanced
        else (
            f"[red]✗ DENGE HATASI  Borç {total_borc:,.2f}  "
            f"Alacak {total_alacak:,.2f}  Fark {diff:,.2f}[/red]"
        )
    )

    summary = Text.assemble(
        ("Toplam satır   : ", "bold"),
        (f"{len(records):,}\n", ""),
        ("Toplam Borç    : ", "bold"),
        (f"{total_borc:>18,.2f} TL\n", ""),
        ("Toplam Alacak  : ", "bold"),
        (f"{total_alacak:>18,.2f} TL\n", ""),
        ("Denge          : ", "bold"),
    )
    console.print(Panel(summary, title="[bold]Genel Özet", border_style="blue", expand=False))
    console.print(f"  {balance_line}")
    console.print()
    console.print(f"  [bold]Çıktı :[/bold] [underline]{output_file}[/underline]")
    console.print(f"  [bold]Süre  :[/bold] {elapsed:.1f} sn")

    if all_warnings:
        console.print()
        console.rule("[yellow]Uyarılar", style="yellow")
        for w in all_warnings[:50]:
            console.print(f"  [yellow]⚠[/yellow] {w}")
        if len(all_warnings) > 50:
            console.print(f"  … ve {len(all_warnings) - 50} uyarı daha.")

    console.print()
