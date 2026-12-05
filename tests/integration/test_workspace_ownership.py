"""Ownership preflight must complete before any deletion or use of owned Git state."""
import json

import pytest

from mendtrace.repository.git import RepositoryError
from mendtrace.repository.patch import build_patch
from mendtrace.repository.workspace import cleanup_workspace, load_workspace, verify_handle


@pytest.mark.parametrize("file", ["cache.git/config", "task.json", "snapshot.json"])
def test_changed_control_plane_evidence_refused_before_execution(owned_workspace, file):
    _, _, handle = owned_workspace
    target = handle.root / file
    target.write_bytes(target.read_bytes() + b"tampered")
    with pytest.raises(RepositoryError):
        verify_handle(handle)
    with pytest.raises(RepositoryError):
        build_patch(handle)
    with pytest.raises(RepositoryError):
        cleanup_workspace(handle)
    assert handle.checkout.exists() and target.read_bytes().endswith(b"tampered")


def test_artifact_preflight_failure_preserves_checkout_and_cache(owned_workspace):
    _, _, handle = owned_workspace
    artifact = build_patch(handle)
    artifact.path.write_bytes(b"user changed artifact")
    with pytest.raises(RepositoryError, match="artifact"):
        cleanup_workspace(handle, keep_artifacts=False)
    assert handle.checkout.exists() and handle.cache.exists()
    assert artifact.path.read_bytes() == b"user changed artifact"
    assert verify_handle(handle)[1]["state"] == "ACTIVE"


def test_cleanup_refuses_ignored_user_files(owned_workspace):
    _, _, handle = owned_workspace
    # An untracked .gitignore can conceal other files from ordinary status.
    (handle.checkout / ".gitignore").write_bytes(b"notes.txt\n.gitignore\n")
    notes = handle.checkout / "notes.txt"
    notes.write_bytes(b"user notes")
    with pytest.raises(RepositoryError, match="dirty"):
        cleanup_workspace(handle)
    assert notes.read_bytes() == b"user notes"


def test_failed_cleanup_records_partial_state_and_never_replays(owned_workspace, monkeypatch):
    from mendtrace.repository import workspace

    _, _, handle = owned_workspace
    monkeypatch.setattr(workspace.shutil, "rmtree", lambda path: (_ for _ in ()).throw(OSError("simulated failure")))
    with pytest.raises(OSError):
        cleanup_workspace(handle)
    record = json.loads((handle.root / "owner.json").read_text(encoding="utf-8"))
    assert record["state"] == "CLEANUP_FAILED" and handle.cache.exists()
    with pytest.raises(RepositoryError):
        cleanup_workspace(handle)
    assert load_workspace(handle.manager_root, handle.task_id, active=False) == handle


def test_explicit_artifact_removal_retains_frozen_audit(owned_workspace):
    _, _, handle = owned_workspace
    artifact = build_patch(handle)
    cleanup_workspace(handle, keep_artifacts=False)
    assert not artifact.path.exists() and not handle.checkout.exists() and not handle.cache.exists()
    assert (handle.root / "owner.json").is_file() and (handle.root / "task.json").is_file()


def test_linked_source_cannot_put_manager_in_original_git_or_worktree(owned_workspace, tmp_path):
    from dataclasses import replace

    from mendtrace.repository.git import git, inspect_repository
    from mendtrace.repository.workspace import prepare_workspace
    from mendtrace.tasks.spec import ProfileCatalog

    source, spec, _ = owned_workspace
    linked = tmp_path / "linked-source"
    git(source, "worktree", "add", "--detach", str(linked), spec.base_commit)
    snapshot = inspect_repository(linked, spec.base_commit)
    for target in (source / "managed", source / ".git/managed"):
        with pytest.raises(RepositoryError, match="outside"):
            prepare_workspace(snapshot, replace(spec, task_id="refused"), target,
                              profiles=ProfileCatalog(["exec"], ["verify"]))
        assert not target.exists()
