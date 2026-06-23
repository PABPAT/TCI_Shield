"""
Claims router for TCI Shield FastAPI backend.
Handles claim submission, retrieval and status updates.
"""

import logging
from datetime import datetime
from decimal import Decimal

import boto3
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from backend.core.enums import ClaimStatus

logger = logging.getLogger(__name__)

router = APIRouter()

# ============================================================
# SECTION 1 -- PYDANTIC MODELS
# ============================================================

class ClaimRequest(BaseModel):
    """Request to submit a new claim."""
    customer_id:    str
    policy_id:      str
    buyer_id:       str
    invoice_amount: float
    claimed_amount: float
    reason:         str    # INSOLVENCY or PROTRACTED_DEFAULT


class ClaimResponse(BaseModel):
    """Response after claim submission."""
    claim_id:   str
    policy_id:  str
    status:     ClaimStatus
    message:    str


class ClaimStatusUpdate(BaseModel):
    """Request to update claim status."""
    customer_id: str
    policy_id:   str
    claim_id:    str
    status:      ClaimStatus
    notes:       str | None = None


# ============================================================
# SECTION 2 -- HELPERS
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


def _generate_claim_id() -> str:
    """Generates next sequential claim ID for current year."""
    year = datetime.now().year
    dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
    table = dynamodb.Table("tci_customers")
    try:
        response = table.scan(ProjectionExpression="policies")
        all_claim_ids = []
        for item in response.get("Items", []):
            for policy in item.get("policies", []):
                for claim in policy.get("claims", []):
                    cid = claim.get("claim_id", "")
                    if cid.startswith(f"CLM-{year}-"):
                        try:
                            all_claim_ids.append(int(cid.split("-")[-1]))
                        except ValueError:
                            pass
        next_num = max(all_claim_ids) + 1 if all_claim_ids else 1
        return f"CLM-{year}-{str(next_num).zfill(4)}"
    except Exception:
        return f"CLM-{year}-0001"


# ============================================================
# SECTION 3 -- ENDPOINTS
# ============================================================

@router.post("/submit", response_model=ClaimResponse)
async def submit_claim(request: ClaimRequest):
    """
    Submits a new insurance claim against a policy.
    Validates policy exists and is active before accepting claim.
    """
    try:
        dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
        table    = dynamodb.Table("tci_customers")

        # Verify customer and policy exist
        response = table.get_item(Key={"customer_id": request.customer_id})
        customer = response.get("Item")

        if not customer:
            raise HTTPException(status_code=404, detail=f"Customer {request.customer_id} not found")

        policies  = customer.get("policies", [])
        policy    = next((p for p in policies if p.get("policy_id") == request.policy_id), None)

        if not policy:
            raise HTTPException(status_code=404, detail=f"Policy {request.policy_id} not found")

        if policy.get("status") != "inforce":
            raise HTTPException(
                status_code=400,
                detail=f"Policy {request.policy_id} is not active. Status: {policy.get('status')}"
            )

        # Generate claim ID and create claim record
        claim_id = _generate_claim_id()
        claim = {
            "claim_id":       claim_id,
            "buyer_id":       request.buyer_id,
            "invoice_amount": Decimal(str(request.invoice_amount)),
            "claimed_amount": Decimal(str(request.claimed_amount)),
            "status":         ClaimStatus.pending,
            "reason":         request.reason,
            "claim_date":     datetime.now().strftime("%Y-%m-%d"),
            "submitted_at":   datetime.now().isoformat(),
        }

        # Add claim to policy
        for i, p in enumerate(policies):
            if p.get("policy_id") == request.policy_id:
                policies[i].setdefault("claims", []).append(claim)
                break

        # Update customer record
        table.update_item(
            Key={"customer_id": request.customer_id},
            UpdateExpression="SET policies = :p, updated_at = :now",
            ExpressionAttributeValues={
                ":p":   policies,
                ":now": datetime.now().isoformat(),
            }
        )

        logger.info(f"Claim submitted: {claim_id} for policy {request.policy_id}")

        return ClaimResponse(
            claim_id=claim_id,
            policy_id=request.policy_id,
            status=ClaimStatus.pending,
            message=f"Claim {claim_id} submitted successfully. Status: Pending review.",
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Claim submission failed: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to submit claim: {str(e)}")


@router.get("/{customer_id}/{policy_id}")
async def get_claims(customer_id: str, policy_id: str):
    """
    Returns all claims for a specific policy.
    """
    try:
        dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
        table    = dynamodb.Table("tci_customers")

        response = table.get_item(Key={"customer_id": customer_id})
        customer = response.get("Item")

        if not customer:
            raise HTTPException(status_code=404, detail=f"Customer {customer_id} not found")

        policies = customer.get("policies", [])
        policy   = next((p for p in policies if p.get("policy_id") == policy_id), None)

        if not policy:
            raise HTTPException(status_code=404, detail=f"Policy {policy_id} not found")

        claims = policy.get("claims", [])

        return {
            "policy_id": policy_id,
            "claims":    _convert_decimals(claims),
            "count":     len(claims),
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to fetch claims for {policy_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch claims: {str(e)}")


@router.put("/status")
async def update_claim_status(request: ClaimStatusUpdate):
    """
    Updates the status of an existing claim.
    Used by human reviewers to approve/reject/pay claims.
    """
    try:
        dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
        table    = dynamodb.Table("tci_customers")

        response = table.get_item(Key={"customer_id": request.customer_id})
        customer = response.get("Item")

        if not customer:
            raise HTTPException(status_code=404, detail=f"Customer {request.customer_id} not found")

        policies = customer.get("policies", [])
        updated  = False

        for i, policy in enumerate(policies):
            if policy.get("policy_id") == request.policy_id:
                for j, claim in enumerate(policy.get("claims", [])):
                    if claim.get("claim_id") == request.claim_id:
                        policies[i]["claims"][j]["status"]     = request.status
                        policies[i]["claims"][j]["updated_at"] = datetime.now().isoformat()
                        if request.notes:
                            policies[i]["claims"][j]["reviewer_notes"] = request.notes
                        updated = True
                        break

        if not updated:
            raise HTTPException(status_code=404, detail=f"Claim {request.claim_id} not found")

        table.update_item(
            Key={"customer_id": request.customer_id},
            UpdateExpression="SET policies = :p, updated_at = :now",
            ExpressionAttributeValues={
                ":p":   policies,
                ":now": datetime.now().isoformat(),
            }
        )

        logger.info(f"Claim {request.claim_id} status updated to {request.status}")

        return {
            "claim_id": request.claim_id,
            "status":   request.status,
            "message":  f"Claim status updated to {request.status}",
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to update claim status: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to update claim: {str(e)}")