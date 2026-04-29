from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.database import get_db
from app.agents.feedback_agent import FeedbackLearningAgent
from app.models.feedback_model import Feedback

router = APIRouter()
feedback_agent = FeedbackLearningAgent()

class FeedbackRequest(BaseModel):
    query: str
    response_id: str
    rating: int
    comment: str = ""

@router.post("/")
async def submit_feedback(request: FeedbackRequest, db: AsyncSession = Depends(get_db)):
    fb = Feedback(
        response_id=request.response_id,
        query=request.query,
        rating=request.rating,
        comment=request.comment
    )
    db.add(fb)
    await db.commit()
    
    # Send to feedback agent to process
    await feedback_agent.process_feedback(request.model_dump())
    
    return {"status": "success", "message": "Feedback recorded"}
