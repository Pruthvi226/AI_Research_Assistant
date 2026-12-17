"""Verify backup files, restore to a new private folder and migrate only the copy."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from research_lab.storage import LabStore


def fingerprints(path):
    with sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True) as conn:
        tables = [row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        result = {}
        for table in tables:
            quoted = '"' + table.replace('"', '""') + '"'
            values = sorted(repr(tuple(row)) for row in conn.execute("SELECT * FROM " + quoted))
            result[table] = {"rows": len(values), "sha256": hashlib.sha256(repr(values).encode()).hexdigest()}
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backup", type=Path, required=True)
    parser.add_argument("--restore", type=Path, required=True)
    args = parser.parse_args()
    source, destination = args.backup.resolve(), args.restore.resolve()
    if not source.is_relative_to((ROOT / ".codex-test/backups").resolve()) or not destination.is_relative_to((ROOT / ".codex-test").resolve()) or destination.exists():
        raise ValueError("Use an existing private backup and a fresh .codex-test restore folder.")
    manifest = json.loads((source / "manifest.json").read_text(encoding="utf-8"))
    for item in manifest["files"]:
        path = (source / item["path"]).resolve()
        if not path.is_relative_to(source):
            raise ValueError("Invalid manifest path.")
        with path.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != item["sha256"]:
                raise ValueError("Backup checksum mismatch.")
    shutil.copytree(source, destination)
    database = destination / "backend/data/scientia.db"
    before = fingerprints(database)
    LabStore(database)
    after = fingerprints(database)
    if any(after[table] != value for table, value in before.items()):
        raise ValueError("Migration changed legacy records.")
    with sqlite3.connect(database) as conn:
        if conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok" or list(conn.execute("PRAGMA foreign_key_check")):
            raise ValueError("Migrated copy failed integrity/foreign-key checks.")
    result = {"backup_files_verified": len(manifest["files"]), "legacy_tables_unchanged": len(before),
              "legacy_row_count": sum(value["rows"] for value in before.values()),
              "integrity_check": "ok", "foreign_key_check": "ok", "production_data_modified": False}
    (destination / "restore-check.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
