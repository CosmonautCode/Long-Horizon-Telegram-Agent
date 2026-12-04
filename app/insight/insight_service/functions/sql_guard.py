"""First check on model-written SQL. The read-only connection and authorizer are the real lock."""

from __future__ import annotations

import re

from app.insight.insight_service.errors import UnsafeQuery

__all__ = ["MAX_ROWS", "check_sql", "extract_sql"]

MAX_ROWS = 200
_FORBIDDEN = re.compile(
    r"\b(insert|update|delete|drop|alter|create|replace\s+into|attach|detach|pragma|vacuum|"
    r"reindex|analyze|load_extension|begin|commit|rollback|savepoint)\b",
    re.IGNORECASE,
)
_FENCE = re.compile(r"```(?:sql)?\s*(.*?)```", re.DOTALL | re.IGNORECASE)


def extract_sql(model_output: str) -> str:
    """The SQL from a fenced block, or the whole text."""
    match = _FENCE.search(model_output)
    return (match.group(1) if match else model_output).strip()


def check_sql(sql: str) -> str:
    """Return the statement with a LIMIT, or raise ``UnsafeQuery``."""
    statement = sql.strip().rstrip(";").strip()
    if not statement:
        raise UnsafeQuery("empty query")
    if ";" in statement:
        raise UnsafeQuery("only one statement is allowed")
    if not re.match(r"^(select|with)\b", statement, re.IGNORECASE):
        raise UnsafeQuery("only SELECT queries are allowed")
    if _FORBIDDEN.search(statement):
        raise UnsafeQuery("the query uses a forbidden keyword")
    if not re.search(r"\blimit\s+\d+\s*$", statement, re.IGNORECASE):
        statement = f"{statement}\nLIMIT {MAX_ROWS}"
    return statement
