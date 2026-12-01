"""Actual file conflicts, owned undo and retry after rejected patch export."""
import json
import os

import pytest

from mendtrace.repository.editing import TextChange, apply_changes, revert_changes
from mendtrace.repository.git import RepositoryError
from mendtrace.repository.patch import build_patch
from mendtrace.repository.workspace import verify_handle
from mendtrace.tasks.spec import digest


def test_export_detects_concurrent_edit_and_can_retry_without_cache_tampering(owned_workspace, monkeypatch):
    from mendtrace.repository import patch

    _, _, handle = owned_workspace
    target = handle.checkout / "src/app.py"
    target.write_bytes(b"value = 2\n")
    real_git = patch.git

    def race(repo, *args, **kwargs):
        result = real_git(repo, *args, **kwargs)
        if args[0] == "diff":
            target.write_bytes(b"user changed during export\n")
        return result

    with monkeypatch.context() as context:
        context.setattr(patch, "git", race)
        with pytest.raises(RepositoryError, match="changed during"):
            build_patch(handle)
    assert target.read_bytes() == b"user changed during export\n"
    assert not (handle.root / "artifacts/patch.diff").exists()
    assert verify_handle(handle)[1]["state"] == "ACTIVE"
    assert build_patch(handle).changed_paths == ("src/app.py",)


def test_partial_edit_preserves_conflict_and_only_undoes_proven_owned_subset(owned_workspace, monkeypatch):
    from mendtrace.repository import editing

    _, _, handle = owned_workspace
    first = handle.checkout / "src/app.py"
    second = handle.checkout / "src/other.py"
    second.write_bytes(b"second before\n")
    real_write = editing.atomic_write

    def race(path, data, **kwargs):
        real_write(path, data, **kwargs)
        if path == first:
            second.write_bytes(b"user changed second\n")

    with monkeypatch.context() as context:
        context.setattr(editing, "atomic_write", race)
        with pytest.raises(RepositoryError, match="concurrent"):
            apply_changes(handle, [TextChange("src/app.py", digest(first.read_bytes()), "1", "2"),
                                   TextChange("src/other.py", digest(second.read_bytes()), None, "overwritten")])
    owner = verify_handle(handle)[1]
    token = owner["edit_tokens"][-1]
    journal = json.loads((handle.root / "edits" / token / "journal.json").read_text(encoding="utf-8"))
    assert journal["state"] == "PARTIAL_OR_FAILED"
    assert first.read_bytes() == b"value = 2\n" and second.read_bytes() == b"user changed second\n"
    revert_changes(handle, token)
    assert first.read_bytes() == b"value = 1\n" and second.read_bytes() == b"user changed second\n"


def test_tampered_undo_journal_cannot_turn_user_content_into_owned_write(owned_workspace):
    _, _, handle = owned_workspace
    target = handle.checkout / "src/app.py"
    token = apply_changes(handle, [TextChange("src/app.py", digest(target.read_bytes()), "1", "2")])
    target.write_bytes(b"user content\n")
    path = handle.root / "edits" / token / "journal.json"
    journal = json.loads(path.read_text(encoding="utf-8"))
    journal["files"][0]["after"] = digest(target.read_bytes())
    path.write_text(json.dumps(journal), encoding="utf-8")
    with pytest.raises(RepositoryError, match="integrity"):
        revert_changes(handle, token)
    assert target.read_bytes() == b"user content\n"


def test_hardlinked_candidate_cannot_read_or_overwrite_external_file(owned_workspace, tmp_path):
    _, _, handle = owned_workspace
    external = tmp_path / "external.txt"
    external.write_bytes(b"external bytes\n")
    os.link(external, handle.checkout / "src/linked.txt")
    with pytest.raises(RepositoryError):
        build_patch(handle)
    with pytest.raises(RepositoryError):
        apply_changes(handle, [TextChange("src/linked.txt", digest(external.read_bytes()), None, "bad")])
    assert external.read_bytes() == b"external bytes\n"


@pytest.mark.skipif(os.name == "nt", reason="Windows does not expose executable POSIX modes")
def test_atomic_edit_and_undo_preserve_executable_mode_and_mode_conflicts(owned_workspace):
    _, _, handle = owned_workspace
    target = handle.checkout / "src/app.py"
    target.chmod(0o755)
    token = apply_changes(handle, [TextChange("src/app.py", digest(target.read_bytes()), "1", "2")])
    assert target.stat().st_mode & 0o777 == 0o755
    target.chmod(0o644)
    with pytest.raises(RepositoryError):
        revert_changes(handle, token)
    target.chmod(0o755)
    revert_changes(handle, token)
    assert target.read_bytes() == b"value = 1\n" and target.stat().st_mode & 0o777 == 0o755


def test_export_does_not_overwrite_user_changed_previous_artifact(owned_workspace):
    _, _, handle = owned_workspace
    artifact = build_patch(handle)
    artifact.path.write_bytes(b"user evidence\n")
    with pytest.raises(RepositoryError, match="artifact"):
        build_patch(handle)
    assert artifact.path.read_bytes() == b"user evidence\n"
