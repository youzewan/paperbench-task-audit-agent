from __future__ import annotations

import re
from typing import Any

from paperbench_audit_agent.models import Issue, Submission


CHILD_KEYS = ["sub_tasks", "subtasks", "children"]

SCORING_KEYS = [
    "rubric",
    "criterion",
    "criteria",
    "score",
    "weight",
    "points",
]

CATEGORY_KEYS = [
    "task_category",
    "finegrained_task_category",
]

OUTPUT_CONTRACT_PATTERNS = [
    r"/workspace/submission/code/",
    r"/workspace/submission/outputs/",
    r"/workspace/submission/metrics\.json",
    r"/workspace/submission/REPORT\.md",
]

MECHANICAL_OUTPUT_PHRASES = [
    "Output artifact path:",
    "output artifact path:",
    "OUTPUT ARTIFACT PATH:",
]


def run_task_tree_checks(submission: Submission) -> list[Issue]:
    """
    Run all task-tree-level checks.
    """

    task_tree = submission.get_data("task_tree.json")

    if not isinstance(task_tree, dict):
        return [
            Issue(
                severity="critical",
                category="invalid_task_tree_root",
                source_file="task_tree.json",
                location="task_tree.json",
                evidence="task_tree.json is not a top-level object/dictionary.",
                reason=(
                    "The task tree cannot be traversed because its top-level structure "
                    "is not a dictionary."
                ),
                suggestion=(
                    "Rewrite task_tree.json so the top level is a root task object "
                    "with id, description, and sub_tasks."
                ),
                checker="task_tree_check.run_task_tree_checks",
            )
        ]

    issues: list[Issue] = []

    nodes = flatten_task_tree(task_tree)
    leaf_nodes = [node for node in nodes if is_leaf_node(node["node"])]
    internal_nodes = [node for node in nodes if not is_leaf_node(node["node"])]

    issues.extend(check_duplicate_task_ids(nodes))
    issues.extend(check_internal_nodes_not_scored(internal_nodes))
    issues.extend(check_category_only_on_leaves(internal_nodes))
    issues.extend(check_leaf_descriptions(leaf_nodes))
    issues.extend(check_leaf_output_contracts(leaf_nodes))
    issues.extend(check_mechanical_output_phrases(nodes))
    issues.extend(check_root_leaf_count(task_tree))

    return issues


def flatten_task_tree(root: dict[str, Any]) -> list[dict[str, Any]]:
    """
    Flatten task tree into a list of node records.

    Each record contains:
    - node
    - task_id
    - path
    - depth
    """

    flattened: list[dict[str, Any]] = []

    def visit(node: Any, path: str, depth: int) -> None:
        if not isinstance(node, dict):
            flattened.append(
                {
                    "node": node,
                    "task_id": None,
                    "path": path,
                    "depth": depth,
                }
            )
            return

        task_id = str(node.get("id") or node.get("task_id") or path)

        flattened.append(
            {
                "node": node,
                "task_id": task_id,
                "path": path,
                "depth": depth,
            }
        )

        children = get_children(node)

        for idx, child in enumerate(children):
            child_id = None
            if isinstance(child, dict):
                child_id = child.get("id") or child.get("task_id")

            child_path = f"{path}/{child_id or idx}"
            visit(child, child_path, depth + 1)

    visit(root, "root", 0)
    return flattened


def get_children(node: dict[str, Any]) -> list[Any]:
    """
    Return child tasks from any supported child key.
    """

    for key in CHILD_KEYS:
        value = node.get(key)
        if isinstance(value, list):
            return value
    return []


def is_leaf_node(node: Any) -> bool:
    """
    A node is a leaf if it is a dict and has no children.
    """

    if not isinstance(node, dict):
        return True

    return len(get_children(node)) == 0


def get_description(node: dict[str, Any]) -> str:
    value = node.get("description") or node.get("task") or node.get("requirements") or ""
    return str(value)


def check_duplicate_task_ids(nodes: list[dict[str, Any]]) -> list[Issue]:
    issues: list[Issue] = []

    seen: dict[str, str] = {}

    for record in nodes:
        task_id = record["task_id"]
        path = record["path"]

        if not task_id:
            continue

        if task_id in seen:
            issues.append(
                Issue(
                    severity="major",
                    category="duplicate_task_id",
                    task_id=task_id,
                    source_file="task_tree.json",
                    location=path,
                    evidence=(
                        f"Task id `{task_id}` appears more than once. "
                        f"First seen at `{seen[task_id]}`, repeated at `{path}`."
                    ),
                    reason=(
                        "Duplicate task ids make it difficult to align task descriptions, "
                        "rubric criteria, grader checks, and audit findings."
                    ),
                    suggestion=(
                        f"Rename the repeated task id `{task_id}` so every task node "
                        "has a unique id."
                    ),
                    checker="task_tree_check.check_duplicate_task_ids",
                )
            )
        else:
            seen[task_id] = path

    return issues


def check_internal_nodes_not_scored(internal_nodes: list[dict[str, Any]]) -> list[Issue]:
    """
    Parent/internal nodes should not contain scoring fields.
    """

    issues: list[Issue] = []

    for record in internal_nodes:
        node = record["node"]
        task_id = record["task_id"]

        if not isinstance(node, dict):
            continue

        present_keys = [key for key in SCORING_KEYS if key in node and node.get(key) not in (None, "", [], {})]

        if present_keys:
            issues.append(
                Issue(
                    severity="major",
                    category="internal_node_has_scoring_fields",
                    task_id=task_id,
                    source_file="task_tree.json",
                    location=record["path"],
                    evidence=(
                        f"Internal task node `{task_id}` contains scoring-like fields: "
                        f"{', '.join(present_keys)}."
                    ),
                    reason=(
                        "Parent nodes should organize sub-tasks, while scoring requirements "
                        "should be placed on leaf nodes. Scoring parent nodes can make the "
                        "task-rubric structure ambiguous."
                    ),
                    suggestion=(
                        "Move scoring fields to the relevant leaf tasks, or remove them "
                        "from the internal node."
                    ),
                    checker="task_tree_check.check_internal_nodes_not_scored",
                )
            )

    return issues


def check_category_only_on_leaves(internal_nodes: list[dict[str, Any]]) -> list[Issue]:
    """
    task_category and finegrained_task_category should appear on leaf nodes only.
    """

    issues: list[Issue] = []

    for record in internal_nodes:
        node = record["node"]
        task_id = record["task_id"]

        if not isinstance(node, dict):
            continue

        present_keys = [key for key in CATEGORY_KEYS if key in node and node.get(key) not in (None, "", [], {})]

        if present_keys:
            issues.append(
                Issue(
                    severity="major",
                    category="internal_node_has_leaf_category",
                    task_id=task_id,
                    source_file="task_tree.json",
                    location=record["path"],
                    evidence=(
                        f"Internal task node `{task_id}` contains leaf-only category fields: "
                        f"{', '.join(present_keys)}."
                    ),
                    reason=(
                        "Task category fields should be assigned to leaf nodes only. "
                        "Putting categories on parent nodes can create incorrect category "
                        "aggregation and unclear grading ownership."
                    ),
                    suggestion=(
                        "Remove task_category and finegrained_task_category from parent nodes, "
                        "and assign them only to concrete leaf tasks."
                    ),
                    checker="task_tree_check.check_category_only_on_leaves",
                )
            )

    return issues


def check_leaf_descriptions(leaf_nodes: list[dict[str, Any]]) -> list[Issue]:
    issues: list[Issue] = []

    for record in leaf_nodes:
        node = record["node"]
        task_id = record["task_id"]

        if not isinstance(node, dict):
            issues.append(
                Issue(
                    severity="major",
                    category="non_object_leaf_node",
                    task_id=task_id,
                    source_file="task_tree.json",
                    location=record["path"],
                    evidence="A leaf node is not a JSON object/dictionary.",
                    reason=(
                        "Each leaf task should be a structured object so its id, description, "
                        "category, and expected artifact can be inspected."
                    ),
                    suggestion="Rewrite the leaf node as a JSON object.",
                    checker="task_tree_check.check_leaf_descriptions",
                )
            )
            continue

        description = get_description(node)

        if not description.strip():
            issues.append(
                Issue(
                    severity="major",
                    category="empty_leaf_description",
                    task_id=task_id,
                    source_file="task_tree.json",
                    location=record["path"],
                    evidence=f"Leaf task `{task_id}` has no usable description.",
                    reason=(
                        "A leaf task must clearly state what the agent is expected to do. "
                        "Without a description, rubric and grader alignment cannot be judged."
                    ),
                    suggestion=(
                        f"Add a concrete task description to leaf task `{task_id}`."
                    ),
                    checker="task_tree_check.check_leaf_descriptions",
                )
            )

    return issues


def check_leaf_output_contracts(leaf_nodes: list[dict[str, Any]]) -> list[Issue]:
    """
    Leaf task descriptions should naturally disclose the artifact path they require.

    This is not a full path-contract checker. It only catches leaf tasks that provide
    no visible output/artifact contract at all.
    """

    issues: list[Issue] = []

    for record in leaf_nodes:
        node = record["node"]
        task_id = record["task_id"]

        if not isinstance(node, dict):
            continue

        description = get_description(node)

        if not description.strip():
            continue

        has_output_contract = any(
            re.search(pattern, description)
            for pattern in OUTPUT_CONTRACT_PATTERNS
        )

        if not has_output_contract:
            issues.append(
                Issue(
                    severity="major",
                    category="leaf_missing_output_contract",
                    task_id=task_id,
                    source_file="task_tree.json",
                    location=record["path"],
                    evidence=(
                        f"Leaf task `{task_id}` does not mention a visible submission artifact path "
                        "such as /workspace/submission/code/, /workspace/submission/outputs/, "
                        "/workspace/submission/metrics.json, or /workspace/submission/REPORT.md."
                    ),
                    reason=(
                        "The task description should disclose the concrete artifact that will be "
                        "checked. Otherwise rubric or grader checks may become hidden requirements."
                    ),
                    suggestion=(
                        "Naturally integrate the required output path into the task description. "
                        "Only include the path relevant to this leaf task instead of listing every "
                        "possible output path."
                    ),
                    checker="task_tree_check.check_leaf_output_contracts",
                )
            )

    return issues


def check_mechanical_output_phrases(nodes: list[dict[str, Any]]) -> list[Issue]:
    """
    Catch overly mechanical path wording such as 'Output artifact path:'.
    """

    issues: list[Issue] = []

    for record in nodes:
        node = record["node"]
        task_id = record["task_id"]

        if not isinstance(node, dict):
            continue

        description = get_description(node)

        for phrase in MECHANICAL_OUTPUT_PHRASES:
            if phrase in description:
                issues.append(
                    Issue(
                        severity="minor",
                        category="mechanical_output_path_wording",
                        task_id=task_id,
                        source_file="task_tree.json",
                        location=record["path"],
                        evidence=(
                            f"Task `{task_id}` uses mechanical wording `{phrase}` "
                            "in its description."
                        ),
                        reason=(
                            "Output paths should be naturally integrated into the task description "
                            "rather than added as a rigid template phrase."
                        ),
                        suggestion=(
                            "Rewrite the sentence so the output path appears naturally, for example: "
                            "'Save the implemented module under /workspace/submission/code/...'."
                        ),
                        checker="task_tree_check.check_mechanical_output_phrases",
                    )
                )

    return issues


def check_root_leaf_count(task_tree: dict[str, Any]) -> list[Issue]:
    """
    Check whether any top-level branch under the root contains more than 8 leaf nodes.
    """

    issues: list[Issue] = []

    root_children = get_children(task_tree)

    if not root_children:
        return issues

    for idx, child in enumerate(root_children):
        if not isinstance(child, dict):
            continue

        child_id = str(child.get("id") or child.get("task_id") or idx)
        leaf_count = count_leaf_nodes(child)

        if leaf_count > 8:
            issues.append(
                Issue(
                    severity="major",
                    category="too_many_leaf_nodes_under_root_branch",
                    task_id=child_id,
                    source_file="task_tree.json",
                    location=f"root/{child_id}",
                    evidence=(
                        f"Top-level branch `{child_id}` contains {leaf_count} leaf nodes, "
                        "which exceeds the recommended maximum of 8."
                    ),
                    reason=(
                        "A single root branch with too many leaves is hard to review, align, "
                        "and grade. It also increases the risk of template-like task design."
                    ),
                    suggestion=(
                        "Split this branch into smaller, coherent branches so each root-level "
                        "branch contains no more than 8 leaf tasks."
                    ),
                    checker="task_tree_check.check_root_leaf_count",
                )
            )

    return issues


def count_leaf_nodes(node: Any) -> int:
    if not isinstance(node, dict):
        return 1

    children = get_children(node)

    if not children:
        return 1

    return sum(count_leaf_nodes(child) for child in children)
