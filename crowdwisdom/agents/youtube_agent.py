"""
agents/youtube_agent.py – Agent 2: YouTube sentiment pipeline.

Architecture (Hermes tool-calling pattern):
  HermesAgent("youtube_agent")
    tool: scrape_youtube       → Apify bernardo/youtube-scraper
    tool: chunk_transcript     → NLTK sent_tokenize
    tool: classify_sentiment   → OpenRouter LLM (mistral-7b / llama-3.1)
    tool: ingest_to_chromadb   → ChromaDB upsert via rag.ingest
    tool: persist_video_meta   → SQLAlchemy insert into `videos` table
    tool: persist_chunk_meta   → SQLAlchemy insert into `sentiment_chunks` table

agent.run("run_youtube_pipeline", db=session) drives the full flow.
"""
import json
import logging
import uuid
from typing import Any, Dict, List, Optional

import httpx
import nltk
from apify_client import ApifyClient
from sqlalchemy.orm import Session
from tenacity import retry, stop_after_attempt, wait_exponential

from crowdwisdom.config import settings
from crowdwisdom.db.models import Video, SentimentChunk
from crowdwisdom.hermes_core import HermesAgent
from crowdwisdom.rag.ingest import ingest_chunks

logger = logging.getLogger(__name__)

# Ensure NLTK punkt tokenizer is available
for _tok in ("tokenizers/punkt", "tokenizers/punkt_tab"):
    try:
        nltk.data.find(_tok)
    except LookupError:
        nltk.download(_tok.split("/")[1], quiet=True)

# ──────────────────────────────────────────────────────────────────────────────
# Hermes Agent setup (module-level stub for tool registration)
# ──────────────────────────────────────────────────────────────────────────────

_agent = HermesAgent(
    name="youtube_agent",
    system_prompt=(
        "You are an NSE YouTube sentiment pipeline agent. "
        "Your job is to scrape YouTube for Indian stock trading content "
        "using Apify, extract transcripts, chunk them into sentences, "
        "classify each chunk's sentiment (BULLISH/BEARISH/NEUTRAL) via an LLM, "
        "store vectors in ChromaDB, and persist metadata to SQLite. "
        "Use OpenRouter as the LLM provider. Never invent data."
    ),
)

# ──────────────────────────────────────────────────────────────────────────────
# Tool: scrape_youtube
# ──────────────────────────────────────────────────────────────────────────────

@_agent.tool(
    name="scrape_youtube",
    description="Call Apify bernardo/youtube-scraper to fetch up to 100 recent NSE videos.",
    input_schema={"type": "object", "properties": {"query": {"type": "string"}, "max_results": {"type": "integer"}}},
    output_schema={"type": "array", "items": {"type": "object"}},
)
@retry(stop=stop_after_attempt(2), wait=wait_exponential(multiplier=2, min=4, max=20))
def _scrape_youtube(apify_client: ApifyClient, query: str, max_results: int) -> List[Dict[str, Any]]:
    run_input = {
        "searchQueries": [query],
        "maxResults": max_results,
        "maxResultsShorts": 0,
        "dateFilter": "today",
        "getSubtitles": True,
        "subtitlesLanguage": "en",
    }
    logger.info(f"[scrape_youtube] Starting Apify actor 'bernardo/youtube-scraper'…")
    run = apify_client.actor("bernardo/youtube-scraper").call(run_input=run_input)
    items = list(apify_client.dataset(run["defaultDatasetId"]).iterate_items())
    logger.info(f"[scrape_youtube] Returned {len(items)} video records.")
    return items


# ──────────────────────────────────────────────────────────────────────────────
# Tool: chunk_transcript
# ──────────────────────────────────────────────────────────────────────────────

@_agent.tool(
    name="chunk_transcript",
    description="Tokenise a transcript string into sentences using NLTK.",
    input_schema={"type": "object", "properties": {"transcript": {"type": "string"}}},
    output_schema={"type": "array", "items": {"type": "string"}},
)
def _chunk_transcript(transcript: str) -> List[str]:
    try:
        sentences = nltk.sent_tokenize(transcript)
        return [s.strip() for s in sentences if len(s.strip()) > 20]
    except Exception as e:
        logger.warning(f"[chunk_transcript] sent_tokenize error: {e} – splitting by period")
        return [s.strip() for s in transcript.split(".") if len(s.strip()) > 20]


# ──────────────────────────────────────────────────────────────────────────────
# Tool: classify_sentiment
# ──────────────────────────────────────────────────────────────────────────────

@_agent.tool(
    name="classify_sentiment",
    description="Call OpenRouter LLM to classify a text chunk as BULLISH/BEARISH/NEUTRAL.",
    input_schema={"type": "object", "properties": {"text": {"type": "string"}}},
    output_schema={
        "type": "object",
        "properties": {
            "ticker": {"type": "string"},
            "sentiment": {"type": "string", "enum": ["BULLISH", "BEARISH", "NEUTRAL"]},
            "confidence": {"type": "number"},
            "reasoning": {"type": "string"},
        },
    },
)
@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=8))
def _classify_sentiment(text: str) -> Dict[str, Any]:
    _neutral = {"ticker": "UNKNOWN", "sentiment": "NEUTRAL", "confidence": 0.0, "reasoning": ""}
    if not settings.OPENROUTER_API_KEY:
        return _neutral

    url = f"{settings.OPENROUTER_BASE_URL}/chat/completions"
    headers = {
        "Authorization": f"Bearer {settings.OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
        "HTTP-Referer": settings.OPENROUTER_REFERER,
        "X-Title": "CrowdWisdomTrading",
    }
    payload = {
        "model": settings.OPENROUTER_MODEL,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are a financial sentiment analyzer. "
                    "Classify this text as BULLISH, BEARISH, or NEUTRAL on any mentioned Indian stock. "
                    "Return ONLY valid JSON with keys: ticker, sentiment, confidence (0-1), reasoning. "
                    'Example: {"ticker": "RELIANCE", "sentiment": "BULLISH", "confidence": 0.85, "reasoning": "…"}'
                ),
            },
            {"role": "user", "content": text[:800]},
        ],
        "temperature": 0.1,
    }

    try:
        with httpx.Client(timeout=30.0) as client:
            resp = client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"]
            content = content.replace("```json", "").replace("```", "").strip()
            return json.loads(content)
    except json.JSONDecodeError as e:
        logger.warning(f"[classify_sentiment] JSON parse error: {e}")
        return _neutral
    except httpx.HTTPStatusError as e:
        logger.error(f"[classify_sentiment] OpenRouter {e.response.status_code}: {e.response.text[:200]}")
        raise


# ──────────────────────────────────────────────────────────────────────────────
# Tool: ingest_to_chromadb
# ──────────────────────────────────────────────────────────────────────────────

@_agent.tool(
    name="ingest_to_chromadb",
    description="Upsert a batch of sentence chunks + metadata into ChromaDB yt_transcripts collection.",
    input_schema={"type": "object", "properties": {"chunks": {"type": "array"}}},
    output_schema={"type": "integer"},
)
def _ingest_to_chromadb(chunks: List[Dict[str, Any]]) -> int:
    return ingest_chunks(chunks)


# ──────────────────────────────────────────────────────────────────────────────
# HermesAgent subclass
# ──────────────────────────────────────────────────────────────────────────────

class YoutubeAgent(HermesAgent):
    """Hermes agent for YouTube transcript scraping + sentiment pipeline."""

    ACTOR_ID = "bernardo/youtube-scraper"
    SEARCH_QUERY = "NSE trading stocks India"
    MAX_VIDEOS = 100

    def __init__(self) -> None:
        super().__init__(name="youtube_agent", system_prompt=_agent.system_prompt)
        self._tools = _agent._tools
        self._apify: Optional[ApifyClient] = (
            ApifyClient(settings.APIFY_API_TOKEN) if settings.APIFY_API_TOKEN else None
        )

    def _execute(self, task: str, **kwargs: Any) -> Dict[str, Any]:
        db: Session = kwargs["db"]
        logger.info("YoutubeAgent: starting pipeline…")
        errors: List[str] = []
        videos_processed = 0
        chunks_stored = 0

        # Step 1 – Scrape
        if not self._apify:
            return {"status": "error", "videos_processed": 0, "chunks_stored": 0,
                    "errors": ["APIFY_API_TOKEN not set."]}
        try:
            items = self.call_tool("scrape_youtube", self._apify, self.SEARCH_QUERY, self.MAX_VIDEOS)
        except Exception as e:
            msg = f"Apify scrape failed: {e}"
            logger.error(msg)
            return {"status": "error", "videos_processed": 0, "chunks_stored": 0, "errors": [msg]}

        for item in items:
            vid_id: str = item.get("id", "") or item.get("videoId", "")
            title: str = item.get("title", "")
            channel: str = item.get("channelName", "") or item.get("channel", "")
            published_at: str = (
                item.get("date", "") or item.get("publishedAt", "") or item.get("uploadDate", "")
            )
            url: str = item.get("url", "") or f"https://www.youtube.com/watch?v={vid_id}"

            if not vid_id:
                continue
            if db.query(Video).filter(Video.video_id == vid_id).first():
                continue

            # Extract transcript
            subtitles = item.get("subtitles") or item.get("text") or ""
            if isinstance(subtitles, list):
                transcript = " ".join(
                    s.get("text", "") if isinstance(s, dict) else str(s) for s in subtitles
                )
            else:
                transcript = str(subtitles)

            if not transcript.strip():
                continue

            # Persist video metadata
            db.add(Video(video_id=vid_id, channel=channel, title=title,
                         published_at=published_at, url=url))

            # Step 2 – Chunk
            sentences: List[str] = self.call_tool("chunk_transcript", transcript)
            chroma_chunks: List[Dict[str, Any]] = []

            for sent in sentences:
                # Step 3 – Classify
                try:
                    s = self.call_tool("classify_sentiment", sent)
                except Exception as e:
                    logger.warning(f"Sentiment classification error: {e}")
                    s = {"ticker": "UNKNOWN", "sentiment": "NEUTRAL", "confidence": 0.0, "reasoning": ""}

                ticker = str(s.get("ticker", "UNKNOWN")).upper()
                sentiment = str(s.get("sentiment", "NEUTRAL")).upper()
                confidence = float(s.get("confidence", 0.0))
                reasoning = str(s.get("reasoning", ""))

                db.add(SentimentChunk(
                    video_id=vid_id, ticker=ticker, sentiment=sentiment,
                    confidence=confidence, reasoning=reasoning, chunk_text=sent,
                ))
                chroma_chunks.append({
                    "id": str(uuid.uuid4()),
                    "text": sent,
                    "metadata": {
                        "video_id": vid_id, "channel": channel, "published_at": published_at,
                        "url": url, "ticker": ticker, "sentiment": sentiment,
                        "confidence": confidence, "downvoted": False, "downvote_count": 0,
                    },
                })

            # Step 4 – Ingest to ChromaDB
            try:
                stored = self.call_tool("ingest_to_chromadb", chroma_chunks)
                chunks_stored += stored
            except Exception as e:
                errors.append(f"ChromaDB ingest failed for {vid_id}: {e}")
                logger.error(f"ChromaDB ingest error: {e}")

            videos_processed += 1

        try:
            db.commit()
        except Exception as e:
            db.rollback()
            logger.error(f"DB commit error: {e}")
            return {"status": "error", "videos_processed": 0, "chunks_stored": 0, "errors": [str(e)]}

        status = "success" if not errors else ("error" if videos_processed == 0 else "partial")
        logger.info(f"YoutubeAgent: processed {videos_processed} videos, {chunks_stored} chunks.")
        self.memory.remember("last_run", {"status": status, "videos": videos_processed})
        return {
            "status": status,
            "videos_processed": videos_processed,
            "chunks_stored": chunks_stored,
            "errors": errors,
        }

    def run(self, db: Session) -> Dict[str, Any]:  # type: ignore[override]
        return super().run("run_youtube_pipeline", db=db)


youtube_agent = YoutubeAgent()
