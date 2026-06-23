"""
Enum classes defined for usage across various packages.
Single source of truth for all status and type values.
"""
from enum import Enum


class SessionStatus(str, Enum):
    active  = "active"
    closed  = "closed"
    reset   = "reset"
    expired = "expired"


class PolicyStatus(str, Enum):
    inforce  = "inforce"
    expired  = "expired"
    canceled = "canceled"
    declined = "declined"


class ClaimStatus(str, Enum):
    pending  = "pending"
    approved = "approved"
    rejected = "rejected"
    paid     = "paid"


class RiskTier(str, Enum):
    standard = "Standard"
    enhanced = "Enhanced"
    high     = "High Risk"
    declined = "Declined"


class TradeType(str, Enum):
    domestic = "domestic"
    export   = "export"
    both     = "both"