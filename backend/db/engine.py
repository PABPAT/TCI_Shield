"""Database engine construction."""

from sqlalchemy import Engine, create_engine


def make_engine(database_url: str) -> Engine:
    # Neon suspends idle databases and drops their connections;
    # pre_ping replaces a dead pooled connection instead of failing the request.
    return create_engine(database_url, pool_pre_ping=True)
