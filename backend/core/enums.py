"""
Enum classes defined for usage across various packages.
Single source of truth for all status and type values.
"""
from enum import Enum


class UserRole(str, Enum):
    user  = "user"
    admin = "admin"


class SessionStatus(str, Enum):
    active  = "active"
    closed  = "closed"
    reset   = "reset"
    expired = "expired"


class PolicyStatus(str, Enum):
    pending_review = "pending_review"   # held until a human reviewer decides
    inforce  = "inforce"
    expired  = "expired"
    canceled = "canceled"
    declined = "declined"


class ClaimStatus(str, Enum):
    pending  = "pending"
    approved = "approved"
    rejected = "rejected"
    paid     = "paid"


class ReviewStatus(str, Enum):
    pending    = "PENDING"
    approved   = "APPROVED"
    overridden = "OVERRIDDEN"
    declined   = "DECLINED"


class RiskTier(str, Enum):
    standard = "Standard"
    enhanced = "Enhanced"
    high     = "High Risk"
    declined = "Declined"


class TradeType(str, Enum):
    domestic = "domestic"
    export   = "export"
    both     = "both"