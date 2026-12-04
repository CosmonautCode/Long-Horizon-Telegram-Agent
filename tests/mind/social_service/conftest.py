"""Fixtures for social memory: a memory store with a fake embedding model, and chat helpers."""

import numpy as np
import pytest

from app.foundation.common_service.clock import now_ms
from app.messaging.telegram_service.models import InboundMessage, Sender
from app.mind import memory_service
from app.mind.memory_service.functions import embeddings, store

ALEX = Sender(id=7, username="alex", first_name="Alex")
BOB = Sender(id=8, username="bob", first_name="Bob")
GROUP = -100


def _fake_embed(text: str) -> np.ndarray:
    """Two topics: anything about cats, and everything else."""
    return np.array([1.0, 0.0] if "cat" in text.lower() else [0.0, 1.0], dtype=np.float32)


@pytest.fixture
def memory(tmp_path, monkeypatch):
    memory_service.configure(db_path=tmp_path / "memory.db", embedding_model="fake", top_k=5)
    monkeypatch.setattr(embeddings, "embed", _fake_embed)
    yield memory_service.get_memory_manager()
    store.reset()


def dm(text: str, n: int, sender: Sender = ALEX) -> InboundMessage:
    return InboundMessage(
        update_id=n, chat_id=sender.id, chat_type="private", chat_title=sender.first_name,
        message_id=100 + n, sent_at=now_ms() + n, text=text, model_text=text, sender=sender,
    )  # fmt: skip


def group(
    text: str, n: int, sender: Sender = ALEX, title: str = "Hyena Den", sent_at: int | None = None
) -> InboundMessage:
    return InboundMessage(
        update_id=n, chat_id=GROUP, chat_type="supergroup", chat_title=title, message_id=100 + n,
        sent_at=sent_at or now_ms() + n, text=f"@yeena_bot {text}",
        model_text=f"{sender.first_name}: {text}", sender=sender, mentions_bot=True,
    )  # fmt: skip
