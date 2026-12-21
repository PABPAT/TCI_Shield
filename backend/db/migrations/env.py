"""
Alembic environment.

Connection source, in order:
  1. A connection passed in by code (the test fixtures do this).
  2. The DATABASE_URL environment variable (CLI and deploys).

Only DATABASE_URL is needed here, not the full app settings,
so migrations can run in a build step without the Gemini key.
"""

import os
from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine

import backend.core.config  # noqa: F401  -- loads .env into os.environ
from backend.db.tables import Base

config = context.config
if config.config_file_name and config.attributes.get("configure_logger", True):
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _run(connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connection = config.attributes.get("connection")
    if connection is not None:
        _run(connection)
        return

    url = os.environ.get("DATABASE_URL", "").strip()
    if not url:
        raise RuntimeError("DATABASE_URL is not set -- see .env.example")

    engine = create_engine(url)
    with engine.connect() as connection:
        _run(connection)
    engine.dispose()


if context.is_offline_mode():
    raise RuntimeError("Offline (--sql) mode is not supported; run against a database.")

run_migrations_online()
