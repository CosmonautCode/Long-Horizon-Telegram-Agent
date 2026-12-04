"""Composition root for agent memory."""

from __future__ import annotations

from pathlib import Path

from app.foundation.database_service import get_chat_people_repository
from app.mind.memory_service.functions import embeddings as _embeddings
from app.mind.memory_service.functions import options as _options
from app.mind.memory_service.functions import store as _store
from app.mind.memory_service.service import MemoryManager

__all__ = ["configure", "get_memory_manager"]


def configure(*, db_path: Path, embedding_model: str, top_k: int) -> None:
    """Set the store file, the embedding model and the default search size."""
    _store.configure(db_path)
    _embeddings.configure(embedding_model)
    _options.configure(top_k)


def get_memory_manager() -> MemoryManager:
    return MemoryManager(people=get_chat_people_repository())
