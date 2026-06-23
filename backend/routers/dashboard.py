"""
Dashboard router for TCI Shield FastAPI backend.
Handles all dashboard data operations.
"""

import logging
from decimal import Decimal

import boto3
from fastapi import APIRouter, HTTPException

logger = logging.getLogger(__name__)

router = APIRouter()

# ============================================================
# SECTION 1 -- HELPERS
# ============================================================

def _convert_decimals(obj):
    """Recursively converts DynamoDB Decimal types to float for JSON serialisation."""
    if isinstance(obj, list):
        return [_convert_decimals(i) for i in obj]
    if isinstance(obj, dict):
        return {k: _convert_decimals(v) for k, v in obj.items()}
    if isinstance(obj, Decimal):
        return float(obj)
    return obj


def _get_all_policies() -> list:
    """
    Scans DynamoDB and returns all policies across all customers.
    Returns flat list of policy dicts with customer info included.
    """
    dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
    table    = dynamodb.Table("tci_customers")
    response = table.scan()
    items    = response.get("Items", [])

    all_policies = []
    for customer in items:
        for policy in customer.get("policies", []):
            all_policies.append({
                "business_name":     customer.get("business_name",  "-"),
                "country":           customer.get("country",         "-"),
                "industry":          customer.get("industry",        "-"),
                "customer_id":       customer.get("customer_id",    "-"),
                "policy_id":         policy.get("policy_id",         "-"),
                "status":            policy.get("status",            "-"),
                "risk_tier":         policy.get("risk_tier",         "-"),
                "risk_score":        policy.get("risk_score",        "-"),
                "premium_rate":      policy.get("premium_rate",      "-"),
                "annual_premium":    policy.get("annual_premium",    "-"),
                "policy_start_date": policy.get("policy_start_date", "-"),
                "policy_end_date":   policy.get("policy_end_date",   "-"),
                "covered_buyers":    policy.get("covered_buyers",    []),
                "claims":            policy.get("claims",            []),
            })

    return sorted(all_policies, key=lambda x: x["policy_start_date"], reverse=True)


# ============================================================
# SECTION 2 -- ENDPOINTS
# ============================================================

@router.get("/policies")
async def get_all_policies():
    """
    Returns all policies for dashboard display.
    Includes customer info, policy details, and claims.
    """
    try:
        policies = _get_all_policies()
        return {
            "policies": _convert_decimals(policies),
            "count":    len(policies),
        }
    except Exception as e:
        logger.error(f"Failed to fetch all policies: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch policies: {str(e)}")


@router.get("/metrics")
async def get_dashboard_metrics():
    """
    Returns summary metrics for the dashboard header.
    Total policies, active, declined, total premium.
    """
    try:
        policies = _get_all_policies()

        total    = len(policies)
        active   = len([p for p in policies if p["status"] == "inforce"])
        declined = len([p for p in policies if p["risk_tier"] == "Declined"])
        expired  = len([p for p in policies if p["status"] == "expired"])

        # Calculate total premium revenue
        total_premium = 0.0
        for policy in policies:
            try:
                premium = policy.get("annual_premium", 0)
                if isinstance(premium, (int, float, Decimal)):
                    total_premium += float(premium)
                elif isinstance(premium, str):
                    total_premium += float(premium.replace(",", ""))
            except (ValueError, TypeError):
                pass

        # Risk tier breakdown
        tier_breakdown = {}
        for policy in policies:
            tier = policy.get("risk_tier", "Unknown")
            tier_breakdown[tier] = tier_breakdown.get(tier, 0) + 1

        return {
            "total_policies":   total,
            "active_policies":  active,
            "declined":         declined,
            "expired":          expired,
            "total_premium":    round(total_premium, 2),
            "tier_breakdown":   tier_breakdown,
            "active_sessions":  _get_active_session_count(),
        }

    except Exception as e:
        logger.error(f"Failed to fetch metrics: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch metrics: {str(e)}")


@router.get("/policies/{risk_tier}")
async def get_policies_by_tier(risk_tier: str):
    """
    Returns policies filtered by risk tier.
    Valid tiers: Standard, Enhanced, High Risk, Declined
    """
    try:
        policies = _get_all_policies()
        filtered = [p for p in policies if p["risk_tier"].lower() == risk_tier.lower()]
        return {
            "policies": _convert_decimals(filtered),
            "count":    len(filtered),
            "tier":     risk_tier,
        }
    except Exception as e:
        logger.error(f"Failed to fetch policies by tier {risk_tier}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch policies: {str(e)}")


def _get_active_session_count() -> int:
    """Returns number of active sessions from session manager."""
    try:
        from backend.core.session_manager import get_session_count
        return get_session_count()
    except Exception:
        return 0