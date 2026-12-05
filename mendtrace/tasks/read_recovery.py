"""Confirmed read-only recovery: confirm existing reads, fence an expired owner, never replay."""
import json
import math

from ..evidence.artifacts import ArtifactStore
from ..policy.operations import Operation
from ..runtime.contracts import ToolResult
from .lifecycle import TERMINAL, StateConflict
from .recovery import RecoveryAssessment
from .spec import canonical_json, digest, identifier
from .store import Lease


def resume_readonly(service, task_id, handle, *, expected_version, candidate_hash, owner, ttl=300, max_resumptions=3, artifacts=None):
    """Return a new fenced lease only for fully confirmed, read-only histories.

    Unknown writes, unknown reads, commands, verification and active owners remain
    blocked. Existing actions/results are immutable; a future caller creates a new
    call identity. This function executes neither a tool nor a model request.
    """
    identifier(owner)
    if (type(expected_version) is not int or not isinstance(candidate_hash, str) or len(candidate_hash) != 64
            or type(ttl) not in (int, float) or not math.isfinite(ttl) or not 0 < ttl <= 3600
            or type(max_resumptions) is not int or not 1 <= max_resumptions <= 3):
        raise ValueError('bounded explicit recovery preconditions required')
    store = service.store
    before = service.inspect(task_id, handle)
    frozen_task = store.get(task_id)
    if (before['state'] in TERMINAL or before['state'] not in {'ready', 'running', 'blocked'}
            or before['row_version'] != expected_version or before['candidate_hash'] != candidate_hash
            or before['unconfirmed_actions'] or service.inspector is None or frozen_task['cancel_requested']
            or frozen_task['row_version'] != expected_version):
        raise StateConflict('recovery preconditions changed or execution is unconfirmed')
    actions = store.actions(task_id)
    with store.database.transaction() as connection:
        old = connection.execute('SELECT * FROM execution_leases WHERE task_id=?', (task_id,)).fetchone()
        old = dict(old) if old is not None else None
        resources = [dict(row) for row in connection.execute('SELECT * FROM execution_resources WHERE task_id=? ORDER BY id', (task_id,))]
    if old is None or type(old['generation']) is not int or old['generation'] < 1:
        raise StateConflict('persisted execution generation required')
    if old['owner'] and old['expires_at'] > store.clock():
        raise StateConflict('live owner cannot be recovered')
    if not actions or len(actions) > 1000 or len(actions) != len(resources) or any(row['state'] != 'removed' for row in resources):
        raise StateConflict('confirmed removed read resources required')
    by_action = {row['action_id']: row for row in resources}
    if artifacts is None:
        root = store.database.path.parent / 'artifacts'
        if not root.is_dir():
            raise StateConflict('persisted read artifacts are missing')
        artifacts = ArtifactStore(store.database, root, events=store.events, redactor=store.events.redactor)
    if not isinstance(artifacts, ArtifactStore) or artifacts.database is not store.database:
        raise StateConflict('read evidence must share the task fact database')
    for action in actions:
        resource = by_action.get(action['id'])
        if resource is None:
            raise StateConflict('missing read resource')
        try:
            operation = json.loads(resource['operation_json'])
            if not isinstance(operation, dict):
                raise TypeError
            scope_text = operation.get('operation_scope')
            if not isinstance(scope_text, str):
                raise TypeError('invalid operation scope')
            scoped = Operation(scope_text).to_dict()
            result = ToolResult.from_dict(json.loads(action['result_json'] or 'null'))
        except (ValueError, TypeError, KeyError, RecursionError):
            raise StateConflict('corrupt confirmed read facts') from None
        tool_name = operation.get('tool_name')
        if not isinstance(tool_name, str):
            raise StateConflict('corrupt native read identity')
        capabilities = {'write': False, 'external': False, 'directory': tool_name in {'glob', 'grep'}, 'allow_file': tool_name == 'grep'}
        if (operation.get('read_only') is not True or operation.get('tool_name') not in {'read_file', 'glob', 'grep'}
                or digest(operation['operation_scope'].encode()) != action['args_hash']
                or scoped['task_id'] != task_id or scoped['input_hash'] != before['input_hash']
                or type(scoped['input_version']) is not int or scoped['input_version'] != frozen_task['current_version']
                or scoped['tool'] != operation.get('tool_name') or scoped['args_hash'] != operation.get('args_hash')
                or scoped['capabilities'] != capabilities
                or result.tool_name != operation['tool_name'] or result.task_id != task_id or result.action_id != action['id']
                or result.tool_call_id != action['tool_call_id'] or result.status.value != 'ok' or action['state'] != 'succeeded'):
            raise StateConflict('only confirmed successful native reads are eligible')
        if not result.artifact_refs:
            raise StateConflict('read evidence required')
        for ref in result.artifact_refs:
            if not ref.complete:
                raise StateConflict('incomplete read evidence')
            artifacts.verify(ref, task_id=task_id)
    try:
        assessment = service.inspector.inspect(handle, tuple(actions))
    except (ValueError, TypeError, KeyError, RecursionError):
        raise StateConflict('actual resource inspection is invalid') from None
    if not isinstance(assessment, RecoveryAssessment) or assessment.safe_read_retry is not True:
        raise StateConflict('actual owned resources do not permit read-only recovery')
    after = service.inspect(task_id, handle)
    if (after['candidate_hash'], after['input_hash'], after['row_version']) != (candidate_hash, before['input_hash'], expected_version):
        raise StateConflict('candidate or task changed during resource observation')
    with store.database.transaction() as connection:
        task = store._get(connection, task_id)
        current = connection.execute('SELECT * FROM execution_leases WHERE task_id=?', (task_id,)).fetchone()
        current = dict(current) if current is not None else None
        actual_actions = [dict(row) for row in connection.execute('SELECT * FROM actions WHERE task_id=? ORDER BY ordinal', (task_id,))]
        actual_resources = [dict(row) for row in connection.execute('SELECT * FROM execution_resources WHERE task_id=? ORDER BY id', (task_id,))]
        if (current != old or task['row_version'] != expected_version or task['cancel_requested']
                or current and current['owner'] and current['expires_at'] > store.clock()
                or actual_actions != actions or actual_resources != resources):
            raise StateConflict('ownership, cancellation or execution facts changed during recovery')
        count = connection.execute("SELECT COUNT(*) FROM events WHERE task_id=? AND type='task.recovered'", (task_id,)).fetchone()[0]
        if count >= max_resumptions:
            raise StateConflict('read-only recovery limit exhausted')
        generation = old['generation'] + 1
        now = store.clock()
        connection.execute('UPDATE execution_leases SET owner=?,generation=?,heartbeat=?,expires_at=? WHERE task_id=?',
                           (owner, generation, now, now + ttl, task_id))
        state = 'ready' if task['state'] == 'blocked' else task['state']
        connection.execute('UPDATE tasks SET state=?,stop_reason=NULL,row_version=row_version+1,updated_at=? WHERE id=? AND row_version=?',
                           (state, now, task_id, expected_version))
        store._event(connection, task_id, 'lease.acquired', {'owner': owner, 'generation': generation, 'expires_at': now + ttl})
        store._event(connection, task_id, 'task.recovered', {'mode': 'confirmed_readonly', 'input_hash': before['input_hash'],
                     'candidate_hash': candidate_hash, 'previous_generation': old['generation'],
                     'generation': generation, 'row_version': expected_version + 1,
                     'actions_digest': digest(canonical_json(actions).encode()), 'executed_or_replayed_actions': 0})
    return Lease(task_id, owner, generation)
