from __future__ import annotations

import json
import os
from typing import Any

from dotenv import load_dotenv

from paperbench_audit_agent.semantic.semantic_models import SemanticReviewResult


load_dotenv()


class LLMClient:
    """
    Optional LLM client.

    If OPENAI_API_KEY is missing, semantic checks are skipped safely.
    """

    def __init__(self, model: str | None = None) -> None:
        self.model = model or os.getenv("PBAA_LLM_MODEL", "gpt-5.5")
        self.api_key = os.getenv("OPENAI_API_KEY")

    def available(self) -> bool:
        return bool(self.api_key)

    def review_json(self, prompt: str) -> SemanticReviewResult | None:
        """
        Call an LLM and parse a JSON review result.

        This implementation uses a conservative JSON-in-text approach.
        It is intentionally isolated so we can later replace it with strict
        Structured Outputs without changing the audit engine.
        """

        if not self.available():
            return None

        try:
            from openai import OpenAI
        except Exception:
            return None

        client = OpenAI(api_key=self.api_key)

        try:
            response = client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are a strict benchmark task auditor. "
                            "Return only valid JSON. Do not include markdown."
                        ),
                    },
                    {
                        "role": "user",
                        "content": prompt,
                    },
                ],
                temperature=0,
            )

            content = response.choices[0].message.content or ""
            data = parse_json_object(content)
            return semantic_result_from_dict(data)

        except Exception:
            return None


def parse_json_object(text: str) -> dict[str, Any]:
    """
    Parse the first JSON object from model text.
    """

    cleaned = text.strip()

    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        cleaned = cleaned.replace("json\n", "", 1).strip()

    try:
        return json.loads(cleaned)
    except Exception:
        pass

    start = cleaned.find("{")
    end = cleaned.rfind("}")

    if start >= 0 and end > start:
        return json.loads(cleaned[start : end + 1])

    raise ValueError("No JSON object found in LLM response.")


def semantic_result_from_dict(data: dict[str, Any]) -> SemanticReviewResult:
    risk_level = str(data.get("risk_level", "none")).strip().lower()

    if risk_level not in {"none", "minor", "major", "critical"}:
        risk_level = "none"

    confidence_raw = data.get("confidence", 0.0)

    try:
        confidence = float(confidence_raw)
    except Exception:
        confidence = 0.0

    confidence = max(0.0, min(1.0, confidence))

    return SemanticReviewResult(
        risk_level=risk_level,  # type: ignore[arg-type]
        category=str(data.get("category", "none") or "none"),
        is_problematic=bool(data.get("is_problematic", False)),
        evidence=str(data.get("evidence", "") or ""),
        reason=str(data.get("reason", "") or ""),
        suggestion=str(data.get("suggestion", "") or ""),
        confidence=confidence,
    )
