"""
db/models.py – SQLAlchemy ORM models for SQLite storage.
"""
import datetime
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, Float
from sqlalchemy.orm import declarative_base

Base = declarative_base()


class Deal(Base):
    """NSE Bulk / Block deal record."""
    __tablename__ = "deals"

    id = Column(Integer, primary_key=True, index=True)
    symbol = Column(String(50), index=True, nullable=False)
    client_name = Column(String(200), nullable=False)
    deal_type = Column(String(10), nullable=False)          # BULK | BLOCK
    quantity = Column(Integer, default=0)
    price = Column(String(30), default="0.0")
    fetched_at = Column(DateTime, default=datetime.datetime.utcnow)


class Video(Base):
    """YouTube video metadata."""
    __tablename__ = "videos"

    id = Column(Integer, primary_key=True, index=True)
    video_id = Column(String(50), unique=True, index=True, nullable=False)
    channel = Column(String(200))
    title = Column(Text)
    published_at = Column(String(50))
    url = Column(String(500))
    processed_at = Column(DateTime, default=datetime.datetime.utcnow)


class SentimentChunk(Base):
    """Per-sentence sentiment result extracted from a video transcript."""
    __tablename__ = "sentiment_chunks"

    id = Column(Integer, primary_key=True, index=True)
    video_id = Column(String(50), index=True)
    ticker = Column(String(30), index=True)
    sentiment = Column(String(10))          # BULLISH | BEARISH | NEUTRAL
    confidence = Column(Float, default=0.0)
    reasoning = Column(Text)
    chunk_text = Column(Text)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)


class Feedback(Base):
    """Closed-learning-loop feedback records."""
    __tablename__ = "feedback"

    id = Column(Integer, primary_key=True, index=True)
    question_id = Column(String(100), index=True, nullable=False)
    helpful = Column(Boolean, nullable=False)
    comment = Column(Text, default="")
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
