"""Compare the actual resumed and uninterrupted CPU smoke checkpoints."""
import json
from pathlib import Path
from safetensors.torch import load_file

ROOT = Path(__file__).resolve().parents[1]


if __name__ == "__main__":
    resumed = load_file(str(ROOT / ".codex-test/research/biencoder-checkpoint-v2/model.safetensors"))
    uninterrupted = load_file(str(ROOT / ".codex-test/research/biencoder-uninterrupted-v1/model.safetensors"))
    if resumed.keys() != uninterrupted.keys():
        raise ValueError("Checkpoint keys differ.")
    maximum = max(float((resumed[key] - uninterrupted[key]).abs().max()) for key in resumed)
    result = {"resumed_total_steps": 2, "uninterrupted_steps": 2, "max_abs_weight_difference": maximum,
              "tolerance": 1e-7, "equivalent": maximum <= 1e-7, "device": "cpu", "serialization": "safetensors"}
    output = ROOT / "research/reports/m2-resume-equivalence.json"
    if output.exists():
        raise ValueError("Verification output already exists.")
    output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result))
    if not result["equivalent"]:
        raise SystemExit(1)
