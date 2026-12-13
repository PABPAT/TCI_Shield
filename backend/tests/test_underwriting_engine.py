"""
Characterisation tests for the underwriting engine.

They pin the engine's current behaviour so the Step 1 refactor
(Gemini, Postgres, per-session agent) cannot change scoring by accident.
Expected values were captured from the engine as it stood on 2026-12-12.
"""

import copy

import pytest

from backend.core.underwriting_engine import (
    calculate_risk_score,
    get_concentration_score,
    get_loss_ratio_score,
    get_payment_terms_score,
    get_premium_rate,
)

HEALTHY_PROFILE = {
    "business_name":           "SoundFinance Ltd",
    "industries":              ["manufacturing"],
    "trade_type":              "both",
    "annual_turnover":         4_000_000,
    "credit_sales_percentage": 75,
    "buyer_countries":         ["United Kingdom", "Germany"],
    "top_buyer_percentage":    25,
    "payment_terms_days":      45,
    "loss_ratio":              0.01,
    "years_in_business":       7,
    "buyers": [
        {"name": "BuyerA UK",      "country": "United Kingdom", "industry": "retail",        "exposure_amount": 200_000},
        {"name": "BuyerB Germany", "country": "Germany",        "industry": "manufacturing", "exposure_amount": 150_000},
    ],
    "financials": {
        "annual_revenue":      4_000_000,
        "current_assets":      800_000,
        "current_liabilities": 350_000,
        "total_liabilities":   1_200_000,
        "tangible_net_worth":  600_000,
        "total_assets":        1_800_000,
        "capital":             400_000,
        "bad_debts":           32_000,
        "debtors":             450_000,
        "creditors":           280_000,
        "cost_of_sales":       2_400_000,
    },
}

INSOLVENT_PROFILE = {
    "business_name":           "HighRisk Traders Ltd",
    "industries":              ["construction"],
    "trade_type":              "export",
    "annual_turnover":         2_000_000,
    "credit_sales_percentage": 90,
    "buyer_countries":         ["Venezuela", "Lebanon"],
    "top_buyer_percentage":    80,
    "payment_terms_days":      120,
    "loss_ratio":              0.06,
    "years_in_business":       1,
    "buyers": [
        {"name": "Buyer Venezuela", "country": "Venezuela", "industry": "construction", "exposure_amount": 300_000},
        {"name": "Buyer Lebanon",   "country": "Lebanon",   "industry": "retail",       "exposure_amount": 200_000},
    ],
    "financials": {
        "annual_revenue":      2_000_000,
        "current_assets":      200_000,
        "current_liabilities": 500_000,
        "total_liabilities":   1_500_000,
        "tangible_net_worth":  -200_000,
        "total_assets":        1_300_000,
        "capital":             50_000,
        "bad_debts":           80_000,
        "debtors":             300_000,
        "creditors":           450_000,
        "cost_of_sales":       1_600_000,
    },
}


# ------------------------------------------------------------
# Full scoring -- healthy business
# ------------------------------------------------------------

def test_healthy_profile_is_standard_tier():
    result = calculate_risk_score(HEALTHY_PROFILE)

    assert (result["final_score"], result["risk_tier"]) == (29, "Standard")


def test_healthy_profile_premium():
    result = calculate_risk_score(HEALTHY_PROFILE)

    assert result["premium_rate"] == "1.75% of credit sales"
    assert result["annual_premium"] == "52,500.00"
    assert result["credit_sales_volume"] == "3,000,000.00"


def test_healthy_profile_stream_scores():
    breakdown = calculate_risk_score(HEALTHY_PROFILE)["score_breakdown"]

    raw_scores = (
        breakdown["business_profile"]["raw_score"],
        breakdown["financial_ratios"]["raw_score"],
        breakdown["buyer_portfolio"]["raw_score"],
    )
    assert raw_scores == (33, 40, 13)


# ------------------------------------------------------------
# Full scoring -- decline rules
# ------------------------------------------------------------

def test_negative_tnw_auto_declines():
    result = calculate_risk_score(INSOLVENT_PROFILE)

    assert result["risk_tier"] == "Declined"
    assert result["tier_description"].startswith("Auto decline -- Negative Tangible Net Worth")


def test_declined_tier_has_zero_premium():
    result = calculate_risk_score(INSOLVENT_PROFILE)

    assert result["annual_premium"] == "0.00"


def test_missing_financials_scores_stream_at_fifty():
    profile = copy.deepcopy(HEALTHY_PROFILE)
    del profile["financials"]

    breakdown = calculate_risk_score(profile)["score_breakdown"]

    assert breakdown["financial_ratios"]["raw_score"] == 50


# ------------------------------------------------------------
# Helper scoring functions
# ------------------------------------------------------------

@pytest.mark.parametrize(
    "days, expected",
    [
        (30,   (0,  "Short Term")),
        (31,   (5,  "Short Term")),
        (120,  (15, "Short Term")),
        (360,  (20, "Short Term")),
        (361,  (20, "Medium-Long Term")),
        (1460, (40, "Long Term")),
    ],
)
def test_payment_terms_score(days, expected):
    assert get_payment_terms_score(days) == expected


@pytest.mark.parametrize("top_buyer_pct, expected", [(29, 0), (30, 10), (50, 15), (75, 25)])
def test_concentration_score(top_buyer_pct, expected):
    assert get_concentration_score(top_buyer_pct) == expected


@pytest.mark.parametrize("loss_ratio, expected", [(0.0, 0), (0.01, 10), (0.03, 15), (0.05, 25)])
def test_loss_ratio_score(loss_ratio, expected):
    assert get_loss_ratio_score(loss_ratio) == expected


@pytest.mark.parametrize(
    "tier, score, term, expected",
    [
        ("Declined",  80, "Short Term",       0.0),
        ("Standard",  0,  "Short Term",       1.0),
        ("Enhanced",  49, "Short Term",       2.5),
        ("High Risk", 50, "Short Term",       2.5),
        ("Enhanced",  40, "Medium-Long Term", 4.65),
    ],
)
def test_premium_rate(tier, score, term, expected):
    assert get_premium_rate(tier, score, term) == expected
