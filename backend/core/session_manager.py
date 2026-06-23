"""
Session Manager for TCI Shield FastAPI backend.

Manages in-memory session store for active conversations.
Each session holds a Strands Agent instance and conversation state.
Sessions expire after 30 minutes of inactivity.
Expired sessions are saved to DynamoDB before deletion.
"""

import uuid
import logging
from datetime import datetime, timedelta

import boto3
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from strands import Agent
from strands.models.bedrock import BedrockModel

from backend.core.enums import SessionStatus

logger = logging.getLogger(__name__)

# ============================================================
# SECTION 1 -- CONFIGURATION
# ============================================================

SESSION_TTL_MINUTES = 30
CLEANUP_INTERVAL_MINUTES = 5
ABANDONED_TABLE = "tci_abandoned_sessions"

# ============================================================
# SECTION 2 -- IN-MEMORY SESSION STORE
# ============================================================

# Structure:
# {
#     "session_id": {
#         "agent":        Agent instance,
#         "tci_session":  dict (underwriting session state),
#         "created_at":   datetime,
#         "last_active":  datetime,
#         "status":       SessionStatus
#     }
# }
active_sessions: dict = {}

# ============================================================
# SECTION 3 -- SCHEDULER
# ============================================================

scheduler = AsyncIOScheduler()

# ============================================================
# SECTION 4 -- SESSION OPERATIONS
# ============================================================

def create_session(agent: Agent, tci_session: dict) -> str:
    """
    Creates a new session and stores it in active_sessions.

    Args:
        agent       : Strands Agent instance for this conversation
        tci_session : underwriting session state from tci_agent.py

    Returns:
        session_id : unique UUID string for this session
    """
    session_id = str(uuid.uuid4())
    now = datetime.now()

    active_sessions[session_id] = {
        "agent":       agent,
        "tci_session": tci_session,
        "created_at":  now,
        "last_active": now,
        "status":      SessionStatus.active,
    }

    logger.info(f"Session created: {session_id}")
    return session_id


def get_session(session_id: str) -> dict | None:
    """
    Retrieves a session by ID.

    Returns:
        session dict if found and active, None if not found or expired
    """
    session = active_sessions.get(session_id)
    if not session:
        logger.warning(f"Session not found: {session_id}")
        return None

    # Check if session has expired
    elapsed = datetime.now() - session["last_active"]
    if elapsed > timedelta(minutes=SESSION_TTL_MINUTES):
        logger.warning(f"Session expired: {session_id}")
        return None

    return session


def update_last_active(session_id: str):
    """
    Updates the last_active timestamp for a session.
    Called on every message received.
    """
    if session_id in active_sessions:
        active_sessions[session_id]["last_active"] = datetime.now()
        logger.debug(f"Session last_active updated: {session_id}")


def delete_session(session_id: str):
    """
    Deletes a session from active_sessions.
    Should be called after saving to DynamoDB.
    """
    if session_id in active_sessions:
        del active_sessions[session_id]
        logger.info(f"Session deleted from memory: {session_id}")


def get_session_count() -> int:
    """Returns number of active sessions."""
    return len(active_sessions)

# ============================================================
# SECTION 5 -- SESSION PERSISTENCE
# ============================================================

def _save_abandoned_session(session_id: str, session: dict):
    """
    Saves an abandoned session to DynamoDB tci_abandoned_sessions table.
    Called before deleting an expired session.

    Args:
        session_id : the session UUID
        session    : the full session dict
    """
    try:
        dynamodb = boto3.resource("dynamodb", region_name="us-east-1")

        # Create table if it doesn't exist
        try:
            client = boto3.client("dynamodb", region_name="us-east-1")
            client.describe_table(TableName=ABANDONED_TABLE)
        except client.exceptions.ResourceNotFoundException:
            dynamodb.create_table(
                TableName=ABANDONED_TABLE,
                KeySchema=[{"AttributeName": "session_id", "KeyType": "HASH"}],
                AttributeDefinitions=[{"AttributeName": "session_id", "AttributeType": "S"}],
                BillingMode="PAY_PER_REQUEST"
            )
            logger.info(f"Created table: {ABANDONED_TABLE}")

        table = dynamodb.Table(ABANDONED_TABLE)

        # Extract serialisable session data (Agent instance can't be serialised)
        tci_session = session.get("tci_session", {})

        # Remove non-serialisable objects
        safe_session = {
            k: v for k, v in tci_session.items()
            if isinstance(v, (str, int, float, bool, list, dict, type(None)))
        }

        table.put_item(Item={
            "session_id":    session_id,
            "status":        SessionStatus.expired,
            "created_at":    session["created_at"].isoformat(),
            "last_active":   session["last_active"].isoformat(),
            "abandoned_at":  datetime.now().isoformat(),
            "tci_session":   safe_session,
        })

        logger.info(f"Abandoned session saved to DynamoDB: {session_id}")

    except Exception as e:
        logger.error(f"Failed to save abandoned session {session_id}: {e}")


# ============================================================
# SECTION 6 -- CLEANUP JOB
# ============================================================

async def cleanup_expired_sessions():
    """
    Scheduled job that runs every CLEANUP_INTERVAL_MINUTES.
    Finds sessions inactive for more than SESSION_TTL_MINUTES.
    Saves them to DynamoDB then deletes from memory.
    """
    now = datetime.now()
    expired = []

    for session_id, session in active_sessions.items():
        elapsed = now - session["last_active"]
        if elapsed > timedelta(minutes=SESSION_TTL_MINUTES):
            expired.append(session_id)

    if expired:
        logger.info(f"Cleanup job: found {len(expired)} expired sessions")

    for session_id in expired:
        session = active_sessions.get(session_id)
        if session:
            _save_abandoned_session(session_id, session)
            delete_session(session_id)
            logger.info(f"Cleaned up expired session: {session_id}")


# ============================================================
# SECTION 7 -- SCHEDULER LIFECYCLE
# ============================================================

def start_scheduler():
    """
    Starts the APScheduler cleanup job.
    Called from main.py on application startup.
    """
    scheduler.add_job(
        cleanup_expired_sessions,
        trigger="interval",
        minutes=CLEANUP_INTERVAL_MINUTES,
        id="cleanup_expired_sessions",
        replace_existing=True,
    )
    scheduler.start()
    logger.info(f"Session cleanup scheduler started — runs every {CLEANUP_INTERVAL_MINUTES} minutes")


def stop_scheduler():
    """
    Stops the APScheduler.
    Called from main.py on application shutdown.
    """
    if scheduler.running:
        scheduler.shutdown()
        logger.info("Session cleanup scheduler stopped")