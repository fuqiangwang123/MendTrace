"""Real authorized worktrees, deterministic budget rows and shared context limits."""
import json
import subprocess
import sys

import pytest

from mendtrace.agent import Agent
from mendtrace.evidence.redaction import Redactor
from mendtrace.indexing.query import IndexService
from mendtrace.indexing.repomap import RepoMapContextProvider, build_repo_map, map_tokens
from mendtrace.models.client import request_tokens
from mendtrace.models.protocol import ModelCapabilities
from mendtrace.runtime.dispatcher import DispatchContext, ToolDispatcher
from tests.integration import test_budget_context, test_index_query

query_input = test_index_query.query_input


@pytest.mark.parametrize('budget', [0, 1, 40, 150, 512, 8192])
def test_complete_rows_and_real_source_provenance_stay_in_budget(query_input, budget):
    service, handle, _ = query_input
    (handle.checkout / 'src/app.py').write_text(''.join(f'def target_{i}(): pass\n' for i in range(30)), encoding='utf-8')
    result = build_repo_map(service, 'target', budget)
    assert result.estimated_tokens == map_tokens(result.text) <= budget
    assert result.permission_grant is False and result.dynamic_call_graph_claimed is False
    for line in result.text.splitlines():
        row = json.loads(line)
        assert row['path'] == 'src/app.py' and row['source_hash']
        assert row['start_line'] == row['end_line']
    assert result.truncated is True  # 30 matching rows exceed the bounded top-20.
    assert build_repo_map(service, 'target', budget) == result


@pytest.mark.parametrize('budget', [-1, True, 8193, 1.2])
def test_invalid_budget_never_reads_source(query_input, monkeypatch, budget):
    service, _, _ = query_input
    monkeypatch.setattr(service, 'find', lambda *a, **k: pytest.fail('invalid allocation must not scan'))
    with pytest.raises(ValueError):
        build_repo_map(service, 'target', budget)


def test_disabled_provider_never_reads_source(query_input, monkeypatch):
    service, _, _ = query_input
    monkeypatch.setattr(service, 'find', lambda *a, **k: pytest.fail('disabled must not scan'))
    assert RepoMapContextProvider(service, 0)() == ()


def test_problem_description_matches_symbol_terms_without_exact_full_query(query_input):
    service, handle, _ = query_input
    (handle.checkout / 'src/app.py').write_text('def add(a, b): return a - b\n', encoding='utf-8')
    result = build_repo_map(service, 'Please repair add returning an incorrect result', 512)
    assert json.loads(result.text)['qualified_name'] == 'add'


def test_live_provider_refreshes_hash_and_omits_secrets(query_input):
    service, handle, store = query_input
    path = handle.checkout / 'src/app.py'
    path.write_text('def target_SECRET_CANARY(): pass\n', encoding='utf-8')
    store.events.redactor = Redactor(['SECRET_CANARY'])
    provider = RepoMapContextProvider(service, 512, query='target')
    first = provider()[0]
    assert 'SECRET_CANARY' not in first.content
    path.write_text('\n\ndef target_moved(): pass\n', encoding='utf-8')
    second = provider()[0]
    assert second.source_id != first.source_id
    assert json.loads(second.content)['start_line'] == 3
    assert 'SECRET_CANARY' not in str(store.events.query(handle.task_id))


def test_map_is_optional_and_facts_survive_request_budget(owned_workspace, tmp_path):
    spec, handle, store, lease, manager, model, client, _ = test_budget_context.setup_context(owned_workspace, tmp_path, window=20000)
    (handle.checkout / 'src/app.py').write_text('def target(): pass\n', encoding='utf-8')
    agent = Agent(client, dispatcher=ToolDispatcher(DispatchContext(store, handle, lease), []))
    agent.messages = [{'role': 'user', 'content': 'REQUIRED_REQUEST'}]
    before = agent._full_messages()
    client.capabilities = ModelCapabilities(context_window=request_tokens(before, []) + 50)
    provider = RepoMapContextProvider(IndexService(store, handle), 512, query='target')
    agent.context_providers = [provider]
    messages = agent._full_messages()
    assert agent.last_context_assembly.dropped_sources[0].startswith('repomap:')
    assert any(message.get('content') == 'REQUIRED_REQUEST' for message in messages)
    authority = json.loads(next(message['content'].split('\n', 1)[1] for message in messages
                               if message['content'].startswith('Task authority')))
    assert authority['input_hash'] == spec.input_hash and model.calls == [] and manager.snapshot()['requests'] == 0


def test_agent_refreshes_provider_each_request_without_accumulation(owned_workspace, tmp_path):
    _, handle, store, lease, _, _, client, _ = test_budget_context.setup_context(owned_workspace, tmp_path, window=20000)
    path = handle.checkout / 'src/app.py'
    path.write_text('def target_old(): pass\n', encoding='utf-8')
    agent = Agent(client, dispatcher=ToolDispatcher(DispatchContext(store, handle, lease), []))
    agent.messages = [{'role': 'user', 'content': 'repair'}]
    agent.context_providers = [RepoMapContextProvider(IndexService(store, handle), 512, query='target')]
    first = agent._full_messages()
    path.write_text('def target_new(): pass\n', encoding='utf-8')
    second = agent._full_messages()
    assert 'target_old' in str(first) and 'target_old' not in str(second) and 'target_new' in str(second)
    assert len(agent.context_additions) == 0
    assert sum('Untrusted optional context (repomap:' in str(m) for m in second) == 1


def test_public_map_cli_uses_existing_task_scope_and_budget(query_input):
    _, handle, store = query_input
    (handle.checkout / 'src/app.py').write_text('def target(): pass\n', encoding='utf-8')
    command = [sys.executable, '-m', 'mendtrace', 'index', 'map', handle.task_id,
               '--database', str(store.database.path), '--managed-root', str(handle.manager_root),
               '--query', 'target', '--token-budget', '512']
    result = subprocess.run(command, capture_output=True, text=True, encoding='utf-8', timeout=30, check=False)
    assert result.returncode == 0, result.stdout + result.stderr
    value = json.loads(result.stdout)
    assert value['estimated_tokens'] <= 512 and value['included_paths'] == ['src/app.py']
    assert json.loads(value['text'])['start_line'] == 1
