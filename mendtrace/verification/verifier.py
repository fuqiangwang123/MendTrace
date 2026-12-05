"""Baseline coordinator: fresh Git objects, trusted Docker runner and SQLite facts."""
import io
import json
import time
import uuid
from dataclasses import asdict
from pathlib import Path

from ..evidence.artifacts import ArtifactStore, EvidenceError
from ..evidence.events import Event
from ..execution.commands import RunCommandTool
from ..execution.docker import DockerBackend
from ..execution.paths import tree_fingerprint
from ..policy.operations import normalize_operation
from ..policy.paths import PathMapper
from ..repository.git import git
from ..repository.patch import build_patch
from ..repository.workspace import prepare_frozen_workspace
from ..runtime.budget import BudgetStop
from ..runtime.contracts import ArtifactRef, ToolErrorCode, ToolResult, ToolStatus
from ..runtime.dispatcher import native_bindings
from ..tasks.lifecycle import StateConflict
from ..tasks.spec import ProfileCatalog, canonical_json, digest
from .contracts import TestOutcome, judge_verdict
from .integrity import check_assets, protected_asset
from .protocol import VerificationProtocolError, parse_runner_output


def bind_verification_profile(store, handle, profile):
    if store.spec(handle.task_id).input_hash != handle.input_hash:
        raise StateConflict('verification input differs from persisted task')
    check_assets(handle, profile)
    if canonical_json(store.events.redactor.sanitize(asdict(profile))) != profile.json:
        raise StateConflict('verification profile contains sensitive values')
    with store.database.transaction() as connection:
        row = connection.execute('SELECT * FROM verification_profiles WHERE task_id=?', (handle.task_id,)).fetchone()
        if row is not None:
            if (row['sha256'], row['profile_json']) != (profile.sha256, profile.json):
                raise StateConflict('frozen verification profile cannot change')
            return
        connection.execute('INSERT INTO verification_profiles VALUES (?,?,?,?)', (handle.task_id, profile.json, profile.sha256, time.time()))
        store.events.emit(Event(handle.task_id, 'verification.profile_bound', {'sha256': profile.sha256}), connection=connection)


class Verifier:
    def __init__(self, store, handle, lease, profile, *, cli=None, task_deadline=None):
        self.store, self.handle, self.lease, self.profile, self.cli = store, handle, lease, profile, cli
        self.task_deadline = task_deadline
        if handle.task_id != lease.task_id or store.spec(lease.task_id).input_hash != handle.input_hash:
            raise StateConflict('verification task identity differs')
        self.last_backend = self.last_workspace = None
        self.artifacts = ArtifactStore(store.database, store.database.path.parent / 'artifacts', events=store.events,
                                       redactor=store.events.redactor)

    def run_baseline(self):
        with self.store.database.transaction() as connection:
            if connection.execute("SELECT 1 FROM verifications WHERE task_id=? AND phase='baseline'", (self.lease.task_id,)).fetchone():
                raise StateConflict('baseline already recorded; inspect persisted evidence instead of replaying')
        return self._execute('baseline')

    def baseline(self):
        with self.store.database.transaction() as connection:
            rows = connection.execute("SELECT * FROM verifications WHERE task_id=? AND phase='baseline'", (self.lease.task_id,)).fetchall()
            if len(rows) != 1:
                raise StateConflict('one persisted reproduced baseline required')
            result = json.loads(rows[0]['result_json'])
            action = connection.execute('SELECT result_json FROM actions WHERE id=? AND task_id=?',
                                         (rows[0]['action_id'], self.lease.task_id)).fetchone()
        if (result['profile_hash'] != self.profile.sha256 or result['input_hash'] != self.handle.input_hash
                or result['verdict'] != 'reproduced' or result['evidence_complete'] is not True or action is None):
            raise StateConflict('matching reproduced baseline evidence required')
        tool_result = ToolResult.from_dict(json.loads(action['result_json']))
        refs = tuple(ArtifactRef(**item) for item in result['artifact_refs'])
        if tool_result.status != ToolStatus.OK or refs != tool_result.artifact_refs or len(refs) < 2:
            raise StateConflict('baseline action and artifact references disagree')
        for ref in refs:
            self.artifacts.verify(ref, task_id=self.lease.task_id)
        judged, _ = judge_verdict(self.profile, phase='baseline', exit_code=result['pytest_exit_code'],
                                  collected_ids=result['collected_ids'], outcomes=tuple(TestOutcome(**item) for item in result['outcomes']),
                                  integrity=result['integrity'], evidence_complete=True, image_id=result['image_id'],
                                  runner_hash=result['runner_hash'], config_hash=result['config_hash'])
        if judged != 'reproduced':
            raise StateConflict('baseline facts no longer reproduce the declared failures')
        return result

    def verify_patch(self):
        bind_verification_profile(self.store, self.handle, self.profile)
        self.baseline()
        before = tree_fingerprint(self.handle)
        patch = build_patch(self.handle)
        spec = self.store.spec(self.lease.task_id)
        if not patch.changed_paths:
            raise StateConflict('empty patch cannot establish a repair')
        if any(protected_asset(name, spec) for name in patch.changed_paths):
            raise StateConflict('patch changed protected verification assets')
        if before != tree_fingerprint(self.handle):
            raise StateConflict('candidate changed while freezing patch')
        return self._execute('candidate', patch, expected_candidate_hash=before)

    def _execute(self, phase, patch=None, *, expected_candidate_hash=None):
        if self.task_deadline is not None and time.time() >= self.task_deadline:
            raise BudgetStop('task_deadline')
        bind_verification_profile(self.store, self.handle, self.profile)
        original_hash = tree_fingerprint(self.handle)
        if expected_candidate_hash is not None and expected_candidate_hash != original_hash:
            raise StateConflict('candidate changed after patch freeze')
        current = self.store.get(self.lease.task_id)
        spec = self.store.spec(self.lease.task_id)
        manager = self.store.database.path.parent / 'verification' / uuid.uuid4().hex[:16]
        source = Path(git(self.handle.cache, 'config', '--get', 'remote.origin.url').decode('utf-8').strip()).absolute()
        if manager.is_relative_to(source):
            raise StateConflict('verification state area must remain outside the original source repository')
        self.store.transition(self.lease.task_id, current['row_version'], 'verifying', lease=self.lease)
        expected_version = self.store.get(self.lease.task_id)['row_version']
        fresh = prepare_frozen_workspace(self.handle, manager,
                                         profiles=ProfileCatalog(frozenset({spec.execution_profile_id}), frozenset({spec.verification_profile_id})))
        self.last_workspace = fresh
        if patch is not None:
            if digest(patch.path.read_bytes()) != patch.sha256:
                raise StateConflict('frozen patch bytes changed')
            git(fresh.checkout, 'apply', '--check', '--whitespace=nowarn', '--', str(patch.path))
            git(fresh.checkout, 'apply', '--whitespace=nowarn', '--', str(patch.path))
            reconstructed = build_patch(fresh)
            if (reconstructed.sha256 != patch.sha256 or reconstructed.changed_paths != patch.changed_paths
                    or tree_fingerprint(fresh) != original_hash):
                raise StateConflict('reconstructed baseline plus patch differs from frozen candidate')
        check_assets(fresh, self.profile)
        backend = DockerBackend(self.store, fresh, self.lease, self.profile.execution, cli=self.cli,
                                 kind='verification', verification_profile=self.profile, artifacts=self.artifacts,
                                 task_deadline=self.task_deadline)
        self.last_backend = backend
        backend.start()
        args = {'command_id': 'verify_frozen'}
        operation = normalize_operation(spec=spec, input_version=current['current_version'],
                                        binding=native_bindings([RunCommandTool()])[0], arguments=args,
                                        mapper=PathMapper(fresh, spec), policy_version='verification-v1', command_id='verify_frozen')
        call_id = 'verify-' + uuid.uuid4().hex
        action = self.store.begin_verification_action(self.lease, call_id, operation.operation_hash)
        identity = {'task_id': spec.task_id, 'action_id': action, 'tool_call_id': call_id,
                    'operation_hash': operation.operation_hash, 'operation_scope': operation.scope,
                    'verification_phase': phase, 'patch_hash': patch.sha256 if patch else None,
                    'original_candidate_hash': original_hash, 'verification_workspace_id': manager.name}
        patch_ref = None
        try:
            if patch is not None:
                raw = patch.path.read_bytes()
                if digest(raw) != patch.sha256:
                    raise EvidenceError('frozen patch bytes changed before capture')
                captured = self.artifacts.capture_output(io.BytesIO(raw), task_id=spec.task_id, action_id=action, media_type='text/x-diff')
                patch_ref = captured.ref
                if patch_ref is None or not patch_ref.complete or patch_ref.sha256 != patch.sha256:
                    raise EvidenceError('patch evidence incomplete or redacted; cannot verify')
            tool_result = backend.invoke('run_command', identity, args)
        except Exception:  # noqa: BLE001
            tool_result = ToolResult(call_id, 'run_command', task_id=spec.task_id, action_id=action,
                                     status=ToolStatus.UNKNOWN, error_code=ToolErrorCode.TOOL_EXCEPTION,
                                     summary='independent_execution_unconfirmed', artifact_refs=backend._artifact_refs(action))
        tool_result = self.store.finish_action(self.lease, action, tool_result)
        outcomes: tuple[TestOutcome, ...] = ()
        frame, complete, protocol_error = {}, False, None
        capture = backend.last_capture
        try:
            if tool_result.status != ToolStatus.OK or capture is None or not capture.evidence_complete:
                raise EvidenceError('execution or capture not complete')
            paths = {ref.id: self.artifacts.verify(ref, task_id=spec.task_id) for ref in tool_result.artifact_refs}
            path = paths[capture.stdout.ref.id]
            if path.stat().st_size > 1024 * 1024:
                raise VerificationProtocolError('runner_output_exceeds_limit')
            frame, outcomes = parse_runner_output(path.read_bytes(), self.profile)
            complete = True
        except VerificationProtocolError as error:
            frame, outcomes, complete, protocol_error = {}, (), False, error.code
        except (ValueError, TypeError, KeyError, AttributeError, EvidenceError, OSError):
            frame, outcomes, complete, protocol_error = {}, (), False, 'verification_evidence_unavailable'
        integrity = False
        try:
            check_assets(self.handle, self.profile)
            check_assets(fresh, self.profile)
            integrity = original_hash == tree_fingerprint(self.handle)
        except ValueError:
            pass
        verdict, reason = judge_verdict(self.profile, phase=phase, exit_code=frame.get('pytest_exit_code'),
                                        collected_ids=frame.get('collected_ids', ()), outcomes=outcomes,
                                        integrity=integrity, evidence_complete=complete, image_id=backend.profile.image_id,
                                        runner_hash=frame.get('runner_hash'), config_hash=frame.get('config_hash'),
                                        patch_hash=patch.sha256 if patch else None,
                                        cancelled=bool(self.store.get(spec.task_id)['cancel_requested']))
        if protocol_error and verdict == 'blocked':
            reason = protocol_error
        result = {'schema_version': 1, 'id': uuid.uuid4().hex, 'task_id': spec.task_id, 'action_id': action,
                  'input_hash': spec.input_hash, 'base_commit': spec.base_commit, 'phase': phase,
                  'profile_hash': self.profile.sha256, 'image_id': backend.profile.image_id,
                  'verification_workspace_id': manager.name,
                  'stdout_artifact_id': capture.stdout.ref.id if capture and capture.stdout.ref else None,
                  'stderr_artifact_id': capture.stderr.ref.id if capture and capture.stderr.ref else None,
                  'runner_hash': frame.get('runner_hash'), 'config_hash': frame.get('config_hash'),
                  'patch_hash': patch.sha256 if patch else None, 'candidate_hash': original_hash,
                  'patch_artifact': asdict(patch_ref) if patch_ref else None,
                  'outcomes': [asdict(item) for item in outcomes], 'collected_ids': frame.get('collected_ids', []),
                  'pytest_exit_code': frame.get('pytest_exit_code'), 'verdict': verdict, 'reason': reason,
                  'execution_status': tool_result.status.value, 'container': backend.last_inspection,
                  'evidence_complete': complete, 'integrity': integrity,
                  'artifact_refs': [asdict(ref) for ref in tool_result.artifact_refs]}
        return self._persist(result, expected_version)

    def _persist(self, result, expected_version):
        if result['integrity'] and tree_fingerprint(self.handle) != result['candidate_hash']:
            result = {**result, 'integrity': False, 'verdict': 'blocked', 'reason': 'candidate_changed_before_verdict'}
        with self.store.database.transaction() as connection:
            self.store._lease(connection, self.lease.task_id, self.lease)
            task = self.store._get(connection, self.lease.task_id)
            if task['state'] != 'verifying' or task['row_version'] != expected_version and not task['cancel_requested']:
                raise StateConflict('verification state changed before atomic verdict')
            frozen = connection.execute('SELECT spec_hash FROM task_versions WHERE task_id=? AND version=?',
                                         (self.lease.task_id, task['current_version'])).fetchone()
            bound = connection.execute('SELECT sha256 FROM verification_profiles WHERE task_id=?', (self.lease.task_id,)).fetchone()
            if frozen is None or frozen['spec_hash'] != result['input_hash'] or bound is None or bound['sha256'] != result['profile_hash']:
                raise StateConflict('verification input or profile changed before verdict')
            judged, _ = judge_verdict(self.profile, phase=result['phase'], exit_code=result['pytest_exit_code'],
                                      collected_ids=result['collected_ids'], outcomes=tuple(TestOutcome(**item) for item in result['outcomes']),
                                      integrity=result['integrity'], evidence_complete=result['evidence_complete'],
                                      image_id=result['image_id'], runner_hash=result['runner_hash'], config_hash=result['config_hash'],
                                      patch_hash=result['patch_hash'])
            if judged != result['verdict'] and result['verdict'] != 'cancelled':
                raise StateConflict('verification result disagrees with independent verdict')
            if judged in {'reproduced', 'verified'}:
                resource = connection.execute('SELECT * FROM execution_resources WHERE task_id=? AND action_id=?',
                                               (self.lease.task_id, result['action_id'])).fetchone()
                action = connection.execute('SELECT state FROM actions WHERE task_id=? AND id=?',
                                             (self.lease.task_id, result['action_id'])).fetchone()
                if (resource is None or resource['state'] != 'removed' or action is None or action['state'] != 'succeeded'
                        or json.loads(resource['inspection_json'] or '{}').get('running') is not False
                        or json.loads(resource['operation_json']).get('verification_profile_hash') != self.profile.sha256):
                    raise StateConflict('successful verification requires confirmed stopped owned execution')
            if task['cancel_requested']:
                result = {**result, 'verdict': 'cancelled', 'reason': 'persistent_cancellation_requested'}
            verdict = result['verdict']
            state = {'reproduced': 'running', 'failed': 'running', 'verified': 'verified',
                     'cancelled': 'cancelled', 'blocked': 'blocked'}[verdict]
            if result['execution_status'] == 'timeout' and verdict != 'cancelled':
                state = 'stopped'
            reason = 'verification_execution_timeout' if state == 'stopped' else result['reason'] if state in {'blocked', 'cancelled'} else None
            connection.execute('INSERT INTO verifications VALUES (?,?,?,?,?,?,?,?,?,?)',
                               (result['id'], self.lease.task_id, result['action_id'], result['phase'], result['profile_hash'],
                                result['patch_hash'], result['candidate_hash'], verdict, canonical_json(result), time.time()))
            connection.execute('UPDATE tasks SET state=?,stop_reason=?,row_version=row_version+1,updated_at=? WHERE id=? AND row_version=?',
                               (state, reason, self.store.clock(), self.lease.task_id, task['row_version']))
            self.store.events.emit(Event(self.lease.task_id, 'verification.recorded', {'id': result['id'], 'phase': result['phase'],
                                         'verdict': verdict, 'profile_hash': result['profile_hash']}, action_id=result['action_id']), connection=connection)
            self.store._event(connection, self.lease.task_id, 'task.transitioned', {'from': 'verifying', 'to': state,
                              'row_version': task['row_version'] + 1, 'stop_reason': reason})
        return result
