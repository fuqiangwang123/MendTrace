"""Observe actual owned resources; expired ownership permits cleanup, never replay."""
import json
from dataclasses import dataclass

from ..repository.workspace import verify_handle
from ..tasks.lifecycle import StateConflict
from ..tasks.recovery import RecoveryAssessment
from ..tasks.store import Lease
from .docker import CID, DockerBackend, selected_inspection
from .profiles import profile_from_dict


@dataclass(frozen=True)
class ResourceAssessment:
    all_stopped: bool
    observations: tuple[dict, ...]
    reason: str


class DockerRecoveryInspector:
    def __init__(self, store, cli):
        self.store, self.cli = store, cli

    def _records(self, handle):
        spec, _ = verify_handle(handle)
        if handle.task_id != spec.task_id or self.store.spec(spec.task_id).input_hash != spec.input_hash:
            raise StateConflict('resource inspection input changed')
        with self.store.database.transaction() as connection:
            rows = [dict(row) for row in connection.execute('SELECT * FROM execution_resources WHERE task_id=? ORDER BY created_at', (spec.task_id,))]
            profiles = {row['sha256']: row['profile_json'] for row in connection.execute('SELECT * FROM task_profiles WHERE task_id=?', (spec.task_id,))}
        for row in rows:
            try:
                operation = json.loads(row['operation_json'])
                if not isinstance(operation, dict):
                    raise TypeError
                profile = profile_from_dict(json.loads(profiles[row['profile_hash']]))
            except (ValueError, TypeError, KeyError, RecursionError):
                raise StateConflict('resource operation or trusted profile is corrupt') from None
            if operation.get('input_hash') != spec.input_hash or row['profile_hash'] not in profiles:
                raise StateConflict('resource input or trusted profile missing')
            if profile.sha256 != row['profile_hash']:
                raise StateConflict('resource profile hash changed')
            row['_profile'] = profile
        return spec, rows

    def _backend(self, handle, resource):
        lease = Lease(handle.task_id, resource['lease_owner'], resource['generation'])
        return DockerBackend(self.store, handle, lease, resource['_profile'], cli=self.cli)

    def observe(self, handle):
        spec, rows = self._records(handle)
        discovered = self.cli.metadata(['ps', '-a', '--no-trunc', '--filter', 'label=io.mendtrace.project=MendTrace',
                                        '--filter', 'label=io.mendtrace.task=' + spec.task_id,
                                        '--filter', 'label=io.mendtrace.input=' + spec.input_hash,
                                        '--format', '{{.ID}}']).decode().splitlines()
        if any(not CID.fullmatch(cid) for cid in discovered) or len(discovered) > 1000:
            raise StateConflict('resource discovery is ambiguous')
        matched, observations = set(), []
        for resource in rows:
            backend = self._backend(handle, resource)
            ids = backend._owned_ids(resource)
            if not ids:
                if resource['container_id']:
                    existing = self.cli.metadata(['ps', '-a', '--no-trunc', '--filter', 'id=' + resource['container_id'],
                                                  '--format', '{{.ID}}']).decode().splitlines()
                    if existing:
                        raise StateConflict('recorded resource has foreign ownership')
                observations.append({'resource_id': resource['id'], 'container_id': resource['container_id'], 'state': 'absent', 'running': False})
                continue
            if resource['container_id'] not in (None, ids[0]):
                raise StateConflict('resource container ID changed')
            info = backend._inspect_owned({**resource, 'container_id': ids[0]})
            observation = selected_inspection(info)
            if type(observation['running']) is not bool:
                raise StateConflict('actual process state is unknown')
            matched.add(ids[0])
            observations.append({'resource_id': resource['id'], 'state': observation['status'], **observation})
        if set(discovered) != matched:
            raise StateConflict('unrecorded task container exists; no automatic cleanup')
        stopped = all(row['running'] is False for row in observations)
        return ResourceAssessment(stopped, tuple(observations), 'resources_stopped' if stopped else 'owned_container_running')

    def inspect(self, handle, actions):
        observation = self.observe(handle)
        _, rows = self._records(handle)
        recorded = {row['action_id']: row for row in rows}
        if not observation.all_stopped:
            return RecoveryAssessment(False, observation.reason)
        if any(row['state'] != 'absent' for row in observation.observations):
            return RecoveryAssessment(False, 'stopped_resources_must_be_removed_before_retry')
        for action in actions:
            resource = recorded.get(action['id'])
            if resource is None or not json.loads(resource['operation_json']).get('read_only'):
                return RecoveryAssessment(False, 'non_readonly_action_not_replayable')
            if action['state'] in {'planned', 'running', 'unknown'}:
                return RecoveryAssessment(False, 'unconfirmed_action_requires_fenced_reconciliation')
        return RecoveryAssessment(True, 'actual_resources_stopped_readonly_retry_safe')

    def cleanup_expired(self, handle):
        """Only stop the old owner's exact resources; task reconciliation is separate."""
        _, rows = self._records(handle)
        self.observe(handle)  # detect unrecorded/foreign resources before any mutation
        for resource in rows:
            if resource['state'] == 'removed':
                continue
            with self.store.database.transaction() as connection:
                lease = connection.execute('SELECT * FROM execution_leases WHERE task_id=?', (handle.task_id,)).fetchone()
                if (lease is None or (lease['owner'], lease['generation']) != (resource['lease_owner'], resource['generation'])
                        or lease['expires_at'] > self.store.clock()):
                    raise StateConflict('live or changed owner prevents orphan cleanup')
            self._backend(handle, resource)._stop_resource(resource)
        return self.observe(handle)
