"""
api/main.py – FastAPI application entry point.

Wires all agents and routers together.
On startup:
  • Initialises the SQLite database
  • Runs the DealsAgent to populate bulk/block deal data
"""
import logging
import os
import sys

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# Ensure the crowdwisdom package root is on the path when running
# `uvicorn api.main:app` from inside crowdwisdom/
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from crowdwisdom.config import settings
from crowdwisdom.db.session import init_db, SessionLocal
from crowdwisdom.agents.deals_agent import deals_agent
from crowdwisdom.api.routes import deals, sentiment, chat, feedback

# ------------------------------------------------------------------ #
#  Logging configuration                                              #
# ------------------------------------------------------------------ #
os.makedirs("logs", exist_ok=True)
logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL, logging.INFO),
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("logs/app.log", encoding="utf-8"),
    ],
)
logger = logging.getLogger(__name__)

# ------------------------------------------------------------------ #
#  FastAPI app                                                        #
# ------------------------------------------------------------------ #
app = FastAPI(
    title="CrowdWisdomTrading API",
    description=(
        "Multi-agent NSE sentiment intelligence platform.\n\n"
        "**Agents:**\n"
        "- Agent 1: NSE Bulk & Block Deals fetcher\n"
        "- Agent 2: YouTube transcript scraper + sentiment analysis\n"
        "- Agent 3: RAG chatbot with trading recommendations\n"
        "- Agent 4: Closed-learning-loop feedback\n"
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ------------------------------------------------------------------ #
#  Include routers                                                    #
# ------------------------------------------------------------------ #
app.include_router(deals.router)
app.include_router(sentiment.router)
app.include_router(chat.router)
app.include_router(feedback.router)


# ------------------------------------------------------------------ #
#  Startup / shutdown events                                          #
# ------------------------------------------------------------------ #
@app.on_event("startup")
def startup_event():
    logger.info("=== CrowdWisdomTrading API starting up ===")
    init_db()

    logger.info("Running DealsAgent on startup…")
    db = SessionLocal()
    try:
        result = deals_agent.run(db)
        logger.info(f"DealsAgent startup result: {result}")
    except Exception as e:
        logger.error(f"DealsAgent startup error: {e}")
    finally:
        db.close()

    logger.info("=== Startup complete. API is ready. ===")


@app.on_event("shutdown")
def shutdown_event():
    logger.info("=== CrowdWisdomTrading API shutting down ===")


# ------------------------------------------------------------------ #
#  Health check                                                       #
# ------------------------------------------------------------------ #
@app.get("/health", tags=["Health"], summary="Health check")
def health():
    """Returns service health status."""
    return {"status": "ok", "service": "CrowdWisdomTrading"}


@app.get("/", tags=["Health"], summary="Root")
def root():
    return {
        "service": "CrowdWisdomTrading API",
        "version": "1.0.0",
        "docs": "/docs",
    }
