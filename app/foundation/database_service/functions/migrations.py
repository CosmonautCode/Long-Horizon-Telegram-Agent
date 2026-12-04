"""Forward-only, checksummed, transactional schema migrations.

Each migration file and its ``schema_migrations`` row commit in ONE explicit
transaction. ``executescript`` is not used because it commits on its own.
Statements are split with ``sqlite3.complete_statement`` so triggers and
semicolons inside strings stay intact.
"""

from __future__ import annotations

import hashlib
import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path

from app.foundation.common_service.clock import now_ms
from app.foundation.database_service.errors import DatabaseError, MigrationError
from app.foundation.database_service.functions import backup, connection

__all__ = ["MIGRATIONS_DIR", "apply_migrations", "checksum", "split_statements"]

MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / "migrations" / "sql"
_FILE_NAME = re.compile(r"^(\d{4})_[a-z0-9_]+\.sql$")
_LEDGER_SQL = (
    "CREATE TABLE IF NOT EXISTS schema_migrations ("
    "version TEXT PRIMARY KEY, name TEXT NOT NULL, checksum TEXT NOT NULL, "
    "applied_at INTEGER NOT NULL)"
)


@dataclass(frozen=True)
class _Migration:
    version: str
    name: str
    sql: str
    checksum: str


def checksum(sql: str) -> str:
    """SHA-256 of the SQL with line endings normalised (git may rewrite CRLF)."""
    return hashlib.sha256(sql.replace("\r\n", "\n").encode("utf-8")).hexdigest()


def split_statements(sql: str) -> list[str]:
    """Split a script into complete SQL statements."""
    statements: list[str] = []
    buffer = ""
    for line in sql.splitlines(keepends=True):
        buffer += line
        if sqlite3.complete_statement(buffer):
            statements.append(buffer.strip())
            buffer = ""
    leftover = [ln for ln in buffer.splitlines() if ln.strip() and not ln.strip().startswith("--")]
    if leftover:
        raise MigrationError(f"incomplete SQL statement: {buffer.strip()[:80]}")
    return statements


def _load(migrations_dir: Path) -> list[_Migration]:
    found: list[_Migration] = []
    for path in sorted(migrations_dir.glob("*.sql")):
        match = _FILE_NAME.match(path.name)
        if match is None:
            raise MigrationError(f"bad migration file name: {path.name}")
        sql = path.read_text(encoding="utf-8")
        found.append(_Migration(match.group(1), path.name, sql, checksum(sql)))
    return found


def _applied() -> dict[str, str]:
    with connection.connect() as conn:
        conn.execute(_LEDGER_SQL)
        rows = conn.execute("SELECT version, checksum FROM schema_migrations").fetchall()
    return {row["version"]: row["checksum"] for row in rows}


def _verify(known: list[_Migration], applied: dict[str, str]) -> None:
    by_version = {m.version: m for m in known}
    for version, stored in applied.items():
        migration = by_version.get(version)
        if migration is None:
            raise MigrationError(f"applied migration {version} has no file")
        if migration.checksum != stored:
            raise MigrationError(f"applied migration {migration.name} was changed on disk")


def _apply_one(migration: _Migration) -> None:
    try:
        with connection.write() as conn:
            for statement in split_statements(migration.sql):
                conn.execute(statement)
            conn.execute(
                "INSERT INTO schema_migrations (version, name, checksum, applied_at) "
                "VALUES (?, ?, ?, ?)",
                (migration.version, migration.name, migration.checksum, now_ms()),
            )
    except DatabaseError as err:
        raise MigrationError(f"migration {migration.name} failed: {err}") from err


def apply_migrations(*, backup_dir: Path, migrations_dir: Path | None = None) -> list[str]:
    """Apply pending migrations and return their versions.

    Refuses to run when an applied file changed. Takes a backup first when the
    database already holds applied migrations and new ones are pending.
    """
    known = _load(migrations_dir or MIGRATIONS_DIR)
    applied = _applied()
    _verify(known, applied)
    pending = [m for m in known if m.version not in applied]
    if pending and applied:
        dest = Path(backup_dir) / f"hyena-pre-{pending[0].version}-{now_ms()}.db"
        backup.backup_to(dest)
    for migration in pending:
        _apply_one(migration)
    return [m.version for m in pending]
