# CrowdWisdomTrading — NSE Sentiment Intelligence Platform

A production-ready, multi-agent Python backend that scrapes YouTube for Indian stock market commentary, classifies sentiment with an LLM, stores vectors in ChromaDB, and serves a grounded RAG chatbot with trading recommendations via a FastAPI REST API.

---

## Setup

```bash
git clone <repo>
cd crowdwisdom
cp .env.example .env
# Fill in OPENROUTER_API_KEY, APIFY_API_TOKEN in .env
pip install -r requirements.txt
uvicorn api.main:app --reload --port 8000
```

### Environment variables (`.env`)

| Variable | Description |
|---|---|
| `OPENROUTER_API_KEY` | API key from [openrouter.ai](https://openrouter.ai) |
| `OPENROUTER_BASE_URL` | `https://openrouter.ai/api/v1` (default, do not change) |
| `OPENROUTER_MODEL` | `meta-llama/llama-3.1-8b-instruct:free` (free tier) |
| `APIFY_API_TOKEN` | Token from [apify.com](https://apify.com) for YouTube scraping |
| `DATABASE_URL` | `sqlite:///./crowdwisdom.db` (default) |
| `CHROMA_DB_DIR` | `./chroma_db` (ChromaDB persistence directory) |

---

## Architecture

The platform runs a sequential four-agent pipeline, each implemented as a `HermesAgent` subclass with named, schema-validated tools:

**Agent 1 — `deals_agent`** fetches today's NSE bulk and block deals from `jugaad-data` (falling back to the NSE public HTTPS API), normalises the rows, and persists them to SQLite. It runs automatically on every startup and can be re-triggered via `POST /deals/refresh`.

**Agent 2 — `youtube_agent`** calls the Apify `bernardo/youtube-scraper` actor to collect up to 100 recent NSE-related YouTube videos, extracts their transcripts, chunks them sentence-by-sentence with NLTK, classifies each sentence as BULLISH / BEARISH / NEUTRAL using the OpenRouter LLM, then upserts sentence vectors into ChromaDB and persists metadata to SQLite.

**Agent 3 — `chat_agent`** receives a natural-language question, retrieves the most semantically similar transcript chunks from ChromaDB, enforces an anti-hallucination gate (blocks the LLM call if no chunks score ≥ 0.35), passes the surviving chunks as grounded context to the OpenRouter LLM, and returns a cited answer together with a BUY / SELL / HOLD recommendation derived from the >60% sentiment threshold rule.

**Agent 4 — `feedback_agent`** closes the learning loop: it records user feedback (helpful / not helpful) to SQLite, increments the `downvote_count` metadata field on relevant ChromaDB chunks when feedback is negative, updates the in-process Hermes agent memory, and returns a human-readable `action_queued` confirmation string. The retriever filters out chunks whose `downvote_count` reaches 3.

---

## API endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | Health check → `{"status":"ok"}` |
| `GET` | `/docs` | Swagger UI |
| `GET` | `/deals` | List persisted NSE bulk/block deals |
| `POST` | `/deals/refresh` | Trigger fresh NSE deals fetch |
| `GET` | `/sentiment?ticker=RELIANCE` | Get aggregated sentiment for a ticker |
| `POST` | `/sentiment/run-pipeline` | Trigger full YouTube → sentiment → ChromaDB pipeline |
| `POST` | `/chat` | Ask the RAG chatbot a trading question |
| `POST` | `/feedback` | Submit helpful/unhelpful signal for a chat answer |

---

## Running the pipeline

```bash
# Step 1 – Fetch 100 YouTube videos, classify sentiment, store in ChromaDB
POST /sentiment/run-pipeline

# Step 2 – Refresh NSE bulk/block deals from NSE India
POST /deals/refresh

# Step 3 – Ask the chatbot
POST /chat
Content-Type: application/json
{"question": "What is the sentiment on RELIANCE?"}
```

---

## Sample interactions

### Example 1 — Bullish ticker

**Request:**
```json
POST /chat
{"question": "What is the sentiment on RELIANCE?"}
```

**Response:**
```json
{
  "question_id": "a1b2c3d4-...",
  "answer": "Based on recent YouTube commentary, RELIANCE is viewed positively. Zerodha Varsity highlighted strong quarterly results and refinery expansion plans. Sentiment is predominantly BULLISH.",
  "recommendation": "BUY",
  "sources": [
    {
      "channel": "Zerodha Varsity",
      "timestamp": "2024-04-27",
      "url": "https://www.youtube.com/watch?v=abc123",
      "sentiment": "BULLISH"
    }
  ]
}
```

### Example 2 — Reasoning question

**Request:**
```json
POST /chat
{"question": "Why are people bullish on HDFC Bank?"}
```

**Response:**
```json
{
  "question_id": "e5f6g7h8-...",
  "answer": "According to ingested YouTube transcripts, analysts are bullish on HDFC Bank primarily because of its strong loan book growth, improving NIM (Net Interest Margin), and expansion into tier-2 cities. CA Rachana Phadke Ranade noted that HDFC Bank's merger integration with HDFC Ltd is progressing better than expected.",
  "recommendation": "BUY",
  "sources": [
    {
      "channel": "CA Rachana Phadke Ranade",
      "timestamp": "2024-04-26",
      "url": "https://www.youtube.com/watch?v=xyz789",
      "sentiment": "BULLISH"
    }
  ]
}
```

### Example 3 — Sentiment summary via GET

**Request:**
```
GET /sentiment?ticker=INFY
```

**Response:**
```json
{
  "ticker": "INFY",
  "bullish_pct": 45.2,
  "bearish_pct": 32.1,
  "neutral_pct": 22.7,
  "recommendation": "HOLD",
  "total_chunks": 88,
  "sources": [
    {
      "channel": "Pranjal Kamra",
      "timestamp": "2024-04-25",
      "url": "https://www.youtube.com/watch?v=def456",
      "sentiment": "NEUTRAL"
    }
  ]
}
```

---

## Pydantic schema enforcement (Fix 1)

All response models use `Literal` to lock enum fields:

- `ChatResponse.recommendation: Literal["BUY", "SELL", "HOLD"]`
- `SentimentSummaryResponse.recommendation: Literal["BUY", "SELL", "HOLD"]` — plus a `@model_validator` that always recomputes from `bullish_pct`/`bearish_pct` via the >60% rule
- `RefreshResponse.status: Literal["success", "partial", "error"]`
- `PipelineRunResponse.status: Literal["success", "partial", "error"]`
- `FeedbackResponse.status: Literal["success", "error"]`

## LLM provider (Fix 3)

All LLM calls use the OpenRouter API (`https://openrouter.ai/api/v1`) with the `OPENROUTER_API_KEY`, and include the required header:
```
HTTP-Referer: https://crowdwisdomtrading.com
```
No call is ever made to `api.openai.com`.

## Anti-hallucination guard (Fix 4)

Before any LLM call in `chat_agent.py`, ChromaDB is queried. If the result set is empty **or** the maximum similarity score is below `0.35`, the agent returns immediately:
```json
{
  "answer": "No data found for this query in the last 24 hours. Please run /sentiment/run-pipeline first.",
  "recommendation": "HOLD",
  "sources": []
}
```

## Feedback learning loop (Fix 5)

`POST /feedback` with `helpful: false` triggers:
1. SQLite feedback record insert
2. ChromaDB `downvote_count` increment on related chunks
3. Hermes agent memory update
4. Response includes `action_queued: "Chunk scores adjusted. Hermes memory updated."`

Chunks with `downvote_count >= 3` are excluded from all future retrievals.
