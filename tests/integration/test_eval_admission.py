"""Admission is fixed before trials and must retain actual SQLite/artifact proof."""
import json
import uuid
from pathlib import Path

import pytest

from mendtrace.evaluation.admission import admit_tasks, load_admission
from mendtrace.evaluation.dataset import checksum, load_frozen_dataset
from mendtrace.evaluation.results import write_document
from mendtrace.evidence.artifacts import ArtifactStore
from mendtrace.evidence.report import ReportBuilder
from mendtrace.storage.database import Database
from mendtrace.tasks.store import TaskStore


def rejected_admission():
    dataset = load_frozen_dataset()
    value = {'kind':'synthetic_admission','dataset_hash':dataset.sha256,'dataset_id':dataset.id,'dataset_version':dataset.version,
             'image_id':'sha256:'+'a'*64,'selected_case_ids':['SYN-D01'],'eligible_case_ids':[],
             'cases':[{'case_id':'SYN-D01','admitted':False,'status':'rejected'}], 'frozen':True,
             'source_kind':'synthetic_original','license':'MIT','real_model_effect_measured':False}
    value['admission_hash'] = checksum(value)
    return value


@pytest.mark.parametrize('change', ['unfinished','eligible','duplicate','extra','dataset_version','source_kind','license','measured','image'])
def test_freeze_rejects_drift_even_if_a_record_checksum_is_recomputed(tmp_path, change):
    value = rejected_admission()
    if change == 'unfinished':
        value['frozen'] = False
    elif change == 'eligible':
        value['eligible_case_ids'] = ['SYN-D01']
    elif change == 'duplicate':
        value['selected_case_ids'] *= 2
    elif change == 'extra':
        value['cases'].append({'case_id':'SYN-D02','admitted':False,'status':'rejected'})
    elif change == 'dataset_version':
        value['dataset_version'] = '2'
    elif change == 'source_kind':
        value['source_kind'] = 'real_repository'
    elif change == 'license':
        value['license'] = 'unknown'
    elif change == 'measured':
        value['real_model_effect_measured'] = True
    else:
        value['image_id'] = 'mutable:latest'
    value['admission_hash'] = checksum({key:item for key,item in value.items() if key != 'admission_hash'})
    target = tmp_path/'admission.json'
    write_document(target,value)
    with pytest.raises(ValueError):
        load_admission(target)


def test_zero_eligible_denominator_stays_explicit_and_no_task_is_invented(tmp_path):
    value = rejected_admission()
    target = tmp_path/'admission.json'
    write_document(target,value)
    dataset, frozen = load_admission(target)
    assert frozen['eligible_case_ids'] == [] and len(frozen['cases']) == 1 and len(dataset.cases) == 8
    assert not (tmp_path/'cases').exists()


def test_task_label_alone_cannot_pass_readonly_evidence_inspection(owned_workspace, tmp_path):
    _, spec, _ = owned_workspace
    store = TaskStore(Database(tmp_path/'facts.sqlite'))
    store.create(spec)
    with store.database.transaction() as connection:
        connection.execute("UPDATE tasks SET state='verified' WHERE id=?",(spec.task_id,))
    artifacts = ArtifactStore(store.database,tmp_path/'artifacts')
    before = store.get(spec.task_id)
    result = ReportBuilder(store,artifacts).inspect(spec.task_id)
    assert result['verdict'] == 'unknown' and result['execution_started'] is False
    assert store.get(spec.task_id) == before and not (tmp_path/'report').exists()


@pytest.mark.parametrize('corruption', ['live_stderr','exported_patch'])
def test_real_gold_admission_cannot_survive_missing_or_corrupt_proof(tmp_path, docker_cli, docker_image, corruption):
    # Keep Windows Docker bind paths short and app-owned; preserve failed runs.
    local = Path(__file__).resolve().parents[2] / '.local'
    root = local / ('ea-' + uuid.uuid4().hex[:8])
    assert root.is_relative_to(local) and not root.exists()
    data = admit_tasks(root,docker_image,docker_cli,case_ids=['SYN-D01'])
    assert data['eligible_case_ids'] == ['SYN-D01']
    _, before = load_admission(root/'admission.json')
    case_root = root/'cases/SYN-D01'
    store = TaskStore(Database(case_root/'facts.sqlite'))
    task_id = data['cases'][0]['task_id']
    artifacts = ArtifactStore(store.database,case_root/'artifacts')
    inspect = ReportBuilder(store,artifacts).inspect(task_id)
    assert inspect['verdict'] == 'verified' and inspect['execution_started'] is False
    if corruption == 'live_stderr':
        with store.database.transaction() as connection:
            row = connection.execute("SELECT result_json FROM verifications WHERE phase='candidate'").fetchone()
            identifier = json.loads(row['result_json'])['stderr_artifact_id']
            relative = connection.execute('SELECT relative_path FROM artifacts WHERE id=?',(identifier,)).fetchone()[0]
        (artifacts.root/relative).write_bytes(b'corrupted evidence')
        assert ReportBuilder(store,artifacts).inspect(task_id)['verdict'] == 'unknown'
    else:
        (case_root/'report/patch.diff').write_bytes(b'corrupted export')
    with pytest.raises(ValueError):
        load_admission(root/'admission.json')
    assert data['admission_hash'] == before['admission_hash']
    assert (case_root/'source/src/app.py').read_bytes() == load_frozen_dataset().cases[0].source.encode()
