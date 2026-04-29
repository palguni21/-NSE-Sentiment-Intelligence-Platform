import pytest
from app.agents.transcript_agent import TranscriptAnalysisAgent

@pytest.mark.asyncio
async def test_symbol_extraction():
    # Mock the LLM to return a specific JSON response
    agent = TranscriptAnalysisAgent()
    
    # We will patch the LLM complete_json method for this test
    # but since this is an integration test, we can just mock the result
    
    # Normally we'd use monkeypatch to replace app.utils.llm.llm.complete_json
    class MockLLM:
        async def complete_json(self, prompt, system=None):
            return {
                "symbols": ["RELIANCE", "HDFCBANK"],
                "sentiment": "bullish",
                "conviction_score": 0.8,
                "catalysts": ["earnings", "breakout"]
            }
            
    # Mocking the agent's run_json
    async def mock_run_json(*args, **kwargs):
        return {
            "symbols": ["RELIANCE", "HDFCBANK"],
            "sentiment": "bullish",
            "conviction_score": 0.8,
            "catalysts": ["earnings", "breakout"]
        }
        
    agent.run_json = mock_run_json
    
    result = await agent.analyze_chunk("Reliance is looking great and HDFC Bank has a massive breakout on earnings.")
    
    assert "RELIANCE" in result["symbols"]
    assert "HDFCBANK" in result["symbols"]
    assert result["sentiment"] == "bullish"
    assert result["conviction_score"] == 0.8
    assert "earnings" in result["catalysts"]

@pytest.mark.asyncio
async def test_sentiment_parsing():
    agent = TranscriptAnalysisAgent()
    
    async def mock_run_json(*args, **kwargs):
        return {
            "symbols": ["TCS"],
            "sentiment": "bearish",
            "conviction_score": 0.9,
            "catalysts": ["valuation"]
        }
    
    agent.run_json = mock_run_json
    
    result = await agent.analyze_chunk("TCS is overvalued right now, selling pressure expected.")
    
    assert result["symbols"] == ["TCS"]
    assert result["sentiment"] == "bearish"
    assert result["conviction_score"] == 0.9
