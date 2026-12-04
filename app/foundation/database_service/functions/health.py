"""Database health probe."""

from __future__ import annotations

from app.foundation.database_service.errors import DatabaseError
from app.foundation.database_service.functions import connection
from app.foundation.database_service.models.health import DatabaseHealth

__all__ = ["check"]


def check() -> DatabaseHealth:
    """Return the health of the database. Never raises."""
    try:
        with connection.connect() as conn:
            row = conn.execute("SELECT MAX(version) AS version FROM schema_migrations").fetchone()
    except DatabaseError as err:
        return DatabaseHealth(ok=False, detail=str(err))
    version = row["version"] if row else None
    if version is None:
        return DatabaseHealth(ok=False, detail="no migrations applied")
    return DatabaseHealth(ok=True, schema_version=version)
