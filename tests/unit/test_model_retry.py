"""Bounded retry/fallback attempts, Retry-After, cancellation and quota exhaustion."""
from types import SimpleNamespace

import pytest

from mendtrace.llm import LLMResponse
from mendtrace.models.client import BudgetedModelClient
from mendtrace.models.retry import RetryPolicy, retry_after
from mendtrace.models.single import ModelProtocolError
from mendtrace.runtime.budget import BudgetLimits, BudgetManager, BudgetStop
from mendtrace.storage.database import Database
from mendtrace.tasks.spec import TaskSpec
from mendtrace.tasks.store import TaskStore


class ProviderError(RuntimeError):
    def __init__(self, status, retry_after_value=None):
        self.status_code = status
        self.response = SimpleNamespace(headers={} if retry_after_value is None else {'retry-after': retry_after_value})
        super().__init__('offline fixture provider error')


class OfflineModel:
    network_enabled = False
    def __init__(self, outcomes):
        self.outcomes, self.calls = iter(outcomes), []
    def chat_once(self, **kwargs):
        self.calls.append(kwargs)
        outcome = next(self.outcomes)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def make_client(tmp_path, outcomes, *, requests=10, fallback=(), policy=None, wait=None):
    store = TaskStore(Database(tmp_path / 'facts.sqlite'))
    store.create(TaskSpec('task', 'local_issue', 'fixture', 'repo', 'a' * 40, ('src/a.py',), (), (), 'exec', 'verify'))
    store.transition('task', 0, 'preparing')
    store.transition('task', 1, 'ready')
    lease = store.acquire_lease('task', 'worker', ttl=300)
    store.transition('task', 2, 'running', lease=lease)
    manager = BudgetManager(store, 'task', BudgetLimits(max_requests=requests))
    model = OfflineModel(outcomes)
    waits = []
    client = BudgetedModelClient(manager, model, 'primary', fallback_models=fallback,
                                 retry_policy=policy or RetryPolicy(jitter=0), wait=wait or waits.append)
    return store, manager, model, waits, client


def test_primary_retry_then_fallback_every_attempt_is_charged_and_linked(tmp_path):
    success = LLMResponse(content='done', prompt_tokens=5, completion_tokens=2, usage_known=True)
    store, manager, model, waits, client = make_client(tmp_path, [ProviderError(503), ProviderError(503), success], fallback=['backup'])
    assert client.chat([{'role': 'user', 'content': 'fixture'}]).content == 'done'
    assert [call['model'] for call in model.calls] == ['primary', 'primary', 'backup']
    state = manager.snapshot()
    assert state['requests'] == 3 and state['rounds'] == 1 and state['usage_unknown_attempts'] == 2
    assert [row['purpose'] for row in state['attempts']] == ['reasoning', 'retry', 'fallback']
    events = [event for event in store.events.query('task') if event['type'] == 'model.attempt_reserved']
    assert events[1]['parent_id'] == state['attempts'][0]['id'] and events[2]['parent_id'] == state['attempts'][1]['id']
    assert all(event['payload']['request_purpose'] == 'reasoning' for event in events)
    assert sum(waits) == 1.5


@pytest.mark.parametrize('status', [400, 401, 403, 404, 422])
def test_authentication_and_invalid_requests_never_retry_or_fallback(tmp_path, status):
    _, manager, model, waits, client = make_client(tmp_path, [ProviderError(status)], fallback=['backup'])
    with pytest.raises(ProviderError):
        client.chat([])
    assert len(model.calls) == manager.snapshot()['requests'] == 1 and waits == []


def test_retry_after_is_respected_but_excessive_delay_stops(tmp_path):
    _, manager, model, waits, client = make_client(tmp_path, [ProviderError(429, '2'), LLMResponse(content='done')])
    assert client.chat([]).content == 'done'
    assert sum(waits) == 2 and len(model.calls) == 2 and manager.snapshot()['requests'] == 2


def test_retry_after_beyond_trusted_limit_does_not_retry_early(tmp_path):
    _, manager, model, waits, client = make_client(tmp_path, [ProviderError(429, '3600')])
    with pytest.raises(BudgetStop, match='retry_after_exceeds_wait_limit'):
        client.chat([])
    assert len(model.calls) == manager.snapshot()['requests'] == 1 and waits == []


def test_quota_exhaustion_before_retry_does_not_make_second_call(tmp_path):
    _, manager, model, _, client = make_client(tmp_path, [ConnectionError('offline fixture')], requests=1)
    with pytest.raises(BudgetStop, match='request_limit'):
        client.chat([])
    assert len(model.calls) == manager.snapshot()['requests'] == 1


def test_cancel_during_backoff_stops_before_next_attempt(tmp_path):
    holder = {}
    def wait(_seconds):
        holder['store'].request_cancel('task')
    store, manager, model, _, client = make_client(tmp_path, [ProviderError(503)], wait=wait)
    holder['store'] = store
    with pytest.raises(BudgetStop, match='cancellation_requested'):
        client.chat([])
    assert len(model.calls) == manager.snapshot()['requests'] == 1


def test_stream_eof_or_partial_response_is_not_replayed_on_backup(tmp_path):
    _, manager, model, waits, client = make_client(tmp_path, [ModelProtocolError('stream_eof_before_finish')], fallback=['backup'])
    with pytest.raises(ModelProtocolError):
        client.chat([])
    assert len(model.calls) == manager.snapshot()['requests'] == 1 and waits == []


def test_summary_retry_keeps_original_request_purpose(tmp_path):
    store, manager, model, _, client = make_client(tmp_path, [ProviderError(503), LLMResponse(content='summary')])
    assert client.summary_client().chat([]).content == 'summary'
    events = [event for event in store.events.query('task') if event['type'] == 'model.attempt_reserved']
    assert all(event['payload']['request_purpose'] == 'summary' for event in events)
    assert len(model.calls) == 2 and manager.snapshot()['rounds'] == 0


def test_http_date_retry_after_and_invalid_values():
    assert retry_after(ProviderError(429, 'Thu, 01 Jan 1970 00:00:10 GMT'), now=lambda: 5) == 5
    assert retry_after(ProviderError(429, 'nan')) is None
    assert retry_after(ProviderError(429, 'invalid date')) is None
    assert retry_after(ProviderError(429, '-1')) == 0


def test_summary_auth_failure_stops_next_main_request_instead_of_hiding_it(tmp_path):
    from mendtrace.context import ContextManager

    _, manager, model, _, client = make_client(tmp_path, [ProviderError(401)])
    assert ContextManager()._get_summary([{'role': 'user', 'content': 'old context'}], client.summary_client()) == '(no extractable context)'
    with pytest.raises(BudgetStop, match='authentication'):
        client.chat([])
    assert len(model.calls) == manager.snapshot()['requests'] == 1
