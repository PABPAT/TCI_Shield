"""
Schema tests: the constraints that protect data integrity actually hold.
"""

import pytest
from sqlalchemy import inspect, insert, select, text
from sqlalchemy.exc import IntegrityError

from backend.core.enums import PolicyStatus
from backend.db.tables import Base, Buyer, Customer, Policy, ReviewApplication

CUSTOMER = {"customer_id": "CUST-0001", "user_id": "108234561234567890123", "business_name": "SoundFinance Ltd"}

POLICY = {
    "policy_id":           "POL-2026-0001",
    "customer_id":         "CUST-0001",
    "status":              PolicyStatus.pending_review,
    "risk_score":          58,
    "risk_tier":           "High Risk",
    "premium_rate":        "2.500",
    "annual_premium":      "75000.00",
    "term_classification": "Short Term",
    "underwriting_result": {"final_score": 58, "risk_tier": "High Risk"},
}


def _insert_policy(db):
    db.execute(insert(Customer).values(**CUSTOMER))
    db.execute(insert(Policy).values(**POLICY))


def test_all_tables_are_created(db):
    assert set(inspect(db).get_table_names()) >= set(Base.metadata.tables)


def test_status_is_stored_as_its_value(db):
    _insert_policy(db)

    stored = db.execute(text("SELECT status FROM policies")).scalar_one()

    assert stored == "pending_review"


def test_unknown_status_is_rejected(db):
    db.execute(insert(Customer).values(**CUSTOMER))

    with pytest.raises(IntegrityError):
        db.execute(text(
            "INSERT INTO policies (policy_id, customer_id, status, risk_score, risk_tier, "
            "premium_rate, annual_premium, term_classification, underwriting_result) "
            "VALUES ('POL-X', 'CUST-0001', 'ACTIVE', 1, 'Standard', 1, 1, 'Short Term', '{}')"
        ))


def test_policy_requires_existing_customer(db):
    with pytest.raises(IntegrityError):
        db.execute(insert(Policy).values(**POLICY))


def test_underwriting_result_round_trips_as_json(db):
    _insert_policy(db)

    result = db.execute(select(Policy.underwriting_result)).scalar_one()

    assert result == POLICY["underwriting_result"]


def test_buyers_without_registration_number_do_not_collide(db):
    db.execute(insert(Buyer).values(business_name="A", country_code="GB"))
    db.execute(insert(Buyer).values(business_name="B", country_code="GB"))

    assert db.execute(text("SELECT count(*) FROM buyers")).scalar_one() == 2


def test_same_registered_buyer_cannot_be_added_twice(db):
    db.execute(insert(Buyer).values(business_name="A", country_code="GB", registration_number="123"))

    with pytest.raises(IntegrityError):
        db.execute(insert(Buyer).values(business_name="A2", country_code="GB", registration_number="123"))


def test_a_policy_has_at_most_one_review(db):
    _insert_policy(db)
    review = {
        "policy_id":            "POL-2026-0001",
        "review_status":        "PENDING",
        "business_name":        "SoundFinance Ltd",
        "risk_score":           58,
        "risk_tier":            "High Risk",
        "trigger_reasons":      ["Borderline score"],
        "application_snapshot": {},
    }
    db.execute(insert(ReviewApplication).values(application_id="APP-1", **review))

    with pytest.raises(IntegrityError):
        db.execute(insert(ReviewApplication).values(application_id="APP-2", **review))


def test_no_table_stores_an_email_address():
    """Users are identified by Google account ID only; no personal identifier is stored."""
    email_columns = [
        f"{table.name}.{column.name}"
        for table in Base.metadata.tables.values()
        for column in table.columns
        if "email" in column.name
    ]

    assert email_columns == []
