# PaperBench Task Audit Agent

A rule-grounded audit tool for checking PaperBench-style task packages.

This project statically audits task design files such as `task_tree.json`, `rubric.json`, `grader.py`, `metadata.yaml`, `addendum.md`, and `blacklist.txt`. It focuses on task-rubric-grader alignment, hidden grading requirements, non-core scoring tasks, path contract consistency, grader risks, metadata consistency, blacklist checks, and formatting issues.

## 1. Project Purpose

AI agent benchmark tasks often depend on complex task packages. A task may look complete on the surface but still contain serious design problems, such as:

- the task description does not disclose an artifact that the rubric checks;
- the grader reads a hidden file path that the agent was never told to produce;
- environment setup, dataset downloads, model loading, or smoke tests are treated as scored tasks;
- the rubric checks files, fields, functions, or paths that are not publicly required;
- the grader contains hardcoded pass logic, unsafe subprocess calls, or network access;
- metadata, blacklist, task categories, and output paths are inconsistent.

This tool provides a first-pass static audit to catch these issues before submission.

## 2. Core Capabilities

The current version checks:

- required files and empty required files;
- JSON/YAML parse errors;
- minimal schema issues;
- task tree structure;
- duplicate task IDs;
- parent nodes incorrectly containing scoring or category fields;
- leaf tasks missing visible output artifact paths;
- task-rubric-grader alignment;
- hidden artifact requirements in rubric criteria;
- hidden path checks in `grader.py`;
- non-standard output paths;
- overbroad path contracts in leaf tasks;
- non-core scoring tasks, including environment setup, resource downloads, model loading, smoke tests, and bookkeeping;
- invalid self-attestation compliance tasks;
- grader static risks, including hardcoded pass logic, network access, subprocess calls without timeout, broad exception handling, and private path usage;
- metadata and blacklist consistency;
- template residue, path typos, duplicate Dockerfile `FROM` lines, and other format issues.

## 3. Expected Input Structure

A task package should look like this:

```text
submission/
 task_tree.json
 rubric.json
 grader.py
 metadata.yaml
 addendum.md
 blacklist.txt
```

Optional files such as `Dockerfile` may also be inspected when present.

## 4. Installation

Create and activate a virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```powershell
pip install -r requirements.txt
pip install -e . --no-build-isolation --no-deps
```

If your `pip` is forced to use a mirror that causes dependency errors, install dependencies manually first:

```powershell
pip install pydantic pyyaml rich typer python-dotenv -i https://pypi.org/simple
pip install -e . --no-build-isolation --no-deps
```

## 5. Usage

Run the audit:

```powershell
paperbench-audit examples\bad_submission --out outputs\audit_result
```

Or run it as a Python module:

```powershell
python -m paperbench_audit_agent.cli examples\bad_submission --out outputs\audit_result
```

The tool writes three output files:

```text
outputs/audit_result/
 audit_result.json
 audit_report.md
 issue_table.csv
```

## 6. Output Files

### audit_result.json

A structured machine-readable audit result.

It includes:

- final decision;
- issue summary;
- issue severity;
- issue category;
- evidence;
- reason;
- suggestion;
- source file;
- task ID;
- checker name.

### audit_report.md

A human-readable audit report.

It is designed for manual review and includes:

- audit summary;
- final decision;
- issue evidence;
- issue reason;
- repair suggestion;
- current module coverage.

### issue_table.csv

A spreadsheet-friendly issue table.

It is useful for:

- batch review;
- filtering by severity;
- tracking recurring task design problems;
- preparing返修意见.

## 7. Decision Labels

The current decision rule is:

```text
2 or more critical issues  reject / 不建议提交
1 critical issue  major_revision / 重返修
3 or more major issues  revision / 返修
1 to 2 major issues  minor_revision / 小修后通过
minor/info only  minor_revision / 小修后通过
no issues  pass / 通过
```

## 8. Example Issue Categories

Common issue categories include:

```text
missing_required_file
empty_required_file
structured_file_parse_error
unexpected_top_level_schema
duplicate_task_id
internal_node_has_scoring_fields
internal_node_has_leaf_category
leaf_missing_output_contract
rubric_references_unknown_task
leaf_task_missing_rubric
rubric_hidden_artifact_requirement
grader_hidden_path_check
overbroad_leaf_path_contract
nonstandard_submission_path_in_task
non_core_resource_download_or_loading_task
invalid_self_attestation_compliance_task
grader_hardcoded_pass_risk
grader_subprocess_missing_timeout
grader_network_access_risk
invalid_pinned_commit_sha
author_repo_not_in_blacklist
template_residue
obvious_path_typo
duplicate_dockerfile_from
```

## 9. Project Architecture

```text
src/paperbench_audit_agent/
 cli.py
 loader.py
 models.py
 audit_engine.py
 report_writer.py
 checks/
     file_check.py
     schema_check.py
     task_tree_check.py
     alignment_check.py
     path_contract_check.py
     non_core_task_check.py
     grader_check.py
     metadata_check.py
     format_check.py
```

## 10. Checker Overview

### file_check.py

Checks whether required files exist and whether required files are empty.

### schema_check.py

Checks whether JSON/YAML files can be parsed and whether their top-level structures are plausible.

### task_tree_check.py

Checks task tree structure, duplicate task IDs, parent-node scoring problems, category placement, leaf descriptions, output contracts, and root-branch leaf count.

### alignment_check.py

Checks whether task descriptions, rubric criteria, and grader behavior are aligned.

It catches hidden requirements such as:

- rubric checks a file that task description never mentions;
- grader reads a path that task/rubric never disclose;
- rubric references a task ID that does not exist;
- a leaf task has no matching rubric.

### path_contract_check.py

Checks whether output artifact paths are standard and clear.

It focuses on:

- `/workspace/submission/code/`;
- `/workspace/submission/outputs/`;
- `/workspace/submission/metrics.json`;
- `/workspace/submission/REPORT.md`.

### non_core_task_check.py

Detects task leaves that should not be scored as paper-core work, including:

- Docker or environment setup;
- dataset or model download;
- checkpoint loading;
- smoke tests;
- status files;
- log collection;
- self-attestation about not using blocked sources.

### grader_check.py

Performs static checks on `grader.py`.

It detects:

- missing entrypoint;
- hardcoded pass logic;
- subprocess without timeout;
- network access;
- private paths;
- broad exception handling that allows pass;
- lack of visible submission artifact checks.

### metadata_check.py

Checks metadata and blacklist consistency.

It detects:

- invalid `pinned_commit_sha`;
- invalid categories;
- missing `internal_tree_key`;
- CUDA 13 signals;
- empty blacklist;
- author repository not included in blacklist.

### format_check.py

Checks obvious formatting and template-quality issues.

It detects:

- TODO / TBD / placeholder residue;
- path typos;
- duplicate Markdown paragraphs;
- duplicate Dockerfile `FROM` lines;
- invalid task category values;
- empty structured fields.

## 11. Design Principle

This project uses a rule-first architecture.

The audit engine does not rely on an LLM to decide the final result. Instead, each checker produces structured `Issue` objects with:

- severity;
- category;
- evidence;
- reason;
- suggestion;
- source file;
- task ID;
- checker name.

This makes the audit easier to debug, reproduce, and extend.

## 12. Current Limitations

This tool is a static first-pass auditor.

It does not:

- execute submitted code;
- run the grader;
- verify online facts;
- confirm whether a paper is actually eligible;
- prove whether a blocked source was accessed;
- replace human review.

It is designed to help reviewers quickly detect common task design and packaging risks.

## 13. Example Command

```powershell
paperbench-audit examples\bad_submission --out outputs\project_clean_audit
```

Then inspect the generated report:

```powershell
Get-Content -Raw outputs\project_clean_audit\audit_report.md
```

## 14. Planned Improvements

Planned extensions include:

- stronger rubric tree parsing;
- deeper grader AST analysis;
- unit tests for each checker;
- optional LLM-assisted semantic review for paper-core relevance;
- batch audit mode for multiple task packages;
- Streamlit or web interface;
- exportable reviewer-facing HTML report.

## 15. Portfolio Positioning

This project demonstrates the ability to build a rule-grounded AI agent evaluation workflow for complex benchmark tasks.

It is especially relevant to:

- AI agent evaluation;
- benchmark task design;
- LLM application QA;
- rubric and grader alignment;
- enterprise AI workflow auditing;
- task package validation.

## 16. Showcase Bad Example

This repository includes a deliberately flawed example package:

```text
examples/showcase_bad_submission/
```

Run:

```powershell
paperbench-audit examples\showcase_bad_submission --out outputs\showcase_bad_audit
```

This example is designed to trigger multiple realistic audit issues, including:

- parent node category misuse;
- hidden rubric artifact requirements;
- orphan rubric task IDs;
- hidden grader path checks;
- non-standard submission paths;
- non-core resource download tasks;
- invalid self-attestation compliance tasks;
- subprocess calls without timeout;
- invalid pinned commit SHA;
- invalid metadata category;
- CUDA 13 environment signal;
- author repository missing from blacklist;
- template residue.

The generated report can be used as a portfolio demo to show how the audit engine identifies task design, grader, metadata, and formatting risks.

## 18. Optional LLM-Assisted Semantic Review

The project also supports an optional LLM-assisted semantic review layer.

The static audit engine is rule-grounded and deterministic. The semantic review layer adds AI-assisted judgment for issues that are difficult to detect with regular expressions or file-path rules alone.

If `OPENAI_API_KEY` is set, the audit engine runs additional semantic checks for:

- whether a leaf task is genuinely related to the paper-core method, experiment, metric, ablation, or result analysis;
- whether the task description and rubric criterion are semantically aligned;
- whether the rubric is too broad, too weak, or checks a different deliverable from the task;
- whether `grader.py` meaningfully validates the task or only performs weak checks such as file existence checks;
- whether a task looks generic, template-like, or disconnected from the paper's actual contribution.

Set the API key in the current PowerShell session:

```powershell
$env:OPENAI_API_KEY="your_api_key"
```

Optionally set the model:

```powershell
$env:PBAA_LLM_MODEL="gpt-5.5"
```

Run semantic-enhanced audit:

```powershell
paperbench-audit examples\showcase_bad_submission --out outputs\semantic_showcase_audit
```

Inspect the generated report:

```powershell
Get-Content -Raw outputs\semantic_showcase_audit\audit_report.md
```

When semantic review is active, the report may include additional issue categories such as:

```text
semantic_non_core_task
semantic_template_like_task
semantic_task_rubric_mismatch
semantic_overbroad_rubric
semantic_weak_rubric
semantic_grader_too_weak
semantic_grader_not_core_validating
semantic_grader_mismatch
```

If no API key is configured, semantic review is skipped safely and the static audit engine still runs normally.

This makes the project a hybrid audit system:

```text
rule-based static checks
+ optional LLM semantic review
+ structured issue reporting
```

The rule-based layer provides reproducible hard evidence, while the semantic layer helps identify higher-level task-design problems such as weak rubrics, non-core task design, and insufficient grader validity.

## 19. Agentic Repair Planner

The audit workflow also generates a repair plan.

When issues are found, the system groups them into repair areas such as:

- package completeness;
- schema and format;
- task tree structure;
- hidden requirements;
- task-rubric alignment;
- output contract;
- non-core scoring tasks;
- invalid compliance design;
- grader validity;
- grader safety;
- metadata and blacklist;
- format cleanup.

Run:

```powershell
paperbench-audit examples\showcase_bad_submission --out outputs\repair_showcase_audit
```

The output directory includes:

```text
repair_plan.json
repair_plan.md
```

The repair plan gives a prioritized roadmap for fixing the submission package before rerunning the audit.

## 22. Test Coverage

The project includes pytest coverage for the main audit workflow.

Current test coverage includes:

- clean package pass behavior;
- missing required files;
- invalid JSON schema handling;
- hidden rubric artifact detection;
- non-standard output path detection;
- invalid self-attestation task detection;
- hardcoded grader pass risk;
- invalid pinned commit SHA;
- template residue detection;
- repair planner grouping;
- report writer output files;
- before/after audit comparison.

Run:

```powershell
pytest -q
```

Expected result:

```text
12 passed
```
