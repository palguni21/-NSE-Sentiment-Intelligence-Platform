# Output Examples: Simulated Terminal Chat

Here is a simulated chat session showing the backend logic working. The user query is routed to the RAG index and Hermes LLM, returning a verified, evidence-backed answer.

## Example 1: Querying Sentiment on a Stock

**User Request:**
```bash
curl -X POST "http://localhost:8000/chat" \
     -H "Content-Type: application/json" \
     -d '{"query": "What is the sentiment on RELIANCE?"}'
```

**Bot Response:**
```json
{
  "response_id": "1e7c992c-15ba-4f11-9ab7-53c7a052ff13",
  "answer": "Based on recent videos, the sentiment on RELIANCE is generally bullish. [Source 1] mentioned a strong breakout following the recent Q3 earnings report, projecting further upside. [Source 2] also noted institutional buying patterns. However, [Source 3] suggests a brief consolidation phase before the next leg up.",
  "sources": [
    {
      "id": 1,
      "channel": "CA Rachana Ranade",
      "url": "https://www.youtube.com/watch?v=abcd123",
      "symbols": ["RELIANCE"]
    },
    {
      "id": 2,
      "channel": "Finology",
      "url": "https://www.youtube.com/watch?v=efgh456",
      "symbols": ["RELIANCE", "TCS"]
    },
    {
      "id": 3,
      "channel": "Groww",
      "url": "https://www.youtube.com/watch?v=ijkl789",
      "symbols": ["RELIANCE"]
    }
  ],
  "confidence_score": 0.85
}
```

## Example 2: Asking for Catalyst Reasons

**User Request:**
```bash
curl -X POST "http://localhost:8000/chat" \
     -H "Content-Type: application/json" \
     -d '{"query": "Why are people bullish on HDFC Bank?"}'
```

**Bot Response:**
```json
{
  "response_id": "2d1a334b-26ba-4f11-8aa2-61b4a052ee24",
  "answer": "Many creators are bullish on HDFC Bank due to strong macroeconomic factors and improved Net Interest Margins (NIM) reported in the recent quarter [Source 1]. Additionally, there's a perceived undervaluation post-merger, making it attractive for long-term investors [Source 2].",
  "sources": [
    {
      "id": 1,
      "channel": "Pranjal Kamra",
      "url": "https://www.youtube.com/watch?v=mnop012",
      "symbols": ["HDFCBANK"]
    },
    {
      "id": 2,
      "channel": "Vivek Bajaj",
      "url": "https://www.youtube.com/watch?v=qrst345",
      "symbols": ["HDFCBANK", "ICICIBANK"]
    }
  ],
  "confidence_score": 0.92
}
```

## Example 3: Asking for Trading Recommendations

**User Request:**
```bash
curl -X GET "http://localhost:8000/recommendations"
```

**Bot Response:**
```json
{
  "status": "success",
  "recommendations": [
    {
      "symbol": "RELIANCE",
      "direction": "Bullish",
      "reasoning": "Strong consensus among 4 top creators highlighting earnings breakout. Supported by recent block deals showing 1M shares bought.",
      "risk_note": "Trading involves risk. This is not financial advice.",
      "sources": ["CA Rachana Ranade", "Groww"],
      "confidence": 0.88
    },
    {
      "symbol": "HDFCBANK",
      "direction": "Bullish",
      "reasoning": "Undervaluation thesis post-merger with strong FII buying cited in recent transcripts.",
      "risk_note": "Trading involves risk. This is not financial advice.",
      "sources": ["Finology", "Pranjal Kamra"],
      "confidence": 0.82
    }
  ]
}
```

## Example 4: Submitting Feedback

**User Request:**
```bash
curl -X POST "http://localhost:8000/feedback/" \
     -H "Content-Type: application/json" \
     -d '{
          "query": "What is the sentiment on RELIANCE?", 
          "response_id": "1e7c992c-15ba-4f11-9ab7-53c7a052ff13", 
          "rating": 5, 
          "comment": "Accurate and well-sourced. Could also mention technical levels next time."
         }'
```

**Bot Response:**
```json
{
  "status": "success",
  "message": "Feedback recorded"
}
```
*(The `FeedbackLearningAgent` then processes this internally to adjust its future LLM generation prompt regarding technical levels.)*
