"""
NSE Trading Sentiment Intelligence Platform
Main FastAPI application entry point
"""
import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import chat, deals, feedback, health, recommendations, refresh
from app.config import settings
from app.db.database import init_db
from app.services.scheduler import start_scheduler, stop_scheduler

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application lifecycle."""
    logger.info("Starting NSE Sentiment Platform...")
    await init_db()
    start_scheduler()
    logger.info("Platform started successfully.")
    yield
    logger.info("Shutting down platform...")
    stop_scheduler()


app = FastAPI(
    title="NSE Trading Sentiment Intelligence Platform",
    description="AI-powered trading sentiment analysis using Hermes Agents",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routers
app.include_router(health.router, tags=["System"])
app.include_router(refresh.router, prefix="/refresh", tags=["Data Refresh"])
app.include_router(chat.router, tags=["Chat"])
app.include_router(recommendations.router, tags=["Recommendations"])
app.include_router(feedback.router, tags=["Feedback"])


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
