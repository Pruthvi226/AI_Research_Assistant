import os
import sys
import unittest
from unittest.mock import patch

import start


class StartupTest(unittest.TestCase):
    def test_runs_database_migrations_before_uvicorn_when_enabled(self):
        events = []

        def run_migrations(command, *, check):
            events.append(("migrations", command, check))

        def run_uvicorn(*args, **kwargs):
            events.append(("uvicorn", args, kwargs))

        with (
            patch.dict(os.environ, {"RUN_DB_MIGRATIONS": "true"}),
            patch.object(start.subprocess, "run", side_effect=run_migrations),
            patch.object(start.uvicorn, "run", side_effect=run_uvicorn),
        ):
            start.main()

        self.assertEqual(
            events[0],
            (
                "migrations",
                [sys.executable, "-m", "alembic", "-c", "alembic.ini", "upgrade", "head"],
                True,
            ),
        )
        self.assertEqual("uvicorn", events[1][0])

    def test_skips_database_migrations_when_disabled(self):
        with (
            patch.dict(os.environ, {"RUN_DB_MIGRATIONS": "false"}),
            patch.object(start.subprocess, "run") as run_migrations,
            patch.object(start.uvicorn, "run") as run_uvicorn,
        ):
            start.main()

        run_migrations.assert_not_called()
        run_uvicorn.assert_called_once()


if __name__ == "__main__":
    unittest.main()
