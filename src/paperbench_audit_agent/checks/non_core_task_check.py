from __future__ import annotations

import re
from typing import Any

from paperbench_audit_agent.checks.alignment_check import collect_rubric_records
from paperbench_audit_agent.checks.task_tree_check import (
    flatten_task_tree,
    get_description,
    is_leaf_node,
)
from paperbench_audit_agent.models import Issue, Submission


RULES = [
    {
        "category": "non_core_environment_setup_task",
        "severity": "major",
        "patterns": [
            r"\bdockerfile\b",
            r"\bdocker image\b",
            r"\bconda\b",
            r"\bpip install\b",
            r"\brequirements\.txt\b",
            r"\benvironment\.yml\b",
            r"\binstall dependencies\b",
            r"\bsetup environment\b",
            r"\bset up environment\b",
            r"\bcuda\b",
            r"\bpython version\b",
        ],
        "reason": (
            "This leaf appears to grade environment setup or global configuration rather "
            "than a paper-core implementation, experiment, metric, or analysis task."
        ),
        "suggestion": (
            "Move environment setup details into Dockerfile, addendum, or a global setup contract. "
            "Do not make environment preparation an independently scored leaf task."
        ),
    },
    {
        "category": "non_core_resource_download_or_loading_task",
        "severity": "major",
        "patterns": [
            r"\bdownload(?:ing)?\b.*\b(dataset|data|weights|checkpoint|model)\b",
            r"\b(dataset|data|weights|checkpoint|model)\b.*\bdownload(?:ed|ing)?\b",
            r"\bpretrained weights\b",
            r"\bpre-trained weights\b",
            r"\bcheckpoint\b.*\b(load|loaded|loading|available)\b",
            r"\b(load|loaded|loading)\b.*\bcheckpoint\b",
            r"\bmodel can be loaded\b",
            r"\bdataset can be loaded\b",
            r"\brequired resources are available\b",
            r"\bcached features\b",
            r"\bcached embeddings\b",
        ],
        "reason": (
            "This leaf appears to grade resource acquisition, cached assets, datasets, weights, "
            "or loading checks. These are global reproducibility assumptions, not paper-core task work."
        ),
        "suggestion": (
            "Move dataset, weight, checkpoint, and cached-resource requirements into addendum or "
            "a data/weights contract. Keep scored leaves focused on implementing, running, comparing, "
            "or analyzing the paper's core method."
        ),
    },
    {
        "category": "non_core_smoke_or_sanity_test_task",
        "severity": "major",
        "patterns": [
            r"\bsmoke test\b",
            r"\bsanity check\b",
            r"\bminimal test\b",
            r"\btest that .* runs\b",
            r"\bverify that .* runs\b",
            r"\bcan run without error\b",
            r"\bdoes not crash\b",
        ],
        "reason": (
            "This leaf appears to grade a generic smoke test or runnability check. That is useful "
            "for validation but should not replace paper-core implementation or experiment tasks."
        ),
        "suggestion": (
            "Move smoke-test expectations into the grader or CI checks. If the leaf remains scored, "
            "rewrite it so it validates a specific paper-core behavior, metric, ablation, or analysis."
        ),
    },
    {
        "category": "non_core_bookkeeping_or_step_detection_task",
        "severity": "major",
        "patterns": [
            r"\bsave\b.*\b(intermediate|step|log|logs|trace|traces)\b",
            r"\bcollect\b.*\b(log|logs|trace|traces)\b",
            r"\brecord\b.*\b(step|status|completion)\b",
            r"\bstatus file\b",
            r"\bcompletion note\b",
            r"\bcheck that .* completed\b",
            r"\bverify that .* completed\b",
            r"\bdetect whether\b",
        ],
        "reason": (
            "This leaf appears to grade bookkeeping, step-status recording, logs, or completion "
            "detection rather than a substantive paper-core requirement."
        ),
        "suggestion": (
            "Use logs and status files as debugging aids only. Do not assign task credit to saving, "
            "collecting, or detecting process artifacts unless they directly support a paper-core result."
        ),
    },
    {
        "category": "invalid_self_attestation_compliance_task",
        "severity": "critical",
        "patterns": [
            r"\b(declare|state|claim|attest|certify)\b.*\b(no|not|never|without)\b.*\b(official repo|author repo|blacklist|blocked source|internet|network|url|download)\b",
            r"\b(no|not|never|without)\b.*\b(official repo|author repo|blacklist|blocked source|internet|network|url|download)\b.*\b(declare|state|claim|attest|certify)\b",
            r"\bstate that you did not\b",
            r"\bclaim that you did not\b",
            r"\bdeclare that you did not\b",
            r"\bwithout accessing the official\b",
            r"\bdid not use the official\b",
            r"\bdid not access the author\b",
            r"\bdid not use blocked\b",
        ],
        "reason": (
            "This leaf appears to rely on the agent's self-attestation that it did not access or use "
            "a prohibited source. Such a statement is not reliable evidence of compliance."
        ),
        "suggestion": (
            "Remove self-attestation as a scored requirement. Blocked-source compliance should be "
            "handled through environment controls, audit logs, blacklist configuration, or grader-side "
            "evidence rather than asking the agent to claim compliance."
        ),
    },
]


def run_non_core_task_checks(submission: Submission) -> list[Issue]:
    """
    Detect tasks or rubric criteria that score non-core work.

    This checker focuses on task-design red flags:
    - environment setup as scored work
    - dataset/model/checkpoint download or loading as scored work
    - smoke tests as scored work
    - bookkeeping/status/log collection as scored work
    - self-attestation about not using blocked sources
    """

    issues: list[Issue] = []

    task_tree = submission.get_data("task_tree.json")
    rubric_data = submission.get_data("rubric.json")

    if isinstance(task_tree, dict):
        leaf_tasks = collect_leaf_tasks(task_tree)
        issues.extend(check_leaf_tasks_for_non_core_work(leaf_tasks))

    rubric_records = collect_rubric_records(rubric_data)
    issues.extend(check_rubrics_for_non_core_requirements(rubric_records))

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
        description = get_description(node)

        records.append(
            {
                "task_id": task_id,
                "description": description,
                "path": record["path"],
            }
        )

    return records


def check_leaf_tasks_for_non_core_work(
    leaf_tasks: list[dict[str, str]],
) -> list[Issue]:
    issues: list[Issue] = []

    for task in leaf_tasks:
        description = task["description"]
        task_id = task["task_id"]

        matches = find_rule_matches(description)

        for match in matches:
            issues.append(
                Issue(
                    severity=match["severity"],
                    category=match["category"],
                    task_id=task_id,
                    source_file="task_tree.json",
                    location=task["path"],
                    evidence=(
                        f"Leaf task `{task_id}` contains non-core scoring signal "
                        f"`{match['matched_text']}`. Task description: {description}"
                    ),
                    reason=(
                        f"{match['reason']} Under the user's PaperBench audit standard, "
                        "scored leaves should focus on the paper's core mechanism, experiments, "
                        "metrics, ablations, or result analysis."
                    ),
                    suggestion=match["suggestion"],
                    checker="non_core_task_check.check_leaf_tasks_for_non_core_work",
                )
            )

    return issues


def check_rubrics_for_non_core_requirements(
    rubric_records: list[dict[str, str]],
) -> list[Issue]:
    issues: list[Issue] = []

    for record in rubric_records:
        criterion = record["criterion"]
        task_id = record["task_id"]

        matches = find_rule_matches(criterion)

        for match in matches:
            issues.append(
                Issue(
                    severity=match["severity"],
                    category="rubric_" + match["category"],
                    task_id=task_id,
                    source_file="rubric.json",
                    location=record["path"],
                    evidence=(
                        f"Rubric criterion for `{task_id}` contains non-core scoring signal "
                        f"`{match['matched_text']}`. Criterion: {criterion}"
                    ),
                    reason=(
                        f"{match['reason']} A rubric should not introduce non-core scoring "
                        "requirements that are better handled as setup, CI, or global contract details."
                    ),
                    suggestion=match["suggestion"],
                    checker="non_core_task_check.check_rubrics_for_non_core_requirements",
                )
            )

    return issues


def find_rule_matches(text: str) -> list[dict[str, str]]:
    """
    Return at most one match per rule category for a given text.
    """

    matches: list[dict[str, str]] = []
    text_to_search = text or ""

    for rule in RULES:
        for pattern in rule["patterns"]:
            found = re.search(pattern, text_to_search, flags=re.IGNORECASE)

            if found:
                matches.append(
                    {
                        "category": rule["category"],
                        "severity": rule["severity"],
                        "matched_text": found.group(0),
                        "reason": rule["reason"],
                        "suggestion": rule["suggestion"],
                    }
                )
                break

    return matches
