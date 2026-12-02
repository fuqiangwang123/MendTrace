"""Deterministic offline exports from SQLite facts and verified local artifacts."""
import hashlib
import json
import os
import uuid
from dataclasses import asdict, dataclass
from pathlib import Path

from ..repository.workspace import verify_handle
from ..runtime.contracts import ArtifactRef, ToolResult
from ..tasks.spec import canonical_json
from .artifacts import EvidenceError, checked_path
from .events import EVENT_TYPES


@dataclass(frozen=True)
class ReportBundle:
    output: Path
    result: Path
    markdown: Path
    manifest: Path


def read_jsonl(source):
    """An export reader only; never a source for task recovery or authorization."""
    previous = {}
    while True:
        line = source.readline(131073)
        if not line:
            return
        if len(line) > 131072:
            raise EvidenceError('JSONL line exceeds bounded payload')
        try:
            event = json.loads(line)
            task, sequence = event['task_id'], event['sequence']
            if (type(event['schema_version']) is not int or event['schema_version'] != 1
                    or type(sequence) is not int or sequence <= previous.get(task, 0) or event['type'] not in EVENT_TYPES):
                raise ValueError
        except (ValueError, TypeError, KeyError):
            raise EvidenceError('corrupt or unsupported JSONL event; SQLite remains authoritative') from None
        previous[task] = sequence
        yield event


def write_new(path, chunks):
    """Only inside an exclusively created report directory; preserve failures."""
    temporary = path.with_name(path.name + '.' + uuid.uuid4().hex + '.part')
    digest = hashlib.sha256()
    with temporary.open('xb') as output:
        for block in chunks:
            if output.write(block) != len(block):
                raise EvidenceError('short report write')
            digest.update(block)
        output.flush()
        os.fsync(output.fileno())
    if path.exists():
        raise EvidenceError('report path already exists')
    os.replace(temporary, path)
    return digest.hexdigest()


def redacted_chunks(source, redactor):
    stream = redactor.stream()
    for block in iter(lambda: source.read(65536), b''):
        yield stream.feed(block)
    yield stream.feed(final=True)


class ReportBuilder:
    def __init__(self, store, artifacts):
        if store.database is not artifacts.database:
            raise ValueError('report facts and artifacts must share the database')
        self.store, self.artifacts = store, artifacts
        self.redactor = artifacts.redactor

    def _snapshot(self, task_id):
        # No file hashing or model/network call occurs inside this transaction.
        with self.store.database.transaction() as connection:
            task = self.store._get(connection, task_id)
            version = connection.execute('SELECT * FROM task_versions WHERE task_id=? AND version=?',
                                         (task_id, task['current_version'])).fetchone()
            result = {'task': task, 'input': json.loads(version['spec_json']), 'input_hash': version['spec_hash']}
            queries = {
                'actions': ('SELECT * FROM actions WHERE task_id=? ORDER BY ordinal', (task_id,)),
                'events': ('SELECT * FROM events WHERE task_id=? ORDER BY sequence', (task_id,)),
                'artifacts': ('SELECT * FROM artifacts WHERE task_id=? ORDER BY id', (task_id,)),
                'approvals': ('SELECT * FROM approval_requests WHERE task_id=? ORDER BY id', (task_id,)),
                'decisions': ('SELECT d.* FROM approval_decisions d JOIN approval_requests r ON d.request_id=r.id WHERE r.task_id=? ORDER BY d.request_id', (task_id,)),
                'budget_usage': ('SELECT * FROM budget_usage WHERE task_id=?', (task_id,)),
                'model_attempts': ('SELECT * FROM llm_attempts WHERE task_id=? ORDER BY started_at,id', (task_id,)),
                'verifications': ('SELECT * FROM verifications WHERE task_id=? ORDER BY created_at,id', (task_id,)),
                'verification_profiles': ('SELECT * FROM verification_profiles WHERE task_id=?', (task_id,)),
                'resources': ('SELECT * FROM execution_resources WHERE task_id=? ORDER BY created_at,id', (task_id,)),
            }
            for name, (query, parameters) in queries.items():
                rows = connection.execute(query, parameters).fetchmany(10001)
                if len(rows) > 10000:
                    raise EvidenceError('report exceeds bounded snapshot size')
                result[name] = [dict(row) for row in rows]
            return result

    @staticmethod
    def _action_issues(snapshot, artifact_rows):
        issues = []
        artifact_ids = {row['id'] for row in artifact_rows}
        for action in snapshot['actions']:
            types = [event['type'] for event in snapshot['events'] if event['action_id'] == action['id']]
            if types.count('action.started') != 1 or (action['result_json'] is not None and types.count('action.finished') != 1):
                issues.append({'action_id': action['id'], 'reason': 'missing_or_duplicate_action_audit'})
            if action['result_json'] is not None:
                try:
                    result = ToolResult.from_json(action['result_json'])
                    if any(ref.id not in artifact_ids for ref in result.artifact_refs):
                        issues.append({'action_id': action['id'], 'reason': 'unregistered_result_artifact'})
                except ValueError:
                    issues.append({'action_id': action['id'], 'reason': 'invalid_structured_result'})
        return issues

    def inspect(self, task_id):
        """Rejudge persisted evidence without exporting, executing or changing task facts."""
        frozen = self.store.spec(task_id)
        snapshot = self._snapshot(task_id)
        if snapshot['input_hash'] != frozen.input_hash:
            raise EvidenceError('inspection input changed during snapshot')
        issues = self._action_issues(snapshot, snapshot['artifacts'])
        for row in snapshot['artifacts']:
            try:
                ref = ArtifactRef(**{key: bool(row[key]) if key == 'complete' else row[key]
                                      for key in ('id', 'relative_path', 'sha256', 'media_type', 'bytes', 'complete')})
                self.artifacts.verify(ref, task_id=task_id)
            except (ValueError, TypeError, KeyError, EvidenceError, OSError):
                issues.append({'artifact_id': row['id'], 'reason': 'artifact_missing_corrupt_or_incomplete'})
        verdict, reason, record = self._verification(snapshot, issues)
        return {'task_id': task_id, 'state': snapshot['task']['state'], 'input_hash': frozen.input_hash,
                'base_commit': frozen.base_commit, 'repository_id': frozen.repository_id,
                'profile_hash': record['profile_hash'] if record else None,
                'verdict': verdict, 'reason': reason, 'evidence_issues': issues, 'execution_started': False}

    def build(self, task_id, output, *, handle=None):
        frozen = self.store.spec(task_id)
        snapshot = self._snapshot(task_id)
        if snapshot['input_hash'] != frozen.input_hash:
            raise EvidenceError('report input changed during snapshot')
        output = checked_path(output)
        if output.is_relative_to(self.artifacts.root) or self.store.database.path.is_relative_to(output):
            raise EvidenceError('report must not contain or replace the live evidence store')
        if handle is not None and output.is_relative_to(handle.root):
            raise EvidenceError('report output must remain outside the owned candidate workspace')
        output.parent.mkdir(parents=True, exist_ok=True)
        output.mkdir()  # Explicitly reject every pre-existing directory, including empty ones.
        (output / '.incomplete').write_text('Export not committed until manifest.json exists.\n', encoding='utf-8')
        manifest = {}
        artifact_rows = snapshot.pop('artifacts')
        issues = self._action_issues(snapshot, artifact_rows)
        exported_artifacts = []
        for row in artifact_rows:
            ref = ArtifactRef(**{key: bool(row[key]) if key == 'complete' else row[key]
                                  for key in ('id', 'relative_path', 'sha256', 'media_type', 'bytes', 'complete')})
            item = {'ref': asdict(ref), 'observed_bytes': row['observed_bytes'], 'preview': row['preview'],
                    'preview_truncated': bool(row['preview_truncated']), 'error': row['error']}
            try:
                path = self.artifacts.verify(ref, task_id=task_id, require_complete=False)
                # A report can have additional known credentials configured since capture.
                digest = hashlib.sha256()
                redactor = self.redactor.stream()
                with path.open('rb') as source:
                    for chunk in iter(lambda: source.read(65536), b''):
                        digest.update(redactor.feed(chunk))
                    digest.update(redactor.feed(final=True))
                if digest.hexdigest() != ref.sha256:
                    raise EvidenceError('artifact requires further redaction; original withheld')
                name = hashlib.sha256(ref.id.encode('utf-8')).hexdigest() + '.bin'
                with path.open('rb') as source:
                    copied = write_new(output / name, redacted_chunks(source, self.redactor))
                if copied != ref.sha256:
                    raise EvidenceError('artifact changed while exporting')
                manifest[name] = copied
                item['exported_file'] = name
                if not ref.complete:
                    issues.append({'artifact_id': ref.id, 'reason': 'incomplete_capture'})
            except (EvidenceError, OSError):
                item['issue'] = 'artifact_missing_corrupt_or_sensitive'
                issues.append({'artifact_id': ref.id, 'reason': item['issue']})
            exported_artifacts.append(item)
        verdict, verdict_reason, verification = self._verification(snapshot, issues)
        patch = {'available': False, 'reason': 'no_recorded_patch'}
        if verdict == 'verified':
            ref = ArtifactRef(**verification['patch_artifact'])
            source_path = self.artifacts.verify(ref, task_id=task_id)
            with source_path.open('rb') as source:
                copied = write_new(output / 'patch.diff', redacted_chunks(source, self.redactor))
            if copied != verification['patch_hash']:
                raise EvidenceError('verified patch changed or needs redaction')
            manifest['patch.diff'] = copied
            patch = {'available': True, 'file': 'patch.diff', 'sha256': copied, 'base_commit': frozen.base_commit,
                     'input_hash': frozen.input_hash, 'source': 'independent_verified_artifact'}
        elif handle is not None:
            patch = self._patch(handle, frozen, output, manifest)
        safe = self.redactor.sanitize(snapshot)
        safe['schema_version'] = 1
        safe['input_original_sha256'] = snapshot['input_hash']
        safe['input_export_sha256'] = hashlib.sha256(canonical_json(safe['input']).encode()).hexdigest()
        safe['input_redacted'] = safe['input'] != snapshot['input']
        safe['artifacts'] = self.redactor.sanitize(exported_artifacts)
        safe['patch'] = self.redactor.sanitize(patch)
        safe['evidence_issues'] = issues
        # F008 supplies an independent verifier record; model text/task labels never do.
        safe['verdict'] = verdict
        safe['verdict_reason'] = verdict_reason
        manifest['events.jsonl'] = write_new(output / 'events.jsonl',
                                            ((canonical_json(event) + '\n').encode() for event in safe['events']))
        manifest['result.json'] = write_new(output / 'result.json', [(canonical_json(safe) + '\n').encode()])
        markdown = (f"# MendTrace task report\n\nTask: `{self.redactor.text(task_id)}`\n\n"
                    f"State: {safe['task']['state']}\n\nVerdict: {verdict} — {verdict_reason}.\n\n"
                    f"Actions: {len(safe['actions'])}; events: {len(safe['events'])}; artifacts: {len(exported_artifacts)}.\n\n"
                    f"Input SHA256: {snapshot['input_hash']}\n\nEvidence issues: {len(issues)}.\n\n"
                    "Local evidence may contain private source. Export does not upload or rerun a model.\n")
        manifest['report.md'] = write_new(output / 'report.md', [markdown.encode()])
        write_new(output / 'manifest.json', [(canonical_json({'schema_version': 1, 'files': manifest}) + '\n').encode()])
        (output / '.incomplete').unlink()
        return ReportBundle(output, output / 'result.json', output / 'report.md', output / 'manifest.json')

    def _verification(self, snapshot, issues):
        if not snapshot['verifications']:
            return 'unknown', 'independent_verifier_record_not_available', None
        try:
            from ..verification.contracts import TestOutcome, VerificationProfile, judge_verdict
            row = snapshot['verifications'][-1]
            record = json.loads(row['result_json'])
            bound = snapshot['verification_profiles']
            if len(bound) != 1:
                raise ValueError
            profile = VerificationProfile.from_dict(json.loads(bound[0]['profile_json']))
            if (profile.sha256 != bound[0]['sha256'] or profile.sha256 != record['profile_hash']
                    or record['input_hash'] != snapshot['input_hash'] or record['base_commit'] != snapshot['input']['base_commit']
                    or issues or row['phase'] != 'candidate'):
                raise ValueError
            actions = {action['id']: action for action in snapshot['actions']}
            action = actions[row['action_id']]
            result = ToolResult.from_json(action['result_json'])
            if (result.task_id != snapshot['task']['id'] or result.action_id != row['action_id']
                    or record['action_id'] != row['action_id'] or record['task_id'] != snapshot['task']['id']
                    or [asdict(ref) for ref in result.artifact_refs] != record['artifact_refs']):
                raise ValueError
            resources = [resource for resource in snapshot['resources'] if resource['action_id'] == row['action_id']]
            if len(resources) != 1 or resources[0]['state'] != 'removed' or json.loads(resources[0]['inspection_json'])['running'] is not False:
                raise ValueError
            operation = json.loads(resources[0]['operation_json'])
            if (resources[0]['profile_hash'] != profile.execution.sha256 or operation.get('verification_profile_hash') != profile.sha256
                    or operation.get('verification_phase') != 'candidate' or operation.get('patch_hash') != record['patch_hash']
                    or operation.get('original_candidate_hash') != record['candidate_hash']):
                raise ValueError
            judged, reason = judge_verdict(profile, phase='candidate', exit_code=record['pytest_exit_code'],
                                           collected_ids=record['collected_ids'], outcomes=tuple(TestOutcome(**item) for item in record['outcomes']),
                                           integrity=record['integrity'], evidence_complete=record['evidence_complete'],
                                           image_id=record['image_id'], runner_hash=record['runner_hash'], config_hash=record['config_hash'],
                                           patch_hash=record['patch_hash'])
            if judged != row['verdict'] or judged != record['verdict']:
                raise ValueError
            if judged == 'verified':
                if snapshot['task']['state'] != 'verified' or result.status.value != 'ok':
                    raise ValueError
                ref = ArtifactRef(**record['patch_artifact'])
                if ref.sha256 != record['patch_hash'] or ref not in result.artifact_refs:
                    raise ValueError
                self.artifacts.verify(ref, task_id=snapshot['task']['id'])
                baseline = [json.loads(item['result_json']) for item in snapshot['verifications'] if item['phase'] == 'baseline']
                if len(baseline) != 1 or baseline[0]['verdict'] != 'reproduced' or baseline[0]['profile_hash'] != profile.sha256:
                    raise ValueError
                before = baseline[0]
                baseline_verdict, _ = judge_verdict(profile, phase='baseline', exit_code=before['pytest_exit_code'],
                                                    collected_ids=before['collected_ids'], outcomes=tuple(TestOutcome(**item) for item in before['outcomes']),
                                                    integrity=before['integrity'], evidence_complete=before['evidence_complete'],
                                                    image_id=before['image_id'], runner_hash=before['runner_hash'], config_hash=before['config_hash'])
                if baseline_verdict != 'reproduced' or before['input_hash'] != snapshot['input_hash']:
                    raise ValueError
                return 'verified', reason, record
            if judged == 'failed':
                return 'failed', reason, record
        except (ValueError, KeyError, TypeError, EvidenceError, OSError):
            pass
        return 'unknown', 'verification_evidence_incomplete_or_unverifiable', None

    def _patch(self, handle, frozen, output, manifest):
        spec, owner = verify_handle(handle, active=False)
        if spec.input_hash != frozen.input_hash:
            raise EvidenceError('report workspace does not match frozen task')
        folder = checked_path(handle.root / 'artifacts')
        path, metadata_path = folder / 'patch.diff', folder / 'patch.json'
        if not path.exists() or not metadata_path.exists():
            return {'available': False, 'reason': 'no_recorded_patch'}
        checked_path(path)
        checked_path(metadata_path)
        if metadata_path.stat().st_size > 65536:
            raise EvidenceError('patch metadata exceeds limit')
        metadata_bytes = metadata_path.read_bytes()
        metadata = json.loads(metadata_bytes)
        expected = owner.get('artifacts', {})
        if (hashlib.sha256(metadata_bytes).hexdigest() != expected.get('patch.json')
                or metadata.get('input_hash') != frozen.input_hash or metadata.get('base_commit') != frozen.base_commit
                or metadata.get('sha256') != expected.get('patch.diff') or path.stat().st_size != metadata.get('bytes')):
            raise EvidenceError('patch metadata differs from recorded task evidence')
        original, sanitized = hashlib.sha256(), hashlib.sha256()
        stream = self.redactor.stream()
        with path.open('rb') as source:
            for chunk in iter(lambda: source.read(65536), b''):
                original.update(chunk)
                sanitized.update(stream.feed(chunk))
            sanitized.update(stream.feed(final=True))
        if original.hexdigest() != metadata['sha256']:
            raise EvidenceError('patch hash mismatch')
        if original.digest() != sanitized.digest():
            return {'available': False, 'reason': 'sensitive_patch_withheld', 'original_sha256': original.hexdigest()}
        with path.open('rb') as source:
            copied = write_new(output / 'patch.diff', redacted_chunks(source, self.redactor))
        if copied != original.hexdigest():
            raise EvidenceError('patch changed during export')
        manifest['patch.diff'] = copied
        return {'available': True, 'file': 'patch.diff', 'sha256': copied, 'base_commit': frozen.base_commit,
                'input_hash': frozen.input_hash, 'changed_paths': metadata['changed_paths']}
