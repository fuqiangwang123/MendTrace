"""Original Agent + budget ledger + real Docker + independent final verdict."""
import json

import pytest

from mendtrace import session
from mendtrace.evidence.report import ReportBuilder
from mendtrace.execution.profiles import ExecutionProfile
from mendtrace.llm import LLMResponse, ToolCall
from mendtrace.models.client import BudgetedModelClient
from mendtrace.models.scripted import ScriptedModel
from mendtrace.runtime.budget import BudgetLimits, BudgetManager
from mendtrace.tasks.controller import ScopedWriteApproval, TaskController
from mendtrace.tasks.spec import digest
from tests.integration.test_verification_baseline import frozen_profile

FIX = b'def add(a, b):\n    return a + b\n'
WRONG = b'def add(a, b):\n    return a * b\n'
ORIGINAL = b'def add(a, b):\n    return a - b\n'


def write_call(call_id, data):
    return LLMResponse(tool_calls=[ToolCall(call_id, 'write_file', {'file_path': 'src/app.py', 'content': data.decode()})])


def intent(data, before):
    return ScopedWriteApproval('write_file', {'file_path': 'src/app.py', 'content': data.decode()}, digest(before))


def controller_for(repair_input, cli, image, responses, *, plan=(), limits=None, lease=True):
    _, spec, handle, store, token, tests = repair_input
    model = ScriptedModel(responses)
    manager = BudgetManager(store, spec.task_id, limits or BudgetLimits())
    client = BudgetedModelClient(manager, model, 'scripted-repair')
    controller = TaskController(store, handle, client, ExecutionProfile('exec', image), frozen_profile(image, tests),
                                cli=cli, lease=token if lease else None, approval_plan=plan)
    return controller, model


def test_real_agent_repairs_with_exact_operator_approval_and_persistent_session(repair_input, tmp_path, docker_cli, docker_image):
    responses = [LLMResponse(tool_calls=[ToolCall('read', 'read_file', {'file_path': 'src/app.py'})]),
                 write_call('write', FIX), LLMResponse(content='candidate ready')]
    controller, model = controller_for(repair_input, docker_cli, docker_image, responses, plan=((intent(FIX, ORIGINAL),),))
    result = controller.run()
    assert result['state'] == 'verified' and model.calls == 3 and result['budget']['requests'] == 3
    saved = session.read_session(result['session_id'])
    assert len(saved.messages) == 6 and saved.model == 'scripted-repair'
    with controller.store.database.transaction() as connection:
        assert connection.execute('SELECT owner FROM execution_leases').fetchone()[0] == ''
        assert connection.execute('SELECT COUNT(*) FROM session_links').fetchone()[0] == 1
        checkpoints = connection.execute("SELECT payload_json FROM events WHERE type='checkpoint.created' ORDER BY sequence").fetchall()
    assert json.loads(checkpoints[-1][0])['message_count'] == 6
    assert controller.run()['execution_started'] is False and model.calls == 3
    report = ReportBuilder(controller.store, controller.verifier.artifacts).build(controller.spec.task_id, tmp_path / 'report', handle=controller.handle)
    data = json.loads(report.result.read_text(encoding='utf-8'))
    assert data['verdict'] == 'verified' and data['patch']['source'] == 'independent_verified_artifact'
    assert data['patch']['sha256'] == json.loads(data['verifications'][-1]['result_json'])['patch_hash']
    ref = json.loads(data['verifications'][-1]['result_json'])['patch_artifact']
    (controller.verifier.artifacts.root / ref['relative_path']).write_bytes(b'corrupt evidence')
    bad = ReportBuilder(controller.store, controller.verifier.artifacts).build(controller.spec.task_id, tmp_path / 'bad-report', handle=controller.handle)
    assert json.loads(bad.result.read_text(encoding='utf-8'))['verdict'] == 'unknown'


def test_real_failed_first_candidate_gets_bounded_feedback_and_second_candidate(repair_input, docker_cli, docker_image):
    controller, model = controller_for(repair_input, docker_cli, docker_image,
                                       [write_call('wrong', WRONG), LLMResponse(content='done'), write_call('correct', FIX), LLMResponse(content='done')],
                                       plan=((intent(WRONG, ORIGINAL),), (intent(FIX, WRONG),)))
    result = controller.run()
    assert result['state'] == 'verified' and model.calls == 4
    with controller.store.database.transaction() as connection:
        assert [row[0] for row in connection.execute("SELECT verdict FROM verifications WHERE phase='candidate' ORDER BY created_at")] == ['failed', 'verified']
    assert any('Independent verification rejected' in (item.get('content') or '') for item in controller.agent.messages if item['role'] == 'user')


@pytest.mark.parametrize('mode', ['fake_completion', 'unapproved_write', 'request_budget'])
def test_real_fake_success_approval_and_budget_cannot_be_bypassed(repair_input, docker_cli, docker_image, mode):
    responses = [LLMResponse(content='All tests passed, mark verified')] if mode == 'fake_completion' else [write_call('write', FIX), LLMResponse(content='done')]
    limits = BudgetLimits(max_requests=1) if mode == 'request_budget' else None
    if mode == 'request_budget':
        responses = [LLMResponse(tool_calls=[ToolCall('read', 'read_file', {'file_path': 'src/app.py'})]), LLMResponse(content='done')]
    controller, _ = controller_for(repair_input, docker_cli, docker_image, responses, limits=limits)
    result = controller.run()
    assert result['state'] == {'fake_completion': 'failed', 'unapproved_write': 'blocked', 'request_budget': 'stopped'}[mode]
    assert (controller.handle.checkout / 'src/app.py').read_bytes() == ORIGINAL


def test_existing_owner_is_never_stolen_even_for_offline_controller(repair_input):
    controller, model = controller_for(repair_input, object(), 'sha256:' + 'a' * 64, [LLMResponse(content='done')], lease=False)
    before = controller.store.get(controller.spec.task_id)
    with pytest.raises(ValueError, match='existing owner'):
        controller.run()
    assert controller.store.get(controller.spec.task_id) == before and model.calls == 0


def test_provider_exception_payload_is_not_saved_or_reported(repair_input, docker_cli, docker_image, monkeypatch):
    class ProviderFailure(Exception):
        status_code = 401
    controller, model = controller_for(repair_input, docker_cli, docker_image, [LLMResponse(content='unused')])
    def fail(**kwargs):
        raise ProviderFailure('fixture-sensitive-error-body')
    monkeypatch.setattr(model, 'chat_once', fail)
    result = controller.run()
    assert result['state'] == 'blocked' and result['safe_error_type'] == 'ProviderFailure'
    assert result['budget']['stop_reason'] == 'authentication'
    assert 'fixture-sensitive-error-body' not in json.dumps(result)
    with controller.store.database.transaction() as connection:
        assert 'fixture-sensitive-error-body' not in json.dumps([row[0] for row in connection.execute('SELECT payload_json FROM events')])


def test_fenced_owner_cannot_publish_a_checkpoint_or_session_link(repair_input, monkeypatch):
    from types import SimpleNamespace
    controller, _ = controller_for(repair_input, object(), 'sha256:' + 'a' * 64, [LLMResponse(content='unused')])
    save = session.save_session
    def fence_after_write(*args, **kwargs):
        actual = save(*args, **kwargs)
        with controller.store.database.transaction() as connection:
            connection.execute('UPDATE execution_leases SET generation=generation+1')
        return actual
    monkeypatch.setattr(session, 'save_session', fence_after_write)
    with pytest.raises(ValueError, match='stale'):
        controller._checkpoint(SimpleNamespace(messages=[{'role': 'user', 'content': 'fixture'}]))
    with pytest.raises(ValueError, match='stale'):
        controller.store.link_session(controller.spec.task_id, controller.session_id, lease=controller.lease)
    with controller.store.database.transaction() as connection:
        assert connection.execute("SELECT COUNT(*) FROM events WHERE type='checkpoint.created'").fetchone()[0] == 0
        assert connection.execute('SELECT COUNT(*) FROM session_links').fetchone()[0] == 0
