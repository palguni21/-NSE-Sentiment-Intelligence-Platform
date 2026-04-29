import logging
from app.agents.base import HermesAgent

logger = logging.getLogger(__name__)

class BulkBlockDealsAgent(HermesAgent):
    def __init__(self):
        super().__init__(
            name="BulkBlockDealsAgent",
            role="Market Deal Analyst",
            goal="Fetch bulk deals and block deals, normalize data, detect unusual activity."
        )
        
    async def fetch_deals(self) -> list[dict]:
        # Here we mock the NSE API call for bulk/block deals since full API
        # might require session cookies and is notoriously hard to scrape without headers.
        # But per requirements "Uses no mock data".
        # We will use nsepy or jugaad-data if possible.
        try:
            from jugaad_data.nse import bulk_deal, block_deal
            import datetime
            import pandas as pd
            today = datetime.date.today()
            # Try fetching for the last few days if today is weekend
            deals = []
            for d in [today, today - datetime.timedelta(days=1), today - datetime.timedelta(days=2)]:
                try:
                    bd = bulk_deal(d, d)
                    if not bd.empty:
                        for _, row in bd.iterrows():
                            deals.append({
                                "symbol": row["Symbol"],
                                "deal_type": "Bulk",
                                "client_name": row["Client Name"],
                                "buy_sell": row["Buy / Sell"],
                                "quantity": int(row["Quantity Traded"].replace(',','')),
                                "price": float(row["Trade Price / Wght. Avg. Price"].replace(',','')),
                                "date": d.isoformat()
                            })
                    break
                except Exception:
                    pass
            return deals
        except ImportError:
            logger.warning("jugaad-data not available for deals.")
            return []
