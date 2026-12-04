from pathlib import Path

import pytest

from app.foundation.database_service.errors import MigrationError
from app.foundation.database_service.functions import connection, migrations


def _write(directory: Path, name: str, sql: str) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / name).write_text(sql, encoding="utf-8")


def test_migration_and_its_record_commit_together(settings, tmp_path):
    connection.configure(settings.DB_PATH)
    sql_dir = tmp_path / "sql"
    _write(sql_dir, "0001_ok.sql", "CREATE TABLE a (id INTEGER);\n")
    _write(sql_dir, "0002_bad.sql", "CREATE TABLE b (id INTEGER);\nINSERT INTO nope VALUES (1);\n")

    with pytest.raises(MigrationError):
        migrations.apply_migrations(backup_dir=settings.BACKUP_DIR, migrations_dir=sql_dir)

    with connection.connect() as conn:
        tables = {r["name"] for r in conn.execute("SELECT name FROM sqlite_master")}
        versions = [r["version"] for r in conn.execute("SELECT version FROM schema_migrations")]
    assert "a" in tables and "b" not in tables
    assert versions == ["0001"]


def test_changed_migration_file_refuses_to_start(settings, tmp_path):
    connection.configure(settings.DB_PATH)
    sql_dir = tmp_path / "sql"
    _write(sql_dir, "0001_ok.sql", "CREATE TABLE a (id INTEGER);\n")
    migrations.apply_migrations(backup_dir=settings.BACKUP_DIR, migrations_dir=sql_dir)
    _write(sql_dir, "0001_ok.sql", "CREATE TABLE a (id INTEGER, x TEXT);\n")

    with pytest.raises(MigrationError, match="changed"):
        migrations.apply_migrations(backup_dir=settings.BACKUP_DIR, migrations_dir=sql_dir)


def test_pending_migration_on_existing_database_takes_backup_first(settings, tmp_path):
    connection.configure(settings.DB_PATH)
    sql_dir = tmp_path / "sql"
    _write(sql_dir, "0001_ok.sql", "CREATE TABLE a (id INTEGER);\n")
    migrations.apply_migrations(backup_dir=settings.BACKUP_DIR, migrations_dir=sql_dir)
    _write(sql_dir, "0002_more.sql", "CREATE TABLE b (id INTEGER);\n")

    applied = migrations.apply_migrations(backup_dir=settings.BACKUP_DIR, migrations_dir=sql_dir)

    assert applied == ["0002"]
    assert len(list(settings.BACKUP_DIR.glob("hyena-pre-0002-*.db"))) == 1


def test_core_schema_applies_on_empty_database(db):
    with connection.connect() as conn:
        tables = {r["name"] for r in conn.execute("SELECT name FROM sqlite_master")}
    assert {"chats", "tg_users", "messages", "turns", "settings"} <= tables
