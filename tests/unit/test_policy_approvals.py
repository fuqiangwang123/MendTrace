"""Persisted approval identity, expiration and explicit decisions."""
from dataclasses import replace

import pytest

from mendtrace.policy.approvals import ApprovalService
from mendtrace.policy.engine import PolicyDecision
from mendtrace.storage.database import Database
from mendtrace.tasks.lifecycle import StateConflict
from mendtrace.tasks.spec import TaskSpec
from mendtrace.tasks.store import TaskStore


@pytest.fixture
def approvals(tmp_path):
    database = Database(tmp_path / 'approvals.sqlite')
    TaskStore(database).create(TaskSpec('task', 'local_issue', 'fixture', 'repo', 'a' * 40,
                                       ('src/a.py',), (), (), 'exec', 'verify'))
    clock = [100.0]
    return ApprovalService(database, clock=lambda: clock[0], ttl=10), clock


def test_exact_approval_is_persisted_and_only_decided_once(approvals):
    service, _ = approvals
    decision = PolicyDecision('ask', 'approval_required', 'b' * 64, '{"operation":"fixture"}')
    request = service.request('task', decision, '1')
    assert service.request('task', decision, '1') == request
    assert not service.approved('task', decision, '1')
    service.decide(request, approve=True)
    assert service.approved('task', decision, '1')
    assert not service.approved('task', decision, '2')
    assert not service.approved('other', decision, '1')
    assert not service.approved('task', replace(decision, operation_hash='c' * 64), '1')
    with pytest.raises(StateConflict):
        service.decide(request, approve=False)


def test_expiration_and_denial_never_turn_into_implicit_yes(approvals):
    service, clock = approvals
    decision = PolicyDecision('ask', 'approval_required', 'b' * 64, '{}')
    first = service.request('task', decision, '1')
    clock[0] = 111
    with pytest.raises(StateConflict):
        service.decide(first, approve=True)
    second = service.request('task', decision, '1')
    assert first != second
    service.decide(second, approve=False)
    assert not service.approved('task', decision, '1')


def test_deny_cannot_create_an_approval_request(approvals):
    service, _ = approvals
    with pytest.raises(StateConflict):
        service.request('task', PolicyDecision('deny', 'protected', 'b' * 64, '{}'), '1')
