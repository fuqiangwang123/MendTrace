"""Task authority comes from frozen SQLite inputs, never from model summaries."""
import json

from ..runtime.budget import BudgetStop
from ..runtime.contracts import ToolResult


class TaskFactsProvider:
    def __init__(self, store):
        self.store = store

    def snapshot(self, task_id):
        spec = self.store.spec(task_id)
        with self.store.database.transaction() as connection:
            task = self.store._get(connection, task_id)
            version = connection.execute('SELECT spec_hash FROM task_versions WHERE task_id=? AND version=?',
                                         (task_id, task['current_version'])).fetchone()
            if version['spec_hash'] != spec.input_hash:
                raise BudgetStop('task_facts_changed')
            rows = connection.execute('SELECT * FROM actions WHERE task_id=? ORDER BY ordinal DESC LIMIT 8', (task_id,)).fetchall()
            actions = []
            for row in reversed(rows):
                result = ToolResult.from_json(row['result_json']) if row['result_json'] else None
                actions.append({'id': row['id'], 'tool_call_id': row['tool_call_id'], 'state': row['state'],
                                'result_status': result.status.value if result else None,
                                'artifacts': [ref.id for ref in result.artifact_refs] if result else []})
            verification = {'verdict': 'unknown', 'reason': 'no_independent_verifier_record'}
            if connection.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='verifications'").fetchone():
                row = connection.execute('SELECT result_json FROM verifications WHERE task_id=? ORDER BY created_at DESC LIMIT 1', (task_id,)).fetchone()
                if row:
                    verification = json.loads(row['result_json'])
        facts = {'schema_version': 1, 'source': 'sqlite_frozen_inputs_and_committed_facts', 'task_id': task_id,
                 'input_version': task['current_version'], 'input_hash': spec.input_hash, 'base_commit': spec.base_commit,
                 'repository_id': spec.repository_id, 'allowed_write_files': list(spec.allowed_write_files),
                 'allowed_write_dirs': list(spec.allowed_write_dirs), 'protected_paths': list(spec.protected_paths),
                 'protected_resources': ['.git', '.env', '.env.*', '.mendtrace', '.corecoder'],
                 'write_protection': 'policy.paths.protected_write: tests/test*, runners, CI, test/build config',
                 'execution_profile_id': spec.execution_profile_id, 'verification_profile_id': spec.verification_profile_id,
                 'state': task['state'], 'row_version': task['row_version'], 'cancel_requested': bool(task['cancel_requested']),
                 'skill_refs': list(spec.skill_refs),
                 'untrusted_issue_snapshot': spec.issue_snapshot, 'recent_actions': actions, 'independent_verification': verification}
        safe = self.store.events.redactor.sanitize(facts)
        for key in ('task_id', 'input_hash', 'base_commit', 'allowed_write_files', 'allowed_write_dirs', 'protected_paths',
                    'execution_profile_id', 'verification_profile_id', 'skill_refs'):
            if safe[key] != facts[key]:
                raise BudgetStop('mandatory_fact_redaction_conflict')
        safe['issue_redacted'] = safe['untrusted_issue_snapshot'] != facts['untrusted_issue_snapshot']
        return safe
