# NSE Sentiment Intelligence Platform — Technical Approach

This document outlines the technical architecture and approach used to build the CrowdWisdomTrading platform, a multi-agent system designed to analyze NSE market sentiment.

## 1. Core Philosophy
The platform is built on the **Hermes Multi-Agent Framework**, which emphasizes:
- **Task Specialization**: Breaking down complex workflows into autonomous agents.
- **Schema-Validated Tools**: Ensuring each agent interacts with the system using strictly defined inputs and outputs.
- **Grounded reasoning**: Using Retrieval-Augmented Generation (RAG) to ensure LLM responses are based on actual scraped data, not training data alone.
- **Closed-Loop Feedback**: Continuous improvement via user feedback that directly influences data retrieval rankings.

## 2. Multi-Agent Architecture
The system consists of four primary agents that operate in a coordinated pipeline:

### Agent 1: Deals Agent (`deals_agent.py`)
- **Responsibility**: Tracking institutional activity.
- **Workflow**: Fetches NSE bulk and block deals using `jugaad-data` with a fallback to the NSE direct API.
- **Storage**: Normalizes and stores data in a SQLite database for fast lookups.
- **Trigger**: Runs on startup and can be manually refreshed via the API.

### Agent 2: YouTube Sentiment Agent (`youtube_agent.py`)
- **Responsibility**: Analyzing public sentiment.
- **Workflow**: 
    1. Triggers an Apify actor to scrape recent NSE-related YouTube videos.
    2. Extracts transcripts and metadata.
    3. Chunks transcripts using NLTK sentence tokenization.
    4. Classifies each chunk (BULLISH/BEARISH/NEUTRAL) using an LLM (via OpenRouter).
- **Storage**: Upserts vectors into **ChromaDB** for semantic search and stores metadata in SQLite.

### Agent 3: Chat Agent (`chat_agent.py`)
- **Responsibility**: Interactive Intelligence.
- **Workflow**:
    1. Receives user queries (e.g., "What is the sentiment on RELIANCE?").
    2. Retrieves semantically similar chunks from ChromaDB.
    3. **Anti-Hallucination Guard**: Filters out low-confidence results (score < 0.35).
    4. Aggregates sentiment and generates a grounded response with a recommendation (BUY/SELL/HOLD) based on a >60% sentiment threshold.

### Agent 4: Feedback Agent (`feedback_agent.py`)
- **Responsibility**: System Optimization.
- **Workflow**: 
    1. Collects user feedback on chat responses.
    2. Increments `downvote_count` on the specific data chunks used for the response if feedback is negative.
    3. Updates Hermes memory to avoid repeating low-quality information.
    4. **Filtering**: The retriever automatically ignores any chunk with ≥3 downvotes.

## 3. Technology Stack
- **Backend**: FastAPI (Python 3.9+)
- **Database**: SQLite (SQLAlchemy ORM)
- **Vector Store**: ChromaDB (with Sentence-Transformers embeddings)
- **LLM API**: OpenRouter (meta-llama/llama-3.1-8b-instruct:free)
- **Data Scraping**: Apify (YouTube Scraper), `jugaad-data` (NSE Deals)
- **Validation**: Pydantic v2 (Strict Schema Enforcement)

## 4. Implementation Details
### Sentiment Classification Rule
The recommendation logic is strictly enforced via Pydantic model validators:
- **BUY**: Bullish sentiment > 60%
- **SELL**: Bearish sentiment > 60%
- **HOLD**: Neither exceeds 60%

### Anti-Hallucination Guard
The system implements a strict similarity threshold. If no retrieved chunks meet the 0.35 similarity score, the system refuses to generate a speculative answer, instead prompting the user to refresh the data pipeline.

## 5. How to Run
1. **Environment Setup**:
   ```bash
   pip install -r requirements.txt
   pip install -r crowdwisdom/requirements.txt
   ```
2. **Configuration**: Ensure `.env` contains valid `OPENROUTER_API_KEY` and `APIFY_API_TOKEN`.
3. **Start Server**:
   ```bash
   $env:PYTHONPATH="."
   python -m uvicorn crowdwisdom.api.main:app --port 8000
   ```
4. **Access UI**: Visit `http://localhost:8000/docs` for the interactive Swagger documentation.
