"""Real SQLite admission, foreign keys, migration atomicity and reopen tests."""
import sqlite3

import pytest

from mendtrace.storage.database import Database, StorageError
from mendtrace.storage.migrations import (
    BASE_SCHEMA,
    EVIDENCE_SCHEMA,
    INDEX_SCHEMA,
    MEMORY_SCHEMA,
    MODEL_SCHEMA,
    PROFILE_SCHEMA,
    RESOURCE_SCHEMA,
    VERIFICATION_SCHEMA,
    checksum,
)


@pytest.mark.parametrize('version,tables', [(1, 9), (2, 12), (3, 14), (4, 15), (5, 16), (6, 18), (7, 22), (8, 24)])
def test_real_file_reopens_with_foreign_keys_and_version(tmp_path, monkeypatch, version, tables):
    from mendtrace.storage import database
    from mendtrace.storage.migrations import MIGRATIONS

    path = tmp_path / "tasks.sqlite"
    with monkeypatch.context() as context:
        context.setattr(database, 'MIGRATIONS', MIGRATIONS[:version])
        Database(path)
        with Database(path).transaction() as connection:
            assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 1
            assert connection.execute("PRAGMA user_version").fetchone()[0] == version
            assert connection.execute("SELECT checksum FROM schema_migrations WHERE version=1").fetchone()[0] == checksum(BASE_SCHEMA)
            assert len(connection.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()) == tables


def test_failure_rolls_back_and_connection_is_reusable(tmp_path):
    db = Database(tmp_path / "tasks.sqlite")
    with pytest.raises(RuntimeError, match="failure"), db.transaction() as connection:
        connection.execute("INSERT INTO repositories VALUES (?,?,?)", ("repo", "identity", "[]"))
        raise RuntimeError("injected failure")
    with db.transaction() as connection:
        assert connection.execute("SELECT COUNT(*) FROM repositories").fetchone()[0] == 0
    with pytest.raises(StorageError), db.transaction() as connection:
        connection.execute("INSERT INTO session_links VALUES (?,?)", ("missing", "session"))


@pytest.mark.parametrize("tamper", ["future", "checksum", "schema", "unversioned"])
def test_incompatible_database_is_preserved_and_refused(tmp_path, tamper):
    path = tmp_path / "tasks.sqlite"
    if tamper != "unversioned":
        Database(path)
    with sqlite3.connect(path) as connection:
        if tamper == "future":
            connection.execute("PRAGMA user_version=99")
        elif tamper == "checksum":
            connection.execute("UPDATE schema_migrations SET checksum='wrong'")
        elif tamper == "schema":
            connection.execute("ALTER TABLE repositories ADD COLUMN unexpected TEXT")
        else:
            connection.execute("CREATE TABLE user_data (value TEXT)")
            connection.execute("INSERT INTO user_data VALUES ('preserve')")
    before = path.read_bytes()
    with pytest.raises(StorageError):
        Database(path)
    assert path.read_bytes() == before


def test_failed_migration_rolls_back_ddl_and_version(tmp_path, monkeypatch):
    from mendtrace.storage import database

    path = tmp_path / "tasks.sqlite"
    broken = ((1, (*BASE_SCHEMA, "INVALID SQL")),)
    with monkeypatch.context() as context:
        context.setattr(database, "MIGRATIONS", broken)
        with pytest.raises(StorageError):
            Database(path)
    with sqlite3.connect(path) as connection:
        assert connection.execute("PRAGMA user_version").fetchone()[0] == 0
        assert connection.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall() == []
    Database(path)


def test_corrupt_database_is_not_replaced(tmp_path):
    path = tmp_path / "tasks.sqlite"
    path.write_bytes(b"not a sqlite file")
    with pytest.raises(StorageError):
        Database(path)
    assert path.read_bytes() == b"not a sqlite file"


def test_deferred_task_version_reference_is_required_at_commit(tmp_path):
    db = Database(tmp_path / "tasks.sqlite")
    with pytest.raises(StorageError), db.transaction() as connection:
        connection.execute("INSERT INTO repositories VALUES ('repo','identity','[]')")
        connection.execute("INSERT INTO tasks(id,repository_id,current_version,state,created_at,updated_at) VALUES ('task','repo',1,'created',0,0)")
    with db.transaction() as connection:
        assert connection.execute("SELECT COUNT(*) FROM repositories").fetchone()[0] == 0


def test_independent_processes_initialize_one_consistent_schema(tmp_path):
    import subprocess
    import sys

    path = tmp_path / "tasks.sqlite"
    code = "from pathlib import Path; import sys; from mendtrace.storage.database import Database; Database(Path(sys.argv[1]))"
    processes = [subprocess.Popen([sys.executable, "-c", code, str(path)], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                 for _ in range(2)]
    for process in processes:
        _, error = process.communicate(timeout=20)
        assert process.returncode == 0, error.decode(errors="replace")
    with Database(path).transaction() as connection:
        assert [tuple(row) for row in connection.execute('SELECT version,checksum FROM schema_migrations ORDER BY version')] == [
            (1, checksum(BASE_SCHEMA)), (2, checksum(EVIDENCE_SCHEMA)), (3, checksum(MODEL_SCHEMA)), (4, checksum(PROFILE_SCHEMA)),
            (5, checksum(RESOURCE_SCHEMA)), (6, checksum(VERIFICATION_SCHEMA)), (7, checksum(INDEX_SCHEMA)), (8, checksum(MEMORY_SCHEMA))]
