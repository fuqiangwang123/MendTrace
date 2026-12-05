"""Admit only pinned synthetic fixtures using true baselines and standard patches."""
import json
import time
import uuid
from pathlib import Path

from ..evidence.artifacts import ArtifactStore, checked_path
from ..evidence.report import ReportBuilder
from ..execution.doctor import IMAGE_ID
from ..execution.profiles import ExecutionProfile
from ..repository.editing import TextChange, apply_changes
from ..repository.git import git, inspect_repository
from ..repository.workspace import prepare_workspace
from ..storage.database import Database
from ..tasks.spec import ProfileCatalog, TaskSpec, digest
from ..tasks.store import TaskStore
from ..verification.integrity import freeze_profile
from ..verification.verifier import Verifier
from .dataset import checksum, load_frozen_dataset
from .results import read_document, verify_report_bundle, write_document


def prepare_case_task(case, source, commit, root, purpose, *, skill_refs=()):
    source, root = checked_path(Path(source).absolute()), checked_path(Path(root).absolute())
    if root.is_relative_to(source) or (root / 'facts.sqlite').exists() or (root / 'tasks').exists():
        raise ValueError('fresh task state outside the admitted source required')
    snapshot = inspect_repository(source, commit)
    if ((source / 'src/app.py').read_bytes() != case.source.encode()
            or (source / 'tests/test_app.py').read_bytes() != case.tests.encode()):
        raise ValueError('admitted synthetic source changed')
    spec = TaskSpec(case.id + '-' + purpose + '-' + uuid.uuid4().hex[:8], 'local_issue', case.issue, snapshot.repository_id, commit,
                    ('src/app.py',), (), ('tests', 'LICENSE'), 'exec', 'verify', skill_refs=skill_refs)
    handle = prepare_workspace(snapshot, spec, root / 'tasks', profiles=ProfileCatalog(frozenset({'exec'}), frozenset({'verify'})))
    store = TaskStore(Database(root / 'facts.sqlite'))
    store.create(spec)
    return store, spec, handle


def admit_case(case, root, image, cli):
    root = checked_path(Path(root).absolute())
    root.mkdir()
    source = root / 'source'
    git(None, 'init', str(source))
    (source / 'src').mkdir()
    (source / 'tests').mkdir()
    (source / 'src/app.py').write_text(case.source, encoding='utf-8', newline='')
    (source / 'tests/test_app.py').write_text(case.tests, encoding='utf-8', newline='')
    (source / 'LICENSE').write_bytes((Path(__file__).resolve().parent / 'data/LICENSE.txt').read_bytes())
    git(source, 'add', '.')
    git(source, '-c', 'user.name=MendTrace fixture', '-c', 'user.email=fixture@example.invalid', 'commit', '-m', 'synthetic baseline')
    commit = git(source, 'rev-parse', 'HEAD').decode().strip()
    store, spec, handle = prepare_case_task(case, source, commit, root, 'admit')
    store.transition(spec.task_id, 0, 'preparing')
    store.transition(spec.task_id, 1, 'ready')
    lease = store.acquire_lease(spec.task_id, 'standard-patch-admission', ttl=300)
    store.transition(spec.task_id, 2, 'running', lease=lease)
    profile = freeze_profile(handle, ExecutionProfile('verify', image), case.case_ids, case.baseline_failed)
    verifier = Verifier(store, handle, lease, profile, cli=cli)
    baseline = verifier.run_baseline()
    result = None
    if baseline['verdict'] == 'reproduced':
        apply_changes(handle, [TextChange('src/app.py', digest(case.source.encode()), None, case.fixed_source)])
        result = verifier.verify_patch()
    report = ReportBuilder(store, verifier.artifacts).build(spec.task_id, root / 'report', handle=handle)
    exported = json.loads(report.result.read_text(encoding='utf-8'))
    store.release_lease(lease)
    if (source / 'src/app.py').read_bytes() != case.source.encode():
        raise ValueError('original synthetic source changed during standard-patch admission')
    return {'case_id': case.id, 'source_commit': commit, 'repository_id': spec.repository_id, 'source': str(source),
            'profile_hash': profile.sha256, 'profile': json.loads(profile.json), 'task_id': spec.task_id,
            'baseline_verdict': baseline['verdict'], 'standard_patch_verdict': result['verdict'] if result else None,
            'admitted': exported['verdict'] == 'verified', 'report': str(report.output), 'model_calls': 0,
            'case_content_sha256': case.content_sha256, 'reason': (result or baseline)['reason'],
            'report_sha256': digest(report.result.read_bytes()), 'manifest_sha256': digest(report.manifest.read_bytes())}


def admit_tasks(output, image_id, cli, *, dataset_path=None, case_ids=None):
    dataset = load_frozen_dataset(dataset_path)
    ExecutionProfile('verify', image_id)  # Reject mutable/invalid images before creating any fixture.
    selected = tuple([case.id for case in dataset.cases] if case_ids is None else case_ids)
    if not selected or len(set(selected)) != len(selected) or set(selected) - {case.id for case in dataset.cases}:
        raise ValueError('unique explicit subset of frozen cases required')
    root = checked_path(Path(output).absolute())
    root.parent.mkdir(parents=True, exist_ok=True)
    root.mkdir()
    (root / 'cases').mkdir()
    rows = {identifier: {'case_id': identifier, 'admitted': False, 'status': 'not_attempted'} for identifier in selected}
    payload = {'kind': 'synthetic_admission', 'dataset_hash': dataset.sha256, 'dataset_id': dataset.id,
               'dataset_version': dataset.version, 'image_id': image_id, 'selected_case_ids': list(selected),
               'created_at': time.time(), 'frozen': False, 'cases': list(rows.values()), 'eligible_case_ids': [],
               'source_kind': 'synthetic_original', 'license': 'MIT', 'real_model_effect_measured': False}
    def save():
        payload['cases'] = list(rows.values())
        write_document(root / 'admission.json', payload)
    save()
    for case in dataset.cases:
        if case.id not in selected:
            continue
        try:
            row = admit_case(case, root / 'cases' / case.id, image_id, cli)
            row['status'] = 'admitted' if row['admitted'] else 'rejected'
        except KeyboardInterrupt:
            rows[case.id] = {'case_id': case.id, 'admitted': False, 'status': 'interrupted', 'reason': 'admission_interrupted'}
            save()
            raise
        except Exception as error:  # noqa: BLE001
            row = {'case_id': case.id, 'admitted': False, 'status': 'rejected', 'reason': 'admission_failed', 'safe_error_type': type(error).__name__[:80]}
        rows[case.id] = row
        save()
    payload['eligible_case_ids'] = [identifier for identifier in selected if rows[identifier]['admitted']]
    payload['frozen'] = True
    payload['admission_hash'] = checksum({key: value for key, value in payload.items() if key != 'admission_hash'})
    save()
    return payload


def load_admission(path):
    path = checked_path(Path(path).absolute())
    data = read_document(path)
    dataset = load_frozen_dataset()
    if (data.get('kind') != 'synthetic_admission' or data.get('frozen') is not True or data.get('dataset_hash') != dataset.sha256
            or data.get('dataset_id') != dataset.id or data.get('dataset_version') != dataset.version
            or data.get('source_kind') != 'synthetic_original' or data.get('license') != 'MIT'
            or data.get('real_model_effect_measured') is not False
            or not isinstance(data.get('image_id'), str) or IMAGE_ID.fullmatch(data['image_id']) is None
            or data.get('admission_hash') != checksum({key: value for key, value in data.items() if key != 'admission_hash'})):
        raise ValueError('complete frozen admission required before running or selecting a denominator')
    selected, eligible, rows = data.get('selected_case_ids'), data.get('eligible_case_ids'), data.get('cases')
    known = {case.id: case for case in dataset.cases}
    if (not isinstance(selected, list) or not selected or len(set(selected)) != len(selected) or set(selected) - known.keys()
            or not isinstance(eligible, list) or not isinstance(rows, list) or len(rows) != len(selected)
            or [row.get('case_id') for row in rows] != selected
            or eligible != [row['case_id'] for row in rows if row.get('admitted') is True]):
        raise ValueError('admission denominator or case records changed')
    for row in rows:
        if row.get('status') not in {'admitted', 'rejected'} or type(row.get('admitted')) is not bool:
            raise ValueError('unfinished admission cannot freeze a denominator')
        if row['admitted']:
            source = checked_path(Path(row['source']).absolute())
            expected = path.parent / 'cases' / row['case_id'] / 'source'
            if (source != expected or row.get('case_content_sha256') != known[row['case_id']].content_sha256
                    or row.get('baseline_verdict') != 'reproduced' or row.get('standard_patch_verdict') != 'verified'
                    or row.get('profile', {}).get('execution', {}).get('image_id') != data['image_id']):
                raise ValueError('admitted source, profile or standard-patch provenance changed')
            report = checked_path(path.parent / 'cases' / row['case_id'] / 'report/result.json')
            with report.open('rb') as stream:
                raw = stream.read(4 * 1024 * 1024 + 1)
            if len(raw) > 4 * 1024 * 1024:
                raise ValueError('admission report exceeds bound')
            report_root = report.parent
            manifest_path = checked_path(report_root / 'manifest.json')
            with manifest_path.open('rb') as stream:
                manifest_bytes = stream.read(1024 * 1024 + 1)
            if len(manifest_bytes) > 1024 * 1024:
                raise ValueError('admission report manifest exceeds bound')
            # Old v1 receipts are supported only after the same authoritative
            # SQLite and artifact revalidation below; never mutate their inputs.
            result = verify_report_bundle(report_root, result_hash=row.get('report_sha256', digest(raw)),
                                          manifest_hash=row.get('manifest_sha256', digest(manifest_bytes)))
            if (result.get('verdict') != 'verified' or result.get('task', {}).get('id') != row['task_id']
                    or result.get('input', {}).get('base_commit') != row['source_commit']):
                raise ValueError('standard-patch admission report disagrees')
            case_root = path.parent / 'cases' / row['case_id']
            database_path = checked_path(case_root / 'facts.sqlite')
            if not database_path.is_file() or not checked_path(case_root / 'artifacts').is_dir():
                raise ValueError('persisted standard-patch facts or artifacts missing')
            store = TaskStore(Database(database_path))
            artifacts = ArtifactStore(store.database, case_root / 'artifacts')
            facts = ReportBuilder(store, artifacts).inspect(row['task_id'])
            if (facts['verdict'] != 'verified' or facts['base_commit'] != row['source_commit']
                    or facts['repository_id'] != row['repository_id'] or facts['profile_hash'] != row['profile_hash']):
                raise ValueError('standard-patch SQLite facts or artifact evidence changed')
    return dataset, data
