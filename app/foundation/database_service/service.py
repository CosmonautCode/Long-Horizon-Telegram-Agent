"""DatabaseManager facade: lifecycle, health and backups of ``hyena.db``."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from app.foundation.common_service.clock import now_ms
from app.foundation.database_service.errors import (
    DatabaseError,
    DatabaseNotConfigured,
    MigrationError,
    ReadOnlyQueryError,
    RecordNotFound,
)
from app.foundation.database_service.functions import backup as db_backup
from app.foundation.database_service.functions import connection as db_connection
from app.foundation.database_service.functions import health as db_health
from app.foundation.database_service.functions import legacy_import as db_legacy_import
from app.foundation.database_service.functions import maintenance as db_maintenance
from app.foundation.database_service.functions import migrations as db_migrations
from app.foundation.database_service.functions import readonly as db_readonly
from app.foundation.database_service.models import DatabaseHealth

__all__ = [
    "DatabaseError",
    "DatabaseManager",
    "DatabaseNotConfigured",
    "MigrationError",
    "ReadOnlyQueryError",
    "RecordNotFound",
]


class DatabaseManager:
    """Orchestrates database start-up, health and backups; stateless."""

    def __init__(self, *, backup_dir: Path):
        self._backup_dir = backup_dir

    async def start(self) -> list[str]:
        """Apply pending migrations. Returns the applied versions."""
        return await db_connection.run_sync(
            db_migrations.apply_migrations, backup_dir=self._backup_dir
        )

    async def stop(self) -> None:
        await db_connection.run_sync(db_connection.checkpoint)

    async def health(self) -> DatabaseHealth:
        return await db_connection.run_sync(db_health.check)

    async def backup(self) -> Path:
        dest = self._backup_dir / f"hyena-{now_ms()}.db"
        return await db_connection.run_sync(db_backup.backup_to, dest)

    async def import_legacy(self, source: Path) -> dict[str, int]:
        """Copy chats and messages from the first attempt's ``admin.db``."""
        return await db_connection.run_sync(db_legacy_import.import_admin_db, source)

    async def stats(self) -> dict[str, Any]:
        return await db_connection.run_sync(db_maintenance.stats)

    async def backups(self) -> list[dict[str, Any]]:
        return await db_connection.run_sync(db_maintenance.list_backups, self._backup_dir)

    def backup_path(self, name: str) -> Path | None:
        """The backup file called ``name``, or ``None``. Rejects names with a path in them."""
        candidate = self._backup_dir / name
        if Path(name).name != name or not candidate.is_file():
            return None
        return candidate

    async def retention(
        self,
        *,
        trace_days: int | None,
        ignored_days: int | None,
        message_days: int | None,
        dry_run: bool,
    ) -> dict[str, int]:
        return await db_connection.run_sync(
            db_maintenance.retention,
            now=now_ms(),
            trace_days=trace_days,
            ignored_days=ignored_days,
            message_days=message_days,
            dry_run=dry_run,
        )

    async def run_select(self, sql: str, *, limit: int = 200) -> dict[str, Any]:
        """Run an untrusted SELECT on a read-only, authorizer-guarded connection."""
        return await db_connection.run_sync(db_readonly.run_select, sql, limit=limit)

    async def describe_schema(self) -> str:
        return await db_connection.run_sync(db_readonly.describe_schema)
