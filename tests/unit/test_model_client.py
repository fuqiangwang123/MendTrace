"""Offline attempts, summary budget sharing and single SDK invocation boundaries."""
import threading
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from mendtrace.context import ContextManager
from mendtrace.llm import LLM, LiteLLM, LLMResponse
from mendtrace.models.client import BudgetedModelClient, request_tokens
from mendtrace.models.protocol import ModelCapabilities
from mendtrace.models.retry import RetryPolicy
from mendtrace.models.single import ModelProtocolError, SingleAttemptModel
from mendtrace.runtime.budget import BudgetLimits, BudgetManager, BudgetStop
from mendtrace.storage.database import Database, StorageError
from mendtrace.tasks.spec import TaskSpec
from mendtrace.tasks.store import TaskStore


@pytest.fixture
def manager(tmp_path):
    store = TaskStore(Database(tmp_path / 'facts.sqlite'))
    store.create(TaskSpec('task', 'local_issue', 'fixture', 'repo', 'a' * 40, ('src/a.py',), (), (), 'exec', 'verify'))
    store.transition('task', 0, 'preparing')
    store.transition('task', 1, 'ready')
    lease = store.acquire_lease('task', 'worker', ttl=300)
    store.transition('task', 2, 'running', lease=lease)
    return BudgetManager(store, 'task', BudgetLimits(max_requests=2))


class OfflineModel:
    network_enabled = False
    def __init__(self):
        self.calls = []
    def chat_once(self, **kwargs):
        self.calls.append(kwargs)
        return LLMResponse(content='fixture summary', prompt_tokens=10, completion_tokens=5,
                           reasoning_content='private reasoning fixture', usage_known=True)


def test_summary_uses_same_ledger_and_cannot_bypass_request_limit(manager):
    model = OfflineModel()
    client = BudgetedModelClient(manager, model, 'fixture', retry_policy=RetryPolicy(max_attempts=1))
    messages = [{'role': 'user', 'content': 'old conversation'}]
    assert ContextManager()._get_summary(messages, client.summary_client()) == 'fixture summary'
    response = client.chat(messages)
    assert response.reasoning_content is None and 'reasoning_content' not in response.message
    assert manager.snapshot()['requests'] == 2 and manager.snapshot()['rounds'] == 1
    assert {row['purpose'] for row in manager.snapshot()['attempts']} == {'summary', 'reasoning'}
    # Original compression falls back to local extraction after the shared budget stops.
    assert ContextManager()._get_summary(messages, client.summary_client()) == '(no extractable context)'
    assert len(model.calls) == 2


def test_full_system_and_schema_accounting_stops_before_any_provider_attempt(manager):
    model = OfflineModel()
    client = BudgetedModelClient(manager, model, 'fixture', capabilities=ModelCapabilities(context_window=4200))
    messages = [{'role': 'system', 'content': 'required facts ' * 1000}]
    schema = [{'type': 'function', 'function': {'name': 'fixture', 'description': 'large schema ' * 1000}}]
    assert request_tokens(messages, schema) > request_tokens(messages)
    with pytest.raises(BudgetStop, match='context_exceeds'):
        client.chat(messages, schema)
    assert model.calls == [] and manager.snapshot()['attempts'] == []


def test_network_clients_require_explicit_permission(manager):
    model = OfflineModel()
    model.network_enabled = True
    with pytest.raises(BudgetStop, match='allow_api_required'):
        BudgetedModelClient(manager, model, 'fixture')
    assert model.calls == []


def test_provider_failure_is_recorded_once_and_audit_start_failure_prevents_call(manager, monkeypatch):
    model = OfflineModel()
    def fail(**kwargs):
        model.calls.append(kwargs)
        raise ConnectionError('fixture connection failure')
    monkeypatch.setattr(model, 'chat_once', fail)
    client = BudgetedModelClient(manager, model, 'fixture', retry_policy=RetryPolicy(max_attempts=1))
    with pytest.raises(ConnectionError):
        client.chat([{'role': 'user', 'content': 'hello'}])
    assert len(model.calls) == 1
    assert manager.snapshot()['attempts'][0]['state'] == 'failed'
    assert manager.snapshot()['attempts'][0]['prompt_tokens'] is None
    original = manager.store.events.emit
    def reject(event, **kwargs):
        if event.type == 'model.attempt_started':
            raise StorageError('injected audit failure')
        return original(event, **kwargs)
    monkeypatch.setattr(manager.store.events, 'emit', reject)
    with pytest.raises(StorageError):
        client.chat([{'role': 'user', 'content': 'again'}])
    assert len(model.calls) == 1


def chunk(content=None, *, finish=None, reasoning=None, usage=None, calls=None):
    return SimpleNamespace(usage=usage, choices=[SimpleNamespace(finish_reason=finish,
                           delta=SimpleNamespace(content=content, reasoning_content=reasoning, tool_calls=calls))])


def provider_with(stream, *, lite=False):
    provider = LiteLLM('fixture') if lite else LLM.__new__(LLM)
    provider.model, provider.extra = 'fixture', {'max_tokens': 999999, 'temperature': 0}
    provider.total_prompt_tokens = provider.total_completion_tokens = 0
    provider._usage_by_model, provider._usage_lock = {}, threading.Lock()
    if not lite:
        provider.client = Mock()
        provider.client.with_options.return_value.chat.completions.create.return_value = stream
    return provider


class Stream:
    def __init__(self, chunks):
        self.chunks, self.closed = chunks, False
    def __iter__(self):
        return iter(self.chunks)
    def close(self):
        self.closed = True


def test_single_sdk_attempt_disables_hidden_retry_closes_stream_and_omits_reasoning():
    stream = Stream([chunk('answer', reasoning='private fixture'), chunk(finish='stop', usage=SimpleNamespace(prompt_tokens=5, completion_tokens=3))])
    provider = provider_with(stream)
    response = SingleAttemptModel(provider).chat_once(messages=[], tools=None, model='selected', max_output_tokens=20, timeout=2)
    provider.client.with_options.assert_called_once_with(max_retries=0, timeout=2)
    create = provider.client.with_options.return_value.chat.completions.create
    assert create.call_count == 1 and create.call_args.kwargs['max_tokens'] == 20 and create.call_args.kwargs['model'] == 'selected'
    assert response.content == 'answer' and response.reasoning_content is None
    assert response.usage_known and response.prompt_tokens == 5 and response.completion_tokens == 3 and stream.closed


@pytest.mark.parametrize('lite', [False, True])
@pytest.mark.parametrize('mode', [None, 'disabled'])
def test_explicit_non_thinking_option_is_forwarded_without_changing_default(monkeypatch, lite, mode):
    import sys
    stream = Stream([chunk('answer'), chunk(finish='stop')])
    provider = provider_with(stream, lite=lite)
    completion = Mock(return_value=stream)
    if lite:
        monkeypatch.setitem(sys.modules, 'litellm', SimpleNamespace(completion=completion))
    else:
        completion = provider.client.with_options.return_value.chat.completions.create
    response = SingleAttemptModel(provider, thinking_mode=mode).chat_once(
        messages=[], tools=None, model='fixture', max_output_tokens=20, timeout=2)
    assert response.content == 'answer' and stream.closed
    arguments = completion.call_args.kwargs
    if mode is None:
        assert 'extra_body' not in arguments
    else:
        assert arguments['extra_body'] == {'thinking': {'type': 'disabled'}}
    assert arguments['max_tokens'] == 20 and completion.call_count == 1


@pytest.mark.parametrize('case', ['eof', 'cancel', 'output_limit', 'identity'])
def test_bad_streams_close_without_retry(case):
    calls = [SimpleNamespace(index=0, id='first', function=SimpleNamespace(name='read_file', arguments='{')),
             SimpleNamespace(index=0, id='changed', function=SimpleNamespace(name='read_file', arguments='}'))]
    chunks = [chunk('partial')] if case != 'identity' else [chunk(calls=[calls[0]]), chunk(calls=[calls[1]])]
    if case == 'output_limit':
        chunks = [chunk('x' * 70000)]
    stream = Stream(chunks)
    provider = provider_with(stream)
    counter = [0]
    def cancelled():
        counter[0] += 1
        return case == 'cancel' and counter[0] > 1
    with pytest.raises(ModelProtocolError):
        SingleAttemptModel(provider).chat_once(messages=[], tools=None, model='fixture', max_output_tokens=1,
                                               timeout=1, cancelled=cancelled)
    assert stream.closed and provider.client.with_options.return_value.chat.completions.create.call_count == 1


def test_litellm_single_attempt_explicitly_disables_both_retry_layers_and_fallback(monkeypatch):
    import sys
    stream = Stream([chunk('answer'), chunk(finish='stop')])
    completion = Mock(return_value=stream)
    monkeypatch.setitem(sys.modules, 'litellm', SimpleNamespace(completion=completion))
    response = SingleAttemptModel(provider_with(stream, lite=True)).chat_once(messages=[], tools=None, model='fixture', max_output_tokens=20, timeout=2)
    assert response.content == 'answer' and not response.usage_known and stream.closed
    arguments = completion.call_args.kwargs
    assert completion.call_count == 1 and arguments['num_retries'] == arguments['max_retries'] == 0
    assert arguments['disable_fallbacks'] and arguments['fallbacks'] == [] and arguments['timeout'] == 2


@pytest.mark.parametrize('mode', [None, 'disabled'])
def test_real_openai_sdk_503_performs_one_local_http_request(mode):
    import json
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    from openai import DefaultHttpxClient, InternalServerError, OpenAI
    class Handler(BaseHTTPRequestHandler):
        calls = 0
        body = None
        def do_POST(self):
            type(self).calls += 1
            type(self).body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            payload = json.dumps({'error': {'message': 'offline fixture', 'type': 'server_error'}}).encode()
            self.send_response(503)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
        def log_message(self, *args):
            pass
    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    provider = provider_with(Stream([]))
    provider.client = OpenAI(api_key='fixture-key', base_url=f'http://127.0.0.1:{server.server_port}/v1',
                             http_client=DefaultHttpxClient(trust_env=False))
    try:
        with pytest.raises(InternalServerError):
            SingleAttemptModel(provider, thinking_mode=mode).chat_once(
                messages=[], tools=None, model='fixture', max_output_tokens=20, timeout=2)
        assert Handler.calls == 1
        assert Handler.body.get('thinking') == ({'type': 'disabled'} if mode else None)
    finally:
        provider.client.close()
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
    assert not thread.is_alive()


def test_finite_stream_watchdog_closes_owned_stream_and_leaves_no_timer():
    class SlowStream(Stream):
        def __init__(self):
            super().__init__([])
            self.closed_event = threading.Event()
        def __iter__(self):
            yield chunk('partial')
            self.closed_event.wait(timeout=2)
        def close(self):
            self.closed = True
            self.closed_event.set()
    stream = SlowStream()
    before = {thread.ident for thread in threading.enumerate()}
    with pytest.raises(ModelProtocolError):
        SingleAttemptModel(provider_with(stream)).chat_once(messages=[], tools=None, model='fixture',
                                                           max_output_tokens=20, timeout=0.05)
    assert stream.closed
    assert {thread.ident for thread in threading.enumerate()} == before


def test_output_parameter_is_explicit_instead_of_an_unaccounted_400_retry():
    stream = Stream([chunk('done', finish='stop')])
    provider = provider_with(stream)
    SingleAttemptModel(provider, output_parameter='max_completion_tokens').chat_once(messages=[], tools=None, model='fixture',
                                                                                   max_output_tokens=20, timeout=2)
    create = provider.client.with_options.return_value.chat.completions.create
    assert create.call_count == 1 and create.call_args.kwargs['max_completion_tokens'] == 20
    assert 'max_tokens' not in create.call_args.kwargs
