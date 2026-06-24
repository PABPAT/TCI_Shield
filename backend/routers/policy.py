"""
Policy router for TCI Shield FastAPI backend.
Handles policy retrieval and summary operations.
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
    """Recursively converts DynamoDB Decimal types to float."""
    if isinstance(obj, list):
        return [_convert_decimals(i) for i in obj]
    if isinstance(obj, dict):
        return {k: _convert_decimals(v) for k, v in obj.items()}
    if isinstance(obj, Decimal):
        return float(obj)
    return obj


def _get_dynamodb_table():
    dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
    return dynamodb.Table("tci_customers")


# ============================================================
# SECTION 2 -- ENDPOINTS
# ============================================================

@router.get("/latest")
async def get_latest_policy():
    """Returns the most recently issued policy."""
    try:
        table    = _get_dynamodb_table()
        response = table.scan()
        items    = response.get("Items", [])

        if not items:
            return {"message": "No policies found", "customer": None, "policy": None}

        latest_customer = sorted(
            items,
            key=lambda x: x.get("created_at", ""),
            reverse=True
        )[0]

        policies = latest_customer.get("policies", [])
        if not policies:
            return {
                "message":  "Customer found but no policies issued",
                "customer": _convert_decimals(latest_customer),
                "policy":   None,
            }

        latest_policy = sorted(
            policies,
            key=lambda x: x.get("policy_start_date", ""),
            reverse=True
        )[0]

        return {
            "customer": _convert_decimals(latest_customer),
            "policy":   _convert_decimals(latest_policy),
        }

    except Exception as e:
        logger.error(f"Failed to fetch latest policy: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch policy: {str(e)}")


@router.get("/by-email/{email}")
async def get_policy_by_email(email: str):
    """
    Returns the latest policy for a specific customer email.
    Used for non-admin users to see only their own policy.
    """
    try:
        table    = _get_dynamodb_table()
        response = table.scan()
        items    = response.get("Items", [])

        # Find customer matching this email
        customer = next(
            (c for c in items if c.get("contact_email", "").lower() == email.lower()),
            None
        )

        if not customer:
            return {"message": "No policies found for this account", "customer": None, "policy": None}

        policies = customer.get("policies", [])
        if not policies:
            return {
                "message":  "Account found but no policies issued yet",
                "customer": _convert_decimals(customer),
                "policy":   None,
            }

        latest_policy = sorted(
            policies,
            key=lambda x: x.get("policy_start_date", ""),
            reverse=True
        )[0]

        return {
            "customer": _convert_decimals(customer),
            "policy":   _convert_decimals(latest_policy),
        }

    except Exception as e:
        logger.error(f"Failed to fetch policy by email {email}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch policy: {str(e)}")


@router.get("/customer/{customer_id}")
async def get_customer_policies(customer_id: str):
    """Returns all policies for a specific customer."""
    try:
        table    = _get_dynamodb_table()
        response = table.get_item(Key={"customer_id": customer_id})
        customer = response.get("Item")

        if not customer:
            raise HTTPException(status_code=404, detail=f"Customer {customer_id} not found")

        return {
            "customer": _convert_decimals(customer),
            "policies": _convert_decimals(customer.get("policies", [])),
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to fetch customer {customer_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch customer: {str(e)}")


@router.get("/{policy_id}")
async def get_policy_by_id(policy_id: str):
    """Returns a specific policy by policy_id."""
    try:
        table    = _get_dynamodb_table()
        response = table.scan()
        items    = response.get("Items", [])

        for customer in items:
            for policy in customer.get("policies", []):
                if policy.get("policy_id") == policy_id:
                    return {
                        "customer": _convert_decimals(customer),
                        "policy":   _convert_decimals(policy),
                    }

        raise HTTPException(status_code=404, detail=f"Policy {policy_id} not found")

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to fetch policy {policy_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch policy: {str(e)}")