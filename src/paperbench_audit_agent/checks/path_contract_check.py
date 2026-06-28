from __future__ import annotations

import re
from typing import Any

from paperbench_audit_agent.models import Issue, Submission


SUBMISSION_PATH_PATTERN = re.compile(r"/workspace/submission/[A-Za-z0-9_./-]+")
BAD_MISSING_SLASH_PATTERN = re.compile(r"(?<!/)workspace/submission/[A-Za-z0-9_./-]+")

STANDARD_PREFIXES = (
    "/workspace/submission/code/",
    "/workspace/submission/outputs/",
)

STANDARD_EXACT_PATHS = {
    "/workspace/submission/metrics.json",
    "/workspace/submission/REPORT.md",
}


def run_path_contract_checks(submission: Submission) -> list[Issue]:
    issues: list[Issue] = []

    task_tree = submission.get_data("task_tree.json")
    rubric_data = submission.get_data("rubric.json")
    grader_text = submission.get_text("grader.py")

    issues.extend(check_task_paths(task_tree))
    issues.extend(check_rubric_paths(rubric_data))
    issues.extend(check_grader_paths(grader_text))

    return issues


def check_task_paths(task_tree: Any) -> list[Issue]:
    issues: list[Issue] = []

    if not isinstance(task_tree, dict):
        return issues

    for record in collect_leaf_tasks(task_tree):
        task_id = record["task_id"]
        text = record["description"]
        path = record["path"]

        for found_path in extract_submission_paths(text):
            if not is_standard_submission_path(found_path):
                issues.append(
                    Issue(
                        severity="major",
                        category="nonstandard_submission_path_in_task",
                        task_id=task_id,
                        source_file="task_tree.json",
                        location=path,
                        evidence=f"Task uses non-standard submission path `{found_path}`.",
                        reason="Task output paths should follow the public artifact contract.",
                        suggestion=(
                            "Use /workspace/submission/code/, /workspace/submission/outputs/, "
                            "/workspace/submission/metrics.json, or /workspace/submission/REPORT.md."
                        ),
                        checker="path_contract_check.check_task_paths",
                    )
                )

        for bad_path in extract_missing_slash_paths(text):
            issues.append(
                Issue(
                    severity="minor",
                    category="missing_leading_slash_submission_path",
                    task_id=task_id,
                    source_file="task_tree.json",
                    location=path,
                    evidence=f"Task path `{bad_path}` is missing the leading slash.",
                    reason="Submission paths should be absolute and start with /workspace/submission/.",
                    suggestion=f"Change `{bad_path}` to `/{bad_path}`.",
                    checker="path_contract_check.check_task_paths",
                )
            )

    return issues


def check_rubric_paths(rubric_data: Any) -> list[Issue]:
    issues: list[Issue] = []

    for record in collect_rubric_records(rubric_data):
        task_id = record.get("task_id")
        criterion = record.get("criterion", "")
        location = record.get("location", "rubric.json")

        for found_path in extract_submission_paths(criterion):
            if not is_standard_submission_path(found_path):
                issues.append(
                    Issue(
                        severity="major",
                        category="nonstandard_submission_path_in_rubric",
                        task_id=task_id,
                        source_file="rubric.json",
                        location=location,
                        evidence=f"Rubric uses non-standard submission path `{found_path}`.",
                        reason="Rubric paths should match the public artifact contract.",
                        suggestion="Move the checked artifact under a standard submission path or update the task contract.",
                        checker="path_contract_check.check_rubric_paths",
                    )
                )

    return issues


def check_grader_paths(grader_text: str) -> list[Issue]:
    issues: list[Issue] = []

    if not grader_text.strip():
        return issues

    for found_path in extract_submission_paths(grader_text):
        if not is_standard_submission_path(found_path):
            issues.append(
                Issue(
                    severity="major",
                    category="nonstandard_submission_path_in_grader",
                    source_file="grader.py",
                    location="grader.py",
                    evidence=f"grader.py uses non-standard submission path `{found_path}`.",
                    reason="The grader should read only from standard disclosed submission artifact paths.",
                    suggestion="Move this grader check to a standard path or disclose and justify the path contract.",
                    checker="path_contract_check.check_grader_paths",
                )
            )

    suspicious_external_paths = [
        "/mnt/data",
        "/home/oai",
        "/root",
        "/tmp",
        "/workspace/paper",
        "/workspace/data",
    ]

    for external_path in suspicious_external_paths:
        if external_path in grader_text:
            issues.append(
                Issue(
                    severity="major",
                    category="grader_external_path_risk",
                    source_file="grader.py",
                    location="grader.py",
                    evidence=f"grader.py references external path `{external_path}`.",
                    reason="A grader should not depend on private, temporary, or undisclosed external locations.",
                    suggestion="Use only disclosed submission artifacts and documented benchmark resources.",
                    checker="path_contract_check.check_grader_paths",
                )
            )

    return issues


def is_standard_submission_path(path: str) -> bool:
    cleaned = path.rstrip(".,);:]")

    if cleaned in STANDARD_EXACT_PATHS:
        return True

    return any(cleaned.startswith(prefix) for prefix in STANDARD_PREFIXES)


def extract_submission_paths(text: str) -> set[str]:
    return {match.rstrip(".,);:]") for match in SUBMISSION_PATH_PATTERN.findall(text or "")}


def extract_missing_slash_paths(text: str) -> set[str]:
    return {match.rstrip(".,);:]") for match in BAD_MISSING_SLASH_PATTERN.findall(text or "")}


def collect_leaf_tasks(task_tree: dict[str, Any]) -> list[dict[str, str]]:
    records: list[dict[str, str]] = []

    def visit(node: Any, path: str) -> None:
        if not isinstance(node, dict):
            return

        children = get_children(node)

        if children:
            for index, child in enumerate(children):
                child_id = ""
                if isinstance(child, dict):
                    child_id = str(child.get("id") or child.get("task_id") or index)
                else:
                    child_id = str(index)
                visit(child, f"{path}/{child_id}")
            return

        task_id = str(node.get("id") or node.get("task_id") or path)
        description = get_text_from_node(node)

        records.append(
            {
                "task_id": task_id,
                "description": description,
                "path": path,
            }
        )

    root_id = str(task_tree.get("id") or "root")
    visit(task_tree, root_id)

    return records


def collect_rubric_records(rubric_data: Any) -> list[dict[str, str]]:
    records: list[dict[str, str]] = []

    def visit(item: Any, location: str) -> None:
        if isinstance(item, list):
            for index, child in enumerate(item):
                visit(child, f"{location}[{index}]")
            return

        if not isinstance(item, dict):
            return

        task_id = item.get("task_id") or item.get("id")
        criterion = (
            item.get("criterion")
            or item.get("criteria")
            or item.get("requirement")
            or item.get("requirements")
            or item.get("description")
            or ""
        )

        if isinstance(criterion, str) and criterion.strip():
            records.append(
                {
                    "task_id": str(task_id or ""),
                    "criterion": criterion.strip(),
                    "location": location,
                }
            )

        for key in ("criteria", "rubrics", "sub_tasks", "subtasks", "children"):
            value = item.get(key)
            if isinstance(value, (list, dict)):
                visit(value, f"{location}.{key}")

    visit(rubric_data, "rubric")

    return records


def get_children(node: dict[str, Any]) -> list[Any]:
    for key in ("sub_tasks", "subtasks", "children"):
        value = node.get(key)
        if isinstance(value, list):
            return value
    return []


def get_text_from_node(node: dict[str, Any]) -> str:
    parts: list[str] = []

    for key in ("description", "task", "requirement", "requirements"):
        value = node.get(key)
        if isinstance(value, str):
            parts.append(value)

    return "\n".join(parts)
