"""Owned detached workspaces; no operation changes the source checkout."""
from __future__ import annotations

import json
import os
import shutil
import stat
import tempfile
import uuid
from dataclasses import asdict, dataclass
from pathlib import Path

from ..tasks.spec import ProfileCatalog, TaskSpec, canonical_json, digest, identifier, task_spec_from_dict
from .git import (
    RepositoryError,
    RepositorySnapshot,
    TreeEntry,
    bounded_files,
    git,
    inspect_repository,
    linked,
    raw_blob_hash,
    unlinked_path,
)


def atomic_write(path: Path, data: bytes, *, mode: int | None = None):
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(descriptor, "wb") as output:
            output.write(data)
            output.flush()
            os.fsync(output.fileno())
        if mode is not None and os.name != "nt":
            os.chmod(temporary, mode)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def write_json(path, value):
    atomic_write(path, (canonical_json(value) + "\n").encode("utf-8"))


@dataclass(frozen=True)
class WorkspaceHandle:
    manager_root: Path
    root: Path
    checkout: Path
    cache: Path
    task_id: str
    owner: str
    base_commit: str
    input_hash: str

    def to_dict(self):
        return {name: str(value) if isinstance(value, Path) else value for name, value in asdict(self).items()}


def _cache_inventory(cache):
    return {path.relative_to(cache).as_posix(): digest(path.read_bytes())
            for path in bounded_files(cache, reject_hardlinks=True)}


def remove_owned_tree(path: Path, owner_root: Path):
    """Remove only a previously admitted child; Git object files may be read-only on Windows."""
    unlinked_path(path)
    if path == owner_root or not path.resolve().is_relative_to(owner_root.resolve()):
        raise RepositoryError("owned deletion target escaped task root")
    files = list(bounded_files(path, reject_hardlinks=True))
    if os.name == "nt":
        for file in files:
            file.chmod(file.stat().st_mode | stat.S_IWUSR)
    shutil.rmtree(path)


def verify_handle(handle: WorkspaceHandle, *, active=True):
    """A supplied handle alone is not deletion authority."""
    identifier(handle.task_id)
    manager = handle.manager_root.absolute()
    unlinked_path(manager)
    expected = manager / handle.task_id
    if (manager.resolve() != manager or handle.root != expected or expected.resolve() != expected
            or handle.checkout != expected / "checkout" or handle.cache != expected / "cache.git"
            or any(linked(path) for path in [manager, expected, handle.checkout, handle.cache,
                                             expected / "owner.json", expected / "task.json", expected / "snapshot.json"])):
        raise RepositoryError("workspace ownership or path boundary mismatch")
    try:
        record = json.loads((expected / "owner.json").read_text(encoding="utf-8"))
        if (record["handle"] != handle.to_dict() or (active and record["state"] != "ACTIVE")
                or record["input_hash"] != digest((expected / "task.json").read_bytes().rstrip(b"\n"))):
            raise RepositoryError("workspace owner or frozen task hash mismatch")
        spec = task_spec_from_dict(json.loads((expected / "task.json").read_text(encoding="utf-8")))
        if spec.input_hash != handle.input_hash or spec.base_commit != handle.base_commit:
            raise RepositoryError("frozen task identity mismatch")
        if record["snapshot_hash"] != digest((expected / "snapshot.json").read_bytes()):
            raise RepositoryError("frozen repository snapshot changed")
        if active:
            # Verify trusted Git configuration/objects before invoking Git at this boundary.
            if _cache_inventory(handle.cache) != record["cache_inventory"]:
                raise RepositoryError("cache changed outside the recorded task; retain for review")
            git_file = handle.checkout / ".git"
            if linked(git_file) or not git_file.is_file():
                raise RepositoryError("workspace Git metadata replaced")
            git_directory = git_file.read_text(encoding="utf-8").strip().removeprefix("gitdir: ")
            resolved = (handle.checkout / git_directory).resolve()
            if not resolved.is_relative_to(handle.cache / "worktrees"):
                raise RepositoryError("worktree metadata escapes owned cache")
            if git(handle.checkout, "rev-parse", "HEAD").decode().strip() != handle.base_commit:
                raise RepositoryError("workspace HEAD no longer matches fixed baseline")
        return spec, record
    except (OSError, KeyError, TypeError, ValueError):
        raise RepositoryError("workspace evidence could not be verified") from None


def prepare_workspace(snapshot: RepositorySnapshot, task: TaskSpec, manager_root: Path,
                      *, profiles: ProfileCatalog) -> WorkspaceHandle:
    profiles.admits(task)
    if task.base_commit != snapshot.base_commit or task.repository_id != snapshot.repository_id:
        raise RepositoryError("task does not match inspected repository baseline")
    # Reinspect to reject changed source metadata/layout between admission and import.
    current = inspect_repository(snapshot.source, snapshot.base_commit, ignore_dirty=snapshot.dirty)
    if current != snapshot:
        raise RepositoryError("source inspection changed before import")
    return _import_snapshot(snapshot, task, manager_root, profiles)


def prepare_frozen_workspace(handle, manager_root, *, profiles):
    """Fresh baseline from verified owned Git objects, never the current source tree."""
    spec, _ = verify_handle(handle)
    profiles.admits(spec)
    snapshot = json.loads((handle.root / 'snapshot.json').read_text(encoding='utf-8'))
    frozen = RepositorySnapshot(handle.cache, handle.cache, spec.repository_id, spec.base_commit,
                                 tuple(TreeEntry(**entry) for entry in snapshot['tree']), False, digest(b''))
    return _import_snapshot(frozen, spec, manager_root, profiles)


def _import_snapshot(snapshot, task, manager_root, profiles):
    manager = Path(manager_root).absolute()
    unlinked_path(manager)
    source_roots = [snapshot.source, snapshot.common_dir]
    if snapshot.common_dir.name == ".git":
        source_roots.append(snapshot.common_dir.parent)
    if (manager.resolve() != manager or linked(manager)
            or any(manager == source or manager.is_relative_to(source) for source in source_roots)):
        raise RepositoryError("managed area must be outside the source repository")
    manager.mkdir(parents=True, exist_ok=True)
    root = manager / task.task_id
    root.mkdir()  # Exclusive reservation: never reuse or overwrite a prior task.
    owner = uuid.uuid4().hex
    handle = WorkspaceHandle(manager, root, root / "checkout", root / "cache.git", task.task_id,
                             owner, task.base_commit, task.input_hash)
    record = {"schema_version": 1, "state": "PREPARING", "handle": handle.to_dict(), "input_hash": task.input_hash,
              "dirty_ignored": snapshot.dirty, "dirty_hash": snapshot.dirty_hash, "issue_hash": task.issue_hash}
    write_json(root / "owner.json", record)
    write_json(root / "task.json", task.to_dict())
    write_json(root / "snapshot.json", {"repository_id": snapshot.repository_id, "base_commit": snapshot.base_commit,
                                      "tree": [asdict(entry) for entry in snapshot.tree]})
    record["snapshot_hash"] = digest((root / "snapshot.json").read_bytes())
    record["profile_catalog_hash"] = digest(canonical_json({"execution": sorted(profiles.execution),
                                                           "verification": sorted(profiles.verification)}).encode("utf-8"))
    try:
        template = root / "empty-template"
        template.mkdir()
        git(None, "clone", "--bare", "--no-hardlinks", f"--template={template}", "--", str(snapshot.source), str(handle.cache))
        # Imported cache configuration is app-owned; no source hooks/config are copied.
        git(handle.cache, "worktree", "add", "--detach", "--no-checkout", str(handle.checkout), task.base_commit)
        git(handle.checkout, "read-tree", task.base_commit)
        for entry in snapshot.tree:
            data = git(handle.cache, "cat-file", "blob", entry.blob)
            if len(data) != entry.size:
                raise RepositoryError("blob changed during import")
            target = handle.checkout / entry.path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)  # No smudge filters, hooks or attributes are executed.
            if os.name != "nt":
                target.chmod(0o755 if entry.mode == "100755" else 0o644)
        record.update(state="ACTIVE", cache_inventory=_cache_inventory(handle.cache))
        write_json(root / "owner.json", record)
        verify_handle(handle)
        return handle
    except BaseException:
        record["state"] = "PREPARATION_FAILED"
        write_json(root / "owner.json", record)
        raise  # Keep all failed preparation evidence; never blindly remove it.


def load_workspace(manager_root: Path, task_id: str, *, active=True) -> WorkspaceHandle:
    identifier(task_id)
    root = Path(manager_root).absolute() / task_id
    unlinked_path(root)
    unlinked_path(root / "owner.json")
    try:
        record = json.loads((root / "owner.json").read_text(encoding="utf-8"))
        fields = dict(record["handle"])
        for name in ("manager_root", "root", "checkout", "cache"):
            fields[name] = Path(fields[name])
        handle = WorkspaceHandle(**fields)
        if handle.root != root:
            raise RepositoryError("requested task root does not match recorded owner")
        verify_handle(handle, active=active)
        return handle
    except (OSError, KeyError, TypeError, ValueError):
        raise RepositoryError("cannot load an owned active task workspace") from None


def cleanup_workspace(handle: WorkspaceHandle, *, keep_artifacts=True):
    _, record = verify_handle(handle)
    # Raw bytes include ignored files too: Git status can conceal data via .gitignore/attributes.
    snapshot = json.loads((handle.root / "snapshot.json").read_text(encoding="utf-8"))
    baseline = {entry["path"]: entry for entry in snapshot["tree"]}
    files = {path.relative_to(handle.checkout).as_posix(): path
             for path in bounded_files(handle.checkout, skip_git=True, reject_hardlinks=True)}
    if set(files) != set(baseline) or any(raw_blob_hash(path.read_bytes()) != baseline[name]["blob"]
                                        or (os.name != "nt" and bool(path.stat().st_mode & 0o111)
                                            != (baseline[name]["mode"] == "100755")) for name, path in files.items()):
        raise RepositoryError("dirty candidate retained; cleanup never forces deletion")
    roots = git(handle.cache, "worktree", "list", "--porcelain").decode("utf-8")
    if roots.count("worktree ") != 2:
        raise RepositoryError("unexpected additional worktree; cleanup refused")
    # All resolved absolute targets were checked by verify_handle; inventory rejects links.
    if not handle.cache.resolve().is_relative_to(handle.root) or not handle.checkout.resolve().is_relative_to(handle.root):
        raise RepositoryError("cleanup target escaped task root")
    artifacts = handle.root / "artifacts"
    owned_artifacts = []
    if not keep_artifacts:
        unlinked_path(artifacts)
        for name, expected in record.get("artifacts", {}).items():
            target = artifacts / name
            if (name not in {"patch.diff", "patch.json"} or target.resolve().parent != artifacts
                    or linked(target) or target.stat().st_nlink > 1 or digest(target.read_bytes()) != expected):
                raise RepositoryError("artifact ownership changed; retained")
            owned_artifacts.append(target)
    # All destructive preconditions above precede the first removal. Partial failures stay explicit.
    record["state"] = "CLEANUP_STARTED"
    write_json(handle.root / "owner.json", record)
    try:
        git(handle.cache, "worktree", "remove", str(handle.checkout))
        unlinked_path(handle.cache)
        list(bounded_files(handle.cache, reject_hardlinks=True))
        if not handle.cache.resolve().is_relative_to(handle.root):
            raise RepositoryError("cleanup cache escaped task root")
        remove_owned_tree(handle.cache, handle.root)
        for target in owned_artifacts:
            if linked(target) or digest(target.read_bytes()) != record["artifacts"][target.name]:
                raise RepositoryError("artifact changed during cleanup; retained")
            target.unlink()
        record["state"] = "CLEANED"
        write_json(handle.root / "owner.json", record)
    except BaseException:
        record["state"] = "CLEANUP_FAILED"
        write_json(handle.root / "owner.json", record)
        raise
