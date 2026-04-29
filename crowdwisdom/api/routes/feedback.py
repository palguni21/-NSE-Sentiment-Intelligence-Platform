"""
api/routes/feedback.py – POST /feedback endpoint (closed learning loop).
Fix 1: status locked to Literal["success","error"]
Fix 5: action_queued populated with "Chunk scores adjusted. Hermes memory updated."
"""
import logging
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from crowdwisdom.db.session import get_db
from crowdwisdom.agents.feedback_agent import feedback_agent

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/feedback", tags=["Feedback"])


# ──────────────────────────────────────────────────────────────────────────────
# Pydantic schemas
# ──────────────────────────────────────────────────────────────────────────────

class FeedbackRequest(BaseModel):
    question_id: str
    helpful: bool
    comment: str = ""


class FeedbackResponse(BaseModel):
    # Fix 1: status locked to Literal
    status: Literal["success", "error"]
    message: str
    # Fix 5: always populated with human-readable action
    action_queued: str = ""


# ──────────────────────────────────────────────────────────────────────────────
# Routes
# ──────────────────────────────────────────────────────────────────────────────

@router.post("", response_model=FeedbackResponse, summary="Submit feedback on a chat response")
def submit_feedback(request: FeedbackRequest, db: Session = Depends(get_db)):
    """
    Submit feedback for a previous chat answer to improve future retrieval quality.
    • Stores feedback in SQLite
    • Adjusts ChromaDB chunk downvote_count if helpful=False
    • Updates Hermes agent memory for the learning loop
    """
    logger.info(f"Feedback received for question_id={request.question_id}")
    result = feedback_agent.log(
        db=db,
        question_id=request.question_id,
        helpful=request.helpful,
        comment=request.comment,
    )
    raw_status = result.get("status", "error")
    status: Literal["success", "error"] = (
        raw_status if raw_status in ("success", "error") else "error"
    )
    return FeedbackResponse(
        status=status,
        message=result.get("message", ""),
        action_queued=result.get("action_queued", ""),
    )
