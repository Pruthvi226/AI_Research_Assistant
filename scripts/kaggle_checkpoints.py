"""Publish and restore Scientia snapshots in the approved private Kaggle dataset."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
import re
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import tarfile
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
DATASET = "pandugapruthviraj/scientia-ai-checkpoints"
ARCHIVE = "scientia-checkpoint.tar.gz"
EXPANDED = "scientia-checkpoint"
MANIFEST = "scientia-checkpoint.json"
EXTENSIONS = {".json", ".jsonl", ".md", ".safetensors", ".yaml", ".yml", ".csv", ".tsv", ".parquet", ".svg", ".png", ".jpg", ".jpeg", ".tif", ".tiff", ".webp", ".txt", ".model"}


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def artifact_name(name):
    path = PurePosixPath(name)
    if path.is_absolute() or path.as_posix() != name or ".." in path.parts:
        raise ValueError("Invalid checkpoint artifact path")
    if path.suffix.lower() not in EXTENSIONS or any(part.startswith(".") for part in path.parts):
        raise ValueError(f"Unsupported checkpoint artifact path: {name}")
    return path


def kaggle(*args):
    env = os.environ.copy()
    if env.get("SCIENTIA_KAGGLE_USE_SECRET") == "1" and not env.get("KAGGLE_API_TOKEN"):
        try:
            from kaggle_secrets import UserSecretsClient
            env["KAGGLE_API_TOKEN"] = UserSecretsClient().get_secret("SCIENTIA_KAGGLE_API_TOKEN")
        except Exception:
            raise RuntimeError("Could not load the configured Kaggle Secret.") from None
    result = subprocess.run(["kaggle", "datasets", *map(str, args)], capture_output=True, text=True, env=env)
    if result.returncode or "Client Error" in result.stderr or "Client Error" in result.stdout:
        raise RuntimeError(f"Kaggle dataset {args[0]} failed (exit {result.returncode}); check access and dataset status.")
    return result.stdout


def prepare(source, bundle, git_commit, checkpoint=None):
    files = {}
    if (source / MANIFEST).exists():
        raise ValueError(f"{MANIFEST} is reserved for the snapshot manifest")
    with tarfile.open(bundle / ARCHIVE, "w:gz") as archive:
        for path in sorted(source.rglob("*")):
            if path.is_symlink():
                raise ValueError("Checkpoint source contains a symlink")
            if path.is_dir():
                continue
            if not path.is_file():
                raise ValueError("Checkpoint source contains a special file")
            name = artifact_name(path.relative_to(source).as_posix()).as_posix()
            files[name] = sha256(path)
            archive.add(path, arcname=name, recursive=False)
    if not files:
        raise ValueError("The snapshot is empty")
    if checkpoint is not None and f"{checkpoint}/training-manifest.json" not in files:
        raise ValueError("Selected training checkpoint has no training manifest")
    manifest = {
        "schema_version": 1,
        "dataset": DATASET,
        "git_commit": git_commit,
        "archive_sha256": sha256(bundle / ARCHIVE),
        "files": files,
        "training_checkpoint": checkpoint,
    }
    (bundle / MANIFEST).write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    return manifest


def restore(bundle, destination, expected=None):
    manifest = json.loads((bundle / MANIFEST).read_text())
    if manifest.get("schema_version") != 1 or manifest.get("dataset") != DATASET:
        raise ValueError("Incompatible checkpoint manifest")
    if expected is not None and manifest != expected:
        raise ValueError("Kaggle has not returned the uploaded snapshot")
    if destination.exists():
        raise ValueError("Restore destination must be a fresh directory")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as directory:
        staged = Path(directory) / "snapshot"
        staged.mkdir()
        remaining = dict(manifest["files"])
        archive_path = bundle / ARCHIVE
        if archive_path.is_file():
            if sha256(archive_path) != manifest["archive_sha256"]:
                raise ValueError("Checkpoint archive checksum mismatch")
            with tarfile.open(archive_path, "r:gz") as archive:
                for member in archive:
                    name = artifact_name(member.name)
                    if not member.isfile() or member.name not in remaining:
                        raise ValueError("Unexpected checkpoint archive entry")
                    archive.extract(member, staged, filter="data")
                    if sha256(staged / name) != remaining.pop(member.name):
                        raise ValueError(f"Checkpoint file checksum mismatch: {name}")
        else:
            # Kaggle ingests the tarball as an expanded directory.
            expanded = bundle / EXPANDED
            for path in expanded.rglob("*"):
                if path.is_symlink():
                    raise ValueError("Checkpoint download contains a symlink")
                if path.is_dir():
                    continue
                name = artifact_name(path.relative_to(expanded).as_posix())
                if not path.is_file() or name.as_posix() not in remaining:
                    raise ValueError("Unexpected downloaded checkpoint entry")
                target = staged / name
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, target)
                if sha256(target) != remaining.pop(name.as_posix()):
                    raise ValueError(f"Checkpoint file checksum mismatch: {name}")
        if remaining:
            raise ValueError("Checkpoint archive is missing listed files")
        checkpoint = manifest["training_checkpoint"]
        if checkpoint is not None and f"{checkpoint}/training-manifest.json" not in manifest["files"]:
            raise ValueError("Checkpoint pointer does not match the manifest")
        (staged / MANIFEST).write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
        staged.rename(destination)
    return manifest


def download(bundle):
    try:
        kaggle("download", DATASET, "-p", bundle, "--unzip", "--force", "--quiet")
        return
    except RuntimeError:
        # Kaggle can expose indexed artifacts before generating the bulk ZIP.
        kaggle("download", DATASET, "-p", bundle, "-f", MANIFEST, "--force", "--quiet")
    manifest = json.loads((bundle / MANIFEST).read_text())
    if manifest.get("schema_version") != 1 or manifest.get("dataset") != DATASET:
        raise ValueError("Incompatible checkpoint manifest")

    def fetch(name):
        relative = artifact_name(name)
        with tempfile.TemporaryDirectory(dir=bundle) as folder:
            kaggle("download", DATASET, "-p", folder, "-f", f"{EXPANDED}/{name}", "--force", "--quiet")
            target = bundle / EXPANDED / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            (Path(folder) / relative.name).replace(target)

    with ThreadPoolExecutor(max_workers=4) as executor:
        list(executor.map(fetch, manifest["files"]))


def publish(source, notes, checkpoint=None, create=False, attempts=12):
    commit = os.environ.get("SCIENTIA_SOURCE_COMMIT") or subprocess.check_output(
        ["git", "-C", ROOT, "rev-parse", "HEAD"], text=True
    ).strip()
    if not re.fullmatch(r"[a-f0-9]{40}", commit):
        raise ValueError("The Scientia source commit must be a full Git SHA.")
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        upload = work / "upload"
        upload.mkdir()
        manifest = prepare(source, upload, commit, checkpoint)
        restore(upload, work / "checked", manifest)
        (upload / "dataset-metadata.json").write_text(json.dumps({
            "title": "Scientia AI Checkpoints",
            "id": DATASET,
            "licenses": [{"name": "other"}],
        }))
        if create:
            kaggle("create", "-p", upload, "--keep-tabular", "--quiet")
        else:
            kaggle("version", "-p", upload, "--keep-tabular", "--quiet", "-m", notes)
        for attempt in range(attempts):
            try:
                with tempfile.TemporaryDirectory(dir=work) as fetched:
                    download(Path(fetched))
                    restore(Path(fetched), work / "verified", manifest)
                return manifest
            except (RuntimeError, OSError, ValueError):
                if attempt + 1 == attempts:
                    raise RuntimeError("Upload was submitted, but its SHA-256 is not yet verified. Restore and verify before retrying.")
                time.sleep(10)


def train_and_publish(config, train, canonical_json):
    """Resume the trainer from the latest verified Kaggle snapshot and publish its next result."""
    if config.get("resume_from"):
        raise ValueError("Kaggle training chooses its resume checkpoint from the dataset.")
    report = Path(config["output"]).resolve()
    if report.exists():
        raise ValueError("Research result output exists; choose a fresh run path.")
    checkpoint = Path(config["checkpoint_output"]).resolve()
    work_root = ROOT / ".codex-test/research"
    work_root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=work_root) as directory:
        work = Path(directory)
        downloaded = work / "download"
        downloaded.mkdir()
        download(downloaded)
        snapshot = work / "snapshot"
        previous = restore(downloaded, snapshot)
        (snapshot / MANIFEST).unlink()
        def identity(settings):
            identity = {key: value for key, value in settings.items()
                        if key not in {"output", "checkpoint_output", "steps"}}
            for key in ("pairs", "validation_pairs"):
                if key in identity:
                    identity[key] = json.loads(Path(identity[key]).read_text())
            return hashlib.sha256(canonical_json(identity).encode()).hexdigest()

        stream = identity(config)
        compatible = []
        for path in (snapshot / "training").glob("*/training-manifest.json"):
            fingerprint = path.parent / "run" / "stream.json"
            if fingerprint.is_file():
                matches = json.loads(fingerprint.read_text())["sha256"] == stream
            else:
                prior_config = path.parent / "run" / "config.json"
                try:
                    matches = prior_config.is_file() and identity(json.loads(prior_config.read_text())) == stream
                except FileNotFoundError:
                    matches = False
            if matches:
                compatible.append((json.loads(path.read_text())["checkpoint_step"], path.parent))
        resolved_config = dict(config)
        if compatible:
            _, latest = max(compatible)
            resolved_config["resume_from"] = str(latest)
        elif previous["training_checkpoint"] and not any((snapshot / "training").glob("*/training-manifest.json")):
            raise ValueError("The dataset checkpoint is outside the automatic training layout.")
        result = train(resolved_config)
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text(canonical_json(result) + "\n", encoding="utf-8")
        relative = f"training/{checkpoint.name}"
        shutil.copytree(checkpoint, snapshot / relative)
        reports = snapshot / relative / "run"
        reports.mkdir()
        shutil.copyfile(report, reports / "metrics.json")
        (reports / "config.json").write_text(canonical_json(config) + "\n", encoding="utf-8")
        (reports / "stream.json").write_text(canonical_json({"sha256": stream}) + "\n", encoding="utf-8")
        for _, replaced in compatible:
            prior_reports = snapshot / "reports" / "training" / replaced.name
            shutil.copytree(replaced / "run", prior_reports)
            shutil.rmtree(replaced)
        for source in ("RECOVERY_MANIFEST.json", "SESSION_HANDOFF.md", "CHECKPOINT_MANIFEST.json"):
            shutil.copyfile(ROOT / source, snapshot / source)
        return publish(snapshot, f"Scientia checkpoint: {checkpoint.name}", relative)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    upload = sub.add_parser("publish")
    upload.add_argument("source", type=Path)
    upload.add_argument("--notes", required=True)
    upload.add_argument("--checkpoint")
    upload.add_argument("--create", action="store_true")
    fetch = sub.add_parser("restore")
    fetch.add_argument("destination", type=Path)
    fetch.add_argument("--mounted", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "publish":
            result = publish(args.source.resolve(strict=True), args.notes, args.checkpoint, args.create)
        elif args.mounted:
            result = restore(args.mounted, args.destination)
        else:
            with tempfile.TemporaryDirectory() as folder:
                download(Path(folder))
                result = restore(Path(folder), args.destination)
        print(json.dumps(result, indent=2))
    except (KeyError, OSError, ValueError, RuntimeError, tarfile.TarError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
