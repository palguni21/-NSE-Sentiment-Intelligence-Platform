import logging
from app.agents.base import HermesAgent
from app.services.apify_scraper import scrape_youtube_videos, parse_apify_video

logger = logging.getLogger(__name__)

class YouTubeDiscoveryAgent(HermesAgent):
    def __init__(self):
        super().__init__(
            name="YouTubeDiscoveryAgent",
            role="Data Scraper",
            goal="Find top Indian trading creators and fetch latest videos with transcripts."
        )
        
    async def fetch_recent_videos(self, hours_back: int = 24) -> list[dict]:
        logger.info(f"Agent {self.name} fetching videos for last {hours_back} hours")
        raw_items = await scrape_youtube_videos(hours_back=hours_back)
        
        videos = []
        for raw in raw_items:
            parsed = parse_apify_video(raw)
            if parsed and parsed["transcript"]:
                videos.append(parsed)
                
        logger.info(f"Agent {self.name} extracted {len(videos)} valid videos with transcripts.")
        return videos
