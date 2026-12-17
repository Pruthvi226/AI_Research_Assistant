"""Run the Scientia ASGI application with one worker per instance."""
import os
import subprocess
import sys

import uvicorn


def main():
    if os.environ.get("RUN_DB_MIGRATIONS", "").lower() == "true":
        subprocess.run(
            [sys.executable, "-m", "alembic", "-c", "alembic.ini", "upgrade", "head"],
            check=True,
        )

    uvicorn.run(
        "app:app",
        host="0.0.0.0",
        port=int(os.environ.get("PORT", "5000")),
        workers=1,
        timeout_graceful_shutdown=30,
    )


if __name__ == "__main__":
    main()
