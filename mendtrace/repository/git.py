"""Read-only source inspection and narrowly configured Git commands."""
from __future__ import annotations

import hashlib
import os
import stat
import subprocess
from dataclasses import dataclass
from pathlib import Path

from ..tasks.spec import COMMIT, digest, intrinsic_protected, relative_path

MAX_FILES = 10_000
MAX_TREE_BYTES = 128 * 1024 * 1024
MAX_OBJECT_BYTES = 256 * 1024 * 1024


class RepositoryError(ValueError):
    """Repository admission failed; raw Git stderr is not exposed."""


def git_environment(extra=None):
    env = {key: value for key, value in os.environ.items()
           if key.upper() in {"PATH", "SYSTEMROOT", "WINDIR", "COMSPEC", "TEMP", "TMP", "PATHEXT"}}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull,
               GIT_TERMINAL_PROMPT="0", GIT_OPTIONAL_LOCKS="0", GIT_ATTR_NOSYSTEM="1",
               GIT_NO_REPLACE_OBJECTS="1", GIT_GRAFT_FILE=os.devnull, GIT_NO_LAZY_FETCH="1", LC_ALL="C")
    if extra:
        env.update(extra)
    return env


def git(repo: Path | None, *arguments: str, data: bytes | None = None, extra_env=None) -> bytes:
    command = ["git", "--no-replace-objects", "-c", f"core.hooksPath={os.devnull}",
               "-c", f"core.attributesFile={os.devnull}", "-c", "core.fsmonitor=false", "-c", "core.autocrlf=false",
               "-c", "protocol.allow=never", "-c", "protocol.file.allow=always"]
    if repo is not None:
        command += ["-C", str(repo)]
    try:
        result = subprocess.run([*command, *arguments], input=data, env=git_environment(extra_env),
                                capture_output=True, timeout=60, check=False)
    except (OSError, subprocess.TimeoutExpired):
        raise RepositoryError("Git command unavailable or timed out") from None
    if result.returncode:
        raise RepositoryError("Git command failed; source and task evidence retained")
    return result.stdout


def linked(path: Path) -> bool:
    # is_junction only exists since Python 3.12; reparse points cover 3.10/3.11 too.
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info, "st_file_attributes", 0) & 0x400)


def unlinked_path(path: Path):
    absolute = path.absolute()
    if absolute.resolve() != absolute or any(linked(part) for part in (absolute, *absolute.parents)):
        raise RepositoryError("linked or noncanonical filesystem path")


def bounded_files(root: Path, *, skip_git=False, reject_hardlinks=False):
    """Yield regular files only; reject links/junctions before following them."""
    count, total = 0, 0
    unlinked_path(root)
    if not root.is_dir():
        raise RepositoryError("expected an existing regular directory")
    for directory, dirs, files in os.walk(root, followlinks=False):
        for name in [*dirs, *files]:
            path = Path(directory) / name
            if linked(path):
                raise RepositoryError("linked filesystem entries are not supported")
        if skip_git and Path(directory) == root:
            dirs[:] = [name for name in dirs if name != ".git"]
            files = [name for name in files if name != ".git"]
        for name in files:
            path = Path(directory) / name
            if not path.is_file() or (reject_hardlinks and path.stat().st_nlink > 1):
                raise RepositoryError("nonregular filesystem entry")
            count += 1
            total += path.stat().st_size
            if count > MAX_FILES or total > MAX_OBJECT_BYTES:
                raise RepositoryError("local repository resource admission limit exceeded")
            yield path


@dataclass(frozen=True)
class TreeEntry:
    path: str
    mode: str
    blob: str
    size: int


@dataclass(frozen=True)
class RepositorySnapshot:
    source: Path
    common_dir: Path
    repository_id: str
    base_commit: str
    tree: tuple[TreeEntry, ...]
    dirty: bool
    dirty_hash: str


def check_layout(entries):
    spellings: dict[str, str] = {}
    total = 0
    for entry in entries:
        relative_path(entry.path)
        if intrinsic_protected(entry.path) or entry.mode not in {"100644", "100755"}:
            raise RepositoryError("protected file, symlink or submodule in committed layout")
        for index in range(1, len(entry.path.split("/")) + 1):
            prefix = "/".join(entry.path.split("/")[:index])
            key = prefix.casefold()
            if key in spellings and spellings[key] != prefix:
                raise RepositoryError("case-conflicting repository layout")
            spellings[key] = prefix
        total += entry.size
    if len(entries) > MAX_FILES or total > MAX_TREE_BYTES:
        raise RepositoryError("committed tree exceeds admission limits")


def raw_blob_hash(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()


def source_dirty_facts(source):
    """Do not run source `status`: refreshing an index can execute clean filters."""
    facts = []
    index = {}
    for record in git(source, "ls-files", "--stage", "-z").split(b"\0"):
        if not record:
            continue
        metadata, raw_path = record.split(b"\t", 1)
        mode, blob, stage = metadata.split()
        path = raw_path.decode("utf-8")
        relative_path(path)
        index[path] = (mode, blob)
        target = source / path
        if (stage != b"0" or linked(target) or not target.is_file()
                or target.resolve() != target.absolute() or target.stat().st_size > MAX_TREE_BYTES):
            facts.append([path, "nonregular-or-unmerged"])
            continue
        actual = raw_blob_hash(target.read_bytes())
        if actual.encode() != blob:
            facts.append([path, actual])
        if os.name != "nt" and bool(target.stat().st_mode & 0o111) != (mode == b"100755"):
            facts.append([path, "mode-changed"])
    head = {}
    for record in git(source, "ls-tree", "-r", "-z", "HEAD").split(b"\0"):
        if record:
            metadata, head_path = record.split(b"\t", 1)
            mode, _, blob = metadata.split()
            head[head_path.decode("utf-8")] = (mode, blob)
    if head != index:
        facts.append(["index", "differs-from-HEAD"])
    for untracked_path in git(source, "ls-files", "--others", "--exclude-standard", "-z").split(b"\0"):
        if untracked_path:
            facts.append([os.fsdecode(untracked_path), "untracked"])
    return repr(facts).encode("utf-8") if facts else b""


def inspect_repository(repo_path: Path, base_commit: str, *, ignore_dirty=False) -> RepositorySnapshot:
    source = Path(repo_path).absolute()
    unlinked_path(source)
    if linked(source) or not source.is_dir() or not COMMIT.fullmatch(base_commit):
        raise RepositoryError("expected local repository root and full commit SHA")
    if linked(source / ".git"):
        raise RepositoryError("linked Git metadata")
    source = source.resolve()
    top = Path(os.fsdecode(git(source, "rev-parse", "--show-toplevel")).strip()).resolve()
    if top != source:
        raise RepositoryError("repository path must be its real worktree root")
    common_text = os.fsdecode(git(source, "rev-parse", "--git-common-dir")).strip()
    common = (source / common_text).absolute()
    unlinked_path(common)
    common = common.resolve()
    if linked(source / ".git") or linked(common):
        raise RepositoryError("linked Git metadata")
    if (common / "objects/info/alternates").exists():
        raise RepositoryError("object alternates are not admitted")
    configuration = git(source, "config", "--local", "--get-regexp", ".*").lower()
    if b"partialclone" in configuration or b".promisor " in configuration:
        raise RepositoryError("partial clones are not admitted")
    # Local clones copy objects; bound this before importing any history.
    list(bounded_files(common / "objects"))
    if git(source, "cat-file", "-t", base_commit).strip() != b"commit":
        raise RepositoryError("base SHA must identify a commit")
    dirty = source_dirty_facts(source)
    if dirty and not ignore_dirty:
        raise RepositoryError("source is dirty; explicit ignore-dirty imports only the commit")
    entries = []
    try:
        for record in git(source, "ls-tree", "-r", "-l", "-z", "--full-tree", base_commit).split(b"\0"):
            if not record:
                continue
            metadata, path = record.split(b"\t", 1)
            mode, kind, blob, size = metadata.split()
            if kind != b"blob":
                raise RepositoryError("submodules are not admitted")
            entries.append(TreeEntry(path.decode("utf-8"), mode.decode(), blob.decode(), int(size)))
        check_layout(entries)
    except (UnicodeError, ValueError):
        raise RepositoryError("unsupported committed tree layout") from None
    return RepositorySnapshot(source, common, digest(os.fsencode(str(common))), base_commit, tuple(entries),
                              bool(dirty), digest(dirty))
