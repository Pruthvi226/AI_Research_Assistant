"""Copy a verified, consistent SQLite backup into a dedicated PostgreSQL database."""
from argparse import ArgumentParser
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from alembic import command
from alembic.config import Config
from sqlalchemy import MetaData, Table, select, text
from sqlalchemy.dialects.postgresql import insert
from persistence import postgres_engine

TABLES = (
    "users", "documents", "auth_sessions", "chunks", "chat_history", "chats", "agent_logs",
    "generated_outputs", "settings", "lab_schema_versions", "corpora", "dataset_versions",
    "records", "lab_jobs", "index_manifests", "experiment_runs", "lab_import_errors",
)
IDENTITIES = ("chunks", "chat_history", "chats", "agent_logs", "generated_outputs")


def backup_database(source, backup):
    if not source.is_file() or backup.exists():
        raise ValueError("Provide an existing SQLite source and a fresh private backup path.")
    fd = os.open(backup, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    os.close(fd)
    with sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True) as original:
        with sqlite3.connect(backup) as snapshot:
            original.backup(snapshot)


def migrate(backup, database_url):
    with sqlite3.connect(backup.resolve().as_uri() + "?mode=ro", uri=True) as source:
        source.row_factory = sqlite3.Row
        if source.execute("PRAGMA integrity_check").fetchone()[0] != "ok" or source.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("SQLite backup failed integrity or foreign-key validation.")
        found = {row[0] for row in source.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        )}
        if not {"users", "documents", "auth_sessions"} <= found or found - set(TABLES):
            raise ValueError("SQLite workspace schema is unsupported. Check or upgrade a copy before retrying.")
        refs = {"present": 0, "missing": 0}
        for table, column in (("documents", "filepath"), ("generated_outputs", "file_path")):
            if table not in found:
                continue
            for row in source.execute(f'SELECT "{column}" FROM "{table}" WHERE "{column}" IS NOT NULL AND "{column}" != \'\''):
                refs["present" if Path(row[0]).is_file() else "missing"] += 1
        command.upgrade(Config(str(ROOT / "backend/alembic.ini")), "head")
        engine = postgres_engine(database_url)
        reports = {}
        with engine.begin() as target:
            target.execute(text("SELECT pg_advisory_xact_lock(188249104)"))
            metadata = MetaData()
            # Migrate records before restoring frozen flags. Existing frozen rows
            # are compared before insertion so reruns do not fire immutable guards.
            frozen = []
            for name in TABLES:
                if name not in found:
                    continue
                table = Table(name, metadata, autoload_with=target)
                keys = [column.name for column in table.primary_key.columns]
                saved = {tuple(row[key] for key in keys): dict(row) for row in target.execute(select(table)).mappings()}
                counts = 0
                for sqlite_row in source.execute(f'SELECT * FROM "{name}"'):
                    row = dict(sqlite_row)
                    if set(row) != set(table.columns.keys()):
                        raise ValueError(f"Column mismatch for {name}.")
                    existing = saved.pop(tuple(row[key] for key in keys), None)
                    if existing is not None:
                        if existing != row:
                            raise ValueError(f"Target has different existing data in {name}.")
                    else:
                        if name == "dataset_versions" and row["state"] == "frozen":
                            frozen.append(row)
                            row = {**row, "state": "draft"}
                        target.execute(insert(table).values(row))
                    counts += 1
                if saved:
                    raise ValueError(f"Target has extra rows in {name}; use a dedicated database.")
                reports[name] = counts
            for row in frozen:
                target.execute(text("UPDATE dataset_versions SET state='frozen' WHERE owner_id=:owner AND id=:id"),
                               {"owner": row["owner_id"], "id": row["id"]})
            for name in IDENTITIES:
                if name in found:
                    target.execute(text(f"""
                        SELECT setval(pg_get_serial_sequence('{name}', 'id'),
                            COALESCE(MAX(id), 1), MAX(id) IS NOT NULL) FROM "{name}"
                    """))
    with backup.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    return {"backup_sha256": digest, "table_counts": reports, "file_references": refs, "schema": "0002_search"}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--backup", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    parser.add_argument("--reuse-backup", action="store_true")
    args = parser.parse_args()
    if not args.reuse_backup:
        backup_database(args.source, args.backup)
    report = migrate(args.backup, os.environ["DATABASE_URL"])
    with args.report.open("x") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print("PostgreSQL transfer verified. Review the report's file-reference counts before cutover.")


if __name__ == "__main__":
    main()
