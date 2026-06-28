from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


@dataclass(slots=True)
class IssueFingerprint:
    category: str
    task_id: str
    source_file: str
    location: str
    evidence_head: str

    def key(self) -> str:
        return "||".join(
            [
                self.category,
                self.task_id,
                self.source_file,
                self.location,
                self.evidence_head,
            ]
        )


@dataclass(slots=True)
class AuditComparison:
    before_path: str
    after_path: str
    before_decision: str
    after_decision: str
    before_summary: dict[str, Any]
    after_summary: dict[str, Any]
    resolved_issues: list[dict[str, Any]] = field(default_factory=list)
    new_issues: list[dict[str, Any]] = field(default_factory=list)
    persistent_issues: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def compare_audit_results(
    before: str | Path,
    after: str | Path,
) -> AuditComparison:
    """
    Compare two audit_result.json files or two audit output directories.

    If a directory is provided, this function reads audit_result.json inside it.
    """

    before_path = resolve_audit_result_path(before)
    after_path = resolve_audit_result_path(after)

    before_data = read_json(before_path)
    after_data = read_json(after_path)

    before_issues = before_data.get("issues", [])
    after_issues = after_data.get("issues", [])

    before_map = {
        issue_key(issue): issue
        for issue in before_issues
    }

    after_map = {
        issue_key(issue): issue
        for issue in after_issues
    }

    before_keys = set(before_map)
    after_keys = set(after_map)

    resolved_keys = sorted(before_keys - after_keys)
    new_keys = sorted(after_keys - before_keys)
    persistent_keys = sorted(before_keys & after_keys)

    return AuditComparison(
        before_path=str(before_path),
        after_path=str(after_path),
        before_decision=str(before_data.get("decision", "")),
        after_decision=str(after_data.get("decision", "")),
        before_summary=before_data.get("summary", {}),
        after_summary=after_data.get("summary", {}),
        resolved_issues=[before_map[key] for key in resolved_keys],
        new_issues=[after_map[key] for key in new_keys],
        persistent_issues=[after_map[key] for key in persistent_keys],
    )


def resolve_audit_result_path(path: str | Path) -> Path:
    input_path = Path(path)

    if input_path.is_dir():
        candidate = input_path / "audit_result.json"
        if candidate.exists():
            return candidate
        raise FileNotFoundError(f"No audit_result.json found in directory: {input_path}")

    if input_path.name != "audit_result.json":
        raise ValueError(
            f"Expected audit_result.json or an audit output directory, got: {input_path}"
        )

    if not input_path.exists():
        raise FileNotFoundError(str(input_path))

    return input_path


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def issue_key(issue: dict[str, Any]) -> str:
    """
    Build a stable-ish key for issue comparison.

    Evidence is shortened so small wording changes do not explode the diff too much,
    while still separating different hidden files or paths.
    """

    fingerprint = IssueFingerprint(
        category=str(issue.get("category") or ""),
        task_id=str(issue.get("task_id") or ""),
        source_file=str(issue.get("source_file") or ""),
        location=str(issue.get("location") or ""),
        evidence_head=normalize_evidence(str(issue.get("evidence") or "")),
    )
    return fingerprint.key()


def normalize_evidence(evidence: str, max_chars: int = 160) -> str:
    compact = " ".join(evidence.split())
    return compact[:max_chars]


def write_comparison_outputs(
    comparison: AuditComparison,
    output_dir: str | Path,
) -> None:
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    comparison_json = out_path / "audit_compare.json"
    comparison_md = out_path / "audit_compare.md"

    comparison_json.write_text(
        json.dumps(comparison.to_dict(), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    comparison_md.write_text(
        render_comparison_markdown(comparison),
        encoding="utf-8",
    )


def render_comparison_markdown(comparison: AuditComparison) -> str:
    lines: list[str] = []

    before_total = comparison.before_summary.get("total", 0)
    after_total = comparison.after_summary.get("total", 0)

    lines.append("# Audit Comparison Report")
    lines.append("")
    lines.append("## 1. Summary")
    lines.append("")
    lines.append(f"- Before audit: `{comparison.before_path}`")
    lines.append(f"- After audit: `{comparison.after_path}`")
    lines.append(f"- Before decision: **{comparison.before_decision}**")
    lines.append(f"- After decision: **{comparison.after_decision}**")
    lines.append(f"- Before total issues: **{before_total}**")
    lines.append(f"- After total issues: **{after_total}**")
    lines.append(f"- Resolved issues: **{len(comparison.resolved_issues)}**")
    lines.append(f"- New issues: **{len(comparison.new_issues)}**")
    lines.append(f"- Persistent issues: **{len(comparison.persistent_issues)}**")
    lines.append("")

    lines.append("## 2. Severity Movement")
    lines.append("")
    lines.append("| Severity | Before | After | Change |")
    lines.append("|---|---:|---:|---:|")

    for severity in ["critical", "major", "minor", "info"]:
        before_count = int(comparison.before_summary.get(severity, 0))
        after_count = int(comparison.after_summary.get(severity, 0))
        change = after_count - before_count
        lines.append(f"| {severity} | {before_count} | {after_count} | {change:+d} |")

    lines.append("")

    append_issue_section(lines, "3. Resolved Issues", comparison.resolved_issues)
    append_issue_section(lines, "4. New Issues", comparison.new_issues)
    append_issue_section(lines, "5. Persistent Issues", comparison.persistent_issues)

    lines.append("## 6. Interpretation")
    lines.append("")
    if after_total < before_total:
        lines.append(
            "The after-audit result has fewer total issues than the before-audit result, "
            "which suggests the repair work improved the package."
        )
    elif after_total == before_total:
        lines.append(
            "The total issue count did not change. Review whether repairs fixed some issues "
            "but introduced new ones."
        )
    else:
        lines.append(
            "The after-audit result has more issues than the before-audit result. "
            "Review new issues before considering the repair successful."
        )
    lines.append("")

    return "\n".join(lines)


def append_issue_section(
    lines: list[str],
    title: str,
    issues: list[dict[str, Any]],
) -> None:
    lines.append(f"## {title}")
    lines.append("")

    if not issues:
        lines.append("None.")
        lines.append("")
        return

    for idx, issue in enumerate(issues, start=1):
        lines.append(f"### {idx}. {issue.get('category', 'unknown')}")
        lines.append("")
        lines.append(f"- Severity: **{issue.get('severity', '')}**")
        if issue.get("task_id"):
            lines.append(f"- Task ID: `{issue.get('task_id')}`")
        if issue.get("source_file"):
            lines.append(f"- Source file: `{issue.get('source_file')}`")
        if issue.get("location"):
            lines.append(f"- Location: `{issue.get('location')}`")
        lines.append("")
        lines.append("**Evidence**")
        lines.append("")
        lines.append(f"> {issue.get('evidence', '')}")
        lines.append("")
