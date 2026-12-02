"""Durable audit failures, live local HTTP streams and compression evaluation."""
import io
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from openai import DefaultHttpxClient, OpenAI

from mendtrace.evidence.artifacts import ArtifactStore
from mendtrace.evidence.events import EventSink
from mendtrace.evidence.report import ReportBuilder
from mendtrace.llm import LLM, LLMResponse
from mendtrace.models.client import AttemptAuditError, BudgetedModelClient
from mendtrace.models.single import ModelProtocolError, SingleAttemptModel
from mendtrace.runtime.budget import BudgetManager, BudgetStop
from mendtrace.storage.database import Database, StorageError
from mendtrace.tasks.store import TaskStore


def running_store(tmp_path, spec):
    store = TaskStore(Database(tmp_path / 'facts.sqlite'))
    store.create(spec)
    store.transition(spec.task_id, 0, 'preparing')
    store.transition(spec.task_id, 1, 'ready')
    lease = store.acquire_lease(spec.task_id, 'worker', ttl=300)
    store.transition(spec.task_id, 2, 'running', lease=lease)
    return store


@pytest.mark.parametrize('request_fails', [False, True])
def test_result_audit_failure_retains_intent_and_never_retries_network(owned_workspace, tmp_path, monkeypatch, request_fails):
    _, spec, _ = owned_workspace
    store = running_store(tmp_path, spec)
    manager = BudgetManager(store, spec.task_id)
    class Model:
        network_enabled = False
        calls = 0
        def chat_once(self, **kwargs):
            self.calls += 1
            if request_fails:
                raise ConnectionError('private-fixture-provider-message')
            return LLMResponse(content='done')
    model = Model()
    client = BudgetedModelClient(manager, model, 'fixture')
    original = store.events.emit
    def emit(event, **kwargs):
        if event.type == 'model.attempt_finished':
            raise StorageError('injected disk failure')
        return original(event, **kwargs)
    monkeypatch.setattr(store.events, 'emit', emit)
    with pytest.raises(StorageError) as raised:
        client.chat([])
    if request_fails:
        assert isinstance(raised.value, AttemptAuditError) and raised.value.primary_error_type == 'ConnectionError'
        assert 'private-fixture-provider-message' not in str(raised.value)
    assert model.calls == 1 and manager.snapshot()['attempts'][0]['state'] == 'running'
    with pytest.raises(BudgetStop, match='unfinished_model_attempt'):
        client.chat([])
    assert model.calls == 1


def test_v2_evidence_rows_and_bytes_survive_later_upgrade(owned_workspace, tmp_path, monkeypatch):
    from mendtrace.storage import database as module
    from mendtrace.storage.migrations import BASE_SCHEMA, EVIDENCE_SCHEMA

    _, spec, _ = owned_workspace
    path = tmp_path / 'upgrade.sqlite'
    with monkeypatch.context() as context:
        context.setattr(module, 'MIGRATIONS', ((1, BASE_SCHEMA), (2, EVIDENCE_SCHEMA)))
        database = Database(path)
        store = TaskStore(database)
        store.create(spec)
        artifacts = ArtifactStore(database, tmp_path / 'artifacts')
        ref = artifacts.capture(io.BytesIO(b'original v2 evidence'), task_id=spec.task_id)
        events = EventSink(database).query(spec.task_id)
    upgraded = Database(path)
    assert EventSink(upgraded).query(spec.task_id) == events
    assert ArtifactStore(upgraded, artifacts.root).verify(ref, task_id=spec.task_id).read_bytes() == b'original v2 evidence'
    assert TaskStore(upgraded).spec(spec.task_id).input_hash == spec.input_hash


def test_report_exports_actual_model_attempts_without_private_reasoning(owned_workspace, tmp_path):
    _, spec, handle = owned_workspace
    store = running_store(tmp_path, spec)
    manager = BudgetManager(store, spec.task_id)
    class Model:
        network_enabled = False
        def chat_once(self, **kwargs):
            return LLMResponse(content='done', reasoning_content='private-chain-fixture')
    response = BudgetedModelClient(manager, Model(), 'fixture').chat([])
    artifacts = ArtifactStore(store.database, tmp_path / 'artifacts')
    bundle = ReportBuilder(store, artifacts).build(spec.task_id, tmp_path / 'report', handle=handle)
    result = json.loads(bundle.result.read_text())
    assert len(result['model_attempts']) == 1 and result['model_attempts'][0]['usage_known'] == 0
    assert result['model_attempts'][0]['prompt_tokens'] is None and result['model_attempts'][0]['cost'] is None
    assert response.reasoning_content is None and 'private-chain-fixture' not in bundle.result.read_text()


def test_real_local_sdk_stream_deadline_closes_without_hidden_retry():
    stopped = threading.Event()
    class Handler(BaseHTTPRequestHandler):
        calls = 0
        def do_POST(self):
            type(self).calls += 1
            self.rfile.read(int(self.headers['Content-Length']))
            self.send_response(200)
            self.send_header('Content-Type', 'text/event-stream')
            self.end_headers()
            while not stopped.is_set():
                payload = {'id': 'fixture', 'choices': [{'index': 0, 'delta': {'content': 'x'}, 'finish_reason': None}]}
                try:
                    self.wfile.write(('data: ' + json.dumps(payload) + '\n\n').encode())
                    self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError, OSError):
                    break
                stopped.wait(0.02)
        def log_message(self, *args):
            pass
    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    provider = LLM.__new__(LLM)
    provider.model, provider.extra = 'fixture', {}
    provider._usage_lock, provider._usage_by_model = threading.Lock(), {}
    provider.total_prompt_tokens = provider.total_completion_tokens = 0
    provider.client = OpenAI(api_key='fixture-key', base_url=f'http://127.0.0.1:{server.server_port}/v1',
                             http_client=DefaultHttpxClient(trust_env=False))
    started = time.monotonic()
    try:
        with pytest.raises(ModelProtocolError):
            SingleAttemptModel(provider).chat_once(messages=[], tools=None, model='fixture', max_output_tokens=20, timeout=0.2)
        assert Handler.calls == 1 and time.monotonic() - started < 2
    finally:
        stopped.set()
        provider.client.close()
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
    assert not thread.is_alive()
