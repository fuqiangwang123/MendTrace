"""Immutable, hashed task inputs; repository JSON cannot define executable policy."""
from __future__ import annotations

import hashlib
import json
import math
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from types import MappingProxyType

SAFE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,100}\Z")
COMMIT = re.compile(r"[0-9a-f]{40}\Z")
RESERVED = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}


class TaskSpecError(ValueError):
    """Invalid task input. Error messages never include input document contents."""


def identifier(value):
    if (not isinstance(value, str) or not SAFE_ID.fullmatch(value) or value.endswith(".")
            or value.split(".")[0].casefold() in RESERVED):
        raise TaskSpecError("invalid identifier")
    return value


def relative_path(value: str) -> str:
    if not isinstance(value, str) or not value or "\\" in value or ":" in value:
        raise TaskSpecError("expected canonical relative POSIX path")
    path = PurePosixPath(value)
    if not path.parts or path.is_absolute() or path.as_posix() != value or any(part in {".", ".."} for part in path.parts):
        raise TaskSpecError("noncanonical or escaping path")
    for part in path.parts:
        if (any(ord(c) < 32 or ord(c) == 127 for c in part) or part[-1:] in {".", " "}
                or part.split(".")[0].casefold() in RESERVED or any(c in part for c in '<>"|?*')):
            raise TaskSpecError("path is not portable")
    return value


def intrinsic_protected(path: str) -> bool:
    return any(part.casefold() in {".git", ".mendtrace", ".corecoder"}
               or part.casefold() == ".env" or part.casefold().startswith(".env.") for part in path.split("/"))


def overlaps(left, right):
    left, right = left.casefold(), right.casefold()
    return left == right or left.startswith(right + "/") or right.startswith(left + "/")


def canonical_json(value) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _unique_object(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise TaskSpecError("duplicate JSON object key")
        value[key] = item
    return value


def path_allowed(path: str, allowed_write_files, allowed_write_dirs, protected_paths) -> bool:
    relative_path(path)
    if intrinsic_protected(path) or any(overlaps(path, protected) for protected in protected_paths):
        return False
    return path in allowed_write_files or any(path.startswith(directory + "/") for directory in allowed_write_dirs)


@dataclass(frozen=True)
class ProfileCatalog:
    execution: frozenset[str]
    verification: frozenset[str]

    def __post_init__(self):
        for name in ("execution", "verification"):
            values = getattr(self, name)
            if isinstance(values, Mapping):
                values = list(values)
            if not isinstance(values, (set, frozenset, list, tuple)):
                raise TaskSpecError("profile catalog must contain ID lists")
            object.__setattr__(self, name, frozenset(identifier(item) for item in values))

    def admits(self, spec):
        if spec.execution_profile_id not in self.execution or spec.verification_profile_id not in self.verification:
            raise TaskSpecError("task references an unregistered trusted profile")


@dataclass(frozen=True)
class TaskSpec:
    task_id: str
    source_type: str
    issue_snapshot: str
    repository_id: str
    base_commit: str
    allowed_write_files: tuple[str, ...]
    allowed_write_dirs: tuple[str, ...]
    protected_paths: tuple[str, ...]
    execution_profile_id: str
    verification_profile_id: str
    budget_limits: Mapping[str, int | float | None] = field(default_factory=dict)
    skill_refs: tuple[str, ...] = ()
    memory_refs: tuple[str, ...] = ()
    schema_version: int = 1

    def __post_init__(self):
        if type(self.schema_version) is not int or self.schema_version != 1:
            raise TaskSpecError("unsupported task schema version")
        for name in ("task_id", "repository_id", "execution_profile_id", "verification_profile_id"):
            identifier(getattr(self, name))
        if self.source_type not in {"issue", "local_issue", "test_failure", "ci_log"}:
            raise TaskSpecError("unsupported task source")
        if not isinstance(self.issue_snapshot, str) or not self.issue_snapshot.strip():
            raise TaskSpecError("issue snapshot must be nonempty local text")
        if not isinstance(self.base_commit, str) or not COMMIT.fullmatch(self.base_commit):
            raise TaskSpecError("a full lowercase commit SHA is required")
        for name in ("allowed_write_files", "allowed_write_dirs", "protected_paths"):
            values = getattr(self, name)
            if not isinstance(values, (tuple, list)):
                raise TaskSpecError("path scope must be a list")
            paths = tuple(relative_path(value) for value in values)
            if len({path.casefold() for path in paths}) != len(paths):
                raise TaskSpecError("duplicate or case-conflicting scope")
            object.__setattr__(self, name, paths)
        allowed = self.allowed_write_files + self.allowed_write_dirs
        if not allowed or any(intrinsic_protected(path) for path in allowed):
            raise TaskSpecError("empty or intrinsically protected write scope")
        if any(overlaps(path, protected) for path in allowed for protected in self.protected_paths):
            raise TaskSpecError("write scope overlaps protected paths")
        if not isinstance(self.budget_limits, Mapping):
            raise TaskSpecError("budget limits must be a JSON object")
        limits = dict(self.budget_limits)
        for key, value in limits.items():
            identifier(key)
            if value is not None and (type(value) not in (int, float) or value < 0
                                      or (type(value) is float and not math.isfinite(value))):
                raise TaskSpecError("budget limits must be nonnegative finite numbers or null")
        object.__setattr__(self, "budget_limits", MappingProxyType(limits))
        for name in ("skill_refs", "memory_refs"):
            values = getattr(self, name)
            if not isinstance(values, (tuple, list)):
                raise TaskSpecError("context references must be ID lists")
            object.__setattr__(self, name, tuple(identifier(value) for value in values))

    def to_dict(self):
        return {name: (dict(value) if name == "budget_limits" else list(value) if isinstance(value, tuple) else value)
                for name in self.__dataclass_fields__ for value in [getattr(self, name)]}

    @property
    def input_hash(self):
        return digest(canonical_json(self.to_dict()).encode("utf-8"))

    @property
    def issue_hash(self):
        return digest(self.issue_snapshot.encode("utf-8"))

    def allows(self, path: str) -> bool:
        return path_allowed(path, self.allowed_write_files, self.allowed_write_dirs, self.protected_paths)


def task_spec_from_dict(value: dict) -> TaskSpec:
    try:
        if not isinstance(value, dict):
            raise TypeError("task must be an object")
        return TaskSpec(**value)
    except (TypeError, ValueError, OverflowError):
        raise TaskSpecError("invalid task document") from None


def _document_bytes(path: Path):
    with Path(path).open("rb") as document:
        raw = document.read(1024 * 1024 + 1)
    if len(raw) > 1024 * 1024:
        raise TaskSpecError("input document is too large")
    return raw


def load_task_spec(path: Path) -> TaskSpec:
    try:
        raw = _document_bytes(path)
        return task_spec_from_dict(json.loads(raw, object_pairs_hook=_unique_object))
    except (ValueError, TypeError, UnicodeError):
        raise TaskSpecError("invalid task document") from None


def load_profile_catalog(path: Path) -> ProfileCatalog:
    try:
        raw = _document_bytes(path)
        value = json.loads(raw, object_pairs_hook=_unique_object)
        if not isinstance(value, dict) or set(value) != {"execution", "verification"}:
            raise ValueError("unexpected profile catalog keys")
        return ProfileCatalog(**value)
    except (ValueError, TypeError):
        raise TaskSpecError("invalid trusted profile catalog") from None
