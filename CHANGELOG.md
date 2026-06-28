# Changelog

## v0.3.0 - Agentic Audit Workflow

### Added

- Added agentic audit planner.
- Added `audit_plan.json` output.
- Added repair planner.
- Added `repair_plan.json` and `repair_plan.md` outputs.
- Added before/after audit comparison.
- Added `paperbench-compare` CLI command.
- Added fixed showcase example for re-audit comparison.
- Added full demo workflow through `run_demo.ps1`.
- Added pytest coverage for repair planning, report writing, and audit comparison.

### Changed

- The audit engine now runs through the agentic orchestrator.
- Audit reports now include audit plan and repair plan summaries.
- CLI output now displays planned checkers and repair areas.
- Demo workflow now covers audit, repair plan, re-audit, and comparison.

---

## v0.2.0 - Optional LLM Semantic Review

### Added

- Added optional LLM-assisted semantic review layer.
- Added semantic checks for:
  - paper-core task relevance;
  - task-rubric semantic alignment;
  - weak or non-core grader validation.
- Added safe LLM client wrapper.
- Added semantic review prompt templates.
- Added graceful skip behavior when `OPENAI_API_KEY` is not configured.

### Changed

- The system became a hybrid rule-based and optional LLM-assisted audit tool.

---

## v0.1.0 - Static Audit Engine

### Added

- Added CLI command `paperbench-audit`.
- Added required file checks.
- Added JSON/YAML schema checks.
- Added task tree checks.
- Added task-rubric-grader alignment checks.
- Added hidden artifact and hidden path checks.
- Added output path contract checks.
- Added non-core scoring task detection.
- Added invalid self-attestation compliance detection.
- Added static grader risk checks.
- Added metadata and blacklist checks.
- Added format and template residue checks.
- Added JSON, Markdown, and CSV audit outputs.
- Added clean and flawed showcase examples.
- Added pytest coverage for core static checks.
