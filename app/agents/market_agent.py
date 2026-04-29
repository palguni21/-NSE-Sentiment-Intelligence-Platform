import logging
from app.agents.base import HermesAgent

logger = logging.getLogger(__name__)

class MarketDataAgent(HermesAgent):
    def __init__(self):
        super().__init__(
            name="MarketDataAgent",
            role="Market Data Fetcher",
            goal="Fetch latest prices and volume from NSE using jugaad-data or nsepy."
        )
        
    async def fetch_stock_data(self, symbol: str) -> dict:
        # We fetch the latest data for a symbol. 
        # Using jugaad_data wrapper or nsepy.
        try:
            from app.services.nse_data import get_latest_quote
            data = await get_latest_quote(symbol)
            return data
        except Exception as e:
            logger.error(f"Error fetching market data for {symbol}: {e}")
            return {}
