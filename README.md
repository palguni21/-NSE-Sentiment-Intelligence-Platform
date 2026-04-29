# CrowdWisdomTrading — NSE Sentiment Intelligence Platform

> **Main project lives in `./crowdwisdom/`** — see [crowdwisdom/README.md](crowdwisdom/README.md) for full documentation.

## Quick start

```bash
cd crowdwisdom
cp .env.example .env
# Fill in OPENROUTER_API_KEY and APIFY_API_TOKEN
pip install -r requirements.txt
uvicorn api.main:app --reload --port 8000
```

Open **http://localhost:8000/docs** for the interactive Swagger UI.

## Project structure

```
crowdwisdom/
├── agents/
│   ├── deals_agent.py      # Agent 1: NSE bulk/block deals
│   ├── youtube_agent.py    # Agent 2: YouTube scraper + sentiment
│   ├── chat_agent.py       # Agent 3: RAG chatbot
│   └── feedback_agent.py   # Agent 4: Closed learning loop
├── api/
│   ├── main.py             # FastAPI app entry point
│   └── routes/
│       ├── chat.py
│       ├── deals.py
│       ├── sentiment.py
│       └── feedback.py
├── rag/
│   ├── ingest.py           # ChromaDB upsert
│   └── retriever.py        # ChromaDB similarity search + downvote filter
├── db/
│   ├── models.py           # SQLAlchemy ORM models
│   └── session.py          # Engine / session / init_db
├── hermes_core.py          # Hermes-style agent framework
├── config.py               # Pydantic-settings config
└── requirements.txt
```

## Agent pipeline

```
deals_agent  →  youtube_agent  →  chat_agent  →  feedback_agent
     ↓               ↓                ↓                ↓
  SQLite          ChromaDB         OpenRouter        SQLite +
  (deals)       (yt_transcripts)   LLM answer       ChromaDB
                                                   downvotes
```
