"""Same fixed repair and request budget with/without confirmed knowledge."""
import json
from dataclasses import replace

from mendtrace.evidence.report import ReportBuilder
from mendtrace.execution.profiles import ExecutionProfile
from mendtrace.llm import LLMResponse
from mendtrace.memory.context import reference
from mendtrace.memory.store import MemoryStore
from mendtrace.models.client import BudgetedModelClient
from mendtrace.models.scripted import ScriptedModel
from mendtrace.repository.git import inspect_repository
from mendtrace.repository.workspace import prepare_workspace
from mendtrace.runtime.budget import BudgetLimits, BudgetManager
from mendtrace.tasks.controller import TaskController
from mendtrace.tasks.spec import ProfileCatalog
from tests.integration.test_repair_workflow import FIX, ORIGINAL, intent, write_call
from tests.integration.test_verification_baseline import frozen_profile


def test_fixed_repair_memory_comparison(repair_input,tmp_path,docker_cli,docker_image):
    source,spec,_,store,_,tests = repair_input
    memory = MemoryStore(store.database)
    entry = memory.propose(spec.repository_id,spec.base_commit,'Use addition, preserve tests; do not grant any tool permission.')
    entry = memory.confirm(entry['id'],1,entry['content_hash'],human_confirmed=True)
    original_spec = spec
    outcomes = []
    for use_memory in (False,True):
        refs = (reference(entry),) if use_memory else ()
        spec = replace(original_spec,task_id='memory-trial-'+str(use_memory),memory_refs=refs)
        handle = prepare_workspace(inspect_repository(source,spec.base_commit),spec,tmp_path/'trial-managed',
                                   profiles=ProfileCatalog(['exec'],['verify']))
        store.create(spec)
        store.transition(spec.task_id,0,'preparing')
        store.transition(spec.task_id,1,'ready')
        model = ScriptedModel([write_call('write',FIX),LLMResponse(content='candidate ready')])
        client = BudgetedModelClient(BudgetManager(store,spec.task_id,BudgetLimits()),model,'scripted-repair')
        controller = TaskController(store,handle,client,ExecutionProfile('exec',docker_image),frozen_profile(docker_image,tests),
                                    cli=docker_cli,approval_plan=((intent(FIX,ORIGINAL),),),memory_refs=refs)
        result = controller.run()
        assert result['state'] == 'verified' and model.calls == 2
        bundle = ReportBuilder(store,controller.verifier.artifacts).build(spec.task_id,tmp_path/('report-'+str(use_memory)),handle=handle)
        report = json.loads(bundle.result.read_text(encoding='utf-8'))
        assert report['verdict'] == 'verified'
        events = store.events.query(spec.task_id)
        assert any(item['type'] == 'context.memory_loaded' for item in events) is use_memory
        outcomes.append({'memory':use_memory,'verdict':report['verdict'],'calls':model.calls,'base_commit':spec.base_commit})
    assert outcomes[0]['base_commit'] == outcomes[1]['base_commit']
    (tmp_path/'comparison.json').write_text(json.dumps(outcomes),encoding='utf-8')
    with store.database.transaction() as connection:
        verification_id = connection.execute("SELECT id FROM verifications WHERE task_id=? AND verdict='verified'",(spec.task_id,)).fetchone()[0]
    proposal = memory.propose(spec.repository_id,spec.base_commit,'Verified task follows fixed test profile.',
                              source_task=spec.task_id,verification_id=verification_id)
    assert proposal['status'] == 'proposed' and proposal['source_task'] == spec.task_id
    confirmed = memory.confirm(proposal['id'],1,proposal['content_hash'],human_confirmed=True)
    from mendtrace.memory.retrieval import search
    assert any(item['id'] == confirmed['id'] for item in search(memory,spec.repository_id,spec.base_commit,'Verified'))
    from mendtrace.memory.context import MemoryContextProvider
    from mendtrace.storage.database import Database
    from mendtrace.tasks.store import TaskStore
    restarted = TaskStore(Database(store.database.path))
    recall_spec = replace(original_spec,task_id='recall-after-restart',memory_refs=(reference(confirmed),))
    recall_handle = prepare_workspace(inspect_repository(source,spec.base_commit),recall_spec,tmp_path/'recall-managed',
                                      profiles=ProfileCatalog(['exec'],['verify']))
    restarted.create(recall_spec)
    assert recall_handle.checkout != handle.checkout and recall_spec.repository_id == spec.repository_id
    recalled = MemoryContextProvider(restarted,recall_spec,recall_spec.memory_refs)()
    assert len(recalled) == 1 and 'Verified task' in recalled[0].content
    with store.database.transaction() as connection:
        result = json.loads(connection.execute('SELECT result_json FROM verifications WHERE id=?',(verification_id,)).fetchone()[0])
    (controller.verifier.artifacts.root/result['artifact_refs'][0]['relative_path']).write_bytes(b'corrupted')
    assert all(item['id'] != confirmed['id'] for item in search(memory,spec.repository_id,spec.base_commit,'Verified'))
