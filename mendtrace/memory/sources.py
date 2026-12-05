"""Verified source references are rechecked, never inferred from model text."""
import json

from ..evidence.artifacts import ArtifactStore, EvidenceError
from ..runtime.contracts import ArtifactRef
from .store import MemoryError


def check_source(store, task_id, verification_id, repository_id, commit):
    with store.database.transaction() as connection:
        task = connection.execute('SELECT * FROM tasks WHERE id=?',(task_id,)).fetchone()
        record = connection.execute("SELECT * FROM verifications WHERE id=? AND task_id=? AND phase='candidate' AND verdict='verified'",
                                    (verification_id,task_id)).fetchone()
        version = connection.execute('SELECT spec_json FROM task_versions WHERE task_id=? AND version=?',
                                     (task_id,task['current_version'])).fetchone() if task else None
    if task is None or task['state'] != 'verified' or task['repository_id'] != repository_id or record is None or version is None:
        raise MemoryError('verified source task and candidate evidence required')
    spec, result = json.loads(version['spec_json']), json.loads(record['result_json'])
    if spec['base_commit'] != commit or not result.get('integrity') or not result.get('evidence_complete') or result.get('verdict') != 'verified':
        raise MemoryError('source version or evidence is unavailable')
    refs = result.get('artifact_refs')
    if not isinstance(refs,list) or not refs:
        raise MemoryError('source artifacts required')
    artifacts = ArtifactStore(store.database,store.database.path.parent/'artifacts')
    try:
        for ref in refs:
            artifacts.verify(ArtifactRef(**ref),task_id=task_id)
    except (ValueError,TypeError,OSError,EvidenceError):
        raise MemoryError('source artifact unavailable') from None
    return [{'verification_id':verification_id,'commit':commit}]


def source_available(store,entry):
    refs = json.loads(entry['evidence_refs'])
    if entry['source_task'] is None:
        return refs == ['manual']
    try:
        check_source(store,entry['source_task'],refs[0]['verification_id'],entry['repository_id'],refs[0]['commit'])
        return True
    except (MemoryError,KeyError,IndexError,TypeError,ValueError):
        return False
