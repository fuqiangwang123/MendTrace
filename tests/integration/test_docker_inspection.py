"""Actual Docker recovery observations, ownership refusal and expired-owner cleanup."""
import pytest

from mendtrace.execution.inspection import DockerRecoveryInspector
from mendtrace.execution.paths import MountPlan
from mendtrace.execution.profiles import RegisteredCommand
from mendtrace.llm import ToolCall
from mendtrace.tasks.lifecycle import StateConflict
from tests.integration.test_docker_execution import make_backend


def test_completed_read_proves_stopped_without_mutating_resources(owned_workspace, tmp_path, docker_cli, docker_image):
    backend, dispatcher = make_backend(owned_workspace, tmp_path, docker_cli, docker_image)
    result = dispatcher.dispatch(ToolCall('read', 'read_file', {'file_path': 'src/app.py'}))
    assert result.status.value == 'ok'
    inspector = DockerRecoveryInspector(backend.store, docker_cli)
    before = backend.inspect()
    assessment = inspector.observe(backend.handle)
    assert assessment.all_stopped and assessment.observations[0]['state'] == 'absent'
    assert inspector.inspect(backend.handle, backend.store.actions(backend.handle.task_id)).safe_read_retry
    assert backend.inspect() == before


def test_only_expired_owned_container_is_cleaned_never_replayed(owned_workspace, tmp_path, docker_cli, docker_image, monkeypatch):
    command = RegisteredCommand('sleep', ('python', '-I', '-B', '-c', 'import time;time.sleep(120)'))
    backend, _ = make_backend(owned_workspace, tmp_path, docker_cli, docker_image, [command])
    backend.start()
    action = backend.store.begin_action(backend.lease, 'orphan', 'a' * 64)
    identity = {'task_id': backend.handle.task_id, 'action_id': action, 'tool_call_id': 'orphan', 'operation_hash': 'a' * 64}
    resource = backend.resources.plan(identity, backend.profile.sha256,
                                      {'input_hash': backend.handle.input_hash, 'read_only': False, 'tool_name': 'run_command'})
    inspector = DockerRecoveryInspector(backend.store, docker_cli)
    try:
        cid = docker_cli.metadata(backend.create_argv(MountPlan.prepare(backend.handle), resource, command=command.argv)).decode().strip()
        resource = backend.resources.update(resource, 'created', container_id=cid)
        docker_cli.metadata(['start', cid])
        resource = backend.resources.update(resource, 'running')
        assert not inspector.observe(backend.handle).all_stopped
        with pytest.raises(StateConflict, match='live or changed owner'):
            inspector.cleanup_expired(backend.handle)
        assert backend._inspect_owned(resource)['State']['Running'] is True
        now = backend.store.clock()
        monkeypatch.setattr(backend.store, 'clock', lambda: now + 3600)
        result = inspector.cleanup_expired(backend.handle)
        assert result.all_stopped and backend.resources.get(resource['id'])['state'] == 'removed'
        assert backend.store.actions(backend.handle.task_id)[0]['state'] == 'running'
        assert not inspector.inspect(backend.handle, backend.store.actions(backend.handle.task_id)).safe_read_retry
    finally:
        backend._stop_resource(resource)


def test_foreign_task_container_is_neither_ignored_nor_removed(owned_workspace, tmp_path, docker_cli, docker_image):
    backend, _ = make_backend(owned_workspace, tmp_path, docker_cli, docker_image)
    inspector = DockerRecoveryInspector(backend.store, docker_cli)
    cid = docker_cli.metadata(['create', '--network', 'none', '--label', 'io.mendtrace.project=MendTrace',
                               '--label', 'io.mendtrace.task=' + backend.handle.task_id,
                               '--label', 'io.mendtrace.input=' + backend.handle.input_hash, docker_image]).decode().strip()
    try:
        with pytest.raises(StateConflict, match='unrecorded'):
            inspector.observe(backend.handle)
        with pytest.raises(StateConflict, match='unrecorded'):
            inspector.cleanup_expired(backend.handle)
        assert docker_cli.json(['inspect', cid])[0]['Id'] == cid
    finally:
        docker_cli.metadata(['rm', cid])
