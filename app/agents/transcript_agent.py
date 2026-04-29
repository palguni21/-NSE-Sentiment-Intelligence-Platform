import logging
import json
from app.agents.base import HermesAgent

logger = logging.getLogger(__name__)

class TranscriptAnalysisAgent(HermesAgent):
    def __init__(self):
        super().__init__(
            name="TranscriptAnalysisAgent",
            role="Financial Sentiment Analyst",
            goal="Detect NSE stocks, extract sentiment, score conviction, and detect catalysts."
        )
        
    async def analyze_chunk(self, chunk_text: str) -> dict:
        prompt = f"""Analyze the following transcript chunk from a financial YouTube video.
Chunk: "{chunk_text}"

Extract the following information:
1. symbols: list of NSE stock symbols mentioned (e.g. ["RELIANCE", "HDFCBANK"]).
2. sentiment: the overall sentiment regarding these stocks. Options: "bullish", "bearish", "neutral", "mixed".
3. conviction_score: float from 0.0 to 1.0 representing how strongly the creator feels about their thesis.
4. catalysts: list of mentioned catalysts (e.g., ["earnings", "breakout", "valuation", "macro", "FII/DII flow", "momentum", "results", "sector rotation"]).

Return JSON exactly matching this structure:
{{
  "symbols": [],
  "sentiment": "neutral",
  "conviction_score": 0.0,
  "catalysts": []
}}"""
        
        result = await self.run_json(prompt)
        # Ensure fallback types
        return {
            "symbols": result.get("symbols", []),
            "sentiment": result.get("sentiment", "neutral"),
            "conviction_score": float(result.get("conviction_score", 0.0)),
            "catalysts": result.get("catalysts", [])
        }
