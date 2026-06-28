from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(slots=True)
class AuditPlanStep:
    """
    One planned audit step.

    should_run:
        Whether the orchestrator should execute this checker.

    reason:
        Why this checker is selected or skipped.
    """

    checker_name: str
    should_run: bool
    reason: str
    priority: int = 100

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class AuditPlan:
    """
    Agentic audit plan produced before running checkers.
    """

    submission_path: str
    steps: list[AuditPlanStep] = field(default_factory=list)

    def enabled_checker_names(self) -> list[str]:
        return [
            step.checker_name
            for step in sorted(self.steps, key=lambda item: item.priority)
            if step.should_run
        ]

    def to_dict(self) -> dict[str, Any]:
        return {
            "submission_path": self.submission_path,
            "enabled_checkers": self.enabled_checker_names(),
            "steps": [step.to_dict() for step in self.steps],
        }
