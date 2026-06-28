from __future__ import annotations

from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

from paperbench_audit_agent.audit_engine import run_audit
from paperbench_audit_agent.report_writer import write_audit_outputs


app = typer.Typer(
    help="Audit PaperBench-style task submission packages.",
    no_args_is_help=True,
)

console = Console()


def _print_summary(result) -> None:
    table = Table(title="PaperBench Task Audit Summary")
    table.add_column("Item", style="bold")
    table.add_column("Value")

    table.add_row("Submission", result.submission_path)
    table.add_row("Decision", f"{result.decision} / {result.to_dict()['decision_zh']}")
    table.add_row("Total Issues", str(result.summary.get("total", 0)))
    table.add_row("Critical", str(result.summary.get("critical", 0)))
    table.add_row("Major", str(result.summary.get("major", 0)))
    table.add_row("Minor", str(result.summary.get("minor", 0)))
    table.add_row("Info", str(result.summary.get("info", 0)))

    if result.audit_plan:
        enabled = result.audit_plan.get("enabled_checkers", [])
        table.add_row("Planned Checkers", ", ".join(enabled))

    if result.repair_plan:
        summary = result.repair_plan.get("summary", {})
        table.add_row("Repair Areas", str(summary.get("repair_area_count", 0)))

    console.print(table)

    if result.issues:
        issue_table = Table(title="Top Issues")
        issue_table.add_column("#")
        issue_table.add_column("Severity")
        issue_table.add_column("Category")
        issue_table.add_column("Source File")
        issue_table.add_column("Evidence")

        for idx, issue in enumerate(result.issues[:8], start=1):
            issue_table.add_row(
                str(idx),
                issue.severity,
                issue.category,
                issue.source_file or "",
                _shorten(issue.evidence, 90),
            )

        console.print(issue_table)


def _shorten(text: str, max_length: int = 90) -> str:
    cleaned = " ".join(str(text).split())

    if len(cleaned) <= max_length:
        return cleaned

    return cleaned[: max_length - 3] + "..."


@app.command()
def main(
    submission_dir: Path = typer.Argument(
        ...,
        help="Path to a PaperBench-style submission directory.",
    ),
    out: Path = typer.Option(
        Path("outputs/audit"),
        "--out",
        "-o",
        help="Directory where audit outputs will be written.",
    ),
    show_issues: bool = typer.Option(
        True,
        "--show-issues/--hide-issues",
        help="Whether to print top issues in the terminal.",
    ),
) -> None:
    """
    Run the agentic audit pipeline and write structured outputs.
    """

    if not submission_dir.exists():
        console.print(f"[red]Submission directory does not exist:[/red] {submission_dir}")
        raise typer.Exit(code=1)

    if not submission_dir.is_dir():
        console.print(f"[red]Submission path is not a directory:[/red] {submission_dir}")
        raise typer.Exit(code=1)

    result = run_audit(submission_dir)
    write_audit_outputs(result, out)

    if show_issues:
        _print_summary(result)
    else:
        console.print(f"Decision: {result.decision} / {result.to_dict()['decision_zh']}")
        console.print(f"Total issues: {result.summary.get('total', 0)}")

    console.print("")
    console.print("[green]Audit outputs written to:[/green]")
    console.print(f"- {out / 'audit_result.json'}")
    console.print(f"- {out / 'audit_report.md'}")
    console.print(f"- {out / 'issue_table.csv'}")

    if result.audit_plan:
        console.print(f"- {out / 'audit_plan.json'}")

    if result.repair_plan:
        console.print(f"- {out / 'repair_plan.json'}")
        console.print(f"- {out / 'repair_plan.md'}")


if __name__ == "__main__":
    app()
