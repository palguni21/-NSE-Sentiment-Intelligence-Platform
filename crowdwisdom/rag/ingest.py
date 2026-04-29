"""
rag/ingest.py – ChromaDB-based ingestion with sentence-level chunking.
ChromaDB stores the vectors with sentence-transformer embeddings.
"""
import logging
import os
from typing import List, Dict, Any, Optional

import chromadb
from chromadb.utils import embedding_functions
from crowdwisdom.config import settings

logger = logging.getLogger(__name__)

_client: Optional[chromadb.PersistentClient] = None
_collection = None


def _get_chroma_client():
    global _client, _collection
    if _client is None:
        os.makedirs(settings.CHROMA_DB_DIR, exist_ok=True)
        _client = chromadb.PersistentClient(path=settings.CHROMA_DB_DIR)
        ef = embedding_functions.SentenceTransformerEmbeddingFunction(
            model_name="sentence-transformers/all-MiniLM-L6-v2"
        )
        _collection = _client.get_or_create_collection(
            name="yt_transcripts",
            embedding_function=ef,
            metadata={"hnsw:space": "cosine"},
        )
    return _client, _collection


def _clean_metadata(meta: Dict[str, Any]) -> Dict[str, Any]:
    """
    ChromaDB requires all metadata values to be str, int, float, or bool.
    Coerce any other types to str to prevent upsert failures.
    """
    clean: Dict[str, Any] = {}
    for k, v in meta.items():
        if isinstance(v, (str, int, float, bool)):
            clean[k] = v
        else:
            clean[k] = str(v)
    return clean


def ingest_chunks(chunks: List[Dict[str, Any]]) -> int:
    """
    Ingest a list of chunk dicts into ChromaDB.

    Each chunk dict must have:
        id       – unique str
        text     – the sentence text
        metadata – dict (video_id, channel, timestamp, url, ticker, sentiment, confidence)
    Returns number of documents added.
    """
    if not chunks:
        return 0

    _, collection = _get_chroma_client()
    ids = [c["id"] for c in chunks]
    docs = [c["text"] for c in chunks]
    metas = [_clean_metadata(c["metadata"]) for c in chunks]

    try:
        collection.upsert(ids=ids, documents=docs, metadatas=metas)
        logger.info(f"Ingested {len(chunks)} chunks into ChromaDB.")
        return len(chunks)
    except Exception as e:
        logger.error(f"ChromaDB ingest error: {e}")
        raise
