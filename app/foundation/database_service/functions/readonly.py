"""Run untrusted SELECT statements safely ("ask your data").

Three locks: the connection is opened read-only (``mode=ro``), an authorizer
allows only reads and a short list of safe functions, and a progress handler
stops the query after the time limit.
"""

from __future__ import annotations

import sqlite3
import time
from contextlib import closing
from typing import Any

from app.foundation.database_service.errors import ReadOnlyQueryError
from app.foundation.database_service.functions import connection

__all__ = ["describe_schema", "run_select"]

_ALLOWED = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION}
_SAFE_FUNCTIONS = {
    "count",
    "sum",
    "avg",
    "min",
    "max",
    "total",
    "round",
    "abs",
    "length",
    "lower",
    "upper",
    "substr",
    "coalesce",
    "ifnull",
    "date",
    "datetime",
    "strftime",
    "julianday",
    "cast",
    "json_extract",
    "group_concat",
    "instr",
    "replace",
    "trim",
    "nullif",
    "iif",
    "printf",
}
_HIDDEN_TABLES = ("messages_fts", "schema_migrations", "settings", "app_state", "sqlite_")


def _authorize(action: int, arg1: str | None, arg2: str | None, *_: Any) -> int:
    if action not in _ALLOWED:
        return sqlite3.SQLITE_DENY
    if action == sqlite3.SQLITE_FUNCTION and (arg2 or "").lower() not in _SAFE_FUNCTIONS:
        return sqlite3.SQLITE_DENY
    if action == sqlite3.SQLITE_READ and (arg1 or "").startswith(_HIDDEN_TABLES):
        return sqlite3.SQLITE_DENY
    return sqlite3.SQLITE_OK


def run_select(sql: str, *, limit: int = 200, timeout_s: float = 2.0) -> dict[str, Any]:
    uri = f"file:{connection.get_db_path().as_posix()}?mode=ro"
    deadline = time.monotonic() + timeout_s
    try:
        with closing(sqlite3.connect(uri, uri=True)) as conn:
            conn.set_authorizer(_authorize)
            conn.set_progress_handler(lambda: int(time.monotonic() > deadline), 10_000)
            cursor = conn.execute(sql)
            columns = [c[0] for c in cursor.description or []]
            rows = [list(row) for row in cursor.fetchmany(limit)]
    except sqlite3.Error as err:
        raise ReadOnlyQueryError(f"query refused or failed: {err}") from err
    return {"columns": columns, "rows": rows, "truncated": len(rows) == limit}


def describe_schema() -> str:
    """Tables and columns the model may query, one line per table."""
    with connection.connect() as conn:
        tables = [
            r["name"]
            for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
            if not r["name"].startswith(_HIDDEN_TABLES)
        ]
        lines = []
        for table in sorted(tables):
            columns = [c["name"] for c in conn.execute(f"PRAGMA table_info({table})")]
            lines.append(f"{table}({', '.join(columns)})")
    return "\n".join(lines)
