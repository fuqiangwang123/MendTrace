"""Real failed baseline in a new Docker environment, not an Agent success claim."""
from dataclasses import replace

import pytest

from mendtrace.execution.profiles import ExecutionProfile
from mendtrace.repository.git import git, inspect_repository
from mendtrace.repository.workspace import prepare_frozen_workspace, prepare_workspace
from mendtrace.storage.database import Database
from mendtrace.tasks.spec import ProfileCatalog, TaskSpec, digest
from mendtrace.tasks.store import TaskStore
from mendtrace.verification.contracts import VerificationAsset, VerificationProfile
from mendtrace.verification.runner import config_hash, runner_hash
from mendtrace.verification.verifier import Verifier, bind_verification_profile


@pytest.fixture
def repair_input(tmp_path):
    source = tmp_path / 'source'
    git(None, 'init', str(source))
    (source / 'src').mkdir()
    (source / 'tests').mkdir()
    (source / 'src/app.py').write_bytes(b'def add(a, b):\n    return a - b\n')
    tests = b'from src.app import add\n\ndef test_bug():\n    assert add(2, 3) == 5\n\ndef test_regression():\n    assert add(0, 0) == 0\n'
    (source / 'tests/test_app.py').write_bytes(tests)
    git(source, 'add', '.')
    git(source, '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid', 'commit', '-m', 'baseline')
    sha = git(source, 'rev-parse', 'HEAD').decode().strip()
    snapshot = inspect_repository(source, sha)
    spec = TaskSpec('repair', 'local_issue', 'repair add', snapshot.repository_id, sha, ('src/app.py',), (), ('tests',), 'exec', 'verify')
    handle = prepare_workspace(snapshot, spec, tmp_path / 'managed', profiles=ProfileCatalog(['exec'], ['verify']))
    store = TaskStore(Database(tmp_path / 'facts.sqlite'))
    store.create(spec)
    store.transition(spec.task_id, 0, 'preparing')
    store.transition(spec.task_id, 1, 'ready')
    lease = store.acquire_lease(spec.task_id, 'owner', ttl=300)
    store.transition(spec.task_id, 2, 'running', lease=lease)
    return source, spec, handle, store, lease, tests


def frozen_profile(image, tests):
    return VerificationProfile('verify', ExecutionProfile('verify', image),
                               (VerificationAsset('tests/test_app.py', digest(tests)),),
                               ('tests/test_app.py::test_bug', 'tests/test_app.py::test_regression'),
                               ('tests/test_app.py::test_bug',), runner_hash(), config_hash())


def test_new_baseline_uses_frozen_objects_without_current_source_or_candidate_changes(repair_input, tmp_path):
    source, _, handle, _, _, _ = repair_input
    (source / 'src/app.py').write_bytes(b'user original modification\n')
    (handle.checkout / 'src/app.py').write_bytes(b'user candidate modification\n')
    fresh = prepare_frozen_workspace(handle, tmp_path / 'verification', profiles=ProfileCatalog(['exec'], ['verify']))
    assert fresh.owner != handle.owner
    assert (fresh.checkout / 'src/app.py').read_bytes() == b'def add(a, b):\n    return a - b\n'
    assert (source / 'src/app.py').read_bytes() == b'user original modification\n'
    assert (handle.checkout / 'src/app.py').read_bytes() == b'user candidate modification\n'


def test_profile_binding_is_immutable_and_verification_actions_are_separate(repair_input):
    _, spec, handle, store, lease, tests = repair_input
    profile = frozen_profile('sha256:' + 'a' * 64, tests)
    bind_verification_profile(store, handle, profile)
    bind_verification_profile(store, handle, profile)
    with pytest.raises(ValueError, match='cannot change'):
        bind_verification_profile(store, handle, replace(profile, execution=replace(profile.execution, cpus=0.5)))
    with pytest.raises(ValueError):
        store.begin_verification_action(lease, 'not-verifying', 'a' * 64)
    store.transition(spec.task_id, store.get(spec.task_id)['row_version'], 'verifying', lease=lease)
    with pytest.raises(ValueError):
        store.begin_action(lease, 'not-agent-running', 'a' * 64)
    assert store.begin_verification_action(lease, 'trusted-verifier', 'a' * 64)


def test_real_failed_baseline_is_reproduced_and_persisted(repair_input, docker_cli, docker_image):
    source, spec, handle, store, lease, tests = repair_input
    verifier = Verifier(store, handle, lease, frozen_profile(docker_image, tests), cli=docker_cli)
    result = verifier.run_baseline()
    assert result['verdict'] == 'reproduced', result
    assert result['pytest_exit_code'] == 1 and result['evidence_complete'] and result['integrity']
    assert {row['outcome'] for row in result['outcomes']} == {'failed', 'passed'}
    assert store.get(spec.task_id)['state'] == 'running'
    assert all(row['state'] == 'removed' for row in verifier.last_backend.inspect())
    assert (source / 'tests/test_app.py').read_bytes() == tests
    assert verifier.last_workspace.owner != handle.owner
    with store.database.transaction() as connection:
        assert connection.execute('SELECT verdict FROM verifications').fetchone()[0] == 'reproduced'
    with pytest.raises(ValueError, match='already recorded'):
        verifier.run_baseline()
