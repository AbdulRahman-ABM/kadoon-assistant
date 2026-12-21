"""Search the vector index and return chunks with citations."""
from functools import lru_cache

import chromadb

from kadoon_ai.config import (
    CHROMA_DIR,
    COLLECTION_NAME,
    MAX_DISTANCE,
    RELATIVE_MARGIN,
    TOP_K,
)
from kadoon_ai.schemas import RetrievedChunk


@lru_cache(maxsize=1)
def _get_collection():
    """Open the Chroma collection once and reuse it (opening is slow)."""
    client = chromadb.PersistentClient(path=str(CHROMA_DIR))
    return client.get_collection(COLLECTION_NAME)


def retrieve(question: str, sector: str | None = None, k: int = TOP_K) -> list[RetrievedChunk]:
    """Return the k best-matching chunks, closest first.

    sector: "dental" or "beauty" limits the search to that sector's documents.
            None searches everything.
    """
    collection = _get_collection()
    where = {"sector": sector} if sector else None
    result = collection.query(query_texts=[question], n_results=k, where=where)

    # Chroma returns lists of lists (one inner list per query); we sent one query.
    documents = result["documents"][0]
    metadatas = result["metadatas"][0]
    distances = result["distances"][0]

    return [
        RetrievedChunk(
            text=doc,
            source=meta["source"],
            section=meta["section"],
            sector=meta["sector"],
            distance=dist,
        )
        for doc, meta, dist in zip(documents, metadatas, distances)
    ]


def is_confident(chunks: list[RetrievedChunk]) -> bool:
    """True if the best chunk is close enough to trust. False means 'weak evidence'."""
    return bool(chunks) and chunks[0].distance <= MAX_DISTANCE


def select_context(chunks: list[RetrievedChunk]) -> list[RetrievedChunk]:
    """Chunks worth showing to the LLM and citing.

    Empty list = weak evidence (the caller should fall back / escalate).
    Otherwise: the best chunk plus any others that are nearly as close.
    """
    if not is_confident(chunks):
        return []
    limit = min(MAX_DISTANCE, chunks[0].distance + RELATIVE_MARGIN)
    return [chunk for chunk in chunks if chunk.distance <= limit]