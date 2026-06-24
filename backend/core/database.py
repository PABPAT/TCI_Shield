# ============================================================
# TRADE CREDIT INSURANCE -- DATABASE MODULE
# ============================================================
# 2 Tables:
#   1. tci_customers -- customer profile + policy + claims
#   2. tci_buyers    -- buyer info + our experience
#
# ID Formats:
#   Customer : CUST-{sequential, rolls over}    e.g. CUST-0001
#   Policy   : POL-{YEAR}-{4 digit seq}         e.g. POL-2026-0001
#   Claim    : CLM-{YEAR}-{4 digit seq}         e.g. CLM-2026-0001
#   Buyer    : REG-{CC}-{registration_number}   e.g. REG-GB-12345678
#
# Status values align with backend/core/enums.py
#   PolicyStatus : inforce, expired, canceled, declined
#   ClaimStatus  : pending, approved, rejected, paid
# ============================================================

import boto3
import json
import logging
from datetime import datetime
from decimal import Decimal
from botocore.exceptions import ClientError

from backend.core.enums import PolicyStatus, ClaimStatus

logging.basicConfig(level=logging.INFO, format="%(levelname)s - %(message)s")

dynamodb = boto3.resource("dynamodb", region_name="us-east-1")


# ============================================================
# SECTION 1 -- ID GENERATORS
# ============================================================

def generate_customer_id() -> str:
    """Generates next sequential customer ID."""
    table = dynamodb.Table("tci_customers")
    try:
        response = table.scan(ProjectionExpression="customer_id")
        items    = response.get("Items", [])
        if not items:
            return "CUST-0001"
        ids      = [int(i["customer_id"].split("-")[1]) for i in items if "-" in i.get("customer_id", "")]
        next_num = max(ids) + 1 if ids else 1
        return f"CUST-{str(next_num).zfill(4)}"
    except Exception:
        return f"CUST-{str(datetime.now().microsecond).zfill(4)}"


def generate_policy_id() -> str:
    """Generates next sequential policy ID for current year."""
    year  = datetime.now().year
    table = dynamodb.Table("tci_customers")
    try:
        response = table.scan(ProjectionExpression="policies")
        all_ids  = []
        for item in response.get("Items", []):
            for policy in item.get("policies", []):
                pid = policy.get("policy_id", "")
                if pid.startswith(f"POL-{year}-"):
                    try:
                        all_ids.append(int(pid.split("-")[-1]))
                    except ValueError:
                        pass
        next_num = max(all_ids) + 1 if all_ids else 1
        return f"POL-{year}-{str(next_num).zfill(4)}"
    except Exception:
        return f"POL-{year}-0001"


def generate_claim_id() -> str:
    """Generates next sequential claim ID for current year."""
    year  = datetime.now().year
    table = dynamodb.Table("tci_customers")
    try:
        response = table.scan(ProjectionExpression="policies")
        all_ids  = []
        for item in response.get("Items", []):
            for policy in item.get("policies", []):
                for claim in policy.get("claims", []):
                    cid = claim.get("claim_id", "")
                    if cid.startswith(f"CLM-{year}-"):
                        try:
                            all_ids.append(int(cid.split("-")[-1]))
                        except ValueError:
                            pass
        next_num = max(all_ids) + 1 if all_ids else 1
        return f"CLM-{year}-{str(next_num).zfill(4)}"
    except Exception:
        return f"CLM-{year}-0001"


def generate_buyer_id(country_code: str, registration_number: str) -> str:
    """Generates buyer ID in format REG-{CC}-{registration_number}."""
    return f"REG-{country_code.upper()}-{registration_number}"


# ============================================================
# SECTION 2 -- CUSTOMER OPERATIONS
# ============================================================

def save_customer(data: dict) -> str:
    """Saves a new customer. Returns customer_id."""
    table       = dynamodb.Table("tci_customers")
    customer_id = generate_customer_id()
    now         = datetime.now().isoformat()

    table.put_item(Item={
        "customer_id":     customer_id,
        "business_name":   data.get("business_name"),
        "registration_no": data.get("registration_no"),
        "industry":        data.get("industry"),
        "trade_type":      data.get("trade_type"),
        "annual_turnover": Decimal(str(data.get("annual_turnover", 0))),
        "country":         data.get("country"),
        "contact_email":   data.get("contact_email"),
        "policies":        [],
        "created_at":      now,
        "updated_at":      now,
    })
    logging.info(f"Customer saved  : {customer_id}")
    return customer_id


def get_customer(customer_id: str) -> dict:
    """Retrieves a customer by ID."""
    table    = dynamodb.Table("tci_customers")
    response = table.get_item(Key={"customer_id": customer_id})
    return response.get("Item")


def add_policy_to_customer(customer_id: str, policy: dict):
    """Adds a policy object to a customer's policies list."""
    table = dynamodb.Table("tci_customers")
    table.update_item(
        Key={"customer_id": customer_id},
        UpdateExpression="SET policies = list_append(policies, :p), updated_at = :now",
        ExpressionAttributeValues={
            ":p":   [policy],
            ":now": datetime.now().isoformat()
        }
    )
    logging.info(f"Policy added    : {policy.get('policy_id')} to {customer_id}")


def add_claim_to_policy(customer_id: str, policy_id: str, claim: dict):
    """Adds a claim to a specific policy within a customer record."""
    customer = get_customer(customer_id)
    if not customer:
        logging.warning(f"Customer not found: {customer_id}")
        return

    policies = customer.get("policies", [])
    for i, policy in enumerate(policies):
        if policy.get("policy_id") == policy_id:
            policies[i].setdefault("claims", []).append(claim)
            break

    table = dynamodb.Table("tci_customers")
    table.update_item(
        Key={"customer_id": customer_id},
        UpdateExpression="SET policies = :p, updated_at = :now",
        ExpressionAttributeValues={
            ":p":   policies,
            ":now": datetime.now().isoformat()
        }
    )
    logging.info(f"Claim added     : {claim.get('claim_id')} to {policy_id}")


# ============================================================
# SECTION 3 -- BUYER OPERATIONS
# ============================================================

def save_buyer(data: dict) -> str:
    """Saves or updates a buyer record. Returns buyer_id."""
    table     = dynamodb.Table("tci_buyers")
    buyer_id  = generate_buyer_id(
        data.get("country_code", "XX"),
        data.get("registration_number", "UNKNOWN")
    )
    now = datetime.now().isoformat()

    try:
        table.put_item(Item={
            "buyer_id":            buyer_id,
            "registration_number": data.get("registration_number", "UNKNOWN"),
            "country_code":        data.get("country_code", "XX"),
            "business_name":       data.get("business_name"),
            "industry":            data.get("industry"),
            "status":              data.get("status", "active"),
            "created_at":          now,
            "updated_at":          now,
        })
        logging.info(f"Buyer saved     : {buyer_id}")
    except Exception as e:
        logging.error(f"Failed to save buyer: {e}")

    return buyer_id


def get_buyer(buyer_id: str) -> dict:
    """Retrieves a buyer by ID."""
    table    = dynamodb.Table("tci_buyers")
    response = table.get_item(Key={"buyer_id": buyer_id})
    return response.get("Item")