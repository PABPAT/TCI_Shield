"""
Customer repository tests.

One business applying twice from the same signed-in email must reuse
its customer record instead of creating a duplicate.
"""

from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import delete, func, insert, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.db.repositories.customers import get_or_add_customer
from backend.db.tables import Customer, IdCounter


def _customer(email="owner@example.com", business_name="SoundFinance Ltd"):
    return Customer(email=email, business_name=business_name, country="United Kingdom")


def _count_customers(db_session):
    return db_session.scalar(select(func.count()).select_from(Customer))


def test_new_customer_gets_an_id(db_session):
    customer = get_or_add_customer(db_session, _customer())

    assert customer.customer_id == "CUST-0001"


def test_same_email_and_business_reuses_the_customer(db_session):
    first = get_or_add_customer(db_session, _customer())

    second = get_or_add_customer(db_session, _customer())

    assert second.customer_id == first.customer_id


def test_reuse_does_not_create_a_second_row(db_session):
    get_or_add_customer(db_session, _customer())

    get_or_add_customer(db_session, _customer())

    assert _count_customers(db_session) == 1


def test_match_ignores_case_and_surrounding_spaces(db_session):
    first = get_or_add_customer(db_session, _customer())

    second = get_or_add_customer(
        db_session, _customer(email=" Owner@Example.com ", business_name="soundfinance ltd ")
    )

    assert second.customer_id == first.customer_id


def test_different_business_same_email_is_a_new_customer(db_session):
    first = get_or_add_customer(db_session, _customer())

    second = get_or_add_customer(db_session, _customer(business_name="Other Ltd"))

    assert second.customer_id != first.customer_id


def test_same_business_different_email_is_a_new_customer(db_session):
    first = get_or_add_customer(db_session, _customer())

    second = get_or_add_customer(db_session, _customer(email="someone@else.com"))

    assert second.customer_id != first.customer_id


def test_caller_can_still_undo_the_write(db_session):
    get_or_add_customer(db_session, _customer())

    db_session.rollback()

    assert _count_customers(db_session) == 0


def test_database_rejects_a_duplicate_that_differs_only_in_case(db):
    db.execute(insert(Customer).values(
        customer_id="CUST-0001", email="owner@example.com", business_name="SoundFinance Ltd"))

    with pytest.raises(IntegrityError):
        db.execute(insert(Customer).values(
            customer_id="CUST-0002", email="OWNER@example.com", business_name="SOUNDFINANCE LTD"))


def test_concurrent_applications_create_one_customer(db_engine):
    """Each worker commits in its own transaction, like simultaneous API requests."""
    email = "race@example.com"

    def apply_once(_):
        with Session(db_engine) as session, session.begin():
            return get_or_add_customer(session, _customer(email=email)).customer_id

    try:
        with ThreadPoolExecutor(max_workers=8) as pool:
            customer_ids = set(pool.map(apply_once, range(16)))

        assert len(customer_ids) == 1
    finally:
        with Session(db_engine) as session, session.begin():
            session.execute(delete(Customer).where(Customer.email == email))
            session.execute(delete(IdCounter).where(IdCounter.series == "CUST"))
