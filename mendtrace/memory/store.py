"""SQLite is the only source of memory content and revision identity."""
import hashlib
import json
import math
import time
import uuid


class MemoryError(ValueError):
    """Memory preconditions failed; nothing was authorized."""


def content_hash(content):
    if not isinstance(content, str) or not content.strip() or len(content.encode()) > 16384:
        raise MemoryError('bounded nonempty memory content required')
    return hashlib.sha256(content.encode()).hexdigest()


class MemoryStore:
    def __init__(self, database, *, clock=time.time):
        self.database, self.clock = database, clock

    def propose(self, repository_id, commit, content, *, expires_at=None, source_task=None, verification_id=None):
        hashed = content_hash(content)
        if not isinstance(commit, str) or len(commit) != 40 or any(c not in '0123456789abcdef' for c in commit):
            raise MemoryError('exact commit required')
        if expires_at is not None and (type(expires_at) not in (int, float) or not math.isfinite(expires_at) or expires_at <= self.clock()):
            raise MemoryError('future finite expiration required')
        entry_id = uuid.uuid4().hex
        references = ['manual']
        if source_task is not None:
            from .sources import check_source
            references = check_source(self,source_task,verification_id,repository_id,commit)
        elif verification_id is not None:
            raise MemoryError('verification requires source task')
        with self.database.transaction() as connection:
            if not connection.execute('SELECT 1 FROM repositories WHERE id=?', (repository_id,)).fetchone():
                raise MemoryError('registered repository required')
            if connection.execute('''SELECT 1 FROM memory_entries e JOIN memory_revisions r
                    ON r.entry_id=e.id AND r.revision=e.current_revision
                    WHERE e.repository_id=? AND e.version_scope=? AND r.content_hash=? AND e.status!='deleted' ''',
                    (repository_id, commit, hashed)).fetchone():
                raise MemoryError('duplicate proposal')
            connection.execute('INSERT INTO memory_entries VALUES (?,?,?,?,?,1)',
                               (entry_id, repository_id, commit, 'proposed', expires_at))
            connection.execute('INSERT INTO memory_revisions VALUES (?,1,?,?,?,?,NULL,?)',
                               (entry_id, content, hashed, source_task, json.dumps(references), self.clock()))
        return self.get(entry_id)

    def get(self, entry_id):
        with self.database.transaction() as connection:
            row = connection.execute('''SELECT e.*, r.content,r.content_hash,r.source_task,r.evidence_refs,r.confirmed_at
                FROM memory_entries e JOIN memory_revisions r ON r.entry_id=e.id AND r.revision=e.current_revision
                WHERE e.id=?''', (entry_id,)).fetchone()
            if row is None:
                raise MemoryError('unknown memory')
            return dict(row)

    def confirm(self, entry_id, revision, expected_hash, *, human_confirmed=False, repository_scope=False):
        if human_confirmed is not True:
            raise MemoryError('explicit human confirmation required')
        with self.database.transaction() as connection:
            row = connection.execute('''SELECT e.*,r.content_hash FROM memory_entries e JOIN memory_revisions r
                ON r.entry_id=e.id AND r.revision=e.current_revision WHERE e.id=?''', (entry_id,)).fetchone()
            if (row is None or row['status'] != 'proposed' or type(revision) is not int
                    or row['current_revision'] != revision or row['content_hash'] != expected_hash
                    or (row['expires_at'] is not None and row['expires_at'] <= self.clock())):
                raise MemoryError('proposal changed, expired or unavailable')
            connection.execute('UPDATE memory_entries SET status=?,version_scope=? WHERE id=?',
                               ('confirmed', '*' if repository_scope else row['version_scope'], entry_id))
            connection.execute('UPDATE memory_revisions SET confirmed_at=? WHERE entry_id=? AND revision=?',
                               (self.clock(), entry_id, revision))
        return self.get(entry_id)

    def update(self, entry_id, expected_revision, content):
        hashed = content_hash(content)
        with self.database.transaction() as connection:
            row = connection.execute('SELECT * FROM memory_entries WHERE id=?', (entry_id,)).fetchone()
            if row is None or row['status'] in {'deleted','expired'} or type(expected_revision) is not int or row['current_revision'] != expected_revision:
                raise MemoryError('memory revision conflict or unavailable')
            revision = expected_revision + 1
            # A new body always requires a new explicit human confirmation.
            connection.execute('UPDATE memory_entries SET current_revision=?,status=? WHERE id=?', (revision,'proposed',entry_id))
            connection.execute('INSERT INTO memory_revisions VALUES (?,?,?, ?,NULL,?,NULL,?)',
                               (entry_id,revision,content,hashed,json.dumps(['manual']),self.clock()))
        return self.get(entry_id)

    def change_status(self, entry_id, expected_revision, *, delete=False):
        with self.database.transaction() as connection:
            row = connection.execute('SELECT * FROM memory_entries WHERE id=?',(entry_id,)).fetchone()
            if row is None or type(expected_revision) is not int or row['current_revision'] != expected_revision or row['status'] == 'deleted':
                raise MemoryError('memory revision conflict or unavailable')
            connection.execute('UPDATE memory_entries SET status=? WHERE id=?',('deleted' if delete else 'disabled',entry_id))
            if delete:
                connection.execute('PRAGMA secure_delete=ON')
                connection.execute("UPDATE memory_revisions SET content=NULL,evidence_refs='[]' WHERE entry_id=?",(entry_id,))
        return self.get(entry_id)

    def cleanup_expired(self):
        with self.database.transaction() as connection:
            connection.execute('PRAGMA secure_delete=ON')
            ids = [row[0] for row in connection.execute("SELECT id FROM memory_entries WHERE expires_at<=? AND status NOT IN ('deleted','expired')",(self.clock(),))]
            for entry_id in ids:
                connection.execute("UPDATE memory_entries SET status='expired' WHERE id=?",(entry_id,))
                connection.execute("UPDATE memory_revisions SET content=NULL,evidence_refs='[]' WHERE entry_id=?",(entry_id,))
        return {'expired_entries':len(ids)}
