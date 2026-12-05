"""F002.2 read-only admission, using actual local Git object/index data."""
import os
import stat
from pathlib import Path
from types import SimpleNamespace

import pytest

from mendtrace.repository.git import RepositoryError, bounded_files, git, inspect_repository, linked


def repository(tmp_path):
    source = tmp_path / "source"
    git(None, "init", str(source))
    (source / "a.py").write_bytes(b"value = 1\n")
    git(source, "add", "a.py")
    git(source, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-m", "baseline")
    sha = git(source, "rev-parse", "HEAD").decode().strip()
    return source, sha


def test_repository_id_uses_common_git_directory_across_linked_worktrees(tmp_path):
    source, sha = repository(tmp_path)
    before = inspect_repository(source, sha)
    other = tmp_path / "linked-worktree"
    git(source, "worktree", "add", "--detach", str(other), sha)
    linked_snapshot = inspect_repository(other, sha)
    assert linked_snapshot.repository_id == before.repository_id
    assert linked_snapshot.common_dir == before.common_dir
    assert linked_snapshot.source != before.source
    assert git(source, "rev-parse", "HEAD").decode().strip() == sha


@pytest.mark.parametrize("key,value", [("remote.origin.partialclonefilter", "blob:none"),
                                       ("remote.origin.promisor", "true")])
def test_missing_commit_and_partial_clone_rejected(tmp_path, key, value):
    source, sha = repository(tmp_path)
    with pytest.raises(RepositoryError):
        inspect_repository(source, "0" * 40)
    git(source, "config", key, value)
    with pytest.raises(RepositoryError, match="partial"):
        inspect_repository(source, sha)


def test_staged_user_change_preserves_index_and_working_bytes(tmp_path):
    source, sha = repository(tmp_path)
    (source / "a.py").write_bytes(b"staged draft\n")
    git(source, "add", "a.py")
    before = (source / ".git/index").read_bytes()
    with pytest.raises(RepositoryError, match="dirty"):
        inspect_repository(source, sha)
    assert inspect_repository(source, sha, ignore_dirty=True).dirty
    assert (source / ".git/index").read_bytes() == before
    assert (source / "a.py").read_bytes() == b"staged draft\n"


def test_windows_reparse_flag_is_checked_without_python312_api(monkeypatch):
    monkeypatch.setattr(Path, "lstat", lambda self: SimpleNamespace(st_mode=stat.S_IFDIR, st_file_attributes=0x400))
    assert linked(Path("junction"))


def test_linked_root_is_rejected_before_walk(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    link = tmp_path / "linked"
    if os.name == "nt":
        import subprocess
        result = subprocess.run(["cmd.exe", "/c", "mklink", "/J", str(link), str(source)], capture_output=True,
                                creationflags=subprocess.CREATE_NO_WINDOW, check=False)
        assert result.returncode == 0, "temporary junction creation failed"
    else:
        link.symlink_to(source, target_is_directory=True)
    with pytest.raises(RepositoryError, match="linked"):
        list(bounded_files(link))
    assert source.is_dir()
