"""Bounded, fail-closed SQLite migration and per-transaction connections."""
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from .migrations import MIGRATIONS, checksum


class StorageError(RuntimeError):
    """Persistence could not be verified; no external side effect is authorized."""


class Database:
    def __init__(self, path: Path):
        self.path = Path(path).absolute()
        if self.path.resolve() != self.path or self.path.is_symlink():
            raise StorageError("database path must be an unlinked control-plane path")
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self._migrate()
        except (sqlite3.Error, OSError):
            raise StorageError("database initialization failed; original evidence retained") from None

    def _connect(self):
        connection = sqlite3.connect(self.path, timeout=3, isolation_level=None)
        try:
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA foreign_keys=ON")
            connection.execute("PRAGMA synchronous=FULL")
            return connection
        except BaseException:
            connection.close()
            raise

    @contextmanager
    def transaction(self):
        """Do not perform external work while holding this short write transaction."""
        connection = None
        try:
            connection = self._connect()
            connection.execute("BEGIN IMMEDIATE")
            yield connection
            connection.commit()
        except BaseException as error:
            if connection is not None:
                connection.rollback()
            if isinstance(error, sqlite3.Error):
                raise StorageError("database transaction failed; no external action authorized") from None
            raise
        finally:
            if connection is not None:
                connection.close()

    def _migrate(self):
        with self.transaction() as connection:
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if version < 0 or version > len(MIGRATIONS) or (version == 0 and tables):
                raise StorageError("unsupported database version or unrecognized existing schema")
            if version == 0:
                connection.execute("CREATE TABLE schema_migrations (version INTEGER PRIMARY KEY, checksum TEXT NOT NULL)")
            rows = dict(connection.execute("SELECT version,checksum FROM schema_migrations"))
            expected = {number: checksum(sql) for number, sql in MIGRATIONS if number <= version}
            if rows != expected:
                raise StorageError("migration ledger checksum mismatch")
            for number, statements in MIGRATIONS:
                if number <= version:
                    continue
                for statement in statements:
                    connection.execute(statement)
                connection.execute("INSERT INTO schema_migrations VALUES (?,?)", (number, checksum(statements)))
                connection.execute(f"PRAGMA user_version={number}")  # Internal integer, never user SQL.
            for _, statements in MIGRATIONS:
                for statement in statements:
                    table = statement.split()[2]
                    row = connection.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone()
                    if row is None or row[0] != statement:
                        raise StorageError("database schema differs from recorded migrations")
            if connection.execute("PRAGMA quick_check").fetchone()[0] != "ok" or connection.execute("PRAGMA foreign_key_check").fetchone():
                raise StorageError("database integrity check failed")
