"""
api/routes/chat.py – POST /chat endpoint (RAG chatbot).
Fix 1: recommendation locked to Literal["BUY","SELL","HOLD"]
"""
import logging
import uuid
from typing import List, Literal

from fastapi import APIRouter
from pydantic import BaseModel

from crowdwisdom.agents.chat_agent import chat_agent

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/chat", tags=["Chat"])


# ──────────────────────────────────────────────────────────────────────────────
# Pydantic schemas
# ──────────────────────────────────────────────────────────────────────────────

class ChatRequest(BaseModel):
    question: str


class SourceItem(BaseModel):
    channel: str
    timestamp: str
    url: str
    sentiment: str


class ChatResponse(BaseModel):
    question_id: str
    answer: str
    # Fix 1: recommendation locked to Literal enum
    recommendation: Literal["BUY", "SELL", "HOLD"]
    sources: List[SourceItem]


# ──────────────────────────────────────────────────────────────────────────────
# Routes
# ──────────────────────────────────────────────────────────────────────────────

@router.post("", response_model=ChatResponse, summary="Ask the RAG chatbot a trading question")
def chat(request: ChatRequest):
    """
    Ask a question about Indian stock market sentiment based on ingested YouTube data.
    Returns a grounded answer, trading recommendation (BUY/SELL/HOLD), and cited sources.
    """
    logger.info(f"Chat request: '{request.question}'")
    question_id = str(uuid.uuid4())
    result = chat_agent.answer(request.question)

    raw_rec = result.get("recommendation", "HOLD")
    recommendation: Literal["BUY", "SELL", "HOLD"] = (
        raw_rec if raw_rec in ("BUY", "SELL", "HOLD") else "HOLD"
    )

    sources = [SourceItem(**s) for s in result.get("sources", [])]
    return ChatResponse(
        question_id=question_id,
        answer=result.get("answer", ""),
        recommendation=recommendation,
        sources=sources,
    )
