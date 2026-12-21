"""
Human-in-the-Loop (HITL) router for TCI Shield FastAPI backend.
Handles flagging borderline applications for human review,
review queue management, and reviewer decision recording.
"""

import logging
from datetime import datetime
from decimal import Decimal

import boto3
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

logger = logging.getLogger(__name__)

router = APIRouter()

REVIEW_TABLE = "tci_review_queue"

# ============================================================
# SECTION 1 -- HITL TRIGGER THRESHOLDS
# ============================================================

HITL_THRESHOLDS = {
    "borderline_score_min":  55,    # Flag if score between 55-65
    "borderline_score_max":  65,
    "loss_ratio_threshold":  0.05,  # Flag if loss ratio > 5%
    "exposure_threshold":    10_000_000,  # Flag if total exposure > £10M
    "negative_tnw":          True,  # Always flag negative TNW
}

# High-risk country codes (ISO 3166 alpha-3) that trigger HITL
HIGH_RISK_COUNTRIES = {
    "VEN", "LBN", "SYR", "IRN", "PRK", "CUB", "SDN", "LBY", "YEM", "AFG"
}

# ============================================================
# SECTION 2 -- PYDANTIC MODELS
# ============================================================

class ReviewDecision(BaseModel):
    """Reviewer's decision on a flagged application."""
    application_id: str
    reviewer_id:    str
    decision:       str          # APPROVED, OVERRIDDEN, DECLINED
    justification:  str
    override_tier:  str | None = None  # if overriding AI tier


class HITLCheckResult(BaseModel):
    """Result of HITL check on an underwriting result."""
    requires_review:  bool
    trigger_reasons:  list[str]
    application_id:   str | None = None


# ============================================================
# SECTION 3 -- HITL CHECK LOGIC
# ============================================================

def check_hitl_triggers(
    underwriting_result: dict,
    tci_session: dict
) -> tuple[bool, list[str]]:
    """
    Checks if an underwriting result requires human review.

    Args:
        underwriting_result : result from calculate_risk_score()
        tci_session         : current underwriting session state

    Returns:
        (requires_review, list of trigger reasons)
    """
    triggers = []
    score    = underwriting_result.get("final_score", 0)
    tier     = underwriting_result.get("risk_tier", "")

    # Borderline score range
    if HITL_THRESHOLDS["borderline_score_min"] <= score <= HITL_THRESHOLDS["borderline_score_max"]:
        triggers.append(f"Borderline risk score: {score} (range {HITL_THRESHOLDS['borderline_score_min']}-{HITL_THRESHOLDS['borderline_score_max']})")

    # Loss ratio check
    loss_ratio = tci_session.get("loss_ratio", 0)
    if loss_ratio and loss_ratio > HITL_THRESHOLDS["loss_ratio_threshold"]:
        triggers.append(f"High loss ratio: {loss_ratio:.1%} (threshold: {HITL_THRESHOLDS['loss_ratio_threshold']:.1%})")

    # Negative TNW
    financials = tci_session.get("financials", {})
    if financials and financials.get("tangible_net_worth", 0) < 0:
        triggers.append(f"Negative tangible net worth: £{financials['tangible_net_worth']:,.0f}")

    # High-risk buyer countries
    buyers = tci_session.get("buyers", [])
    for buyer in buyers:
        country_code = buyer.get("country_code", "").upper()
        if country_code in HIGH_RISK_COUNTRIES:
            triggers.append(f"Buyer in high-risk country: {buyer.get('name')} ({buyer.get('country')})")

    # Large exposure check
    total_exposure = sum(b.get("exposure_amount", 0) for b in buyers)
    if total_exposure > HITL_THRESHOLDS["exposure_threshold"]:
        triggers.append(f"Large total exposure: £{total_exposure:,.0f} (threshold: £{HITL_THRESHOLDS['exposure_threshold']:,.0f})")

    return len(triggers) > 0, triggers


# ============================================================
# SECTION 4 -- ENDPOINTS
# ============================================================

@router.post("/check", response_model=HITLCheckResult)
async def check_requires_review(
    underwriting_result: dict,
    session_id: str,
):
    """
    Checks if an underwriting result requires human review.
    Called automatically after run_underwriting in the chat flow.
    If review required, creates a record in tci_review_queue.
    """
    try:
        from backend.core.session_manager import get_session
        session = get_session(session_id)

        if not session:
            raise HTTPException(status_code=404, detail="Session not found")

        tci_session = session.get("tci_session", {})
        requires_review, triggers = check_hitl_triggers(underwriting_result, tci_session)

        application_id = None

        if requires_review:
            application_id = _create_review_record(
                session_id=session_id,
                underwriting_result=underwriting_result,
                tci_session=tci_session,
                trigger_reasons=triggers,
            )
            logger.info(f"HITL triggered for session {session_id}: {triggers}")

        return HITLCheckResult(
            requires_review=requires_review,
            trigger_reasons=triggers,
            application_id=application_id,
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"HITL check failed: {e}")
        raise HTTPException(status_code=500, detail=f"HITL check failed: {str(e)}")


@router.get("/queue")
async def get_review_queue():
    """
    Returns all applications pending human review.
    """
    try:
        dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
        table    = dynamodb.Table(REVIEW_TABLE)
        response = table.scan(
            FilterExpression="review_status = :s",
            ExpressionAttributeValues={":s": "PENDING"}
        )
        items = response.get("Items", [])
        return {
            "queue":  _convert_decimals(items),
            "count":  len(items),
        }
    except Exception as e:
        logger.error(f"Failed to fetch review queue: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch queue: {str(e)}")


@router.post("/decide")
async def record_review_decision(request: ReviewDecision):
    """
    Records a human reviewer's decision on a flagged application.
    Updates review record with decision and justification.
    """
    try:
        dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
        table    = dynamodb.Table(REVIEW_TABLE)

        valid_decisions = {"APPROVED", "OVERRIDDEN", "DECLINED"}
        if request.decision not in valid_decisions:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid decision. Must be one of: {valid_decisions}"
            )

        table.update_item(
            Key={"application_id": request.application_id},
            UpdateExpression=(
                "SET review_status = :s, reviewer_id = :r, "
                "justification = :j, reviewed_at = :t, override_tier = :o"
            ),
            ExpressionAttributeValues={
                ":s": request.decision,
                ":r": request.reviewer_id,
                ":j": request.justification,
                ":t": datetime.now().isoformat(),
                ":o": request.override_tier,
            }
        )

        logger.info(
            f"Review decision recorded: {request.application_id} "
            f"-> {request.decision} by {request.reviewer_id}"
        )

        return {
            "application_id": request.application_id,
            "decision":       request.decision,
            "message":        f"Decision recorded: {request.decision}",
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to record review decision: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to record decision: {str(e)}")


@router.get("/{application_id}")
async def get_review_application(application_id: str):
    """Returns a specific review application by ID."""
    try:
        dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
        table    = dynamodb.Table(REVIEW_TABLE)
        response = table.get_item(Key={"application_id": application_id})
        item     = response.get("Item")

        if not item:
            raise HTTPException(status_code=404, detail=f"Application {application_id} not found")

        return _convert_decimals(item)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to fetch application {application_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch application: {str(e)}")


# ============================================================
# SECTION 5 -- HELPERS
# ============================================================

def _create_review_record(
    session_id: str,
    underwriting_result: dict,
    tci_session: dict,
    trigger_reasons: list[str],
) -> str:
    """Creates a review record in DynamoDB tci_review_queue table."""
    import uuid

    application_id = f"APP-{str(uuid.uuid4())[:8].upper()}"

    try:
        dynamodb = boto3.resource("dynamodb", region_name="us-east-1")

        # Create table if needed
        try:
            client = boto3.client("dynamodb", region_name="us-east-1")
            client.describe_table(TableName=REVIEW_TABLE)
        except Exception:
            dynamodb.create_table(
                TableName=REVIEW_TABLE,
                KeySchema=[{"AttributeName": "application_id", "KeyType": "HASH"}],
                AttributeDefinitions=[{"AttributeName": "application_id", "AttributeType": "S"}],
                BillingMode="PAY_PER_REQUEST"
            )

        table = dynamodb.Table(REVIEW_TABLE)

        # Safe serialisable session data
        safe_session = {
            k: v for k, v in tci_session.items()
            if isinstance(v, (str, int, float, bool, list, dict, type(None)))
        }

        table.put_item(Item={
            "application_id":     application_id,
            "session_id":         session_id,
            "review_status":      "PENDING",
            "risk_score":         underwriting_result.get("final_score"),
            "risk_tier":          underwriting_result.get("risk_tier"),
            "trigger_reasons":    trigger_reasons,
            "business_name":      tci_session.get("business_name", "Unknown"),
            "created_at":         datetime.now().isoformat(),
            "tci_session":        safe_session,
            "underwriting_result": {
                k: v for k, v in underwriting_result.items()
                if isinstance(v, (str, int, float, bool, list, dict, type(None)))
            },
        })

        return application_id

    except Exception as e:
        logger.error(f"Failed to create review record: {e}")
        return application_id


def _convert_decimals(obj):
    """Recursively converts DynamoDB Decimal types to float."""
    if isinstance(obj, list):
        return [_convert_decimals(i) for i in obj]
    if isinstance(obj, dict):
        return {k: _convert_decimals(v) for k, v in obj.items()}
    if isinstance(obj, Decimal):
        return float(obj)
    return obj