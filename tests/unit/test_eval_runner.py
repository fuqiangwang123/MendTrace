"""Software orchestration tests; fake trials never represent model repair scores."""
from pathlib import Path

import pytest

from mendtrace.evaluation import runner
from mendtrace.evaluation.dataset import load_frozen_dataset
from mendtrace.evaluation.results import read_document


@pytest.fixture
def evaluation(monkeypatch, tmp_path):
    dataset = load_frozen_dataset()
    ids = [case.id for case in dataset.cases[:3]]
    admission = {'eligible_case_ids': ids, 'admission_hash': 'a' * 64, 'image_id': 'sha256:' + 'b' * 64,
                 'cases': [{'case_id': identifier, 'source': str(tmp_path / 'source' / identifier),
                            'admitted': True} for identifier in ids]}
    monkeypatch.setattr(runner, 'load_admission', lambda _: (dataset, admission))
    monkeypatch.setattr(runner, 'engine_source_hash', lambda: 'c' * 64)
    return runner.EvaluationRunner('unit-only', None), ids


def failed_trial(case, admission, output, cli, **kwargs):
    return {'case_id': case.id, 'verdict': 'blocked', 'reason': 'docker_unavailable',
            'report': str(output / 'report')}


def test_mislabeled_enhancement_is_rejected_before_creating_output(evaluation, tmp_path):
    from mendtrace.indexing.repomap import RepoMapEvaluationProvider

    engine, _ = evaluation
    output = tmp_path / 'mislabeled'
    with pytest.raises(ValueError, match='provider kind'):
        engine.run(output, enhancement='skills', context_factory=RepoMapEvaluationProvider())
    assert not output.exists()


def test_all_rows_exist_before_first_trial_and_failures_do_not_shrink_denominator(evaluation, tmp_path, monkeypatch):
    engine, ids = evaluation
    output = tmp_path / 'run'

    def trial(case, admission, target, cli, **kwargs):
        rows = read_document(output / 'results.json')['results']
        assert [row['case_id'] for row in rows] == ids
        assert len(rows) == 3
        if case.id == ids[0]:
            assert rows[0]['verdict'] == 'unknown' and rows[1]['verdict'] == 'not_run'
            raise RuntimeError('private details must not be exported')
        return failed_trial(case, admission, target, cli, **kwargs)

    monkeypatch.setattr(runner, 'run_case', trial)
    result = engine.run(output)
    assert result['metrics']['denominator'] == 3
    assert result['metrics']['states']['unknown'] == 1
    assert result['metrics']['states']['blocked'] == 2
    assert result['metrics']['cost_usd'] is None
    assert 'private details' not in (output / 'results.json').read_text(encoding='utf-8')
    assert result['run']['real_model_effect_measured'] is False
    assert runner.summarize_run(output)['metrics'] == result['metrics']


def test_interrupted_first_trial_preserves_all_not_run_rows(evaluation, tmp_path, monkeypatch):
    engine, ids = evaluation

    def interrupt(*args, **kwargs):
        raise KeyboardInterrupt

    monkeypatch.setattr(runner, 'run_case', interrupt)
    result = engine.run(tmp_path / 'run')
    assert [row['verdict'] for row in result['results']] == ['cancelled', 'not_run', 'not_run']
    assert result['metrics']['denominator'] == len(ids)
    assert result['run']['status'] == 'interrupted'


def test_existing_output_and_unregistered_cases_have_no_trials(evaluation, tmp_path, monkeypatch):
    engine, ids = evaluation
    monkeypatch.setattr(runner, 'run_case', lambda *a, **k: pytest.fail('must not execute'))
    existing = tmp_path / 'existing'
    existing.mkdir()
    marker = existing / 'marker'
    marker.write_bytes(b'preserve')
    with pytest.raises(FileExistsError):
        engine.run(existing)
    assert marker.read_bytes() == b'preserve'
    for selection in [ids * 2, ['SYN-unknown']]:
        with pytest.raises(ValueError):
            engine.run(tmp_path / 'invalid', case_ids=selection)
    assert not (tmp_path / 'invalid').exists()


def test_single_case_selection_and_source_boundary(evaluation, tmp_path, monkeypatch):
    engine, ids = evaluation
    monkeypatch.setattr(runner, 'run_case', failed_trial)
    result = engine.run(tmp_path / 'one', case_ids=[ids[1]])
    assert result['metrics']['denominator'] == 1 and result['results'][0]['case_id'] == ids[1]
    with pytest.raises(ValueError, match='outside admitted source'):
        engine.run(Path(engine.admission['cases'][0]['source']) / 'bad')


def test_engine_change_during_trial_cannot_be_verified(evaluation, tmp_path, monkeypatch):
    engine, ids = evaluation
    frozen = ['c' * 64]
    monkeypatch.setattr(runner, 'engine_source_hash', lambda: frozen[0])

    def changed(case, admission, target, cli, **kwargs):
        frozen[0] = 'd' * 64
        return {**failed_trial(case, admission, target, cli), 'verdict': 'verified'}

    monkeypatch.setattr(runner, 'run_case', changed)
    result = engine.run(tmp_path / 'changed', case_ids=[ids[0]])
    assert result['results'][0]['verdict'] == 'unknown'
    assert result['results'][0]['reason'] == 'engine_changed_during_run'


def test_selected_skill_refs_are_frozen_before_task_preparation(tmp_path, monkeypatch):
    from types import SimpleNamespace

    reference = 'skill-' + 'f' * 64
    factory = SimpleNamespace(frozen_refs=(reference,))
    case = load_frozen_dataset().cases[0]
    admission = {'source': str(tmp_path / 'source'), 'source_commit': 'b' * 40,
                 'profile': {}, 'profile_hash': 'a' * 64}
    monkeypatch.setattr(runner.VerificationProfile, 'from_dict', lambda _: SimpleNamespace(sha256='a' * 64))
    captured = []

    def prepare(*args, **kwargs):
        captured.append(kwargs.get('skill_refs'))
        raise ValueError('stop before controller, Docker or model')

    monkeypatch.setattr(runner, 'prepare_case_task', prepare)
    with pytest.raises(ValueError, match='stop before controller'):
        runner.run_case(case, admission, tmp_path / 'run', None, context_factory=factory)
    assert captured == [(reference,)]
