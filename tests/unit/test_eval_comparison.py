"""Comparison orchestration uses software fixture records, not P1 benefit evidence."""
import json
from dataclasses import asdict, replace

import pytest

from mendtrace.evaluation import cli
from mendtrace.evaluation.comparison import compare_outputs
from mendtrace.evaluation.contracts import RunSpec
from mendtrace.evaluation.dataset import checksum
from mendtrace.evaluation.results import read_document, write_document
from tests.unit import test_eval_runner

evaluation = test_eval_runner.evaluation


@pytest.fixture
def pair(evaluation, tmp_path, monkeypatch):
    from mendtrace.evaluation import runner

    engine, _ = evaluation
    monkeypatch.setattr(runner, 'run_case', test_eval_runner.failed_trial)
    before, after = tmp_path / 'before', tmp_path / 'after'
    engine.run(before)
    engine.run(after)
    manifest = read_document(after / 'run.json')
    manifest['spec'] = asdict(replace(RunSpec(**manifest['spec']), enhancement='skills', enhancement_hash='e' * 64))
    manifest['run_hash'] = checksum({'run_id': manifest['run_id'], 'spec': manifest['spec'],
                                     'selected_case_ids': manifest['selected_case_ids']})
    write_document(after / 'run.json', manifest)
    rows = read_document(after / 'results.json')
    rows['run_hash'] = manifest['run_hash']
    write_document(after / 'results.json', rows)
    return before, after


def test_single_variable_pair_preserves_unknown_cost_and_disclaims_model_effect(pair):
    result = compare_outputs(*pair)
    assert result['baseline']['denominator'] == 3 and result['enhanced']['denominator'] == 3
    assert result['verified_rate_delta'] == 0
    assert result['baseline']['cost_usd'] is None
    assert result['real_model_effect_measured'] is False
    assert result['scope'] == 'public_synthetic_protocol'


def test_two_no_enhancement_runs_cannot_claim_an_ablation(evaluation, tmp_path, monkeypatch):
    from mendtrace.evaluation import runner

    engine, _ = evaluation
    monkeypatch.setattr(runner, 'run_case', test_eval_runner.failed_trial)
    before, after = tmp_path / 'before', tmp_path / 'after'
    engine.run(before)
    engine.run(after)
    with pytest.raises(ValueError, match='only one enhancement'):
        compare_outputs(before, after)


def test_cli_comparison_has_no_execution_or_improvement_claim(pair, capsys):
    assert cli.main(['compare', str(pair[0]), str(pair[1])]) is None
    result = json.loads(capsys.readouterr().out)
    assert result['verified_rate_delta'] == 0
    assert 'limitations' in result and result['real_model_effect_measured'] is False
