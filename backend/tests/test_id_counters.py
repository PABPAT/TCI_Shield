"""
ID counter tests.

The old generator scanned every record and took max + 1, so two
requests at the same moment could get the same ID. These tests pin
the replacement: sequential, per-series, and safe under concurrency.
"""

from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import delete
from sqlalchemy.orm import Session

from backend.db.repositories.id_counters import next_customer_id, next_policy_id
from backend.db.tables import IdCounter


def test_first_customer_id(db_session):
    assert next_customer_id(db_session) == "CUST-0001"


def test_customer_ids_are_sequential(db_session):
    next_customer_id(db_session)

    assert next_customer_id(db_session) == "CUST-0002"


def test_policy_ids_include_the_year(db_session):
    assert next_policy_id(db_session, 2026) == "POL-2026-0001"


def test_each_year_restarts_policy_numbering(db_session):
    next_policy_id(db_session, 2026)

    assert next_policy_id(db_session, 2027) == "POL-2027-0001"


def test_series_do_not_share_numbers(db_session):
    next_customer_id(db_session)

    assert next_policy_id(db_session, 2026) == "POL-2026-0001"


def test_concurrent_requests_never_get_the_same_id(db_engine):
    """Each worker commits in its own transaction, like separate API requests."""

    def issue_one_id(_):
        with Session(db_engine) as session, session.begin():
            return next_policy_id(session, 1999)

    try:
        with ThreadPoolExecutor(max_workers=8) as pool:
            ids = list(pool.map(issue_one_id, range(40)))

        assert len(set(ids)) == 40
    finally:
        with Session(db_engine) as session, session.begin():
            session.execute(delete(IdCounter).where(IdCounter.series == "POL-1999"))
