from __future__ import annotations

import re
from typing import Any

from paperbench_audit_agent.models import Issue, Submission


CHILD_KEYS = ("sub_tasks", "subtasks", "children")

ARTIFACT_PATTERN = re.compile(
    r"(?<![\w.-])[\w.-]+\.(?:json|yaml|yml|py|md|csv|txt|pt|pth|pkl)(?![\w.-])"
)

SUBMISSION_PATH_PATTERN = re.compile(
    r"/workspace/submission/[A-Za-z0-9_./-]+"
)

METRICS_FIELD_PATTERN = re.compile(
    r"""["']([A-Za-z_][A-Za-z0-9_]*)["']\s+in\s+metrics"""
)


def run_alignment_checks(submission: Submission) -> list[Issue]:
    issues: list[Issue] = []

    task_tree = submission.get_data("task_tree.json")
    rubric_data = submission.get_data("rubric.json")
    grader_text = submission.get_text("grader.py")

    if not isinstance(task_tree, dict):
        return issues

    leaf_tasks = collect_leaf_tasks(task_tree)
    leaf_by_id = {task["task_id"]: task for task in leaf_tasks}
    leaf_ids = set(leaf_by_id)

    rubric_records = collect_rubric_records(rubric_data)
    rubric_by_task = group_rubric_by_task(rubric_records)

    issues.extend(check_rubric_references_unknown_task(rubric_records, leaf_ids))
    issues.extend(check_leaf_tasks_have_rubrics(leaf_tasks, rubric_by_task))
    issues.extend(check_rubric_hidden_artifacts(rubric_records, leaf_by_id))
    issues.extend(check_grader_hidden_paths(grader_text, leaf_by_id, rubric_by_task))
    issues.extend(check_grader_hidden_metrics_fields(grader_text, leaf_by_id, rubric_by_task))

    return issues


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
    """
    Collect rubric records from several common rubric shapes.

    Supported examples:
    - {"criteria": [{"task_id": "...", "criterion": "..."}]}
    - [{"task_id": "...", "criterion": "..."}]
    - recursive nodes with sub_tasks / children
    """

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

        if task_id and isinstance(criterion, str) and criterion.strip():
            records.append(
                {
                    "task_id": str(task_id),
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


def group_rubric_by_task(records: list[dict[str, str]]) -> dict[str, str]:
    grouped: dict[str, str] = {}

    for record in records:
        task_id = record["task_id"]
        criterion = record["criterion"]

        if task_id not in grouped:
            grouped[task_id] = criterion
        else:
            grouped[task_id] += "\n" + criterion

    return grouped


def check_rubric_references_unknown_task(
    rubric_records: list[dict[str, str]],
    leaf_ids: set[str],
) -> list[Issue]:
    issues: list[Issue] = []

    for record in rubric_records:
        task_id = record["task_id"]

        if task_id not in leaf_ids:
            issues.append(
                Issue(
                    severity="major",
                    category="rubric_references_unknown_task",
                    task_id=task_id,
                    source_file="rubric.json",
                    location=record.get("location", "rubric.json"),
                    evidence=f"Rubric references task_id `{task_id}`, but no matching leaf task exists.",
                    reason="A rubric criterion cannot be reliably applied if it points to a nonexistent task.",
                    suggestion="Update the rubric task_id to match a real leaf task or remove the orphan criterion.",
                    checker="alignment_check.check_rubric_references_unknown_task",
                )
            )

    return issues


def check_leaf_tasks_have_rubrics(
    leaf_tasks: list[dict[str, str]],
    rubric_by_task: dict[str, str],
) -> list[Issue]:
    issues: list[Issue] = []

    for task in leaf_tasks:
        task_id = task["task_id"]

        if task_id not in rubric_by_task:
            issues.append(
                Issue(
                    severity="major",
                    category="leaf_task_missing_rubric",
                    task_id=task_id,
                    source_file="rubric.json",
                    location=task["path"],
                    evidence=f"Leaf task `{task_id}` has no matching rubric criterion.",
                    reason="Every scored leaf task needs a public rubric criterion.",
                    suggestion="Add a rubric criterion for this task or remove the task from the scorable tree.",
                    checker="alignment_check.check_leaf_tasks_have_rubrics",
                )
            )

    return issues


def check_rubric_hidden_artifacts(
    rubric_records: list[dict[str, str]],
    leaf_by_id: dict[str, dict[str, str]],
) -> list[Issue]:
    issues: list[Issue] = []

    for record in rubric_records:
        task_id = record["task_id"]

        if task_id not in leaf_by_id:
            continue

        task_text = leaf_by_id[task_id]["description"]
        criterion = record["criterion"]

        task_refs = extract_artifact_refs(task_text)
        rubric_refs = extract_artifact_refs(criterion)

        hidden_refs = sorted(rubric_refs - task_refs)

        for hidden_ref in hidden_refs:
            issues.append(
                Issue(
                    severity="major",
                    category="rubric_hidden_artifact_requirement",
                    task_id=task_id,
                    source_file="rubric.json",
                    location=record.get("location", "rubric.json"),
                    evidence=f"Rubric checks `{hidden_ref}`, but the task description does not disclose this artifact.",
                    reason="The rubric introduces a file/path requirement that the agent was not publicly asked to produce.",
                    suggestion="Either add this artifact requirement naturally to the task description or remove it from the rubric.",
                    checker="alignment_check.check_rubric_hidden_artifacts",
                )
            )

    return issues


def check_grader_hidden_paths(
    grader_text: str,
    leaf_by_id: dict[str, dict[str, str]],
    rubric_by_task: dict[str, str],
) -> list[Issue]:
    issues: list[Issue] = []

    if not grader_text.strip():
        return issues

    disclosed_text = "\n".join(
        [task["description"] for task in leaf_by_id.values()]
        + list(rubric_by_task.values())
    )

    disclosed_refs = extract_artifact_refs(disclosed_text)
    grader_refs = extract_artifact_refs(grader_text)

    hidden_refs = sorted(
        ref
        for ref in grader_refs - disclosed_refs
        if ref.startswith("/workspace/submission/") or ref.endswith((".json", ".yaml", ".yml", ".py", ".md", ".csv", ".txt"))
    )

    for hidden_ref in hidden_refs:
        issues.append(
            Issue(
                severity="major",
                category="grader_hidden_path_check",
                source_file="grader.py",
                location="grader.py",
                evidence=f"grader.py references `{hidden_ref}`, but this artifact is not disclosed by task/rubric text.",
                reason="The grader should not require hidden files, fields, functions, or paths.",
                suggestion="Disclose the artifact requirement in the task/rubric or remove the hidden grader check.",
                checker="alignment_check.check_grader_hidden_paths",
            )
        )

    return issues


def check_grader_hidden_metrics_fields(
    grader_text: str,
    leaf_by_id: dict[str, dict[str, str]],
    rubric_by_task: dict[str, str],
) -> list[Issue]:
    issues: list[Issue] = []

    if "metrics" not in grader_text:
        return issues

    disclosed_text = "\n".join(
        [task["description"] for task in leaf_by_id.values()]
        + list(rubric_by_task.values())
    ).lower()

    for field in sorted(set(METRICS_FIELD_PATTERN.findall(grader_text))):
        if field.lower() not in disclosed_text:
            issues.append(
                Issue(
                    severity="major",
                    category="grader_hidden_metrics_field",
                    source_file="grader.py",
                    location="grader.py",
                    evidence=f"grader.py checks metrics field `{field}`, but this field is not disclosed by task/rubric text.",
                    reason="Metric fields checked by the grader must be publicly specified.",
                    suggestion="Add the metrics field requirement to the task/rubric or remove the hidden field check.",
                    checker="alignment_check.check_grader_hidden_metrics_fields",
                )
            )

    return issues


def extract_artifact_refs(text: str) -> set[str]:
    refs: set[str] = set()

    for match in SUBMISSION_PATH_PATTERN.findall(text or ""):
        cleaned = match.rstrip(".,);:]")
        refs.add(cleaned)

        # Also add basename so /workspace/submission/code/model.py
        # and model.py are treated as the same disclosed artifact.
        basename = cleaned.split("/")[-1]
        if basename:
            refs.add(basename)

    for match in ARTIFACT_PATTERN.findall(text or ""):
        refs.add(match.rstrip(".,);:]"))

    return refs


def get_children(node: dict[str, Any]) -> list[Any]:
    for key in CHILD_KEYS:
        value = node.get(key)
        if isinstance(value, list):
            return value
    return []


def get_text_from_node(node: dict[str, Any]) -> str:
    parts: list[str] = []

    for key in ("description", "task", "requirement", "requirements", "criterion", "criteria"):
        value = node.get(key)

        if isinstance(value, str):
            parts.append(value)

    return "\n".join(parts)
