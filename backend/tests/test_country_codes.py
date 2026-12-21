"""
Country codes are ISO 3166 alpha-3 (GBR, DEU, VEN) everywhere.

The high-risk list is the important guard: if it ever used a different
code format from the models, high-risk buyers would silently stop being
sent for human review, with no error anywhere.
"""

import pytest
from pydantic import ValidationError

from backend.core.models import Buyer, BusinessInfo
from backend.routers.hitl import HIGH_RISK_COUNTRIES, check_hitl_triggers

BUSINESS = {
    "business_name":           "SoundFinance Ltd",
    "industries":              ["manufacturing"],
    "trade_type":              "export",
    "annual_turnover":         4_000_000,
    "credit_sales_percentage": 75,
    "years_in_business":       7,
    "customer_country":        "United Kingdom",
    "customer_country_code":   "GBR",
}

BUYER = {
    "name":            "Buyer Caracas SA",
    "country":         "Venezuela",
    "country_code":    "VEN",
    "industry":        "retail",
    "exposure_amount": 100_000,
}

SAFE_RESULT = {"final_score": 20, "risk_tier": "Standard"}


def test_business_accepts_three_letter_code():
    assert BusinessInfo(**BUSINESS).customer_country_code == "GBR"


def test_business_code_is_upper_cased():
    business = BusinessInfo(**{**BUSINESS, "customer_country_code": "gbr"})

    assert business.customer_country_code == "GBR"


@pytest.mark.parametrize("bad_code", ["GB", "GBRR", "G1R"])
def test_business_rejects_anything_but_three_letters(bad_code):
    with pytest.raises(ValidationError):
        BusinessInfo(**{**BUSINESS, "customer_country_code": bad_code})


def test_buyer_accepts_three_letter_code():
    assert Buyer(**BUYER).country_code == "VEN"


@pytest.mark.parametrize("bad_code", ["VE", "VENE", "V3N"])
def test_buyer_rejects_anything_but_three_letters(bad_code):
    with pytest.raises(ValidationError):
        Buyer(**{**BUYER, "country_code": bad_code})


def test_high_risk_list_uses_three_letter_codes():
    assert all(len(code) == 3 and code.isalpha() for code in HIGH_RISK_COUNTRIES)


def test_buyer_in_high_risk_country_needs_review():
    validated_buyer = Buyer(**BUYER).model_dump()

    requires_review, reasons = check_hitl_triggers(SAFE_RESULT, {"buyers": [validated_buyer]})

    assert requires_review and "high-risk country" in reasons[0]
