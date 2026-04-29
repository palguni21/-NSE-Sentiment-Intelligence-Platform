"""
api/routes/sentiment.py – GET /sentiment and POST /sentiment/run-pipeline endpoints.
Fix 1: recommendation locked to Literal["BUY","SELL","HOLD"]
        status locked to Literal["success","partial","error"]
        Validator enforces >60% threshold on SentimentSummaryResponse.
"""
import logging
from typing import List, Literal, Optional

from fastapi import APIRouter, Depends, Query, HTTPException
from pydantic import BaseModel, model_validator
from sqlalchemy.orm import Session

from crowdwisdom.db.session import get_db
from crowdwisdom.db.models import SentimentChunk
from crowdwisdom.rag.retriever import get_ticker_sentiment_summary
from crowdwisdom.agents.youtube_agent import youtube_agent

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/sentiment", tags=["Sentiment"])


# ──────────────────────────────────────────────────────────────────────────────
# Pydantic schemas
# ──────────────────────────────────────────────────────────────────────────────

class SourceItem(BaseModel):
    channel: str
    timestamp: str
    url: str
    sentiment: str


class SentimentSummaryResponse(BaseModel):
    ticker: str
    bullish_pct: float
    bearish_pct: float
    neutral_pct: float
    # Fix 1: recommendation locked to Literal enum
    recommendation: Literal["BUY", "SELL", "HOLD"]
    total_chunks: int
    sources: List[SourceItem]

    @model_validator(mode="after")
    def enforce_recommendation_threshold(self) -> "SentimentSummaryResponse":
        """
        Fix 1 validator: always recompute recommendation from pct fields
        so the >60% rule is enforced regardless of what caller passed in.
        """
        if self.bullish_pct > 60:
            self.recommendation = "BUY"
        elif self.bearish_pct > 60:
            self.recommendation = "SELL"
        else:
            self.recommendation = "HOLD"
        return self


class PipelineRunResponse(BaseModel):
    # Fix 1: status locked to enum values
    status: Literal["success", "partial", "error"]
    videos_processed: int
    chunks_stored: int
    errors: List[str] = []


# ──────────────────────────────────────────────────────────────────────────────
# Routes
# ──────────────────────────────────────────────────────────────────────────────

@router.get("", response_model=SentimentSummaryResponse, summary="Get sentiment summary for a ticker")
def get_sentiment(
    ticker: str = Query(..., description="NSE ticker symbol e.g. RELIANCE"),
    db: Session = Depends(get_db),
):
    """
    Return aggregated sentiment for a stock ticker derived from YouTube transcripts.
    Trading recommendation: BUY if >60% BULLISH, SELL if >60% BEARISH, else HOLD.
    """
    ticker = ticker.upper().strip()
    summary = get_ticker_sentiment_summary(ticker)

    if not summary:
        # Fall back to SQLite
        chunks = db.query(SentimentChunk).filter(SentimentChunk.ticker == ticker).all()
        if not chunks:
            raise HTTPException(
                status_code=404,
                detail=f"No sentiment data found for ticker '{ticker}'. Run /sentiment/run-pipeline first.",
            )
        counts = {"BULLISH": 0, "BEARISH": 0, "NEUTRAL": 0}
        for c in chunks:
            counts[c.sentiment] = counts.get(c.sentiment, 0) + 1
        total = sum(counts.values()) or 1
        return SentimentSummaryResponse(
            ticker=ticker,
            bullish_pct=round(counts["BULLISH"] / total * 100, 1),
            bearish_pct=round(counts["BEARISH"] / total * 100, 1),
            neutral_pct=round(counts["NEUTRAL"] / total * 100, 1),
            recommendation="HOLD",  # validator will recompute
            total_chunks=total,
            sources=[],
        )

    raw_status = summary.get("recommendation", "HOLD")
    rec: Literal["BUY", "SELL", "HOLD"] = (
        raw_status if raw_status in ("BUY", "SELL", "HOLD") else "HOLD"
    )
    return SentimentSummaryResponse(
        ticker=ticker,
        bullish_pct=summary["bullish_pct"],
        bearish_pct=summary["bearish_pct"],
        neutral_pct=summary["neutral_pct"],
        recommendation=rec,
        total_chunks=summary["total_chunks"],
        sources=[SourceItem(**s) for s in summary["sources"]],
    )


@router.post("/run-pipeline", response_model=PipelineRunResponse, summary="Trigger YouTube sentiment pipeline")
def run_pipeline(db: Session = Depends(get_db)):
    """Manually trigger the full YouTube scrape → sentiment → ingest pipeline."""
    logger.info("Manual YouTube pipeline triggered.")
    result = youtube_agent.run(db)
    raw_status = result.get("status", "error")
    status: Literal["success", "partial", "error"] = (
        raw_status if raw_status in ("success", "partial", "error") else "error"
    )
    return PipelineRunResponse(
        status=status,
        videos_processed=result.get("videos_processed", 0),
        chunks_stored=result.get("chunks_stored", 0),
        errors=result.get("errors", []),
    )
