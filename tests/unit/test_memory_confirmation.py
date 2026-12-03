import pytest
from test_memory_filters import memory  # noqa: F401

from mendtrace.memory.store import MemoryError


def test_confirmation_requires_human_and_exact_revision(memory):  # noqa: F811
    entry = memory.propose('repo', 'a'*40, 'pytest')
    for human, revision, hashed in [(False,1,entry['content_hash']),(True,2,entry['content_hash']),(True,1,'0'*64)]:
        with pytest.raises(MemoryError):
            memory.confirm(entry['id'],revision,hashed,human_confirmed=human)
    confirmed = memory.confirm(entry['id'],1,entry['content_hash'],human_confirmed=True)
    assert confirmed['status'] == 'confirmed'
    assert confirmed['version_scope'] == 'a'*40
    assert confirmed['confirmed_at'] == 100


def test_repository_scope_is_explicit(memory):  # noqa: F811
    entry = memory.propose('repo','a'*40,'convention')
    assert memory.confirm(entry['id'],1,entry['content_hash'],human_confirmed=True,repository_scope=True)['version_scope'] == '*'
