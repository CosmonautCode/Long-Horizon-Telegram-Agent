"""Sentence embeddings for memory text (local MiniLM by default).

Module-level state: the tokenizer and model, loaded on first use and
released by ``reset()``.
"""

from __future__ import annotations

import numpy as np
import torch
from transformers import AutoModel, AutoTokenizer

from app.foundation.common_service import hf_models
from app.mind.memory_service.models.memory import MemoryRecord

__all__ = ["configure", "embed", "from_blob", "rank", "rank_blobs", "reset", "to_blob"]

_model_name: str = "sentence-transformers/all-MiniLM-L6-v2"
_tokenizer = None
_model = None


def configure(model_name: str) -> None:
    """Choose the embedding model. A loaded model is released if the name changes."""
    global _model_name
    if model_name != _model_name:
        reset()
    _model_name = model_name


def reset() -> None:
    global _tokenizer, _model
    _tokenizer = None
    _model = None


def _loaded():
    global _tokenizer, _model
    if _model is None:
        _tokenizer = hf_models.from_pretrained(AutoTokenizer.from_pretrained, _model_name)
        _model = hf_models.from_pretrained(AutoModel.from_pretrained, _model_name)
        _model.eval()
    return _tokenizer, _model


def embed(text: str) -> np.ndarray:
    """Mean-pooled, L2-normalised float32 vector for ``text``."""
    tokenizer, model = _loaded()
    encoded = tokenizer(text, return_tensors="pt", truncation=True, max_length=256)
    with torch.no_grad():
        output = model(**encoded)
    mask = encoded["attention_mask"].unsqueeze(-1)
    pooled = (output.last_hidden_state * mask).sum(dim=1) / mask.sum(dim=1)
    vector = pooled.squeeze().cpu().numpy().astype(np.float32)
    norm = np.linalg.norm(vector)
    return vector / norm if norm else vector


def to_blob(vector: np.ndarray) -> bytes:
    return np.asarray(vector, dtype=np.float32).tobytes()


def from_blob(blob: bytes) -> np.ndarray:
    return np.frombuffer(blob, dtype=np.float32)


def rank(
    query_vector: np.ndarray, records: list[MemoryRecord], limit: int
) -> list[tuple[float, MemoryRecord]]:
    """Records with a positive cosine score, best first. Wrong-size vectors are skipped."""
    scored: list[tuple[float, MemoryRecord]] = []
    for record in records:
        vector = from_blob(record.embedding)
        if vector.shape != query_vector.shape:
            continue
        score = float(np.dot(query_vector, vector))
        if score > 0:
            scored.append((score, record))
    scored.sort(key=lambda item: item[0], reverse=True)
    return scored[:limit]


def rank_blobs(query: str, items: list[tuple[int, bytes]], limit: int) -> list[tuple[float, int]]:
    """``(score, id)`` of stored vectors similar to ``query``, best first (positive only)."""
    query_vector = embed(query)
    scored = []
    for item_id, blob in items:
        vector = from_blob(blob)
        if vector.shape == query_vector.shape:
            score = float(np.dot(query_vector, vector))
            if score > 0:
                scored.append((score, item_id))
    scored.sort(reverse=True)
    return scored[:limit]
