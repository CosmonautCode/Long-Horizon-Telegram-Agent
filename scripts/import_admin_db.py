"""Copy chats and messages from app/data/admin.db into app/data/hyena.db.

Usage: uv run python -m scripts.import_admin_db [path/to/admin.db]
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

from app.config import get_settings
from app.foundation import database_service

__all__ = ["main"]


async def _run(source: Path) -> dict[str, int]:
    settings = get_settings()
    database_service.configure(settings.DB_PATH)
    manager = database_service.get_database_manager()
    await manager.start()
    return await manager.import_legacy(source)


def main() -> None:
    settings = get_settings()
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else settings.LEGACY_ADMIN_DB_PATH
    if not source.exists():
        raise SystemExit(f"No legacy database at {source}")
    counts = asyncio.run(_run(source))
    print(
        f"Imported {counts['chats']} chats and {counts['messages']} messages "
        f"({counts['skipped']} skipped) from {source}"
    )


if __name__ == "__main__":
    main()
