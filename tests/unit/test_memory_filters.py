import pytest

from mendtrace.memory.retrieval import eligible
from mendtrace.memory.store import MemoryError, MemoryStore
from mendtrace.storage.database import Database


@pytest.fixture
def memory(tmp_path):
    database = Database(tmp_path / 'state.db')
    with database.transaction() as connection:
        connection.execute('INSERT INTO repositories VALUES (?,?,?)', ('repo', 'repo', '[]'))
    return MemoryStore(database, clock=lambda: 100)


def test_proposal_persists_separately_from_sessions(memory):
    entry = memory.propose('repo', 'a' * 40, 'Run pytest')
    reopened = MemoryStore(Database(memory.database.path))
    assert reopened.get(entry['id']) == entry
    assert entry['status'] == 'proposed'
    assert entry['confirmed_at'] is None
    assert entry['evidence_refs'] == '["manual"]'


@pytest.mark.parametrize('commit,expiry', [('main', None), ('a'*40, 100), ('a'*40, float('nan'))])
def test_invalid_scope_and_ttl_rejected(memory, commit, expiry):
    with pytest.raises(MemoryError):
        memory.propose('repo', commit, 'text', expires_at=expiry)


def test_unknown_repository_and_duplicate_rejected(memory):
    with pytest.raises(MemoryError):
        memory.propose('other', 'a'*40, 'text')
    memory.propose('repo', 'a'*40, 'text')
    with pytest.raises(MemoryError):
        memory.propose('repo', 'a'*40, 'text')


def test_filters_before_recall(memory):
    entry = memory.propose('repo','a'*40,'pytest',expires_at=101)
    assert eligible(memory,'repo','a'*40) == []
    memory.confirm(entry['id'],1,entry['content_hash'],human_confirmed=True)
    assert len(eligible(memory,'repo','a'*40)) == 1
    assert eligible(memory,'other','a'*40) == []
    assert eligible(memory,'repo','b'*40) == []
    memory.clock = lambda: 101
    assert eligible(memory,'repo','a'*40) == []


def test_search_is_explicit_filtered_and_deterministic(memory):
    from mendtrace.memory.retrieval import search
    entries = [memory.propose('repo','a'*40,body) for body in ['pytest tests', 'pytest unit', 'irrelevant']]
    for entry in entries:
        memory.confirm(entry['id'],1,entry['content_hash'],human_confirmed=True)
    hits = search(memory,'repo','a'*40,'pytest')
    assert [item['id'] for item in hits] == sorted(item['id'] for item in entries[:2])
    assert search(memory,'other','a'*40,'pytest') == []
    with pytest.raises(MemoryError):
        search(memory,'repo','a'*40,'')
