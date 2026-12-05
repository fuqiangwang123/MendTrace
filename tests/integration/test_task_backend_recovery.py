"""Restart real SQLite and inspect actual containers before any bounded recovery."""
import json

import pytest

from mendtrace.execution.docker import DockerBackend
from mendtrace.execution.inspection import DockerRecoveryInspector
from mendtrace.llm import ToolCall
from mendtrace.runtime.dispatcher import DispatchContext, ToolDispatcher, native_bindings
from mendtrace.storage.database import Database
from mendtrace.tasks.lifecycle import StateConflict
from mendtrace.tasks.recovery import RecoveryService
from mendtrace.tasks.store import TaskStore
from mendtrace.tools.read import ReadFileTool
from tests.integration.test_docker_execution import assert_removed, make_backend


def restarted_read(owned_workspace, tmp_path, docker_cli, docker_image):
    backend, dispatcher = make_backend(owned_workspace, tmp_path, docker_cli, docker_image)
    assert dispatcher.dispatch(ToolCall('read-before-crash', 'read_file', {'file_path': 'src/app.py'})).status.value == 'ok'
    now = backend.store.clock()
    store = TaskStore(Database(backend.store.database.path), clock=lambda: now + 3600)
    service = RecoveryService(store, DockerRecoveryInspector(store, docker_cli))
    return backend, store, service


def test_real_restart_only_confirmed_read_gets_new_generation_without_replaying(owned_workspace, tmp_path, docker_cli, docker_image):
    old, store, service = restarted_read(owned_workspace, tmp_path, docker_cli, docker_image)
    before = service.inspect(old.handle.task_id, old.handle)
    actions = store.actions(old.handle.task_id)
    lease = service.resume(old.handle.task_id, old.handle, expected_version=before['row_version'],
                           candidate_hash=before['candidate_hash'], owner='recovered-reader')
    assert lease.generation == old.lease.generation + 1
    assert store.actions(old.handle.task_id) == actions
    with pytest.raises(StateConflict):
        old.store.validate_lease(old.lease)
    backend = DockerBackend(store, old.handle, lease, old.profile, cli=docker_cli)
    dispatcher = ToolDispatcher(DispatchContext(store, old.handle, lease), native_bindings([ReadFileTool()]), backend=backend)
    duplicate = dispatcher.dispatch(ToolCall('read-before-crash', 'read_file', {'file_path': 'src/app.py'}))
    assert duplicate.status.value == 'denied' and duplicate.summary == 'task_state_conflict'
    assert not backend.started and backend.current is None
    assert store.actions(old.handle.task_id) == actions
    result = dispatcher.dispatch(ToolCall('fresh-read-after-recovery', 'read_file', {'file_path': 'src/app.py'}))
    assert result.status.value == 'ok' and 'value = 1' in result.summary
    assert [row['tool_call_id'] for row in store.actions(old.handle.task_id)] == ['read-before-crash', 'fresh-read-after-recovery']
    assert_removed(backend)
    store.release_lease(lease)
    with store.database.transaction() as connection:
        payload = json.loads(connection.execute("SELECT payload_json FROM events WHERE type='task.recovered'").fetchone()[0])
    assert payload['executed_or_replayed_actions'] == 0


@pytest.mark.parametrize('problem', ['live_owner', 'candidate_hash', 'version', 'cancelled', 'evidence', 'operation_scope', 'corrupt_profile', 'missing_lease'])
def test_real_recovery_rejects_changed_or_unconfirmed_preconditions(owned_workspace, tmp_path, docker_cli, docker_image, problem):
    old, store, service = restarted_read(owned_workspace, tmp_path, docker_cli, docker_image)
    before = service.inspect(old.handle.task_id, old.handle)
    version, candidate = before['row_version'], before['candidate_hash']
    if problem == 'live_owner':
        store.clock = old.store.clock
    elif problem == 'candidate_hash':
        candidate = '0' * 64
    elif problem == 'version':
        version += 1
    elif problem == 'cancelled':
        store.request_cancel(old.handle.task_id)
        version = store.get(old.handle.task_id)['row_version']
    elif problem == 'operation_scope':
        from mendtrace.tasks.spec import canonical_json
        with store.database.transaction() as connection:
            row = connection.execute('SELECT id,operation_json FROM execution_resources').fetchone()
            operation = json.loads(row['operation_json'])
            scope = json.loads(operation['operation_scope'])
            scope['args_hash'] = '0' * 64
            operation['operation_scope'] = canonical_json(scope)
            connection.execute('UPDATE execution_resources SET operation_json=? WHERE id=?', (canonical_json(operation), row['id']))
    elif problem == 'corrupt_profile':
        with store.database.transaction() as connection:
            connection.execute('UPDATE task_profiles SET profile_json=?', ('{}',))
    elif problem == 'missing_lease':
        with store.database.transaction() as connection:
            connection.execute('DELETE FROM execution_leases WHERE task_id=?', (old.handle.task_id,))
    else:
        from mendtrace.evidence.artifacts import EvidenceError
        result = json.loads(store.actions(old.handle.task_id)[0]['result_json'])
        ref = result['artifact_refs'][0]
        (old.artifacts.root / ref['relative_path']).write_bytes(b'corrupt')
    actions = store.actions(old.handle.task_id)
    from mendtrace.evidence.artifacts import EvidenceError
    with pytest.raises((StateConflict, EvidenceError)):
        service.resume(old.handle.task_id, old.handle, expected_version=version, candidate_hash=candidate, owner='must-not-start')
    assert store.actions(old.handle.task_id) == actions
    with store.database.transaction() as connection:
        assert connection.execute("SELECT COUNT(*) FROM events WHERE type='task.recovered'").fetchone()[0] == 0


def test_real_unknown_write_is_preserved_and_never_replayed(owned_workspace, tmp_path, docker_cli, docker_image, monkeypatch):
    from mendtrace.storage.database import StorageError
    from tests.integration.test_docker_execution import approved
    backend, dispatcher = make_backend(owned_workspace, tmp_path, docker_cli, docker_image)
    finish = backend.store.finish_action
    def fail_write_result(lease, action_id, result):
        if result.tool_name == 'edit_file':
            raise StorageError('synthetic crash after external write before result commit')
        return finish(lease, action_id, result)
    monkeypatch.setattr(backend.store, 'finish_action', fail_write_result)
    with pytest.raises(StorageError):
        approved(dispatcher, 'edit_file', {'file_path': 'src/app.py', 'old_string': 'value = 1', 'new_string': 'value = 2'})
    assert (backend.handle.checkout / 'src/app.py').read_bytes() == b'value = 2\n'
    now = backend.store.clock()
    store = TaskStore(Database(backend.store.database.path), clock=lambda: now + 3600)
    service = RecoveryService(store, DockerRecoveryInspector(store, docker_cli))
    before = service.inspect(backend.handle.task_id, backend.handle)
    actions = store.actions(backend.handle.task_id)
    assert before['unconfirmed_actions'] and actions[0]['result_json'] is None
    with pytest.raises(StateConflict):
        service.resume(backend.handle.task_id, backend.handle, expected_version=before['row_version'],
                       candidate_hash=before['candidate_hash'], owner='must-not-replay')
    assert store.actions(backend.handle.task_id) == actions
    assert (backend.handle.checkout / 'src/app.py').read_bytes() == b'value = 2\n'
    assert (owned_workspace[0] / 'src/app.py').read_bytes() == b'value = 1\n'
    assert_removed(backend)


def test_real_read_recovery_competing_owners_have_one_atomic_winner(owned_workspace, tmp_path, docker_cli, docker_image):
    import threading
    from concurrent.futures import ThreadPoolExecutor
    old, store, service = restarted_read(owned_workspace, tmp_path, docker_cli, docker_image)
    before = service.inspect(old.handle.task_id, old.handle)
    barrier = threading.Barrier(2)
    class ConcurrentInspector(DockerRecoveryInspector):
        def inspect(self, handle, actions):
            result = super().inspect(handle, actions)
            barrier.wait(timeout=30)
            return result
    def recover(index):
        local = TaskStore(Database(store.database.path), clock=store.clock)
        recovery = RecoveryService(local, ConcurrentInspector(local, docker_cli))
        try:
            return recovery.resume(old.handle.task_id, old.handle, expected_version=before['row_version'],
                                   candidate_hash=before['candidate_hash'], owner=f'competitor-{index}')
        except StateConflict:
            return None
    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(recover, [1, 2]))
    winners = [value for value in results if value is not None]
    assert len(winners) == 1 and winners[0].generation == old.lease.generation + 1
    assert store.get(old.handle.task_id)['row_version'] == before['row_version'] + 1
    store.release_lease(winners[0])


def test_recovery_audit_failure_rolls_back_lease_and_task_version(owned_workspace, tmp_path, docker_cli, docker_image, monkeypatch):
    from mendtrace.storage.database import StorageError
    old, store, service = restarted_read(owned_workspace, tmp_path, docker_cli, docker_image)
    before = service.inspect(old.handle.task_id, old.handle)
    emit = store.events.emit
    def fail_recovery(event, **kwargs):
        if event.type == 'task.recovered':
            raise StorageError('synthetic recovery audit failure')
        return emit(event, **kwargs)
    monkeypatch.setattr(store.events, 'emit', fail_recovery)
    with pytest.raises(StorageError):
        service.resume(old.handle.task_id, old.handle, expected_version=before['row_version'],
                       candidate_hash=before['candidate_hash'], owner='must-roll-back')
    assert store.get(old.handle.task_id)['row_version'] == before['row_version']
    with store.database.transaction() as connection:
        lease = connection.execute('SELECT owner,generation FROM execution_leases').fetchone()
    assert (lease['owner'], lease['generation']) == (old.lease.owner, old.lease.generation)


def test_real_cli_readonly_resume_checks_actual_resources_without_starting_execution(owned_workspace, tmp_path, docker_cli, docker_image, capsys):
    from mendtrace import cli
    old, store, service = restarted_read(owned_workspace, tmp_path, docker_cli, docker_image)
    old.store.release_lease(old.lease)
    before = service.inspect(old.handle.task_id, old.handle)
    actions = store.actions(old.handle.task_id)
    common = ['--task-id', old.handle.task_id, '--managed-root', str(old.handle.manager_root), '--database', str(store.database.path),
              '--docker-executable', str(docker_cli.executable), '--docker-endpoint', docker_cli.endpoint]
    cli.main(['task', 'resume', '--retry-readonly', '--expected-version', str(before['row_version']),
              '--candidate-hash', before['candidate_hash'], *common])
    result = json.loads(capsys.readouterr().out)
    assert result['recovered_readonly'] and result['execution_started'] is False and result['executed_or_replayed_actions'] == 0
    assert result['generation'] == old.lease.generation + 1 and result['resources']['all_stopped']
    assert result['session']['state'] == 'ABSENT' and store.actions(old.handle.task_id) == actions
    cli.main(['task', 'resume', '--inspect', *common])
    assert json.loads(capsys.readouterr().out)['safe_read_retry'] is True
    with pytest.raises(SystemExit) as error:
        cli.main(['task', 'resume', '--retry-readonly', *common])
    assert error.value.code == 2 and '--expected-version' in capsys.readouterr().err


def test_readonly_recovery_is_bounded_even_after_clean_releases(owned_workspace, tmp_path, docker_cli, docker_image):
    old, store, service = restarted_read(owned_workspace, tmp_path, docker_cli, docker_image)
    for index in range(3):
        before = service.inspect(old.handle.task_id, old.handle)
        lease = service.resume(old.handle.task_id, old.handle, expected_version=before['row_version'],
                               candidate_hash=before['candidate_hash'], owner=f'bounded-reader-{index}')
        store.release_lease(lease)
    before = service.inspect(old.handle.task_id, old.handle)
    with pytest.raises(StateConflict, match='limit exhausted'):
        service.resume(old.handle.task_id, old.handle, expected_version=before['row_version'],
                       candidate_hash=before['candidate_hash'], owner='fourth-recovery')
    assert store.get(old.handle.task_id)['row_version'] == before['row_version']
    assert len(store.actions(old.handle.task_id)) == 1


def test_resume_cli_missing_docker_is_structured_and_never_falls_back(owned_workspace, tmp_path, capsys):
    from mendtrace import cli
    _, spec, handle = owned_workspace
    database = Database(tmp_path / 'facts.sqlite')
    store = TaskStore(database)
    store.create(spec)
    before = store.get(spec.task_id)
    with pytest.raises(SystemExit) as error:
        cli.main(['task', 'resume', '--inspect', '--task-id', spec.task_id, '--managed-root', str(handle.manager_root),
                  '--database', str(database.path), '--docker-executable', str(tmp_path / 'missing-docker')])
    assert error.value.code == 2
    result = json.loads(capsys.readouterr().out)
    assert result == {'error': 'ExecutionUnavailable', 'message': 'trusted Docker observation unavailable'}
    assert store.get(spec.task_id) == before and store.actions(spec.task_id) == []


def test_recovering_a_blocked_reader_does_not_approve_its_pending_write(owned_workspace, tmp_path, docker_cli, docker_image):
    from mendtrace.tools.edit import EditFileTool
    old, store, service = restarted_read(owned_workspace, tmp_path, docker_cli, docker_image)
    bindings = native_bindings([ReadFileTool(), EditFileTool()])
    old_dispatcher = ToolDispatcher(DispatchContext(old.store, old.handle, old.lease), bindings, backend=old)
    arguments = {'file_path': 'src/app.py', 'old_string': 'value = 1', 'new_string': 'value = 2'}
    assert old_dispatcher.dispatch(ToolCall('unapproved-before', 'edit_file', arguments)).status.value == 'denied'
    old.store.release_lease(old.lease)
    before = service.inspect(old.handle.task_id, old.handle)
    assert before['state'] == 'blocked'
    lease = service.resume(old.handle.task_id, old.handle, expected_version=before['row_version'],
                           candidate_hash=before['candidate_hash'], owner='recover-without-approval')
    ready = store.get(old.handle.task_id)
    assert ready['state'] == 'ready' and ready['row_version'] == before['row_version'] + 1
    store.transition(old.handle.task_id, ready['row_version'], 'running', lease=lease)
    backend = DockerBackend(store, old.handle, lease, old.profile, cli=docker_cli)
    dispatcher = ToolDispatcher(DispatchContext(store, old.handle, lease), bindings, backend=backend)
    denied = dispatcher.dispatch(ToolCall('unapproved-after', 'edit_file', arguments))
    assert denied.status.value == 'denied' and denied.summary.startswith('approval_required:')
    assert not backend.started and len(store.actions(old.handle.task_id)) == 1
    assert (old.handle.checkout / 'src/app.py').read_bytes() == b'value = 1\n'
    with store.database.transaction() as connection:
        assert connection.execute('SELECT COUNT(*) FROM approval_decisions').fetchone()[0] == 0
    store.release_lease(lease)
