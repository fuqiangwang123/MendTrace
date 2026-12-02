"""Real-file evidence integrity, quotas and fault handling."""
import io
from dataclasses import replace

import pytest

from mendtrace.evidence.artifacts import ArtifactStore, CaptureLimits, EvidenceError
from mendtrace.evidence.redaction import Redactor
from mendtrace.storage.database import Database
from mendtrace.tasks.spec import TaskSpec
from mendtrace.tasks.store import TaskStore


@pytest.fixture
def artifacts(tmp_path):
    database = Database(tmp_path / 'facts.sqlite')
    TaskStore(database).create(TaskSpec('task', 'local_issue', 'fixture', 'repo', 'a' * 40,
                                      ('src/a.py',), (), (), 'exec', 'verify'))
    return ArtifactStore(database, tmp_path / 'artifacts', redactor=Redactor(['fixture-credential']))


def test_atomic_capture_hash_reopen_and_tamper(artifacts):
    ref = artifacts.capture(io.BytesIO(b'hello'), task_id='task')
    path = artifacts.verify(ref, task_id='task')
    assert path.read_bytes() == b'hello' and ref.complete and ref.bytes == 5
    assert not list(artifacts.root.rglob('*.part'))
    reopened = ArtifactStore(Database(artifacts.database.path), artifacts.root)
    assert reopened.verify(ref, task_id='task') == path
    with pytest.raises(EvidenceError):
        reopened.verify(replace(ref, sha256='b' * 64), task_id='task')
    path.write_bytes(b'other')
    with pytest.raises(EvidenceError, match='hash mismatch'):
        reopened.verify(ref, task_id='task')


def test_preview_truncation_is_distinct_from_capture_completeness(artifacts):
    output = artifacts.capture_output(io.BytesIO(b'x' * 100), CaptureLimits(100, 4, 100), task_id='task')
    assert output.ref.complete and output.preview == 'xxxx' and output.preview_truncated
    assert output.observed_bytes == 100 and output.ref.bytes == 100
    assert artifacts.verify(output.ref, task_id='task').read_bytes() == b'x' * 100


def test_action_and_task_limits_drain_and_preserve_incomplete_prefix(artifacts):
    stream = io.BytesIO(b'a' * 200000)
    first = artifacts.capture_output(stream, CaptureLimits(16, 4, 20), task_id='task')
    assert stream.tell() == 200000 and first.ref.bytes == 16 and not first.ref.complete
    assert first.error == 'capture_limit' and first.observed_bytes == 200000
    with pytest.raises(EvidenceError, match='incomplete'):
        artifacts.verify(first.ref, task_id='task')
    second = artifacts.capture_output(io.BytesIO(b'123456'), CaptureLimits(16, 4, 20), task_id='task')
    assert second.ref.bytes == 4 and not second.ref.complete
    assert artifacts.verify(second.ref, task_id='task', require_complete=False).read_bytes() == b'1234'


def test_redaction_precedes_disk_preview_and_hash(artifacts):
    class TinyChunks(io.BytesIO):
        def read(self, size):
            return super().read(min(size, 3))
    output = artifacts.capture_output(TinyChunks(b'a fixture-credential b'), task_id='task')
    assert artifacts.verify(output.ref, task_id='task').read_bytes() == b'a [REDACTED] b'
    assert output.preview == 'a [REDACTED] b' and output.observed_bytes == 22
    with artifacts.database.transaction() as connection:
        row = dict(connection.execute('SELECT * FROM artifacts').fetchone())
    assert 'fixture-credential' not in str(row)


def test_finalize_failure_does_not_register_missing_file_and_drains(artifacts, monkeypatch):
    import mendtrace.evidence.artifacts as module
    def fail(*_args):
        raise OSError('injected disk failure')
    monkeypatch.setattr(module.os, 'replace', fail)
    source = io.BytesIO(b'x' * 100000)
    result = artifacts.capture_output(source, task_id='task')
    assert result.ref is None and result.error == 'artifact_finalize_failed'
    assert source.tell() == 100000 and list(artifacts.root.rglob('*.part'))
    with artifacts.database.transaction() as connection:
        assert connection.execute('SELECT COUNT(*) FROM artifacts').fetchone()[0] == 0
        assert connection.execute('SELECT COUNT(*) FROM artifact_reservations').fetchone()[0] == 0


def test_active_reservation_and_both_streams_share_quota(artifacts):
    limits = CaptureLimits(10, 10, 10)
    with artifacts.budget('task', limits) as budget:
        a = artifacts.capture_output(io.BytesIO(b'abcdef'), limits, task_id='task', budget=budget)
        b = artifacts.capture_output(io.BytesIO(b'ghijkl'), limits, task_id='task', budget=budget)
    assert a.ref.bytes + b.ref.bytes == 10 and not b.ref.complete
    with artifacts.database.transaction() as connection:
        assert connection.execute('SELECT COUNT(*) FROM artifact_reservations').fetchone()[0] == 0


def test_missing_foreign_and_linked_paths_are_rejected(artifacts, tmp_path):
    ref = artifacts.capture(io.BytesIO(b'fixture'), task_id='task')
    with pytest.raises(EvidenceError):
        artifacts.verify(ref, task_id='another')
    path = artifacts.verify(ref, task_id='task')
    path.unlink()
    with pytest.raises(EvidenceError):
        artifacts.verify(ref, task_id='task')
    with pytest.raises(ValueError):
        replace(ref, relative_path='../outside')
    import os
    other = tmp_path / 'linked'
    other.write_bytes(b'fixture')
    os.link(other, path)
    with pytest.raises(EvidenceError, match='aliased'):
        artifacts.verify(ref, task_id='task')


def test_read_error_preserves_prefix_as_incomplete(artifacts):
    class Broken:
        calls = 0
        def read(self, size):
            self.calls += 1
            if self.calls == 1:
                return b'prefix'
            raise OSError('injected stream failure')
    output = artifacts.capture_output(Broken(), task_id='task')
    assert not output.ref.complete and output.error == 'stream_read_failed'
    assert artifacts.verify(output.ref, task_id='task', require_complete=False).read_bytes() == b'prefix'
