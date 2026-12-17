"""Fit a cost-aware retrieval utility policy from measured train-split outcomes.

Input JSON schema: [{split:'train', query_id, features, outcomes:{bm25:{quality,cost},
dense:{...}, hybrid:{...}, hybrid_rerank:{...}}}]. Quality and cost must be
measured on identical training queries. The output is a checksummed JSON model.
"""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from research_lab.adaptive import train_utility_model


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=ROOT / "backend/research_lab/models/adaptive-router-v1.json")
    parser.add_argument("--lambda-cost", type=float, default=0.0)
    args = parser.parse_args()
    source = json.loads(args.input.read_text(encoding="utf-8"))
    rows = source.get("rows") if isinstance(source, dict) else source
    if not isinstance(rows, list):
        raise ValueError("Input must be a row list or prepared training artifact.")
    model = train_utility_model(rows, args.output, args.lambda_cost)
    print(json.dumps({"output": str(args.output), "algorithm": model["algorithm"],
                      "training_rows": model["training_rows"], "checksum": model["checksum"]}, indent=2))


if __name__ == "__main__":
    main()
