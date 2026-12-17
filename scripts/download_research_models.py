"""Explicit optional public-model download, pinned and limited to safe assets."""
import hashlib
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from research_lab.neural import RERANKER, RERANKER_REVISION, RERANKER_LOCAL, ENCODER, ENCODER_REVISION, ENCODER_LOCAL


if __name__ == "__main__":
    from huggingface_hub import snapshot_download
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--encoder", action="store_true", help="Download the encoder instead of the reranker.")
    args = parser.parse_args()
    name, revision, destination = (ENCODER, ENCODER_REVISION, ENCODER_LOCAL) if args.encoder else (RERANKER, RERANKER_REVISION, RERANKER_LOCAL)
    snapshot_download(name, revision=revision, local_dir=destination, token=False,
                      allow_patterns=["config.json", "model.safetensors", "tokenizer.json", "tokenizer_config.json",
                                      "special_tokens_map.json", "vocab.txt", "README.md", "modules.json", "1_Pooling/config.json",
                                      "sentence_bert_config.json", "config_sentence_transformers.json"])
    files = {}
    for path in destination.rglob("*"):
        if path.is_file() and ".cache" not in path.parts:
            with path.open("rb") as stream:
                files[path.relative_to(destination).as_posix()] = hashlib.file_digest(stream, "sha256").hexdigest()
    metadata = {"model": name, "revision": revision, "license": "Apache-2.0", "files": files}
    (destination / "download-manifest.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    print(json.dumps({"model": name, "revision": revision, "downloaded_files": len(files)}))
