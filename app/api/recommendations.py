from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.db.database import get_db
from app.agents.recommendation_agent import RecommendationAgent
from app.models.sentiment import SentimentRecord
from app.models.deal import DealRecord
from app.models.recommendation import Recommendation

router = APIRouter()
rec_agent = RecommendationAgent()

@router.get("/")
async def get_recommendations(db: AsyncSession = Depends(get_db)):
    # Gather recent data (last 50 sentiment records, last 20 deals)
    stmt_sent = select(SentimentRecord).order_by(SentimentRecord.created_at.desc()).limit(20)
    res_sent = await db.execute(stmt_sent)
    sentiments = [s.symbol + " is " + s.sentiment for s in res_sent.scalars().all()]
    
    stmt_deal = select(DealRecord).order_by(DealRecord.date.desc()).limit(10)
    res_deal = await db.execute(stmt_deal)
    deals = [f"{d.deal_type} deal on {d.symbol}: {d.quantity} shares" for d in res_deal.scalars().all()]
    
    recent_data = {"sentiments": sentiments, "deals": deals}
    recs = await rec_agent.generate_recommendations(recent_data)
    
    # Store recommendations
    for r in recs:
        db_rec = Recommendation(
            symbol=r.get("symbol", ""),
            direction=r.get("direction", "Watchlist"),
            reasoning=r.get("reasoning", ""),
            risk_note=r.get("risk_note", ""),
            sources=r.get("sources", []),
            confidence=r.get("confidence", 0.0)
        )
        db.add(db_rec)
    await db.commit()
    
    return {"status": "success", "recommendations": recs}
