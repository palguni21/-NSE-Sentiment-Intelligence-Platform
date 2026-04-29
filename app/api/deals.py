from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.database import get_db
from app.agents.deals_agent import BulkBlockDealsAgent
from app.models.deal import DealRecord

router = APIRouter()
deals_agent = BulkBlockDealsAgent()

@router.post("/")
async def refresh_deals(db: AsyncSession = Depends(get_db)):
    deals = await deals_agent.fetch_deals()
    count = 0
    for d in deals:
        record = DealRecord(**d)
        db.add(record)
        count += 1
    
    if count > 0:
        await db.commit()
        
    return {"status": "success", "deals_fetched": count}
