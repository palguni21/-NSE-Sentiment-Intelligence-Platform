"""
agents/deals_agent.py – Agent 1: Bulk & Block Deals fetcher.

Architecture (Hermes tool-calling pattern):
  HermesAgent("deals_agent")
    tool: fetch_bulk_deals   → jugaad-data NSELive → NSE direct HTTPS
    tool: fetch_block_deals  → jugaad-data NSELive → NSE direct HTTPS
    tool: persist_deals      → SQLAlchemy bulk insert into `deals` table

agent.run("fetch_and_store_deals", db=session) drives the full flow.
"""
import logging
import datetime
from typing import Any, Dict, List

import httpx
from sqlalchemy.orm import Session
from tenacity import retry, stop_after_attempt, wait_exponential

from crowdwisdom.db.models import Deal
from crowdwisdom.hermes_core import HermesAgent

logger = logging.getLogger(__name__)

# ──────────────────────────────────────────────────────────────────────────────
# Hermes Agent setup
# ──────────────────────────────────────────────────────────────────────────────

_agent = HermesAgent(
    name="deals_agent",
    system_prompt=(
        "You are an NSE bulk and block deals fetcher agent. "
        "Your responsibility is to retrieve the latest bulk and block deals "
        "from NSE India, normalise the data, and persist it to the database. "
        "Use jugaad-data as primary source; fall back to the NSE public API "
        "over HTTPS if jugaad-data is unavailable."
    ),
)


# ──────────────────────────────────────────────────────────────────────────────
# Tool: fetch_bulk_deals
# ──────────────────────────────────────────────────────────────────────────────

@_agent.tool(
    name="fetch_bulk_deals",
    description="Fetch today's NSE bulk deals via jugaad-data NSELive or HTTPS fallback.",
    input_schema={"type": "object", "properties": {}},
    output_schema={"type": "array", "items": {"type": "object"}},
)
@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
def _fetch_bulk_deals() -> List[Dict[str, Any]]:
    try:
        from jugaad_data.nse import NSELive  # type: ignore
        live = NSELive()
        raw = live.equities_bulk_deals()
        if raw is None:
            return []
        return raw.to_dict(orient="records") if hasattr(raw, "to_dict") else list(raw)
    except Exception as e:
        logger.warning(f"jugaad-data NSELive bulk_deals failed ({e}), trying NSE direct API…")
        return _fetch_nse_direct("bulk")


# ──────────────────────────────────────────────────────────────────────────────
# Tool: fetch_block_deals
# ──────────────────────────────────────────────────────────────────────────────

@_agent.tool(
    name="fetch_block_deals",
    description="Fetch today's NSE block deals via jugaad-data NSELive or HTTPS fallback.",
    input_schema={"type": "object", "properties": {}},
    output_schema={"type": "array", "items": {"type": "object"}},
)
@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
def _fetch_block_deals() -> List[Dict[str, Any]]:
    try:
        from jugaad_data.nse import NSELive  # type: ignore
        live = NSELive()
        raw = live.equities_block_deals()
        if raw is None:
            return []
        return raw.to_dict(orient="records") if hasattr(raw, "to_dict") else list(raw)
    except Exception as e:
        logger.warning(f"jugaad-data NSELive block_deals failed ({e}), trying NSE direct API…")
        return _fetch_nse_direct("block")


# ──────────────────────────────────────────────────────────────────────────────
# Tool: nse_direct_fetch  (shared fallback, not exposed as separate tool)
# ──────────────────────────────────────────────────────────────────────────────

def _fetch_nse_direct(deal_type: str) -> List[Dict[str, Any]]:
    """Direct NSE HTTPS fallback — mimics what NSELive does internally."""
    endpoints = {
        "bulk": "https://www.nseindia.com/api/bulk-deals",
        "block": "https://www.nseindia.com/api/block-deals",
    }
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
        ),
        "Accept": "application/json",
        "Referer": "https://www.nseindia.com/",
        "HTTP-Referer": "https://crowdwisdomtrading.com",
    }
    try:
        with httpx.Client(headers=headers, timeout=15.0, follow_redirects=True) as client:
            client.get("https://www.nseindia.com")   # prime session cookie
            resp = client.get(endpoints[deal_type])
            resp.raise_for_status()
            data = resp.json()
            if isinstance(data, dict):
                return data.get("data", [])
            return data if isinstance(data, list) else []
    except Exception as e:
        logger.error(f"NSE direct API fallback failed for {deal_type}: {e}")
        return []


# ──────────────────────────────────────────────────────────────────────────────
# Tool: normalise_row
# ──────────────────────────────────────────────────────────────────────────────

@_agent.tool(
    name="normalise_row",
    description="Normalise a raw deal row dict into a consistent schema.",
    input_schema={"type": "object"},
    output_schema={
        "type": "object",
        "properties": {
            "symbol": {"type": "string"},
            "client_name": {"type": "string"},
            "deal_type": {"type": "string"},
            "quantity": {"type": "integer"},
            "price": {"type": "string"},
        },
    },
)
def _normalise_row(row: Dict[str, Any], deal_type: str) -> Dict[str, Any]:
    return {
        "symbol": row.get("symbol") or row.get("Symbol") or row.get("SYMBOL") or "UNKNOWN",
        "client_name": (
            row.get("clientName") or row.get("Client Name") or row.get("CLIENT") or "UNKNOWN"
        ),
        "deal_type": deal_type,
        "quantity": int(row.get("quantity") or row.get("Quantity") or row.get("QTY") or 0),
        "price": str(row.get("price") or row.get("Price") or row.get("RATE") or "0.0"),
    }


# ──────────────────────────────────────────────────────────────────────────────
# Tool: persist_deals
# ──────────────────────────────────────────────────────────────────────────────

@_agent.tool(
    name="persist_deals",
    description="Insert normalised deal records into the SQLite deals table.",
    input_schema={"type": "object", "properties": {"rows": {"type": "array"}}},
    output_schema={"type": "integer", "description": "Number of rows inserted"},
)
def _persist_deals(db: Session, rows: List[Dict[str, Any]]) -> int:
    count = 0
    for row in rows:
        db.add(Deal(
            symbol=row["symbol"],
            client_name=row["client_name"],
            deal_type=row["deal_type"],
            quantity=row["quantity"],
            price=row["price"],
        ))
        count += 1
    return count


# ──────────────────────────────────────────────────────────────────────────────
# HermesAgent subclass
# ──────────────────────────────────────────────────────────────────────────────

class DealsAgent(HermesAgent):
    """
    Hermes agent for NSE bulk & block deal ingestion.
    Inherits agent framework; tools are registered above via @_agent.tool.
    """

    def __init__(self) -> None:
        super().__init__(
            name="deals_agent",
            system_prompt=_agent.system_prompt,
        )
        # Copy tools registered on the module-level _agent stub
        self._tools = _agent._tools

    def _execute(self, task: str, **kwargs: Any) -> Dict[str, Any]:
        """
        Main pipeline:
          fetch_bulk_deals → normalise → persist
          fetch_block_deals → normalise → persist
        """
        db: Session = kwargs["db"]
        logger.info("DealsAgent: starting run…")
        stored = 0
        errors: List[str] = []

        for deal_type, tool_name in [("BULK", "fetch_bulk_deals"), ("BLOCK", "fetch_block_deals")]:
            try:
                rows = self.call_tool(tool_name)
                logger.info(f"  {deal_type}: fetched {len(rows)} rows")
                normalised = [self.call_tool("normalise_row", r, deal_type) for r in rows]
                stored += self.call_tool("persist_deals", db, normalised)
            except Exception as e:
                msg = f"{deal_type} fetch/persist error: {e}"
                logger.error(msg)
                errors.append(msg)

        try:
            db.commit()
        except Exception as e:
            db.rollback()
            logger.error(f"DB commit failed: {e}")
            return {"status": "error", "deals_stored": 0, "errors": [str(e)]}

        status = "success" if not errors else ("error" if stored == 0 else "partial")
        logger.info(f"DealsAgent: stored {stored} records (status={status}).")
        self.memory.remember("last_run_result", {"status": status, "deals_stored": stored})
        return {"status": status, "deals_stored": stored, "errors": errors}

    def run(self, db: Session) -> Dict[str, Any]:  # type: ignore[override]
        """Convenience override — accepts db directly instead of **kwargs."""
        return super().run("fetch_and_store_deals", db=db)


deals_agent = DealsAgent()
