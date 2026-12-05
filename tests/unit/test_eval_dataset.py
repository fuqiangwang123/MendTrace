"""Versioned public synthetic bytes and strict result records, no target imports."""
import json

import pytest

from mendtrace.evaluation.dataset import VERSION_ONE_SHA256, checksum, load_frozen_dataset
from mendtrace.evaluation.results import decode_csv, encode_csv, read_document, write_document


def dataset_document():
    from pathlib import Path

    from mendtrace.evaluation import dataset
    return json.loads((Path(dataset.__file__).parent / 'data/synthetic-v1.json').read_text(encoding='utf-8'))


def test_eight_cases_have_frozen_bytes_splits_cases_and_explicit_mit_provenance():
    data = load_frozen_dataset()
    assert data.sha256 == VERSION_ONE_SHA256 and len(data.cases) == 8
    assert sum(case.split == 'development' for case in data.cases) == 4
    assert sum(case.split == 'evaluation_public' for case in data.cases) == 4
    assert len(data.fault_scenarios) == 6 and data.public_evaluation_not_blind
    for case in data.cases:
        assert case.source != case.fixed_source and case.license == 'MIT' and case.source_kind == 'synthetic_original'
        assert case.case_ids == ('tests/test_app.py::test_bug', 'tests/test_app.py::test_regression')
        assert case.baseline_failed == ('tests/test_app.py::test_bug',)


@pytest.mark.parametrize('change', ['hash','rehashed_content','duplicate','split','license','version'])
def test_changed_fixture_cannot_silently_reuse_the_frozen_dataset_version(tmp_path, change):
    data = dataset_document()
    if change == 'hash':
        data['dataset_sha256'] = '0'*64
    elif change == 'rehashed_content':
        row = data['cases'][0]
        row['source'] += '# changed\n'
        row['content_sha256'] = checksum({key:value for key,value in row.items() if key != 'content_sha256'})
    elif change == 'duplicate':
        data['cases'][1] = data['cases'][0]
    elif change == 'split':
        data['cases'][0]['split'] = 'evaluation_public'
    elif change == 'license':
        data['license'] = 'unknown'
    else:
        data['version'] = '2'
    if change != 'hash':
        data['dataset_sha256'] = checksum({key:value for key,value in data.items() if key != 'dataset_sha256'})
    path = tmp_path/'changed.json'
    path.write_text(json.dumps(data),encoding='utf-8')
    with pytest.raises(ValueError):
        load_frozen_dataset(path)


def test_duplicate_json_fields_and_unbounded_input_are_rejected_before_admission(tmp_path):
    path = tmp_path/'bad.json'
    path.write_text('{"schema_version":1,"schema_version":1}',encoding='utf-8')
    with pytest.raises(ValueError):
        load_frozen_dataset(path)
    path.write_bytes(b'x' * (1024 * 1024 + 1))
    with pytest.raises(ValueError):
        load_frozen_dataset(path)


def test_owned_checksummed_record_keeps_null_and_detects_edits(tmp_path):
    target = tmp_path/'record.json'
    payload = {'cost':None,'state':'not_run'}
    write_document(target,payload)
    assert read_document(target) == payload
    data = json.loads(target.read_text(encoding='utf-8'))
    data['payload']['cost'] = 0
    target.write_text(json.dumps(data),encoding='utf-8')
    with pytest.raises(ValueError):
        read_document(target)


def test_csv_projection_preserves_unknown_usage_and_actual_zero():
    from mendtrace.evaluation.metrics import compute_metrics
    rows = [{'case_id':'SYN-D01','verdict':'verified','requests':2,'actions':3,'cost_usd':None},
            {'case_id':'SYN-D02','verdict':'blocked','reason':'policy_denied','requests':0,'actions':0,'cost_usd':0}]
    assert compute_metrics(rows,['SYN-D01','SYN-D02']) == compute_metrics(decode_csv(encode_csv(rows)),['SYN-D01','SYN-D02'])


@pytest.mark.parametrize('reason', ['=formula','+formula','-external','@formula'])
def test_csv_machine_reason_never_becomes_spreadsheet_formula(reason):
    with pytest.raises(ValueError):
        encode_csv([{'case_id':'SYN-D01','verdict':'unknown','reason':reason}])
