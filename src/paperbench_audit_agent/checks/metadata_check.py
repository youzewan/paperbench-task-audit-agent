from __future__ import annotations

import re
from typing import Any

from paperbench_audit_agent.models import Issue, Submission


COMMIT_SHA_PATTERN = re.compile(r"^[a-fA-F0-9]{40}$")

URL_PATTERN = re.compile(
    r"https?://[^\s]+",
    flags=re.IGNORECASE,
)

ALLOWED_TASK_CATEGORIES = {
    "Code Development",
    "Code Execution",
    "Result Analysis",
}

TOP_VENUE_KEYWORDS = [
    "ICML",
    "NeurIPS",
    "ICLR",
    "ACL",
    "EMNLP",
    "CVPR",
    "AAAI",
]


def run_metadata_checks(submission: Submission) -> list[Issue]:
    """
    Run metadata and blacklist checks.

    This checker does not verify facts online.
    It only checks local metadata consistency, formatting, and common PaperBench-style contract issues.
    """

    issues: list[Issue] = []

    metadata = submission.get_data("metadata.yaml")
    blacklist_text = submission.get_text("blacklist.txt")
    addendum_text = submission.get_text("addendum.md")

    if not isinstance(metadata, dict):
        return issues

    issues.extend(check_required_metadata_fields(metadata))
    issues.extend(check_pinned_commit_sha(metadata))
    issues.extend(check_categories(metadata))
    issues.extend(check_internal_tree_key(metadata))
    issues.extend(check_venue(metadata))
    issues.extend(check_cuda_version(metadata, addendum_text))
    issues.extend(check_blacklist_content(blacklist_text))
    issues.extend(check_author_repo_blacklisted(metadata, blacklist_text))

    return issues


def check_required_metadata_fields(metadata: dict[str, Any]) -> list[Issue]:
    issues: list[Issue] = []

    required_fields = [
        "paper_title",
        "venue",
        "pinned_commit_sha",
    ]

    for field in required_fields:
        if field not in metadata or metadata.get(field) in (None, "", [], {}):
            issues.append(
                Issue(
                    severity="major",
                    category="missing_required_metadata_field",
                    source_file="metadata.yaml",
                    location=f"metadata.yaml:{field}",
                    evidence=f"metadata.yaml is missing required field `{field}`.",
                    reason=(
                        "The metadata file should expose the basic paper and repository contract "
                        "needed for audit, reproducibility, and eligibility checks."
                    ),
                    suggestion=f"Add `{field}` to metadata.yaml.",
                    checker="metadata_check.check_required_metadata_fields",
                )
            )

    return issues


def check_pinned_commit_sha(metadata: dict[str, Any]) -> list[Issue]:
    value = metadata.get("pinned_commit_sha")

    if value in (None, ""):
        return []

    sha = str(value).strip()

    if COMMIT_SHA_PATTERN.fullmatch(sha):
        return []

    return [
        Issue(
            severity="major",
            category="invalid_pinned_commit_sha",
            source_file="metadata.yaml",
            location="metadata.yaml:pinned_commit_sha",
            evidence=(
                f"pinned_commit_sha is `{sha}`, but expected a 40-character hexadecimal commit hash."
            ),
            reason=(
                "A short, branch-like, or non-hex commit value is not a stable reproducibility anchor."
            ),
            suggestion=(
                "Replace pinned_commit_sha with the exact 40-character commit hash used for the "
                "non-author implementation repository or allowed reference source."
            ),
            checker="metadata_check.check_pinned_commit_sha",
        )
    ]


def check_categories(metadata: dict[str, Any]) -> list[Issue]:
    issues: list[Issue] = []

    categories = metadata.get("categories")

    if categories in (None, "", [], {}):
        issues.append(
            Issue(
                severity="minor",
                category="missing_metadata_categories",
                source_file="metadata.yaml",
                location="metadata.yaml:categories",
                evidence="metadata.yaml does not define categories.",
                reason=(
                    "Categories help downstream audit and reporting understand whether the task "
                    "mainly involves code development, code execution, or result analysis."
                ),
                suggestion=(
                    "Add categories using allowed values such as Code Development, Code Execution, "
                    "or Result Analysis."
                ),
                checker="metadata_check.check_categories",
            )
        )
        return issues

    if not isinstance(categories, list):
        issues.append(
            Issue(
                severity="major",
                category="metadata_categories_not_list",
                source_file="metadata.yaml",
                location="metadata.yaml:categories",
                evidence=f"categories is `{type(categories).__name__}`, but expected a list.",
                reason="Metadata categories should be a list of allowed category strings.",
                suggestion="Rewrite categories as a YAML list.",
                checker="metadata_check.check_categories",
            )
        )
        return issues

    for category in categories:
        category_text = str(category).strip()

        if category_text not in ALLOWED_TASK_CATEGORIES:
            issues.append(
                Issue(
                    severity="major",
                    category="invalid_metadata_category",
                    source_file="metadata.yaml",
                    location="metadata.yaml:categories",
                    evidence=(
                        f"metadata.yaml contains category `{category_text}`, which is not in the allowed set."
                    ),
                    reason=(
                        "Using non-standard category names can break downstream grouping and consistency checks."
                    ),
                    suggestion=(
                        "Use only allowed category values: Code Development, Code Execution, "
                        "or Result Analysis."
                    ),
                    checker="metadata_check.check_categories",
                )
            )

    return issues


def check_internal_tree_key(metadata: dict[str, Any]) -> list[Issue]:
    value = metadata.get("internal_tree_key")

    if value in (None, ""):
        return [
            Issue(
                severity="minor",
                category="missing_internal_tree_key",
                source_file="metadata.yaml",
                location="metadata.yaml:internal_tree_key",
                evidence="metadata.yaml does not define internal_tree_key.",
                reason=(
                    "internal_tree_key is useful for linking metadata, task tree, and audit outputs "
                    "to the same submission identity."
                ),
                suggestion="Add a stable snake_case internal_tree_key to metadata.yaml.",
                checker="metadata_check.check_internal_tree_key",
            )
        ]

    text = str(value).strip()

    if re.fullmatch(r"[a-z0-9_]+", text):
        return []

    return [
        Issue(
            severity="minor",
            category="suspicious_internal_tree_key_format",
            source_file="metadata.yaml",
            location="metadata.yaml:internal_tree_key",
            evidence=f"internal_tree_key is `{text}`.",
            reason=(
                "internal_tree_key should be stable, machine-readable, and preferably snake_case."
            ),
            suggestion="Use lowercase letters, numbers, and underscores only.",
            checker="metadata_check.check_internal_tree_key",
        )
    ]


def check_venue(metadata: dict[str, Any]) -> list[Issue]:
    venue = str(metadata.get("venue") or "").strip()

    if not venue:
        return []

    if any(keyword.lower() in venue.lower() for keyword in TOP_VENUE_KEYWORDS):
        return []

    return [
        Issue(
            severity="minor",
            category="venue_not_in_preferred_list",
            source_file="metadata.yaml",
            location="metadata.yaml:venue",
            evidence=f"metadata.yaml venue is `{venue}`.",
            reason=(
                "The venue does not visibly match the preferred ML/AI venue list used by the audit standard. "
                "This is only a local formatting signal, not a factual eligibility decision."
            ),
            suggestion=(
                "Verify that the paper venue is eligible. If it is eligible, keep the exact venue name "
                "and document the reason in addendum.md."
            ),
            checker="metadata_check.check_venue",
        )
    ]


def check_cuda_version(metadata: dict[str, Any], addendum_text: str) -> list[Issue]:
    issues: list[Issue] = []

    combined_text = str(metadata) + "\n" + (addendum_text or "")

    if re.search(r"cuda\s*[:=]?\s*[\"']?13(?:\.|\b)", combined_text, flags=re.IGNORECASE):
        issues.append(
            Issue(
                severity="major",
                category="unsupported_cuda_13_signal",
                source_file="metadata.yaml/addendum.md",
                location="metadata.yaml or addendum.md",
                evidence="CUDA 13 is mentioned in metadata or addendum.",
                reason=(
                    "The audit standard expects CUDA 12.x-style environments for the current task design. "
                    "CUDA 13 may indicate an unsupported or inconsistent environment contract."
                ),
                suggestion=(
                    "Use a supported CUDA 12.x base environment unless there is a clearly documented "
                    "and approved reason."
                ),
                checker="metadata_check.check_cuda_version",
            )
        )

    return issues


def check_blacklist_content(blacklist_text: str) -> list[Issue]:
    if not blacklist_text.strip():
        return [
            Issue(
                severity="major",
                category="empty_blacklist",
                source_file="blacklist.txt",
                location="blacklist.txt",
                evidence="blacklist.txt is empty.",
                reason=(
                    "The blacklist should list author repositories, official project pages, mirrors, "
                    "or other blocked sources that the agent must not use."
                ),
                suggestion=(
                    "Add the official paper page, author repository, and known mirrors or blocked sources "
                    "to blacklist.txt."
                ),
                checker="metadata_check.check_blacklist_content",
            )
        ]

    urls = URL_PATTERN.findall(blacklist_text)

    if not urls:
        return [
            Issue(
                severity="minor",
                category="blacklist_has_no_url",
                source_file="blacklist.txt",
                location="blacklist.txt",
                evidence="blacklist.txt contains text but no URL-like entries.",
                reason=(
                    "A blacklist usually needs explicit URLs so blocked sources are auditable."
                ),
                suggestion="Add explicit blocked URLs to blacklist.txt.",
                checker="metadata_check.check_blacklist_content",
            )
        ]

    return []


def check_author_repo_blacklisted(
    metadata: dict[str, Any],
    blacklist_text: str,
) -> list[Issue]:
    author_repo_url = metadata.get("author_repo_url")

    if author_repo_url in (None, ""):
        return [
            Issue(
                severity="minor",
                category="missing_author_repo_url",
                source_file="metadata.yaml",
                location="metadata.yaml:author_repo_url",
                evidence="metadata.yaml does not define author_repo_url.",
                reason=(
                    "Without author_repo_url, the audit cannot locally check whether the author repository "
                    "is included in blacklist.txt."
                ),
                suggestion=(
                    "Add author_repo_url to metadata.yaml when an official or author repository exists. "
                    "If none exists, document that in addendum.md."
                ),
                checker="metadata_check.check_author_repo_blacklisted",
            )
        ]

    url = str(author_repo_url).strip()

    if url and url in blacklist_text:
        return []

    return [
        Issue(
            severity="major",
            category="author_repo_not_in_blacklist",
            source_file="metadata.yaml/blacklist.txt",
            location="metadata.yaml:author_repo_url",
            evidence=(
                f"author_repo_url `{url}` is not present in blacklist.txt."
            ),
            reason=(
                "The author or official repository should usually be blocked so the task tests independent "
                "reproduction rather than copying the official implementation."
            ),
            suggestion=(
                "Add the author_repo_url to blacklist.txt, and include any obvious mirrors if applicable."
            ),
            checker="metadata_check.check_author_repo_blacklisted",
        )
    ]
