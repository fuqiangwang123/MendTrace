import pytest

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
