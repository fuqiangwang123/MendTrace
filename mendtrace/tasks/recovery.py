"""Read-only recovery inspection. Resource takeover remains a backend responsibility."""
import json
import os
from dataclasses import dataclass
from typing import Protocol

from ..repository.git import TreeEntry, check_layout, raw_blob_hash
from ..repository.patch import candidate_files, text_bytes
from ..repository.workspace import verify_handle
from .lifecycle import TERMINAL, StateConflict
from .spec import canonical_json, digest


def inspect_session_checkpoint(store, task_id):
    """Only a task-linked, hash-confirmed balanced history is restorable."""
    from .. import session
    from ..contextual.assembly import paired_blocks
    from ..evidence.artifacts import EvidenceError, checked_path
    from ..runtime.budget import BudgetStop
    frozen = store.spec(task_id)
    with store.database.transaction() as connection:
        store._get(connection, task_id)
        row = connection.execute("SELECT * FROM events WHERE task_id=? AND type='checkpoint.created' AND session_id IS NOT NULL "
                                 "ORDER BY sequence DESC LIMIT 1", (task_id,)).fetchone()
        if row is None:
            return {'state': 'ABSENT', 'reason': 'no_session_checkpoint', 'history_restorable': False}
        linked = connection.execute('SELECT 1 FROM session_links WHERE task_id=? AND session_id=?', (task_id, row['session_id'])).fetchone()
        record = dict(row)
    if not linked:
        return {'state': 'UNVERIFIED', 'reason': 'session_not_linked_to_task', 'history_restorable': False}
    identifier = record['session_id']
    if session._normalize_session_id(identifier) != identifier:
        return {'state': 'UNVERIFIED', 'reason': 'invalid_session_identity', 'history_restorable': False}
    try:
        path = checked_path(session.SESSIONS_DIR.absolute() / (identifier + '.json'))
        if not path.is_file() or path.stat().st_size > 4 * 1024 * 1024:
            raise ValueError
        saved = session.read_session(identifier)
        expected = json.loads(record['payload_json'])
        paired_blocks(saved.messages)
        if (type(expected['message_count']) is not int or digest(canonical_json(saved.messages).encode()) != expected['messages_sha256']
                or len(saved.messages) != expected['message_count']
                or expected.get('input_hash', frozen.input_hash) != frozen.input_hash
                or expected.get('model') is not None and expected['model'] != saved.model
                or store.events.redactor.sanitize(saved.messages) != saved.messages):
            raise ValueError
        return {'state': 'VALID', 'reason': 'sqlite_confirmed_balanced_history', 'history_restorable': True,
                'session_id': identifier, 'message_count': len(saved.messages), 'model': expected.get('model'),
                'model_confirmed': expected.get('model') is not None,
                'messages_sha256': expected['messages_sha256'], 'generation': expected.get('generation')}
    except (ValueError, TypeError, KeyError, OSError, EvidenceError, RecursionError, BudgetStop):
        return {'state': 'UNVERIFIED', 'reason': 'session_checkpoint_missing_changed_or_sensitive', 'history_restorable': False}


@dataclass(frozen=True)
class RecoveryAssessment:
    safe_read_retry: bool
    reason: str


class RecoveryInspector(Protocol):
    def inspect(self, handle, actions: tuple[dict, ...]) -> RecoveryAssessment:
        """A trusted resource inspector; target repository text cannot supply this implementation."""
        ...


class RecoveryService:
    def __init__(self, store, inspector: RecoveryInspector | None = None):
        self.store = store
        self.inspector = inspector

    def resume(self, task_id, handle, **preconditions):
        """Explicit bounded lease recovery; never executes or replays an action."""
        from .read_recovery import resume_readonly
        return resume_readonly(self, task_id, handle, **preconditions)

    def inspect(self, task_id, handle):
        spec, _ = verify_handle(handle)
        frozen = self.store.spec(task_id)
        if spec.input_hash != frozen.input_hash or handle.task_id != task_id:
            raise StateConflict('workspace does not match the persisted frozen input')
        task = self.store.get(task_id)
        baseline = {entry['path']: entry for entry in json.loads((handle.root / 'snapshot.json').read_text(encoding='utf-8'))['tree']}
        paths = candidate_files(handle)
        entries = []
        for name in sorted(set(paths) | set(baseline)):
            before = baseline.get(name)
            if name not in paths:
                if not frozen.allows(name):
                    raise StateConflict('deleted recovery path is outside frozen scope')
                continue
            data = paths[name].read_bytes()
            mode = (before['mode'] if before else '100644') if os.name == 'nt' else (
                '100755' if paths[name].stat().st_mode & 0o111 else '100644')
            blob = raw_blob_hash(data)
            if before is None or blob != before['blob'] or mode != before['mode']:
                if not frozen.allows(name):
                    raise StateConflict('modified recovery path is outside frozen scope')
                text_bytes(data)
            entries.append(TreeEntry(name, mode, blob, len(data)))
        check_layout(entries)
        fingerprint = digest(canonical_json([(entry.path, entry.mode, entry.blob) for entry in entries]).encode('utf-8'))
        actions = self.store.actions(task_id)
        unresolved = [row['id'] for row in actions if row['state'] in {'planned', 'running', 'unknown'}]
        # Expiry says nothing about the external process. Never silently steal its resources.
        with self.store.database.transaction() as connection:
            lease = connection.execute('SELECT * FROM execution_leases WHERE task_id=?', (task_id,)).fetchone()
        reason = 'resource_inspector_unavailable'
        retry = False
        if task['state'] in TERMINAL:
            reason = 'already_terminal'
        elif lease is not None and lease['owner']:
            reason = 'existing_owner_requires_resource_inspection'
        elif unresolved:
            reason = 'unconfirmed_actions_not_replayable'
        elif task['cancel_requested']:
            reason = 'cancellation_pending'
        elif self.inspector is not None:
            assessment = self.inspector.inspect(handle, tuple(actions))
            if not isinstance(assessment, RecoveryAssessment):
                raise StateConflict('invalid trusted inspector response')
            retry = assessment.safe_read_retry is True
            reason = assessment.reason
        return {'task_id': task_id, 'state': task['state'], 'row_version': task['row_version'],
                'input_hash': frozen.input_hash, 'unconfirmed_actions': unresolved,
                'candidate_hash': fingerprint, 'safe_read_retry': retry, 'reason': reason, 'execution_started': False}
