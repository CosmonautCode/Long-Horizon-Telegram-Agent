"""Per-message sentiment from a local model (no API, no key).

The default model, ``cardiffnlp/twitter-roberta-base-sentiment-latest`` (about
500 MB, downloaded once), is trained on social media text, so it copes with
slang and emoji. Module-level state: the tokenizer and model, loaded on first
use under a lock and released by ``reset()``. ``score`` is the boundary tests patch.
"""

from __future__ import annotations

import asyncio
import logging
import threading

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from app.foundation.common_service import hf_models
from app.mind.relationship_service.errors import SentimentUnavailable

__all__ = ["DEFAULT_MODEL", "configure", "label_of", "reset", "score", "score_or_none"]

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "cardiffnlp/twitter-roberta-base-sentiment-latest"
_MAX_TOKENS = 256
_model_name = DEFAULT_MODEL
_tokenizer = None
_model = None
_lock = threading.Lock()


def configure(model_name: str) -> None:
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
    with _lock:
        if _model is None:
            try:
                _tokenizer = hf_models.from_pretrained(AutoTokenizer.from_pretrained, _model_name)
                _model = hf_models.from_pretrained(
                    AutoModelForSequenceClassification.from_pretrained, _model_name
                )
            except (OSError, ValueError) as err:
                raise SentimentUnavailable(f"cannot load {_model_name}: {err}") from err
            _model.eval()
    return _tokenizer, _model


def label_of(value: float) -> str:
    if value >= 0.25:
        return "positive"
    if value <= -0.25:
        return "negative"
    return "neutral"


def score(text: str) -> float:
    """-1 (negative) to +1 (positive): P(positive) - P(negative). Blocking; run it in a thread."""
    tokenizer, model = _loaded()
    inputs = tokenizer(text, return_tensors="pt", truncation=True, max_length=_MAX_TOKENS)
    with torch.no_grad():
        probs = torch.softmax(model(**inputs).logits[0], dim=-1).tolist()
    labels = {model.config.id2label[i].lower(): p for i, p in enumerate(probs)}
    return round(labels.get("positive", 0.0) - labels.get("negative", 0.0), 4)


async def score_or_none(text: str) -> float | None:
    """``score`` in a thread. ``None`` when the model cannot be loaded."""
    try:
        return await asyncio.to_thread(score, text)
    except SentimentUnavailable as err:
        logger.warning("Sentiment unavailable: %s", err)
        return None
