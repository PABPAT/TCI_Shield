"""
Readable, race-free IDs: CUST-0001, POL-2026-0001.

Each series ("CUST", "POL-2026") keeps its last number in id_counters.
One INSERT ... ON CONFLICT DO UPDATE both creates and increments the
row, and Postgres locks it until the caller's transaction ends, so two
requests can never be handed the same number.
"""

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from backend.db.tables import IdCounter


class IdCounterRepository:
    def __init__(self, session: Session):
        self._session = session

    def next_customer_id(self) -> str:
        return f"CUST-{self._next_value('CUST'):04d}"

    def next_policy_id(self, year: int) -> str:
        return f"POL-{year}-{self._next_value(f'POL-{year}'):04d}"

    def _next_value(self, series: str) -> int:
        statement = (
            insert(IdCounter)
            .values(series=series, last_value=1)
            .on_conflict_do_update(
                index_elements=[IdCounter.series],
                set_={"last_value": IdCounter.last_value + 1},
            )
            .returning(IdCounter.last_value)
        )
        return self._session.execute(statement).scalar_one()


def next_customer_id(session: Session) -> str:
    return IdCounterRepository(session).next_customer_id()


def next_policy_id(session: Session, year: int) -> str:
    return IdCounterRepository(session).next_policy_id(year)
