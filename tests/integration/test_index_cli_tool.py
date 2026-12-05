"""Explicit CLI and native read policy use the same current-source retrieval service."""
import json
import subprocess
import sys

import pytest

from mendtrace.indexing.query import IndexService
from mendtrace.indexing.tools import IndexSymbolsTool
from mendtrace.llm import ToolCall
from mendtrace.policy.paths import PolicyDenied
from mendtrace.runtime.contracts import ToolStatus
from mendtrace.runtime.dispatcher import DispatchContext, ToolDispatcher, native_bindings
from mendtrace.storage.database import Database
from mendtrace.tasks.store import TaskStore
from mendtrace.tools.read import ReadFileTool
from tests.integration import test_index_query

query_input=test_index_query.query_input


def test_actual_public_module_cli_build_symbols_and_failure_exits(query_input):
    _service,handle,store=query_input
    (handle.checkout/'src/app.py').write_bytes(b'def cli_target(): pass\n')
    common=[handle.task_id,'--database',str(store.database.path),'--managed-root',str(handle.manager_root)]
    build=subprocess.run([sys.executable,'-m','mendtrace','index','build',*common],capture_output=True,text=True,encoding='utf-8',timeout=30,check=False)
    assert build.returncode==0 and json.loads(build.stdout)['files']==1
    lookup=subprocess.run([sys.executable,'-m','mendtrace','index','symbols',*common,'--query','cli_target'],
                          capture_output=True,text=True,encoding='utf-8',timeout=30,check=False)
    assert lookup.returncode==0 and json.loads(lookup.stdout)['hits'][0]['start_line']==1
    invalid=subprocess.run([sys.executable,'-m','mendtrace','index','symbols',*common,'--query','cli_target','--scope','../outside'],
                           capture_output=True,text=True,encoding='utf-8',timeout=30,check=False)
    assert invalid.returncode==2 and json.loads(invalid.stdout)['reason']=='index_inputs_or_current_source_unavailable'
    assert 'outside' not in invalid.stdout


def running(query_input):
    service,handle,store=query_input
    store.transition(handle.task_id,0,'preparing')
    store.transition(handle.task_id,1,'ready')
    lease=store.acquire_lease(handle.task_id,'index-worker',ttl=300)
    store.transition(handle.task_id,2,'running',lease=lease)
    return service,handle,store,lease


def test_native_lookup_is_plan_readonly_audited_and_cannot_gain_a_host_root(query_input):
    service,handle,store,lease=running(query_input)
    (handle.checkout/'src/app.py').write_bytes(b'def target(): pass\n')
    before=(handle.checkout/'src/app.py').read_bytes()
    dispatcher=ToolDispatcher(DispatchContext(store,handle,lease),native_bindings([IndexSymbolsTool(service)]))
    result=dispatcher.dispatch(ToolCall('lookup','index_symbols',{'query':'target'}),plan_mode=True)
    assert result.status==ToolStatus.OK and json.loads(result.summary)['hits'][0]['path']=='src/app.py'
    assert (handle.checkout/'src/app.py').read_bytes()==before
    events=store.events.query(handle.task_id)
    assert any(event['type']=='index.queried' for event in events)
    assert [event['type'] for event in events if event['action_id']==result.action_id]==['action.started','action.finished']
    invalid=dispatcher.dispatch(ToolCall('bad-root','index_symbols',{'query':'target','root':'C:/private'}))
    assert invalid.status==ToolStatus.ERROR and len(store.actions(handle.task_id))==1
    disabled=ToolDispatcher(DispatchContext(store,handle,lease),native_bindings([ReadFileTool()]))
    assert disabled.dispatch(ToolCall('not-enabled','index_symbols',{'query':'target'})).status==ToolStatus.DENIED


def test_index_implementation_and_context_cannot_claim_another_task(query_input,tmp_path):
    _,handle,store,lease=running(query_input)
    foreign=TaskStore(Database(tmp_path/'foreign.sqlite'))
    foreign.create(store.spec(handle.task_id))
    with pytest.raises(PolicyDenied):
        ToolDispatcher(DispatchContext(store,handle,lease),native_bindings([IndexSymbolsTool(IndexService(foreign,handle))]))
    class Spoof:
        name='index_symbols'
    with pytest.raises(PolicyDenied):
        native_bindings([Spoof()])


def test_large_lookup_remains_valid_json_through_persisted_action_display_cap(query_input):
    service,handle,store,lease=running(query_input)
    raw=''.join('def target_'+str(i)+'x'*180+'(): pass #'+('z'*350)+'\n' for i in range(20)).encode()
    (handle.checkout/'src/app.py').write_bytes(raw)
    dispatcher=ToolDispatcher(DispatchContext(store,handle,lease),native_bindings([IndexSymbolsTool(service)]))
    result=dispatcher.dispatch(ToolCall('large','index_symbols',{'query':'target','top_k':20}))
    assert result.status==ToolStatus.OK
    data=json.loads(result.summary)
    assert len(result.summary.encode())<=16384 and 0<len(data['hits'])<20
    assert data['truncated'] is True and result.truncated is True


def test_controller_exposes_index_only_by_explicit_opt_in_without_eager_read(repair_input,monkeypatch):
    from mendtrace.execution.profiles import ExecutionProfile
    from mendtrace.indexing.source import IndexSource
    from mendtrace.llm import LLMResponse
    from mendtrace.models.client import BudgetedModelClient
    from mendtrace.models.scripted import ScriptedModel
    from mendtrace.runtime.budget import BudgetManager
    from mendtrace.tasks.controller import TaskController
    from tests.integration.test_verification_baseline import frozen_profile

    _,spec,handle,store,lease,tests=repair_input
    monkeypatch.setattr(IndexSource,'collect',lambda *a,**k:pytest.fail('no eager indexing'))
    image='sha256:'+'a'*64
    model=BudgetedModelClient(BudgetManager(store,spec.task_id),ScriptedModel([LLMResponse(content='not called')]),'fixture')
    execution=ExecutionProfile('exec',image)
    verification=frozen_profile(image,tests)
    disabled=TaskController(store,handle,model,execution,verification,lease=lease)
    enabled=TaskController(store,handle,model,execution,verification,lease=lease,index_tools=True)
    assert 'index_symbols' not in [tool.name for tool in disabled._tools()]
    assert 'index_symbols' in [tool.name for tool in enabled._tools()]


def test_cancel_during_source_read_is_persisted_as_cancelled(query_input,monkeypatch):
    service,handle,store,lease=running(query_input)
    (handle.checkout/'src/app.py').write_bytes(b'def target(): pass\n')
    original=service.reader._read
    def cancel_after_read(*args,**kwargs):
        raw=original(*args,**kwargs)
        store.request_cancel(handle.task_id)
        return raw
    monkeypatch.setattr(service.reader,'_read',cancel_after_read)
    dispatcher=ToolDispatcher(DispatchContext(store,handle,lease),native_bindings([IndexSymbolsTool(service)]))
    result=dispatcher.dispatch(ToolCall('cancel-during-index','index_symbols',{'query':'target'}))
    assert result.status==ToolStatus.CANCELLED and result.error_code.value=='cancelled'
    assert store.actions(handle.task_id)[0]['state']=='cancelled'
    assert not any(event['type']=='index.queried' for event in store.events.query(handle.task_id))
    assert (handle.checkout/'src/app.py').read_bytes()==b'def target(): pass\n'
