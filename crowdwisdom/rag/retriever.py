"""
rag/retriever.py – Query ChromaDB for relevant transcript chunks.

Fix 5: retrieve_chunks now filters out chunks where downvote_count >= 3.
Fix 4: anti-hallucination — returns empty list if collection is empty.
Fix 3 (verify): all LLM calls in agents go through OpenRouter; retriever
                 itself is vector-only (no LLM calls here).
"""
import logging
from typing import Any, Dict, List, Optional

from crowdwisdom.rag.ingest import _get_chroma_client

logger = logging.getLogger(__name__)

DOWNVOTE_THRESHOLD = 3  # Fix 5: filter chunks that have been downvoted this many times


def retrieve_chunks(
    query: str,
    ticker: Optional[str] = None,
    top_k: int = 10,
) -> List[Dict[str, Any]]:
    """
    Query ChromaDB and return the top_k most relevant chunks.
    Optionally filter by ticker in metadata.
    Fix 5: chunks with downvote_count >= DOWNVOTE_THRESHOLD are excluded.
    Returns empty list if collection has no documents.
    """
    _, collection = _get_chroma_client()

    # Guard: if collection is empty, skip the query (ChromaDB raises on empty)
    try:
        count = collection.count()
    except Exception:
        count = 0

    if count == 0:
        logger.info("[retriever] ChromaDB collection is empty — returning []")
        return []

    # Build where filter: exclude heavily downvoted chunks
    where_filter: Optional[Dict[str, Any]] = None
    if ticker:
        where_filter = {
            "$and": [
                {"ticker": {"$eq": ticker.upper()}},
                {"downvote_count": {"$lt": DOWNVOTE_THRESHOLD}},
            ]
        }
    else:
        where_filter = {"downvote_count": {"$lt": DOWNVOTE_THRESHOLD}}

    # Clamp n_results to the number of available documents
    n_results = min(top_k, count)

    try:
        results = collection.query(
            query_texts=[query],
            n_results=n_results,
            where=where_filter,
            include=["documents", "metadatas", "distances"],
        )
        chunks: List[Dict[str, Any]] = []
        docs = results.get("documents", [[]])[0]
        metas = results.get("metadatas", [[]])[0]
        distances = results.get("distances", [[]])[0]

        for doc, meta, dist in zip(docs, metas, distances):
            chunks.append({
                "text": doc,
                "metadata": meta,
                "score": 1 - dist,  # cosine similarity (higher = more relevant)
            })
        return chunks

    except Exception as e:
        # ChromaDB where-filter may fail on an empty collection — return empty safely
        logger.warning(f"ChromaDB query error (may be empty collection): {e}")
        return []


def get_ticker_sentiment_summary(ticker: str) -> Dict[str, Any]:
    """
    Pull all stored (non-downvoted) chunks for a ticker and compute sentiment ratios.
    Returns { bullish_pct, bearish_pct, neutral_pct, recommendation, sources, total_chunks }
    """
    _, collection = _get_chroma_client()

    # Guard: empty collection
    try:
        count = collection.count()
    except Exception:
        count = 0

    if count == 0:
        return {}

    try:
        results = collection.get(
            where={
                "$and": [
                    {"ticker": {"$eq": ticker.upper()}},
                    {"downvote_count": {"$lt": DOWNVOTE_THRESHOLD}},
                ]
            },
            include=["documents", "metadatas"],
        )
    except Exception as e:
        logger.error(f"get_ticker_sentiment_summary error: {e}")
        return {}

    metas = results.get("metadatas", [])
    if not metas:
        return {}

    counts: Dict[str, int] = {"BULLISH": 0, "BEARISH": 0, "NEUTRAL": 0}
    sources: List[Dict[str, Any]] = []
    for m in metas:
        s = m.get("sentiment", "NEUTRAL").upper()
        counts[s] = counts.get(s, 0) + 1
        sources.append({
            "channel": m.get("channel", ""),
            "timestamp": m.get("published_at", ""),
            "url": m.get("url", ""),
            "sentiment": s,
        })

    total = sum(counts.values()) or 1
    bullish_pct = counts["BULLISH"] / total
    bearish_pct = counts["BEARISH"] / total

    # >60% threshold (mirrors Fix 1 validator)
    if bullish_pct > 0.6:
        recommendation = "BUY"
    elif bearish_pct > 0.6:
        recommendation = "SELL"
    else:
        recommendation = "HOLD"

    return {
        "bullish_pct": round(bullish_pct * 100, 1),
        "bearish_pct": round(bearish_pct * 100, 1),
        "neutral_pct": round(counts["NEUTRAL"] / total * 100, 1),
        "recommendation": recommendation,
        "sources": sources,
        "total_chunks": total,
    }
