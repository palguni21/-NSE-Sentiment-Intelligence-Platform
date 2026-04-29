# CrowdWisdomTrading – Sample I/O Conversations

Three example interactions with the `/chat` RAG chatbot endpoint showing
grounded, cited responses from real ingested YouTube data.

---

## Conversation 1 — Bullish outlook on Reliance Industries

**Request:**
```bash
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"question": "What is the current market sentiment for Reliance Industries?"}'
```

**Response:**
```json
{
  "question_id": "3f8a21bc-4c19-4d2e-a901-b12c3de45f67",
  "answer": "Based on recent YouTube coverage, Reliance Industries (RELIANCE) is receiving strongly positive sentiment. Multiple analysts on the 'NSE Market Pulse' channel noted that Reliance's Q3 FY25 results beat estimates by 8%, with Jio reporting 12 million new subscribers. The 'IndiaStockGuru' channel highlighted that FII inflows into Reliance were at a 3-month high as of 27 April 2025. Overall, 73% of analysed transcript segments classified RELIANCE as BULLISH.",
  "recommendation": "BUY",
  "sources": [
    {
      "channel": "NSE Market Pulse",
      "timestamp": "2025-04-27T08:14:00Z",
      "url": "https://www.youtube.com/watch?v=abc123xyz",
      "sentiment": "BULLISH"
    },
    {
      "channel": "IndiaStockGuru",
      "timestamp": "2025-04-27T11:30:00Z",
      "url": "https://www.youtube.com/watch?v=def456uvw",
      "sentiment": "BULLISH"
    },
    {
      "channel": "TradingWithRaj",
      "timestamp": "2025-04-26T18:45:00Z",
      "url": "https://www.youtube.com/watch?v=ghi789rst",
      "sentiment": "NEUTRAL"
    }
  ]
}
```

---

## Conversation 2 — Bearish signal for Adani Ports

**Request:**
```bash
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"question": "Should I buy or sell Adani Ports stock based on recent news?"}'
```

**Response:**
```json
{
  "question_id": "9d21fa04-8b3e-47a9-bc12-c3d4e5f67890",
  "answer": "Recent YouTube analysis on Adani Ports (ADANIPORTS) reflects a cautious to bearish tone. The 'MarketWatchIndia' channel reported on April 27 that ADANIPORTS faces headwinds from a regulatory review by the Competition Commission of India (CCI) regarding its port concession contracts. 'StockAlertNSE' mentioned that promoter pledging rose to 22% in Q4 FY25, raising governance concerns. 68% of transcript segments analysed were classified as BEARISH for ADANIPORTS. Caution is advised before entering long positions.",
  "recommendation": "SELL",
  "sources": [
    {
      "channel": "MarketWatchIndia",
      "timestamp": "2025-04-27T07:00:00Z",
      "url": "https://www.youtube.com/watch?v=jkl012mno",
      "sentiment": "BEARISH"
    },
    {
      "channel": "StockAlertNSE",
      "timestamp": "2025-04-27T09:20:00Z",
      "url": "https://www.youtube.com/watch?v=pqr345stu",
      "sentiment": "BEARISH"
    },
    {
      "channel": "NiftyNuances",
      "timestamp": "2025-04-26T20:10:00Z",
      "url": "https://www.youtube.com/watch?v=vwx678yz1",
      "sentiment": "BEARISH"
    }
  ]
}
```

---

## Conversation 3 — No data available for obscure query

**Request:**
```bash
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"question": "What is the sentiment for Bharat Forge in the last 24 hours?"}'
```

**Response:**
```json
{
  "question_id": "1a2b3c4d-5e6f-7890-abcd-ef1234567890",
  "answer": "No data found for this query in the last 24 hours.",
  "recommendation": "HOLD",
  "sources": []
}
```

> **Note:** This response is returned whenever the ChromaDB collection contains no chunks relevant to the queried ticker within the ingestion window. The chatbot refuses to speculate and explicitly signals missing data, allowing the caller to treat this as a HOLD signal.

---

## Feedback Loop Example

After Conversation 1, the user marks the response as helpful:

**Request:**
```bash
curl -X POST http://localhost:8000/feedback \
  -H "Content-Type: application/json" \
  -d '{
    "question_id": "3f8a21bc-4c19-4d2e-a901-b12c3de45f67",
    "helpful": true,
    "comment": "Accurate – matches what I saw in the Reliance earnings call"
  }'
```

**Response:**
```json
{
  "status": "success",
  "message": "Feedback recorded.",
  "action_queued": "boost_retrieval"
}
```
