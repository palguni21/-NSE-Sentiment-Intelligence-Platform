from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.agents.chat_agent import ChatbotAgent
from app.models.chat import ChatHistory

router = APIRouter()
chat_agent = ChatbotAgent()

class ChatRequest(BaseModel):
    query: str

class ChatResponse(BaseModel):
    response_id: str
    answer: str
    sources: list
    confidence_score: float

@router.post("/chat", response_model=ChatResponse)
async def chat_endpoint(request: ChatRequest, db: AsyncSession = Depends(get_db)):
    try:
        result = await chat_agent.answer(request.query)
        
        # Save to DB
        history = ChatHistory(
            query=request.query,
            answer=result.get("answer", ""),
            sources=result.get("sources", []),
            confidence_score=result.get("confidence_score", 0.0)
        )
        db.add(history)
        await db.commit()
        await db.refresh(history)
        
        return ChatResponse(
            response_id=history.response_id,
            answer=history.answer,
            sources=history.sources,
            confidence_score=history.confidence_score
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
