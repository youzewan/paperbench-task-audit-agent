from __future__ import annotations

from paperbench_audit_agent.semantic.llm_client import LLMClient
from paperbench_audit_agent.semantic.prompt_templates import (
    CORE_RELEVANCE_PROMPT,
    GRADER_VALIDITY_PROMPT,
    TASK_RUBRIC_ALIGNMENT_PROMPT,
)
from paperbench_audit_agent.semantic.semantic_models import SemanticReviewResult


class SemanticReviewer:
    """
    LLM-assisted semantic reviewer.

    It is intentionally optional. If no LLM client is available,
    each review method returns None.
    """

    def __init__(self, llm_client: LLMClient | None = None) -> None:
        self.llm_client = llm_client or LLMClient()

    def available(self) -> bool:
        return self.llm_client.available()

    def review_core_relevance(
        self,
        paper_context: str,
        task_id: str,
        task_description: str,
        rubric_criterion: str,
    ) -> SemanticReviewResult | None:
        prompt = fill_prompt(
            CORE_RELEVANCE_PROMPT,
            {
                "paper_context": truncate(paper_context, 4000),
                "task_id": task_id,
                "task_description": truncate(task_description, 2000),
                "rubric_criterion": truncate(rubric_criterion, 2000),
            },
        )
        return self.llm_client.review_json(prompt)

    def review_task_rubric_alignment(
        self,
        task_id: str,
        task_description: str,
        rubric_criterion: str,
    ) -> SemanticReviewResult | None:
        prompt = fill_prompt(
            TASK_RUBRIC_ALIGNMENT_PROMPT,
            {
                "task_id": task_id,
                "task_description": truncate(task_description, 2500),
                "rubric_criterion": truncate(rubric_criterion, 2500),
            },
        )
        return self.llm_client.review_json(prompt)

    def review_grader_validity(
        self,
        task_id: str,
        task_description: str,
        rubric_criterion: str,
        grader_excerpt: str,
    ) -> SemanticReviewResult | None:
        prompt = fill_prompt(
            GRADER_VALIDITY_PROMPT,
            {
                "task_id": task_id,
                "task_description": truncate(task_description, 2000),
                "rubric_criterion": truncate(rubric_criterion, 2000),
                "grader_excerpt": truncate(grader_excerpt, 5000),
            },
        )
        return self.llm_client.review_json(prompt)


def fill_prompt(template: str, values: dict[str, str]) -> str:
    """
    Safe placeholder replacement.

    We intentionally avoid str.format() because prompt templates contain JSON
    examples with literal braces.
    """

    result = template

    for key, value in values.items():
        result = result.replace("{" + key + "}", value)

    return result


def truncate(text: str, max_chars: int) -> str:
    text = text or ""

    if len(text) <= max_chars:
        return text

    return text[: max_chars - 30] + "\n...[truncated]..."
