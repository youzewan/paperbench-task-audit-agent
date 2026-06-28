from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml

from paperbench_audit_agent.models import LoadedFile, Submission


REQUIRED_FILES: list[str] = [
    "task_tree.json",
    "rubric.json",
    "grader.py",
    "metadata.yaml",
    "addendum.md",
    "blacklist.txt",
]


TEXT_EXTENSIONS = {
    ".py",
    ".md",
    ".txt",
    ".yaml",
    ".yml",
    ".json",
}


def load_submission(root_dir: str | Path) -> Submission:
    """
    Load a PaperBench-style submission directory.

    This function does not judge whether the files are valid.
    It only loads existing files and records parsing errors.
    """

    root_path = Path(root_dir).resolve()
    submission = Submission(root_dir=root_path)

    for filename in REQUIRED_FILES:
        file_path = root_path / filename
        loaded_file = load_file(file_path, filename)
        submission.files[filename] = loaded_file

    return submission


def load_file(file_path: Path, filename: str | None = None) -> LoadedFile:
    """
    Load a single file.

    For JSON/YAML files:
        Store both raw text and parsed data if parsing succeeds.

    For Markdown/TXT/PY files:
        Store raw text only.

    This loader accepts UTF-8 BOM because Windows PowerShell's
    Set-Content -Encoding UTF8 may write BOM by default.
    """

    display_name = filename or file_path.name

    if not file_path.exists():
        return LoadedFile(
            name=display_name,
            path=file_path,
            exists=False,
            text=None,
            data=None,
            parse_error="File does not exist.",
        )

    try:
        # utf-8-sig automatically removes a UTF-8 BOM if present.
        text = file_path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        try:
            text = file_path.read_text(encoding="utf-8")
        except Exception as exc:
            return LoadedFile(
                name=display_name,
                path=file_path,
                exists=True,
                text=None,
                data=None,
                parse_error=f"Failed to read file as text: {exc}",
            )
    except Exception as exc:
        return LoadedFile(
            name=display_name,
            path=file_path,
            exists=True,
            text=None,
            data=None,
            parse_error=f"Failed to read file: {exc}",
        )

    # Extra safety: remove BOM if it survived decoding.
    text = text.lstrip("\ufeff")

    suffix = file_path.suffix.lower()
    data: Any = None
    parse_error: str | None = None

    if suffix == ".json":
        try:
            data = json.loads(text)
        except Exception as exc:
            parse_error = f"Invalid JSON: {exc}"

    elif suffix in {".yaml", ".yml"}:
        try:
            data = yaml.safe_load(text)
        except Exception as exc:
            parse_error = f"Invalid YAML: {exc}"

    return LoadedFile(
        name=display_name,
        path=file_path,
        exists=True,
        text=text,
        data=data,
        parse_error=parse_error,
    )


def list_loaded_files(submission: Submission) -> list[dict[str, object]]:
    """
    Return a simple list of loaded file metadata.
    Useful for debugging and CLI display.
    """

    return [
        loaded_file.to_dict()
        for loaded_file in submission.files.values()
    ]
