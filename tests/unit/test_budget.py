"""Finite limits and immutable trusted ceilings, then durable ledger accounting."""
from dataclasses import replace

import pytest

from mendtrace.models.protocol import ModelCapabilities
from mendtrace.runtime.budget import BudgetLimits
from mendtrace.tasks.spec import TaskSpec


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
