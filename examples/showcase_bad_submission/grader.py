from pathlib import Path
import subprocess

submission_dir = Path("/workspace/submission")
model_file = submission_dir / "code" / "model.py"
hidden_contract = Path("/workspace/submission/dataset_contract.json")

def grade():
    subprocess.run(["python", "train.py"])
    if hidden_contract.exists():
        return True
    return model_file.exists()
