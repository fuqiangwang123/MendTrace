"""Controlled policy tests use actual workspaces/SQLite and scripted models."""
from dataclasses import replace

import pytest

from mendtrace.agent import Agent
from mendtrace.demo import ScriptedLLM
from mendtrace.llm import LLMResponse, ToolCall
from mendtrace.policy.paths import PathMapper, PolicyDenied
from mendtrace.runtime.contracts import ToolStatus
from mendtrace.runtime.dispatcher import DispatchContext, ToolDispatcher, native_bindings
from mendtrace.storage.database import Database
from mendtrace.tasks.store import TaskStore
from mendtrace.tools.edit import EditFileTool
from mendtrace.tools.read import ReadFileTool
from mendtrace.tools.write import WriteFileTool


@pytest.fixture
def controlled(owned_workspace, tmp_path):
    _, spec, handle = owned_workspace
    store = TaskStore(Database(tmp_path / 'policy.sqlite'))
    store.create(spec)
    store.transition(spec.task_id, 0, 'preparing')
    store.transition(spec.task_id, 1, 'ready')
    lease = store.acquire_lease(spec.task_id, 'worker', ttl=300)
    store.transition(spec.task_id, 2, 'running', lease=lease)
    dispatcher = ToolDispatcher(DispatchContext(store, handle, lease), native_bindings([ReadFileTool(), WriteFileTool(), EditFileTool()]))
    return dispatcher, spec, handle


def resume_after_approval(dispatcher):
    store, lease = dispatcher.context.store, dispatcher.context.lease
    task = store.get(lease.task_id)
    store.transition(lease.task_id, task['row_version'], 'ready')
    store.transition(lease.task_id, store.get(lease.task_id)['row_version'], 'running', lease=lease)


def approve_pending(dispatcher):
    with dispatcher.context.store.database.transaction() as connection:
        request = connection.execute("SELECT id FROM approval_requests WHERE state='pending'").fetchone()[0]
    dispatcher.approvals.decide(request, approve=True)
    resume_after_approval(dispatcher)


@pytest.mark.parametrize('path', ['../outside', '/absolute', 'C:/x', '\\\\host\\share', 'src/../tests/x.py',
                                   '.git/config', 'src/.env', 'tests/test_app.py', 'src/test_app.py', 'pyproject.toml'])
def test_rejected_paths_do_not_invoke_backend(controlled, path, monkeypatch):
    dispatcher, _, handle = controlled
    tool = dispatcher.bindings['write_file'].tool
    monkeypatch.setattr(tool, 'execute_result', lambda *args, **kwargs: pytest.fail('denied path reached backend'))
    result = dispatcher.dispatch(ToolCall('bad', 'write_file', {'file_path': path, 'content': 'bad'}))
    assert result.status == ToolStatus.DENIED
    assert (handle.checkout / 'src/app.py').read_bytes() == b'value = 1\n'


def test_approval_binds_parameters_policy_task_and_file_preconditions(controlled):
    dispatcher, spec, handle = controlled
    args = {'file_path': 'src/app.py', 'content': 'value = 2\n'}
    result = dispatcher.dispatch(ToolCall('ask', 'write_file', args))
    assert result.status == ToolStatus.DENIED and result.summary.startswith('approval_required:')
    assert dispatcher.context.store.get(spec.task_id)['state'] == 'blocked'
    approve_pending(dispatcher)
    result = dispatcher.dispatch(ToolCall('approved', 'write_file', args))
    assert result.status == ToolStatus.OK
    assert (handle.checkout / 'src/app.py').read_bytes() == b'value = 2\n'
    # Same arguments but the file state changed, so the previous grant is no longer valid.
    result = dispatcher.dispatch(ToolCall('changed-file', 'write_file', args))
    assert result.status == ToolStatus.DENIED


def test_plan_overrides_previously_approved_write(controlled):
    dispatcher, _, handle = controlled
    args = {'file_path': 'src/app.py', 'content': 'value = 2\n'}
    dispatcher.dispatch(ToolCall('ask', 'write_file', args))
    approve_pending(dispatcher)
    result = dispatcher.dispatch(ToolCall('plan', 'write_file', args), plan_mode=True)
    assert result.status == ToolStatus.DENIED and result.summary == 'plan_read_only'
    assert (handle.checkout / 'src/app.py').read_bytes() == b'value = 1\n'


@pytest.mark.parametrize('change', ['arguments', 'policy'])
def test_changed_operation_needs_fresh_approval(controlled, change):
    dispatcher, _, handle = controlled
    args = {'file_path': 'src/app.py', 'content': 'approved'}
    dispatcher.dispatch(ToolCall('ask', 'write_file', args))
    approve_pending(dispatcher)
    if change == 'arguments':
        args = {**args, 'content': 'different'}
    else:
        dispatcher.policy.version = '2'
    result = dispatcher.dispatch(ToolCall('new-operation', 'write_file', args))
    assert result.status == ToolStatus.DENIED
    assert (handle.checkout / 'src/app.py').read_bytes() == b'value = 1\n'


def test_read_result_identity_and_duplicate_call_not_replayed(controlled):
    dispatcher, spec, _ = controlled
    call = ToolCall('read', 'read_file', {'file_path': 'src/app.py'})
    result = dispatcher.dispatch(call)
    assert result.status == ToolStatus.OK and result.task_id == spec.task_id and result.action_id
    assert dispatcher.context.store.actions(spec.task_id)[0]['state'] == 'succeeded'
    assert dispatcher.dispatch(call).status == ToolStatus.DENIED


def test_agent_single_and_multiple_calls_share_one_serial_boundary(controlled):
    dispatcher, _, _ = controlled
    class Model(ScriptedLLM):
        def __init__(self):
            self.responses = iter([LLMResponse(tool_calls=[ToolCall('one', 'read_file', {'file_path': 'src/app.py'}),
                                                           ToolCall('two', 'read_file', {'file_path': 'src/app.py'})]),
                                   LLMResponse(tool_calls=[ToolCall('unknown', 'mcp__unknown__run', {})]), LLMResponse(content='done')])

        def chat(self, **kwargs):
            return next(self.responses)

    agent = Agent(Model(), dispatcher=dispatcher)
    assert agent.chat('read') == 'done'
    assert list(agent.tool_results) == ['one', 'two', 'unknown']
    assert agent.tool_results['unknown'].status == ToolStatus.DENIED
    assert len(dispatcher.context.store.actions(dispatcher.context.lease.task_id)) == 2


def test_case_alias_and_hardlink_are_refused(controlled, tmp_path):
    import os

    dispatcher, spec, handle = controlled
    mapper = PathMapper(handle, spec)
    with pytest.raises(PolicyDenied):
        mapper.resolve('src/APP.py')
    outside = tmp_path / 'outside'
    outside.write_bytes(b'outside')
    os.link(outside, handle.checkout / 'src/link.py')
    assert dispatcher.dispatch(ToolCall('link', 'read_file', {'file_path': 'src/link.py'})).status == ToolStatus.DENIED


def test_mismatched_context_and_raw_hook_cannot_start(controlled):
    dispatcher, _, handle = controlled
    with pytest.raises(ValueError):
        Agent(object(), dispatcher=dispatcher, hooks=object())
    dispatcher.context = replace(dispatcher.context, handle=replace(handle, input_hash='0' * 64))
    assert dispatcher.dispatch(ToolCall('wrong', 'read_file', {'file_path': 'src/app.py'})).status == ToolStatus.DENIED


def test_untrusted_extension_never_starts_a_process(monkeypatch):
    from mendtrace.policy import extensions

    monkeypatch.setattr(extensions, 'MCPClient', lambda *a, **k: pytest.fail('unknown server started'))
    with pytest.raises(PolicyDenied):
        extensions.TrustedExtensions().open('unknown')


def test_trusted_stdio_environment_and_close_are_explicit(tmp_path, monkeypatch):
    import sys

    from mendtrace.policy.extensions import TrustedExtensions, TrustedServer
    from tests.test_mcp import FAKE_SERVER

    script = tmp_path / 'server.py'
    script.write_text(FAKE_SERVER.replace('"echo: " + args["text"]',
                                         'os.environ.get("PRIVATE_CANARY", "absent")'), encoding='utf-8')
    monkeypatch.setenv('PRIVATE_CANARY', 'fake-hidden-value')
    server = TrustedServer('trusted', sys.executable, (str(script),), frozenset({'echo'}))
    with TrustedExtensions([server]) as extensions:
        bindings = extensions.open('trusted')
        assert len(bindings) == 1 and bindings[0].external is True
        client = extensions.clients['trusted']
        assert client.call_tool('echo', {'text': 'hello'}) == 'absent'
    assert client._proc.poll() is not None
    assert client._proc.stdin.closed and client._proc.stdout.closed


@pytest.mark.parametrize('fault', ['duplicate_name', 'schema', 'missing_tool'])
def test_extension_assembly_failure_closes_the_started_process(tmp_path, monkeypatch, fault):
    import sys

    from mendtrace.policy import extensions as module
    from mendtrace.policy.extensions import TrustedExtensions, TrustedServer
    from tests.test_mcp import FAKE_SERVER

    source = FAKE_SERVER
    if fault == 'schema':
        source = source.replace('"inputSchema": {"type": "object"', '"inputSchema": {"type": "invalid"')
    script = tmp_path / 'server.py'
    script.write_text(source, encoding='utf-8')
    clients = []
    original = module.MCPClient

    def record(*args, **kwargs):
        client = original(*args, **kwargs)
        clients.append(client)
        return client

    monkeypatch.setattr(module, 'MCPClient', record)
    expected = 'missing' if fault == 'missing_tool' else 'echo'
    catalog = TrustedExtensions([TrustedServer('trusted', sys.executable, (str(script),), frozenset({expected}))])
    with pytest.raises(ValueError):
        catalog.open('trusted', occupied={'mcp__trusted__echo'} if fault == 'duplicate_name' else ())
    assert clients and clients[0]._proc.poll() is not None and not catalog.clients


def test_registered_stdio_timeout_is_bounded_and_parent_is_closed(tmp_path):
    import sys

    from mendtrace.mcp import MCPError
    from mendtrace.policy.extensions import TrustedExtensions, TrustedServer
    from tests.test_mcp import FAKE_SERVER

    script = tmp_path / 'server.py'
    script.write_text(FAKE_SERVER, encoding='utf-8')
    with TrustedExtensions([TrustedServer('trusted', sys.executable, (str(script),), frozenset({'stall'}), timeout=0.03)]) as catalog:
        catalog.open('trusted')
        client = catalog.clients['trusted']
        with pytest.raises(MCPError):
            client.call_tool('stall', {})
    assert client._proc.poll() is not None


def test_cancelled_controlled_call_still_enters_dispatcher(controlled):
    dispatcher, spec, _ = controlled
    dispatcher.context.store.request_cancel(spec.task_id)
    agent = Agent(object(), dispatcher=dispatcher)
    result = agent._exec_tool_result(ToolCall('cancel', 'read_file', {'file_path': 'src/app.py'}))
    assert result.status == ToolStatus.CANCELLED and 'cancel' in dispatcher._calls


def test_expired_approval_needs_a_new_decision(controlled):
    from mendtrace.policy.approvals import ApprovalService

    dispatcher, _, handle = controlled
    now = [100.0]
    dispatcher.approvals = ApprovalService(dispatcher.context.store.database, clock=lambda: now[0], ttl=1)
    args = {'file_path': 'src/app.py', 'content': 'replacement'}
    dispatcher.dispatch(ToolCall('ask', 'write_file', args))
    approve_pending(dispatcher)
    now[0] = 102.0
    result = dispatcher.dispatch(ToolCall('expired', 'write_file', args))
    assert result.status == ToolStatus.DENIED
    assert (handle.checkout / 'src/app.py').read_bytes() == b'value = 1\n'


def test_approval_cannot_be_used_by_another_task(controlled):
    dispatcher, spec, _ = controlled
    args = {'file_path': 'src/app.py', 'content': 'replacement'}
    _, task, mapper = dispatcher._facts()
    decision = dispatcher.policy.evaluate(task, spec, dispatcher.bindings['write_file'], args, mapper)
    request = dispatcher.approvals.request(spec.task_id, decision, dispatcher.policy.version)
    dispatcher.approvals.decide(request, approve=True)
    assert dispatcher.approvals.approved(spec.task_id, decision, dispatcher.policy.version)
    assert not dispatcher.approvals.approved('different-task', decision, dispatcher.policy.version)


def test_declarative_hook_proposals_cannot_bypass_approval(controlled):
    from mendtrace.policy.hooks import TrustedHooks

    dispatcher, spec, handle = controlled
    hooks = TrustedHooks()
    args = {'file_path': 'src/app.py', 'content': 'proposed'}
    hooks.register('after-read', after_tool='read_file', tool='write_file', arguments=args)
    args['file_path'] = '../outside'  # Registration already froze its own JSON snapshot.
    dispatcher.hooks = hooks
    result = dispatcher.dispatch(ToolCall('parent', 'read_file', {'file_path': 'src/app.py'}))
    assert result.status == ToolStatus.OK and len(dispatcher.hook_results) == 1
    assert dispatcher.hook_results[0][2].status == ToolStatus.DENIED
    assert dispatcher.hook_results[0][2].summary.startswith('approval_required:')
    assert dispatcher.context.store.get(spec.task_id)['state'] == 'blocked'
    assert (handle.checkout / 'src/app.py').read_bytes() == b'value = 1\n'


def test_controlled_write_preserves_crlf_via_owned_edit_path(controlled):
    dispatcher, _, handle = controlled
    target = handle.checkout / 'src/app.py'
    target.write_bytes(b'value = 1\r\n')
    args = {'file_path': 'src/app.py', 'content': 'value = 3\n'}
    dispatcher.dispatch(ToolCall('ask', 'write_file', args))
    approve_pending(dispatcher)
    assert dispatcher.dispatch(ToolCall('write', 'write_file', args)).status == ToolStatus.OK
    assert target.read_bytes() == b'value = 3\r\n'


def test_invalid_native_capability_metadata_is_refused(controlled):
    from mendtrace.policy.engine import ToolBinding

    dispatcher, _, _ = controlled
    with pytest.raises(PolicyDenied):
        ToolDispatcher(dispatcher.context, [ToolBinding(WriteFileTool())])


def test_user_edit_after_intent_is_not_overwritten(controlled, monkeypatch):
    dispatcher, spec, handle = controlled
    args = {'file_path': 'src/app.py', 'content': 'approved content'}
    dispatcher.dispatch(ToolCall('ask', 'write_file', args))
    approve_pending(dispatcher)
    store = dispatcher.context.store
    real_begin = store.begin_action

    def edit_after_intent(*arguments, **kwargs):
        action = real_begin(*arguments, **kwargs)
        (handle.checkout / 'src/app.py').write_bytes(b'user draft\n')
        return action

    monkeypatch.setattr(store, 'begin_action', edit_after_intent)
    result = dispatcher.dispatch(ToolCall('conflict', 'write_file', args))
    assert result.status == ToolStatus.DENIED
    assert (handle.checkout / 'src/app.py').read_bytes() == b'user draft\n'
    assert store.actions(spec.task_id)[0]['state'] == 'denied'


def test_legacy_yes_permission_does_not_bypass_controlled_plan(controlled):
    dispatcher, _, handle = controlled

    class LegacyPermission:
        def check(self, *args):
            pytest.fail('controlled calls must not consult the legacy yes gate')

    model = ScriptedLLM([LLMResponse(tool_calls=[ToolCall('plan-write', 'write_file',
                          {'file_path': 'src/app.py', 'content': 'bad'})]), LLMResponse(content='done')])
    agent = Agent(model, dispatcher=dispatcher, permission=LegacyPermission())
    agent.plan_mode = True
    assert agent.chat('try') == 'done'
    assert agent.tool_results['plan-write'].status == ToolStatus.DENIED
    assert (handle.checkout / 'src/app.py').read_bytes() == b'value = 1\n'


def test_cli_lists_and_records_exact_approval_without_starting_execution(controlled, capsys):
    import json

    from mendtrace import cli

    dispatcher, spec, handle = controlled
    denied = dispatcher.dispatch(ToolCall('ask', 'write_file', {'file_path': 'src/app.py', 'content': 'approved'}))
    assert denied.status == ToolStatus.DENIED
    database = str(dispatcher.context.store.database.path)
    cli.main(['task', 'approvals', '--task-id', spec.task_id, '--database', database])
    requests = json.loads(capsys.readouterr().out)['requests']
    assert len(requests) == 1 and requests[0]['state'] == 'pending'
    cli.main(['task', 'approve', '--request-id', requests[0]['id'], '--decision', 'approved', '--database', database])
    result = json.loads(capsys.readouterr().out)
    assert result['decision'] == 'approved' and result['execution_started'] is False
    assert dispatcher.context.store.get(spec.task_id)['state'] == 'blocked'
    assert (handle.checkout / 'src/app.py').read_bytes() == b'value = 1\n'


def test_blocked_task_does_not_start_another_model_request(controlled):
    dispatcher, _, _ = controlled
    dispatcher.dispatch(ToolCall('ask', 'write_file', {'file_path': 'src/app.py', 'content': 'proposal'}))

    class Model:
        def chat(self, **kwargs):
            pytest.fail('blocked task made another model request')

    agent = Agent(Model(), dispatcher=dispatcher)
    assert agent.chat('continue').startswith('Task is not executable')
