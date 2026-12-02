"""Small real-Git fixtures for task ownership and command-line lifecycle tests."""
import pytest

from mendtrace.repository.git import git, inspect_repository
from mendtrace.repository.workspace import prepare_workspace
from mendtrace.storage.database import Database
from mendtrace.tasks.spec import ProfileCatalog, TaskSpec
from mendtrace.tasks.store import TaskStore


@pytest.fixture
def owned_workspace(tmp_path):
    source = tmp_path / "source"
    git(None, "init", str(source))
    (source / "src").mkdir()
    (source / "src/app.py").write_bytes(b"value = 1\n")
    git(source, "add", ".")
    git(source, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-m", "baseline")
    sha = git(source, "rev-parse", "HEAD").decode().strip()
    snapshot = inspect_repository(source, sha)
    spec = TaskSpec("owned", "local_issue", "fixture", snapshot.repository_id, sha, (), ("src",), (), "exec", "verify")
    handle = prepare_workspace(snapshot, spec, tmp_path / "managed", profiles=ProfileCatalog(["exec"], ["verify"]))
    return source, spec, handle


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
    spec = TaskSpec('repair', 'local_issue', 'repair add', snapshot.repository_id, sha, ('src/app.py', 'src/new.py'), (), ('tests',), 'exec', 'verify')
    handle = prepare_workspace(snapshot, spec, tmp_path / 'managed', profiles=ProfileCatalog(['exec'], ['verify']))
    store = TaskStore(Database(tmp_path / 'facts.sqlite'))
    store.create(spec)
    store.transition(spec.task_id, 0, 'preparing')
    store.transition(spec.task_id, 1, 'ready')
    lease = store.acquire_lease(spec.task_id, 'owner', ttl=300)
    store.transition(spec.task_id, 2, 'running', lease=lease)
    return source, spec, handle, store, lease, tests
