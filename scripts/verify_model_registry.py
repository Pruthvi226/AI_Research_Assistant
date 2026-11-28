"""Verify all artifacts listed in a local experimental model registry."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from research_lab.model_registry import verify_registry


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("registry", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(verify_registry(args.registry), indent=2))
    except (OSError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")
