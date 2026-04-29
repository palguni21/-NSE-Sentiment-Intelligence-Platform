import logging
from app.agents.base import HermesAgent
from app.rag.indexer import faiss_index, chunk_transcript, ChunkMetadata
import uuid

logger = logging.getLogger(__name__)

class RAGIndexAgent(HermesAgent):
    def __init__(self):
        super().__init__(
            name="RAGIndexAgent",
            role="Knowledge Engineer",
            goal="Chunk transcripts, embed documents, and build searchable index."
        )
        
    async def index_video(self, video_id: int, transcript: str, metadata: dict) -> list[dict]:
        """Intelligently chunks and indexes the transcript, returning the generated chunks."""
        # chunk text
        chunks = chunk_transcript(transcript)
        results = []
        for i, text in enumerate(chunks):
            results.append({
                "video_id": video_id,
                "chunk_index": i,
                "text": text,
                **metadata
            })
        return results
        
    async def build_index(self, chunks: list[dict]):
        # convert dicts to ChunkMetadata
        meta_chunks = []
        for c in chunks:
            meta = ChunkMetadata(
                chunk_id=str(uuid.uuid4()),
                video_id=str(c.get("video_id")),
                video_db_id=c.get("video_id"),
                channel=c.get("channel", ""),
                video_url=c.get("url", ""),
                title=c.get("title", ""),
                upload_time=c.get("upload_time", ""),
                start_time=None,
                symbols=c.get("symbols", []),
                sentiment=c.get("sentiment", "neutral"),
                conviction_score=c.get("conviction_score", 0.0),
                catalysts=c.get("catalysts", []),
                text=c.get("text", "")
            )
            meta_chunks.append(meta)
        
        faiss_index.add_chunks(meta_chunks)
