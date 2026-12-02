"""Promoting container output needs current ownership and cancellation checks."""
import pytest

from mendtrace.execution.paths import MountPlan
from mendtrace.tasks.lifecycle import StateConflict
from tests.integration.test_docker_execution import approved, assert_removed, make_backend


@pytest.mark.parametrize('interruption', ['fenced', 'cancelled'])
def test_real_worker_cannot_promote_after_ownership_or_cancellation_changes(owned_workspace, tmp_path, docker_cli, docker_image, monkeypatch, interruption):
    backend, dispatcher = make_backend(owned_workspace, tmp_path, docker_cli, docker_image)
    original = MountPlan.resulting_files
    injected = False
    def interrupt_after_worker_output(plan):
        nonlocal injected
        files = original(plan)
        if not injected:
            injected = True
            if interruption == 'fenced':
                with backend.store.database.transaction() as connection:
                    connection.execute('UPDATE execution_leases SET generation=generation+1 WHERE task_id=?', (backend.lease.task_id,))
            else:
                backend.store.request_cancel(backend.lease.task_id)
        return files
    monkeypatch.setattr(MountPlan, 'resulting_files', interrupt_after_worker_output)
    if interruption == 'fenced':
        with pytest.raises(StateConflict):
            approved(dispatcher, 'edit_file', {'file_path': 'src/app.py', 'old_string': 'value = 1', 'new_string': 'value = 2'})
    else:
        result = approved(dispatcher, 'edit_file', {'file_path': 'src/app.py', 'old_string': 'value = 1', 'new_string': 'value = 2'})
        assert result.status.value == 'cancelled'
    assert injected
    assert (backend.handle.checkout / 'src/app.py').read_bytes() == b'value = 1\n'
    assert (owned_workspace[0] / 'src/app.py').read_bytes() == b'value = 1\n'
    assert_removed(backend)
