"""Create or restore an offline Scientia data directory with SHA-256 verification."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import tempfile

MANIFEST = "snapshot.json"


def inventory(root):
    files = {}
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise ValueError(f"Symbolic links are unsupported: {path}")
        if path.is_dir():
            continue
        if not path.is_file():
            raise ValueError(f"Unsupported entry: {path}")
        with path.open("rb") as stream:
            files[path.relative_to(root).as_posix()] = hashlib.file_digest(stream, "sha256").hexdigest()
    return files


def check_database(data):
    database = data / "scientia.db"
    if not database.is_file():
        raise ValueError("Expected scientia.db in the data directory.")
    # SQLite may create or update WAL sidecars when reading. Use a disposable copy.
    with tempfile.TemporaryDirectory() as work:
        copy = Path(work) / database.name
        shutil.copyfile(database, copy)
        wal = data / "scientia.db-wal"
        if wal.is_file():
            shutil.copyfile(wal, copy.with_suffix(".db-wal"))
        connection = sqlite3.connect(copy.as_uri() + "?mode=ro", uri=True)
        try:
            if connection.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise ValueError("SQLite integrity check failed.")
        finally:
            connection.close()


def snapshot(action, source, destination):
    source, destination = source.absolute(), destination.absolute()
    if destination.exists() or destination.is_symlink():
        raise ValueError("Destination must be a new path.")
    if destination.resolve().is_relative_to(source.resolve()):
        raise ValueError("Destination cannot be inside the source.")
    if source.is_symlink() or not source.is_dir():
        raise ValueError("Source must be a directory.")
    initial = inventory(source)
    with tempfile.TemporaryDirectory(prefix=".scientia-snapshot-", dir=destination.parent) as work:
        temporary = Path(work) / "output"
        if action == "backup":
            shutil.copytree(source, temporary / "data", symlinks=True)
            if inventory(temporary / "data") != initial or inventory(source) != initial:
                raise ValueError("Source changed during the copy. Stop all writers and retry.")
            check_database(temporary / "data")
            (temporary / MANIFEST).write_text(json.dumps({"schema": 1, "files": initial}, indent=2) + "\n")
        else:
            manifest = json.loads((source / MANIFEST).read_text())
            if manifest["schema"] != 1 or inventory(source / "data") != manifest["files"]:
                raise ValueError("Snapshot manifest or SHA-256 verification failed.")
            shutil.copytree(source / "data", temporary, symlinks=True)
            if inventory(temporary) != manifest["files"]:
                raise ValueError("Restored files do not match snapshot checksums.")
            check_database(temporary)
        temporary.chmod(0o700)
        if destination.exists() or destination.is_symlink():
            raise ValueError("Destination appeared during the copy.")
        temporary.rename(destination)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("backup", "restore"))
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    snapshot(args.action, args.source, args.destination)
    print(f"{args.action} verified: {args.destination}")
