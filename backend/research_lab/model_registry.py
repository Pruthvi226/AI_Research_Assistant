"""Read-only inventory of experimental artifacts with offline integrity checks."""

import hashlib
import json
from pathlib import Path, PurePosixPath
import re

MAX_REGISTRY_BYTES = 65_536
MAX_ARTIFACTS = 128


def read_registry(path):
    with path.open("rb") as stream:
        raw = stream.read(MAX_REGISTRY_BYTES + 1)
    if len(raw) > MAX_REGISTRY_BYTES:
        raise ValueError("Registry exceeds the metadata limit.")
    registry = json.loads(raw)
    if not isinstance(registry, dict) or registry.get("schema_version") != 1:
        raise ValueError("Invalid registry version.")
    models = registry.get("models")
    if not isinstance(models, list) or len(models) > 32:
        raise ValueError("Registry may contain at most 32 model versions.")
    seen = set()
    for row in models:
        if not isinstance(row, dict) or set(row) != {"id", "version", "profile", "directory", "manifest_sha256"}:
            raise ValueError("Invalid model record.")
        if any(not isinstance(value, str) for value in row.values()):
            raise ValueError("Registry values must be strings.")
        identity = row["id"], row["version"]
        if any(not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,63}", part) for part in identity) or identity in seen:
            raise ValueError("Duplicate or invalid model identity.")
        seen.add(identity)
        if row["profile"] not in {"cpu", "gpu"} or not re.fullmatch(r"[a-f0-9]{64}", row["manifest_sha256"]):
            raise ValueError("Invalid profile or manifest hash.")
        relative_path(row["directory"])
    return models


def relative_path(value):
    path = PurePosixPath(value)
    if (not path.parts or path.is_absolute() or path.as_posix() != value
            or any(part.startswith(".") for part in path.parts) or "\\" in value):
        raise ValueError("Invalid registry artifact path.")
    return path


def contained(root, name):
    current = root
    for part in relative_path(name).parts:
        current = current / part
        if current.is_symlink():
            raise ValueError("Registry artifacts cannot use symlinks.")
    return current


def sha256(path):
    if not path.is_file():
        raise ValueError("Registry artifact is missing.")
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify_registry(path, selection=None):
    reports = []
    for row in read_registry(path):
        if selection is not None and (row["id"], row["version"]) != selection:
            continue
        directory = contained(path.parent.resolve(), row["directory"])
        manifest = contained(directory, "training-manifest.json")
        if sha256(manifest) != row["manifest_sha256"]:
            raise ValueError("Training manifest checksum mismatch.")
        with manifest.open("rb") as stream:
            body = stream.read(MAX_REGISTRY_BYTES + 1)
        if len(body) > MAX_REGISTRY_BYTES:
            raise ValueError("Training manifest exceeds the metadata limit.")
        metadata = json.loads(body)
        files = metadata.get("files") if isinstance(metadata, dict) else None
        if not isinstance(files, dict) or not 1 <= len(files) <= MAX_ARTIFACTS:
            raise ValueError("Training manifest needs a bounded artifact inventory.")
        if "model.safetensors" not in files and not any(name.endswith(".safetensors") and name.startswith("model-") for name in files):
            raise ValueError("Training manifest is missing safe model weights.")
        actual = {entry.relative_to(directory).as_posix() for entry in directory.rglob("*")
                  if entry.is_file() or entry.is_symlink()}
        if actual != files.keys() | {"training-manifest.json"}:
            raise ValueError("Artifact directory does not match the training manifest.")
        for name, digest in files.items():
            if sha256(contained(directory, name)) != digest:
                raise ValueError(f"Artifact checksum mismatch: {name}")
        reports.append({"id": row["id"], "version": row["version"], "profile": row["profile"],
                        "verified_files": len(files), "manifest_sha256": row["manifest_sha256"]})
    return reports


def inventory(path):
    if not path:
        return {"state": "disabled", "models": []}
    try:
        models = read_registry(Path(path))
    except (OSError, ValueError):
        return {"state": "unavailable", "models": []}
    return {"state": "experimental", "models": [
        {field: row[field] for field in ("id", "version", "profile")} for row in models
    ]}
