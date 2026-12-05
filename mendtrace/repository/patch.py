"""Export full patches from raw candidate bytes, without checkout attribute filters."""
from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

from ..tasks.spec import canonical_json, digest
from .git import RepositoryError, TreeEntry, bounded_files, check_layout, git, raw_blob_hash, unlinked_path
from .workspace import WorkspaceHandle, _cache_inventory, atomic_write, remove_owned_tree, verify_handle, write_json


@dataclass(frozen=True)
class PatchArtifact:
    path: Path
    sha256: str
    base_commit: str
    input_hash: str
    changed_paths: tuple[str, ...]


def text_bytes(data: bytes):
    if b"\0" in data:
        raise RepositoryError("binary changes are not supported")
    try:
        data.decode("utf-8")
    except UnicodeError:
        raise RepositoryError("only UTF-8 text changes are supported") from None


def candidate_files(handle):
    result = {}
    for path in bounded_files(handle.checkout, skip_git=True, reject_hardlinks=True):
        relative = path.relative_to(handle.checkout).as_posix()
        result[relative] = path
    return result


def build_patch(handle: WorkspaceHandle, allowed_paths=None) -> PatchArtifact:
    spec, record = verify_handle(handle)
    if allowed_paths is not None and set(allowed_paths) != set(spec.allowed_write_files + spec.allowed_write_dirs):
        raise RepositoryError("caller cannot replace the frozen task scope")
    baseline = {}
    for item in git(handle.cache, "ls-tree", "-r", "-z", handle.base_commit).split(b"\0"):
        if item:
            metadata, raw_path = item.split(b"\t", 1)
            raw_mode, _, raw_blob = metadata.split()
            baseline[raw_path.decode("utf-8")] = (raw_mode.decode(), raw_blob.decode())
    paths = candidate_files(handle)
    payloads, entries, changes = {}, [], []
    for name in sorted(set(paths) | set(baseline)):
        old_mode, old_blob = baseline.get(name, ("100644", None))
        path = paths.get(name)
        if path is None:
            if not spec.allows(name):
                raise RepositoryError("deleted path is outside frozen write scope")
            if old_blob is None:
                raise RepositoryError("deleted baseline blob is missing")
            text_bytes(git(handle.cache, "cat-file", "blob", old_blob))
            changes.append(name)
            continue
        data = path.read_bytes()
        mode = old_mode if os.name == "nt" else "100755" if path.stat().st_mode & 0o111 else "100644"
        blob = raw_blob_hash(data)
        entries.append(TreeEntry(name, mode, blob, len(data)))
        if blob != old_blob or mode != old_mode:
            if not spec.allows(name):
                raise RepositoryError("modified or new path is outside frozen write scope")
            text_bytes(data)
            if old_blob is not None:
                text_bytes(git(handle.cache, "cat-file", "blob", old_blob))
            changes.append(name)
        payloads[name] = data
    check_layout(entries)
    descriptor, index_path = tempfile.mkstemp(prefix="patch-index-", dir=handle.root)
    os.close(descriptor)
    os.unlink(index_path)  # Git requires a nonexistent path, not an empty index file.
    objects = Path(index_path + ".objects")
    objects.mkdir()
    # Export writes candidate blobs only to a temporary object store. A rejected
    # export must not alter the owned cache or invalidate its recorded inventory.
    env = {"GIT_INDEX_FILE": index_path, "GIT_OBJECT_DIRECTORY": str(objects),
           "GIT_ALTERNATE_OBJECT_DIRECTORIES": json.dumps((handle.cache / "objects").as_posix(), ensure_ascii=False)}
    try:
        git(handle.cache, "read-tree", "--empty", extra_env=env)
        index_lines = []
        for entry in entries:
            blob = git(handle.cache, "hash-object", "-w", "--stdin", "--no-filters",
                       data=payloads[entry.path], extra_env=env).strip()
            index_lines.append(entry.mode.encode() + b" " + blob + b"\t" + entry.path.encode("utf-8") + b"\0")
        git(handle.cache, "update-index", "-z", "--index-info", data=b"".join(index_lines), extra_env=env)
        patch = git(handle.cache, "diff", "--cached", "--no-ext-diff", "--no-textconv", "--no-renames", "--full-index",
                    handle.base_commit, "--", extra_env=env)
        # Detect concurrent candidate edits during export; never publish a mismatched artifact.
        if (set(candidate_files(handle)) != set(paths)
                or any(paths[name].read_bytes() != value for name, value in payloads.items())
                or (os.name != "nt" and any(bool(paths[entry.path].stat().st_mode & 0o111)
                                              != (entry.mode == "100755") for entry in entries))):
            raise RepositoryError("candidate changed during patch export")
        artifact_dir = handle.root / "artifacts"
        unlinked_path(artifact_dir)
        for name in ("patch.diff", "patch.json"):
            target = artifact_dir / name
            unlinked_path(target)
            if target.exists() and (target.stat().st_nlink > 1
                                    or digest(target.read_bytes()) != record.get("artifacts", {}).get(name)):
                raise RepositoryError("existing artifact is not the recorded owned output")
        path = artifact_dir / "patch.diff"
        sha = digest(patch)
        atomic_write(path, patch)
        metadata_record = {"schema_version": 1, "sha256": sha, "base_commit": handle.base_commit,
                    "input_hash": handle.input_hash, "changed_paths": changes, "bytes": len(patch)}
        write_json(artifact_dir / "patch.json", metadata_record)
        record["artifacts"] = {"patch.diff": sha, "patch.json": digest((canonical_json(metadata_record) + "\n").encode("utf-8"))}
        record["cache_inventory"] = _cache_inventory(handle.cache)
        write_json(handle.root / "owner.json", record)
        return PatchArtifact(path, sha, handle.base_commit, handle.input_hash, tuple(changes))
    finally:
        for owned in (Path(index_path), Path(index_path + ".lock")):
            owned.unlink(missing_ok=True)
        unlinked_path(objects)
        if not objects.resolve().is_relative_to(handle.root):
            raise RepositoryError("temporary object directory escaped task root")
        list(bounded_files(objects, reject_hardlinks=True))
        remove_owned_tree(objects, handle.root)
