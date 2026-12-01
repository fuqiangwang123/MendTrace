"""Versioned task admission and immutable JSON identity."""
import json
from dataclasses import FrozenInstanceError, replace

import pytest

from mendtrace.tasks.spec import (
    ProfileCatalog,
    TaskSpec,
    TaskSpecError,
    load_profile_catalog,
    load_task_spec,
    task_spec_from_dict,
)


def task_input(**changes):
    return {"task_id": "task-1", "source_type": "local_issue", "issue_snapshot": "修复固定版本中的计算错误",
            "repository_id": "repo-1", "base_commit": "a" * 40, "allowed_write_files": ["src/a.py"],
            "allowed_write_dirs": ["lib"], "protected_paths": ["tests"], "execution_profile_id": "exec-v1",
            "verification_profile_id": "verify-v1", "budget_limits": {"tokens": 1000, "money": None}, **changes}


@pytest.mark.parametrize("change", [
    {"schema_version": True}, {"schema_version": 2}, {"task_id": "../escape"}, {"base_commit": "main"},
    {"base_commit": "a" * 39}, {"allowed_write_files": ["/absolute"]}, {"allowed_write_files": ["a/../b"]},
    {"allowed_write_files": ["a//b"]}, {"allowed_write_files": ["C:/x"]}, {"allowed_write_files": ["a\\b"]},
    {"allowed_write_files": ["src/.git/config"]}, {"allowed_write_files": [".env"]},
    {"allowed_write_files": ["aux.txt"]}, {"allowed_write_files": ["a", "A"]},
    {"allowed_write_files": ["tests/x.py"]}, {"allowed_write_dirs": ["tests/subdir"]},
    {"budget_limits": {"tokens": True}}, {"budget_limits": {"tokens": -1}},
    {"budget_limits": {"tokens": float("nan")}}, {"skill_refs": ["../script"]},
    {"command": "arbitrary command"}, {"source_type": "network-url"},
    {"allowed_write_dirs": ["."]}, {"task_id": "NUL"}, {"task_id": "task."},
])
def test_rejects_invalid_or_executable_task_input(change):
    with pytest.raises(TaskSpecError):
        task_spec_from_dict(task_input(**change))


def test_required_fields_unknown_fields_and_immutable_hash(tmp_path):
    value = task_input()
    with pytest.raises(TaskSpecError):
        task_spec_from_dict({key: item for key, item in value.items() if key != "issue_snapshot"})
    task = task_spec_from_dict(value)
    value["allowed_write_files"].append("other")
    value["budget_limits"]["tokens"] = 0
    assert task.allowed_write_files == ("src/a.py",)
    assert task.budget_limits["tokens"] == 1000
    with pytest.raises(FrozenInstanceError):
        task.task_id = "changed"
    with pytest.raises(TypeError):
        task.budget_limits["tokens"] = 0
    path = tmp_path / "task.json"
    path.write_text(json.dumps(task.to_dict(), ensure_ascii=False), encoding="utf-8")
    loaded = load_task_spec(path)
    assert loaded.input_hash == task.input_hash and loaded.issue_hash == task.issue_hash
    assert loaded.allows("lib/new.py") and not loaded.allows("other/new.py")
    assert not loaded.allows("lib/.env")
    assert replace(loaded, task_id="next-task").budget_limits == loaded.budget_limits


def test_duplicate_json_keys_and_unregistered_profile_fail(tmp_path):
    path = tmp_path / "task.json"
    path.write_text('{"task_id":"a","task_id":"b"}', encoding="utf-8")
    with pytest.raises(TaskSpecError):
        load_task_spec(path)
    task = TaskSpec(**task_input())
    with pytest.raises(TaskSpecError, match="unregistered"):
        ProfileCatalog([], []).admits(task)
    ProfileCatalog(["exec-v1"], ["verify-v1"]).admits(task)


def test_bounded_input_documents_and_large_finite_integer_budget(tmp_path):
    path = tmp_path / "oversized.json"
    path.write_bytes(b" " * (1024 * 1024 + 1))
    for loader in (load_task_spec, load_profile_catalog):
        with pytest.raises(TaskSpecError):
            loader(path)
    task = TaskSpec(**task_input(budget_limits={"tokens": 10 ** 400}))
    assert task.budget_limits["tokens"] == 10 ** 400 and len(task.input_hash) == 64
