import os

import chromadb
from app.embeddings.embedding_model import embedding_model

# Persist the index to disk so it survives service restarts.
CHROMA_PATH = os.getenv("CHROMA_PATH", "./chroma_data")

# Cosine distance (0 = identical, 2 = opposite). Chunks farther than this from the
# question are treated as irrelevant, so off-topic questions are refused before the LLM
# is ever called. Tuned with eval/eval_rag.py.
MAX_DISTANCE = float(os.getenv("RAG_MAX_DISTANCE", "0.75"))

client = chromadb.PersistentClient(path=CHROMA_PATH)
collection = client.get_or_create_collection(
    name="destinations",
    metadata={"hnsw:space": "cosine"},
)


def _embed(text: str) -> list[float]:
    return embedding_model.encode(text, normalize_embeddings=True).tolist()


def add_destination(doc_id: str, text: str, metadata: dict):
    """Insert or update a destination. Idempotent, so re-indexing is safe."""
    collection.upsert(
        ids=[doc_id],
        embeddings=[_embed(text)],
        metadatas=[metadata],
        documents=[text],
    )


def search_destinations(query: str, k: int = 3, max_distance: float | None = None):
    """Top-k chunks for the query, dropping any beyond the relevance cutoff."""
    max_distance = MAX_DISTANCE if max_distance is None else max_distance
    count = collection.count()
    if count == 0:
        return {"documents": [[]], "metadatas": [[]], "distances": [[]]}

    raw = collection.query(query_embeddings=[_embed(query)], n_results=min(k, count))
    keep = [i for i, d in enumerate(raw["distances"][0]) if d <= max_distance]
    return {
        "documents": [[raw["documents"][0][i] for i in keep]],
        "metadatas": [[raw["metadatas"][0][i] for i in keep]],
        "distances": [[raw["distances"][0][i] for i in keep]],
    }


def index_count() -> int:
    return collection.count()
