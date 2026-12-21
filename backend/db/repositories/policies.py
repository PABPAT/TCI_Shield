"""
Policies: save a policy together with the buyers it covers.

Write path only for now; the read queries arrive with the routers
that use them.
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy.orm import Session

from backend.db.repositories.buyers import BuyerRepository
from backend.db.repositories.id_counters import IdCounterRepository
from backend.db.tables import Buyer, Policy, PolicyBuyer


@dataclass
class CoveredBuyer:
    buyer: Buyer
    exposure_amount: Decimal


class PolicyRepository:
    def __init__(self, session: Session):
        self._session = session

    def add_with_buyers(self, policy: Policy, covered_buyers: list[CoveredBuyer]) -> Policy:
        """Give the policy its ID, save it, and link each buyer. Never commits."""
        policy.policy_id = IdCounterRepository(self._session).next_policy_id(date.today().year)
        self._session.add(policy)

        buyers = BuyerRepository(self._session)
        for covered in covered_buyers:
            buyer = buyers.get_or_add(covered.buyer)
            self._session.add(PolicyBuyer(
                policy_id=policy.policy_id,
                buyer_id=buyer.buyer_id,
                exposure_amount=covered.exposure_amount,
            ))

        self._session.flush()
        return policy


def add_policy_with_buyers(session: Session, policy: Policy, covered_buyers: list[CoveredBuyer]) -> Policy:
    return PolicyRepository(session).add_with_buyers(policy, covered_buyers)
