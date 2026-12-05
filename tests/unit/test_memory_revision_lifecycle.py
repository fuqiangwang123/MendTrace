import pytest
from test_memory_filters import memory  # noqa: F401

from mendtrace.memory.retrieval import search
from mendtrace.memory.store import MemoryError


def test_update_requires_reconfirmation_and_delete_clears_all_revisions(memory):  # noqa: F811
    entry = memory.propose('repo','a'*40,'unique old body')
    memory.confirm(entry['id'],1,entry['content_hash'],human_confirmed=True)
    updated = memory.update(entry['id'],1,'unique new body')
    assert search(memory,'repo','a'*40,'unique') == []
    with pytest.raises(MemoryError):
        memory.update(entry['id'],1,'stale writer')
    memory.confirm(entry['id'],2,updated['content_hash'],human_confirmed=True)
    assert len(search(memory,'repo','a'*40,'unique')) == 1
    memory.change_status(entry['id'],2,delete=True)
    assert search(memory,'repo','a'*40,'unique') == []
    with memory.database.transaction() as connection:
        assert all(row[0] is None for row in connection.execute('SELECT content FROM memory_revisions'))
    assert b'unique old body' not in memory.database.path.read_bytes()
    assert b'unique new body' not in memory.database.path.read_bytes()


def test_disable_and_expiry_cleanup(memory):  # noqa: F811
    entry = memory.propose('repo','a'*40,'pytest',expires_at=101)
    memory.confirm(entry['id'],1,entry['content_hash'],human_confirmed=True)
    memory.change_status(entry['id'],1)
    assert search(memory,'repo','a'*40,'pytest') == []
    memory.clock = lambda: 101
    assert memory.cleanup_expired() == {'expired_entries':1}
    assert memory.get(entry['id'])['content'] is None
