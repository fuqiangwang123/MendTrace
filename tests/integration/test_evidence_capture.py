"""Trusted synthetic subprocesses exercise simultaneous bounded pipe draining."""
import subprocess
import sys

import pytest

from mendtrace.evidence.artifacts import ArtifactStore, CaptureLimits
from mendtrace.evidence.capture import capture_streams
from mendtrace.evidence.redaction import Redactor
from mendtrace.storage.database import Database
from mendtrace.tasks.spec import TaskSpec
from mendtrace.tasks.store import TaskStore


def run_capture(tmp_path, source, *, timeout=10, limits=None):
    database = Database(tmp_path / 'facts.sqlite')
    TaskStore(database).create(TaskSpec('task', 'local_issue', 'fixture', 'repo', 'a' * 40,
                                      ('src/a.py',), (), (), 'exec', 'verify'))
    store = ArtifactStore(database, tmp_path / 'artifacts', redactor=Redactor(['fixture-credential']))
    process = subprocess.Popen([sys.executable, '-u', '-c', source], stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    def wait(deadline):
        try:
            return process.wait(timeout=deadline)
        except subprocess.TimeoutExpired:
            raise TimeoutError from None

    def stop():
        if process.poll() is None:
            process.kill()
        process.wait(timeout=5)

    try:
        result = capture_streams(store, task_id='task', stdout=process.stdout, stderr=process.stderr,
                                 wait=wait, stop=stop, timeout=timeout, limits=limits)
    finally:
        stop()
        process.stdout.close()
        process.stderr.close()
    return store, result


def test_simultaneous_large_pipes_are_drained_with_shared_action_limit(tmp_path):
    source = "import os\nfor i in range(128):\n os.write(1,b'o'*65536)\n os.write(2,b'e'*65536)"
    store, result = run_capture(tmp_path, source, limits=CaptureLimits(100000, 64, 100000))
    assert result.exit_code == 0 and not result.timed_out
    assert result.stdout.observed_bytes == result.stderr.observed_bytes == 128 * 65536
    assert result.stdout.ref.bytes + result.stderr.ref.bytes == 100000
    assert not result.stdout.ref.complete and not result.stderr.ref.complete
    for output in (result.stdout, result.stderr):
        assert len(output.preview) <= 64 and output.preview_truncated
        store.verify(output.ref, task_id='task', require_complete=False)


def test_timeout_keeps_redacted_output_evidence(tmp_path):
    source = "import os,time;os.write(1,b'fixture-credential before timeout');os.write(2,b'error before timeout');time.sleep(20)"
    store, result = run_capture(tmp_path, source, timeout=1)
    assert result.timed_out and result.exit_code is None
    assert result.stdout.preview == '[REDACTED] before timeout'
    assert result.stderr.preview == 'error before timeout'
    for output in (result.stdout, result.stderr):
        assert output.ref.complete  # Complete pipe evidence does not mean execution succeeded.
        assert b'fixture-credential' not in store.verify(output.ref, task_id='task').read_bytes()


@pytest.mark.parametrize('deadline', [0, -1, float('inf'), True])
def test_invalid_capture_deadline_cannot_start_readers(deadline):
    with pytest.raises(ValueError):
        capture_streams(None, task_id='task', stdout=None, stderr=None, wait=None, stop=None, timeout=deadline)
