"""Write the active persona back to the seed file, so it can be tracked in git."""

from __future__ import annotations

import json
from pathlib import Path

from app.agent.prompt_service.functions import active as prompt_active
from app.agent.prompt_service.models.deps import PromptDeps

__all__ = ["export_persona"]


async def export_persona(deps: PromptDeps) -> Path:
    """Overwrite the prompt file named in ``seed/agent.json`` with the active persona text."""
    prompt = await prompt_active.load(deps)
    manifest = Path(deps.seed_dir) / "agent.json"
    data = json.loads(manifest.read_text(encoding="utf-8"))
    target = manifest.parent / data["prompt_file"]
    target.write_text(prompt.persona.text + "\n", encoding="utf-8")
    await deps.audit.add("persona.exported", target_type="file", target_id=target.name)
    return target
