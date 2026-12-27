"""
Postgres schema for TCI Shield.

Replaces the DynamoDB tables, where policies and claims were nested
lists inside one customer item. Each entity now has its own table,
so a claim or a review can be read and updated without rewriting
the whole customer record.

Readable IDs (CUST-0001, POL-2026-0001, CLM-2026-0001, APP-...) stay
the primary keys, because users and reviewers see them.
"""

from datetime import date, datetime
from decimal import Decimal
from enum import Enum as PyEnum
from typing import Any

from sqlalchemy import (
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from backend.core.enums import ClaimStatus, PolicyStatus, ReviewStatus, SessionStatus

Money = Numeric(18, 2)
# Google account ID (OpenID "sub"). Users are identified by this only -- no email is stored.
UserId = String(255)


class Base(DeclarativeBase):
    # Predictable constraint names, so Alembic migrations can alter or drop them later.
    metadata = MetaData(naming_convention={
        "ix": "ix_%(column_0_label)s",
        "uq": "uq_%(table_name)s_%(column_0_name)s",
        "ck": "ck_%(table_name)s_%(constraint_name)s",
        "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
        "pk": "pk_%(table_name)s",
    })


def _make_status_type(enum_cls: type[PyEnum]) -> Enum:
    """Store the enum's value (e.g. 'inforce') as text, guarded by a CHECK constraint."""
    return Enum(
        enum_cls,
        native_enum=False,
        create_constraint=True,
        length=20,
        values_callable=lambda members: [m.value for m in members],
    )


def _make_created_at_column() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now())


def _make_updated_at_column() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


# ============================================================
# CUSTOMERS, POLICIES, BUYERS, CLAIMS
# ============================================================

class Customer(Base):
    __tablename__ = "customers"

    customer_id:     Mapped[str]            = mapped_column(String(20), primary_key=True)
    user_id:         Mapped[str]            = mapped_column(UserId, index=True)
    business_name:   Mapped[str]            = mapped_column(String(200))
    registration_no: Mapped[str | None]     = mapped_column(String(50))
    industry:        Mapped[str | None]     = mapped_column(String(200))
    trade_type:      Mapped[str | None]     = mapped_column(String(20))
    annual_turnover: Mapped[Decimal | None] = mapped_column(Money)
    country:         Mapped[str | None]     = mapped_column(String(100))
    created_at:      Mapped[datetime]       = _make_created_at_column()
    updated_at:      Mapped[datetime]       = _make_updated_at_column()


# One customer per Google account + business name (name ignoring case).
# Enforced here, not only in code, so simultaneous applications can't duplicate it.
Index(
    "uq_customers_user_id_business_name",
    Customer.user_id,
    func.lower(Customer.business_name),
    unique=True,
)

class Policy(Base):
    __tablename__ = "policies"

    policy_id:           Mapped[str]             = mapped_column(String(20), primary_key=True)
    customer_id:         Mapped[str]             = mapped_column(ForeignKey("customers.customer_id"), index=True)
    status:              Mapped[PolicyStatus]    = mapped_column(_make_status_type(PolicyStatus), index=True)
    risk_score:          Mapped[int]             = mapped_column(Integer)
    risk_tier:           Mapped[str]             = mapped_column(String(20))
    premium_rate:        Mapped[Decimal]         = mapped_column(Numeric(6, 3))
    annual_premium:      Mapped[Decimal]         = mapped_column(Money)
    term_classification: Mapped[str]             = mapped_column(String(30))
    selected_option:     Mapped[str | None]      = mapped_column(String(20))
    # Null while pending review: cover only starts once a reviewer approves.
    start_date:          Mapped[date | None]     = mapped_column(Date)
    end_date:            Mapped[date | None]     = mapped_column(Date)
    underwriting_result: Mapped[dict[str, Any]]  = mapped_column(JSONB)
    created_at:          Mapped[datetime]        = _make_created_at_column()
    updated_at:          Mapped[datetime]        = _make_updated_at_column()


class Buyer(Base):
    """
    A buyer known across all policies.

    Surrogate integer key, because many buyers arrive without a
    registration number. Postgres treats NULLs as distinct, so the
    unique constraint only applies once a registration number is known.
    """
    __tablename__ = "buyers"
    __table_args__ = (UniqueConstraint("country_code", "registration_number"),)

    buyer_id:            Mapped[int]        = mapped_column(Integer, primary_key=True)
    business_name:       Mapped[str]        = mapped_column(String(200))
    country_code:        Mapped[str]        = mapped_column(String(3))
    registration_number: Mapped[str | None] = mapped_column(String(50))
    industry:            Mapped[str | None] = mapped_column(String(100))
    created_at:          Mapped[datetime]   = _make_created_at_column()
    updated_at:          Mapped[datetime]   = _make_updated_at_column()


class PolicyBuyer(Base):
    """Which buyers a policy covers, and the exposure declared for each."""
    __tablename__ = "policy_buyers"

    policy_id:       Mapped[str]     = mapped_column(ForeignKey("policies.policy_id"), primary_key=True)
    buyer_id:        Mapped[int]     = mapped_column(ForeignKey("buyers.buyer_id"), primary_key=True)
    exposure_amount: Mapped[Decimal] = mapped_column(Money)


class Claim(Base):
    __tablename__ = "claims"

    claim_id:       Mapped[str]         = mapped_column(String(20), primary_key=True)
    policy_id:      Mapped[str]         = mapped_column(ForeignKey("policies.policy_id"), index=True)
    buyer_id:       Mapped[int]         = mapped_column(ForeignKey("buyers.buyer_id"))
    invoice_amount: Mapped[Decimal]     = mapped_column(Money)
    claimed_amount: Mapped[Decimal]     = mapped_column(Money)
    reason:         Mapped[str]         = mapped_column(String(30))
    status:         Mapped[ClaimStatus] = mapped_column(_make_status_type(ClaimStatus), index=True)
    reviewer_notes: Mapped[str | None]  = mapped_column(Text)
    claim_date:     Mapped[date]        = mapped_column(Date, server_default=func.current_date())
    submitted_at:   Mapped[datetime]    = _make_created_at_column()
    updated_at:     Mapped[datetime]    = _make_updated_at_column()


# ============================================================
# HUMAN REVIEW, CHAT SESSIONS
# ============================================================

class ReviewApplication(Base):
    """An application held for human review. Its policy stays pending_review until decided."""
    __tablename__ = "review_applications"

    application_id:       Mapped[str]             = mapped_column(String(20), primary_key=True)
    policy_id:            Mapped[str]             = mapped_column(ForeignKey("policies.policy_id"), unique=True)
    session_id:           Mapped[str | None]      = mapped_column(String(64))
    review_status:        Mapped[ReviewStatus]    = mapped_column(_make_status_type(ReviewStatus), index=True)
    business_name:        Mapped[str]             = mapped_column(String(200))
    risk_score:           Mapped[int]             = mapped_column(Integer)
    risk_tier:            Mapped[str]             = mapped_column(String(20))
    trigger_reasons:      Mapped[list[str]]       = mapped_column(JSONB)
    application_snapshot: Mapped[dict[str, Any]]  = mapped_column(JSONB)
    reviewer_id:          Mapped[str | None]      = mapped_column(UserId)
    justification:        Mapped[str | None]      = mapped_column(Text)
    override_tier:        Mapped[str | None]      = mapped_column(String(20))
    created_at:           Mapped[datetime]        = _make_created_at_column()
    reviewed_at:          Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ChatSession(Base):
    """Underwriting conversation state, saved every turn so a restart loses nothing."""
    __tablename__ = "chat_sessions"

    session_id:  Mapped[str]             = mapped_column(String(64), primary_key=True)
    user_id:     Mapped[str]             = mapped_column(UserId, index=True)
    status:      Mapped[SessionStatus]   = mapped_column(_make_status_type(SessionStatus), index=True)
    state:       Mapped[dict[str, Any]]  = mapped_column(JSONB)
    created_at:  Mapped[datetime]        = _make_created_at_column()
    last_active: Mapped[datetime]        = mapped_column(DateTime(timezone=True), server_default=func.now())
    closed_at:   Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


# ============================================================
# RATE LIMITS, ID SEQUENCES
# ============================================================

class UsageQuota(Base):
    """Per-user daily usage, e.g. ('108234561234567890123', 2026-12-14, 'applications') -> 2."""
    __tablename__ = "usage_quotas"

    user_id:    Mapped[str]  = mapped_column(UserId, primary_key=True)
    usage_date: Mapped[date] = mapped_column(Date, primary_key=True)
    kind:       Mapped[str]  = mapped_column(String(30), primary_key=True)
    count:      Mapped[int]  = mapped_column(Integer, default=0)


class IdCounter(Base):
    """
    Last number issued per ID series, e.g. 'POL-2026' -> 17.

    Replaces the old scan-and-max approach, which could hand the same
    ID to two requests at once. Incremented with one atomic UPSERT.
    """
    __tablename__ = "id_counters"

    series:     Mapped[str] = mapped_column(String(20), primary_key=True)
    last_value: Mapped[int] = mapped_column(Integer)
