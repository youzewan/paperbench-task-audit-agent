from __future__ import annotations

from collections import defaultdict
from dataclasses import asdict, dataclass, field
from typing import Any

from paperbench_audit_agent.models import Issue


CATEGORY_TO_REPAIR_AREA = {
    "missing_required_file": "package_completeness",
    "empty_required_file": "package_completeness",
    "structured_file_parse_error": "schema_and_format",
    "unexpected_top_level_schema": "schema_and_format",
    "duplicate_task_id": "task_tree_structure",
    "internal_node_has_scoring_fields": "task_tree_structure",
    "internal_node_has_leaf_category": "task_tree_structure",
    "leaf_missing_output_contract": "output_contract",
    "rubric_references_unknown_task": "task_rubric_alignment",
    "leaf_task_missing_rubric": "task_rubric_alignment",
    "rubric_hidden_artifact_requirement": "hidden_requirement",
    "grader_hidden_path_check": "hidden_requirement",
    "grader_hidden_metrics_field": "hidden_requirement",
    "overbroad_leaf_path_contract": "output_contract",
    "nonstandard_submission_path_in_task": "output_contract",
    "nonstandard_submission_path_in_rubric": "output_contract",
    "non_core_environment_setup_task": "non_core_scoring_task",
    "non_core_resource_download_or_loading_task": "non_core_scoring_task",
    "non_core_smoke_or_sanity_test_task": "non_core_scoring_task",
    "non_core_bookkeeping_or_step_detection_task": "non_core_scoring_task",
    "invalid_self_attestation_compliance_task": "invalid_compliance_design",
    "grader_hardcoded_pass_risk": "grader_validity",
    "grader_subprocess_missing_timeout": "grader_safety",
    "grader_network_access_risk": "grader_safety",
    "grader_broad_exception_allows_pass": "grader_validity",
    "invalid_pinned_commit_sha": "metadata_and_blacklist",
    "invalid_metadata_category": "metadata_and_blacklist",
    "author_repo_not_in_blacklist": "metadata_and_blacklist",
    "unsupported_cuda_13_signal": "metadata_and_blacklist",
    "template_residue": "format_cleanup",
    "obvious_path_typo": "format_cleanup",
    "duplicate_dockerfile_from": "format_cleanup",
}


AREA_PRIORITY = {
    "package_completeness": 10,
    "schema_and_format": 20,
    "task_tree_structure": 30,
    "hidden_requirement": 40,
    "task_rubric_alignment": 50,
    "output_contract": 60,
    "non_core_scoring_task": 70,
    "invalid_compliance_design": 80,
    "grader_validity": 90,
    "grader_safety": 100,
    "metadata_and_blacklist": 110,
    "format_cleanup": 120,
    "other": 999,
}


@dataclass(slots=True)
class RepairAction:
    area: str
    priority: int
    severity: str
    issue_count: int
    affected_files: list[str] = field(default_factory=list)
    affected_tasks: list[str] = field(default_factory=list)
    evidence_summary: list[str] = field(default_factory=list)
    recommended_actions: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class RepairPlan:
    decision: str
    summary: dict[str, Any]
    actions: list[RepairAction] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "decision": self.decision,
            "summary": self.summary,
            "actions": [action.to_dict() for action in self.actions],
        }


def build_repair_plan(issues: list[Issue], decision: str) -> RepairPlan:
    """
    Convert audit issues into a grouped repair plan.

    The repair plan is intentionally issue-driven:
    it does not modify files automatically. It gives a safe, reviewable repair roadmap.
    """

    grouped: dict[str, list[Issue]] = defaultdict(list)

    for issue in issues:
        area = CATEGORY_TO_REPAIR_AREA.get(issue.category, "other")

        if area == "other" and issue.category.startswith("rubric_non_core_"):
            area = "non_core_scoring_task"

        if area == "other" and issue.category.startswith("semantic_"):
            area = "semantic_review"

        grouped[area].append(issue)

    actions: list[RepairAction] = []

    for area, area_issues in grouped.items():
        action = RepairAction(
            area=area,
            priority=AREA_PRIORITY.get(area, 500),
            severity=max_severity(area_issues),
            issue_count=len(area_issues),
            affected_files=sorted(
                {
                    issue.source_file
                    for issue in area_issues
                    if issue.source_file
                }
            ),
            affected_tasks=sorted(
                {
                    issue.task_id
                    for issue in area_issues
                    if issue.task_id
                }
            ),
            evidence_summary=[
                issue.evidence
                for issue in area_issues[:5]
            ],
            recommended_actions=recommend_actions_for_area(area, area_issues),
        )
        actions.append(action)

    actions.sort(key=lambda action: action.priority)

    summary = {
        "total_issue_count": len(issues),
        "critical_count": sum(1 for issue in issues if issue.severity == "critical"),
        "major_count": sum(1 for issue in issues if issue.severity == "major"),
        "minor_count": sum(1 for issue in issues if issue.severity == "minor"),
        "repair_area_count": len(actions),
    }

    return RepairPlan(
        decision=decision,
        summary=summary,
        actions=actions,
    )


def max_severity(issues: list[Issue]) -> str:
    order = {
        "info": 0,
        "minor": 1,
        "major": 2,
        "critical": 3,
    }

    if not issues:
        return "info"

    return max(
        (issue.severity for issue in issues),
        key=lambda severity: order.get(severity, 0),
    )


def recommend_actions_for_area(area: str, issues: list[Issue]) -> list[str]:
    if area == "package_completeness":
        return [
            "Restore all required package files before reviewing deeper task quality.",
            "Make sure task_tree.json, rubric.json, grader.py, metadata.yaml, addendum.md, and blacklist.txt are present and non-empty.",
        ]

    if area == "schema_and_format":
        return [
            "Fix JSON/YAML syntax first, because downstream audit checks depend on parsed structured data.",
            "Check for UTF-8 BOM, trailing commas, indentation errors, missing quotes, and malformed top-level objects.",
        ]

    if area == "task_tree_structure":
        return [
            "Make parent nodes organizational only, and move scoring/category fields to leaf tasks.",
            "Ensure every leaf task has a unique ID and a clear, concrete description.",
            "Keep root-level branches reviewable and avoid excessive leaf counts under one branch.",
        ]

    if area == "hidden_requirement":
        return [
            "For each hidden artifact, choose one of two fixes: disclose it naturally in the task description, or remove it from rubric/grader checks.",
            "Do not let the grader or rubric check files, fields, functions, or paths that are not publicly required.",
            "After editing, rerun the audit to confirm task-rubric-grader alignment.",
        ]

    if area == "task_rubric_alignment":
        return [
            "Make sure every scorable leaf task has a matching rubric criterion.",
            "Remove orphan rubric criteria that reference nonexistent task IDs.",
            "Ensure each rubric criterion checks the same deliverable and behavior described by its corresponding task.",
        ]

    if area == "output_contract":
        return [
            "Use standard artifact paths: /workspace/submission/code/, /workspace/submission/outputs/, /workspace/submission/metrics.json, and /workspace/submission/REPORT.md.",
            "Do not list all possible output paths in every leaf task. Each leaf should only name the artifact it actually requires.",
            "Fix path casing and spelling so grader paths exactly match task/rubric paths.",
        ]

    if area == "non_core_scoring_task":
        return [
            "Move environment setup, dataset download, checkpoint loading, and smoke-test requirements into addendum, Dockerfile, or a global resource contract.",
            "Rewrite scored leaves so they focus on paper-core implementation, experiment execution, metrics, ablations, or result analysis.",
            "If a resource requirement is necessary, keep it as a prerequisite rather than assigning task credit to downloading or loading it.",
        ]

    if area == "invalid_compliance_design":
        return [
            "Remove self-attestation requirements such as asking the agent to declare it did not use official repositories or blocked sources.",
            "Handle blocked-source compliance through blacklist configuration, environment controls, logs, or grader-side evidence instead.",
            "Do not score claims that cannot be independently verified.",
        ]

    if area == "grader_validity":
        return [
            "Replace hardcoded pass logic with artifact-dependent checks.",
            "Make the grader validate the actual task requirement, not just file existence.",
            "Add checks for expected fields, metric values, function behavior, report content, or output schemas where appropriate.",
        ]

    if area == "grader_safety":
        return [
            "Remove network access from grader.py.",
            "Add explicit timeouts to every subprocess call.",
            "Convert unexpected exceptions into safe grading failures with clear diagnostic messages.",
        ]

    if area == "metadata_and_blacklist":
        return [
            "Use a 40-character hexadecimal pinned_commit_sha.",
            "Use allowed category values only.",
            "Include the author or official repository in blacklist.txt when applicable.",
            "Avoid unsupported environment signals such as CUDA 13 unless explicitly approved and documented.",
        ]

    if area == "format_cleanup":
        return [
            "Remove TODO, TBD, placeholder text, repeated paragraphs, and template residue.",
            "Fix obvious path typos and duplicate Dockerfile blocks.",
            "Rerun the audit after cleanup to ensure no formatting issue remains.",
        ]

    if area == "semantic_review":
        return [
            "Review the LLM-assisted semantic findings manually before applying changes.",
            "Use semantic findings to improve task core relevance, rubric specificity, and grader validity.",
            "Keep deterministic rule findings as the primary evidence when both rule and semantic findings overlap.",
        ]

    return [
        "Review the issue evidence and suggestion fields.",
        "Apply the smallest change that resolves the issue without introducing hidden requirements.",
        "Rerun the audit after changes.",
    ]
