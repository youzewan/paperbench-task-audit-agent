from __future__ import annotations

import csv
import json
from pathlib import Path

from paperbench_audit_agent.models import AuditResult, DECISION_LABEL_ZH


def write_audit_outputs(result: AuditResult, output_dir: str | Path) -> None:
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    write_json_result(result, out_path / "audit_result.json")
    write_markdown_report(result, out_path / "audit_report.md")
    write_issue_table(result, out_path / "issue_table.csv")

    if result.audit_plan is not None:
        write_json_object(result.audit_plan, out_path / "audit_plan.json")

    if result.repair_plan is not None:
        write_json_object(result.repair_plan, out_path / "repair_plan.json")
        write_repair_plan_markdown(result, out_path / "repair_plan.md")


def write_json_result(result: AuditResult, output_path: str | Path) -> None:
    write_json_object(result.to_dict(), output_path)


def write_json_object(data: dict, output_path: str | Path) -> None:
    output_path = Path(output_path)
    output_path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def write_issue_table(result: AuditResult, output_path: str | Path) -> None:
    output_path = Path(output_path)

    fieldnames = [
        "severity",
        "category",
        "task_id",
        "source_file",
        "location",
        "evidence",
        "reason",
        "suggestion",
        "checker",
    ]

    with output_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()

        for issue in result.issues:
            row = issue.to_dict()
            writer.writerow({field: row.get(field, "") for field in fieldnames})


def write_markdown_report(result: AuditResult, output_path: str | Path) -> None:
    output_path = Path(output_path)
    lines: list[str] = []

    decision_zh = DECISION_LABEL_ZH[result.decision]

    lines.append("# PaperBench Task Audit Report")
    lines.append("")
    lines.append("## 1. Audit Summary")
    lines.append("")
    lines.append(f"- Submission path: `{result.submission_path}`")
    lines.append(f"- Final decision: **{decision_zh}** (`{result.decision}`)")
    lines.append(f"- Total issues: **{result.summary.get('total', 0)}**")
    lines.append(f"- Critical issues: **{result.summary.get('critical', 0)}**")
    lines.append(f"- Major issues: **{result.summary.get('major', 0)}**")
    lines.append(f"- Minor issues: **{result.summary.get('minor', 0)}**")
    lines.append(f"- Info issues: **{result.summary.get('info', 0)}**")
    lines.append("")

    if result.audit_plan:
        lines.append("## 2. Agentic Audit Plan")
        lines.append("")
        enabled = result.audit_plan.get("enabled_checkers", [])
        lines.append("Enabled checkers:")
        lines.append("")
        for checker_name in enabled:
            lines.append(f"- `{checker_name}`")
        lines.append("")
        lines.append("Full audit planning details are available in `audit_plan.json`.")
        lines.append("")
        next_section_number = 3
    else:
        next_section_number = 2

    if result.repair_plan:
        lines.append(f"## {next_section_number}. Repair Plan Summary")
        lines.append("")
        summary = result.repair_plan.get("summary", {})
        lines.append(f"- Repair areas: **{summary.get('repair_area_count', 0)}**")
        lines.append(f"- Critical issues: **{summary.get('critical_count', 0)}**")
        lines.append(f"- Major issues: **{summary.get('major_count', 0)}**")
        lines.append("")
        lines.append("Detailed repair guidance is available in `repair_plan.md` and `repair_plan.json`.")
        lines.append("")
        next_section_number += 1

    lines.append(f"## {next_section_number}. Decision Rule")
    lines.append("")
    lines.append("- 2 or more critical issues  不建议提交")
    lines.append("- 1 critical issue  重返修")
    lines.append("- 3 or more major issues  返修")
    lines.append("- 1 to 2 major issues  小修后通过")
    lines.append("- minor/info only  小修后通过")
    lines.append("- no issues  通过")
    lines.append("")

    lines.append(f"## {next_section_number + 1}. Issues")
    lines.append("")

    if not result.issues:
        lines.append("No issues were found by the current audit modules.")
        lines.append("")
    else:
        for idx, issue in enumerate(result.issues, start=1):
            lines.append(f"### Issue {idx}: {issue.category}")
            lines.append("")
            lines.append(f"- Severity: **{issue.severity}**")
            if issue.task_id:
                lines.append(f"- Task ID: `{issue.task_id}`")
            if issue.source_file:
                lines.append(f"- Source file: `{issue.source_file}`")
            if issue.location:
                lines.append(f"- Location: `{issue.location}`")
            if issue.checker:
                lines.append(f"- Checker: `{issue.checker}`")
            lines.append("")
            lines.append("**Evidence**")
            lines.append("")
            lines.append(f"> {issue.evidence}")
            lines.append("")
            lines.append("**Reason**")
            lines.append("")
            lines.append(issue.reason)
            lines.append("")
            lines.append("**Suggestion**")
            lines.append("")
            lines.append(issue.suggestion)
            lines.append("")

    output_path.write_text("\n".join(lines), encoding="utf-8")


def write_repair_plan_markdown(result: AuditResult, output_path: str | Path) -> None:
    output_path = Path(output_path)
    repair_plan = result.repair_plan or {}

    lines: list[str] = []

    lines.append("# Repair Plan")
    lines.append("")
    lines.append(f"- Submission path: `{result.submission_path}`")
    lines.append(f"- Audit decision: **{DECISION_LABEL_ZH[result.decision]}** (`{result.decision}`)")
    lines.append("")

    summary = repair_plan.get("summary", {})
    lines.append("## 1. Repair Summary")
    lines.append("")
    lines.append(f"- Total issues: **{summary.get('total_issue_count', 0)}**")
    lines.append(f"- Critical issues: **{summary.get('critical_count', 0)}**")
    lines.append(f"- Major issues: **{summary.get('major_count', 0)}**")
    lines.append(f"- Minor issues: **{summary.get('minor_count', 0)}**")
    lines.append(f"- Repair areas: **{summary.get('repair_area_count', 0)}**")
    lines.append("")

    actions = repair_plan.get("actions", [])

    if not actions:
        lines.append("## 2. Actions")
        lines.append("")
        lines.append("No repair actions are needed.")
        lines.append("")
    else:
        lines.append("## 2. Prioritized Repair Actions")
        lines.append("")

        for idx, action in enumerate(actions, start=1):
            lines.append(f"### Action {idx}: {action.get('area', 'unknown')}")
            lines.append("")
            lines.append(f"- Priority: `{action.get('priority')}`")
            lines.append(f"- Highest severity: **{action.get('severity')}**")
            lines.append(f"- Issue count: **{action.get('issue_count')}**")

            affected_files = action.get("affected_files", [])
            affected_tasks = action.get("affected_tasks", [])

            if affected_files:
                lines.append(f"- Affected files: {', '.join(f'`{item}`' for item in affected_files)}")

            if affected_tasks:
                lines.append(f"- Affected tasks: {', '.join(f'`{item}`' for item in affected_tasks)}")

            lines.append("")
            lines.append("**Evidence summary**")
            lines.append("")

            for evidence in action.get("evidence_summary", []):
                lines.append(f"- {evidence}")

            lines.append("")
            lines.append("**Recommended actions**")
            lines.append("")

            for recommendation in action.get("recommended_actions", []):
                lines.append(f"- {recommendation}")

            lines.append("")

    lines.append("## 3. Suggested Repair Workflow")
    lines.append("")
    lines.append("1. Fix package completeness and schema errors first.")
    lines.append("2. Fix task tree structure and hidden requirements before editing grader logic.")
    lines.append("3. Remove non-core scoring tasks or move them to addendum/global contract.")
    lines.append("4. Strengthen grader checks so they validate disclosed, paper-core requirements.")
    lines.append("5. Clean metadata, blacklist, and formatting issues.")
    lines.append("6. Rerun `paperbench-audit` and compare the new report with the previous one.")
    lines.append("")

    output_path.write_text("\n".join(lines), encoding="utf-8")
