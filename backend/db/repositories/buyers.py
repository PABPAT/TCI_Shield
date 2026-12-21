"""
Buyers: shared across policies only when provably the same company.

Same country + same registration number = same buyer. Without a
registration number, names alone can't tell two companies apart,
so every such buyer gets its own row.
"""

from functools import partial

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.db.repositories.common import add_unless_raced
from backend.db.tables import Buyer

# Placeholder the agent uses when the customer doesn't know the number.
UNKNOWN_REGISTRATION = "UNKNOWN"


class BuyerRepository:
    def __init__(self, session: Session):
        self._session = session

    def get_or_add(self, buyer: Buyer) -> Buyer:
        """Return the matching registered buyer, or save this one. Never commits."""
        registration = (buyer.registration_number or "").strip()
        buyer.registration_number = None if registration in ("", UNKNOWN_REGISTRATION) else registration
        buyer.country_code = buyer.country_code.upper()

        if buyer.registration_number is None:
            self._session.add(buyer)
            self._session.flush()
            return buyer

        find = partial(self._find, buyer.country_code, buyer.registration_number)
        return find() or add_unless_raced(self._session, buyer, find)

    def _find(self, country_code: str, registration_number: str) -> Buyer | None:
        query = select(Buyer).where(
            Buyer.country_code == country_code,
            Buyer.registration_number == registration_number,
        )
        return self._session.scalars(query).first()


def get_or_add_buyer(session: Session, buyer: Buyer) -> Buyer:
    return BuyerRepository(session).get_or_add(buyer)
