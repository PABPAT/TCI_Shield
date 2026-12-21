"""Helpers shared by repositories."""

from collections.abc import Callable
from typing import TypeVar

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

Row = TypeVar("Row")


def add_unless_raced(session: Session, new_row: Row, find_existing: Callable[[], Row | None]) -> Row:
    """
    Save new_row. If a unique constraint shows a simultaneous request saved
    the same thing first, return that row instead.

    The savepoint means a lost race undoes only this insert, not the
    caller's other work in the same transaction.
    """
    try:
        with session.begin_nested():
            session.add(new_row)
        return new_row
    except IntegrityError:
        winner = find_existing()
        if winner is None:
            raise
        return winner
