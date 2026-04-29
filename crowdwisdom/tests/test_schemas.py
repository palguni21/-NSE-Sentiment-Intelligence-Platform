"""
tests/test_schemas.py – Validates Pydantic schema imports and basic instantiation.
"""
import sys
import os

# Add the crowdwisdom parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_config_imports():
    from crowdwisdom.config import settings
    assert settings is not None
    assert isinstance(settings.DATABASE_URL, str)
    assert isinstance(settings.OPENROUTER_MODEL, str)


def test_db_models_import():
    from crowdwisdom.db.models import Deal, Video, SentimentChunk, Feedback
    assert Deal.__tablename__ == "deals"
    assert Video.__tablename__ == "videos"
    assert SentimentChunk.__tablename__ == "sentiment_chunks"
    assert Feedback.__tablename__ == "feedback"


def test_deal_schema():
    from crowdwisdom.api.routes.deals import DealOut, DealsResponse
    deal = DealOut(
        id=1,
        symbol="RELIANCE",
        client_name="Test Client",
        deal_type="BULK",
        quantity=1000,
        price="2500.00",
    )
    assert deal.symbol == "RELIANCE"
    assert deal.deal_type == "BULK"

    response = DealsResponse(total=1, deals=[deal])
    assert response.total == 1


def test_chat_schema():
    from crowdwisdom.api.routes.chat import ChatRequest, ChatResponse, SourceItem
    req = ChatRequest(question="What is the outlook for HDFC Bank?")
    assert req.question

    source = SourceItem(channel="TestChannel", timestamp="2024-01-01", url="https://yt.be/xxx", sentiment="BULLISH")
    resp = ChatResponse(
        question_id="abc-123",
        answer="HDFC Bank looks bullish.",
        recommendation="BUY",
        sources=[source],
    )
    assert resp.recommendation == "BUY"


def test_feedback_schema():
    from crowdwisdom.api.routes.feedback import FeedbackRequest, FeedbackResponse
    req = FeedbackRequest(question_id="abc-123", helpful=True, comment="Great answer!")
    assert req.helpful is True

    resp = FeedbackResponse(status="success", message="Feedback recorded.", action_queued="boost_retrieval")
    assert resp.status == "success"


def test_sentiment_schema():
    from crowdwisdom.api.routes.sentiment import SentimentSummaryResponse, SourceItem
    resp = SentimentSummaryResponse(
        ticker="RELIANCE",
        bullish_pct=70.0,
        bearish_pct=20.0,
        neutral_pct=10.0,
        recommendation="BUY",
        total_chunks=10,
        sources=[],
    )
    assert resp.recommendation == "BUY"
    assert resp.bullish_pct == 70.0


def test_agents_import():
    from crowdwisdom.agents.deals_agent import DealsAgent
    from crowdwisdom.agents.youtube_agent import YoutubeAgent
    from crowdwisdom.agents.chat_agent import ChatAgent
    from crowdwisdom.agents.feedback_agent import FeedbackAgent
    assert DealsAgent
    assert YoutubeAgent
    assert ChatAgent
    assert FeedbackAgent


def test_rag_imports():
    from crowdwisdom.rag.ingest import ingest_chunks
    from crowdwisdom.rag.retriever import retrieve_chunks, get_ticker_sentiment_summary
    assert callable(ingest_chunks)
    assert callable(retrieve_chunks)
    assert callable(get_ticker_sentiment_summary)
