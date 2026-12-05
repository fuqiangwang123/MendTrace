"""Durable container intents and exact ownership labels, independent of CLI output text."""
import json
import time
import uuid

from ..evidence.events import Event
from ..tasks.lifecycle import StateConflict
from ..tasks.spec import canonical_json


class ResourceStore:
    def __init__(self, store, lease):
        self.store, self.lease = store, lease

    def plan(self, identity, profile_hash, operation, *, verification=False):
        resource_id = uuid.uuid4().hex
        owner_token = uuid.uuid4().hex
        name = 'mendtrace-' + resource_id
        with self.store.database.transaction() as connection:
            self.store._lease(connection, self.lease.task_id, self.lease)
            task = self.store._get(connection, self.lease.task_id)
            action = connection.execute('SELECT * FROM actions WHERE id=? AND task_id=?',
                                        (identity['action_id'], self.lease.task_id)).fetchone()
            if (task['state'] != ('verifying' if verification else 'running') or task['cancel_requested'] or identity['task_id'] != self.lease.task_id
                    or action is None or action['state'] != 'running' or action['result_json'] is not None
                    or action['tool_call_id'] != identity['tool_call_id'] or action['args_hash'] != identity['operation_hash']):
                raise StateConflict('resource execution requires the matching committed action and live owner')
            if connection.execute('SELECT 1 FROM execution_resources WHERE action_id=?', (identity['action_id'],)).fetchone():
                raise StateConflict('resource intent already exists; never replay the action')
            if verification and not connection.execute(
                    "SELECT 1 FROM task_profiles p JOIN verification_profiles v ON p.task_id=v.task_id WHERE p.task_id=? "
                    "AND p.kind='verification' AND p.sha256=? AND v.sha256=?",
                    (self.lease.task_id, profile_hash, operation.get('verification_profile_hash'))).fetchone():
                raise StateConflict('verification resource requires matching frozen profiles')
            now = time.time()
            connection.execute('INSERT INTO execution_resources VALUES (?,?,?,?,?,?,?,NULL,?,?,?,NULL,?,?)',
                               (resource_id, self.lease.task_id, identity['action_id'], self.lease.owner, self.lease.generation,
                                owner_token, name, profile_hash, 'planned', canonical_json(operation), now, now))
            self.store.events.emit(Event(self.lease.task_id, 'resource.planned', {'resource_id': resource_id,
                                         'profile_hash': profile_hash, 'operation': operation}, action_id=identity['action_id']), connection=connection)
        return self.get(resource_id)

    def get(self, resource_id):
        with self.store.database.transaction() as connection:
            row = connection.execute('SELECT * FROM execution_resources WHERE id=? AND task_id=?', (resource_id, self.lease.task_id)).fetchone()
            if row is None:
                raise StateConflict('unknown owned resource')
            return dict(row)

    def update(self, resource, state, *, container_id=None, inspection=None, event_type='resource.observed'):
        with self.store.database.transaction() as connection:
            row = connection.execute('SELECT * FROM execution_resources WHERE id=? AND task_id=?',
                                     (resource['id'], self.lease.task_id)).fetchone()
            if (row is None or row['owner_token'] != resource['owner_token'] or row['lease_owner'] != self.lease.owner
                    or row['generation'] != self.lease.generation):
                raise StateConflict('resource owner fencing mismatch')
            transitions = {'planned': {'planned', 'created', 'removed', 'unknown'},
                           'created': {'created', 'running', 'stopped', 'removed', 'unknown'},
                           'running': {'running', 'stopped', 'unknown'},
                           'stopped': {'stopped', 'removed', 'unknown'}, 'removed': {'removed'},
                           'unknown': {'unknown', 'stopped', 'removed'}}
            if (state not in transitions[row['state']]
                    or container_id is not None and row['container_id'] not in (None, container_id)
                    or inspection is not None and inspection.get('container_id') != (container_id or row['container_id'])):
                raise StateConflict('resource identity or state transition changed')
            inspection_json = canonical_json(inspection) if inspection is not None else row['inspection_json']
            connection.execute('UPDATE execution_resources SET state=?,container_id=COALESCE(?,container_id),inspection_json=?,updated_at=? WHERE id=?',
                               (state, container_id, inspection_json, time.time(), row['id']))
            self.store.events.emit(Event(self.lease.task_id, event_type, {'resource_id': row['id'], 'state': state,
                                         'container_id': container_id or row['container_id'], 'inspection': inspection}, action_id=row['action_id']),
                                   connection=connection)
        return self.get(resource['id'])

    @staticmethod
    def labels(resource):
        operation = json.loads(resource['operation_json'])
        return {'io.mendtrace.project': 'MendTrace', 'io.mendtrace.resource': resource['id'],
                'io.mendtrace.owner': resource['owner_token'], 'io.mendtrace.task': resource['task_id'],
                'io.mendtrace.input': operation['input_hash'], 'io.mendtrace.generation': str(resource['generation']),
                'io.mendtrace.profile': resource['profile_hash']}

    @classmethod
    def verify(cls, resource, inspection):
        if inspection.get('Id') != resource['container_id'] or any((inspection.get('Config', {}).get('Labels') or {}).get(key) != value
                                                                 for key, value in cls.labels(resource).items()):
            raise StateConflict('actual container ownership differs; cleanup refused')

    def all(self):
        with self.store.database.transaction() as connection:
            return [dict(row) for row in connection.execute('SELECT * FROM execution_resources WHERE task_id=? ORDER BY created_at',
                                                            (self.lease.task_id,))]
