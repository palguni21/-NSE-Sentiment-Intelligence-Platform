import logging
from app.agents.base import HermesAgent

logger = logging.getLogger(__name__)

class RecommendationAgent(HermesAgent):
    def __init__(self):
        super().__init__(
            name="RecommendationAgent",
            role="Trading Strategist",
            goal="Generate non-guaranteed trading recommendations based on sentiment, deals, and catalysts."
        )
        
    async def generate_recommendations(self, recent_data: list[dict]) -> list[dict]:
        prompt = f"""Based on the following recent market data (sentiment, deals, catalysts), generate trading ideas.
Data: {recent_data}

Output a JSON array of recommendation objects. Each object must have:
- symbol: str
- direction: "Bullish", "Bearish", or "Watchlist"
- reasoning: str (must cite the creator consensus or deals)
- risk_note: str (standard risk warning)
- sources: list of str (URLs or channels)
- confidence: float
"""
        result = await self.run_json(prompt)
        if isinstance(result, list):
            return result
        elif isinstance(result, dict) and "recommendations" in result:
            return result["recommendations"]
        return []
