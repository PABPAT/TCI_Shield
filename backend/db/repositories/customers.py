"""
Customers: one record per (signed-in email, business name).

A business that applies again from the same email gets its existing
customer record back, so its policies stay together.
"""

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.db.repositories.id_counters import IdCounterRepository
from backend.db.tables import Customer


class CustomerRepository:
    def __init__(self, session: Session):
        self._session = session

    def get_or_add(self, customer: Customer) -> Customer:
        """Return the matching customer, or save this one with a new ID. Never commits."""
        customer.email = customer.email.strip().lower()
        customer.business_name = customer.business_name.strip()

        existing = self._find(customer.email, customer.business_name)
        return existing or self._add_unless_raced(customer)

    def _add_unless_raced(self, customer: Customer) -> Customer:
        """Save the customer; if a simultaneous request saved it first, return that one."""
        try:
            with self._session.begin_nested():
                customer.customer_id = IdCounterRepository(self._session).next_customer_id()
                self._session.add(customer)
            return customer
        except IntegrityError:
            winner = self._find(customer.email, customer.business_name)
            if winner is None:
                raise
            return winner

    def _find(self, email: str, business_name: str) -> Customer | None:
        query = select(Customer).where(
            func.lower(Customer.email) == email,
            func.lower(Customer.business_name) == business_name.lower(),
        )
        return self._session.scalars(query).first()


def get_or_add_customer(session: Session, customer: Customer) -> Customer:
    return CustomerRepository(session).get_or_add(customer)
