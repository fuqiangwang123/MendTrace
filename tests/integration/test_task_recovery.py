"""Read-only recovery facts use real SQLite and owned Git workspaces."""
from dataclasses import replace

import pytest

from mendtrace.storage.database import Database
from mendtrace.tasks.lifecycle import StateConflict
from mendtrace.tasks.recovery import RecoveryAssessment, RecoveryService
from mendtrace.tasks.store import TaskStore


def persisted(owned_workspace, tmp_path):
    _, spec, handle = owned_workspace
    store = TaskStore(Database(tmp_path / 'state.sqlite'))
    store.create(spec)
    return store, spec, handle


def test_default_inspection_never_starts_execution_or_exports_artifacts(owned_workspace, tmp_path):
    store, spec, handle = persisted(owned_workspace, tmp_path)
    before = (handle.checkout / 'src/app.py').read_bytes()
    report = RecoveryService(store).inspect(spec.task_id, handle)
    assert report['reason'] == 'resource_inspector_unavailable'
    assert report['safe_read_retry'] is False and report['execution_started'] is False
    assert (handle.checkout / 'src/app.py').read_bytes() == before
    assert not (handle.root / 'artifacts').exists()
    assert store.get(spec.task_id)['state'] == 'created'


def test_candidate_fingerprint_changes_but_frozen_input_does_not(owned_workspace, tmp_path):
    store, spec, handle = persisted(owned_workspace, tmp_path)
    service = RecoveryService(store)
    first = service.inspect(spec.task_id, handle)
    (handle.checkout / 'src/app.py').write_bytes(b'value = 2\n')
    second = service.inspect(spec.task_id, handle)
    assert first['candidate_hash'] != second['candidate_hash']
    assert first['input_hash'] == second['input_hash'] == spec.input_hash


def test_scope_change_is_rejected_before_trusted_inspector(owned_workspace, tmp_path):
    store, spec, handle = persisted(owned_workspace, tmp_path)

    class Inspector:
        def inspect(self, handle, actions):
            pytest.fail('scope rejection must precede resource inspection')

    (handle.checkout / 'outside.txt').write_bytes(b'outside')
    with pytest.raises(StateConflict):
        RecoveryService(store, Inspector()).inspect(spec.task_id, handle)


def test_mismatched_frozen_inputs_are_not_recovered(owned_workspace, tmp_path):
    _, spec, handle = owned_workspace
    store = TaskStore(Database(tmp_path / 'state.sqlite'))
    store.create(replace(spec, issue_snapshot='different frozen request'))
    with pytest.raises(StateConflict):
        RecoveryService(store).inspect(spec.task_id, handle)


def test_fake_inspector_only_proves_protocol_without_real_backend_recovery(owned_workspace, tmp_path):
    store, spec, handle = persisted(owned_workspace, tmp_path)

    class Inspector:
        def inspect(self, handle, actions):
            assert actions == ()
            return RecoveryAssessment(True, 'fixture_read_only')

    result = RecoveryService(store, Inspector()).inspect(spec.task_id, handle)
    assert result['safe_read_retry'] is True and result['execution_started'] is False
    store.acquire_lease(spec.task_id, 'worker')
    result = RecoveryService(store, Inspector()).inspect(spec.task_id, handle)
    assert result['safe_read_retry'] is False and result['reason'] == 'existing_owner_requires_resource_inspection'


def test_terminal_task_is_never_advised_to_resume(owned_workspace, tmp_path):
    store, spec, handle = persisted(owned_workspace, tmp_path)
    store.transition(spec.task_id, 0, 'cancelled')

    class Inspector:
        def inspect(self, handle, actions):
            pytest.fail('terminal task cannot reach retry inspector')

    result = RecoveryService(store, Inspector()).inspect(spec.task_id, handle)
    assert result['reason'] == 'already_terminal' and result['safe_read_retry'] is False


def test_explicit_database_cli_register_show_cancel_and_inspect(owned_workspace, tmp_path, capsys):
    import json

    from mendtrace import cli

    _, spec, handle = owned_workspace
    database = tmp_path / 'state.sqlite'
    common = ['--task-id', spec.task_id, '--managed-root', str(handle.manager_root), '--database', str(database)]

    def call(action, *extra):
        cli.main(['task', action, *common, *extra])
        return json.loads(capsys.readouterr().out)

    assert call('register')['state'] == 'created'
    assert call('show')['row_version'] == 0
    assert call('resume', '--inspect')['execution_started'] is False
    assert call('cancel')['cancellation'] == 'cancel_requested'
    assert call('show')['cancel_requested'] == 1
    assert call('resume', '--inspect')['reason'] == 'cancellation_pending'
    assert not (handle.root / 'artifacts').exists()
