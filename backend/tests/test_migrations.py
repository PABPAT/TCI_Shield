"""
Migration tests.

tables.py and the Alembic migrations describe the same schema twice.
These tests fail when someone changes one without the other.
"""

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import inspect

from backend.db.tables import Base


def test_migrations_match_table_definitions(db):
    context = MigrationContext.configure(db, opts={"compare_type": True})

    differences = compare_metadata(context, Base.metadata)

    assert differences == [], (
        "tables.py and the migrations differ. Run:\n"
        '  alembic revision --autogenerate -m "describe the change"'
    )


# Postgres DDL is transactional, so the db fixture's rollback undoes these.

def test_downgrade_removes_every_table(db, alembic):
    alembic(db, "downgrade", "base")

    assert set(inspect(db).get_table_names()) == {"alembic_version"}


def test_upgrade_restores_every_table(db, alembic):
    alembic(db, "downgrade", "base")

    alembic(db, "upgrade", "head")

    assert set(inspect(db).get_table_names()) >= set(Base.metadata.tables)
