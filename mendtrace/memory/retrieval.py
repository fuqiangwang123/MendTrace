"""Filter before keyword ranking; no embeddings or secondary content index."""
import re

from .store import MemoryError


def eligible(store, repository_id, commit):
    if not isinstance(commit, str) or not re.fullmatch('[0-9a-f]{40}', commit):
        raise MemoryError('exact current commit required')
    with store.database.transaction() as connection:
        rows = connection.execute('''SELECT e.*,r.content,r.content_hash,r.source_task,r.evidence_refs,r.confirmed_at
            FROM memory_entries e JOIN memory_revisions r ON r.entry_id=e.id AND r.revision=e.current_revision
            WHERE e.repository_id=? AND e.version_scope IN (?, '*') AND e.status='confirmed'
            AND (e.expires_at IS NULL OR e.expires_at>?) AND r.confirmed_at IS NOT NULL AND r.content IS NOT NULL''',
            (repository_id, commit, store.clock())).fetchall()
    from .sources import source_available
    return [dict(row) for row in rows if source_available(store,dict(row))]


def search(store, repository_id, commit, query, *, limit=10):
    if not isinstance(query, str) or not query.strip() or len(query.encode()) > 1024 or type(limit) is not int or not 1 <= limit <= 50:
        raise MemoryError('bounded explicit query and result limit required')
    terms = sorted(set(re.findall(r'\w+', query.casefold())))
    if not terms:
        return []
    ranked = []
    for entry in eligible(store, repository_id, commit):
        score = sum(entry['content'].casefold().count(term) for term in terms)
        if score:
            ranked.append({**entry, 'score': score})
    return sorted(ranked,key=lambda item: (-item['score'],item['id'],item['current_revision']))[:limit]
