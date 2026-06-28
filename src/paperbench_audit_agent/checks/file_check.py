from __future__ import annotations

from paperbench_audit_agent.loader import REQUIRED_FILES
from paperbench_audit_agent.models import Issue, Submission


def check_required_files(submission: Submission) -> list[Issue]:
    """
    Check whether all required submission files exist.

    This is the most basic audit check.
    It does not parse file content; it only checks file existence.
    """

    issues: list[Issue] = []

    for filename in REQUIRED_FILES:
        loaded_file = submission.get_file(filename)

        if loaded_file is None or not loaded_file.exists:
            issues.append(
                Issue(
                    severity="critical",
                    category="missing_required_file",
                    source_file=filename,
                    location=str(submission.root_dir / filename),
                    evidence=f"Required file `{filename}` is missing.",
                    reason=(
                        f"The submission does not include `{filename}`, "
                        "so the audit cannot fully verify task design, rubric alignment, "
                        "grader behavior, or submission metadata."
                    ),
                    suggestion=(
                        f"Add `{filename}` to the submission package. "
                        "If this file is intentionally omitted, update the project contract "
                        "so the required file list is explicit and consistent."
                    ),
                    checker="file_check.check_required_files",
                )
            )

    return issues


def check_empty_required_files(submission: Submission) -> list[Issue]:
    """
    Check whether required files are empty.

    Empty files are different from missing files:
    - missing file = critical
    - empty file = major
    """

    issues: list[Issue] = []

    for filename in REQUIRED_FILES:
        loaded_file = submission.get_file(filename)

        if loaded_file is None or not loaded_file.exists:
            continue

        text = loaded_file.text

        if text is not None and not text.strip():
            issues.append(
                Issue(
                    severity="major",
                    category="empty_required_file",
                    source_file=filename,
                    location=str(loaded_file.path),
                    evidence=f"Required file `{filename}` exists but is empty.",
                    reason=(
                        f"`{filename}` is present but contains no usable content. "
                        "This prevents the audit from checking the corresponding part "
                        "of the task package."
                    ),
                    suggestion=(
                        f"Fill `{filename}` with the required content, or remove it "
                        "from the required-file contract if it is not actually needed."
                    ),
                    checker="file_check.check_empty_required_files",
                )
            )

    return issues


def run_file_checks(submission: Submission) -> list[Issue]:
    """
    Run all file-level checks.
    """

    issues: list[Issue] = []
    issues.extend(check_required_files(submission))
    issues.extend(check_empty_required_files(submission))
    return issues