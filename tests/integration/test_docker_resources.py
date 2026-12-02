"""Real SQLite resource fencing; no Docker isolation claim in these tests."""
import json
from dataclasses import replace

import pytest

from mendtrace.execution.resources import ResourceStore
from mendtrace.storage.database import Database
from mendtrace.tasks.lifecycle import StateConflict
from mendtrace.tasks.store import TaskStore


def resource_context(owned_workspace, tmp_path):
    _, spec, handle = owned_workspace
    store = TaskStore(Database(tmp_path / 'facts.sqlite'))
    store.create(spec)
    store.transition(spec.task_id, 0, 'preparing')
    store.transition(spec.task_id, 1, 'ready')
    lease = store.acquire_lease(spec.task_id, 'worker', ttl=300)
    store.transition(spec.task_id, 2, 'running', lease=lease)
    action = store.begin_action(lease, 'call', 'a' * 64)
    identity = {'task_id': spec.task_id, 'action_id': action, 'tool_call_id': 'call', 'operation_hash': 'a' * 64}
    return store, handle, lease, identity


def test_committed_intent_cannot_be_replayed_or_relabelled(owned_workspace, tmp_path):
    store, _, lease, identity = resource_context(owned_workspace, tmp_path)
    resources = ResourceStore(store, lease)
    resource = resources.plan(identity, 'b' * 64, {'input_hash': store.spec(lease.task_id).input_hash})
    assert resource['state'] == 'planned' and resource['container_id'] is None
    with pytest.raises(StateConflict, match='never replay'):
        resources.plan(identity, 'b' * 64, {})
    foreign = ResourceStore(store, replace(lease, generation=lease.generation + 1))
    with pytest.raises(StateConflict, match='fencing'):
        foreign.update(resource, 'removed')
    actual = {**resource, 'container_id': 'c' * 64}
    info = {'Id': 'c' * 64, 'Config': {'Labels': resources.labels(resource)}}
    resources.verify(actual, info)
    info['Config']['Labels']['io.mendtrace.owner'] = 'foreign'
    with pytest.raises(StateConflict, match='cleanup refused'):
        resources.verify(actual, info)
    assert resources.get(resource['id'])['state'] == 'planned'
    bound = resources.update(resource, 'created', container_id='c' * 64)
    with pytest.raises(StateConflict, match='identity or state'):
        resources.update(bound, 'created', container_id='d' * 64)
    removed = resources.update(bound, 'removed')
    with pytest.raises(StateConflict, match='identity or state'):
        resources.update(removed, 'running')


def test_cancelled_task_never_creates_resource_intent(owned_workspace, tmp_path):
    store, _, lease, identity = resource_context(owned_workspace, tmp_path)
    store.request_cancel(lease.task_id)
    with pytest.raises(StateConflict):
        ResourceStore(store, lease).plan(identity, 'b' * 64, {})
    assert ResourceStore(store, lease).all() == []


def test_resource_event_failure_rolls_back_intent(owned_workspace, tmp_path, monkeypatch):
    store, _, lease, identity = resource_context(owned_workspace, tmp_path)
    def fail(*args, **kwargs):
        raise RuntimeError('injected audit failure')
    monkeypatch.setattr(store.events, 'emit', fail)
    with pytest.raises(RuntimeError, match='audit failure'):
        ResourceStore(store, lease).plan(identity, 'b' * 64, {})
    assert ResourceStore(store, lease).all() == []


def test_container_argv_contains_only_owned_scoped_mounts(owned_workspace, tmp_path):
    from mendtrace.execution.docker import DockerBackend
    from mendtrace.execution.paths import MountPlan
    from mendtrace.execution.profiles import ExecutionProfile
    store, handle, lease, identity = resource_context(owned_workspace, tmp_path)
    profile = ExecutionProfile('exec', 'sha256:' + 'b' * 64)
    backend = DockerBackend(store, handle, lease, profile, cli=object())
    resource = backend.resources.plan(identity, profile.sha256, {'input_hash': handle.input_hash})
    argv = backend.create_argv(MountPlan.prepare(handle), resource)
    assert argv[0] == 'create' and argv[-2:] == [profile.image_id, '--operation']
    for required in ['--pull=never', '--read-only', '--cap-drop', 'ALL', 'no-new-privileges', 'none', '1000:1000']:
        assert required in argv
    assert not any(value in json.dumps(argv) for value in ['docker.sock', str(store.database.path), '.env'])


def test_known_credentials_in_new_arguments_never_reach_docker(owned_workspace, tmp_path):
    from mendtrace.evidence.redaction import Redactor
    from mendtrace.execution.docker import DockerBackend
    from mendtrace.execution.profiles import ExecutionProfile
    from mendtrace.policy.paths import PolicyDenied
    store, handle, lease, identity = resource_context(owned_workspace, tmp_path)
    store.events.redactor = Redactor(['fixture-private-value'])
    backend = DockerBackend(store, handle, lease, ExecutionProfile('exec', 'sha256:' + 'b' * 64), cli=object())
    with pytest.raises(PolicyDenied, match='known_credential'):
        backend.invoke('write_file', identity, {'file_path': 'src/app.py', 'content': 'fixture-private-value'})
    assert backend.inspect() == [] and (handle.checkout / 'src/app.py').read_bytes() == b'value = 1\n'


def test_effective_false_privilege_or_unbounded_tmpfs_is_refused(owned_workspace, tmp_path):
    from copy import deepcopy

    from mendtrace.execution.docker import DockerBackend
    from mendtrace.execution.doctor import ExecutionUnavailable
    from mendtrace.execution.profiles import ExecutionProfile
    store, handle, lease, _ = resource_context(owned_workspace, tmp_path)
    profile = ExecutionProfile('exec', 'sha256:' + 'b' * 64)
    backend = DockerBackend(store, handle, lease, profile, cli=object())
    info = {'Config': {'User': '1000:1000', 'Entrypoint': ['python', '-I', '-m', 'mendtrace.execution.worker'], 'Cmd': ['--operation']},
            'HostConfig': {'NetworkMode': 'none', 'ReadonlyRootfs': True, 'Memory': profile.memory_bytes,
                           'PidsLimit': profile.pids, 'NanoCpus': 10 ** 9, 'CapDrop': ['ALL'], 'SecurityOpt': ['no-new-privileges'],
                           'Tmpfs': {'/tmp': f'rw,noexec,nosuid,size={profile.tmpfs_bytes},mode=1777'}}}
    backend._validate_limits(info)
    for field, value in [('SecurityOpt', ['no-new-privileges=false']), ('Tmpfs', {'/tmp': 'rw,exec,size=1g'})]:
        changed = deepcopy(info)
        changed['HostConfig'][field] = value
        with pytest.raises(ExecutionUnavailable, match='constraints_mismatch'):
            backend._validate_limits(changed)
