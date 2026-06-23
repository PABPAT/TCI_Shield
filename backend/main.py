"""
TCI Shield — FastAPI Backend Entry Point.

Registers all routers, configures CORS, manages scheduler lifecycle.
Run with: uvicorn backend.main:app --reload --port 8000
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.routers import chat, claims, dashboard, hitl, policy
from backend.core.session_manager import start_scheduler, stop_scheduler

logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s - %(asctime)s - %(name)s - %(message)s"
)
logger = logging.getLogger(__name__)

# ============================================================
# SECTION 1 -- LIFESPAN (startup + shutdown)
# ============================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Manages application startup and shutdown.
    Starts APScheduler on startup, stops it on shutdown.
    """
    logger.info("TCI Shield API starting up...")
    start_scheduler()
    yield
    logger.info("TCI Shield API shutting down...")
    stop_scheduler()


# ============================================================
# SECTION 2 -- APP INSTANCE
# ============================================================

app = FastAPI(
    title="TCI Shield API",
    version="2.0",
    description=(
        "AI-powered trade credit insurance underwriting API. "
        "Supports voice and text-based applications, automated risk scoring, "
        "policy generation and issuance, claims management, and human-in-the-loop review."
    ),
    lifespan=lifespan,
)

# ============================================================
# SECTION 3 -- CORS MIDDLEWARE
# ============================================================

origins = [
    "http://localhost:3000",   # Next.js dev server
    "http://localhost:8501",   # Streamlit (during migration)
    "http://localhost:8000",   # FastAPI itself (for testing)
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ============================================================
# SECTION 4 -- ROUTERS
# ============================================================

app.include_router(chat.router,      prefix="/chat",      tags=["Chat"])
app.include_router(policy.router,    prefix="/policy",    tags=["Policy"])
app.include_router(dashboard.router, prefix="/dashboard", tags=["Dashboard"])
app.include_router(claims.router,    prefix="/claims",    tags=["Claims"])
app.include_router(hitl.router,      prefix="/hitl",      tags=["Human in the Loop"])

# ============================================================
# SECTION 5 -- HEALTH CHECK ENDPOINTS
# ============================================================

@app.get("/", tags=["Health"])
async def root():
    """Root endpoint — quick status check."""
    return {
        "status":  "ok",
        "service": "TCI Shield API",
        "version": "2.0",
    }


@app.get("/health", tags=["Health"])
async def health_check():
    """
    Detailed health check endpoint.
    Returns service status, version, and active session count.
    """
    from backend.core.session_manager import get_session_count
    from datetime import datetime

    return {
        "status":          "ok",
        "service":         "TCI Shield API",
        "version":         "2.0",
        "timestamp":       datetime.now().isoformat(),
        "active_sessions": get_session_count(),
    }