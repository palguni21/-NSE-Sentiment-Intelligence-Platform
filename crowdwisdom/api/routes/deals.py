"""
api/routes/deals.py – GET /deals and POST /deals/refresh endpoints.
Fix 1: status field locked to Literal["success", "partial", "error"]
"""
import logging
from typing import List, Literal, Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from crowdwisdom.db.session import get_db
from crowdwisdom.db.models import Deal
from crowdwisdom.agents.deals_agent import deals_agent

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/deals", tags=["Deals"])


# ──────────────────────────────────────────────────────────────────────────────
# Pydantic schemas
# ──────────────────────────────────────────────────────────────────────────────

class DealOut(BaseModel):
    id: int
    symbol: str
    client_name: str
    deal_type: str
    quantity: int
    price: str

    model_config = {"from_attributes": True}


class DealsResponse(BaseModel):
    total: int
    deals: List[DealOut]


class RefreshResponse(BaseModel):
    # Fix 1: status locked to enum values
    status: Literal["success", "partial", "error"]
    deals_stored: int
    errors: List[str] = []


# ──────────────────────────────────────────────────────────────────────────────
# Routes
# ──────────────────────────────────────────────────────────────────────────────

@router.get("", response_model=DealsResponse, summary="List NSE bulk & block deals")
def list_deals(
    deal_type: Optional[str] = Query(None, description="Filter by BULK or BLOCK"),
    symbol: Optional[str] = Query(None, description="Filter by stock symbol"),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    """Return persisted bulk / block deal records, optionally filtered."""
    q = db.query(Deal)
    if deal_type:
        q = q.filter(Deal.deal_type == deal_type.upper())
    if symbol:
        q = q.filter(Deal.symbol == symbol.upper())
    q = q.order_by(Deal.fetched_at.desc()).limit(limit)
    deals = q.all()
    return DealsResponse(total=len(deals), deals=deals)


@router.post("/refresh", response_model=RefreshResponse, summary="Manually trigger deals refresh")
def refresh_deals(db: Session = Depends(get_db)):
    """Trigger a fresh pull from NSE bulk/block deals API."""
    logger.info("Manual deals refresh triggered.")
    result = deals_agent.run(db)
    raw_status = result.get("status", "error")
    # Coerce any unexpected value to "error" for Literal safety
    status: Literal["success", "partial", "error"] = (
        raw_status if raw_status in ("success", "partial", "error") else "error"
    )
    return RefreshResponse(
        status=status,
        deals_stored=result.get("deals_stored", 0),
        errors=result.get("errors", []),
    )
