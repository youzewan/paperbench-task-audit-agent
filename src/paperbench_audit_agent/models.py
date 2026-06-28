from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Literal, Optional


Severity = Literal["info", "minor", "major", "critical"]

Decision = Literal[
    "pass",
    "minor_revision",
    "revision",
    "major_revision",
    "reject",
]


SEVERITY_ORDER: dict[str, int] = {
    "info": 0,
    "minor": 1,
    "major": 2,
    "critical": 3,
}


DECISION_LABEL_ZH: dict[str, str] = {
    "pass": "通过",
    "minor_revision": "小修后通过",
    "revision": "返修",
    "major_revision": "重返修",
    "reject": "不建议提交",
}


@dataclass(slots=True)
class Issue:
    severity: Severity
    category: str
    evidence: str
    reason: str
    suggestion: str

    task_id: Optional[str] = None
    location: Optional[str] = None
    source_file: Optional[str] = None
    checker: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class LoadedFile:
    name: str
    path: Path
    exists: bool = True
    text: Optional[str] = None
    data: Any = None
    parse_error: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "path": str(self.path),
            "exists": self.exists,
            "has_text": self.text is not None,
            "has_data": self.data is not None,
            "parse_error": self.parse_error,
        }


@dataclass(slots=True)
class Submission:
    root_dir: Path
    files: dict[str, LoadedFile] = field(default_factory=dict)

    def has_file(self, filename: str) -> bool:
        file = self.files.get(filename)
        return bool(file and file.exists)

    def get_file(self, filename: str) -> Optional[LoadedFile]:
        return self.files.get(filename)

    def get_text(self, filename: str) -> str:
        file = self.get_file(filename)
        if not file or file.text is None:
            return ""
        return file.text

    def get_data(self, filename: str) -> Any:
        file = self.get_file(filename)
        if not file:
            return None
        return file.data

    def to_dict(self) -> dict[str, Any]:
        return {
            "root_dir": str(self.root_dir),
            "files": {
                name: loaded_file.to_dict()
                for name, loaded_file in self.files.items()
            },
        }


@dataclass(slots=True)
class AuditResult:
    submission_path: str
    issues: list[Issue] = field(default_factory=list)
    summary: dict[str, int] = field(default_factory=dict)
    decision: Decision = "pass"
    audit_plan: Optional[dict[str, Any]] = None
    repair_plan: Optional[dict[str, Any]] = None

    def finalize(self) -> None:
        self.summary = count_issues_by_severity(self.issues)
        self.decision = decide_from_issues(self.issues)

    def to_dict(self) -> dict[str, Any]:
        return {
            "submission_path": self.submission_path,
            "summary": self.summary,
            "decision": self.decision,
            "decision_zh": DECISION_LABEL_ZH[self.decision],
            "audit_plan": self.audit_plan,
            "repair_plan": self.repair_plan,
            "issues": [issue.to_dict() for issue in self.issues],
        }


def count_issues_by_severity(issues: list[Issue]) -> dict[str, int]:
    summary = {
        "critical": 0,
        "major": 0,
        "minor": 0,
        "info": 0,
        "total": 0,
    }

    for issue in issues:
        summary[issue.severity] += 1
        summary["total"] += 1

    return summary


def decide_from_issues(issues: list[Issue]) -> Decision:
    summary = count_issues_by_severity(issues)

    critical_count = summary["critical"]
    major_count = summary["major"]
    minor_count = summary["minor"]

    if critical_count >= 2:
        return "reject"

    if critical_count == 1:
        return "major_revision"

    if major_count >= 3:
        return "revision"

    if major_count >= 1:
        return "minor_revision"

    if minor_count >= 1:
        return "minor_revision"

    return "pass"


def sort_issues(issues: list[Issue]) -> list[Issue]:
    return sorted(
        issues,
        key=lambda issue: SEVERITY_ORDER[issue.severity],
        reverse=True,
    )
