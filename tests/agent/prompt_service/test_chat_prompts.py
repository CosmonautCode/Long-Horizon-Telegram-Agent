"""Per-chat behaviour: chat prompts, nudges, sampling overrides, preview, versions."""

from pydantic_ai.exceptions import ModelServerError

from app.agent.prompt_service import get_prompt_manager
from app.agent.prompt_service.models import ChatPrompt, Persona, Sampling
from app.foundation.database_service import get_chat_repository, get_turn_repository
from app.messaging.conversation_service import get_conversation_manager
from app.messaging.telegram_service.models import InboundMessage, Sender


def _dm(text="hi", update_id=1):
    return InboundMessage(
        update_id=update_id,
        chat_id=7,
        chat_type="private",
        chat_title="Alex",
        message_id=100 + update_id,
        sent_at=1000 + update_id,
        text=text,
        model_text=text,
        sender=Sender(id=7, first_name="Alex"),
    )


async def _chat():
    await get_chat_repository().upsert(chat_id=7, type="private", title="Alex", seen_at=1)


async def test_append_chat_prompt_follows_persona(seeded, fake_model, fake_bot):
    await _chat()
    await get_prompt_manager().set_chat_prompt(
        7, ChatPrompt(mode="append", text="Talk about {chat_title}.")
    )
    await get_conversation_manager().handle_inbound(_dm())
    instructions = fake_model.calls[0][1].instructions
    assert "spotted hyena" in instructions and "Talk about Alex." in instructions


async def test_replace_mode_chat_prompt_excludes_persona(seeded, fake_model, fake_bot):
    await _chat()
    await get_prompt_manager().set_chat_prompt(7, ChatPrompt(mode="replace", text="Only say OK."))
    await get_conversation_manager().handle_inbound(_dm())
    instructions = fake_model.calls[0][1].instructions
    assert instructions.startswith("Only say OK.") and "spotted hyena" not in instructions


async def test_nudge_is_applied_once_and_kept_after_failed_turn(seeded, fake_model, fake_bot):
    await _chat()
    await get_prompt_manager().set_nudge(7, "Ask about the interview.")
    fake_model.fail_with = ModelServerError(model_name="m", message="500")
    manager = get_conversation_manager()
    await manager.handle_inbound(_dm("hi", 1))
    assert (await get_chat_repository().get(7)).nudge_text == "Ask about the interview."

    fake_model.fail_with = None
    await manager.handle_inbound(_dm("hi again", 2))
    await manager.handle_inbound(_dm("and now", 3))

    assert "Ask about the interview." in fake_model.calls[1][1].instructions
    assert "interview" not in fake_model.calls[2][1].instructions
    assert (await get_chat_repository().get(7)).nudge_text is None


async def test_preview_matches_instructions_sent_to_model(seeded, fake_model, fake_bot):
    await _chat()
    await get_prompt_manager().set_chat_prompt(7, ChatPrompt(mode="append", text="Be brief."))
    manager = get_conversation_manager()
    await manager.handle_inbound(_dm("hi", 1))
    preview = await manager.preview_instructions(7)
    await manager.handle_inbound(_dm("again", 2))
    assert preview["text"] == fake_model.calls[1][1].instructions


async def test_chat_sampling_override_is_used(seeded, fake_model, fake_bot):
    await _chat()
    prompts = get_prompt_manager()
    custom = await prompts.add_sampling(
        Sampling(temperature=0.05, top_p=0.5, max_tokens=64, history_turns=1, enable_thinking=False)
    )
    await prompts.set_chat_sampling(7, custom.id)
    await get_conversation_manager().handle_inbound(_dm())
    assert fake_model.calls[0][1].model_settings["temperature"] == 0.05
    assert (await get_turn_repository().get(1)).sampling_version_id == custom.id


async def test_persona_activation_and_rollback(seeded):
    prompts = get_prompt_manager()
    first = (await prompts.list_personas())[0]
    second = await prompts.add_persona(Persona(name="Y", text="New voice."), activate=True)
    assert (await prompts.active()).persona.text == "New voice."
    await prompts.activate("persona", first.id)
    active = await prompts.active()
    assert active.persona_version_id == first.id and second.id != first.id


async def test_turn_records_prompt_versions(seeded, fake_model, fake_bot):
    await _chat()
    await get_conversation_manager().handle_inbound(_dm())
    turn = await get_turn_repository().get(1)
    assert turn.persona_version_id and turn.sampling_version_id and turn.instructions_text
