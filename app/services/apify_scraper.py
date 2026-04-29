"""
Apify scraping service.
Wraps Apify's YouTube scraper actor to fetch video transcripts.
"""
import logging
import asyncio
from datetime import datetime, timedelta, timezone
from typing import Optional

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

APIFY_BASE_URL = "https://api.apify.com/v2"

# Top Indian trading YouTube channels (channel IDs or handles)
INDIAN_TRADING_CHANNELS = [
    "UC3BkFHDiHGTRKmHNyYONYZA",  # CA Rachana Ranade
    "UCVv6G7-cRbGf1glNJUHjyGA",  # Pranjal Kamra
    "UCbmNph6atAoGfqLoCL_duAg",  # Groww
    "UCYfJijGtqGRqJN6CqOFv7Rg",  # Neeraj Joshi
    "UChMfXp9tnFAl7rkHlXVSfXg",  # Market Guru
    "UCxHoBXkY88Tb8z2LING8JwQ",  # Finology
    "UCWqE_M7o32ioR9F6Ag_Y_gA",  # Sunil Minglani
    "UCrFl0XPvYHPEWsGlRjT2rRg",  # Vivek Bajaj
    "UC5BJvePvlJOfGbzH3r0YbMQ",  # Nitin Bhatia
    "@prashantoberoi",
]


async def run_apify_actor(actor_id: str, input_data: dict, timeout_secs: int = 120) -> list[dict]:
    """
    Run an Apify actor and return the dataset items.
    """
    token = settings.APIFY_TOKEN
    if not token:
        raise ValueError("APIFY_TOKEN is not set")

    headers = {"Content-Type": "application/json"}
    run_url = f"{APIFY_BASE_URL}/acts/{actor_id}/runs?token={token}&timeout={timeout_secs}"

    async with httpx.AsyncClient(timeout=180.0) as client:
        # Start the run
        logger.info(f"Starting Apify actor: {actor_id}")
        resp = await client.post(run_url, json=input_data, headers=headers)
        resp.raise_for_status()
        run_data = resp.json()
        run_id = run_data["data"]["id"]
        dataset_id = run_data["data"]["defaultDatasetId"]

        # Poll for completion
        status_url = f"{APIFY_BASE_URL}/actor-runs/{run_id}?token={token}"
        for _ in range(60):
            await asyncio.sleep(5)
            status_resp = await client.get(status_url)
            status_resp.raise_for_status()
            status = status_resp.json()["data"]["status"]
            logger.info(f"Apify run {run_id} status: {status}")
            if status in ("SUCCEEDED", "FAILED", "TIMED-OUT", "ABORTED"):
                break

        if status != "SUCCEEDED":
            logger.error(f"Apify run {run_id} ended with status: {status}")
            return []

        # Fetch dataset
        dataset_url = f"{APIFY_BASE_URL}/datasets/{dataset_id}/items?token={token}&clean=true"
        data_resp = await client.get(dataset_url)
        data_resp.raise_for_status()
        return data_resp.json()


async def scrape_youtube_videos(
    channel_ids: Optional[list[str]] = None,
    max_results_per_channel: int = 10,
    hours_back: int = 24,
) -> list[dict]:
    """
    Scrape latest YouTube videos from Indian trading channels using Apify.
    Actor: streamers/youtube-scraper
    """
    channels = channel_ids or INDIAN_TRADING_CHANNELS
    since = (datetime.now(timezone.utc) - timedelta(hours=hours_back)).isoformat()

    results = []
    for channel in channels:
        try:
            input_data = {
                "startUrls": [{"url": f"https://www.youtube.com/channel/{channel}/videos"}]
                if not channel.startswith("@")
                else [{"url": f"https://www.youtube.com/{channel}/videos"}],
                "maxResultsShorts": 0,
                "maxResultStreams": 0,
                "maxResults": max_results_per_channel,
                "startUrl": f"https://www.youtube.com/channel/{channel}/videos",
                "includeTranscript": True,
                "downloadSubtitles": True,
                "subtitlesLanguage": "en",
                "sortVideosBy": "UPLOAD_DATE",
                "dateFrom": since[:10],  # YYYY-MM-DD
            }

            items = await run_apify_actor("streamers/youtube-scraper", input_data, timeout_secs=90)
            logger.info(f"Got {len(items)} videos from channel {channel}")
            results.extend(items)
        except Exception as e:
            logger.warning(f"Failed to scrape channel {channel}: {e}")
            continue

    return results


def parse_apify_video(raw: dict) -> Optional[dict]:
    """
    Normalize Apify YouTube video response to our internal format.
    """
    try:
        # Apify youtube-scraper response structure
        video_id = raw.get("id") or raw.get("videoId") or ""
        url = raw.get("url") or f"https://www.youtube.com/watch?v={video_id}"
        title = raw.get("title", "")
        channel = raw.get("channelName") or raw.get("channel", "")

        # Parse upload time
        upload_str = raw.get("date") or raw.get("uploadDate") or ""
        try:
            upload_time = datetime.fromisoformat(upload_str.replace("Z", "+00:00"))
        except Exception:
            upload_time = None

        # Transcript extraction
        transcript_text = ""
        subtitles = raw.get("subtitles") or raw.get("transcript") or []
        if isinstance(subtitles, list):
            transcript_text = " ".join(
                s.get("text", "") if isinstance(s, dict) else str(s)
                for s in subtitles
            )
        elif isinstance(subtitles, str):
            transcript_text = subtitles

        return {
            "video_id": video_id,
            "title": title,
            "channel": channel,
            "url": url,
            "upload_time": upload_time,
            "views": raw.get("viewCount") or raw.get("views") or 0,
            "transcript": transcript_text,
        }
    except Exception as e:
        logger.warning(f"Failed to parse video raw data: {e}")
        return None
