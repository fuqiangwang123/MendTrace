"""Software contracts for fixed denominators; these tests are not model scores."""
from dataclasses import replace

import pytest

from mendtrace.evaluation.contracts import RunSpec, compare_runs
from mendtrace.evaluation.metrics import STATES, classify_failure, compute_metrics
from mendtrace.tasks.spec import canonical_json, digest


def run_spec(ids=('a',)):
    return RunSpec('a'*64, 'b'*64, 'c'*64, 'scripted', 'scripted-repair', 'd'*64, 'e'*64,
                   'sha256:'+'f'*64, digest(canonical_json(list(ids)).encode()))


def test_frozen_denominator_includes_all_terminal_missing_and_unknown_cases():
    ids = sorted(STATES) + ['missing']
    rows = [{'case_id': state, 'verdict': state} for state in sorted(STATES)]
    result = compute_metrics(rows, ids)
    assert result['denominator'] == 8 and result['verified_rate'] == 1/8
    assert result['states']['not_run'] == 2 and sum(result['states'].values()) == 8
    assert all(result[field] is None for field in ('prompt_tokens', 'completion_tokens', 'cost_usd', 'elapsed_seconds'))
    assert compute_metrics([], [])['verified_rate'] is None


def test_actual_zero_and_missing_usage_are_distinct():
    rows = [{'case_id': 'a', 'verdict': 'verified', 'requests': 2, 'actions': 3, 'tool_failures': 0,
             'prompt_tokens': None, 'completion_tokens': None, 'cost_usd': None, 'elapsed_seconds': 1.25},
            {'case_id': 'b', 'verdict': 'blocked', 'requests': 0, 'actions': 0, 'tool_failures': 0,
             'prompt_tokens': 0, 'completion_tokens': 0, 'cost_usd': 0, 'elapsed_seconds': 0.5}]
    result = compute_metrics(rows, ['a', 'b'])
    assert result['requests'] == 2 and result['actions'] == 3 and result['tool_failures'] == 0
    assert result['elapsed_seconds'] == 1.75 and result['cost_usd'] is None and result['prompt_tokens'] is None


@pytest.mark.parametrize('rows,ids', [([{'case_id': 'a', 'verdict': 'verified'}]*2, ['a']),
                                    ([{'case_id': 'a', 'verdict': 'verified'}], ['a','a']),
                                    ([{'case_id': 'b', 'verdict': 'verified'}], ['a']),
                                    ([{'case_id': 'a', 'verdict': 'pending'}], ['a'])])
def test_duplicate_extra_or_unsupported_results_are_rejected(rows, ids):
    with pytest.raises(ValueError):
        compute_metrics(rows, ids)


@pytest.mark.parametrize('value', [-1, True, float('nan'), float('inf'), 10**1000])
def test_invalid_cost_or_boolean_counts_never_become_measured_metrics(value):
    with pytest.raises(ValueError):
        compute_metrics([{'case_id': 'a', 'verdict': 'verified', 'cost_usd': value}], ['a'])


@pytest.mark.parametrize('state,reason,expected', [('blocked','policy_denied','policy_or_permission'),
    ('stopped','task_budget_exhausted','budget_exhausted'),('blocked','assets_tampered','integrity_or_tampering'),
    ('blocked','evidence_unavailable','evidence_or_protocol'),('blocked','docker_unavailable','environment_or_execution'),
    ('failed','no_patch','repair_failed'),('cancelled',None,'cancelled'),('unknown',None,'unknown'),('not_run',None,'not_run')])
def test_failure_categories_preserve_policy_and_environment_causes(state, reason, expected):
    assert classify_failure({'verdict': state, 'reason': reason}) == expected


def test_single_variable_comparison_preserves_dataset_script_budget_image_and_selection():
    base = run_spec()
    enhanced = replace(base, enhancement='skills', enhancement_hash='1'*64)
    rows = [{'case_id': 'a', 'verdict': 'verified'}]
    result = compare_runs(base, enhanced, rows, rows, iter(['a']))
    assert result['verified_rate_delta'] == 0 and result['real_model_effect_measured'] is False
    for field in ['dataset_hash','admission_hash','engine_source_hash','model_script_hash','budget_hash','selection_hash']:
        with pytest.raises(ValueError):
            compare_runs(base, replace(enhanced, **{field:'2'*64}), rows, rows, ['a'])
    with pytest.raises(ValueError):
        compare_runs(base, replace(enhanced,image_id='sha256:'+'3'*64), rows, rows, ['a'])
    with pytest.raises(ValueError):
        compare_runs(base, enhanced, rows, rows, ['different'])


def test_declared_mode_alone_is_not_real_model_evidence():
    with pytest.raises(ValueError):
        replace(run_spec(), enhancement='skills')
    with pytest.raises(ValueError):
        replace(run_spec(), model_mode='api')
    base = replace(run_spec(), model_mode='api', model_script_hash=None, model_configuration_hash='5'*64)
    enhanced = replace(base, enhancement='memory', enhancement_hash='4'*64)
    rows = [{'case_id': 'a', 'verdict': 'unknown'}]
    assert compare_runs(base, enhanced, rows, rows, ['a'])['real_model_effect_measured'] is False
