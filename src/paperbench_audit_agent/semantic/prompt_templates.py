from __future__ import annotations


CORE_RELEVANCE_PROMPT = """
You are reviewing a benchmark task package for an AI agent evaluation.

Your job is to decide whether a leaf task is genuinely related to the paper's core method, experiment, metric, ablation, or result analysis.

Flag the task if it is mainly about:
- environment setup;
- resource download;
- checkpoint/model loading only;
- smoke test or runnability only;
- saving logs or status files;
- self-attestation about not using blocked sources;
- generic bookkeeping;
- a task that looks templated and not tied to the paper's contribution.

Return only valid JSON with this schema:

{
  "risk_level": "none | minor | major | critical",
  "category": "semantic_non_core_task | semantic_template_like_task | none",
  "is_problematic": true,
  "evidence": "...",
  "reason": "...",
  "suggestion": "...",
  "confidence": 0.0
}

Paper context:
{paper_context}

Task ID:
{task_id}

Task description:
{task_description}

Rubric criterion:
{rubric_criterion}
"""


TASK_RUBRIC_ALIGNMENT_PROMPT = """
You are reviewing whether a leaf task description and its rubric criterion are semantically aligned.

Flag a problem if:
- the rubric checks a different deliverable than the task asks for;
- the rubric introduces a new file, metric, function, dataset, or schema not described by the task;
- the task asks for implementation but the rubric scores only a report, or vice versa;
- the rubric is too broad or too weak compared with the task;
- the rubric cannot reasonably verify the task.

Return only valid JSON with this schema:

{
  "risk_level": "none | minor | major | critical",
  "category": "semantic_task_rubric_mismatch | semantic_overbroad_rubric | semantic_weak_rubric | none",
  "is_problematic": true,
  "evidence": "...",
  "reason": "...",
  "suggestion": "...",
  "confidence": 0.0
}

Task ID:
{task_id}

Task description:
{task_description}

Rubric criterion:
{rubric_criterion}
"""


GRADER_VALIDITY_PROMPT = """
You are reviewing whether a grader can meaningfully validate a benchmark task.

Flag a problem if:
- the grader only checks whether a file exists;
- the grader does not check core logic, metrics, outputs, or report content;
- the grader can be passed by trivial hardcoding;
- the grader does not correspond to the task and rubric;
- the grader is too weak to verify the paper-core requirement.

Return only valid JSON with this schema:

{
  "risk_level": "none | minor | major | critical",
  "category": "semantic_grader_too_weak | semantic_grader_not_core_validating | semantic_grader_mismatch | none",
  "is_problematic": true,
  "evidence": "...",
  "reason": "...",
  "suggestion": "...",
  "confidence": 0.0
}

Task ID:
{task_id}

Task description:
{task_description}

Rubric criterion:
{rubric_criterion}

Relevant grader.py excerpt:
{grader_excerpt}
"""
