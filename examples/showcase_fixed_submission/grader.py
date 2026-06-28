from pathlib import Path
import json

submission_dir = Path("/workspace/submission")
model_file = submission_dir / "code" / "model.py"
metrics_file = submission_dir / "metrics.json"
report_file = submission_dir / "REPORT.md"
predictions_file = submission_dir / "outputs" / "predictions.json"

def grade():
    checks = {
        "model_file_exists": model_file.exists(),
        "metrics_file_exists": metrics_file.exists(),
        "report_file_exists": report_file.exists(),
        "predictions_file_exists": predictions_file.exists(),
    }

    if metrics_file.exists():
        try:
            metrics = json.loads(metrics_file.read_text(encoding="utf-8"))
            checks["has_accuracy"] = "accuracy" in metrics
            checks["has_loss"] = "loss" in metrics
        except Exception:
            checks["has_accuracy"] = False
            checks["has_loss"] = False
    else:
        checks["has_accuracy"] = False
        checks["has_loss"] = False

    return all(checks.values())
