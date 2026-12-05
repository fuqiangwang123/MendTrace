"""Persisted, expiring operation approvals; no global yes grant."""
import json
import time
import uuid

from ..evidence.events import Event, EventSink
from ..tasks.lifecycle import StateConflict
from ..tasks.spec import canonical_json


class ApprovalService:
    def __init__(self, database, *, clock=time.time, ttl=300, events=None):
        if type(ttl) not in (int, float) or not 0 < ttl <= 3600:
            raise ValueError('invalid approval lifetime')
        self.database, self.clock, self.ttl = database, clock, ttl
        self.events = events or EventSink(database, clock=clock)
        if self.events.database is not database:
            raise ValueError('approval audit must share the fact database')

    def request(self, task_id, decision, policy_version):
        if decision.effect != 'ask':
            raise StateConflict('only an ask decision can create approval')
        with self.database.transaction() as connection:
            rows = connection.execute("SELECT * FROM approval_requests WHERE task_id=? AND operation_hash=? AND policy_version=? AND state='pending'",
                                      (task_id, decision.operation_hash, policy_version)).fetchall()
            for row in rows:
                scope = json.loads(row['scope'])
                if scope['expires_at'] > self.clock() and scope['operation'] == decision.scope:
                    return row['id']
                connection.execute("UPDATE approval_requests SET state='expired' WHERE id=?", (row['id'],))
            request_id = uuid.uuid4().hex
            scope = canonical_json({'operation': decision.scope, 'expires_at': self.clock() + self.ttl})
            connection.execute("INSERT INTO approval_requests VALUES (?,?,?,?,?,'pending')",
                               (request_id, task_id, decision.operation_hash, policy_version, scope))
            self.events.emit(Event(task_id, 'approval.requested', {'request_id': request_id,
                                   'operation_hash': decision.operation_hash, 'policy_version': policy_version}), connection=connection)
            return request_id

    def decide(self, request_id, *, approve):
        if type(approve) is not bool:
            raise ValueError('explicit boolean decision required')
        with self.database.transaction() as connection:
            row = connection.execute('SELECT * FROM approval_requests WHERE id=?', (request_id,)).fetchone()
            if row is None or row['state'] != 'pending' or json.loads(row['scope'])['expires_at'] <= self.clock():
                raise StateConflict('approval is missing, expired or already decided')
            decision = 'approved' if approve else 'denied'
            connection.execute('INSERT INTO approval_decisions VALUES (?,?,?,?)', (request_id, decision, row['scope'], self.clock()))
            connection.execute('UPDATE approval_requests SET state=? WHERE id=?', (decision, request_id))
            self.events.emit(Event(row['task_id'], 'approval.decided', {'request_id': request_id, 'decision': decision}), connection=connection)

    def approved(self, task_id, decision, policy_version):
        if decision.effect != 'ask':
            return decision.effect == 'allow'
        with self.database.transaction() as connection:
            rows = connection.execute("SELECT r.scope,d.scope AS confirmed_scope FROM approval_requests r JOIN approval_decisions d ON r.id=d.request_id WHERE r.task_id=? AND r.operation_hash=? AND r.policy_version=? AND r.state='approved' AND d.decision='approved'",
                                      (task_id, decision.operation_hash, policy_version)).fetchall()
            return any(row['scope'] == row['confirmed_scope'] and json.loads(row['scope'])['operation'] == decision.scope
                       and json.loads(row['scope'])['expires_at'] > self.clock() for row in rows)
