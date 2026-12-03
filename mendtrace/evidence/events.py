"""Versioned SQLite audit events appended inside the owning fact transaction."""
import json
import time
from dataclasses import dataclass, field

from ..tasks.spec import canonical_json, identifier
from .redaction import Redactor

EVENT_TYPES = frozenset({
    'task.created', 'task.transitioned', 'task.cancel_requested', 'task.session_linked', 'task.recovered',
    'action.started', 'action.finished', 'policy.denied', 'approval.requested', 'approval.decided',
    'lease.acquired', 'lease.heartbeat', 'lease.released', 'checkpoint.created', 'artifact.captured',
    'run.started', 'run.stopped', 'run.cancelled', 'model.attempt_started', 'model.attempt_finished',
    'execution.started', 'execution.finished', 'execution.timed_out', 'resource.released', 'hook.proposed',
    'model.attempt_reserved', 'model.attempt_released', 'budget.stopped',
    'profile.bound',
    'resource.planned', 'resource.created', 'resource.observed', 'execution.start_requested', 'execution.cancelled',
    'verification.profile_bound', 'verification.recorded',
    'context.skill_loaded', 'context.memory_loaded', 'context.assembled', 'index.refreshed', 'index.queried',
})


@dataclass(frozen=True)
class Event:
    task_id: str
    type: str
    payload: dict = field(default_factory=dict)
    action_id: str | None = None
    run_id: str | None = None
    session_id: str | None = None
    tool_call_id: str | None = None
    parent_id: str | None = None
    schema_version: int = 1


class EventSink:
    def __init__(self, database, *, redactor=None, clock=time.time):
        self.database = database
        self.redactor = redactor or Redactor()
        self.clock = clock

    def emit(self, event: Event, *, connection=None):
        identifier(event.task_id)
        for value in (event.action_id, event.run_id, event.session_id, event.tool_call_id, event.parent_id):
            if value is not None and (not isinstance(value, str) or not value or len(value.encode('utf-8')) > 256):
                raise ValueError('bounded event correlation identifiers required')
        if type(event.schema_version) is not int or event.schema_version != 1 or event.type not in EVENT_TYPES or not isinstance(event.payload, dict):
            raise ValueError('invalid versioned event')
        payload = canonical_json(self.redactor.sanitize(event.payload))
        if len(payload.encode('utf-8')) > 65536:
            raise ValueError('audit payload exceeds limit')
        if connection is None:
            with self.database.transaction() as transaction:
                return self._append(transaction, event, payload)
        return self._append(connection, event, payload)

    def _append(self, connection, event, payload):
        if event.action_id is not None and not connection.execute('SELECT 1 FROM actions WHERE id=? AND task_id=?',
                                                                 (event.action_id, event.task_id)).fetchone():
            raise ValueError('event action does not belong to task')
        sequence = connection.execute('SELECT COALESCE(MAX(sequence),0)+1 FROM events WHERE task_id=?', (event.task_id,)).fetchone()[0]
        connection.execute('INSERT INTO events VALUES (?,?,?,?,?,?,?,?,?,?,?)',
                           (event.task_id, sequence, 1, event.type, self.clock(), event.action_id, event.run_id,
                            event.session_id, event.tool_call_id, event.parent_id, payload))
        return sequence

    def query(self, task_id, *, after=0, limit=1000, action_id=None):
        identifier(task_id)
        if type(after) is not int or after < 0 or type(limit) is not int or not 1 <= limit <= 1000:
            raise ValueError('bounded event cursor required')
        with self.database.transaction() as connection:
            if action_id is None:
                rows = connection.execute('SELECT * FROM events WHERE task_id=? AND sequence>? ORDER BY sequence LIMIT ?', (task_id, after, limit))
            else:
                rows = connection.execute('SELECT * FROM events WHERE task_id=? AND sequence>? AND action_id=? ORDER BY sequence LIMIT ?', (task_id, after, action_id, limit))
            return [{**dict(row), 'payload': json.loads(row['payload_json'])} for row in rows]
