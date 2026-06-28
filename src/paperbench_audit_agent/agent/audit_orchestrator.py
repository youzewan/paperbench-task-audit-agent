from __future__ import annotations

from pathlib import Path
from typing import Callable

from paperbench_audit_agent.agent.audit_planner import build_audit_plan
from paperbench_audit_agent.agent.repair_planner import build_repair_plan
from paperbench_audit_agent.checks.alignment_check import run_alignment_checks
from paperbench_audit_agent.checks.file_check import run_file_checks
from paperbench_audit_agent.checks.format_check import run_format_checks
from paperbench_audit_agent.checks.grader_check import run_grader_checks
from paperbench_audit_agent.checks.metadata_check import run_metadata_checks
from paperbench_audit_agent.checks.non_core_task_check import run_non_core_task_checks
from paperbench_audit_agent.checks.path_contract_check import run_path_contract_checks
from paperbench_audit_agent.checks.schema_check import run_schema_checks
from paperbench_audit_agent.checks.semantic_check import run_semantic_checks
from paperbench_audit_agent.checks.task_tree_check import run_task_tree_checks
from paperbench_audit_agent.loader import load_submission
from paperbench_audit_agent.models import AuditResult, Issue, Submission, sort_issues


Checker = Callable[[Submission], list[Issue]]


CHECKER_REGISTRY: dict[str, Checker] = {
    "file_check": run_file_checks,
    "schema_check": run_schema_checks,
    "task_tree_check": run_task_tree_checks,
    "alignment_check": run_alignment_checks,
    "path_contract_check": run_path_contract_checks,
    "non_core_task_check": run_non_core_task_checks,
    "grader_check": run_grader_checks,
    "metadata_check": run_metadata_checks,
    "format_check": run_format_checks,
    "semantic_check": run_semantic_checks,
}


def run_agentic_audit(submission_dir: str | Path) -> AuditResult:
    """
    Run an agentic audit workflow.

    Workflow:
    1. Load submission.
    2. Build audit plan.
    3. Run selected checkers.
    4. Finalize decision.
    5. Build repair plan from audit issues.
    """

    submission = load_submission(submission_dir)
    plan = build_audit_plan(submission)

    issues: list[Issue] = []

    for checker_name in plan.enabled_checker_names():
        checker = CHECKER_REGISTRY.get(checker_name)

        if checker is None:
            issues.append(
                Issue(
                    severity="major",
                    category="unknown_planned_checker",
                    source_file=None,
                    location=checker_name,
                    evidence=f"Audit plan selected unknown checker `{checker_name}`.",
                    reason="The planner selected a checker that is not registered in CHECKER_REGISTRY.",
                    suggestion="Add the checker to CHECKER_REGISTRY or update the planner.",
                    checker="audit_orchestrator.run_agentic_audit",
                )
            )
            continue

        try:
            issues.extend(checker(submission))
        except Exception as exc:
            issues.append(
                Issue(
                    severity="critical",
                    category="checker_runtime_error",
                    source_file=None,
                    location=checker_name,
                    evidence=f"{type(exc).__name__}: {exc}",
                    reason=(
                        f"Checker `{checker_name}` crashed during execution. "
                        "This makes the audit result incomplete."
                    ),
                    suggestion=(
                        "Inspect the checker implementation and add exception-safe handling "
                        "for malformed or incomplete submissions."
                    ),
                    checker="audit_orchestrator.run_agentic_audit",
                )
            )

    result = AuditResult(
        submission_path=str(Path(submission_dir).resolve()),
        issues=sort_issues(issues),
        audit_plan=plan.to_dict(),
    )
    result.finalize()

    repair_plan = build_repair_plan(result.issues, result.decision)
    result.repair_plan = repair_plan.to_dict()

    return result
