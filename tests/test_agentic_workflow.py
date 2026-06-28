from __future__ import annotations

import json
from pathlib import Path

from paperbench_audit_agent.agent.repair_planner import build_repair_plan
from paperbench_audit_agent.compare import compare_audit_results
from paperbench_audit_agent.models import AuditResult, Issue
from paperbench_audit_agent.report_writer import write_audit_outputs


def make_issue(
    category: str,
    severity: str = "major",
    task_id: str | None = "task_1",
    source_file: str | None = "task_tree.json",
    evidence: str | None = None,
) -> Issue:
    return Issue(
        severity=severity,  # type: ignore[arg-type]
        category=category,
        task_id=task_id,
        source_file=source_file,
        location="test_location",
        evidence=evidence or f"Evidence for {category}.",
        reason=f"Reason for {category}.",
        suggestion=f"Suggestion for {category}.",
        checker="test_checker",
    )


def test_repair_planner_groups_issues_by_area():
    issues = [
        make_issue("invalid_self_attestation_compliance_task", severity="critical"),
        make_issue("grader_hardcoded_pass_risk", severity="major", source_file="grader.py"),
        make_issue("template_residue", severity="minor", source_file="addendum.md"),
    ]

    plan = build_repair_plan(issues, decision="reject")
    data = plan.to_dict()

    areas = {action["area"] for action in data["actions"]}

    assert "invalid_compliance_design" in areas
    assert "grader_validity" in areas
    assert "format_cleanup" in areas
    assert data["summary"]["total_issue_count"] == 3
    assert data["summary"]["critical_count"] == 1
    assert data["summary"]["major_count"] == 1
    assert data["summary"]["minor_count"] == 1


def test_report_writer_outputs_audit_and_repair_files(tmp_path: Path):
    issue = make_issue("grader_hardcoded_pass_risk", source_file="grader.py")

    result = AuditResult(
        submission_path="demo_submission",
        issues=[issue],
        audit_plan={
            "submission_path": "demo_submission",
            "enabled_checkers": ["file_check", "grader_check"],
            "steps": [],
        },
        repair_plan={
            "decision": "minor_revision",
            "summary": {
                "total_issue_count": 1,
                "critical_count": 0,
                "major_count": 1,
                "minor_count": 0,
                "repair_area_count": 1,
            },
            "actions": [
                {
                    "area": "grader_validity",
                    "priority": 90,
                    "severity": "major",
                    "issue_count": 1,
                    "affected_files": ["grader.py"],
                    "affected_tasks": ["task_1"],
                    "evidence_summary": ["Hardcoded pass risk."],
                    "recommended_actions": ["Replace hardcoded pass logic."],
                }
            ],
        },
    )
    result.finalize()

    output_dir = tmp_path / "audit_outputs"
    write_audit_outputs(result, output_dir)

    assert (output_dir / "audit_result.json").exists()
    assert (output_dir / "audit_report.md").exists()
    assert (output_dir / "issue_table.csv").exists()
    assert (output_dir / "audit_plan.json").exists()
    assert (output_dir / "repair_plan.json").exists()
    assert (output_dir / "repair_plan.md").exists()


def write_audit_result(path: Path, decision: str, issues: list[dict]) -> None:
    path.mkdir(parents=True, exist_ok=True)

    summary = {
        "critical": sum(1 for issue in issues if issue["severity"] == "critical"),
        "major": sum(1 for issue in issues if issue["severity"] == "major"),
        "minor": sum(1 for issue in issues if issue["severity"] == "minor"),
        "info": sum(1 for issue in issues if issue["severity"] == "info"),
        "total": len(issues),
    }

    data = {
        "submission_path": str(path),
        "summary": summary,
        "decision": decision,
        "decision_zh": "测试",
        "audit_plan": None,
        "repair_plan": None,
        "issues": issues,
    }

    (path / "audit_result.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def issue_dict(category: str, evidence: str, severity: str = "major") -> dict:
    return {
        "severity": severity,
        "category": category,
        "task_id": "task_1",
        "source_file": "task_tree.json",
        "location": "task_1",
        "evidence": evidence,
        "reason": f"Reason for {category}.",
        "suggestion": f"Suggestion for {category}.",
        "checker": "test_checker",
    }


def test_compare_audit_results_detects_resolved_new_and_persistent(tmp_path: Path):
    before_dir = tmp_path / "before"
    after_dir = tmp_path / "after"

    before_issues = [
        issue_dict("old_issue", "Old issue evidence."),
        issue_dict("persistent_issue", "Persistent issue evidence."),
    ]

    after_issues = [
        issue_dict("persistent_issue", "Persistent issue evidence."),
        issue_dict("new_issue", "New issue evidence.", severity="minor"),
    ]

    write_audit_result(before_dir, "revision", before_issues)
    write_audit_result(after_dir, "minor_revision", after_issues)

    comparison = compare_audit_results(before_dir, after_dir)

    assert comparison.before_decision == "revision"
    assert comparison.after_decision == "minor_revision"
    assert len(comparison.resolved_issues) == 1
    assert len(comparison.new_issues) == 1
    assert len(comparison.persistent_issues) == 1

    assert comparison.resolved_issues[0]["category"] == "old_issue"
    assert comparison.new_issues[0]["category"] == "new_issue"
    assert comparison.persistent_issues[0]["category"] == "persistent_issue"
