"""F009.5 projections preserve frozen identities and reject inconsistent records."""
import pytest

from mendtrace.evaluation import runner
from mendtrace.evaluation.results import read_document, write_document
from tests.unit import test_eval_runner

evaluation = test_eval_runner.evaluation


@pytest.fixture
def completed(evaluation, tmp_path, monkeypatch):
    engine, _ = evaluation
    monkeypatch.setattr(runner, 'run_case', test_eval_runner.failed_trial)
    output = tmp_path / 'run'
    value = engine.run(output)
    return output, value


def test_aggregate_file_cannot_override_original_records(completed):
    output, value = completed
    write_document(output / 'summary.json', {'metrics': {'verified_rate': 1}})
    result = runner.summarize_run(output)
    assert result['metrics'] == value['metrics']
    assert result['metrics']['verified'] == 0 and result['metrics']['denominator'] == 3
    assert result['real_model_effect_measured'] is False


@pytest.mark.parametrize('corruption', ['missing_row', 'different_id', 'selection', 'csv'])
def test_result_projection_and_denominator_drift_are_rejected(completed, corruption):
    output, _ = completed
    rows = read_document(output / 'results.json')
    if corruption == 'missing_row':
        rows['results'].pop()
        write_document(output / 'results.json', rows)
    elif corruption == 'different_id':
        rows['results'][0]['case_id'] = 'SYN-H04'
        write_document(output / 'results.json', rows)
    elif corruption == 'selection':
        manifest = read_document(output / 'run.json')
        manifest['selected_case_ids'].pop()
        write_document(output / 'run.json', manifest)
    else:
        path = output / 'results.csv'
        path.write_text(path.read_text(encoding='utf-8').replace('blocked', 'verified'), encoding='utf-8')
    with pytest.raises(ValueError):
        runner.summarize_run(output)


def test_verified_text_without_report_evidence_becomes_unknown(completed):
    from mendtrace.evaluation.results import encode_csv

    output, _ = completed
    rows = read_document(output / 'results.json')
    rows['results'][0]['verdict'] = 'verified'
    write_document(output / 'results.json', rows)
    (output / 'results.csv').write_text(encode_csv(rows['results']), encoding='utf-8')
    result = runner.summarize_run(output)
    assert result['metrics']['verified'] == 0
    assert result['metrics']['states']['unknown'] == 1
    assert len(result['evidence_issues']) == 1
