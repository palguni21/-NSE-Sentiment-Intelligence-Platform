"""
RAG Indexing Service.
Chunks transcripts semantically, embeds them, and stores in FAISS.
Also supports retrieval with metadata filtering.
"""
import os
import json
import logging
import pickle
from typing import Optional
from dataclasses import dataclass, asdict

import numpy as np

from app.config import settings

logger = logging.getLogger(__name__)

VECTOR_STORE_PATH = settings.VECTOR_DB_PATH
INDEX_FILE = os.path.join(VECTOR_STORE_PATH, "faiss.index")
META_FILE = os.path.join(VECTOR_STORE_PATH, "metadata.pkl")


@dataclass
class ChunkMetadata:
    chunk_id: str
    video_id: str
    video_db_id: int
    channel: str
    video_url: str
    title: str
    upload_time: str
    start_time: Optional[float]
    symbols: list[str]
    sentiment: Optional[str]
    conviction_score: float
    catalysts: list[str]
    text: str


class FAISSIndex:
    """FAISS vector index with metadata store."""

    def __init__(self):
        self._index = None
        self._metadata: list[ChunkMetadata] = []
        self._embedder = None
        os.makedirs(VECTOR_STORE_PATH, exist_ok=True)

    def _get_embedder(self):
        if self._embedder is None:
            from sentence_transformers import SentenceTransformer
            self._embedder = SentenceTransformer(settings.EMBEDDING_MODEL)
        return self._embedder

    def _get_faiss(self):
        import faiss
        return faiss

    def embed_texts(self, texts: list[str]) -> np.ndarray:
        """Embed a list of texts and return numpy array."""
        embedder = self._get_embedder()
        embeddings = embedder.encode(texts, batch_size=32, show_progress_bar=False, normalize_embeddings=True)
        return embeddings.astype(np.float32)

    def load(self):
        """Load existing index and metadata from disk."""
        import faiss
        if os.path.exists(INDEX_FILE) and os.path.exists(META_FILE):
            self._index = faiss.read_index(INDEX_FILE)
            with open(META_FILE, "rb") as f:
                self._metadata = pickle.load(f)
            logger.info(f"Loaded FAISS index with {len(self._metadata)} chunks")
        else:
            logger.info("No existing FAISS index found. Will create on first add.")

    def save(self):
        """Persist index and metadata to disk."""
        import faiss
        if self._index is not None:
            faiss.write_index(self._index, INDEX_FILE)
            with open(META_FILE, "wb") as f:
                pickle.dump(self._metadata, f)
            logger.info(f"Saved FAISS index with {len(self._metadata)} chunks")

    def add_chunks(self, chunks: list[ChunkMetadata]):
        """Embed and add chunks to the index."""
        import faiss
        if not chunks:
            return

        texts = [c.text for c in chunks]
        embeddings = self.embed_texts(texts)
        dim = embeddings.shape[1]

        if self._index is None:
            self._index = faiss.IndexFlatIP(dim)  # Inner product (cosine after normalize)

        self._index.add(embeddings)
        self._metadata.extend(chunks)
        logger.info(f"Added {len(chunks)} chunks to index. Total: {len(self._metadata)}")
        self.save()

    def search(self, query: str, top_k: int = 5, symbol_filter: Optional[str] = None) -> list[dict]:
        """
        Semantic search with optional symbol filter.
        Returns list of dicts with chunk metadata and score.
        """
        if self._index is None or len(self._metadata) == 0:
            logger.warning("FAISS index is empty")
            return []

        q_embedding = self.embed_texts([query])
        k = min(top_k * 3, len(self._metadata))  # over-fetch for filtering
        scores, indices = self._index.search(q_embedding, k)

        results = []
        for score, idx in zip(scores[0], indices[0]):
            if idx < 0 or idx >= len(self._metadata):
                continue
            meta = self._metadata[idx]
            if symbol_filter and symbol_filter.upper() not in [s.upper() for s in meta.symbols]:
                continue
            results.append({
                "score": float(score),
                "chunk_id": meta.chunk_id,
                "video_id": meta.video_id,
                "channel": meta.channel,
                "video_url": meta.video_url,
                "title": meta.title,
                "upload_time": meta.upload_time,
                "symbols": meta.symbols,
                "sentiment": meta.sentiment,
                "conviction_score": meta.conviction_score,
                "catalysts": meta.catalysts,
                "text": meta.text,
            })
            if len(results) >= top_k:
                break

        return results

    def chunk_ids(self) -> set[str]:
        """Return all chunk IDs currently in index."""
        return {m.chunk_id for m in self._metadata}


def chunk_transcript(text: str, chunk_size: int = 600, overlap: int = 100) -> list[str]:
    """
    Split transcript text into overlapping chunks by word count.
    Aims for chunk_size words with overlap words of context.
    """
    words = text.split()
    chunks = []
    start = 0
    while start < len(words):
        end = start + chunk_size
        chunk = " ".join(words[start:end])
        chunks.append(chunk)
        start += chunk_size - overlap
    return chunks


# Singleton
faiss_index = FAISSIndex()


def init_index():
    """Load index on app startup."""
    faiss_index.load()
