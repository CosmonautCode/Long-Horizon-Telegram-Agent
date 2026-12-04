import pytest
from pydantic import ValidationError

from app.agent.prompt_service import SEED_DIR, get_prompt_manager
from app.agent.prompt_service.errors import InvalidSeed, PromptNotSeeded
from app.agent.prompt_service.functions import seed
from app.agent.prompt_service.models import Persona, Sampling


async def test_first_start_seeds_persona_from_seed_files(db):
    manager = get_prompt_manager()

    assert await manager.ensure_seeded() is True
    active = await manager.active()

    assert active.persona.name == "Yeena"
    assert "spotted hyena" in active.persona.text


async def test_seeding_twice_keeps_operator_changes(db):
    manager = get_prompt_manager()
    await manager.ensure_seeded()
    await manager.update_persona(Persona(name="Custom", text="Be brief."))

    assert await manager.ensure_seeded() is False
    assert (await manager.active()).persona.name == "Custom"


async def test_saved_sampling_is_loaded_after_restart(db):
    await get_prompt_manager().ensure_seeded()
    wanted = Sampling(
        temperature=0.7, top_p=0.5, max_tokens=64, history_turns=2, enable_thinking=False
    )
    await get_prompt_manager().update_sampling(wanted)

    assert (await get_prompt_manager().active()).sampling == wanted


async def test_active_prompt_before_seeding_raises(db):
    with pytest.raises(PromptNotSeeded):
        await get_prompt_manager().active()


def test_sampling_rejects_out_of_range_values():
    with pytest.raises(ValidationError):
        Sampling(temperature=3, top_p=0.5, max_tokens=64, history_turns=2)


def test_missing_seed_prompt_file_raises_invalid_seed(tmp_path):
    (tmp_path / "agent.json").write_text('{"name": "X", "prompt_file": "none.md"}')
    with pytest.raises(InvalidSeed):
        seed.read_seed_persona(tmp_path)


def test_bundled_seed_files_are_valid():
    assert seed.read_seed_persona(SEED_DIR).name == "Yeena"
