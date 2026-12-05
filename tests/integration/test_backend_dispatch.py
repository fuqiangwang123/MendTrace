"""Fake backend proves dispatch logic only; actual Docker acceptance is separate."""
import json

import pytest

from mendtrace.execution.commands import RunCommandTool
from mendtrace.llm import ToolCall
from mendtrace.policy.paths import PolicyDenied
from mendtrace.runtime.contracts import ToolResult, ToolStatus
from mendtrace.runtime.dispatcher import DispatchContext, ToolDispatcher, native_bindings
from mendtrace.storage.database import Database
from mendtrace.tasks.store import TaskStore
from mendtrace.tools.read import ReadFileTool


class FakeBackend:
    def __init__(self, store, handle, lease):
        self.store, self.handle, self.lease, self.calls = store, handle, lease, []
    def resolve_command(self, command_id):
        if command_id != 'tests':
            raise PolicyDenied('unregistered_command')
    def invoke(self, name, identity, arguments):
        self.calls.append((name, identity, arguments))
        return ToolResult(tool_name=name, **{key: identity[key] for key in ('task_id', 'action_id', 'tool_call_id')},
                          status=ToolStatus.OK, summary='FAKE_LOGIC_ONLY')


def setup_dispatch(owned_workspace, tmp_path, tools):
    _, spec, handle = owned_workspace
    store = TaskStore(Database(tmp_path / 'facts.sqlite'))
    store.create(spec)
    store.transition(spec.task_id, 0, 'preparing')
    store.transition(spec.task_id, 1, 'ready')
    lease = store.acquire_lease(spec.task_id, 'worker', ttl=300)
    store.transition(spec.task_id, 2, 'running', lease=lease)
    backend = FakeBackend(store, handle, lease)
    dispatcher = ToolDispatcher(DispatchContext(store, handle, lease), native_bindings(tools), backend=backend)
    return spec, handle, store, backend, dispatcher


def resume(store, lease):
    task = store.get(lease.task_id)
    store.transition(lease.task_id, task['row_version'], 'ready')
    store.transition(lease.task_id, store.get(lease.task_id)['row_version'], 'running', lease=lease)


def test_controlled_native_read_uses_backend_and_virtual_path(owned_workspace, tmp_path, monkeypatch):
    tool = ReadFileTool()
    monkeypatch.setattr(tool, 'execute_result', lambda *args, **kwargs: pytest.fail('host tool fallback executed'))
    spec, _, _, backend, dispatcher = setup_dispatch(owned_workspace, tmp_path, [tool])
    result = dispatcher.dispatch(ToolCall('read', 'read_file', {'file_path': 'src/app.py'}))
    assert result.status == ToolStatus.OK and result.task_id == spec.task_id
    assert backend.calls[0][2] == {'file_path': 'src/app.py'}


def test_registered_command_approval_binds_candidate_hash_and_rejects_argv(owned_workspace, tmp_path):
    spec, handle, store, backend, dispatcher = setup_dispatch(owned_workspace, tmp_path, [RunCommandTool()])
    first = dispatcher.dispatch(ToolCall('ask', 'run_command', {'command_id': 'tests'}))
    assert first.status == ToolStatus.DENIED and backend.calls == []
    with store.database.transaction() as connection:
        request = connection.execute('SELECT * FROM approval_requests').fetchone()
        scope = json.loads(request['scope'])['operation']
        assert json.loads(scope)['command_id'] == 'tests' and '.' in json.loads(scope)['preconditions']
    dispatcher.approvals.decide(request['id'], approve=True)
    (handle.checkout / 'src/app.py').write_bytes(b'user changed candidate\n')
    resume(store, backend.lease)
    second = dispatcher.dispatch(ToolCall('new_candidate', 'run_command', {'command_id': 'tests'}))
    assert second.status == ToolStatus.DENIED and backend.calls == []
    invalid = dispatcher.dispatch(ToolCall('invalid', 'run_command', {'command_id': 'tests', 'argv': ['anything']}))
    assert invalid.status == ToolStatus.ERROR and backend.calls == []
    assert store.get(spec.task_id)['state'] == 'blocked'


def test_unknown_registered_command_never_reaches_backend(owned_workspace, tmp_path):
    _, _, _, backend, dispatcher = setup_dispatch(owned_workspace, tmp_path, [RunCommandTool()])
    assert dispatcher.dispatch(ToolCall('unknown', 'run_command', {'command_id': 'unknown'})).status == ToolStatus.DENIED
    assert backend.calls == []


def test_command_tool_without_backend_is_not_a_host_shell(owned_workspace, tmp_path):
    _, _, store, backend, _ = setup_dispatch(owned_workspace, tmp_path, [])
    with pytest.raises(PolicyDenied, match='backend_required'):
        ToolDispatcher(DispatchContext(store, backend.handle, backend.lease), native_bindings([RunCommandTool()]))
