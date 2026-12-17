"""Verify a mounted Kaggle smoke checkpoint, inference, and optimizer continuation."""

import argparse
import json
from pathlib import Path
import sys
import tempfile

from kaggle_checkpoints import ROOT, restore

sys.path.insert(0, str(ROOT / "backend"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mounted", type=Path)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    from research_lab.neural import train
    from sentence_transformers import SentenceTransformer
    import numpy as np

    work_root = ROOT / ".codex-test/research"
    work_root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=work_root) as directory:
        root = Path(directory)
        recovered = root / "recovered"
        snapshot = restore(args.mounted, recovered)
        checkpoint = snapshot["training_checkpoint"]
        if not checkpoint:
            raise ValueError("The mounted dataset has no training checkpoint.")
        model_dir = recovered / checkpoint
        before = json.loads((model_dir / "training-manifest.json").read_text())
        if before["kind"] != "kaggle_persistence_smoke":
            raise ValueError("This verification command expects the authored-pair smoke checkpoint.")
        model = SentenceTransformer(str(model_dir), device="cpu", local_files_only=True,
                                    trust_remote_code=False, model_kwargs={"use_safetensors": True})
        pairs = ROOT / "research/fixtures/training_pairs.json"
        examples = json.loads(pairs.read_text())
        probe = [examples[0]["query"], examples[0]["positive"]]
        vectors = model.encode(probe, normalize_embeddings=True, show_progress_bar=False)
        if vectors.shape != (2, 384) or not np.isfinite(vectors).all() or not np.allclose(np.linalg.norm(vectors, axis=1), 1):
            raise ValueError("Restored checkpoint produced invalid probe embeddings.")
        continued = train({
            "pairs": str(pairs), "steps": 1, "seed": before["seed"], "kind": before["kind"],
            "checkpoint_output": str(root / "continued"), "resume_from": str(model_dir),
        })
        if continued["resumed_from_step"] != before["checkpoint_step"] or continued["checkpoint_step"] != before["checkpoint_step"] + 1:
            raise ValueError("The restored optimizer did not advance by one step.")
        result = {
            "snapshot_git_commit": snapshot["git_commit"],
            "snapshot_archive_sha256": snapshot["archive_sha256"],
            "verified_files": len(snapshot["files"]),
            "checkpoint": checkpoint,
            "probe_shape": list(vectors.shape),
            "probe_cosine_similarity": float(vectors[0] @ vectors[1]),
            "resumed_from_step": continued["resumed_from_step"],
            "final_step": continued["checkpoint_step"],
            "max_parameter_delta": continued["max_parameter_delta"],
            "reload_max_abs_error": continued["reload_max_abs_error"],
            "runtime": continued["runtime"],
        }
    with args.report.open("x", encoding="utf-8") as report:
        report.write(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
