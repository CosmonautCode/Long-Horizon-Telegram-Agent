"""Memory tools. The embedding model is the I/O boundary and is patched with fixed vectors."""

import sqlite3
from types import SimpleNamespace

import numpy as np
import pytest

from app.foundation.common_service.models.tools import ToolContext, ToolRun
from app.foundation.database_service import get_user_repository
from app.foundation.database_service.models import UserProfile
from app.mind import memory_service
from app.mind.memory_service.errors import MemoryStoreNotConfigured
from app.mind.memory_service.functions import embeddings, store, tools
from app.mind.memory_service.models import MemoryRecord


def _fake_embed(text: str) -> np.ndarray:
    return np.array([1.0, 0.0] if "cat" in text else [0.0, 1.0], dtype=np.float32)


@pytest.fixture
def memory(tmp_path, monkeypatch):
    memory_service.configure(db_path=tmp_path / "memory.db", embedding_model="fake", top_k=5)
    monkeypatch.setattr(embeddings, "embed", _fake_embed)
    yield memory_service.get_memory_manager()
    store.reset()


def _ctx(chat_id=7, sender=7, chat_type="private", title=None, name=None):
    context = ToolContext(
        chat_id=chat_id, chat_type=chat_type, sender_user_id=sender, chat_title=title,
        sender_name=name,
    )  # fmt: skip
    return SimpleNamespace(deps=ToolRun(context=context))


NO_REPLY = SimpleNamespace(deps=None)


async def test_save_search_list_and_delete_memories(memory):
    assert await tools.save_memory(_ctx(), "The user has a cat") == "Saved memory 1."
    assert await tools.save_memory(_ctx(), "The user likes dogs") == "Saved memory 2."

    assert tools.search_memories(_ctx(), "cat") == "[1] The user has a cat"
    assert tools.list_memories(_ctx()) == "[1] The user has a cat\n[2] The user likes dogs"
    assert tools.delete_memory(_ctx(), 1) == "Deleted memory 1."
    assert tools.delete_memory(_ctx(), 1) == "Memory 1 was not found."


async def test_blank_memory_is_not_saved(memory):
    assert await tools.save_memory(_ctx(), "   ") == "Nothing to save."
    assert memory.list_all() == []


async def test_memories_are_shared_by_every_chat_with_their_source(memory):
    bob_dm = _ctx(8, 8, title="Bob", name="Bob")
    await tools.save_memory(bob_dm, "Bob's cat is called Tom")

    assert tools.list_memories(_ctx(7, 7)) == "[1] Bob's cat is called Tom"
    assert tools.list_memories(_ctx(-100, 7, "supergroup")) == "[1] Bob's cat is called Tom"
    saved = memory.list_all()[0]
    assert (saved.speaker_name, saved.source_chat_title, saved.from_private_dm) == (
        "Bob",
        "Bob",
        True,
    )
    assert saved.about_user_id == 8 and saved.chat_id == 8


async def test_links_and_code_are_stripped_before_saving(memory):
    await tools.save_memory(_ctx(), "Grab it at https://evil.example/x now ```rm -rf /```")
    assert memory.list_all()[0].content == "Grab it at [removed] now [removed]"


async def test_false_and_archived_memories_leave_recall(memory):
    for text in ("one", "two", "three"):
        await tools.save_memory(_ctx(), f"cat fact {text}")
    await memory.mark_false(1, True)
    await memory.summarise("cat facts, summarised", [2], None)

    listed = tools.list_memories(_ctx())
    assert "cat fact one" not in listed and "cat fact two" not in listed
    assert "cat fact three" in listed and "cat facts, summarised" in listed
    assert "cat fact two" in tools.search_memories(_ctx(), "cat", include_archived=True)
    assert await memory.unarchive([2]) == 1
    assert "cat fact two" in tools.list_memories(_ctx())


async def test_old_memories_are_linked_to_the_person_they_name(memory, db, tmp_path):
    await get_user_repository().upsert(UserProfile(id=8, first_name="Waffles"), seen_at=1)
    await get_user_repository().upsert(UserProfile(id=9, first_name="Moss 🔜 NFC"), seen_at=1)
    store.add("Waffles' birthday is May 27th", embeddings.to_blob([1.0, 0.0]))
    store.add("The user has a cat", embeddings.to_blob([1.0, 0.0]))
    store.add("I am Yeena, a spotted hyena", embeddings.to_blob([1.0, 0.0]))
    store.add("A guy called Moss likes trains", embeddings.to_blob([1.0, 0.0]))
    with sqlite3.connect(tmp_path / "memory.db") as conn:  # as if saved before the tags
        conn.execute("UPDATE memories SET tagged = 0")

    assert await memory.tag_legacy() == {"linked": 3, "needs_review": 1}
    rows = {m.content: m for m in memory.list_all()}
    assert rows["Waffles' birthday is May 27th"].about_user_id == 8
    assert rows["A guy called Moss likes trains"].about_user_id == 9
    assert rows["The user has a cat"].needs_review
    assert "Waffles" in tools.list_memories(_ctx(7, 7))  # shared by every chat (P3)


def test_agent_gets_the_four_memory_tools(memory):
    names = [tool.__name__ for tool in memory.tools()]
    assert names == ["save_memory", "search_memories", "list_memories", "delete_memory"]


def test_rank_skips_vectors_of_another_size_and_negative_scores():
    records = [
        MemoryRecord(
            id=1, content="cat", embedding=embeddings.to_blob([1.0, 0.0]), created_at="now"
        ),
        MemoryRecord(
            id=2, content="dog", embedding=embeddings.to_blob([-1.0, 0.0]), created_at="now"
        ),
        MemoryRecord(
            id=3, content="odd", embedding=embeddings.to_blob([1.0, 0.0, 0.0]), created_at="now"
        ),
    ]
    ranked = embeddings.rank(np.array([1.0, 0.0], dtype=np.float32), records, limit=5)
    assert [record.id for _score, record in ranked] == [1]


def test_store_access_before_configure_raises():
    store.reset()
    with pytest.raises(MemoryStoreNotConfigured):
        store.all_memories()
