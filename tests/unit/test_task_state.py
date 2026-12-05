"""Task state/CAS, durable cancellation, intents and fenced ownership."""
from dataclasses import replace

import pytest

from mendtrace.runtime.contracts import ToolResult, ToolStatus
from mendtrace.storage.database import Database
from mendtrace.tasks.lifecycle import TRANSITIONS, StateConflict
from mendtrace.tasks.spec import TaskSpec
from mendtrace.tasks.store import TaskStore


@pytest.fixture
def store(tmp_path):
    store = TaskStore(Database(tmp_path / 'state.sqlite'))
    spec = TaskSpec('task', 'local_issue', 'fixture', 'repo', 'a' * 40, ('src/a.py',), (), (), 'exec', 'verify')
    store.create(spec)
    return store


def running(store):
    store.transition('task', 0, 'preparing')
    store.transition('task', 1, 'ready')
    lease = store.acquire_lease('task', 'worker')
    store.transition('task', 2, 'running', lease=lease)
    return lease


def test_input_import_is_idempotent_but_conflicting_reuse_refused(store):
    spec = store.spec('task')
    store.create(spec)
    with pytest.raises(StateConflict):
        store.create(replace(spec, issue_snapshot='different'))
    assert store.spec('task').input_hash == spec.input_hash
    store.link_session('task', 'session')
    store.link_session('task', 'session')
    with store.database.transaction() as connection:
        assert connection.execute('SELECT COUNT(*) FROM session_links').fetchone()[0] == 1
        assert spec.base_commit in connection.execute('SELECT baseline_refs FROM repositories').fetchone()[0]


def test_agent_checks_persistent_cancel_before_model_or_compression(store, monkeypatch):
    from mendtrace.agent import Agent

    class Model:
        def chat(self, **kwargs):
            pytest.fail('cancelled task must not call a model')

    store.request_cancel('task')
    agent = Agent(Model(), tools=[], task_store=store, task_id='task')
    monkeypatch.setattr(agent.context, 'maybe_compress', lambda *args: pytest.fail('compression consumes model budget'))
    assert agent.chat('continue') == 'Task cancellation requested.'


@pytest.mark.parametrize('old', list(TRANSITIONS))
@pytest.mark.parametrize('new', list(TRANSITIONS))
def test_complete_transition_matrix_rejects_illegal_edges(store, old, new):
    with store.database.transaction() as connection:
        connection.execute('UPDATE tasks SET state=? WHERE id=?', (old, 'task'))
    lease = None if old in {'verified', 'failed', 'stopped', 'cancelled'} else store.acquire_lease('task', 'worker')
    if new not in TRANSITIONS[old] or new == 'verified':
        with pytest.raises(StateConflict):
            store.transition('task', 0, new, lease=lease)
        assert store.get('task')['state'] == old
    else:
        assert store.transition('task', 0, new, lease=lease)['state'] == new


def test_stale_cas_and_cancellation_are_durable_and_idempotent(store):
    lease = running(store)
    with pytest.raises(StateConflict):
        store.transition('task', 2, 'verifying', lease=lease)
    assert store.request_cancel('task') == 'cancel_requested'
    version = store.get('task')['row_version']
    store.request_cancel('task')
    assert store.get('task')['row_version'] == version
    reopened = TaskStore(Database(store.database.path))
    assert reopened.get('task')['cancel_requested']
    with pytest.raises(StateConflict):
        reopened.begin_action(lease, 'call', 'b' * 64)
    reopened.transition('task', version, 'cancelled', lease=lease)
    assert reopened.request_cancel('task') == 'already_terminal'


def test_lease_generation_prevents_reusing_released_owner(store):
    first = store.acquire_lease('task', 'worker')
    with pytest.raises(StateConflict):
        store.acquire_lease('task', 'other')
    store.release_lease(first)
    second = store.acquire_lease('task', 'worker')
    assert second.generation == first.generation + 1
    with pytest.raises(StateConflict):
        store.heartbeat(first)
    store.heartbeat(second)


def test_expiry_neither_proves_process_death_nor_authorizes_takeover(store):
    now = [100.0]
    store.clock = lambda: now[0]
    first = store.acquire_lease('task', 'worker', ttl=2)
    now[0] = 103
    with pytest.raises(StateConflict):
        store.heartbeat(first)
    with pytest.raises(StateConflict):
        store.acquire_lease('task', 'replacement')


def test_intent_survives_restart_and_duplicate_calls_never_replay(store):
    lease = running(store)
    action = store.begin_action(lease, 'call', 'b' * 64)
    reopened = TaskStore(Database(store.database.path))
    assert reopened.actions('task')[0]['result_json'] is None
    with pytest.raises(StateConflict):
        reopened.begin_action(lease, 'call', 'b' * 64)
    with pytest.raises(StateConflict):
        reopened.release_lease(lease)
    result = ToolResult('call', 'write_file', task_id='task', action_id=action, status=ToolStatus.OK)
    reopened.finish_action(lease, action, result)
    reopened.finish_action(lease, action, result)
    assert reopened.actions('task')[0]['state'] == 'succeeded'
    with pytest.raises(StateConflict):
        reopened.finish_action(lease, action, replace(result, summary='conflict'))
    reopened.release_lease(lease)


def test_wrong_action_result_identity_is_not_committed(store):
    lease = running(store)
    action = store.begin_action(lease, 'call', 'b' * 64)
    with pytest.raises(StateConflict):
        store.finish_action(lease, action, ToolResult('other', 'read_file', task_id='task', action_id=action))
    assert store.actions('task')[0]['result_json'] is None


def test_unknown_result_blocks_subsequent_calls_and_resume_transition(store):
    lease = running(store)
    action = store.begin_action(lease, 'first', 'b' * 64)
    store.finish_action(lease, action, ToolResult('first', 'legacy', task_id='task', action_id=action))
    with pytest.raises(StateConflict):
        store.begin_action(lease, 'second', 'c' * 64)
    task = store.transition('task', store.get('task')['row_version'], 'blocked', lease=lease)
    with pytest.raises(StateConflict):
        store.transition('task', task['row_version'], 'ready')


def test_two_processes_cannot_both_acquire_one_task(store):
    import subprocess
    import sys

    code = '''from pathlib import Path
import sys
from mendtrace.storage.database import Database
from mendtrace.tasks.store import TaskStore
from mendtrace.tasks.lifecycle import StateConflict
store = TaskStore(Database(Path(sys.argv[1])))
try:
    store.acquire_lease('task',sys.argv[2])
    print('acquired')
except StateConflict:
    print('conflict')
'''
    processes = [subprocess.Popen([sys.executable, '-c', code, str(store.database.path), owner],
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE) for owner in ('one', 'two')]
    results = []
    for process in processes:
        output, error = process.communicate(timeout=20)
        assert process.returncode == 0, error.decode(errors='replace')
        results.append(output.decode().strip())
    assert sorted(results) == ['acquired', 'conflict']
