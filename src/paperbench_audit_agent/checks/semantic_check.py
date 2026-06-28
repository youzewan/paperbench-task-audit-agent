from __future__ import annotations

from typing import Any

from paperbench_audit_agent.checks.alignment_check import collect_rubric_records
from paperbench_audit_agent.checks.task_tree_check import (
    flatten_task_tree,
    get_description,
    is_leaf_node,
)
from paperbench_audit_agent.models import Issue, Submission
from paperbench_audit_agent.semantic.semantic_models import normalize_risk_to_severity
from paperbench_audit_agent.semantic.semantic_reviewer import SemanticReviewer


def run_semantic_checks(submission: Submission) -> list[Issue]:
    """
    Run optional LLM-assisted semantic checks.

    If OPENAI_API_KEY is not set, this checker returns an empty list.
    """

    reviewer = SemanticReviewer()

    if not reviewer.available():
        return []

    task_tree = submission.get_data("task_tree.json")
    rubric_data = submission.get_data("rubric.json")
    grader_text = submission.get_text("grader.py")
    paper_context = build_paper_context(submission)

    if not isinstance(task_tree, dict):
        return []

    leaf_tasks = collect_leaf_tasks(task_tree)
    rubric_by_task = collect_rubric_by_task(rubric_data)

    issues: list[Issue] = []

    for task in leaf_tasks:
        task_id = task["task_id"]
        task_description = task["description"]
        rubric_criterion = rubric_by_task.get(task_id, "")

        core_review = reviewer.review_core_relevance(
            paper_context=paper_context,
            task_id=task_id,
            task_description=task_description,
            rubric_criterion=rubric_criterion,
        )
        issue = semantic_review_to_issue(
            review=core_review,
            task_id=task_id,
            source_file="task_tree.json",
            location=task["path"],
            checker="semantic_check.core_relevance",
        )
        if issue:
            issues.append(issue)

        if rubric_criterion:
            alignment_review = reviewer.review_task_rubric_alignment(
                task_id=task_id,
                task_description=task_description,
                rubric_criterion=rubric_criterion,
            )
            issue = semantic_review_to_issue(
                review=alignment_review,
                task_id=task_id,
                source_file="rubric.json",
                location=f"rubric task_id={task_id}",
                checker="semantic_check.task_rubric_alignment",
            )
            if issue:
                issues.append(issue)

            grader_review = reviewer.review_grader_validity(
                task_id=task_id,
                task_description=task_description,
                rubric_criterion=rubric_criterion,
                grader_excerpt=grader_text,
            )
            issue = semantic_review_to_issue(
                review=grader_review,
                task_id=task_id,
                source_file="grader.py",
                location="grader.py",
                checker="semantic_check.grader_validity",
            )
            if issue:
                issues.append(issue)

    return issues


def collect_leaf_tasks(task_tree: dict[str, Any]) -> list[dict[str, str]]:
    records: list[dict[str, str]] = []

    for record in flatten_task_tree(task_tree):
        node = record["node"]

        if not isinstance(node, dict):
            continue

        if not is_leaf_node(node):
            continue

        task_id = str(node.get("id") or node.get("task_id") or record["path"])

        records.append(
            {
                "task_id": task_id,
                "description": get_description(node),
                "path": record["path"],
            }
        )

    return records


def collect_rubric_by_task(rubric_data: Any) -> dict[str, str]:
    records = collect_rubric_records(rubric_data)
    result: dict[str, str] = {}

    for record in records:
        task_id = record["task_id"]
        criterion = record["criterion"]

        if task_id not in result:
            result[task_id] = criterion
        else:
            result[task_id] += "\n" + criterion

    return result


def build_paper_context(submission: Submission) -> str:
    metadata = submission.get_data("metadata.yaml")
    addendum = submission.get_text("addendum.md")

    metadata_text = ""

    if isinstance(metadata, dict):
        title = metadata.get("paper_title", "")
        venue = metadata.get("venue", "")
        metadata_text = f"Paper title: {title}\nVenue: {venue}"

    return metadata_text + "\n\nAddendum:\n" + addendum


def semantic_review_to_issue(
    review,
    task_id: str,
    source_file: str,
    location: str,
    checker: str,
) -> Issue | None:
    if review is None:
        return None

    if not review.is_problematic:
        return None

    if review.risk_level == "none":
        return None

    if review.confidence < 0.55:
        return None

    severity = normalize_risk_to_severity(review.risk_level)

    return Issue(
        severity=severity,  # type: ignore[arg-type]
        category=review.category,
        task_id=task_id,
        source_file=source_file,
        location=location,
        evidence=review.evidence,
        reason=review.reason,
        suggestion=review.suggestion,
        checker=checker,
    )
