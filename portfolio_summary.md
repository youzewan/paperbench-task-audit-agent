# Portfolio Summary: PaperBench Task Audit Agent

## Project Name

PaperBench Task Audit Agent

## One-Sentence Summary

A hybrid rule-based and optional LLM-assisted audit agent that reviews PaperBench-style benchmark task packages, generates audit plans, detects task-rubric-grader risks, produces repair plans, and compares before/after audit results.

## Project Positioning

This project is an AI agent evaluation and benchmark-quality audit system.

It is designed for reviewing complex benchmark task packages where task descriptions, rubrics, graders, metadata, addenda, and blacklists must remain aligned.

The project demonstrates how to convert human benchmark-audit standards into an executable agentic workflow.

## Core Workflow

The system supports a full audit loop:

```text
load submission
 build audit plan
 run selected checkers
 generate audit report
 generate repair plan
 re-audit fixed package
 compare before/after results
```

## Problem

AI agent benchmark tasks are often multi-file packages. Even when the package looks complete, it may contain hidden or inconsistent requirements.

Common risks include:

- rubric checks that are not disclosed in the task;
- grader paths that the agent was never told to produce;
- task-rubric-grader mismatch;
- non-core tasks receiving score;
- environment setup or resource download tasks being treated as paper-core work;
- self-attestation compliance tasks that cannot be independently verified;
- weak graders that only check file existence;
- unsafe grader behavior such as subprocess calls without timeout;
- metadata and blacklist inconsistencies;
- formatting residue from templates.

These issues can make benchmark tasks unfair, unreliable, or hard to reproduce.

## Solution

The project provides a modular audit agent with three layers:

```text
1. Rule-based static audit engine
2. Optional LLM-assisted semantic review
3. Agentic workflow layer for planning, repair, and comparison
```

The system outputs:

- `audit_result.json`
- `audit_report.md`
- `issue_table.csv`
- `audit_plan.json`
- `repair_plan.json`
- `repair_plan.md`
- `audit_compare.json`
- `audit_compare.md`

## Main Capabilities

### 1. Agentic Audit Planning

The planner inspects the submission package and decides which checkers should run.

It records:

- selected checkers;
- skipped checkers;
- reason for each decision;
- execution priority.

This makes the workflow more agent-like than a fixed static script.

### 2. Rule-Based Audit Checks

The rule engine detects:

- missing required files;
- empty package files;
- JSON/YAML parse errors;
- invalid task tree structure;
- duplicate task IDs;
- missing leaf output contracts;
- task-rubric-grader misalignment;
- hidden rubric artifacts;
- hidden grader paths;
- non-standard output paths;
- non-core scoring tasks;
- invalid self-attestation compliance tasks;
- grader hardcoded pass risks;
- unsafe grader behavior;
- metadata and blacklist issues;
- template residue and formatting problems.

### 3. Optional LLM Semantic Review

When `OPENAI_API_KEY` is configured, the system can additionally review:

- whether a task is genuinely related to the paper-core work;
- whether task and rubric are semantically aligned;
- whether the grader meaningfully validates the task;
- whether a task is too generic or template-like;
- whether a rubric is too broad or too weak.

If no API key is configured, semantic review is skipped safely.

### 4. Repair Planner

The repair planner groups issues into actionable repair areas, including:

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

It generates both machine-readable and human-readable repair plans.

### 5. Before/After Audit Comparison

The comparison module compares two audit results and reports:

- resolved issues;
- new issues;
- persistent issues;
- severity movement;
- decision change.

This supports an end-to-end repair and re-audit workflow.

## Technical Stack

- Python
- Typer
- Rich
- PyYAML
- Pydantic
- pytest
- OpenAI SDK as optional semantic review dependency
- PowerShell-based local development workflow

## CLI Commands

Run audit:

```powershell
paperbench-audit examples\showcase_bad_submission --out outputs\demo_showcase_bad_audit
```

Run comparison:

```powershell
paperbench-compare outputs\demo_showcase_bad_audit outputs\demo_showcase_fixed_audit --out outputs\demo_compare
```

Run full demo:

```powershell
.\run_demo.ps1
```

Run tests:

```powershell
pytest -q
```

## Engineering Value

This project demonstrates:

- modular Python architecture;
- deterministic static analysis;
- optional LLM-based semantic judgment;
- agentic planning;
- structured issue reporting;
- repair plan generation;
- before/after workflow comparison;
- CLI tooling;
- test coverage;
- reproducible local demo.

It is stronger than a simple prompt-based reviewer because the system separates hard rule evidence, semantic judgment, planning, and repair guidance.

## Portfolio Positioning

This project can be positioned for roles such as:

- AI Agent Evaluation Specialist
- LLM Evaluation Engineer
- AI Workflow Engineer
- Benchmark Task Designer
- AI QA Engineer
- LLM Application Engineer
- AI Product Operations
- Enterprise AI Consultant

## Resume Bullet Examples

- Built a hybrid rule-based and optional LLM-assisted audit agent for PaperBench-style benchmark task packages, detecting task-rubric-grader misalignment, hidden grading requirements, non-core scoring tasks, grader risks, metadata issues, and formatting errors.
- Designed an agentic audit workflow that generates audit plans, runs selected checkers, produces structured issue reports, creates prioritized repair plans, and compares before/after audit results.
- Implemented modular Python checkers, CLI commands, JSON/Markdown/CSV report generation, repair planning, audit comparison, and pytest coverage.
- Created clean, flawed, and fixed showcase packages to demonstrate the full audit  repair plan  re-audit  comparison loop.

## Current Limitations

The tool is still a static-first auditor.

It does not:

- execute submitted code;
- run real benchmark training;
- verify online paper eligibility;
- prove whether a blocked source was actually accessed;
- automatically patch task files;
- replace expert human review.

Its purpose is to accelerate reviewer triage and make common benchmark design risks easier to detect and repair.

## Future Improvements

Possible next steps include:

- AST-based grader analysis;
- zip package ingestion;
- Streamlit web interface;
- HTML report export;
- automatic JSON patch suggestions;
- LLM-assisted patch generation;
- batch audit mode for multiple submissions;
- GitHub Actions CI;
- richer severity calibration based on historical audit outcomes.
