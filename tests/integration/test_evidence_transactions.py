"""Audit failures roll back facts and prevent newly authorized side effects."""
from dataclasses import replace

import pytest

from mendtrace.evidence.events import EventSink
from mendtrace.evidence.redaction import Redactor
from mendtrace.llm import ToolCall
from mendtrace.runtime.contracts import ToolResult, ToolStatus
from mendtrace.runtime.dispatcher import DispatchContext, ToolDispatcher, native_bindings
from mendtrace.storage.database import Database, StorageError
from mendtrace.tasks.store import TaskStore
from mendtrace.tools.read import ReadFileTool


def setup_store(tmp_path, spec):
    database = Database(tmp_path / 'facts.sqlite')
    sink = EventSink(database, redactor=Redactor(['fixture-credential']))
    store = TaskStore(database, events=sink)
    store.create(spec)
    store.transition(spec.task_id, 0, 'preparing')
    store.transition(spec.task_id, 1, 'ready')
    lease = store.acquire_lease(spec.task_id, 'worker', ttl=300)
    store.transition(spec.task_id, 2, 'running', lease=lease)
    return store, lease


def fail_on(sink, event_type, monkeypatch):
    original = sink.emit
    def emit(event, **kwargs):
        if event.type == event_type:
            raise StorageError('injected mandatory audit failure')
        return original(event, **kwargs)
    monkeypatch.setattr(sink, 'emit', emit)


def test_begin_audit_failure_prevents_dispatch_and_rolls_back_intent(owned_workspace, tmp_path, monkeypatch):
    _, spec, handle = owned_workspace
    store, lease = setup_store(tmp_path, spec)
    tool = ReadFileTool()
    monkeypatch.setattr(tool, 'execute_result', lambda *args, **kwargs: pytest.fail('audit failure executed backend'))
    dispatcher = ToolDispatcher(DispatchContext(store, handle, lease), native_bindings([tool]))
    fail_on(store.events, 'action.started', monkeypatch)
    with pytest.raises(StorageError):
        dispatcher.dispatch(ToolCall('call', 'read_file', {'file_path': 'src/app.py'}))
    assert store.actions(spec.task_id) == []
    assert not [row for row in store.events.query(spec.task_id) if row['type'] == 'action.started']


def test_result_audit_failure_keeps_committed_intent_unresolved(owned_workspace, tmp_path, monkeypatch):
    _, spec, _ = owned_workspace
    store, lease = setup_store(tmp_path, spec)
    action = store.begin_action(lease, 'call', 'a' * 64)
    fail_on(store.events, 'action.finished', monkeypatch)
    with pytest.raises(StorageError):
        store.finish_action(lease, action, ToolResult('call', 'read_file', task_id=spec.task_id, action_id=action, status=ToolStatus.OK))
    row = store.actions(spec.task_id)[0]
    assert row['state'] == 'running' and row['result_json'] is None
    assert [event['type'] for event in store.events.query(spec.task_id, action_id=action)] == ['action.started']


def test_action_identity_redacted_results_and_idempotent_finish(owned_workspace, tmp_path):
    _, spec, _ = owned_workspace
    store, lease = setup_store(tmp_path, spec)
    action = store.begin_action(lease, 'call', 'a' * 64)
    result = ToolResult('call', 'read_file', task_id=spec.task_id, action_id=action, status=ToolStatus.OK,
                        summary='fixture-credential ' + 'x' * 20000, stdout_preview='fixture-credential')
    saved = store.finish_action(lease, action, result)
    assert saved.truncated and len(saved.summary.encode()) <= 16384
    assert 'fixture-credential' not in saved.to_json()
    assert store.finish_action(lease, action, result) == saved
    events = store.events.query(spec.task_id, action_id=action)
    assert [event['type'] for event in events] == ['action.started', 'action.finished']
    assert all(event['tool_call_id'] == 'call' for event in events)
    assert events[-1]['payload']['status'] == 'ok'
    assert 'fixture-credential' not in store.actions(spec.task_id)[0]['result_json']
    with pytest.raises(ValueError):
        store.finish_action(lease, action, replace(result, summary='conflicting'))


def test_cancel_transaction_rolls_back_on_audit_failure(owned_workspace, tmp_path, monkeypatch):
    _, spec, _ = owned_workspace
    store, _ = setup_store(tmp_path, spec)
    before = store.get(spec.task_id)
    fail_on(store.events, 'task.cancel_requested', monkeypatch)
    with pytest.raises(StorageError):
        store.request_cancel(spec.task_id)
    assert store.get(spec.task_id) == before
