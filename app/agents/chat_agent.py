import logging
from app.agents.base import HermesAgent
from app.rag.indexer import faiss_index

logger = logging.getLogger(__name__)

class ChatbotAgent(HermesAgent):
    def __init__(self):
        super().__init__(
            name="ChatbotAgent",
            role="Financial QA Bot",
            goal="Answer ONLY using indexed evidence. Cite sources clearly."
        )
        
    async def answer(self, query: str) -> dict:
        # 1. Retrieve evidence
        evidence_chunks = faiss_index.search(query, top_k=5)
        
        if not evidence_chunks:
            return {
                "answer": "No evidence found for your query in the recent data.",
                "sources": [],
                "confidence_score": 0.0
            }
            
        # 2. Format evidence
        context = ""
        sources = []
        for i, chunk in enumerate(evidence_chunks):
            channel = chunk.get("channel", "Unknown Channel")
            url = chunk.get("video_url", "")
            context += f"Source {i+1} [{channel}] ({url}): {chunk['text']}\n\n"
            sources.append({
                "id": i+1,
                "channel": channel,
                "url": url,
                "symbols": chunk.get("symbols", [])
            })
            
        # 3. Ask LLM
        system = """You are a grounded trading chatbot. 
Answer ONLY using the provided evidence. 
Always cite your sources like [Source 1], [Source 2].
If the evidence does not contain the answer, say "No evidence found".
Do not hallucinate. Provide a confidence score (0.0 to 1.0) in your reasoning."""
        
        prompt = f"Query: {query}\n\nEvidence:\n{context}\n\nProvide the answer."
        answer = await self.run(prompt, instructions=system)
        
        return {
            "answer": answer,
            "sources": sources,
            "confidence_score": 0.9 if "No evidence found" not in answer else 0.0
        }
