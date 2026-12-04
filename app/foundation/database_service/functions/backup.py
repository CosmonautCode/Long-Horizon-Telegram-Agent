"""Online SQLite backups through the sqlite3 backup API."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

from app.foundation.database_service.errors import DatabaseError
from app.foundation.database_service.functions import connection

__all__ = ["backup_to"]


def backup_to(dest: Path) -> Path:
    """Copy the live database to ``dest`` and return the path."""
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with connection.connect() as source:
        try:
            with closing(sqlite3.connect(str(dest))) as target:
                source.backup(target)
        except sqlite3.Error as err:
            raise DatabaseError(f"backup to {dest} failed: {err}") from err
    return dest
