"""
Database engine and session factory.

The engine is built on first use, not at import, so modules that only
need the table definitions (tests, Alembic) don't require DATABASE_URL.
"""

from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from backend.core.config import load_settings


def make_engine(database_url: str) -> Engine:
    # Neon suspends idle databases and drops their connections;
    # pre_ping replaces a dead pooled connection instead of failing the request.
    return create_engine(database_url, pool_pre_ping=True, pool_size=5, max_overflow=5)


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    return make_engine(load_settings().database_url)


@lru_cache(maxsize=1)
def _session_factory() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), expire_on_commit=False)


def new_session() -> Session:
    return _session_factory()()
