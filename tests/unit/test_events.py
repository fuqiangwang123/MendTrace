"""Real SQLite event cursors, redaction, transactions and v1 upgrade safety."""
import sqlite3

import pytest

from mendtrace.evidence.events import Event, EventSink
from mendtrace.evidence.redaction import Redactor
from mendtrace.storage.database import Database
from mendtrace.tasks.spec import TaskSpec
from mendtrace.tasks.store import TaskStore


@pytest.fixture
def event_store(tmp_path):
    database = Database(tmp_path / 'events.sqlite')
    spec = TaskSpec('task', 'local_issue', 'fixture', 'repo', 'a' * 40, ('src/a.py',), (), (), 'exec', 'verify')
    TaskStore(database).create(spec)
    return database, EventSink(database, redactor=Redactor(['fixture-credential']))


def test_ordered_cursor_reopen_and_transaction_rollback(event_store):
    database, sink = event_store
    first = sink.emit(Event('task', 'run.started', {'run': 'one'}))
    second = sink.emit(Event('task', 'run.stopped', {'reason': 'done'}))
    assert second == first + 1
    assert [row['sequence'] for row in EventSink(Database(database.path)).query('task', after=first)] == [second]
    with pytest.raises(RuntimeError), database.transaction() as connection:
        sink.emit(Event('task', 'run.started'), connection=connection)
        raise RuntimeError('injected rollback')
    assert sink.query('task')[-1]['sequence'] == second


def test_structured_secrets_and_reasoning_are_not_persisted(event_store):
    _, sink = event_store
    sink.emit(Event('task', 'run.started', {'api_key': 'unlisted', 'reasoning_content': 'private thoughts',
                                          'nested': ['fixture-credential'], 'prompt_tokens': 10}))
    row = sink.query('task')[-1]
    assert 'fixture-credential' not in row['payload_json'] and 'private thoughts' not in row['payload_json']
    assert 'unlisted' not in row['payload_json'] and row['payload']['prompt_tokens'] == 10


def test_invalid_event_cannot_write_partial_audit(event_store):
    _, sink = event_store
    before = sink.query('task')
    for event in [Event('task', 'unknown_type'), Event('task', 'run.started', {'too_long': 'x' * 65536}),
                  Event('task', 'action.started', action_id='missing')]:
        with pytest.raises(ValueError):
            sink.emit(event)
    assert sink.query('task') == before


@pytest.mark.parametrize('chunk_size', [1, 2, 3, 7, 64, 65536])
def test_literal_secret_redaction_survives_every_chunk_boundary(chunk_size):
    value = b'prefix fixture-credential suffix fixture-credential tail'
    stream = Redactor(['fixture-credential']).stream()
    output = b''.join(stream.feed(value[i:i + chunk_size]) for i in range(0, len(value), chunk_size)) + stream.feed(final=True)
    assert output == b'prefix [REDACTED] suffix [REDACTED] tail'
    assert stream.tail == b''


def test_v1_upgrade_preserves_existing_rows_and_migration_checksum(tmp_path, monkeypatch):
    from mendtrace.storage import database as module
    from mendtrace.storage.migrations import BASE_SCHEMA, checksum

    path = tmp_path / 'upgrade.sqlite'
    with monkeypatch.context() as context:
        context.setattr(module, 'MIGRATIONS', ((1, BASE_SCHEMA),))
        legacy = Database(path)
        with legacy.transaction() as connection:
            connection.execute('INSERT INTO repositories VALUES (?,?,?)', ('repo', 'original', '[]'))
    Database(path)
    with sqlite3.connect(path) as connection:
        assert connection.execute('SELECT source_identity FROM repositories').fetchone()[0] == 'original'
        assert connection.execute('PRAGMA user_version').fetchone()[0] == 8
        assert connection.execute('SELECT checksum FROM schema_migrations WHERE version=1').fetchone()[0] == checksum(BASE_SCHEMA)
