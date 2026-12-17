import os
import unittest
from unittest.mock import Mock, patch

import persistence


class PostgresEngineTest(unittest.TestCase):
    def setUp(self):
        persistence.postgres_engine.cache_clear()

    def tearDown(self):
        persistence.postgres_engine.cache_clear()

    def test_sets_statement_timeout_transaction_locally(self):
        engine = object()

        with (
            patch.dict(os.environ, {"ENVIRONMENT": "local", "DATABASE_STATEMENT_TIMEOUT_MS": "12000"}),
            patch("sqlalchemy.create_engine", return_value=engine) as create_engine,
            patch("sqlalchemy.event.listen") as listen,
        ):
            result = persistence.postgres_engine("postgresql://localhost/scientia")

        self.assertIs(result, engine)
        connect_args = create_engine.call_args.kwargs["connect_args"]
        self.assertNotIn("options", connect_args)
        self.assertEqual("begin", listen.call_args.args[1])

        connection = Mock()
        listen.call_args.args[2](connection)
        connection.exec_driver_sql.assert_called_once_with("SET LOCAL statement_timeout = 12000")


if __name__ == "__main__":
    unittest.main()
