"""
Buyer and policy repository tests.

Buyers are shared across policies, but only when we can be sure they
are the same company: same country and same registration number.
Issuing a policy saves the policy and links its buyers in one go,
leaving the commit to the caller.
"""

from concurrent.futures import ThreadPoolExecutor
from datetime import date
from decimal import Decimal

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from backend.db.repositories.buyers import get_or_add_buyer
from backend.db.repositories.customers import get_or_add_customer
from backend.db.repositories.policies import CoveredBuyer, add_policy_with_buyers
from backend.db.tables import Buyer, Customer, Policy, PolicyBuyer

THIS_YEAR = date.today().year


def _buyer(registration_number=None, country_code="DEU", name="Buyer GmbH"):
    return Buyer(business_name=name, country_code=country_code, registration_number=registration_number)


def _policy(customer_id):
    return Policy(
        customer_id=customer_id,
        status="inforce",
        risk_score=29,
        risk_tier="Standard",
        premium_rate=Decimal("1.75"),
        annual_premium=Decimal("52500.00"),
        term_classification="Short Term",
        underwriting_result={"final_score": 29},
    )


def _issue(db_session, *covered):
    customer = get_or_add_customer(db_session, Customer(user_id="108234561234567890123", business_name="SoundFinance Ltd"))
    return add_policy_with_buyers(db_session, _policy(customer.customer_id), list(covered))


def _count(db_session, table):
    return db_session.scalar(select(func.count()).select_from(table))


# ------------------------------------------------------------
# Buyers
# ------------------------------------------------------------

def test_registered_buyer_is_reused(db_session):
    first = get_or_add_buyer(db_session, _buyer("HRB 123"))

    second = get_or_add_buyer(db_session, _buyer("HRB 123", name="Buyer GmbH (renamed)"))

    assert second.buyer_id == first.buyer_id


def test_same_registration_in_another_country_is_a_different_buyer(db_session):
    first = get_or_add_buyer(db_session, _buyer("123", country_code="DEU"))

    second = get_or_add_buyer(db_session, _buyer("123", country_code="FRA"))

    assert second.buyer_id != first.buyer_id


def test_buyers_without_registration_are_never_merged(db_session):
    get_or_add_buyer(db_session, _buyer())

    get_or_add_buyer(db_session, _buyer())

    assert _count(db_session, Buyer) == 2


def test_unknown_registration_is_stored_as_empty(db_session):
    buyer = get_or_add_buyer(db_session, _buyer("UNKNOWN"))

    assert buyer.registration_number is None


def test_concurrent_requests_create_one_registered_buyer(db_engine):
    registration = "RACE-001"

    def add_once(_):
        with Session(db_engine) as session, session.begin():
            return get_or_add_buyer(session, _buyer(registration)).buyer_id

    try:
        with ThreadPoolExecutor(max_workers=8) as pool:
            buyer_ids = set(pool.map(add_once, range(16)))

        assert len(buyer_ids) == 1
    finally:
        with Session(db_engine) as session, session.begin():
            session.execute(delete(Buyer).where(Buyer.registration_number == registration))


# ------------------------------------------------------------
# Policies
# ------------------------------------------------------------

def test_policy_gets_a_yearly_id(db_session):
    policy = _issue(db_session)

    assert policy.policy_id == f"POL-{THIS_YEAR}-0001"


def test_policy_links_each_covered_buyer_with_its_exposure(db_session):
    policy = _issue(
        db_session,
        CoveredBuyer(_buyer("HRB 1"), Decimal("200000")),
        CoveredBuyer(_buyer(country_code="GBR", name="UK Buyer Ltd"), Decimal("150000")),
    )

    links = db_session.scalars(select(PolicyBuyer).where(PolicyBuyer.policy_id == policy.policy_id)).all()

    assert sorted(link.exposure_amount for link in links) == [Decimal("150000"), Decimal("200000")]


def test_two_policies_share_a_registered_buyer(db_session):
    _issue(db_session, CoveredBuyer(_buyer("HRB 1"), Decimal("1000")))

    _issue(db_session, CoveredBuyer(_buyer("HRB 1"), Decimal("2000")))

    assert _count(db_session, Buyer) == 1


def test_caller_can_still_undo_the_whole_policy(db_session):
    _issue(db_session, CoveredBuyer(_buyer("HRB 1"), Decimal("1000")))

    db_session.rollback()

    assert (_count(db_session, Policy), _count(db_session, Buyer)) == (0, 0)
