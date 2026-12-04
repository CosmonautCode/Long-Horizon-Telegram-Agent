"""Tool settings, the tool set the model receives, and recorded tool calls."""

from types import SimpleNamespace

import numpy as np
import pytest

from app.agent.tool_service import get_tool_manager
from app.agent.tool_service.functions import config as tool_config
from app.agent.tool_service.service import ToolNotFound, ToolOptionError
from app.foundation.common_service.models.tools import ToolUpdate
from app.foundation.database_service import get_audit_repository, get_tool_call_repository
from app.messaging.chat_service import get_chat_manager
from app.messaging.conversation_service import get_conversation_manager
from app.messaging.telegram_service.models import InboundMessage, Sender
from app.mind import memory_service
from app.mind.memory_service.functions import embeddings, store
from app.mind.memory_service.functions import options as memory_options
from app.mind.memory_service.functions import tools as memory_tools

ALEX = Sender(id=7, username="alex", first_name="Alex")
NO_REPLY = SimpleNamespace(deps=None)


@pytest.fixture
def memory(tmp_path, monkeypatch):
    memory_service.configure(db_path=tmp_path / "memory.db", embedding_model="fake", top_k=5)
    monkeypatch.setattr(embeddings, "embed", lambda _text: np.array([1.0], dtype=np.float32))
    yield
    store.reset()


def _dm(text, update_id=1):
    return InboundMessage(
        update_id=update_id,
        chat_id=7,
        chat_type="private",
        chat_title="Alex",
        message_id=100 + update_id,
        sent_at=1000 + update_id,
        text=text,
        model_text=text,
        sender=ALEX,
    )


def _offered(fake_model, call=-1):
    _messages, info = fake_model.calls[call]
    return {tool.name: tool.description for tool in info.function_tools}


async def test_reply_that_calls_a_tool_is_recorded_audited_and_inspectable(
    seeded, fake_model, fake_bot, memory
):
    fake_model.tool_calls = [("list_memories", {"limit": 3})]
    await get_conversation_manager().handle_inbound(_dm("what do you remember?"))

    calls = await get_tool_call_repository().recent()
    assert [(c["tool_name"], c["outcome"]) for c in calls] == [("list_memories", "success")]
    assert calls[0]["result_text"] == "No memories found."
    audit = await get_audit_repository().list(action="tool.call")
    assert audit[0]["detail"]["tool"] == "list_memories"
    detail = await get_chat_manager().turn_detail(calls[0]["turn_id"])
    assert [c["tool_name"] for c in detail["tool_calls"]] == ["list_memories"]
    assert fake_bot.sent[-1]["text"] == "hello"


async def test_tool_overview_counts_calls_and_replies(seeded, fake_model, fake_bot, memory):
    fake_model.tool_calls = [("list_memories", {})]
    manager = get_conversation_manager()
    await manager.handle_inbound(_dm("one", 1))
    await manager.handle_inbound(_dm("two", 2))

    overview = await get_tool_manager().overview(days=1)
    used = {t.name: t.calls for t in overview.tools}
    assert used["list_memories"] == 1 and used["save_memory"] == 0
    assert (overview.replies_with_tools, overview.replies) == (1, 2)
    assert sum(overview.series["list_memories"]) == 1


async def test_disabled_tool_and_custom_description_reach_the_next_run(
    seeded, fake_model, fake_bot
):
    tools = get_tool_manager()
    await tools.update("delete_memory", ToolUpdate(enabled=False))
    await tools.update("save_memory", ToolUpdate(description="Save only birthdays."))
    await get_conversation_manager().handle_inbound(_dm("hi"))

    offered = _offered(fake_model)
    assert "delete_memory" not in offered
    assert offered["save_memory"] == "Save only birthdays."


async def test_master_switch_off_sends_no_tools(seeded, fake_model, fake_bot):
    await get_tool_manager().set_enabled(False)
    await get_conversation_manager().handle_inbound(_dm("hi"))
    assert _offered(fake_model) == {}


async def test_unknown_tool_or_out_of_range_option_is_refused(db):
    tools = get_tool_manager()
    with pytest.raises(ToolNotFound):
        await tools.update("rm_rf", ToolUpdate(enabled=False))
    with pytest.raises(ToolOptionError):
        await tools.update("list_memories", ToolUpdate(options={"limit": 0}))
    with pytest.raises(ToolOptionError):
        await tools.update("list_memories", ToolUpdate(options={"nope": 3}))


async def test_saved_settings_are_loaded_again_after_a_restart(db, memory):
    await get_tool_manager().update("list_memories", ToolUpdate(options={"limit": 1}))
    await memory_tools.save_memory(NO_REPLY, "first")
    await memory_tools.save_memory(NO_REPLY, "second")
    tool_config.reset()
    memory_options.reset()
    assert memory_tools.list_memories(NO_REPLY) == "[1] first\n[2] second"

    await get_tool_manager().load()

    assert memory_tools.list_memories(NO_REPLY, limit=50) == "[2] second"
    views = {t.name: t for t in (await get_tool_manager().overview()).tools}
    assert views["list_memories"].options[0].value == 1


async def test_memory_longer_than_the_limit_is_refused(db, memory):
    await get_tool_manager().update("save_memory", ToolUpdate(options={"max_chars": 50}))
    assert (await memory_tools.save_memory(NO_REPLY, "x" * 51)).startswith("Too long")


def _instructions(fake_model, call=-1):
    _messages, info = fake_model.calls[call]
    return info.instructions or ""


async def test_instructions_list_exactly_the_tools_the_run_offers(seeded, fake_model, fake_bot):
    await get_tool_manager().update("weather", ToolUpdate(enabled=False))
    await get_conversation_manager().handle_inbound(_dm("hi"))

    text = _instructions(fake_model)
    assert "Tools you can use." in text
    assert "- save_memory: Save a fact as soon as you learn it," in text
    assert "- weather:" not in text and "- react:" not in text
    preview = (await get_conversation_manager().preview_instructions(7))["text"]
    assert "- save_memory: Save a fact as soon as you learn it" in preview


async def test_no_tools_block_when_tools_are_switched_off(seeded, fake_model, fake_bot):
    await get_tool_manager().set_enabled(False)
    await get_conversation_manager().handle_inbound(_dm("hi"))
    assert "Tools you can use" not in _instructions(fake_model)
