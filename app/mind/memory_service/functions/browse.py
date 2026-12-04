"""Console access to memories: list, semantic search and add (with embedding)."""

from __future__ import annotations

from typing import Any

from app.mind.memory_service.functions import embeddings as memory_embeddings
from app.mind.memory_service.functions import store as memory_store

__all__ = ["add", "list_recent", "search"]


def _public(record, score: float | None = None) -> dict[str, Any]:
    row = record.model_dump(exclude={"embedding"})
    return {**row, "score": score}


def list_recent(limit: int = 200) -> list[dict[str, Any]]:
    return [_public(r) for r in reversed(memory_store.all_memories()[-limit:])]


def search(query: str, limit: int = 20) -> list[dict[str, Any]]:
    """Semantic search. Loads the embedding model on first use (can take seconds)."""
    vector = memory_embeddings.embed(query.strip())
    ranked = memory_embeddings.rank(vector, memory_store.all_memories(), limit)
    return [_public(record, round(score, 4)) for score, record in ranked]


def add(content: str, source: str | None) -> int:
    vector = memory_embeddings.embed(content.strip())
    return memory_store.add(content.strip(), memory_embeddings.to_blob(vector), source)
