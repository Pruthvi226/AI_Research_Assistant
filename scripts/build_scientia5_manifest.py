"""Build a SHA-256 inventory for the Scientia 5 research artifacts."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "research" / "ARTIFACT_MANIFEST.json"
FILES = [
    "research/AUTONOMOUS_PROGRESS.md",
    "research/DATASET_INTEGRITY_AUDIT_V1.md",
    "research/EXPERIMENT_REGISTRY.json",
    "research/FINAL_TASK_LEDGER.json",
    "research/FINAL_SCIENTIFIC_ACCEPTANCE.md",
    "research/GPU_ENVIRONMENT_AUDIT_2026-12-15.md",
    "research/SCIENTIA_RETRIEVAL_PRIOR_ART_V1.md",
    "research/model_cards/SCIENTIA_NFCORPUS_TRANSFORMER_CUPY_V1.md",
    "research/model_cards/SCIENTIA_NFCORPUS_FROZEN_BASELINES_V1.md",
    "research/reports/nfcorpus-transformer-cupy-v1.json",
    "research/reports/nfcorpus-transformer-diagnostics-v1.json",
    "research/reports/nfcorpus-transformer-gradient-check-v1.json",
    "research/SCIENTIA_5_INITIAL_AUDIT.md",
    "research/SCIENTIA_5_ACCEPTANCE_MATRIX.md",
    "research/model_cards/SCIENTIA_EAR_ARGUANA_DEV_V1.md",
    "research/reports/arguana-development-oracle-v1.json",
    "research/reports/scientia-ear-arguana-development-eval-v1.json",
    "research/reports/scientia-ear-arguana-negfloor50-eval-v1.json",
    "research/reports/scientia-ear-gradient-check-v1.json",
    "scripts/analyze_arguana_oracle.py",
    "scripts/train_scientia_ear_cupy.py",
    "scripts/evaluate_scientia_ear_development.py",
    "scripts/validate_scientia_ear_gradients.py",
    "scripts/build_scientia5_manifest.py",
    "scripts/train_nfcorpus_transformer_cupy.py",
    "scripts/diagnose_nfcorpus_transformer.py",
    "scripts/validate_nfcorpus_transformer_gradients.py",
    "research/manuscript/SCIENTIA_AI.md",
    "research/manuscript/SCIENTIA_AI.pdf",
    "research/manuscript/figures/scientia-ear-development.svg",
    "docs/SCIENTIA_5_TECHNICAL_PRESENTATION.md",
    "docs/SCIENTIA_5_INTERVIEW_PREPARATION.md",
    "docs/SCIENTIA_AI_FINAL_INTERVIEW_PREPARATION.md",
    "scripts/build_final_interview_guide.py",
]

def main() -> None:
    artifacts = []
    for relative in FILES:
        path = ROOT / relative
        if not path.is_file():
            continue
        data = path.read_bytes()
        artifacts.append({
            "path": relative.replace("\\", "/"),
            "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
        })
    checkpoints = []
    for directory in ("research/checkpoints/scientia-ear-arguana-v1", "research/checkpoints/scientia-ear-arguana-negfloor50-v1", "research/checkpoints/nfcorpus-transformer-cupy-v1"):
        for path in sorted((ROOT / directory).glob("*")):
            if path.is_file():
                data = path.read_bytes()
                checkpoints.append({
                    "path": path.relative_to(ROOT).as_posix(),
                    "bytes": len(data),
                    "sha256": hashlib.sha256(data).hexdigest(),
                })
    payload = {
        "manifest_version": 1,
        "project": "Scientia AI 5.0 research continuation",
        "branch": "upgrade/scientia-5-gpu-scientific-research",
        "base_commit": "9946061d369a85fa9a13de3bf7f06de0f0dfb20f",
        "generated_by": "scripts/build_scientia5_manifest.py",
        "artifacts": artifacts,
        "local_only_checkpoints_and_run_reports": checkpoints,
        "private_inputs": [
            "ignored .codex-test ArguAna corpus, queries, qrels, and ranking archive; not copied into public artifact inventory"
        ],
        "limitations": [
            "SHA-256 values establish artifact identity, not scientific validity.",
            "The manifest does not include itself or machine-local private inputs.",
        ],
    }
    OUT.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {OUT} ({len(artifacts)} artifacts)")

if __name__ == "__main__":
    main()
