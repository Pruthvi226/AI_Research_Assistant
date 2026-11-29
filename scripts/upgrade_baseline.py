"""Offline upgrade safety tools; never import the application against user data."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def isolated_environment(runtime: Path) -> dict:
    env = dict(os.environ)
    runtime = runtime.resolve()
    env.update(DATA_FOLDER=str(runtime), DATABASE_URL="sqlite:///" + str(runtime / "scientia.db"), DATABASE_URI=str(runtime / "scientia.db"),
               GEMINI_API_KEY="", GOOGLE_API_KEY="", OPENAI_API_KEY="", GITHUB_TOKEN="",
               USE_SEMANTIC_EMBEDDINGS="false", USE_TRANSFORMER_FALLBACK="false",
               SECRET_KEY="isolated-upgrade-check-only", PYTHONDONTWRITEBYTECODE="1")
    for name, folder in {"UPLOAD_FOLDER": "uploads", "INDEX_FOLDER": "indexes", "AUDIO_FOLDER": "audio",
                         "GENERATED_CODE_FOLDER": "code", "GENERATED_MARKDOWN_FOLDER": "markdown"}.items():
        env[name] = str(runtime / folder)
    return env


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def backup(destination: Path) -> None:
    """Create a local private snapshot. Stop application writes for file consistency."""
    destination = destination.resolve()
    private_root = (ROOT / ".codex-test" / "backups").resolve()
    if not destination.is_relative_to(private_root) or destination == private_root:
        raise ValueError("Backup output must be a new folder inside .codex-test/backups/.")
    destination.mkdir(parents=True, exist_ok=False)
    inventory = []
    # Do not read .env, credentials, PDF contents, or record values into reports.
    for relative in ("backend/data", "backend/uploads", "backend/indices", "uploads"):
        source = ROOT / relative
        if not source.exists():
            continue
        for path in sorted(source.rglob("*")):
            if path.is_symlink():
                raise ValueError("Symlinks are not accepted in a backup source.")
            if not path.is_file() or path.name.endswith(("-wal", "-shm")):
                continue
            target = destination / path.relative_to(ROOT)
            target.parent.mkdir(parents=True, exist_ok=True)
            if path.suffix in {".db", ".sqlite", ".sqlite3"}:
                with sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True) as original:
                    with sqlite3.connect(target) as copy:
                        original.backup(copy)
                        if copy.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                            raise ValueError("Backup integrity check failed.")
            else:
                shutil.copy2(path, target)
            inventory.append({"path": path.relative_to(ROOT).as_posix(), "bytes": target.stat().st_size,
                              "sha256": digest(target)})
    (destination / "manifest.json").write_text(json.dumps({"files": inventory}, indent=2), encoding="utf-8")
    print(f"Private backup complete: {len(inventory)} files; {destination}")


def capture(output: Path) -> None:
    """Run only as a subprocess under an explicitly isolated environment."""
    runtime = Path(os.environ["DATA_FOLDER"]).resolve()
    if not runtime.is_relative_to((ROOT / ".codex-test").resolve()):
        raise ValueError("Snapshot requires isolated storage under .codex-test.")
    sys.path.insert(0, str(ROOT / "backend"))
    import app as module
    import importlib.metadata
    from fastapi.testclient import TestClient

    routes = [
        {"path": path, "methods": [method.upper()], "endpoint": operation["operationId"]}
        for path, methods in module.app.openapi()["paths"].items()
        for method, operation in methods.items()
    ]
    with module.db.get_connection() as conn:
        schema = [dict(row) for row in conn.execute(
            "SELECT type,name,tbl_name,sql FROM sqlite_master WHERE sql IS NOT NULL ORDER BY type,name")]
    def shape(value):
        if isinstance(value, dict):
            return {key: shape(item) for key, item in sorted(value.items())}
        if isinstance(value, list):
            return [shape(value[0])] if value else []
        return type(value).__name__
    client = TestClient(module.app)
    checks = []
    for path in ("/api/health", "/api/system/readiness", "/api/documents", "/api/history", "/api/jobs"):
        response = client.get(path, headers={"X-Request-ID": "upgrade-baseline"})
        checks.append({"path": path, "status": response.status_code, "shape": shape(response.json()),
                       "request_id_preserved": response.headers.get("X-Request-ID") == "upgrade-baseline"})
    versions = {}
    for name in ("fastapi", "starlette", "uvicorn", "werkzeug", "pymupdf", "numpy", "pillow", "pytesseract"):
        try:
            versions[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            versions[name] = None
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps({"python": sys.version.split()[0], "dependencies": versions,
                                  "routes": sorted(routes, key=lambda item: item["path"]),
                                  "schema": schema, "responses": checks}, indent=2), encoding="utf-8")
    module.job_manager.shutdown()
    print(f"Captured {len(routes)} routes and {len(schema)} schema objects: {output}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("backup", "snapshot", "verify", "serve", "_capture", "_serve"))
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.action == "backup":
        if args.output is None:
            parser.error("backup requires --output .codex-test/backups/<new-name>")
        backup(args.output)
    elif args.action == "_capture":
        capture(args.output)
    elif args.action == "_serve":
        sys.path.insert(0, str(ROOT / "backend"))
        import app as module
        worker = subprocess.Popen([sys.executable, str(ROOT / "scripts/lab.py"), "worker"])
        try:
            import uvicorn
            uvicorn.run(module.app, host="127.0.0.1", port=5011)
        finally:
            worker.terminate()
            worker.wait(timeout=10)
    else:
        if args.action == "serve":
            env = isolated_environment(ROOT / ".codex-test/m0/browser-runtime")
            env["CORS_ORIGINS"] = "http://127.0.0.1:4173"
            return subprocess.call([sys.executable, str(Path(__file__).resolve()), "_serve"], cwd=ROOT, env=env)
        runtime = ROOT / ".codex-test" / "m0" / ("snapshot-runtime" if args.action == "snapshot" else "verify-runtime")
        command = [sys.executable, str(Path(__file__).resolve()), "_capture", "--output",
                   str(args.output or ROOT / "docs/upgrade/fastapi-contract.json")] if args.action == "snapshot" else [
                       sys.executable, str(ROOT / "scripts/verify_backend.py"), "--smoke"]
        return subprocess.call(command, cwd=ROOT, env=isolated_environment(runtime))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
