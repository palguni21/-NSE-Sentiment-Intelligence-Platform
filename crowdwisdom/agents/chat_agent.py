"""
agents/chat_agent.py – Agent 3: RAG chatbot.

Architecture (Hermes tool-calling pattern):
  HermesAgent("chat_agent")
    tool: retrieve_context    → ChromaDB similarity search
    tool: anti_hallucination  → score gate (min_score=0.35, empty guard)
    tool: build_context_str   → format chunks into LLM context
    tool: llm_answer          → OpenRouter LLM (grounded, context-only)
    tool: compute_recommendation → >60% threshold → BUY/SELL/HOLD

agent.run("answer_question", question=...) drives the full flow.
"""
import logging
import httpx
from typing import Any, Dict, List, Literal

from tenacity import retry, stop_after_attempt, wait_exponential

from crowdwisdom.config import settings
from crowdwisdom.hermes_core import HermesAgent
from crowdwisdom.rag.retriever import retrieve_chunks

logger = logging.getLogger(__name__)

NO_DATA_MSG = (
    "No data found for this query in the last 24 hours. "
    "Please run /sentiment/run-pipeline first."
)
MIN_SIMILARITY_SCORE = 0.35   # Fix 4: anti-hallucination gate

# ──────────────────────────────────────────────────────────────────────────────
# Hermes Agent setup
# ──────────────────────────────────────────────────────────────────────────────

_agent = HermesAgent(
    name="chat_agent",
    system_prompt=(
        "You are CrowdWisdom, a financial research assistant. "
        "You answer questions about Indian stock market sentiment "
        "derived exclusively from YouTube video transcripts ingested in the last 24 hours. "
        "You must never invent tickers, channels, or sentiment values. "
        "Always cite sources as '{channel} at {timestamp} ({url})'. "
        "If the provided context does not contain a relevant answer, "
        f"say exactly: \"{NO_DATA_MSG}\""
    ),
)


# ──────────────────────────────────────────────────────────────────────────────
# Tool: retrieve_context
# ──────────────────────────────────────────────────────────────────────────────

@_agent.tool(
    name="retrieve_context",
    description="Query ChromaDB for the top-k most similar transcript chunks to the question.",
    input_schema={"type": "object", "properties": {"question": {"type": "string"}, "top_k": {"type": "integer"}}},
    output_schema={"type": "array"},
)
def _retrieve_context(question: str, top_k: int = 10) -> List[Dict[str, Any]]:
    return retrieve_chunks(question, top_k=top_k)


# ──────────────────────────────────────────────────────────────────────────────
# Tool: anti_hallucination_gate
# ──────────────────────────────────────────────────────────────────────────────

@_agent.tool(
    name="anti_hallucination_gate",
    description=(
        "Check if retrieved chunks are relevant enough (non-empty AND max score >= 0.35). "
        "Returns True if we should proceed to the LLM, False to return NO_DATA_MSG immediately."
    ),
    input_schema={"type": "object", "properties": {"chunks": {"type": "array"}}},
    output_schema={"type": "boolean"},
)
def _anti_hallucination_gate(chunks: List[Dict[str, Any]]) -> bool:
    if not chunks:
        return False
    max_score = max(c.get("score", 0.0) for c in chunks)
    if max_score < MIN_SIMILARITY_SCORE:
        logger.info(
            f"[anti_hallucination_gate] Max similarity {max_score:.3f} < {MIN_SIMILARITY_SCORE} — blocking LLM call."
        )
        return False
    return True


# ──────────────────────────────────────────────────────────────────────────────
# Tool: build_context_str
# ──────────────────────────────────────────────────────────────────────────────

@_agent.tool(
    name="build_context_str",
    description="Format retrieved chunks into a context string for the LLM prompt.",
    input_schema={"type": "object", "properties": {"chunks": {"type": "array"}}},
    output_schema={"type": "object"},
)
def _build_context_str(chunks: List[Dict[str, Any]]) -> Dict[str, Any]:
    context_parts: List[str] = []
    sources: List[Dict[str, Any]] = []
    for chunk in chunks:
        meta = chunk.get("metadata", {})
        channel = meta.get("channel", "Unknown Channel")
        ts = meta.get("published_at", "")
        url = meta.get("url", "")
        sent = meta.get("sentiment", "NEUTRAL")
        context_parts.append(f"[{channel} at {ts} ({url})] [{sent}]: {chunk['text']}")
        sources.append({"channel": channel, "timestamp": ts, "url": url, "sentiment": sent})
    return {"context": "\n\n".join(context_parts), "sources": sources}


# ──────────────────────────────────────────────────────────────────────────────
# Tool: llm_answer
# ──────────────────────────────────────────────────────────────────────────────

@_agent.tool(
    name="llm_answer",
    description="Call OpenRouter LLM with grounded context to generate a cited answer.",
    input_schema={"type": "object", "properties": {"question": {"type": "string"}, "context": {"type": "string"}}},
    output_schema={"type": "string"},
)
@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=8))
def _llm_answer(question: str, context: str) -> str:
    if not settings.OPENROUTER_API_KEY:
        return context[:400] if context else NO_DATA_MSG

    url = f"{settings.OPENROUTER_BASE_URL}/chat/completions"
    headers = {
        "Authorization": f"Bearer {settings.OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
        "HTTP-Referer": settings.OPENROUTER_REFERER,
        "X-Title": "CrowdWisdomTrading",
    }
    system_prompt = (
        "You are CrowdWisdom, a financial research assistant. "
        "Answer ONLY using the provided CONTEXT scraped from YouTube videos. "
        "If the answer is not in the context, say you don't have enough data. "
        "Never invent tickers, channels, or sentiment values. "
        "When citing, use format: '{channel} at {timestamp} ({url})'."
    )

    try:
        with httpx.Client(timeout=45.0) as client:
            resp = client.post(
                url,
                headers=headers,
                json={
                    "model": settings.OPENROUTER_MODEL,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": f"CONTEXT:\n{context}\n\nQUESTION: {question}"[:3000]},
                    ],
                    "temperature": 0.2,
                },
            )
            resp.raise_for_status()
            return resp.json()["choices"][0]["message"]["content"]
    except httpx.HTTPStatusError as e:
        logger.error(f"[llm_answer] OpenRouter {e.response.status_code}: {e.response.text[:200]}")
        raise
    except Exception as e:
        logger.error(f"[llm_answer] LLM call failed: {e}")
        raise


# ──────────────────────────────────────────────────────────────────────────────
# Tool: compute_recommendation
# ──────────────────────────────────────────────────────────────────────────────

@_agent.tool(
    name="compute_recommendation",
    description="Apply >60% sentiment threshold to retrieved chunks to produce BUY/SELL/HOLD.",
    input_schema={"type": "object", "properties": {"chunks": {"type": "array"}}},
    output_schema={"type": "string", "enum": ["BUY", "SELL", "HOLD"]},
)
def _compute_recommendation(chunks: List[Dict[str, Any]]) -> Literal["BUY", "SELL", "HOLD"]:
    counts: Dict[str, int] = {"BULLISH": 0, "BEARISH": 0, "NEUTRAL": 0}
    for chunk in chunks:
        s = chunk.get("metadata", {}).get("sentiment", "NEUTRAL").upper()
        counts[s] = counts.get(s, 0) + 1
    total = sum(counts.values()) or 1
    if counts["BULLISH"] / total > 0.6:
        return "BUY"
    if counts["BEARISH"] / total > 0.6:
        return "SELL"
    return "HOLD"


# ──────────────────────────────────────────────────────────────────────────────
# HermesAgent subclass
# ──────────────────────────────────────────────────────────────────────────────

class ChatAgent(HermesAgent):
    """Hermes agent for grounded RAG chat with anti-hallucination guard."""

    def __init__(self) -> None:
        super().__init__(name="chat_agent", system_prompt=_agent.system_prompt)
        self._tools = _agent._tools

    def _execute(self, task: str, **kwargs: Any) -> Dict[str, Any]:
        question: str = kwargs["question"]
        logger.info(f"ChatAgent._execute: '{question}'")

        # Step 1 – Retrieve
        chunks: List[Dict[str, Any]] = self.call_tool("retrieve_context", question, 10)

        # Step 2 – Anti-hallucination gate (Fix 4)
        should_proceed = self.call_tool("anti_hallucination_gate", chunks)
        if not should_proceed:
            return {"answer": NO_DATA_MSG, "recommendation": "HOLD", "sources": []}

        # Step 3 – Build context
        ctx_result = self.call_tool("build_context_str", chunks)
        context: str = ctx_result["context"]
        sources: List[Dict[str, Any]] = ctx_result["sources"]

        # Step 4 – LLM answer (context-only)
        try:
            answer_text = self.call_tool("llm_answer", question, context)
        except Exception as e:
            logger.error(f"LLM answer generation failed: {e}")
            answer_text = NO_DATA_MSG

        if NO_DATA_MSG in answer_text or "don't have enough data" in answer_text.lower():
            return {"answer": NO_DATA_MSG, "recommendation": "HOLD", "sources": []}

        # Step 5 – Recommendation
        recommendation = self.call_tool("compute_recommendation", chunks)

        self.memory.remember(key=question, value={"recommendation": recommendation})
        return {"answer": answer_text, "recommendation": recommendation, "sources": sources}

    def answer(self, question: str) -> Dict[str, Any]:
        return super().run("answer_question", question=question)


chat_agent = ChatAgent()
