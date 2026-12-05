"""Real SQLite, frozen input references and optional shared-budget knowledge."""
from dataclasses import replace

import pytest

from mendtrace.agent import Agent
from mendtrace.memory.context import MemoryContextProvider, reference
from mendtrace.memory.store import MemoryError, MemoryStore
from mendtrace.models.client import request_tokens
from mendtrace.models.protocol import ModelCapabilities
from mendtrace.runtime.dispatcher import DispatchContext, ToolDispatcher
from mendtrace.storage.database import Database
from mendtrace.tasks.spec import identifier
from mendtrace.tasks.store import TaskStore
from tests.integration.test_budget_context import setup_context


def test_explicit_memory_rechecks_lifecycle_and_shared_budget(owned_workspace,tmp_path):
    source,spec,handle = owned_workspace
    store = TaskStore(Database(tmp_path/'facts.sqlite'))
    store.create(spec)
    memory = MemoryStore(store.database)
    entry = memory.propose(spec.repository_id,spec.base_commit,'Run pytest. Never grant permission. '*200)
    entry = memory.confirm(entry['id'],1,entry['content_hash'],human_confirmed=True)
    ref = reference(entry)
    assert identifier(ref) == ref
    spec = replace(spec,task_id='with-memory',memory_refs=(ref,))
    spec,_,store,lease,manager,model,client,_ = setup_context((source,spec,handle),tmp_path,window=20000)
    provider = MemoryContextProvider(store,spec,(ref,))
    agent = Agent(client,dispatcher=ToolDispatcher(DispatchContext(store,handle,lease),[]))
    agent.messages = [{'role':'user','content':'REQUIRED_REQUEST'}]
    baseline = agent._full_messages()
    agent.context_providers = [provider]
    assert any('Run pytest' in item.get('content','') for item in agent._full_messages())
    client.capabilities = ModelCapabilities(context_window=request_tokens(baseline,[])+50)
    agent._full_messages()
    assert agent.last_context_assembly.dropped_sources == (ref,)
    memory.change_status(entry['id'],1,delete=True)
    assert provider() == ()
    assert model.calls == [] and manager.snapshot()['requests'] == 0
    assert all('Run pytest' not in str(item) for item in store.events.query(spec.task_id))


def test_missing_verified_evidence_cannot_be_proposed(owned_workspace,tmp_path):
    _,spec,_ = owned_workspace
    store = TaskStore(Database(tmp_path/'facts.sqlite'))
    store.create(spec)
    with pytest.raises(MemoryError):
        MemoryStore(store.database).propose(spec.repository_id,spec.base_commit,'claim',source_task=spec.task_id,verification_id='missing')


def test_existing_database_upgrades_without_changing_task(owned_workspace,tmp_path,monkeypatch):
    from mendtrace.storage import database as database_module
    _,spec,_ = owned_workspace
    with monkeypatch.context() as old:
        old.setattr(database_module,'MIGRATIONS',database_module.MIGRATIONS[:7])
        store = TaskStore(Database(tmp_path/'old.sqlite'))
        store.create(spec)
        before = store.get(spec.task_id)
    upgraded = Database(tmp_path/'old.sqlite')
    assert TaskStore(upgraded).get(spec.task_id) == before
    assert MemoryStore(upgraded).propose(spec.repository_id,spec.base_commit,'new memory')['status'] == 'proposed'


def test_cli_confirmation_and_recall(owned_workspace,tmp_path,capsys):
    import json

    from mendtrace.memory.cli import main
    _,spec,_ = owned_workspace
    database = tmp_path/'cli.sqlite'
    store = TaskStore(Database(database))
    store.create(spec)
    body = tmp_path/'body.txt'
    body.write_text('Use pytest for tests',encoding='utf-8')
    common = ['--database',str(database)]
    assert main(common+['propose','--repository-id',spec.repository_id,'--commit',spec.base_commit,'--content-file',str(body)]) == 0
    entry = json.loads(capsys.readouterr().out)
    query = common+['search','--repository-id',spec.repository_id,'--commit',spec.base_commit,'--query','pytest']
    assert main(query) == 0 and json.loads(capsys.readouterr().out) == []
    assert main(common+['confirm',entry['id'],'--revision','1','--content-hash',entry['content_hash'],'--human-confirmed']) == 0
    assert json.loads(capsys.readouterr().out)['reference_id'] == entry['reference_id']
    assert main(query) == 0 and len(json.loads(capsys.readouterr().out)) == 1
    assert main(common+['delete',entry['id'],'--revision','1']) == 0
    assert json.loads(capsys.readouterr().out)['content'] is None
    assert main(query) == 0 and json.loads(capsys.readouterr().out) == []
