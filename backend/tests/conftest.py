"""
Shared fixtures.

Database tests run against TEST_DATABASE_URL (a Neon test branch or a
local Postgres) and are skipped when it is not set. The schema is built
with the Alembic migrations -- the same path production uses -- and
dropped afterwards, so the URL must never point at real data.
"""

import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.orm import Session

import backend.core.config  # noqa: F401  -- loads .env into os.environ
from backend.db.engine import make_engine
from backend.db.tables import Base

ALEMBIC_INI = Path(__file__).resolve().parents[2] / "alembic.ini"


def run_alembic(connection, action: str, revision: str) -> None:
    """Run an Alembic command ('upgrade' / 'downgrade') on an open connection."""
    config = Config(str(ALEMBIC_INI))
    config.attributes["connection"] = connection
    config.attributes["configure_logger"] = False
    getattr(command, action)(config, revision)


def _drop_schema(engine) -> None:
    Base.metadata.drop_all(engine)
    with engine.begin() as connection:
        connection.execute(text("DROP TABLE IF EXISTS alembic_version"))


@pytest.fixture(scope="session")
def db_engine():
    url = os.environ.get("TEST_DATABASE_URL", "").strip()
    if not url:
        pytest.skip("TEST_DATABASE_URL not set")
    if url == os.environ.get("DATABASE_URL", "").strip():
        pytest.fail("TEST_DATABASE_URL must not equal DATABASE_URL -- these tests drop all tables")

    engine = make_engine(url)
    _drop_schema(engine)
    with engine.begin() as connection:
        run_alembic(connection, "upgrade", "head")
    yield engine
    _drop_schema(engine)
    engine.dispose()


@pytest.fixture
def alembic():
    """Lets a test run migrations: alembic(connection, 'downgrade', 'base')."""
    return run_alembic


@pytest.fixture
def db(db_engine):
    """A connection whose changes are rolled back after each test."""
    with db_engine.connect() as connection:
        transaction = connection.begin()
        yield connection
        transaction.rollback()


@pytest.fixture
def db_session(db):
    """An ORM session on the rolled-back connection; repository code under test uses it."""
    with Session(bind=db, join_transaction_mode="create_savepoint") as session:
        yield session
