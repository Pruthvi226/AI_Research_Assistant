"""Run PostgreSQL migrations using the same driver and URL as the API."""
import os

from alembic import context
from sqlalchemy import create_engine, pool

from persistence import postgres_url

url = postgres_url(os.environ["DATABASE_URL"])
if context.is_offline_mode():
    context.configure(url=url, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    engine = create_engine(url, poolclass=pool.NullPool, hide_parameters=True)
    try:
        with engine.connect() as connection:
            context.configure(connection=connection)
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()
