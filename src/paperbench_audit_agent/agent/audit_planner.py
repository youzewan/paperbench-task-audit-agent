from __future__ import annotations

import os

from paperbench_audit_agent.agent.state import AuditPlan, AuditPlanStep
from paperbench_audit_agent.models import Submission


def build_audit_plan(submission: Submission) -> AuditPlan:
    """
    Build an agentic audit plan based on the available submission files.

    This is the planning layer:
    it inspects the package and decides which audit tools should run.
    """

    plan = AuditPlan(submission_path=str(submission.root_dir))

    has_task_tree = submission.has_file("task_tree.json")
    has_rubric = submission.has_file("rubric.json")
    has_grader = submission.has_file("grader.py")
    has_metadata = submission.has_file("metadata.yaml")
    has_addendum = submission.has_file("addendum.md")
    has_blacklist = submission.has_file("blacklist.txt")

    task_tree_parse_ok = (
        has_task_tree
        and submission.get_file("task_tree.json") is not None
        and submission.get_file("task_tree.json").parse_error is None
    )

    rubric_parse_ok = (
        has_rubric
        and submission.get_file("rubric.json") is not None
        and submission.get_file("rubric.json").parse_error is None
    )

    metadata_parse_ok = (
        has_metadata
        and submission.get_file("metadata.yaml") is not None
        and submission.get_file("metadata.yaml").parse_error is None
    )

    grader_text = submission.get_text("grader.py")
    addendum_text = submission.get_text("addendum.md")

    plan.steps.append(
        AuditPlanStep(
            checker_name="file_check",
            should_run=True,
            reason="Always run file checks to verify required package files.",
            priority=10,
        )
    )

    plan.steps.append(
        AuditPlanStep(
            checker_name="schema_check",
            should_run=True,
            reason="Always run schema checks to detect JSON/YAML parse and top-level structure issues.",
            priority=20,
        )
    )

    plan.steps.append(
        AuditPlanStep(
            checker_name="task_tree_check",
            should_run=bool(task_tree_parse_ok),
            reason=(
                "Run because task_tree.json exists and parsed successfully."
                if task_tree_parse_ok
                else "Skip because task_tree.json is missing or failed to parse."
            ),
            priority=30,
        )
    )

    plan.steps.append(
        AuditPlanStep(
            checker_name="alignment_check",
            should_run=bool(task_tree_parse_ok and rubric_parse_ok and has_grader),
            reason=(
                "Run because task tree, rubric, and grader are available for alignment review."
                if task_tree_parse_ok and rubric_parse_ok and has_grader
                else "Skip because task tree, rubric, or grader is missing or invalid."
            ),
            priority=40,
        )
    )

    plan.steps.append(
        AuditPlanStep(
            checker_name="path_contract_check",
            should_run=bool(task_tree_parse_ok or rubric_parse_ok or has_grader),
            reason=(
                "Run because at least one task/rubric/grader file may contain submission paths."
                if task_tree_parse_ok or rubric_parse_ok or has_grader
                else "Skip because no path-bearing task, rubric, or grader file is available."
            ),
            priority=50,
        )
    )

    plan.steps.append(
        AuditPlanStep(
            checker_name="non_core_task_check",
            should_run=bool(task_tree_parse_ok or rubric_parse_ok),
            reason=(
                "Run because task or rubric text is available for non-core task detection."
                if task_tree_parse_ok or rubric_parse_ok
                else "Skip because task and rubric text are unavailable."
            ),
            priority=60,
        )
    )

    plan.steps.append(
        AuditPlanStep(
            checker_name="grader_check",
            should_run=bool(has_grader and grader_text.strip()),
            reason=(
                "Run because grader.py exists and contains inspectable text."
                if has_grader and grader_text.strip()
                else "Skip because grader.py is missing or empty."
            ),
            priority=70,
        )
    )

    plan.steps.append(
        AuditPlanStep(
            checker_name="metadata_check",
            should_run=bool(metadata_parse_ok or has_blacklist),
            reason=(
                "Run because metadata.yaml and/or blacklist.txt are available."
                if metadata_parse_ok or has_blacklist
                else "Skip because metadata and blacklist are unavailable."
            ),
            priority=80,
        )
    )

    plan.steps.append(
        AuditPlanStep(
            checker_name="format_check",
            should_run=bool(
                has_task_tree
                or has_rubric
                or has_grader
                or has_metadata
                or has_addendum
                or has_blacklist
            ),
            reason="Run because formatting and template residue checks can inspect available package text.",
            priority=90,
        )
    )

    has_api_key = bool(os.getenv("OPENAI_API_KEY"))

    plan.steps.append(
        AuditPlanStep(
            checker_name="semantic_check",
            should_run=bool(has_api_key and task_tree_parse_ok),
            reason=(
                "Run because OPENAI_API_KEY is set and task tree is available for semantic review."
                if has_api_key and task_tree_parse_ok
                else "Skip because semantic review requires OPENAI_API_KEY and a valid task_tree.json."
            ),
            priority=100,
        )
    )

    return plan
