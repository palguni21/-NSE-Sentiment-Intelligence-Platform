import logging
import asyncio
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from app.config import settings

logger = logging.getLogger(__name__)
scheduler = AsyncIOScheduler()

async def run_youtube_refresh():
    from app.api.refresh import process_youtube_pipeline_background
    await process_youtube_pipeline_background()

async def run_deals_refresh():
    from app.api.refresh import process_deals_background
    await process_deals_background()

def start_scheduler():
    scheduler.add_job(
        id="youtube_refresh",
        func=run_youtube_refresh,
        trigger="interval",
        hours=settings.YOUTUBE_REFRESH_INTERVAL_HOURS,
        replace_existing=True
    )
    scheduler.add_job(
        id="deals_refresh",
        func=run_deals_refresh,
        trigger="interval",
        hours=settings.DEALS_REFRESH_INTERVAL_HOURS,
        replace_existing=True
    )
    scheduler.start()
    logger.info("Scheduler started.")

def stop_scheduler():
    scheduler.shutdown()
    logger.info("Scheduler stopped.")
