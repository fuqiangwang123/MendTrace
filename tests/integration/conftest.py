"""Small real-Git fixtures for task ownership and command-line lifecycle tests."""
import pytest

from mendtrace.repository.git import git, inspect_repository
from mendtrace.repository.workspace import prepare_workspace
from mendtrace.tasks.spec import ProfileCatalog, TaskSpec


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
