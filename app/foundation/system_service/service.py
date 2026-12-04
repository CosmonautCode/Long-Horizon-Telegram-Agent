"""SystemManager facade: health, logs, backups, retention, audit and provider checks."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from app.agent.llm_service.models import ModelState
from app.foundation.system_service.functions import health as system_health
from app.foundation.system_service.functions import logs as system_logs
from app.foundation.system_service.models.deps import SystemDeps

__all__ = ["SystemManager"]


class SystemManager:
    """Orchestrates operations views; stateless."""

    def __init__(self, *, deps: SystemDeps):
        self._deps = deps

    async def health(self) -> dict[str, Any]:
        return await system_health.health(self._deps)

    async def stats(self) -> dict[str, Any]:
        return await self._deps.database.stats()

    def logs(
        self, *, level: str = "INFO", q: str | None = None, after: int = 0, limit: int = 500
    ) -> list[dict[str, Any]]:
        return system_logs.lines(level=level, q=q, after=after, limit=limit)

    async def backups(self) -> list[dict[str, Any]]:
        return await self._deps.database.backups()

    async def backup_now(self) -> Path:
        path = await self._deps.database.backup()
        await self._deps.audit.add("system.backup", target_type="file", target_id=path.name)
        return path

    def backup_path(self, name: str) -> Path | None:
        return self._deps.database.backup_path(name)

    async def retention(
        self,
        *,
        trace_days: int | None,
        ignored_days: int | None,
        message_days: int | None,
        dry_run: bool,
    ) -> dict[str, int]:
        result = await self._deps.database.retention(
            trace_days=trace_days,
            ignored_days=ignored_days,
            message_days=message_days,
            dry_run=dry_run,
        )
        if not dry_run:
            await self._deps.audit.add("system.retention", detail=result)
        return result

    async def audit(
        self, *, limit: int = 100, before_id: int | None = None, action: str | None = None
    ) -> list[dict[str, Any]]:
        return await self._deps.audit.list(limit=limit, before_id=before_id, action=action)

    async def check_provider(self) -> ModelState:
        return await self._deps.llm.check()
