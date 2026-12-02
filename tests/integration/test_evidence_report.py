"""Exports reproduce database facts; source input, patches and artifacts stay distinct."""
import hashlib
import io
import json

import pytest

from mendtrace.evidence.artifacts import ArtifactStore, CaptureLimits, EvidenceError
from mendtrace.evidence.events import EventSink
from mendtrace.evidence.redaction import Redactor
from mendtrace.evidence.report import ReportBuilder, read_jsonl
from mendtrace.repair_cli import main
from mendtrace.repository.patch import build_patch
from mendtrace.storage.database import Database
from mendtrace.tasks.store import TaskStore


def report_setup(owned_workspace, tmp_path):
    _, spec, handle = owned_workspace
    database = Database(tmp_path / 'facts.sqlite')
    redactor = Redactor(['fixture-credential'])
    store = TaskStore(database, events=EventSink(database, redactor=redactor))
    store.create(spec)
    artifacts = ArtifactStore(database, tmp_path / 'artifacts', redactor=redactor, events=store.events)
    return spec, handle, store, artifacts, ReportBuilder(store, artifacts)


def test_reports_are_repeatable_hashed_and_never_overwrite(owned_workspace, tmp_path):
    spec, handle, store, artifacts, builder = report_setup(owned_workspace, tmp_path)
    ref = artifacts.capture(io.BytesIO(b'fixture-credential output'), task_id=spec.task_id)
    bundle = builder.build(spec.task_id, tmp_path / 'report-one', handle=handle)
    other = builder.build(spec.task_id, tmp_path / 'report-two', handle=handle)
    manifest = json.loads(bundle.manifest.read_text())['files']
    assert bundle.result.read_bytes() == other.result.read_bytes()
    assert manifest == json.loads(other.manifest.read_text())['files']
    for name, sha in manifest.items():
        assert hashlib.sha256((bundle.output / name).read_bytes()).hexdigest() == sha
        assert b'fixture-credential' not in (bundle.output / name).read_bytes()
    result = json.loads(bundle.result.read_text(encoding='utf-8'))
    assert result['input_original_sha256'] == spec.input_hash and not result['input_redacted']
    assert result['verdict'] == 'unknown' and not result['patch']['available']
    assert result['artifacts'][0]['ref']['id'] == ref.id
    assert len(result['actions']) == len(store.actions(spec.task_id))
    with (bundle.output / 'events.jsonl').open('rb') as source:
        assert len(list(read_jsonl(source))) == len(store.events.query(spec.task_id))
    assert not (bundle.output / '.incomplete').exists()
    with pytest.raises(FileExistsError):
        builder.build(spec.task_id, bundle.output, handle=handle)


def test_failure_report_retains_missing_and_incomplete_evidence_issues(owned_workspace, tmp_path):
    spec, handle, _, artifacts, builder = report_setup(owned_workspace, tmp_path)
    missing = artifacts.capture(io.BytesIO(b'gone'), task_id=spec.task_id)
    artifacts.verify(missing, task_id=spec.task_id).unlink()
    incomplete = artifacts.capture(io.BytesIO(b'x' * 20), CaptureLimits(3, 3, 100), task_id=spec.task_id)
    result = json.loads(builder.build(spec.task_id, tmp_path / 'failed', handle=handle).result.read_text())
    assert result['verdict'] == 'unknown'
    assert {issue['reason'] for issue in result['evidence_issues']} == {'artifact_missing_corrupt_or_sensitive', 'incomplete_capture'}
    assert any(row['ref']['id'] == incomplete.id and not row['ref']['complete'] for row in result['artifacts'])


def test_corrupt_artifact_identifier_cannot_choose_an_export_path(owned_workspace, tmp_path):
    spec, handle, store, artifacts, builder = report_setup(owned_workspace, tmp_path)
    ref = artifacts.capture(io.BytesIO(b'evidence'), task_id=spec.task_id)
    malicious_id = '../../outside'
    with store.database.transaction() as connection:
        connection.execute('UPDATE artifacts SET id=? WHERE id=?', (malicious_id, ref.id))
    bundle = builder.build(spec.task_id, tmp_path / 'corrupt-id', handle=handle)
    result = json.loads(bundle.result.read_text())
    exported = result['artifacts'][0]['exported_file']
    assert exported == hashlib.sha256(malicious_id.encode()).hexdigest() + '.bin'
    assert (bundle.output / exported).read_bytes() == b'evidence'
    assert not (tmp_path / 'outside.bin').exists() and not (tmp_path.parent / 'outside.bin').exists()


@pytest.mark.parametrize('sensitive', [False, True])
def test_patch_export_verifies_original_hash_and_withholds_sensitive_patch(owned_workspace, tmp_path, sensitive):
    spec, handle, _, _, builder = report_setup(owned_workspace, tmp_path)
    (handle.checkout / 'src/app.py').write_bytes(b'value = 2\n' if not sensitive else b"value = 'fixture-credential'\n")
    patch = build_patch(handle)
    bundle = builder.build(spec.task_id, tmp_path / 'patched', handle=handle)
    result = json.loads(bundle.result.read_text())
    if sensitive:
        assert result['patch']['reason'] == 'sensitive_patch_withheld'
        assert result['patch']['original_sha256'] == patch.sha256
        assert not (bundle.output / 'patch.diff').exists()
    else:
        assert result['patch']['available'] and result['patch']['sha256'] == patch.sha256
        assert (bundle.output / 'patch.diff').read_bytes() == patch.path.read_bytes()
    assert result['verdict'] == 'unknown'
    assert all(b'fixture-credential' not in path.read_bytes() for path in bundle.output.iterdir())


def test_cli_explicit_report_export_and_old_patch_export_remain_compatible(owned_workspace, tmp_path, capsys):
    spec, handle, store, artifacts, _ = report_setup(owned_workspace, tmp_path)
    common = ['--task-id', spec.task_id, '--managed-root', str(handle.manager_root)]
    main(['export', *common])
    assert json.loads(capsys.readouterr().out)['sha256']
    main(['export', *common, '--database', str(store.database.path), '--artifact-root', str(artifacts.root), '--output', str(tmp_path / 'cli-report')])
    assert json.loads(capsys.readouterr().out)['execution_started'] is False


@pytest.mark.parametrize('data', [b'{"task_id":', b'x' * 131073,
                                     b'{"schema_version":1,"task_id":"x","sequence":1}\n{"broken"'])
def test_corrupt_or_oversized_jsonl_tail_is_an_explicit_error(data):
    with pytest.raises(EvidenceError):
        list(read_jsonl(io.BytesIO(data)))
