from pathlib import Path

submission_dir = Path("/workspace/submission")
model_file = submission_dir / "code" / "model.py"

def grade():
    return model_file.exists()
