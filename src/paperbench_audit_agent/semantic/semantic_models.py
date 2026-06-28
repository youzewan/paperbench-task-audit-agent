from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Literal


SemanticRisk = Literal["none", "minor", "major", "critical"]


@dataclass(slots=True)
class SemanticReviewResult:
    """
    Structured semantic review result produced by an LLM reviewer.

    The static audit engine uses this result to create normal Issue objects.
    """

    risk_level: SemanticRisk
    category: str
    is_problematic: bool
    evidence: str
    reason: str
    suggestion: str
    confidence: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def normalize_risk_to_severity(risk_level: str) -> str:
    """
    Convert semantic risk level to existing Issue severity.
    """

    if risk_level == "critical":
        return "critical"

    if risk_level == "major":
        return "major"

    if risk_level == "minor":
        return "minor"

    return "info"
