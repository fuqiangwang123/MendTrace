"""Baseline coordinator: fresh Git objects, trusted Docker runner and SQLite facts."""
import json
import time
import uuid
from dataclasses import asdict
from pathlib import Path

from ..evidence.events import Event
from ..execution.commands import RunCommandTool
from ..execution.docker import DockerBackend
from ..execution.paths import tree_fingerprint
from ..policy.operations import normalize_operation
from ..policy.paths import PathMapper
from ..repository.git import git, unlinked_path
from ..repository.workspace import prepare_frozen_workspace, verify_handle
from ..runtime.contracts import ToolErrorCode, ToolResult, ToolStatus
from ..runtime.dispatcher import native_bindings
from ..tasks.lifecycle import StateConflict
from ..tasks.spec import ProfileCatalog, _unique_object, canonical_json, digest
from .contracts import TestOutcome, judge_verdict
from .junit import parse_junit
from .runner import config_hash, runner_hash


def check_assets(handle, profile):
    spec, _ = verify_handle(handle)
    if (spec.verification_profile_id != profile.id or profile.runner_hash != runner_hash()
            or profile.config_hash != config_hash()):
        raise StateConflict('trusted verification contract changed')
    snapshot = json.loads((handle.root / 'snapshot.json').read_text(encoding='utf-8'))
    baseline = {entry['path']: entry for entry in snapshot['tree']}
    for asset in profile.assets:
        target = handle.checkout / asset.path
        unlinked_path(target)
        if (spec.allows(asset.path) or asset.path not in baseline
                or digest(git(handle.cache, 'cat-file', 'blob', baseline[asset.path]['blob'])) != asset.sha256
                or not target.is_file() or target.stat().st_nlink != 1
                or target.stat().st_size != baseline[asset.path]['size'] or digest(target.read_bytes()) != asset.sha256):
            raise StateConflict('verification asset is writable, changed or absent from frozen input')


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
    def __init__(self, store, handle, lease, profile, *, cli=None):
        self.store, self.handle, self.lease, self.profile, self.cli = store, handle, lease, profile, cli
        if handle.task_id != lease.task_id or store.spec(lease.task_id).input_hash != handle.input_hash:
            raise StateConflict('verification task identity differs')
        self.last_backend = self.last_workspace = None

    def run_baseline(self):
        with self.store.database.transaction() as connection:
            if connection.execute("SELECT 1 FROM verifications WHERE task_id=? AND phase='baseline'", (self.lease.task_id,)).fetchone():
                raise StateConflict('baseline already recorded; inspect persisted evidence instead of replaying')
        return self._execute('baseline')

    def _execute(self, phase, patch=None):
        bind_verification_profile(self.store, self.handle, self.profile)
        original_hash = tree_fingerprint(self.handle)
        current = self.store.get(self.lease.task_id)
        self.store.transition(self.lease.task_id, current['row_version'], 'verifying', lease=self.lease)
        expected_version = self.store.get(self.lease.task_id)['row_version']
        spec = self.store.spec(self.lease.task_id)
        manager = self.store.database.path.parent / 'verification' / uuid.uuid4().hex[:16]
        source = Path(git(self.handle.cache, 'config', '--get', 'remote.origin.url').decode('utf-8').strip()).absolute()
        if manager.is_relative_to(source):
            raise StateConflict('verification state area must remain outside the original source repository')
        fresh = prepare_frozen_workspace(self.handle, manager,
                                         profiles=ProfileCatalog([spec.execution_profile_id], [spec.verification_profile_id]))
        self.last_workspace = fresh
        if patch is not None:
            raise StateConflict('candidate patch reconstruction not implemented yet')
        check_assets(fresh, self.profile)
        backend = DockerBackend(self.store, fresh, self.lease, self.profile.execution, cli=self.cli,
                                 kind='verification', verification_profile=self.profile)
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
        try:
            tool_result = backend.invoke('run_command', identity, args)
        except Exception:  # noqa: BLE001
            tool_result = ToolResult(call_id, 'run_command', task_id=spec.task_id, action_id=action,
                                     status=ToolStatus.UNKNOWN, error_code=ToolErrorCode.TOOL_EXCEPTION,
                                     summary='independent_execution_unconfirmed', artifact_refs=backend._artifact_refs(action))
        tool_result = self.store.finish_action(self.lease, action, tool_result)
        frame, outcomes, complete = {}, (), False
        try:
            capture = backend.last_capture
            if tool_result.status != ToolStatus.OK or capture is None or not capture.evidence_complete:
                raise ValueError('execution or capture not complete')
            path = backend.artifacts.verify(capture.stdout.ref, task_id=spec.task_id)
            if path.stat().st_size > 1024 * 1024:
                raise ValueError('runner output exceeds limit')
            frame = json.loads(path.read_bytes(), object_pairs_hook=_unique_object)
            canonical_json(frame)  # Reject NaN/Infinity before any fact persistence.
            if (set(frame) != {'schema_version', 'profile_hash', 'runner_hash', 'config_hash', 'collected_ids',
                              'reported_outcomes', 'junit', 'pytest_exit_code', 'integrity', 'log', 'log_complete'}
                    or type(frame['schema_version']) is not int or frame['schema_version'] != 1
                    or frame['profile_hash'] != self.profile.sha256 or frame['integrity'] is not True
                    or frame['log_complete'] is not True):
                raise ValueError('invalid runner frame')
            outcomes = parse_junit(frame['junit'].encode())
            reported = tuple(TestOutcome(**item) for item in frame['reported_outcomes'])
            if sorted((item.case_id, item.outcome) for item in outcomes) != sorted((item.case_id, item.outcome) for item in reported):
                raise ValueError('JUnit and trusted observations disagree')
            complete = True
        except (ValueError, TypeError, KeyError, AttributeError):
            frame, outcomes, complete = {}, (), False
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
        result = {'schema_version': 1, 'id': uuid.uuid4().hex, 'task_id': spec.task_id, 'action_id': action,
                  'input_hash': spec.input_hash, 'base_commit': spec.base_commit, 'phase': phase,
                  'profile_hash': self.profile.sha256, 'image_id': backend.profile.image_id,
                  'verification_workspace_id': manager.name,
                  'runner_hash': frame.get('runner_hash'), 'config_hash': frame.get('config_hash'),
                  'patch_hash': patch.sha256 if patch else None, 'candidate_hash': original_hash,
                  'outcomes': [asdict(item) for item in outcomes], 'collected_ids': frame.get('collected_ids', []),
                  'pytest_exit_code': frame.get('pytest_exit_code'), 'verdict': verdict, 'reason': reason,
                  'execution_status': tool_result.status.value, 'container': backend.last_inspection,
                  'evidence_complete': complete, 'integrity': integrity,
                  'artifact_refs': [asdict(ref) for ref in tool_result.artifact_refs]}
        return self._persist(result, expected_version)

    def _persist(self, result, expected_version):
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
