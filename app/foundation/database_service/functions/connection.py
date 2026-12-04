"""SQLite connections for ``hyena.db``.

One short-lived connection per operation. Connections run in autocommit mode
(``isolation_level=None``) so every transaction is explicit: ``write()`` opens
``BEGIN IMMEDIATE`` and commits or rolls back as one unit.
"""

from __future__ import annotations

import asyncio
import sqlite3
from collections.abc import Callable, Iterator
from contextlib import closing, contextmanager
from pathlib import Path
from typing import Any, TypeVar

from app.foundation.database_service.errors import DatabaseError, DatabaseNotConfigured

__all__ = ["checkpoint", "configure", "connect", "get_db_path", "reset", "run_sync", "write"]

T = TypeVar("T")

BUSY_TIMEOUT_MS = 5000

_db_path: Path | None = None


def configure(db_path: Path) -> None:
    """Set the database file. Creates the parent directory."""
    global _db_path
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    _db_path = db_path


def reset() -> None:
    """Forget the configured path (tests and shutdown)."""
    global _db_path
    _db_path = None


def get_db_path() -> Path:
    if _db_path is None:
        raise DatabaseNotConfigured("database_service.configure(db_path) was not called")
    return _db_path


def _open(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(path), timeout=BUSY_TIMEOUT_MS / 1000, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute(f"PRAGMA busy_timeout={BUSY_TIMEOUT_MS}")
    return conn


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    """Yield an autocommit connection. sqlite errors become ``DatabaseError``."""
    path = get_db_path()
    try:
        with closing(_open(path)) as conn:
            yield conn
    except sqlite3.Error as err:
        raise DatabaseError(f"{err} ({path.name})") from err


@contextmanager
def write() -> Iterator[sqlite3.Connection]:
    """Yield a connection inside one ``BEGIN IMMEDIATE`` transaction."""
    with connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        try:
            yield conn
        except BaseException:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
        conn.execute("COMMIT")


def checkpoint() -> None:
    """Fold the WAL file back into the main database file."""
    with connect() as conn:
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")


async def run_sync(fn: Callable[..., T], *args: Any, **kwargs: Any) -> T:
    """Run blocking database work off the event loop."""
    return await asyncio.to_thread(fn, *args, **kwargs)
