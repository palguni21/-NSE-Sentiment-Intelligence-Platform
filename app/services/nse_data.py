"""
NSE market data fetcher.
Primary: jugaad-data
Fallback: nsepy
Also fetches Bulk/Block deals from NSE website.
"""
import logging
import asyncio
from datetime import date, timedelta
from typing import Optional
import httpx

from app.config import settings

logger = logging.getLogger(__name__)

NSE_BULK_DEALS_URL = "https://www.nseindia.com/api/bulk-deals?from_date={}&to_date={}"
NSE_BLOCK_DEALS_URL = "https://www.nseindia.com/api/block-deals?from_date={}&to_date={}"

NSE_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "application/json",
    "Referer": "https://www.nseindia.com",
}


async def fetch_nse_deals_http(deal_type: str = "bulk", days: int = 1) -> list[dict]:
    """
    Fetch bulk/block deals from NSE API directly.
    """
    today = date.today()
    from_date = (today - timedelta(days=days)).strftime("%d-%m-%Y")
    to_date = today.strftime("%d-%m-%Y")

    url = NSE_BULK_DEALS_URL if deal_type == "bulk" else NSE_BLOCK_DEALS_URL
    url = url.format(from_date, to_date)

    async with httpx.AsyncClient(timeout=30.0) as client:
        # NSE requires a session cookie – first hit the main page
        try:
            await client.get("https://www.nseindia.com", headers=NSE_HEADERS)
        except Exception:
            pass

        try:
            resp = await client.get(url, headers=NSE_HEADERS)
            resp.raise_for_status()
            data = resp.json()
            deals = data if isinstance(data, list) else data.get("data", [])
            logger.info(f"Fetched {len(deals)} {deal_type} deals from NSE")
            return deals
        except Exception as e:
            logger.warning(f"NSE {deal_type} deals HTTP fetch failed: {e}")
            return []


def fetch_stock_price_jugaad(symbol: str) -> Optional[dict]:
    """
    Fetch latest stock price using jugaad-data (sync wrapper).
    """
    try:
        from jugaad_data.nse import NSELive
        nse = NSELive()
        q = nse.stock_quote(symbol)
        price_data = q.get("priceInfo", {})
        return {
            "symbol": symbol,
            "last_price": price_data.get("lastPrice"),
            "change_percent": price_data.get("pChange"),
            "volume": q.get("securityWiseDP", {}).get("quantityTraded"),
            "52w_high": price_data.get("weekHighLow", {}).get("max"),
            "52w_low": price_data.get("weekHighLow", {}).get("min"),
        }
    except Exception as e:
        logger.warning(f"jugaad-data failed for {symbol}: {e}")
        return None


def fetch_stock_price_nsepy(symbol: str) -> Optional[dict]:
    """
    Fetch latest stock price using nsepy (sync fallback).
    """
    try:
        from nsepy import get_history
        today = date.today()
        df = get_history(symbol=symbol, start=today - timedelta(days=5), end=today)
        if df.empty:
            return None
        last = df.iloc[-1]
        return {
            "symbol": symbol,
            "last_price": float(last["Close"]),
            "change_percent": float((last["Close"] - last["Open"]) / last["Open"] * 100),
            "volume": int(last["Volume"]),
            "52w_high": None,
            "52w_low": None,
        }
    except Exception as e:
        logger.warning(f"nsepy fallback failed for {symbol}: {e}")
        return None


async def get_stock_price(symbol: str) -> Optional[dict]:
    """
    Get stock price: try jugaad-data first, fall back to nsepy.
    """
    loop = asyncio.get_event_loop()
    result = await loop.run_in_executor(None, fetch_stock_price_jugaad, symbol)
    if result:
        return result
    result = await loop.run_in_executor(None, fetch_stock_price_nsepy, symbol)
    return result


def normalize_deal(raw: dict, deal_type: str) -> dict:
    """
    Normalize NSE deal response to our DealRecord schema.
    """
    # NSE API field names for bulk deals
    return {
        "deal_type": deal_type,
        "symbol": raw.get("symbol") or raw.get("Symbol", ""),
        "company_name": raw.get("name") or raw.get("companyName", ""),
        "client_name": raw.get("clientName") or raw.get("name2", ""),
        "deal_date": raw.get("date") or raw.get("dealDate", ""),
        "quantity": float(raw.get("quantity") or raw.get("qty") or 0),
        "trade_price": float(raw.get("avgprice") or raw.get("price") or 0),
        "deal_value": float(raw.get("value") or 0),
        "buy_sell": raw.get("buySell") or raw.get("type", ""),
        "exchange": raw.get("exchange", "NSE"),
        "raw_data": raw,
    }
