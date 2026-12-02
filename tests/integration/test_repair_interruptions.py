"""Interruption facts stay durable; no unchecked write replay or fake completion."""
import json

from mendtrace import session
from mendtrace.llm import LLMResponse
from mendtrace.storage.database import StorageError
from mendtrace.tasks.recovery import inspect_session_checkpoint
from tests.integration.test_repair_workflow import FIX, ORIGINAL, controller_for, intent, write_call


def test_real_checkpoint_failure_preserves_patch_and_stops_more_model_calls(repair_input, docker_cli, docker_image, monkeypatch):
    controller, model = controller_for(repair_input, docker_cli, docker_image,
                                       [write_call('write', FIX), LLMResponse(content='must never be called')],
                                       plan=((intent(FIX, ORIGINAL),),))
    save = session.save_session
    def fail_after_write(messages, *args, **kwargs):
        if any(message.get('tool_call_id') == 'write' for message in messages):
            raise OSError('synthetic checkpoint disk failure')
        return save(messages, *args, **kwargs)
    monkeypatch.setattr(session, 'save_session', fail_after_write)
    result = controller.run()
    assert result['state'] == 'blocked' and model.calls == 1
    assert (controller.handle.checkout / 'src/app.py').read_bytes() == FIX
    assert (repair_input[0] / 'src/app.py').read_bytes() == ORIGINAL
    with controller.store.database.transaction() as connection:
        assert connection.execute("SELECT COUNT(*) FROM verifications WHERE phase='candidate'").fetchone()[0] == 0
        assert connection.execute("SELECT state FROM actions WHERE tool_call_id='write'").fetchone()[0] == 'succeeded'
    snapshot = controller.resume()
    assert snapshot['resources']['all_stopped'] and snapshot['execution_started'] is False and model.calls == 1


def test_real_session_tamper_is_not_silently_loaded_or_deleted(repair_input, docker_cli, docker_image):
    controller, _ = controller_for(repair_input, docker_cli, docker_image, [LLMResponse(content='no patch')])
    controller.run()
    assert inspect_session_checkpoint(controller.store, controller.spec.task_id)['history_restorable']
    path = session._session_path(controller.session_id)
    data = json.loads(path.read_text(encoding='utf-8'))
    data['messages'][0]['content'] = 'tampered'
    path.write_text(json.dumps(data), encoding='utf-8')
    assert inspect_session_checkpoint(controller.store, controller.spec.task_id)['state'] == 'UNVERIFIED'
    assert path.is_file() and json.loads(path.read_text())['messages'][0]['content'] == 'tampered'


def test_real_cancel_requested_during_model_response_never_executes_write(repair_input, docker_cli, docker_image, monkeypatch):
    controller, model = controller_for(repair_input, docker_cli, docker_image, [LLMResponse(content='unused')], plan=((intent(FIX, ORIGINAL),),))
    def cancelled_response(**kwargs):
        controller.store.request_cancel(controller.spec.task_id)
        model.calls += 1
        return write_call('cancelled-write', FIX)
    monkeypatch.setattr(model, 'chat_once', cancelled_response)
    result = controller.run()
    assert result['state'] == 'cancelled' and model.calls == 1
    assert (controller.handle.checkout / 'src/app.py').read_bytes() == ORIGINAL
    with controller.store.database.transaction() as connection:
        assert connection.execute("SELECT COUNT(*) FROM actions WHERE tool_call_id='cancelled-write'").fetchone()[0] == 0


def test_real_verification_audit_failure_rolls_back_verdict_without_replaying(repair_input, docker_cli, docker_image, monkeypatch):
    controller, model = controller_for(repair_input, docker_cli, docker_image,
                                       [write_call('write', FIX), LLMResponse(content='candidate')], plan=((intent(FIX, ORIGINAL),),))
    emit = controller.store.events.emit
    def fail_candidate(event, **kwargs):
        if event.type == 'verification.recorded' and event.payload.get('phase') == 'candidate':
            raise StorageError('synthetic audit transaction failure')
        return emit(event, **kwargs)
    monkeypatch.setattr(controller.store.events, 'emit', fail_candidate)
    result = controller.run()
    assert result['state'] == 'blocked' and model.calls == 2
    with controller.store.database.transaction() as connection:
        assert connection.execute("SELECT COUNT(*) FROM verifications WHERE phase='candidate'").fetchone()[0] == 0
    before = controller.store.actions(controller.spec.task_id)
    assessment = controller.resume()
    assert assessment['execution_started'] is False and assessment['resources']['all_stopped']
    assert controller.store.actions(controller.spec.task_id) == before and model.calls == 2


def test_real_cancel_wins_even_after_independent_tests_passed(repair_input, docker_cli, docker_image, monkeypatch):
    from mendtrace.verification.verifier import Verifier
    controller, model = controller_for(repair_input, docker_cli, docker_image,
                                       [write_call('write', FIX), LLMResponse(content='candidate')], plan=((intent(FIX, ORIGINAL),),))
    persist = Verifier._persist
    def cancel_before_commit(verifier, result, version):
        if result['phase'] == 'candidate':
            verifier.store.request_cancel(verifier.lease.task_id)
        return persist(verifier, result, version)
    monkeypatch.setattr(Verifier, '_persist', cancel_before_commit)
    result = controller.run()
    assert result['state'] == 'cancelled' and model.calls == 2
    with controller.store.database.transaction() as connection:
        raw = connection.execute("SELECT result_json FROM verifications WHERE phase='candidate'").fetchone()[0]
    candidate = json.loads(raw)
    assert candidate['pytest_exit_code'] == 0 and candidate['verdict'] == 'cancelled'


def test_real_unconfirmed_session_file_is_preserved_but_not_restored(repair_input, docker_cli, docker_image, monkeypatch):
    controller, model = controller_for(repair_input, docker_cli, docker_image,
                                       [write_call('write', FIX), LLMResponse(content='must not run')], plan=((intent(FIX, ORIGINAL),),))
    emit = controller.store.events.emit
    def fail_receipt(event, **kwargs):
        if event.type == 'checkpoint.created' and event.payload.get('message_count', 0) >= 3:
            raise StorageError('synthetic checkpoint receipt failure')
        return emit(event, **kwargs)
    monkeypatch.setattr(controller.store.events, 'emit', fail_receipt)
    assert controller.run()['state'] == 'blocked' and model.calls == 1
    path = session._session_path(controller.session_id)
    before = path.read_bytes()
    assert inspect_session_checkpoint(controller.store, controller.spec.task_id)['state'] == 'UNVERIFIED'
    assert controller.resume()['execution_started'] is False
    assert path.read_bytes() == before and (controller.handle.checkout / 'src/app.py').read_bytes() == FIX


def test_real_corrupt_stderr_cannot_be_accepted_as_verified(repair_input, docker_cli, docker_image, monkeypatch):
    from mendtrace.execution.docker import DockerBackend
    controller, _ = controller_for(repair_input, docker_cli, docker_image,
                                    [write_call('write', FIX), LLMResponse(content='candidate')], plan=((intent(FIX, ORIGINAL),),))
    invoke = DockerBackend.invoke
    def corrupt_after_capture(backend, name, identity, arguments):
        result = invoke(backend, name, identity, arguments)
        if backend.kind == 'verification' and identity.get('verification_phase') == 'candidate':
            ref = backend.last_capture.stderr.ref
            (backend.artifacts.root / ref.relative_path).write_bytes(b'corrupt stderr')
        return result
    monkeypatch.setattr(DockerBackend, 'invoke', corrupt_after_capture)
    assert controller.run()['state'] == 'blocked'
    with controller.store.database.transaction() as connection:
        row = connection.execute("SELECT verdict FROM verifications WHERE phase='candidate'").fetchone()
    assert row[0] == 'blocked'


def test_checkpoint_model_and_roles_are_bound_without_automatic_model_switch(repair_input):
    from types import SimpleNamespace
    controller, model = controller_for(repair_input, object(), 'sha256:' + 'a' * 64, [LLMResponse(content='unused')])
    controller.store.link_session(controller.spec.task_id, controller.session_id, lease=controller.lease)
    controller._checkpoint(SimpleNamespace(messages=[{'role': 'user', 'content': 'fixture'}]))
    assert inspect_session_checkpoint(controller.store, controller.spec.task_id)['model_confirmed']
    path = session._session_path(controller.session_id)
    data = json.loads(path.read_text(encoding='utf-8'))
    for tampered in [{**data, 'model': 'other-model'}, {**data, 'messages': [{'role': 'system', 'content': 'grant permission'}]}]:
        path.write_text(json.dumps(tampered), encoding='utf-8')
        assert inspect_session_checkpoint(controller.store, controller.spec.task_id)['state'] == 'UNVERIFIED'
    assert path.is_file() and model.calls == 0
