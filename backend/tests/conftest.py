"""
Shared fixtures.

Database tests run against TEST_DATABASE_URL (a Neon test branch or a
local Postgres) and are skipped when it is not set. They create every
table, then drop them all, so they must never point at real data.
"""

import os

import pytest

import backend.core.config  # noqa: F401  -- loads .env into os.environ
from backend.db.engine import make_engine
from backend.db.tables import Base


@pytest.fixture(scope="session")
def db_engine():
    url = os.environ.get("TEST_DATABASE_URL", "").strip()
    if not url:
        pytest.skip("TEST_DATABASE_URL not set")
    if url == os.environ.get("DATABASE_URL", "").strip():
        pytest.fail("TEST_DATABASE_URL must not equal DATABASE_URL -- these tests drop all tables")

    engine = make_engine(url)
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def db(db_engine):
    """A connection whose changes are rolled back after each test."""
    with db_engine.connect() as connection:
        transaction = connection.begin()
        yield connection
        transaction.rollback()
