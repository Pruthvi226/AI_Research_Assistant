"""Short-lived database transactions shared by the workspace and research worker."""
from collections.abc import Mapping
from contextlib import contextmanager
from functools import lru_cache
import os
import sqlite3

POSTGRES_PREFIXES = ("postgres://", "postgresql://", "postgresql+psycopg://")


def is_postgres(location):
    return str(location).startswith(POSTGRES_PREFIXES)


def postgres_url(location):
    if not is_postgres(location):
        raise ValueError("A PostgreSQL DATABASE_URL is required.")
    return "postgresql+psycopg://" + location.split("://", 1)[1]


@lru_cache(maxsize=4)
def postgres_engine(location):
    from sqlalchemy import create_engine, event
    from sqlalchemy.engine import make_url

    url = make_url(postgres_url(location))
    if os.environ.get("ENVIRONMENT", "local").lower() == "production":
        host = url.host or url.query.get("host", "")
        if host not in {"localhost", "127.0.0.1", "::1", "postgres"} and not host.startswith("/"):
            if url.query.get("sslmode") not in {"require", "verify-ca", "verify-full"}:
                raise ValueError("Hosted PostgreSQL requires explicit TLS in DATABASE_URL.")
    engine = create_engine(
        url, pool_pre_ping=True, hide_parameters=True,
        pool_size=max(1, int(os.environ.get("DATABASE_POOL_SIZE", "3"))),
        max_overflow=max(0, int(os.environ.get("DATABASE_MAX_OVERFLOW", "0"))),
        pool_timeout=float(os.environ.get("DATABASE_POOL_TIMEOUT", "3")),
        connect_args={
            "connect_timeout": 5,
            "prepare_threshold": None,
        },
    )
    statement_timeout_ms = int(os.environ.get("DATABASE_STATEMENT_TIMEOUT_MS", "10000"))

    def set_transaction_statement_timeout(connection):
        connection.exec_driver_sql(f"SET LOCAL statement_timeout = {statement_timeout_ms}")

    event.listen(engine, "begin", set_transaction_statement_timeout)
    return engine


class ResultRow(Mapping):
    def __init__(self, row):
        self.row = row

    def __getitem__(self, key):
        return self.row[key] if isinstance(key, int) else self.row._mapping[key]

    def __iter__(self):
        return iter(self.row._mapping)

    def __len__(self):
        return len(self.row)


class Result:
    def __init__(self, cursor):
        self.cursor = cursor
        self.rowcount = cursor.rowcount

    def fetchone(self):
        row = self.cursor.fetchone()
        return ResultRow(row) if row is not None else None

    def fetchall(self):
        return list(self)

    def __iter__(self):
        return (ResultRow(row) for row in self.cursor)


class PostgresConnection:
    def __init__(self, connection):
        self.connection = connection

    def execute(self, statement, parameters=()):
        from sqlalchemy import text

        if statement == "BEGIN IMMEDIATE":
            # SQLite takes one writer lock. Preserve Lab quota, lease and freeze
            # invariants while keeping PostgreSQL readers and workspace writes independent.
            statement = "SELECT pg_advisory_xact_lock(188249104)"
        if isinstance(parameters, Mapping):
            result = self.connection.execute(text(statement), parameters)
        else:
            result = self.connection.exec_driver_sql(statement.replace("?", "%s"), tuple(parameters))
        return Result(result)

    def commit(self):
        self.connection.commit()


@contextmanager
def connect(location, *, foreign_keys=False):
    if is_postgres(location):
        with postgres_engine(location).connect() as connection:
            wrapped = PostgresConnection(connection)
            yield wrapped
            wrapped.commit()
        return
    connection = sqlite3.connect(location, timeout=30)
    connection.row_factory = sqlite3.Row
    if foreign_keys:
        connection.execute("PRAGMA foreign_keys=ON")
    try:
        with connection:
            yield connection
    finally:
        connection.close()
