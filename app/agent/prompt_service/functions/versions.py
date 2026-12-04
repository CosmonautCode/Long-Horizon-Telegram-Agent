"""Create, list and activate persona and sampling versions. Versions are never edited."""

from __future__ import annotations

from app.agent.prompt_service.models.deps import ACTIVE_PERSONA, ACTIVE_SAMPLING, PromptDeps
from app.agent.prompt_service.models.prompt import Persona, Sampling
from app.agent.prompt_service.models.versions import PersonaVersion, SamplingVersion
from app.foundation.database_service.errors import RecordNotFound

__all__ = ["activate", "add_persona", "add_sampling", "list_personas", "list_sampling"]

_POINTERS = {"persona": ACTIVE_PERSONA, "sampling": ACTIVE_SAMPLING}


async def add_persona(
    deps: PromptDeps, persona: Persona, label: str | None, *, make_active: bool = False
) -> PersonaVersion:
    row = await deps.versions.add_persona(name=persona.name, text=persona.text, label=label)
    await deps.audit.add("persona.created", target_type="persona", target_id=row["id"])
    if make_active:
        await activate(deps, "persona", row["id"])
    return PersonaVersion(**row, active=make_active)


async def add_sampling(
    deps: PromptDeps, sampling: Sampling, label: str | None, *, make_active: bool = False
) -> SamplingVersion:
    row = await deps.versions.add_sampling(json=sampling.model_dump_json(), label=label)
    await deps.audit.add("sampling.created", target_type="sampling", target_id=row["id"])
    if make_active:
        await activate(deps, "sampling", row["id"])
    return SamplingVersion(
        id=row["id"],
        label=row["label"],
        sampling=sampling,
        created_at=row["created_at"],
        active=make_active,
    )


async def activate(deps: PromptDeps, kind: str, version_id: int) -> int:
    if await deps.versions.get(kind, version_id) is None:
        raise RecordNotFound(f"{kind} version {version_id} not found")
    previous = await deps.state.get(_POINTERS[kind])
    await deps.state.set(_POINTERS[kind], str(version_id))
    await deps.audit.add(
        f"{kind}.activated", target_type=kind, target_id=version_id, detail={"from": previous}
    )
    return version_id


async def list_personas(deps: PromptDeps) -> list[PersonaVersion]:
    active = await deps.state.get(ACTIVE_PERSONA)
    counts = await deps.versions.turn_counts("persona")
    rows = await deps.versions.list("persona")
    return [
        PersonaVersion(**row, active=str(row["id"]) == active, turns=counts.get(row["id"], 0))
        for row in rows
    ]


async def list_sampling(deps: PromptDeps) -> list[SamplingVersion]:
    active = await deps.state.get(ACTIVE_SAMPLING)
    counts = await deps.versions.turn_counts("sampling")
    return [
        SamplingVersion(
            id=row["id"],
            label=row["label"],
            sampling=Sampling.model_validate_json(row["json"]),
            created_at=row["created_at"],
            active=str(row["id"]) == active,
            turns=counts.get(row["id"], 0),
        )
        for row in await deps.versions.list("sampling")
    ]
