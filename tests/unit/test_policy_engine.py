"""Policy ordering and snapshots independently of tool execution."""
from types import SimpleNamespace

import pytest

from mendtrace.policy.engine import PolicyEngine, ToolBinding
from mendtrace.policy.paths import PolicyDenied


@pytest.mark.parametrize('state', ['created', 'ready', 'blocked', 'cancelled', 'running'])
@pytest.mark.parametrize('plan', [False, True])
@pytest.mark.parametrize('write,external', [(False, False), (True, False), (False, True)])
def test_task_and_plan_rules_precede_approval(state, plan, write, external):
    engine = PolicyEngine()
    binding = ToolBinding(SimpleNamespace(name='fixture'), write=write, external=external)
    spec = SimpleNamespace(task_id='task', input_hash='a' * 64)
    task = {'state': state, 'cancel_requested': False, 'current_version': 1}
    if state != 'running' or (plan and (write or external)):
        with pytest.raises(PolicyDenied):
            engine.evaluate(task, spec, binding, {}, None, plan_mode=plan)
    else:
        decision = engine.evaluate(task, spec, binding, {}, None, plan_mode=plan)
        assert decision.effect == ('ask' if write or external else 'allow')


def test_operation_scope_contains_hashes_instead_of_argument_content():
    engine = PolicyEngine('policy-1')
    binding = ToolBinding(SimpleNamespace(name='fixture'), external=True)
    spec = SimpleNamespace(task_id='task', input_hash='a' * 64)
    task = {'state': 'running', 'cancel_requested': False, 'current_version': 1}
    first = engine.evaluate(task, spec, binding, {'value': 'confidential-fixture'}, None)
    second = engine.evaluate(task, spec, binding, {'value': 'changed'}, None)
    assert first.operation_hash != second.operation_hash
    assert 'confidential-fixture' not in first.scope
    task['cancel_requested'] = True
    with pytest.raises(PolicyDenied):
        engine.evaluate(task, spec, binding, {}, None)
