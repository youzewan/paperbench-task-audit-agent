from __future__ import annotations

from typing import Any

from paperbench_audit_agent.models import Issue, Submission


STRUCTURED_FILES: list[str] = [
    "task_tree.json",
    "rubric.json",
    "metadata.yaml",
]


def check_parse_errors(submission: Submission) -> list[Issue]:
    """
    Check whether JSON/YAML files have parse errors.
    """

    issues: list[Issue] = []

    for filename in STRUCTURED_FILES:
        loaded_file = submission.get_file(filename)

        if loaded_file is None or not loaded_file.exists:
            continue

        if loaded_file.parse_error:
            issues.append(
                Issue(
                    severity="critical",
                    category="structured_file_parse_error",
                    source_file=filename,
                    location=str(loaded_file.path),
                    evidence=loaded_file.parse_error,
                    reason=(
                        f"`{filename}` cannot be parsed, so the audit cannot reliably "
                        "inspect its task structure, rubric criteria, or metadata fields."
                    ),
                    suggestion=(
                        f"Fix the syntax error in `{filename}`. For JSON files, check "
                        "for trailing commas, missing quotes, invalid escaping, or "
                        "unmatched brackets. For YAML files, check indentation and colon usage."
                    ),
                    checker="schema_check.check_parse_errors",
                )
            )

    return issues


def check_empty_structured_data(submission: Submission) -> list[Issue]:
    """
    Check whether parsed JSON/YAML data is empty.
    """

    issues: list[Issue] = []

    for filename in STRUCTURED_FILES:
        loaded_file = submission.get_file(filename)

        if loaded_file is None or not loaded_file.exists:
            continue

        if loaded_file.parse_error:
            continue

        data = loaded_file.data

        if data is None or data == {} or data == []:
            issues.append(
                Issue(
                    severity="major",
                    category="empty_structured_file",
                    source_file=filename,
                    location=str(loaded_file.path),
                    evidence=f"`{filename}` parses successfully but contains no usable structured data.",
                    reason=(
                        f"`{filename}` is syntactically valid but empty or null. "
                        "This prevents the audit from checking the relevant contract."
                    ),
                    suggestion=(
                        f"Fill `{filename}` with the required structured content. "
                        "If the file is not needed, remove it from the required-file contract."
                    ),
                    checker="schema_check.check_empty_structured_data",
                )
            )

    return issues


def check_top_level_type(submission: Submission) -> list[Issue]:
    """
    Check whether the top-level data type is plausible.

    Expected:
    - task_tree.json: dict
    - rubric.json: dict or list
    - metadata.yaml: dict
    """

    issues: list[Issue] = []

    expectations: dict[str, tuple[type, ...]] = {
        "task_tree.json": (dict,),
        "rubric.json": (dict, list),
        "metadata.yaml": (dict,),
    }

    for filename, expected_types in expectations.items():
        loaded_file = submission.get_file(filename)

        if loaded_file is None or not loaded_file.exists:
            continue

        if loaded_file.parse_error:
            continue

        data: Any = loaded_file.data

        if data is None:
            continue

        if not isinstance(data, expected_types):
            expected_names = ", ".join(t.__name__ for t in expected_types)
            actual_name = type(data).__name__

            issues.append(
                Issue(
                    severity="major",
                    category="unexpected_top_level_schema",
                    source_file=filename,
                    location=str(loaded_file.path),
                    evidence=(
                        f"`{filename}` top-level type is `{actual_name}`, "
                        f"but expected one of: {expected_names}."
                    ),
                    reason=(
                        f"The top-level structure of `{filename}` is not compatible "
                        "with the expected PaperBench-style package layout."
                    ),
                    suggestion=(
                        f"Change `{filename}` so its top-level structure matches the expected type. "
                        "For task_tree.json and metadata.yaml, use an object/dictionary."
                    ),
                    checker="schema_check.check_top_level_type",
                )
            )

    return issues


def check_minimal_required_keys(submission: Submission) -> list[Issue]:
    """
    Check minimal required keys for structured files.

    This is intentionally lightweight.
    More detailed structural checks will be handled by task_tree_check.py and metadata_check.py.
    """

    issues: list[Issue] = []

    task_tree = submission.get_data("task_tree.json")
    if isinstance(task_tree, dict):
        for key in ["id", "description"]:
            if key not in task_tree:
                issues.append(
                    Issue(
                        severity="major",
                        category="missing_minimal_task_tree_key",
                        source_file="task_tree.json",
                        location="task_tree.json",
                        evidence=f"Top-level task_tree.json is missing key `{key}`.",
                        reason=(
                            "The task tree root node should expose at least an id and a description "
                            "so the audit can identify the root task and its stated scope."
                        ),
                        suggestion=(
                            f"Add `{key}` to the top-level object in task_tree.json."
                        ),
                        checker="schema_check.check_minimal_required_keys",
                    )
                )

    metadata = submission.get_data("metadata.yaml")
    if isinstance(metadata, dict):
        for key in ["paper_title", "venue"]:
            if key not in metadata:
                issues.append(
                    Issue(
                        severity="minor",
                        category="missing_minimal_metadata_key",
                        source_file="metadata.yaml",
                        location="metadata.yaml",
                        evidence=f"metadata.yaml is missing key `{key}`.",
                        reason=(
                            "The metadata file should identify the paper and venue so the audit "
                            "can later check topic eligibility and submission context."
                        ),
                        suggestion=f"Add `{key}` to metadata.yaml.",
                        checker="schema_check.check_minimal_required_keys",
                    )
                )

    return issues


def run_schema_checks(submission: Submission) -> list[Issue]:
    """
    Run all schema-level checks.
    """

    issues: list[Issue] = []
    issues.extend(check_parse_errors(submission))
    issues.extend(check_empty_structured_data(submission))
    issues.extend(check_top_level_type(submission))
    issues.extend(check_minimal_required_keys(submission))
    return issues
