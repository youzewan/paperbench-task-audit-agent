from __future__ import annotations

import re

from paperbench_audit_agent.models import Issue, Submission


ENTRYPOINT_PATTERN = re.compile(
    r"def\s+(grade|evaluate|main|run_grader|score)\s*\(",
    flags=re.IGNORECASE,
)

HARDCODED_PASS_PATTERNS = [
    r"return\s+True\b",
    r"return\s+1(?:\.0)?\b",
    r"return\s+\{\s*[\"']score[\"']\s*:\s*1(?:\.0)?\s*\}",
    r"score\s*=\s*1(?:\.0)?\b",
    r"passed\s*=\s*True\b",
]

DANGEROUS_EXECUTION_PATTERNS = [
    r"\beval\s*\(",
    r"\bexec\s*\(",
    r"\bos\.system\s*\(",
    r"\bsubprocess\.(run|Popen|call|check_call|check_output)\s*\(",
]

NETWORK_PATTERNS = [
    r"\bimport\s+requests\b",
    r"\bfrom\s+requests\s+import\b",
    r"\bimport\s+urllib\b",
    r"\bfrom\s+urllib\s+import\b",
    r"\bhttp://",
    r"\bhttps://",
    r"\bwget\s+",
    r"\bcurl\s+",
    r"\bgit\s+clone\b",
]

PRIVATE_PATH_PATTERNS = [
    r"/mnt/data/[A-Za-z0-9_\-./]*",
    r"/home/oai/[A-Za-z0-9_\-./]*",
    r"/root/[A-Za-z0-9_\-./]*",
    r"/tmp/[A-Za-z0-9_\-./]*",
]

BROAD_EXCEPTION_PASS_PATTERNS = [
    r"except\s+Exception\s*:\s*\n\s*return\s+True",
    r"except\s*:\s*\n\s*return\s+True",
    r"except\s+Exception\s*:\s*\n\s*pass",
    r"except\s*:\s*\n\s*pass",
]

SUBPROCESS_CALL_PATTERN = re.compile(
    r"subprocess\.(run|Popen|call|check_call|check_output)\s*\((?P<args>[^)]*)\)",
    flags=re.DOTALL,
)


def run_grader_checks(submission: Submission) -> list[Issue]:
    """
    Run static checks over grader.py.

    This checker does not execute grader.py. It only inspects text patterns that
    often indicate hidden, unsafe, or too-broad grading logic.
    """

    grader_file = submission.get_file("grader.py")
    grader_text = submission.get_text("grader.py")

    if grader_file is None or not grader_file.exists:
        return []

    issues: list[Issue] = []

    issues.extend(check_empty_grader(grader_text))
    issues.extend(check_missing_entrypoint(grader_text))
    issues.extend(check_hardcoded_pass(grader_text))
    issues.extend(check_dangerous_execution(grader_text))
    issues.extend(check_subprocess_timeout(grader_text))
    issues.extend(check_network_access(grader_text))
    issues.extend(check_private_paths(grader_text))
    issues.extend(check_broad_exception_pass(grader_text))
    issues.extend(check_no_workspace_submission_reference(grader_text))

    return issues


def check_empty_grader(grader_text: str) -> list[Issue]:
    if grader_text.strip():
        return []

    return [
        Issue(
            severity="critical",
            category="empty_grader_file",
            source_file="grader.py",
            location="grader.py",
            evidence="grader.py is empty.",
            reason=(
                "An empty grader cannot verify any submitted artifact, metric, implementation, "
                "or report content."
            ),
            suggestion=(
                "Implement grader.py with explicit checks that correspond to the public task "
                "description and rubric criteria."
            ),
            checker="grader_check.check_empty_grader",
        )
    ]


def check_missing_entrypoint(grader_text: str) -> list[Issue]:
    if not grader_text.strip():
        return []

    if ENTRYPOINT_PATTERN.search(grader_text):
        return []

    return [
        Issue(
            severity="major",
            category="grader_missing_entrypoint",
            source_file="grader.py",
            location="grader.py",
            evidence=(
                "grader.py does not define a visible entrypoint such as "
                "grade(), evaluate(), main(), run_grader(), or score()."
            ),
            reason=(
                "A grader should expose a clear callable entrypoint so the grading process "
                "is reproducible and easy to inspect."
            ),
            suggestion=(
                "Add a clear entrypoint function, preferably `grade()`, and make sure it "
                "returns structured grading results."
            ),
            checker="grader_check.check_missing_entrypoint",
        )
    ]


def check_hardcoded_pass(grader_text: str) -> list[Issue]:
    issues: list[Issue] = []

    for pattern in HARDCODED_PASS_PATTERNS:
        match = re.search(pattern, grader_text, flags=re.IGNORECASE)

        if match:
            issues.append(
                Issue(
                    severity="critical",
                    category="grader_hardcoded_pass_risk",
                    source_file="grader.py",
                    location="grader.py",
                    evidence=f"grader.py contains hardcoded pass-like expression `{match.group(0)}`.",
                    reason=(
                        "A grader that directly returns success or assigns a full score without "
                        "artifact-dependent checks can be bypassed and does not validate task completion."
                    ),
                    suggestion=(
                        "Replace hardcoded success logic with explicit checks against submitted files, "
                        "fields, metrics, functions, or report evidence disclosed in the task and rubric."
                    ),
                    checker="grader_check.check_hardcoded_pass",
                )
            )
            break

    return issues


def check_dangerous_execution(grader_text: str) -> list[Issue]:
    issues: list[Issue] = []

    for pattern in DANGEROUS_EXECUTION_PATTERNS:
        match = re.search(pattern, grader_text)

        if match:
            category = "grader_dynamic_code_execution_risk"
            severity = "major"

            if "subprocess" in match.group(0):
                category = "grader_subprocess_execution_risk"

            issues.append(
                Issue(
                    severity=severity,
                    category=category,
                    source_file="grader.py",
                    location="grader.py",
                    evidence=f"grader.py uses `{match.group(0)}`.",
                    reason=(
                        "Dynamic execution or shell execution can make the grader unsafe, "
                        "environment-dependent, or vulnerable to submitted code side effects."
                    ),
                    suggestion=(
                        "Avoid eval/exec/shell execution when possible. If subprocess is necessary, "
                        "use a fixed command, isolated working directory, explicit timeout, and "
                        "safe error handling."
                    ),
                    checker="grader_check.check_dangerous_execution",
                )
            )

    return issues


def check_subprocess_timeout(grader_text: str) -> list[Issue]:
    issues: list[Issue] = []

    for match in SUBPROCESS_CALL_PATTERN.finditer(grader_text):
        call_text = match.group(0)
        args_text = match.group("args")

        if "timeout=" not in args_text:
            issues.append(
                Issue(
                    severity="major",
                    category="grader_subprocess_missing_timeout",
                    source_file="grader.py",
                    location="grader.py",
                    evidence=f"Subprocess call lacks timeout: `{shorten(call_text)}`.",
                    reason=(
                        "A grader that launches a subprocess without a timeout can hang indefinitely "
                        "on long-running or adversarial submissions."
                    ),
                    suggestion=(
                        "Add an explicit timeout to every subprocess call, and handle timeout errors "
                        "as safe grading failures."
                    ),
                    checker="grader_check.check_subprocess_timeout",
                )
            )

    return issues


def check_network_access(grader_text: str) -> list[Issue]:
    issues: list[Issue] = []

    for pattern in NETWORK_PATTERNS:
        match = re.search(pattern, grader_text, flags=re.IGNORECASE)

        if match:
            issues.append(
                Issue(
                    severity="major",
                    category="grader_network_access_risk",
                    source_file="grader.py",
                    location="grader.py",
                    evidence=f"grader.py contains network-related signal `{match.group(0)}`.",
                    reason=(
                        "A grader should not depend on live network access, remote URLs, or cloning "
                        "repositories during grading. This can violate reproducibility and source-control constraints."
                    ),
                    suggestion=(
                        "Remove network access from grader.py. Use local fixtures or disclosed cached resources "
                        "that are part of the public grading contract."
                    ),
                    checker="grader_check.check_network_access",
                )
            )
            break

    return issues


def check_private_paths(grader_text: str) -> list[Issue]:
    issues: list[Issue] = []

    for pattern in PRIVATE_PATH_PATTERNS:
        for match in re.finditer(pattern, grader_text):
            issues.append(
                Issue(
                    severity="major",
                    category="grader_private_or_temp_path_risk",
                    source_file="grader.py",
                    location="grader.py",
                    evidence=f"grader.py references private or temporary path `{match.group(0)}`.",
                    reason=(
                        "Private or temporary paths make grading environment-dependent and can create "
                        "hidden requirements that are not visible to the submitting agent."
                    ),
                    suggestion=(
                        "Use disclosed submission artifacts under /workspace/submission/ or documented "
                        "grader fixtures under the public grading contract."
                    ),
                    checker="grader_check.check_private_paths",
                )
            )

    return issues


def check_broad_exception_pass(grader_text: str) -> list[Issue]:
    issues: list[Issue] = []

    for pattern in BROAD_EXCEPTION_PASS_PATTERNS:
        match = re.search(pattern, grader_text, flags=re.IGNORECASE)

        if match:
            issues.append(
                Issue(
                    severity="critical",
                    category="grader_broad_exception_allows_pass",
                    source_file="grader.py",
                    location="grader.py",
                    evidence=f"grader.py contains broad exception handling pattern `{shorten(match.group(0))}`.",
                    reason=(
                        "A grader that catches broad exceptions and then passes, or silently ignores "
                        "failures, can incorrectly reward broken submissions."
                    ),
                    suggestion=(
                        "Handle expected exceptions explicitly and convert unexpected exceptions into "
                        "safe grading failures with clear diagnostic messages."
                    ),
                    checker="grader_check.check_broad_exception_pass",
                )
            )
            break

    return issues


def check_no_workspace_submission_reference(grader_text: str) -> list[Issue]:
    """
    A weak signal: grader.py does not appear to inspect /workspace/submission at all.

    This is only a minor issue because some graders may use imported fixtures or helper APIs,
    but it is still useful for early screening.
    """

    if not grader_text.strip():
        return []

    if "/workspace/submission" in grader_text or "submission_dir" in grader_text:
        return []

    return [
        Issue(
            severity="minor",
            category="grader_no_visible_submission_artifact_reference",
            source_file="grader.py",
            location="grader.py",
            evidence=(
                "grader.py does not visibly reference /workspace/submission or a submission_dir variable."
            ),
            reason=(
                "Most benchmark graders should inspect submitted artifacts. If no submission artifact "
                "is referenced, the grader may be incomplete, overly indirect, or hard to audit statically."
            ),
            suggestion=(
                "Make submitted artifact checks explicit in grader.py, or document the helper function "
                "that resolves the submission directory."
            ),
            checker="grader_check.check_no_workspace_submission_reference",
        )
    ]


def shorten(text: str, max_length: int = 120) -> str:
    compact = " ".join(str(text).split())

    if len(compact) <= max_length:
        return compact

    return compact[: max_length - 3] + "..."
