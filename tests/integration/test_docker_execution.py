"""Opt-in REAL Linux Docker tests. Required-Docker CI must fail rather than skip."""
import threading
import time

import pytest

from mendtrace.execution.commands import RunCommandTool
from mendtrace.execution.docker import DockerBackend
from mendtrace.execution.profiles import ExecutionProfile, RegisteredCommand
from mendtrace.llm import ToolCall
from mendtrace.runtime.contracts import ToolStatus
from mendtrace.runtime.dispatcher import DispatchContext, ToolDispatcher, native_bindings
from mendtrace.tools.edit import EditFileTool
from mendtrace.tools.read import ReadFileTool


def make_backend(owned_workspace, tmp_path, docker_cli, docker_image, commands=(), timeout=15):
    from mendtrace.storage.database import Database
    from mendtrace.tasks.store import TaskStore
    _, spec, handle = owned_workspace
    store = TaskStore(Database(tmp_path / 'docker.sqlite'))
    store.create(spec)
    store.transition(spec.task_id, 0, 'preparing')
    store.transition(spec.task_id, 1, 'ready')
    lease = store.acquire_lease(spec.task_id, 'worker', ttl=300)
    store.transition(spec.task_id, 2, 'running', lease=lease)
    profile = ExecutionProfile('exec', docker_image, tuple(commands), command_timeout=timeout)
    backend = DockerBackend(store, handle, lease, profile, cli=docker_cli)
    dispatcher = ToolDispatcher(DispatchContext(store, handle, lease),
                                native_bindings([ReadFileTool(), EditFileTool(), RunCommandTool()]), backend=backend)
    return backend, dispatcher


def approved(dispatcher, name, arguments):
    denied = dispatcher.dispatch(ToolCall('ask-' + name, name, arguments))
    assert denied.status == ToolStatus.DENIED
    store, lease = dispatcher.context.store, dispatcher.context.lease
    with store.database.transaction() as connection:
        request = connection.execute("SELECT id FROM approval_requests WHERE state='pending'").fetchone()[0]
    dispatcher.approvals.decide(request, approve=True)
    store.transition(lease.task_id, store.get(lease.task_id)['row_version'], 'ready')
    store.transition(lease.task_id, store.get(lease.task_id)['row_version'], 'running', lease=lease)
    return dispatcher.dispatch(ToolCall('approved-' + name, name, arguments))


def assert_removed(backend):
    resources = backend.inspect()
    assert resources and all(row['state'] == 'removed' for row in resources)
    for row in resources:
        assert backend._owned_ids(row) == []
    assert backend.last_inspection['running'] is False


def test_real_worker_read_edit_and_canonical_promotion(owned_workspace, tmp_path, docker_cli, docker_image):
    backend, dispatcher = make_backend(owned_workspace, tmp_path, docker_cli, docker_image)
    result = dispatcher.dispatch(ToolCall('read', 'read_file', {'file_path': 'src/app.py'}))
    assert result.status == ToolStatus.OK and result.summary == '1\tvalue = 1'
    assert_removed(backend)
    result = approved(dispatcher, 'edit_file', {'file_path': 'src/app.py', 'old_string': 'value = 1', 'new_string': 'value = 2'})
    assert result.status == ToolStatus.OK
    assert (backend.handle.checkout / 'src/app.py').read_bytes() == b'value = 2\n'
    assert (owned_workspace[0] / 'src/app.py').read_bytes() == b'value = 1\n'
    assert_removed(backend)


@pytest.mark.parametrize('exit_code', [0, 3])
def test_real_registered_command_reports_actual_nonzero_exit(owned_workspace, tmp_path, docker_cli, docker_image, exit_code):
    command = RegisteredCommand('fixed', ('python', '-I', '-B', '-c', f"import sys; print('observed'); sys.exit({exit_code})"))
    backend, dispatcher = make_backend(owned_workspace, tmp_path, docker_cli, docker_image, [command])
    result = approved(dispatcher, 'run_command', {'command_id': 'fixed'})
    assert result.status == (ToolStatus.OK if exit_code == 0 else ToolStatus.ERROR)
    assert result.exit_code == exit_code and 'observed' in result.stdout_preview
    assert_removed(backend)


def test_real_timeout_stops_child_processes(owned_workspace, tmp_path, docker_cli, docker_image):
    command = RegisteredCommand('sleep', ('python', '-I', '-B', '-c',
                                "import subprocess,time; subprocess.Popen(['python','-c','import time;time.sleep(60)']); print('started',flush=True);time.sleep(60)"))
    backend, dispatcher = make_backend(owned_workspace, tmp_path, docker_cli, docker_image, [command], timeout=1)
    result = approved(dispatcher, 'run_command', {'command_id': 'sleep'})
    assert result.status == ToolStatus.TIMEOUT
    assert backend.store.get(backend.lease.task_id)['state'] == 'stopped'
    assert_removed(backend)


def test_real_persistent_cancel_closes_owned_container(owned_workspace, tmp_path, docker_cli, docker_image):
    command = RegisteredCommand('sleep', ('python', '-I', '-B', '-c', "import time; print('started',flush=True);time.sleep(60)"))
    backend, dispatcher = make_backend(owned_workspace, tmp_path, docker_cli, docker_image, [command])
    def cancel_when_running():
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            if any(row['state'] == 'running' for row in backend.inspect()):
                backend.store.request_cancel(backend.lease.task_id)
                return
            time.sleep(0.05)
    cancel = threading.Thread(target=cancel_when_running, daemon=True)
    cancel.start()
    result = approved(dispatcher, 'run_command', {'command_id': 'sleep'})
    cancel.join(timeout=5)
    assert result.status == ToolStatus.CANCELLED
    assert backend.store.get(backend.lease.task_id)['state'] == 'cancelled'
    assert_removed(backend)
