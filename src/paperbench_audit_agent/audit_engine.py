from __future__ import annotations

from pathlib import Path

from paperbench_audit_agent.agent.audit_orchestrator import run_agentic_audit
from paperbench_audit_agent.models import AuditResult


def run_audit(submission_dir: str | Path) -> AuditResult:
    """
    Run the audit pipeline through the agentic audit orchestrator.
    """

    return run_agentic_audit(submission_dir)


def run_audit_as_dict(submission_dir: str | Path) -> dict:
    """
    Convenience wrapper for CLI/debug usage.
    """

    result = run_audit(submission_dir)
    return result.to_dict()
