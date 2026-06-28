from __future__ import annotations

from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

from paperbench_audit_agent.compare import (
    compare_audit_results,
    write_comparison_outputs,
)


app = typer.Typer(
    help="Compare two PaperBench audit results.",
    no_args_is_help=True,
)

console = Console()


@app.command()
def main(
    before: Path = typer.Argument(
        ...,
        help="Before audit_result.json or audit output directory.",
    ),
    after: Path = typer.Argument(
        ...,
        help="After audit_result.json or audit output directory.",
    ),
    out: Path = typer.Option(
        Path("outputs/audit_compare"),
        "--out",
        "-o",
        help="Directory where audit_compare.json and audit_compare.md will be written.",
    ),
) -> None:
    comparison = compare_audit_results(before, after)
    write_comparison_outputs(comparison, out)

    table = Table(title="Audit Compare Summary")
    table.add_column("Item", style="bold")
    table.add_column("Value")

    table.add_row("Before Decision", comparison.before_decision)
    table.add_row("After Decision", comparison.after_decision)
    table.add_row("Before Total Issues", str(comparison.before_summary.get("total", 0)))
    table.add_row("After Total Issues", str(comparison.after_summary.get("total", 0)))
    table.add_row("Resolved Issues", str(len(comparison.resolved_issues)))
    table.add_row("New Issues", str(len(comparison.new_issues)))
    table.add_row("Persistent Issues", str(len(comparison.persistent_issues)))

    console.print(table)
    console.print("")
    console.print("[green]Comparison outputs written to:[/green]")
    console.print(f"- {out / 'audit_compare.json'}")
    console.print(f"- {out / 'audit_compare.md'}")


if __name__ == "__main__":
    app()
