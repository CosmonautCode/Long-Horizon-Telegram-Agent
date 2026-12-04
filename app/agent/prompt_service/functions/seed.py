"""First-run seeding: persona version 1 and sampling version 1, plus the active pointers.

The source order is: plan-01 key/value settings (kept operator edits), then the
seed files and env values.
"""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import ValidationError

from app.agent.prompt_service.errors import InvalidSeed
from app.agent.prompt_service.models.deps import ACTIVE_PERSONA, ACTIVE_SAMPLING, PromptDeps
from app.agent.prompt_service.models.prompt import Persona, Sampling

__all__ = ["LEGACY_PERSONA_KEY", "LEGACY_SAMPLING_KEY", "ensure_seeded", "read_seed_persona"]

LEGACY_PERSONA_KEY = "prompt.persona"
LEGACY_SAMPLING_KEY = "prompt.sampling"


def read_seed_persona(seed_dir: Path) -> Persona:
    """Read ``agent.json`` and the prompt file it names."""
    manifest = Path(seed_dir) / "agent.json"
    try:
        data = json.loads(manifest.read_text(encoding="utf-8"))
        text = (manifest.parent / data["prompt_file"]).read_text(encoding="utf-8").strip()
        return Persona(name=data["name"], text=text)
    except (OSError, KeyError, json.JSONDecodeError, ValidationError) as err:
        raise InvalidSeed(f"cannot read seed persona from {manifest}: {err}") from err


async def _seed_persona(deps: PromptDeps) -> None:
    legacy = await deps.legacy_settings.get(LEGACY_PERSONA_KEY)
    persona = Persona.model_validate_json(legacy) if legacy else read_seed_persona(deps.seed_dir)
    row = await deps.versions.add_persona(name=persona.name, text=persona.text, label="seed")
    await deps.state.set(ACTIVE_PERSONA, str(row["id"]))


async def _seed_sampling(deps: PromptDeps) -> None:
    legacy = await deps.legacy_settings.get(LEGACY_SAMPLING_KEY)
    sampling = Sampling.model_validate_json(legacy) if legacy else deps.seed_sampling
    row = await deps.versions.add_sampling(json=sampling.model_dump_json(), label="seed")
    await deps.state.set(ACTIVE_SAMPLING, str(row["id"]))


async def ensure_seeded(deps: PromptDeps) -> bool:
    """Create version 1 for any missing pointer. Returns ``True`` if anything was written."""
    wrote = False
    if await deps.state.get(ACTIVE_PERSONA) is None:
        await _seed_persona(deps)
        wrote = True
    if await deps.state.get(ACTIVE_SAMPLING) is None:
        await _seed_sampling(deps)
        wrote = True
    return wrote
