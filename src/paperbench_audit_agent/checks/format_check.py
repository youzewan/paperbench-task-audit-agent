from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from paperbench_audit_agent.checks.task_tree_check import flatten_task_tree
from paperbench_audit_agent.loader import REQUIRED_FILES
from paperbench_audit_agent.models import Issue, Submission


ALLOWED_TASK_CATEGORIES = {
    "Code Development",
    "Code Execution",
    "Result Analysis",
}

TEMPLATE_RESIDUE_PATTERNS = [
    r"\bTODO\b",
    r"\bFIXME\b",
    r"\bTBD\b",
    r"\bPLACEHOLDER\b",
    r"\bLorem ipsum\b",
    r"<\s*fill\s*in\s*>",
    r"<\s*insert\s+.*?>",
    r"\{\{\s*.*?\s*\}\}",
]

PATH_TYPO_PATTERNS = [
    {
        "pattern": r"/workspace/sumbission",
        "suggestion": "/workspace/submission",
    },
    {
        "pattern": r"/workspace/submisson",
        "suggestion": "/workspace/submission",
    },
    {
        "pattern": r"/workspaces/submission",
        "suggestion": "/workspace/submission",
    },
    {
        "pattern": r"metrcs\.json",
        "suggestion": "metrics.json",
    },
    {
        "pattern": r"metric\.json",
        "suggestion": "metrics.json",
    },
    {
        "pattern": r"REPORTS\.md",
        "suggestion": "REPORT.md",
    },
]


def run_format_checks(submission: Submission) -> list[Issue]:
    """
    Run general formatting and template-quality checks.

    This checker catches obvious format problems that often appear in benchmark
    packages after repeated editing, copy-paste, or template reuse.
    """

    issues: list[Issue] = []

    issues.extend(check_template_residue(submission))
    issues.extend(check_obvious_path_typos(submission))
    issues.extend(check_duplicate_markdown_paragraphs(submission))
    issues.extend(check_dockerfile_duplicate_from(submission))
    issues.extend(check_task_category_values(submission))
    issues.extend(check_empty_structured_values(submission))

    return issues


def check_template_residue(submission: Submission) -> list[Issue]:
    issues: list[Issue] = []

    for filename in REQUIRED_FILES:
        text = submission.get_text(filename)

        if not text:
            continue

        for pattern in TEMPLATE_RESIDUE_PATTERNS:
            match = re.search(pattern, text, flags=re.IGNORECASE | re.DOTALL)

            if match:
                issues.append(
                    Issue(
                        severity="minor",
                        category="template_residue",
                        source_file=filename,
                        location=filename,
                        evidence=(
                            f"`{filename}` contains template-like residue `{shorten(match.group(0))}`."
                        ),
                        reason=(
                            "Template residue such as TODO, TBD, placeholders, or unresolved braces "
                            "usually indicates the package was not fully cleaned before submission."
                        ),
                        suggestion=(
                            "Replace the placeholder with final task-specific content, or remove the "
                            "template residue if it is not needed."
                        ),
                        checker="format_check.check_template_residue",
                    )
                )
                break

    return issues


def check_obvious_path_typos(submission: Submission) -> list[Issue]:
    issues: list[Issue] = []

    for filename in REQUIRED_FILES:
        text = submission.get_text(filename)

        if not text:
            continue

        for rule in PATH_TYPO_PATTERNS:
            match = re.search(rule["pattern"], text, flags=re.IGNORECASE)

            if match:
                issues.append(
                    Issue(
                        severity="major",
                        category="obvious_path_typo",
                        source_file=filename,
                        location=filename,
                        evidence=(
                            f"`{filename}` contains suspicious path/token `{match.group(0)}`."
                        ),
                        reason=(
                            "Path typos can cause task-rubric-grader misalignment and make submitted "
                            "artifacts impossible to locate during grading."
                        ),
                        suggestion=(
                            f"Replace `{match.group(0)}` with the intended spelling, likely "
                            f"`{rule['suggestion']}`."
                        ),
                        checker="format_check.check_obvious_path_typos",
                    )
                )

    return issues


def check_duplicate_markdown_paragraphs(submission: Submission) -> list[Issue]:
    """
    Detect adjacent duplicate paragraphs in markdown/text files.

    This intentionally only catches consecutive duplicates to avoid false positives
    from legitimate repeated terms.
    """

    issues: list[Issue] = []

    for filename in ["addendum.md", "blacklist.txt"]:
        text = submission.get_text(filename)

        if not text.strip():
            continue

        paragraphs = [
            normalize_space(p)
            for p in re.split(r"\n\s*\n", text)
            if normalize_space(p)
        ]

        for idx in range(1, len(paragraphs)):
            current = paragraphs[idx]
            previous = paragraphs[idx - 1]

            if current == previous and len(current) >= 40:
                issues.append(
                    Issue(
                        severity="minor",
                        category="duplicate_consecutive_paragraph",
                        source_file=filename,
                        location=f"{filename}:paragraph_{idx + 1}",
                        evidence=(
                            f"`{filename}` contains consecutive duplicate paragraph: "
                            f"`{shorten(current)}`."
                        ),
                        reason=(
                            "Consecutive duplicate paragraphs usually indicate copy-paste or template "
                            "cleanup errors."
                        ),
                        suggestion="Remove the duplicated paragraph or merge it if repetition was intended.",
                        checker="format_check.check_duplicate_markdown_paragraphs",
                    )
                )
                break

    return issues


def check_dockerfile_duplicate_from(submission: Submission) -> list[Issue]:
    """
    If a Dockerfile exists, check for repeated FROM lines.

    Dockerfile is optional for the current toy example, so this checker only runs
    when the file is present.
    """

    dockerfile_path = submission.root_dir / "Dockerfile"

    if not dockerfile_path.exists():
        return []

    try:
        text = dockerfile_path.read_text(encoding="utf-8-sig")
    except Exception as exc:
        return [
            Issue(
                severity="minor",
                category="dockerfile_read_error",
                source_file="Dockerfile",
                location=str(dockerfile_path),
                evidence=f"Failed to read Dockerfile: {exc}",
                reason="The Dockerfile exists but could not be inspected as text.",
                suggestion="Save Dockerfile as UTF-8 text and rerun the audit.",
                checker="format_check.check_dockerfile_duplicate_from",
            )
        ]

    from_lines = re.findall(r"^\s*FROM\s+.+$", text, flags=re.IGNORECASE | re.MULTILINE)

    if len(from_lines) <= 1:
        return []

    return [
        Issue(
            severity="major",
            category="duplicate_dockerfile_from",
            source_file="Dockerfile",
            location=str(dockerfile_path),
            evidence=(
                f"Dockerfile contains {len(from_lines)} FROM lines: "
                f"{'; '.join(shorten(line, 80) for line in from_lines)}"
            ),
            reason=(
                "Repeated FROM lines may indicate accidental concatenation of multiple Dockerfile "
                "templates or an unclear multi-stage build. For this benchmark style, duplicate base "
                "environment blocks are often formatting errors."
            ),
            suggestion=(
                "Keep a single clear base image unless a multi-stage Dockerfile is intentionally "
                "designed and documented."
            ),
            checker="format_check.check_dockerfile_duplicate_from",
        )
    ]


def check_task_category_values(submission: Submission) -> list[Issue]:
    issues: list[Issue] = []

    task_tree = submission.get_data("task_tree.json")

    if not isinstance(task_tree, dict):
        return issues

    for record in flatten_task_tree(task_tree):
        node = record["node"]

        if not isinstance(node, dict):
            continue

        task_id = str(node.get("id") or node.get("task_id") or record["path"])

        if "task_category" not in node:
            continue

        value = node.get("task_category")

        if value in (None, ""):
            continue

        value_text = str(value).strip()

        if value_text not in ALLOWED_TASK_CATEGORIES:
            issues.append(
                Issue(
                    severity="major",
                    category="invalid_task_category_value",
                    task_id=task_id,
                    source_file="task_tree.json",
                    location=record["path"],
                    evidence=(
                        f"Task `{task_id}` has task_category `{value_text}`, which is not an allowed value."
                    ),
                    reason=(
                        "task_category should use the fixed category vocabulary so downstream grading "
                        "and reporting can group tasks consistently."
                    ),
                    suggestion=(
                        "Use one of: Code Development, Code Execution, Result Analysis."
                    ),
                    checker="format_check.check_task_category_values",
                )
            )

    return issues


def check_empty_structured_values(submission: Submission) -> list[Issue]:
    """
    Detect empty string values in structured files.

    This is a lightweight quality check. It catches fields that exist but were
    left blank after template editing.
    """

    issues: list[Issue] = []

    for filename in ["task_tree.json", "rubric.json", "metadata.yaml"]:
        data = submission.get_data(filename)

        if data is None:
            continue

        for path, value in walk_values(data, filename):
            if value == "":
                issues.append(
                    Issue(
                        severity="minor",
                        category="empty_string_structured_value",
                        source_file=filename,
                        location=path,
                        evidence=f"`{path}` is an empty string.",
                        reason=(
                            "Empty structured fields often indicate unfinished template editing. "
                            "They can also hide missing task descriptions, criteria, or metadata."
                        ),
                        suggestion=(
                            "Fill this field with final content, or remove the key if it is not needed."
                        ),
                        checker="format_check.check_empty_structured_values",
                    )
                )

    return issues


def walk_values(value: Any, path: str):
    if isinstance(value, dict):
        for key, child in value.items():
            yield from walk_values(child, f"{path}.{key}")
    elif isinstance(value, list):
        for idx, child in enumerate(value):
            yield from walk_values(child, f"{path}[{idx}]")
    else:
        yield path, value


def normalize_space(text: str) -> str:
    return " ".join(str(text).split())


def shorten(text: str, max_length: int = 120) -> str:
    compact = normalize_space(text)

    if len(compact) <= max_length:
        return compact

    return compact[: max_length - 3] + "..."
