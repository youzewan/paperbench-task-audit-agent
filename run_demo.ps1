Write-Host "========================================"
Write-Host "PaperBench Task Audit Agent Full Demo"
Write-Host "========================================"
Write-Host ""

Write-Host "[1/5] Running unit tests..."
pytest -q

if ($LASTEXITCODE -ne 0) {
    Write-Host ""
    Write-Host "Unit tests failed. Please fix tests before running the demo." -ForegroundColor Red
    exit 1
}

Write-Host ""
Write-Host "[2/5] Auditing clean example..."
paperbench-audit examples\bad_submission --out outputs\demo_clean_audit

if ($LASTEXITCODE -ne 0) {
    Write-Host ""
    Write-Host "Clean example audit failed." -ForegroundColor Red
    exit 1
}

Write-Host ""
Write-Host "[3/5] Auditing flawed showcase example..."
paperbench-audit examples\showcase_bad_submission --out outputs\demo_showcase_bad_audit

if ($LASTEXITCODE -ne 0) {
    Write-Host ""
    Write-Host "Flawed showcase audit failed." -ForegroundColor Red
    exit 1
}

Write-Host ""
Write-Host "[4/5] Auditing fixed showcase example..."
paperbench-audit examples\showcase_fixed_submission --out outputs\demo_showcase_fixed_audit

if ($LASTEXITCODE -ne 0) {
    Write-Host ""
    Write-Host "Fixed showcase audit failed." -ForegroundColor Red
    exit 1
}

Write-Host ""
Write-Host "[5/5] Comparing before and after audits..."
paperbench-compare outputs\demo_showcase_bad_audit outputs\demo_showcase_fixed_audit --out outputs\demo_compare

if ($LASTEXITCODE -ne 0) {
    Write-Host ""
    Write-Host "Audit comparison failed." -ForegroundColor Red
    exit 1
}

Write-Host ""
Write-Host "========================================"
Write-Host "Full demo completed successfully." -ForegroundColor Green
Write-Host "========================================"
Write-Host ""
Write-Host "Generated outputs:"
Write-Host "- outputs\demo_clean_audit\audit_report.md"
Write-Host "- outputs\demo_showcase_bad_audit\audit_report.md"
Write-Host "- outputs\demo_showcase_bad_audit\repair_plan.md"
Write-Host "- outputs\demo_showcase_fixed_audit\audit_report.md"
Write-Host "- outputs\demo_compare\audit_compare.md"
Write-Host ""
Write-Host "Useful commands:"
Write-Host "Get-Content -Raw outputs\demo_showcase_bad_audit\repair_plan.md"
Write-Host "Get-Content -Raw outputs\demo_compare\audit_compare.md"
