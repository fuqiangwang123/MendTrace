"""SQLite task facts, intent/result boundaries and fenced execution ownership."""
import json
import math
import time
import uuid
from dataclasses import dataclass, replace

from ..evidence.events import Event, EventSink
from ..runtime.contracts import ToolResult
from .lifecycle import TERMINAL, TRANSITIONS, StateConflict
from .spec import TaskSpec, canonical_json, identifier


@dataclass(frozen=True)
class Lease:
    task_id: str
    owner: str
    generation: int


class TaskStore:
    def __init__(self, database, *, clock=time.time, events=None):
        self.database = database
        self.clock = clock
        self.events = events or EventSink(database, clock=clock)
        if self.events.database is not database:
            raise ValueError('audit sink must share the fact database')

    def _event(self, connection, task_id, event_type, payload=None, **links):
        self.events.emit(Event(task_id, event_type, payload or {}, **links), connection=connection)

    def create(self, spec: TaskSpec):
        now = self.clock()
        with self.database.transaction() as connection:
            row = connection.execute('SELECT spec_hash FROM task_versions WHERE task_id=? AND version=1', (spec.task_id,)).fetchone()
            if row:
                if row['spec_hash'] != spec.input_hash:
                    raise StateConflict('task ID already belongs to different frozen inputs')
                return
            repository = connection.execute('SELECT baseline_refs FROM repositories WHERE id=?', (spec.repository_id,)).fetchone()
            refs = json.loads(repository['baseline_refs']) if repository else []
            if not isinstance(refs, list) or any(not isinstance(ref, str) for ref in refs):
                raise StateConflict('invalid repository baseline metadata')
            refs = sorted({*refs, spec.base_commit})
            connection.execute('INSERT INTO repositories VALUES (?,?,?) ON CONFLICT(id) DO UPDATE SET baseline_refs=excluded.baseline_refs',
                               (spec.repository_id, spec.repository_id, canonical_json(refs)))
            connection.execute('INSERT INTO tasks(id,repository_id,current_version,state,created_at,updated_at) VALUES (?,?,1,?,?,?)',
                               (spec.task_id, spec.repository_id, 'created', now, now))
            connection.execute('INSERT INTO task_versions VALUES (?,1,?,?)',
                               (spec.task_id, canonical_json(spec.to_dict()), spec.input_hash))
            self._event(connection, spec.task_id, 'task.created', {'input_hash': spec.input_hash, 'input_version': 1})

    def get(self, task_id):
        identifier(task_id)
        with self.database.transaction() as connection:
            return self._get(connection, task_id)

    @staticmethod
    def _get(connection, task_id):
        row = connection.execute('SELECT * FROM tasks WHERE id=?', (task_id,)).fetchone()
        if row is None:
            raise StateConflict('unknown task')
        return dict(row)

    def transition(self, task_id, expected_version, new_state, *, lease=None, stop_reason=None):
        if stop_reason is not None:
            identifier(stop_reason)
            if new_state not in {'blocked', 'failed', 'stopped', 'cancelled'}:
                raise StateConflict('stop reason requires a stopping state')
        with self.database.transaction() as connection:
            task = self._get(connection, task_id)
            if type(expected_version) is not int or task['row_version'] != expected_version:
                raise StateConflict('task version conflict')
            if new_state not in TRANSITIONS[task['state']]:
                raise StateConflict('illegal task transition')
            if new_state == 'verified':
                raise StateConflict('verified requires the independent F008 verifier')
            if task['cancel_requested'] and new_state != 'cancelled':
                raise StateConflict('persistent cancellation must be acknowledged')
            if new_state in {'preparing', 'ready', 'running'} and connection.execute(
                    "SELECT 1 FROM actions WHERE task_id=? AND state IN ('planned','running','unknown')", (task_id,)).fetchone():
                raise StateConflict('unresolved action requires recovery inspection before further execution')
            if task['state'] in {'running', 'verifying'} or new_state == 'running':
                self._lease(connection, task_id, lease)
            connection.execute('UPDATE tasks SET state=?,stop_reason=?,row_version=row_version+1,updated_at=? WHERE id=? AND row_version=?',
                               (new_state, stop_reason, self.clock(), task_id, expected_version))
            self._event(connection, task_id, 'task.transitioned', {'from': task['state'], 'to': new_state,
                         'row_version': expected_version + 1, 'stop_reason': stop_reason})
        return self.get(task_id)

    def request_cancel(self, task_id):
        with self.database.transaction() as connection:
            task = self._get(connection, task_id)
            if task['state'] in TERMINAL:
                return 'already_terminal'
            if not task['cancel_requested']:
                connection.execute('UPDATE tasks SET cancel_requested=1,row_version=row_version+1,updated_at=? WHERE id=?',
                                   (self.clock(), task_id))
                self._event(connection, task_id, 'task.cancel_requested')
            return 'cancel_requested'

    def link_session(self, task_id, session_id, *, lease=None):
        identifier(session_id)
        with self.database.transaction() as connection:
            self._get(connection, task_id)
            if lease is not None:
                self._lease(connection, task_id, lease)
            inserted = connection.execute('INSERT OR IGNORE INTO session_links VALUES (?,?)', (task_id, session_id)).rowcount
            if inserted:
                self._event(connection, task_id, 'task.session_linked', session_id=session_id)

    def acquire_lease(self, task_id, owner, *, ttl=30):
        identifier(owner)
        if type(ttl) not in (int, float) or not math.isfinite(ttl) or ttl <= 0 or ttl > 3600:
            raise ValueError('invalid lease lifetime')
        now = self.clock()
        with self.database.transaction() as connection:
            task = self._get(connection, task_id)
            if task['state'] in TERMINAL or task['cancel_requested']:
                raise StateConflict('task cannot start execution')
            old = connection.execute('SELECT * FROM execution_leases WHERE task_id=?', (task_id,)).fetchone()
            if old and old['owner']:
                raise StateConflict('existing owner requires release or resource recovery inspection')
            generation = old['generation'] + 1 if old else 1
            connection.execute('INSERT INTO execution_leases VALUES (?,?,?,?,?) ON CONFLICT(task_id) DO UPDATE SET owner=excluded.owner,generation=excluded.generation,heartbeat=excluded.heartbeat,expires_at=excluded.expires_at',
                               (task_id, owner, generation, now, now + ttl))
            self._event(connection, task_id, 'lease.acquired', {'owner': owner, 'generation': generation, 'expires_at': now + ttl})
            return Lease(task_id, owner, generation)

    def _lease(self, connection, task_id, lease):
        row = connection.execute('SELECT * FROM execution_leases WHERE task_id=?', (task_id,)).fetchone()
        if (not isinstance(lease, Lease) or lease.task_id != task_id or row is None or not row['owner']
                or (row['owner'], row['generation']) != (lease.owner, lease.generation) or row['expires_at'] <= self.clock()):
            raise StateConflict('missing, stale or expired execution ownership')

    def heartbeat(self, lease, *, ttl=30):
        if type(ttl) not in (int, float) or not math.isfinite(ttl) or not 0 < ttl <= 3600:
            raise ValueError('invalid lease lifetime')
        with self.database.transaction() as connection:
            self._lease(connection, lease.task_id, lease)
            now = self.clock()
            connection.execute('UPDATE execution_leases SET heartbeat=?,expires_at=? WHERE task_id=?', (now, now + ttl, lease.task_id))
            self._event(connection, lease.task_id, 'lease.heartbeat', {'generation': lease.generation, 'expires_at': now + ttl})

    def validate_lease(self, lease):
        with self.database.transaction() as connection:
            self._lease(connection, lease.task_id, lease)

    def release_lease(self, lease):
        with self.database.transaction() as connection:
            self._lease(connection, lease.task_id, lease)
            if connection.execute("SELECT 1 FROM actions WHERE task_id=? AND state IN ('planned','running','unknown')", (lease.task_id,)).fetchone():
                raise StateConflict('unfinished action prevents ownership release')
            connection.execute("UPDATE execution_leases SET owner='',heartbeat=0,expires_at=0 WHERE task_id=?", (lease.task_id,))
            self._event(connection, lease.task_id, 'lease.released', {'generation': lease.generation})

    def begin_action(self, lease, tool_call_id, args_hash, *, before_hash=None):
        return self._begin_action(lease, tool_call_id, args_hash, before_hash=before_hash)

    def begin_verification_action(self, lease, tool_call_id, args_hash):
        return self._begin_action(lease, tool_call_id, args_hash, verification=True)

    def _begin_action(self, lease, tool_call_id, args_hash, *, before_hash=None, verification=False):
        identifier(tool_call_id)
        if not isinstance(args_hash, str) or len(args_hash) != 64 or any(c not in '0123456789abcdef' for c in args_hash):
            raise ValueError('expected SHA256 argument hash')
        with self.database.transaction() as connection:
            self._lease(connection, lease.task_id, lease)
            task = self._get(connection, lease.task_id)
            expected = 'verifying' if verification else 'running'
            if task['state'] != expected or task['cancel_requested']:
                raise StateConflict('task is not executing or has cancellation pending')
            if verification and not connection.execute('SELECT 1 FROM verification_profiles WHERE task_id=?', (lease.task_id,)).fetchone():
                raise StateConflict('verification requires a frozen trusted profile')
            if connection.execute("SELECT 1 FROM actions WHERE task_id=? AND state IN ('planned','running','unknown')", (lease.task_id,)).fetchone():
                raise StateConflict('sequential controlled execution waits for the previous action result')
            if connection.execute('SELECT 1 FROM actions WHERE task_id=? AND tool_call_id=?', (lease.task_id, tool_call_id)).fetchone():
                raise StateConflict('call identity already has an intent; never replay it')
            action_id = uuid.uuid4().hex
            ordinal = connection.execute('SELECT COALESCE(MAX(ordinal),-1)+1 FROM actions WHERE task_id=?', (lease.task_id,)).fetchone()[0]
            now = self.clock()
            connection.execute('INSERT INTO actions VALUES (?,?,?,?,?,?,?,?,?,?,?)',
                               (action_id, lease.task_id, tool_call_id, ordinal, 'running', args_hash, before_hash, None, None, now, now))
            self._event(connection, lease.task_id, 'action.started', {'args_hash': args_hash, 'ordinal': ordinal},
                        action_id=action_id, tool_call_id=tool_call_id)
            return action_id

    def finish_action(self, lease, action_id, result: ToolResult):
        texts = {}
        truncated = result.truncated
        for name in ('summary', 'stdout_preview', 'stderr_preview'):
            data = self.events.redactor.text(getattr(result, name)).encode('utf-8')
            texts[name] = data[:16384].decode('utf-8', errors='ignore')
            truncated = truncated or len(data) > 16384
        result = replace(result, **texts, truncated=truncated)
        encoded = result.to_json()
        states = {'ok': 'succeeded', 'error': 'failed', 'denied': 'denied', 'timeout': 'timed_out',
                  'cancelled': 'cancelled', 'unknown': 'unknown'}
        with self.database.transaction() as connection:
            self._lease(connection, lease.task_id, lease)
            row = connection.execute('SELECT * FROM actions WHERE id=? AND task_id=?', (action_id, lease.task_id)).fetchone()
            if row is None or result.task_id != lease.task_id or result.action_id != action_id or result.tool_call_id != row['tool_call_id']:
                raise StateConflict('action/result identity mismatch')
            if row['result_json'] is not None:
                if row['result_json'] == encoded:
                    return result
                raise StateConflict('conflicting duplicate result')
            connection.execute('UPDATE actions SET state=?,result_json=?,updated_at=? WHERE id=?',
                               (states[result.status.value], encoded, self.clock(), action_id))
            self._event(connection, lease.task_id, 'action.finished',
                        {'status': result.status.value, 'error_code': result.error_code.value if result.error_code else None,
                         'duration_ms': result.duration_ms, 'artifact_ids': [ref.id for ref in result.artifact_refs]},
                        action_id=action_id, tool_call_id=result.tool_call_id)
        return result

    def actions(self, task_id):
        with self.database.transaction() as connection:
            self._get(connection, task_id)
            return [dict(row) for row in connection.execute('SELECT * FROM actions WHERE task_id=? ORDER BY ordinal', (task_id,))]

    def spec(self, task_id):
        from .spec import task_spec_from_dict

        with self.database.transaction() as connection:
            task = self._get(connection, task_id)
            row = connection.execute('SELECT spec_json,spec_hash FROM task_versions WHERE task_id=? AND version=?',
                                     (task_id, task['current_version'])).fetchone()
            if row is None:
                raise StateConflict('missing frozen task input')
            spec = task_spec_from_dict(json.loads(row['spec_json']))
            if spec.input_hash != row['spec_hash']:
                raise StateConflict('frozen task input hash mismatch')
            return spec
