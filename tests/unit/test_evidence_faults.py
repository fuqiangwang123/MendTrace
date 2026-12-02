"""Negative acceptance: disk failure, concurrency, orphan inspection and memory bounds."""
import io
import tracemalloc
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path

import pytest

from mendtrace.evidence.artifacts import ArtifactStore, CaptureLimits
from mendtrace.evidence.events import Event, EventSink
from mendtrace.evidence.redaction import Redactor
from mendtrace.storage.database import Database, StorageError
from mendtrace.tasks.spec import TaskSpec
from mendtrace.tasks.store import TaskStore


@pytest.fixture
def fixture_store(tmp_path):
    database = Database(tmp_path / 'facts.sqlite')
    TaskStore(database).create(TaskSpec('task', 'local_issue', 'fixture', 'repo', 'a' * 40,
                                      ('src/a.py',), (), (), 'exec', 'verify'))
    return ArtifactStore(database, tmp_path / 'artifacts')


def test_concurrent_event_writers_have_unique_ordered_sequences(fixture_store):
    sink = EventSink(fixture_store.database)
    def append(number):
        return sink.emit(Event('task', 'run.started', {'number': number}))
    with ThreadPoolExecutor(max_workers=4) as pool:
        sequences = list(pool.map(append, range(40)))
    assert len(set(sequences)) == 40
    rows = sink.query('task')
    assert [row['sequence'] for row in rows] == list(range(1, len(rows) + 1))


def test_open_failure_still_drains_and_registers_no_valid_artifact(fixture_store, monkeypatch):
    original = Path.open
    def open_file(path, *args, **kwargs):
        if path.suffix == '.part':
            raise OSError('injected disk full')
        return original(path, *args, **kwargs)
    monkeypatch.setattr(Path, 'open', open_file)
    source = io.BytesIO(b'x' * 100000)
    output = fixture_store.capture_output(source, task_id='task')
    assert output.ref is None and output.error == 'artifact_open_failed' and source.tell() == 100000
    with fixture_store.database.transaction() as connection:
        assert connection.execute('SELECT COUNT(*) FROM artifacts').fetchone()[0] == 0


def test_registration_failure_retains_inspectable_orphan_without_replaying(fixture_store, monkeypatch):
    def fail(*args, **kwargs):
        raise StorageError('injected audit disk failure')
    monkeypatch.setattr(fixture_store.events, 'emit', fail)
    with pytest.raises(StorageError):
        fixture_store.capture(io.BytesIO(b'evidence'), task_id='task')
    orphans = fixture_store.inspect_orphans('task')
    assert len(orphans) == 1 and orphans[0]['bytes'] == 8
    assert (fixture_store.root / orphans[0]['relative_path']).read_bytes() == b'evidence'
    assert fixture_store.inspect_orphans('task') == orphans
    with fixture_store.database.transaction() as connection:
        assert connection.execute('SELECT COUNT(*) FROM artifacts').fetchone()[0] == 0


def test_cleanup_failure_preserves_primary_failure_and_stale_reservation(fixture_store, monkeypatch):
    with pytest.raises(ValueError, match='primary failure'), fixture_store.budget('task', CaptureLimits()):
        @contextmanager
        def broken():
            raise StorageError('cleanup unavailable')
            yield  # pragma: no cover
        monkeypatch.setattr(fixture_store.database, 'transaction', broken)
        raise ValueError('primary failure')


def test_large_generated_stream_does_not_reside_in_memory(fixture_store):
    class Generated:
        remaining = 32 * 1024 * 1024
        def read(self, size):
            assert size <= 65536
            count = min(self.remaining, size)
            self.remaining -= count
            return b'x' * count
    source = Generated()
    tracemalloc.start()
    try:
        result = fixture_store.capture_output(source, CaptureLimits(4096, 256, 4096), task_id='task')
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert source.remaining == 0 and result.observed_bytes == 32 * 1024 * 1024
    assert result.ref.bytes == 4096 and not result.ref.complete
    assert peak < 4 * 1024 * 1024


def test_overlapping_known_values_and_marker_never_reintroduce_secrets():
    redactor = Redactor(['abcdef', 'cdef', 'REDACTED'])
    for chunk in range(1, 10):
        stream = redactor.stream()
        raw = b'abcdef cdef REDACTED'
        output = b''.join(stream.feed(raw[i:i + chunk]) for i in range(0, len(raw), chunk)) + stream.feed(final=True)
        assert all(value not in output for value in redactor.values)
    assert 'REDACTED' not in str(redactor.sanitize({'password': 'anything'}))
