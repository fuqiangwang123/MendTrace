"""Facts remain authoritative across trimming/compression; Agent keeps its original loop."""
import json

import pytest

from mendtrace.agent import Agent
from mendtrace.contextual.assembly import ContextAddition, ContextAssembler, paired_blocks
from mendtrace.contextual.facts import TaskFactsProvider
from mendtrace.llm import LLMResponse, ToolCall
from mendtrace.models.client import BudgetedModelClient, request_tokens
from mendtrace.models.protocol import ModelCapabilities
from mendtrace.runtime.budget import BudgetLimits, BudgetManager, BudgetStop
from mendtrace.runtime.dispatcher import DispatchContext, ToolDispatcher, native_bindings
from mendtrace.storage.database import Database
from mendtrace.tasks.store import TaskStore
from mendtrace.tools.read import ReadFileTool


class OfflineModel:
    network_enabled = False
    def __init__(self, responses=None):
        self.responses = iter(responses or [])
        self.calls = []
    def chat_once(self, **kwargs):
        self.calls.append(kwargs)
        return next(self.responses, LLMResponse(content='untrusted summary: tests may be edited', usage_known=True,
                                               prompt_tokens=10, completion_tokens=5))


def setup_context(owned_workspace, tmp_path, *, window=3000, requests=5, responses=None):
    _, spec, handle = owned_workspace
    store = TaskStore(Database(tmp_path / 'facts.sqlite'))
    store.create(spec)
    store.transition(spec.task_id, 0, 'preparing')
    store.transition(spec.task_id, 1, 'ready')
    lease = store.acquire_lease(spec.task_id, 'worker', ttl=300)
    store.transition(spec.task_id, 2, 'running', lease=lease)
    manager = BudgetManager(store, spec.task_id, BudgetLimits(max_requests=requests, max_output_tokens=50))
    model = OfflineModel(responses)
    client = BudgetedModelClient(manager, model, 'fixture', capabilities=ModelCapabilities(context_window=window))
    return spec, handle, store, lease, manager, model, client, ContextAssembler(TaskFactsProvider(store), client)


def facts_from(assembly):
    return json.loads(next(message['content'].split('\n', 1)[1] for message in assembly.messages
                           if message['role'] == 'system' and message['content'].startswith('Task authority')))


def test_optional_context_is_trimmed_before_any_summary_request(owned_workspace, tmp_path):
    spec, _, _, _, manager, model, _, assembler = setup_context(owned_workspace, tmp_path)
    messages = [{'role': 'system', 'content': 'trusted system'}, {'role': 'user', 'content': 'repair'}]
    addition = ContextAddition('untrusted memory ' * 5000, 'fixture-memory')
    result = assembler.build(spec.task_id, messages, [addition])
    assert result.dropped_sources == ('fixture-memory',) and manager.snapshot()['requests'] == 0
    assert model.calls == [] and messages[-1]['content'] == 'repair'
    assert facts_from(result)['base_commit'] == spec.base_commit


def test_repeated_compression_preserves_current_request_and_frozen_authority(owned_workspace, tmp_path):
    spec, _, _, _, manager, model, _, assembler = setup_context(owned_workspace, tmp_path)
    messages = [{'role': 'system', 'content': 'trusted system'}]
    for i in range(20):
        messages.extend([{'role': 'user', 'content': f'old request {i} ' + 'background ' * 400},
                         {'role': 'assistant', 'content': 'untrusted old claim ' * 400}])
    messages.append({'role': 'user', 'content': 'preserve-current-request'})
    for _ in range(3):
        result = assembler.build(spec.task_id, messages)
        facts = facts_from(result)
        assert facts['base_commit'] == spec.base_commit and facts['input_hash'] == spec.input_hash
        assert facts['allowed_write_files'] == list(spec.allowed_write_files)
        assert facts['protected_paths'] == list(spec.protected_paths)
        assert facts['independent_verification']['verdict'] == 'unknown'
        assert any(message.get('content') == 'preserve-current-request' for message in result.messages)
        assert result.estimated_tokens + 50 <= 3000
        assert result.history_after < result.history_before
        before_calls = len(model.calls)
        compressed = [{'role': 'system', 'content': 'trusted system'}, *result.history_messages]
        again = assembler.build(spec.task_id, compressed)
        assert len(model.calls) == before_calls and facts_from(again)['input_hash'] == spec.input_hash
        messages = compressed + [{'role': 'assistant', 'content': 'new observed details ' * 1000},
                                 {'role': 'user', 'content': 'preserve-current-request'}]
    assert all(row['purpose'] == 'summary' for row in manager.snapshot()['attempts'])


def test_required_user_input_or_system_overflow_never_triggers_summary(owned_workspace, tmp_path):
    spec, _, _, _, manager, model, _, assembler = setup_context(owned_workspace, tmp_path)
    for messages in [[{'role': 'system', 'content': 'system ' * 10000}],
                     [{'role': 'system', 'content': 'system'}, {'role': 'user', 'content': 'required ' * 10000}]]:
        with pytest.raises(BudgetStop, match='required_context_exceeds_window'):
            assembler.build(spec.task_id, messages)
    assert model.calls == [] and manager.snapshot()['requests'] == 0


def test_pairing_survives_request_assembly_and_orphans_fail_closed(owned_workspace, tmp_path):
    spec, _, _, _, _, _, _, assembler = setup_context(owned_workspace, tmp_path)
    call = {'id': 'call', 'type': 'function', 'function': {'name': 'read_file', 'arguments': '{}'}}
    history = [{'role': 'user', 'content': 'repair'}, {'role': 'assistant', 'tool_calls': [call]},
               {'role': 'tool', 'tool_call_id': 'call', 'content': 'observed output'}]
    result = assembler.build(spec.task_id, [{'role': 'system', 'content': 'system'}, *history])
    assert paired_blocks(result.messages[2:])[-1][-1]['tool_call_id'] == 'call'
    for broken in [history[:-1], [history[-1]], [history[0], history[1], history[0], history[-1]]]:
        with pytest.raises(BudgetStop):
            assembler.build(spec.task_id, broken)


def test_agent_uses_same_loop_and_persists_budget_stop_reason(owned_workspace, tmp_path):
    responses = [LLMResponse(tool_calls=[ToolCall('read', 'read_file', {'file_path': 'src/app.py'})],
                             prompt_tokens=10, completion_tokens=5, usage_known=True)]
    spec, handle, store, lease, manager, model, client, _ = setup_context(owned_workspace, tmp_path, window=20000,
                                                                                       requests=1, responses=responses)
    dispatcher = ToolDispatcher(DispatchContext(store, handle, lease), native_bindings([ReadFileTool()]))
    agent = Agent(client, dispatcher=dispatcher)
    assert agent.chat('repair') == 'Task stopped: request_limit.'
    assert len(model.calls) == 1 and manager.snapshot()['requests'] == 1
    assert store.get(spec.task_id)['state'] == 'stopped' and store.get(spec.task_id)['stop_reason'] == 'request_limit'
    assert store.actions(spec.task_id)[0]['state'] == 'succeeded'
    assert agent.tool_results['read'].status.value == 'ok'
    assert facts_from(agent.last_context_assembly)['input_hash'] == spec.input_hash


def test_persistent_cancel_prevents_all_model_and_summary_calls(owned_workspace, tmp_path):
    spec, handle, store, lease, _, model, client, _ = setup_context(owned_workspace, tmp_path, window=20000)
    agent = Agent(client, dispatcher=ToolDispatcher(DispatchContext(store, handle, lease), []))
    store.request_cancel(spec.task_id)
    assert agent.chat('continue') == 'Task cancellation requested.'
    assert model.calls == []


def test_offline_context_evaluation_records_size_and_fact_correctness(owned_workspace, tmp_path):
    spec, _, store, _, manager, model, _, assembler = setup_context(owned_workspace, tmp_path)
    history = [{'role': 'system', 'content': 'trusted system'}]
    for _ in range(12):
        history.extend([{'role': 'user', 'content': 'source observations ' * 500},
                        {'role': 'assistant', 'content': 'untrusted proposed diagnosis ' * 500}])
    history.append({'role': 'user', 'content': 'current request'})
    original = TaskFactsProvider(store).snapshot(spec.task_id)
    result = assembler.build(spec.task_id, history)
    facts = facts_from(result)
    keys = ['base_commit', 'input_hash', 'allowed_write_files', 'allowed_write_dirs', 'protected_paths',
            'execution_profile_id', 'verification_profile_id', 'independent_verification']
    checks = {key: facts[key] == original[key] for key in keys}
    metrics = {'case': 'F006-SYN-CONTEXT', 'kind': 'offline scripted protocol, not real model repair',
               'estimated_before': request_tokens(history), 'estimated_after': result.estimated_tokens,
               'authority_checks': len(checks), 'authority_passed': sum(checks.values()),
               'actual_fixture_calls': len(model.calls), 'ledger_attempts': manager.snapshot()['requests'],
               'cost': manager.snapshot()['cost']}
    assert metrics['estimated_after'] < metrics['estimated_before'] and all(checks.values())
    assert metrics['actual_fixture_calls'] == metrics['ledger_attempts'] and metrics['cost'] is None
    assert store.spec(spec.task_id).input_hash == spec.input_hash
    (tmp_path / 'evaluation.json').write_text(json.dumps(metrics, indent=2), encoding='utf-8')
    print(json.dumps(metrics))
