"""Hash-guarded multi-file edits and owned undo, without a cross-file atomicity claim."""
from __future__ import annotations

import json
import os
import uuid
from dataclasses import dataclass

from ..tasks.spec import digest, identifier
from ..tools.base import FILE_MUTATION_LOCK
from .git import MAX_TREE_BYTES, RepositoryError, linked, unlinked_path
from .patch import text_bytes
from .workspace import atomic_write, verify_handle, write_json


@dataclass(frozen=True)
class TextChange:
    path: str
    expected_sha256: str | None
    old_text: str | None
    new_text: str


def _target(handle, spec, name):
    if not spec.allows(name):
        raise RepositoryError("edit is outside frozen write scope")
    target = handle.checkout / name
    if target.resolve() != target.absolute() or not target.resolve().is_relative_to(handle.checkout):
        raise RepositoryError("edit target has a linked or escaping ancestor")
    if linked(target) or (target.exists() and (not target.is_file() or target.stat().st_nlink > 1)):
        raise RepositoryError("linked or nonregular edit target")
    return target


def _read(path):
    if path.is_file() and path.stat().st_size > MAX_TREE_BYTES:
        raise RepositoryError("edit input exceeds admission size limit")
    return path.read_bytes() if path.is_file() else None


def _hash(data):
    return digest(data) if data is not None else None


def _replacement(before, change):
    if not isinstance(change.new_text, str) or (change.old_text is not None and not isinstance(change.old_text, str)):
        raise RepositoryError("edits require text values")
    raw = before or b""
    text_bytes(raw)
    text = raw.decode("utf-8")
    crlf = text.count("\r\n")
    lf = text.count("\n") - crlf
    cr = text.count("\r") - crlf
    if sum(count > 0 for count in (crlf, lf, cr)) > 1 or cr:
        raise RepositoryError("mixed or unsupported line endings; no files changed")
    normalized = text.replace("\r\n", "\n")
    replacement = change.new_text.replace("\r\n", "\n")
    if "\r" in replacement:
        raise RepositoryError("unsupported replacement line endings")
    if change.old_text is not None:
        old = change.old_text.replace("\r\n", "\n")
        if not old or normalized.count(old) != 1:
            raise RepositoryError("expected old text must match exactly once")
        replacement = normalized.replace(old, replacement, 1)
    result = replacement.replace("\n", "\r\n" if crlf else "\n").encode("utf-8")
    text_bytes(result)
    if len(result) > MAX_TREE_BYTES:
        raise RepositoryError("edit result exceeds admission size limit")
    return result


def _save_journal(handle, owner, area, journal):
    write_json(area / "journal.json", journal)
    owner.setdefault("edit_journals", {})[area.name] = digest((area / "journal.json").read_bytes())
    write_json(handle.root / "owner.json", owner)


def apply_changes(handle, changes: list[TextChange]) -> str:
    with FILE_MUTATION_LOCK:
        spec, owner = verify_handle(handle)
        if not changes or len({change.path for change in changes}) != len(changes):
            raise RepositoryError("edit batch must contain unique file paths")
        prepared = []
        for change in changes:
            target = _target(handle, spec, change.path)
            before = _read(target)
            if _hash(before) != change.expected_sha256 or (before is None and change.old_text is not None):
                raise RepositoryError("edit precondition hash mismatch; no files changed")
            mode = (target.stat().st_mode & 0o777) if before is not None else 0o644
            prepared.append((change, before, _replacement(before, change), mode))
        token = uuid.uuid4().hex
        area = handle.root / "edits" / token
        unlinked_path(area)
        area.mkdir(parents=True)
        journal = {"owner": handle.owner, "input_hash": handle.input_hash, "state": "PREPARED", "files": []}
        for index, (change, before, after, mode) in enumerate(prepared):
            if before is not None:
                (area / str(index)).write_bytes(before)
            journal["files"].append({"path": change.path, "before": _hash(before), "after": digest(after),
                                     "mode": mode, "backup": str(index) if before is not None else None,
                                     "written": False, "reverted": False})
        owner.setdefault("edit_tokens", []).append(token)
        _save_journal(handle, owner, area, journal)
        try:
            for (change, before, after, mode), entry in zip(prepared, journal["files"]):
                target = _target(handle, spec, change.path)
                if _read(target) != before or (before is not None and os.name != "nt" and target.stat().st_mode & 0o777 != mode):
                    raise RepositoryError("concurrent candidate edit detected; written subset retained")
                atomic_write(target, after, mode=mode)
                entry["written"] = True
                _save_journal(handle, owner, area, journal)
                if _read(target) != after:
                    raise RepositoryError("concurrent candidate edit after write; retained for review")
            journal["state"] = "APPLIED"
            _save_journal(handle, owner, area, journal)
        except BaseException:
            journal["state"] = "PARTIAL_OR_FAILED"
            _save_journal(handle, owner, area, journal)
            raise
        return token


def revert_changes(handle, token: str):
    identifier(token)
    with FILE_MUTATION_LOCK:
        spec, owner = verify_handle(handle)
        if token not in owner.get("edit_tokens", []):
            raise RepositoryError("undo token is not owned by this task")
        area = handle.root / "edits" / token
        unlinked_path(area)
        unlinked_path(area / "journal.json")
        raw_journal = (area / "journal.json").read_bytes()
        if digest(raw_journal) != owner.get("edit_journals", {}).get(token):
            raise RepositoryError("undo journal integrity mismatch")
        journal = json.loads(raw_journal)
        if journal["owner"] != handle.owner or journal["input_hash"] != handle.input_hash or journal["state"] == "REVERTED":
            raise RepositoryError("undo journal ownership/state mismatch")
        pending = []
        for entry in journal["files"]:
            if not entry["written"] or entry["reverted"]:
                continue
            target = _target(handle, spec, entry["path"])
            if (_hash(_read(target)) != entry["after"]
                    or (os.name != "nt" and target.stat().st_mode & 0o777 != entry["mode"])):
                raise RepositoryError("undo refused: current candidate differs from owned write")
            backup = area / entry["backup"] if entry["backup"] is not None else None
            if backup is not None and (backup.resolve().parent != area or linked(backup) or digest(backup.read_bytes()) != entry["before"]):
                raise RepositoryError("undo backup integrity mismatch")
            pending.append((entry, target, backup.read_bytes() if backup is not None else None))
        for entry, target, data in pending:
            target = _target(handle, spec, entry["path"])
            if (_hash(_read(target)) != entry["after"]
                    or (os.name != "nt" and target.stat().st_mode & 0o777 != entry["mode"])):
                raise RepositoryError("concurrent edit during undo; remaining files retained")
            if data is None:
                target.unlink()
            else:
                atomic_write(target, data, mode=entry["mode"])
            entry["reverted"] = True
            _save_journal(handle, owner, area, journal)
        journal["state"] = "REVERTED"
        _save_journal(handle, owner, area, journal)
