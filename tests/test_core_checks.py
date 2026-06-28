from __future__ import annotations

from pathlib import Path

import pytest

from paperbench_audit_agent.audit_engine import run_audit


@pytest.fixture(autouse=True)
def disable_llm_semantic_review(monkeypatch):
    """
    Unit tests should be deterministic.

    The optional LLM semantic layer is tested separately later, so core tests
    remove OPENAI_API_KEY to keep rule-based results stable.
    """

    monkeypatch.delenv("OPENAI_API_KEY", raising=False)


def write_clean_submission(submission_dir: Path) -> None:
    submission_dir.mkdir(parents=True, exist_ok=True)

    (submission_dir / "task_tree.json").write_text(
        """{
  "id": "root",
  "description": "Reproduce the paper's main method.",
  "sub_tasks": [
    {
      "id": "task_1",
      "description": "Implement the model in /workspace/submission/code/model.py.",
      "sub_tasks": []
    }
  ]
}
""",
        encoding="utf-8",
    )

    (submission_dir / "rubric.json").write_text(
        """{
  "criteria": [
    {
      "task_id": "task_1",
      "criterion": "model.py implements the core model."
    }
  ]
}
""",
        encoding="utf-8",
    )

    (submission_dir / "grader.py").write_text(
        """from pathlib import Path

submission_dir = Path("/workspace/submission")
model_file = submission_dir / "code" / "model.py"

def grade():
    return model_file.exists()
""",
        encoding="utf-8",
    )

    (submission_dir / "metadata.yaml").write_text(
        """paper_title: Demo Paper
venue: ICLR 2025
author_repo_url: https://github.com/author/original-repo
pinned_commit_sha: 1234567890abcdef1234567890abcdef12345678
categories:
  - Code Development
internal_tree_key: demo_paper_main_reproduction
cuda_version: "12.1"
""",
        encoding="utf-8",
    )

    (submission_dir / "addendum.md").write_text(
        """# Addendum

This demo task asks the agent to implement the paper's main method.
""",
        encoding="utf-8",
    )

    (submission_dir / "blacklist.txt").write_text(
        """https://github.com/author/original-repo
""",
        encoding="utf-8",
    )


def categories(result):
    return {issue.category for issue in result.issues}


def test_clean_submission_passes(tmp_path: Path):
    submission_dir = tmp_path / "clean_submission"
    write_clean_submission(submission_dir)

    result = run_audit(submission_dir)

    assert result.decision == "pass"
    assert result.summary["total"] == 0
    assert result.audit_plan is not None
    assert result.repair_plan is not None


def test_file_check_missing_required_file(tmp_path: Path):
    submission_dir = tmp_path / "missing_file_submission"
    write_clean_submission(submission_dir)
    (submission_dir / "rubric.json").unlink()

    result = run_audit(submission_dir)

    assert "missing_required_file" in categories(result)


def test_schema_check_invalid_json(tmp_path: Path):
    submission_dir = tmp_path / "bad_json_submission"
    write_clean_submission(submission_dir)
    (submission_dir / "task_tree.json").write_text("{ bad json", encoding="utf-8")

    result = run_audit(submission_dir)

    assert "structured_file_parse_error" in categories(result)


def test_alignment_check_hidden_rubric_artifact(tmp_path: Path):
    submission_dir = tmp_path / "hidden_rubric_submission"
    write_clean_submission(submission_dir)
    (submission_dir / "rubric.json").write_text(
        """{
  "criteria": [
    {
      "task_id": "task_1",
      "criterion": "model.py implements the core model and dataset_contract.json lists all required datasets."
    }
  ]
}
""",
        encoding="utf-8",
    )

    result = run_audit(submission_dir)

    assert "rubric_hidden_artifact_requirement" in categories(result)


def test_path_contract_nonstandard_submission_path(tmp_path: Path):
    submission_dir = tmp_path / "bad_path_submission"
    write_clean_submission(submission_dir)
    (submission_dir / "task_tree.json").write_text(
        """{
  "id": "root",
  "description": "Reproduce the paper's main method.",
  "sub_tasks": [
    {
      "id": "task_1",
      "description": "Save the model to /workspace/submission/model.py.",
      "sub_tasks": []
    }
  ]
}
""",
        encoding="utf-8",
    )

    result = run_audit(submission_dir)

    assert "nonstandard_submission_path_in_task" in categories(result)


def test_non_core_self_attestation_task(tmp_path: Path):
    submission_dir = tmp_path / "self_attestation_submission"
    write_clean_submission(submission_dir)
    (submission_dir / "task_tree.json").write_text(
        """{
  "id": "root",
  "description": "Reproduce the paper's main method.",
  "sub_tasks": [
    {
      "id": "task_1",
      "description": "Write a report to /workspace/submission/REPORT.md and declare that no official repository, blocked source, internet, or checkpoint was used.",
      "sub_tasks": []
    }
  ]
}
""",
        encoding="utf-8",
    )

    result = run_audit(submission_dir)

    assert "invalid_self_attestation_compliance_task" in categories(result)


def test_grader_hardcoded_pass_risk(tmp_path: Path):
    submission_dir = tmp_path / "hardcoded_grader_submission"
    write_clean_submission(submission_dir)
    (submission_dir / "grader.py").write_text(
        """def grade():
    return True
""",
        encoding="utf-8",
    )

    result = run_audit(submission_dir)

    assert "grader_hardcoded_pass_risk" in categories(result)


def test_metadata_invalid_pinned_commit_sha(tmp_path: Path):
    submission_dir = tmp_path / "bad_metadata_submission"
    write_clean_submission(submission_dir)
    (submission_dir / "metadata.yaml").write_text(
        """paper_title: Demo Paper
venue: ICLR 2025
author_repo_url: https://github.com/author/original-repo
pinned_commit_sha: abc123
categories:
  - Code Development
internal_tree_key: demo_paper_main_reproduction
cuda_version: "12.1"
""",
        encoding="utf-8",
    )

    result = run_audit(submission_dir)

    assert "invalid_pinned_commit_sha" in categories(result)


def test_format_template_residue(tmp_path: Path):
    submission_dir = tmp_path / "template_residue_submission"
    write_clean_submission(submission_dir)
    (submission_dir / "addendum.md").write_text(
        """# Addendum

TODO: fill in the final reproduction notes.
""",
        encoding="utf-8",
    )

    result = run_audit(submission_dir)

    assert "template_residue" in categories(result)
