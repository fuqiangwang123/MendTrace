"""Finite limits and immutable trusted ceilings, then durable ledger accounting."""
from dataclasses import replace

import pytest

from mendtrace.models.protocol import ModelCapabilities
from mendtrace.runtime.budget import BudgetLimits, BudgetManager, BudgetStop
from mendtrace.storage.database import Database, StorageError
from mendtrace.tasks.spec import TaskSpec
from mendtrace.tasks.store import TaskStore


@pytest.mark.parametrize('field,value', [('max_requests', 0), ('max_requests', True), ('max_requests', 10001),
                                      ('max_rounds', -1), ('max_total_tokens', None), ('max_output_tokens', 0),
                                      ('request_timeout', float('inf')), ('task_timeout', 0), ('task_timeout', True),
                                      ('max_cost', float('nan')), ('max_cost', -1)])
def test_limits_reject_unbounded_or_wrongly_typed_values(field, value):
    with pytest.raises(ValueError):
        replace(BudgetLimits(), **{field: value})


def test_frozen_input_only_reduces_trusted_limits():
    spec = TaskSpec('task', 'local_issue', 'fixture', 'repo', 'a' * 40, ('src/a.py',), (), (), 'exec', 'verify', {'max_requests': 2})
    assert BudgetLimits.from_spec(spec).max_requests == 2
    for limits in [{'max_requests': 100}, {'max_rounds': None}, {'unknown': 1}]:
        with pytest.raises(ValueError):
            BudgetLimits.from_spec(replace(spec, budget_limits=limits))


def test_output_space_and_capabilities_are_explicit():
    with pytest.raises(ValueError):
        BudgetLimits(max_total_tokens=10, max_output_tokens=11)
    for values in [{'context_window': True}, {'context_window': 0}, {'tool_calling': 'yes'}, {'usage_available': 1}]:
        with pytest.raises(ValueError):
            ModelCapabilities(**values)
    assert ModelCapabilities().usage_available is False


@pytest.fixture
def budget_store(tmp_path):
    store = TaskStore(Database(tmp_path / 'budget.sqlite'))
    store.create(TaskSpec('task', 'local_issue', 'fixture', 'repo', 'a' * 40, ('src/a.py',), (), (), 'exec', 'verify'))
    store.transition('task', 0, 'preparing')
    store.transition('task', 1, 'ready')
    lease = store.acquire_lease('task', 'worker', ttl=300)
    store.transition('task', 2, 'running', lease=lease)
    return store


def test_shared_purpose_ledger_and_restart_do_not_reset_budget(budget_store):
    limits = BudgetLimits(max_requests=2, max_total_tokens=200, max_output_tokens=20)
    manager = BudgetManager(budget_store, 'task', limits)
    manager.begin_round()
    first = manager.reserve('fixture', 30, purpose='summary')
    manager.start(first)
    manager.record(first, usage_known=True, prompt_tokens=10, completion_tokens=2)
    second = manager.reserve('fixture', 30, purpose='fallback')
    manager.start(second)
    manager.record(second, state='failed', error='stream_interrupted')
    reopened = BudgetManager(TaskStore(Database(budget_store.database.path)), 'task', limits)
    state = reopened.snapshot()
    assert state['requests'] == 2 and state['rounds'] == 1 and state['charged_or_reserved_tokens'] == 62
    assert state['usage_unknown_attempts'] == 1 and state['cost'] is None
    assert state['attempts'][1]['prompt_tokens'] is None and state['attempts'][1]['completion_tokens'] is None
    with pytest.raises(BudgetStop, match='request_limit'):
        reopened.reserve('fixture', 1)
    assert reopened.snapshot()['stop_reason'] == 'request_limit'


def test_unknown_usage_is_conservative_and_unstarted_release_is_explicit(budget_store):
    limits = BudgetLimits(max_total_tokens=50, max_output_tokens=20)
    manager = BudgetManager(budget_store, 'task', limits)
    reserved = manager.reserve('fixture', 30)
    manager.release(reserved)
    assert manager.snapshot()['requests'] == 0 and manager.snapshot()['charged_or_reserved_tokens'] == 0
    attempt = manager.reserve('fixture', 30)
    manager.start(attempt)
    manager.record(attempt, usage_known=True, prompt_tokens=True, completion_tokens=None)
    assert manager.snapshot()['charged_or_reserved_tokens'] == 50
    assert manager.snapshot()['attempts'][-1]['prompt_tokens'] is None
    with pytest.raises(BudgetStop, match='only_unstarted'):
        manager.release(attempt)
    with pytest.raises(BudgetStop, match='token_limit'):
        manager.reserve('fixture', 1)


def test_amount_constraints_require_explicit_prices_and_keep_unknown_cost(budget_store):
    limits = BudgetLimits(max_cost=0.1, max_output_tokens=20)
    manager = BudgetManager(budget_store, 'task', limits)
    with pytest.raises(BudgetStop, match='trusted_price_missing'):
        manager.reserve('unknown', 20)
    with pytest.raises(BudgetStop, match='configuration_changed'):
        BudgetManager(budget_store, 'task', limits, prices={'known': [1, 1]})


def test_known_zero_price_is_distinct_from_missing_price(budget_store):
    manager = BudgetManager(budget_store, 'task', prices={'fixture': (0, 0)})
    reservation = manager.reserve('fixture', 10)
    manager.start(reservation)
    manager.record(reservation, usage_known=True, prompt_tokens=5, completion_tokens=3)
    assert manager.snapshot()['cost'] == 0 and manager.snapshot()['usage_unknown_attempts'] == 0


def test_round_deadline_cancellation_and_open_attempt_cannot_be_bypassed(budget_store):
    now = [100.0]
    manager = BudgetManager(budget_store, 'task', BudgetLimits(max_rounds=1), clock=lambda: now[0])
    manager.begin_round()
    with pytest.raises(BudgetStop, match='round_limit'):
        manager.begin_round()
    with pytest.raises(BudgetStop, match='round_limit'):
        manager.reserve('fixture', 10)
    budget_store.request_cancel('task')
    with pytest.raises(BudgetStop, match='cancellation_requested'):
        manager.reserve('fixture', 10)
    assert manager.snapshot()['requests'] == 0


def test_task_deadline_and_unresolved_attempt_survive_reopen(budget_store):
    now = [100.0]
    limits = BudgetLimits(task_timeout=2)
    manager = BudgetManager(budget_store, 'task', limits, clock=lambda: now[0])
    attempt = manager.reserve('fixture', 10)
    with pytest.raises(BudgetStop, match='unfinished_model_attempt'):
        manager.reserve('fixture', 10)
    manager.release(attempt)
    now[0] = 103
    with pytest.raises(BudgetStop, match='task_deadline'):
        manager.reserve('fixture', 10)


def test_mandatory_attempt_audit_failure_rolls_back_reservation(budget_store, monkeypatch):
    manager = BudgetManager(budget_store, 'task')
    original = budget_store.events.emit
    def emit(event, **kwargs):
        if event.type == 'model.attempt_reserved':
            raise StorageError('injected audit failure')
        return original(event, **kwargs)
    monkeypatch.setattr(budget_store.events, 'emit', emit)
    with pytest.raises(StorageError):
        manager.reserve('fixture', 10)
    assert manager.snapshot()['requests'] == 0 and manager.snapshot()['attempts'] == []


def test_trusted_price_settlement_and_actual_token_overrun_are_not_erased(budget_store):
    limits = BudgetLimits(max_total_tokens=50, max_output_tokens=20, max_cost=1)
    manager = BudgetManager(budget_store, 'task', limits, prices={'fixture': (1, 2)})
    attempt = manager.reserve('fixture', 10)
    manager.start(attempt)
    manager.record(attempt, usage_known=True, prompt_tokens=40, completion_tokens=20)
    state = manager.snapshot()
    assert state['charged_or_reserved_tokens'] == 60 and state['cost'] == pytest.approx(80 / 1000000)
    with pytest.raises(BudgetStop, match='token_limit'):
        manager.reserve('fixture', 1)


def test_request_deadline_is_recomputed_at_actual_start(budget_store):
    now = [100.0]
    manager = BudgetManager(budget_store, 'task', BudgetLimits(task_timeout=2), clock=lambda: now[0])
    attempt = manager.reserve('fixture', 10)
    now[0] = 101
    assert manager.start(attempt) == 1


def test_cost_reservation_prevents_unaffordable_attempt(budget_store):
    manager = BudgetManager(budget_store, 'task', BudgetLimits(max_cost=0.000001), prices={'fixture': (1, 1)})
    with pytest.raises(BudgetStop, match='cost_limit'):
        manager.reserve('fixture', 1)
    assert manager.snapshot()['attempts'] == []
