"""Real local Git repositories, actual patch application, guarded edits and ownership failures."""
import json
import os
from dataclasses import replace

import pytest

from mendtrace.repository.editing import TextChange, apply_changes, revert_changes
from mendtrace.repository.git import RepositoryError, git, inspect_repository
from mendtrace.repository.patch import build_patch
from mendtrace.repository.workspace import cleanup_workspace, load_workspace, prepare_workspace
from mendtrace.tasks.spec import ProfileCatalog, TaskSpec, digest

PROFILES = ProfileCatalog(["exec-v1"], ["verify-v1"])


def commit(repo, message):
    git(repo, "add", "--all")
    git(repo, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-m", message)
    return git(repo, "rev-parse", "HEAD").decode().strip()


@pytest.fixture
def repo(tmp_path):
    source = tmp_path / "source"
    git(None, "init", str(source))
    (source / "src").mkdir()
    (source / "src/a.py").write_bytes(b"answer = 1\n")
    (source / "src/crlf.txt").write_bytes(b"first\r\nsecond\r\n")
    (source / "src/delete.py").write_bytes(b"remove_me = True\n")
    (source / "README.md").write_bytes(b"protected by scope\n")
    first = commit(source, "first")
    (source / "src/a.py").write_bytes(b"answer = 2\n")
    second = commit(source, "second")
    return source, first, second


def task(snapshot, task_id="task-1"):
    return TaskSpec(task_id, "local_issue", "fixture issue", snapshot.repository_id, snapshot.base_commit,
                    (), ("src",), ("tests",), "exec-v1", "verify-v1")


def workspace(repo, tmp_path, *, task_id="task-1", base=None, ignore_dirty=False):
    source, first, _ = repo
    snapshot = inspect_repository(source, base or first, ignore_dirty=ignore_dirty)
    return prepare_workspace(snapshot, task(snapshot, task_id), tmp_path / "managed", profiles=PROFILES)


def test_two_commits_and_workspaces_are_independent_and_no_hardlinks(repo, tmp_path):
    source, first, second = repo
    one = workspace(repo, tmp_path, task_id="one", base=first)
    two = workspace(repo, tmp_path, task_id="two", base=second)
    assert (one.checkout / "src/a.py").read_bytes() == b"answer = 1\n"
    assert (two.checkout / "src/a.py").read_bytes() == b"answer = 2\n"
    assert git(one.checkout, "rev-parse", "HEAD").decode().strip() == first
    assert git(two.checkout, "rev-parse", "HEAD").decode().strip() == second
    assert git(one.checkout, "rev-parse", "--abbrev-ref", "HEAD").strip() == b"HEAD"
    original_object = source / ".git/objects" / first[:2] / first[2:]
    imported_object = one.cache / "objects" / first[:2] / first[2:]
    assert not os.path.samefile(original_object, imported_object)
    assert json.loads((one.root / "snapshot.json").read_text(encoding="utf-8"))["repository_id"] == inspect_repository(source, first).repository_id
    assert load_workspace(one.manager_root, one.task_id) == one


def test_source_dirty_defaults_to_reject_and_explicit_ignore_preserves_bytes_and_index(repo, tmp_path):
    source, first, second = repo
    path = source / "src/a.py"
    path.write_bytes(b"user draft\r\n")
    (source / "notes.txt").write_bytes(b"private untracked notes")
    before_index = (source / ".git/index").read_bytes()
    with pytest.raises(RepositoryError, match="dirty"):
        inspect_repository(source, first)
    handle = workspace(repo, tmp_path, ignore_dirty=True)
    assert path.read_bytes() == b"user draft\r\n"
    assert (source / "notes.txt").read_bytes() == b"private untracked notes"
    assert (source / ".git/index").read_bytes() == before_index
    assert git(source, "rev-parse", "HEAD").decode().strip() == second
    assert (handle.checkout / "src/a.py").read_bytes() == b"answer = 1\n"
    assert not (handle.checkout / "notes.txt").exists()


def test_patch_with_new_modified_deleted_and_crlf_files_applies_to_same_baseline(repo, tmp_path):
    handle = workspace(repo, tmp_path)
    (handle.checkout / "src/a.py").write_bytes(b"answer = 42\n")
    (handle.checkout / "src/new.py").write_bytes(b"new_file = True\n")
    (handle.checkout / "src/delete.py").unlink()
    (handle.checkout / "src/crlf.txt").write_bytes(b"first\r\nchanged\r\n")
    artifact = build_patch(handle)
    assert artifact.sha256 == digest(artifact.path.read_bytes())
    assert set(artifact.changed_paths) == {"src/a.py", "src/new.py", "src/delete.py", "src/crlf.txt"}
    verification = tmp_path / "verify"
    git(None, "clone", "--no-hardlinks", str(handle.cache), str(verification))
    git(verification, "checkout", "--detach", handle.base_commit)
    git(verification, "apply", "--check", "--index", str(artifact.path))
    git(verification, "apply", "--index", str(artifact.path))
    for name in ("src/a.py", "src/new.py", "src/crlf.txt"):
        assert (verification / name).read_bytes() == (handle.checkout / name).read_bytes()
    assert not (verification / "src/delete.py").exists()
    assert artifact.base_commit == handle.base_commit


@pytest.mark.parametrize("name,data", [("README.md", b"outside scope"), ("notes.txt", b"outside scope"),
                                        ("src/binary.dat", b"\x00binary"), ("src/bad.txt", b"\xff"),
                                        ("src/.env", b"not admitted")])
def test_patch_rejects_scope_and_binary_changes(repo, tmp_path, name, data):
    handle = workspace(repo, tmp_path)
    (handle.checkout / name).write_bytes(data)
    with pytest.raises(RepositoryError):
        build_patch(handle)
    assert not (handle.root / "artifacts/patch.diff").exists()


def test_clean_filter_and_checkout_hook_are_never_run_on_source_or_import(repo, tmp_path):
    source, _, _ = repo
    (source / ".gitattributes").write_text("src/a.py filter=canary\n", encoding="utf-8")
    base = commit(source, "attributes")
    marker = tmp_path / "SHOULD_NOT_EXIST"
    # The configured commands need not be portable: neither command may even be launched.
    git(source, "config", "filter.canary.clean", f'echo CALLED > "{marker}"')
    git(source, "config", "filter.canary.smudge", f'echo CALLED > "{marker}"')
    hook = source / ".git/hooks/post-checkout"
    hook.write_text(f'#!/bin/sh\necho CALLED > "{marker.as_posix()}"\n', encoding="utf-8")
    hook.chmod(0o755)
    (source / "src/a.py").write_bytes(b"dirty draft\n")
    handle = workspace(repo, tmp_path, base=base, ignore_dirty=True)
    assert not marker.exists()
    assert (handle.checkout / "src/a.py").read_bytes() == b"answer = 2\n"
    build_patch(handle)
    assert not marker.exists()


@pytest.mark.parametrize("kind", ["symlink", "submodule", "case-conflict"])
def test_unsafe_committed_layout_rejected_before_checkout(repo, kind):
    source, _, second = repo
    blob = git(source, "hash-object", "-w", "--stdin", data=b"target").decode().strip()
    mode = "160000" if kind == "submodule" else "120000" if kind == "symlink" else "100644"
    name = "src/A.py" if kind == "case-conflict" else "linked"
    git(source, "update-index", "--add", "--cacheinfo", f"{mode},{second if kind == 'submodule' else blob},{name}")
    git(source, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-m", "layout")
    base = git(source, "rev-parse", "HEAD").decode().strip()
    with pytest.raises(RepositoryError):
        inspect_repository(source, base, ignore_dirty=True)


def test_ownership_tampering_and_dirty_cleanup_never_delete_unknown_data(repo, tmp_path):
    handle = workspace(repo, tmp_path)
    outside = tmp_path / "outside"
    outside.mkdir()
    marker = outside / "keep.txt"
    marker.write_bytes(b"keep")
    with pytest.raises(RepositoryError):
        cleanup_workspace(replace(handle, root=outside))
    assert marker.read_bytes() == b"keep"
    (handle.checkout / "src/a.py").write_bytes(b"candidate")
    with pytest.raises(RepositoryError, match="dirty"):
        cleanup_workspace(handle)
    assert (handle.checkout / "src/a.py").read_bytes() == b"candidate"
    owner = handle.root / "owner.json"
    value = json.loads(owner.read_text(encoding="utf-8"))
    value["handle"]["owner"] = "different"
    owner.write_text(json.dumps(value), encoding="utf-8")
    with pytest.raises(RepositoryError):
        build_patch(handle)
    assert handle.checkout.exists()


def test_clean_cleanup_retains_exported_artifact_and_audit(repo, tmp_path):
    handle = workspace(repo, tmp_path)
    artifact = build_patch(handle)
    assert artifact.changed_paths == ()
    cleanup_workspace(handle)
    assert not handle.checkout.exists() and not handle.cache.exists()
    assert artifact.path.exists()
    assert json.loads((handle.root / "owner.json").read_text(encoding="utf-8"))["state"] == "CLEANED"


def test_hash_preflight_crlf_owned_undo_and_user_conflict(repo, tmp_path):
    handle = workspace(repo, tmp_path)
    path = handle.checkout / "src/crlf.txt"
    before = path.read_bytes()
    with pytest.raises(RepositoryError):
        apply_changes(handle, [TextChange("src/crlf.txt", digest(before), "first", "changed"),
                               TextChange("src/a.py", "0" * 64, None, "bad")])
    assert path.read_bytes() == before
    token = apply_changes(handle, [TextChange("src/crlf.txt", digest(before), "first", "changed"),
                                   TextChange("src/new.py", None, None, "created\n")])
    assert path.read_bytes() == b"changed\r\nsecond\r\n"
    path.write_bytes(b"user draft")
    with pytest.raises(RepositoryError):
        revert_changes(handle, token)
    assert path.read_bytes() == b"user draft" and (handle.checkout / "src/new.py").exists()
    path.write_bytes(b"changed\r\nsecond\r\n")
    revert_changes(handle, token)
    assert path.read_bytes() == before and not (handle.checkout / "src/new.py").exists()
    with pytest.raises(RepositoryError):
        revert_changes(handle, token)


@pytest.mark.parametrize("data", [b"a\r\nb\n", b"a\0b", b"\xff"])
def test_edit_rejects_mixed_eol_and_binary_before_any_write(repo, tmp_path, data):
    handle = workspace(repo, tmp_path)
    path = handle.checkout / "src/crlf.txt"
    path.write_bytes(data)
    with pytest.raises(RepositoryError):
        apply_changes(handle, [TextChange("src/crlf.txt", digest(data), None, "replacement")])
    assert path.read_bytes() == data


def test_managed_area_cannot_be_inside_source_and_task_id_cannot_be_reused(repo, tmp_path):
    source, first, _ = repo
    snapshot = inspect_repository(source, first)
    with pytest.raises(RepositoryError):
        prepare_workspace(snapshot, task(snapshot), source / "managed", profiles=PROFILES)
    handle = workspace(repo, tmp_path)
    with pytest.raises(FileExistsError):
        workspace(repo, tmp_path)
    assert handle.checkout.exists()


def test_text_patch_remains_applicable_when_target_attributes_mark_text_as_binary(repo, tmp_path):
    source, _, _ = repo
    (source / ".gitattributes").write_bytes(b"*.py -diff\n")
    base = commit(source, "binary display attribute")
    handle = workspace(repo, tmp_path, base=base)
    (handle.checkout / "src/a.py").write_bytes(b"answer = 99\n")
    artifact = build_patch(handle)
    assert b"Binary files" not in artifact.path.read_bytes()
    verification = tmp_path / "verify"
    git(None, "clone", "--no-hardlinks", str(handle.cache), str(verification))
    git(verification, "checkout", "--detach", base)
    git(verification, "apply", "--check", "--index", str(artifact.path))
    git(verification, "apply", "--index", str(artifact.path))
    assert (verification / "src/a.py").read_bytes() == b"answer = 99\n"
